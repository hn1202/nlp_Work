#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""范文预评测：把题库里的公开范文按 prompts/review.txt 的口径提前评测并落库。

用法：
  python scripts/precompute_essay_reviews.py            # 处理全部尚未评测的范文
  python scripts/precompute_essay_reviews.py --force     # 全部重算
  python scripts/precompute_essay_reviews.py --limit 5   # 只跑 5 篇（联调用）
  python scripts/precompute_essay_reviews.py --id M2019-B-1

评测结果写入 essays.review_json，范文对比模块直接读取本地结果展示亮点标注，
不再每次对比时现算。失败自动跳过并记录，不影响已完成部分。
"""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import db  # noqa: E402
import llm  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="忽略已有结果，全部重算")
    ap.add_argument("--limit", type=int, default=0, help="本次最多处理多少篇")
    ap.add_argument("--id", default="", help="只处理指定范文 ID")
    ap.add_argument("--sleep", type=float, default=1.5, help="每次调用后的间隔秒数")
    args = ap.parse_args()

    conn = db.connect()
    settings = db.get_settings(conn)
    if not llm.configured(settings):
        print("[ABORT] 未配置模型 API（api_base / model），无法生成预评测。请先在设置页配置。")
        return 2
    rubric = json.loads((ROOT / "data" / "rubric.json").read_text(encoding="utf-8"))

    sql = "SELECT e.id, e.question_id, e.essay_text, e.source_name, e.review_json, q.section FROM essays e LEFT JOIN questions q ON q.id=e.question_id"
    rows = db.rows_to_list(conn.execute(sql))
    if args.id:
        rows = [r for r in rows if r["id"] == args.id]
    todo = []
    for r in rows:
        if not args.force and r.get("review_json"):
            try:
                if json.loads(r["review_json"]).get("highlights"):
                    continue
            except (json.JSONDecodeError, TypeError):
                pass
        todo.append(r)
    if args.limit:
        todo = todo[:args.limit]

    print("待评测 %d 篇（共 %d 篇范文）" % (len(todo), len(rows)))
    ok = 0
    for i, r in enumerate(todo, 1):
        section = r.get("section") or "B"
        started = time.time()
        try:
            review = llm.llm_review_essay(settings, r["essay_text"], section, r.get("source_name") or "",
                                          rubric["sections"][section]["bands"])
            review["updated_at"] = db.now()
            conn.execute("UPDATE essays SET review_json=? WHERE id=?", (json.dumps(review, ensure_ascii=False), r["id"]))
            conn.commit()
            ok += 1
            print("[%d/%d] %s · %d 亮点 / %d 问题 · %.1fs · %s"
                  % (i, len(todo), r["id"], len(review.get("highlights") or []),
                     len(review.get("issues") or []), time.time() - started, review.get("engine")))
        except Exception as exc:
            print("[%d/%d] %s 失败：%s" % (i, len(todo), r["id"], str(exc)[:120]))
        time.sleep(args.sleep)
    print("完成：%d/%d 篇已写入 essays.review_json" % (ok, len(todo)))
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
