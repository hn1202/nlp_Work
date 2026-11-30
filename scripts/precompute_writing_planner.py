#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预生成 44 道真题的 Writing Planner 构思数据（F1 审题 / A 方向 / B 框架 / C 逐句）。

用法：
  python scripts/precompute_writing_planner.py --all                    # 全量（断点续跑，跳过已生成）
  python scripts/precompute_writing_planner.py --question E2019-B        # 单题
  python scripts/precompute_writing_planner.py --question E2019-B --force # 强制重生成
  python scripts/precompute_writing_planner.py --all --limit 3           # 前 3 题（测试）

禁止在应用启动时自动调用本脚本批量生成。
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
import planner  # noqa: E402

SEED = ROOT / "data" / "seed" / "exam_data.json"
OUT_DIR = ROOT / "data" / "writing_planner"
SCHEMA_VERSION = "1.0"
REPORT_PATH = ROOT / "报告" / "precompute_writing_planner_report.json"


def load_questions():
    return json.loads(SEED.read_text(encoding="utf-8"))["questions"]


def validate(data, q):
    """结构校验：题目关联 + 各模块字段完整。返回 (ok, errors)。"""
    errors = []
    if data.get("question_id") != q["id"]:
        errors.append("question_id 不匹配")
    t = data.get("f1_analysis") or {}
    if not t.get("core_message_zh") and not t.get("task_points"):
        errors.append("f1_analysis 缺主旨/任务点")
    if q["section"] == "B":
        if not (data.get("mode_a") or {}).get("directions"):
            errors.append("mode_a 缺 directions")
    else:
        if not (data.get("mode_a") or {}).get("organizations"):
            errors.append("mode_a 缺 organizations")
    if not (data.get("mode_b") or {}).get("paragraphs"):
        errors.append("mode_b 缺 paragraphs")
    mc = data.get("mode_c") or {}
    paras = (data.get("mode_b") or {}).get("paragraphs") or []
    if not mc or not all(p.get("paragraph_id") in mc for p in paras):
        errors.append("mode_c 未覆盖全部段落")
    return (len(errors) == 0, errors)


def generate_one(q, settings, force=False):
    out_path = OUT_DIR / (q["id"] + ".json")
    if out_path.exists() and not force:
        return {"question_id": q["id"], "status": "skipped"}
    try:
        topic, t_engine = planner.planner_topic(q, settings)
        dirs, d_engine = planner.planner_directions(q, topic, settings)
        fw, f_engine = planner.planner_framework(q, topic, settings)
        mode_c, s_engine = {}, "local-rule"
        for p in (fw.get("paragraphs") or []):
            s, s_engine = planner.planner_sentences(q, topic, p, settings)
            mode_c[p.get("paragraph_id")] = s
        data = {
            "question_id": q["id"], "year": q["year"], "section": q["section"], "task_type": q["task_type"],
            "f1_analysis": topic, "mode_a": dirs, "mode_b": fw, "mode_c": mode_c,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "model": (settings or {}).get("model") or "deepseek-chat",
            "prompt_version": planner.PLANNER_PROMPT_VER,
            "schema_version": SCHEMA_VERSION,
            "validation_status": "", "review_status": "pending",
            "confidence": topic.get("confidence") if q["section"] == "B" else "medium",
            "source_refs": [],
            "engines": {"topic": t_engine, "directions": d_engine, "framework": f_engine, "sentences": s_engine},
        }
        ok, errors = validate(data, q)
        data["validation_status"] = "passed" if ok else ("failed: " + ";".join(errors[:3]))
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"question_id": q["id"], "status": "passed" if ok else "failed", "errors": errors}
    except Exception as e:  # noqa: BLE001
        return {"question_id": q["id"], "status": "error", "error": str(e)[:200]}


def main():
    ap = argparse.ArgumentParser(description="预生成 Writing Planner 构思数据")
    ap.add_argument("--all", action="store_true", help="全量 44 题")
    ap.add_argument("--question", type=str, help="指定单题 question_id")
    ap.add_argument("--force", action="store_true", help="覆盖已存在数据")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 题（测试用）")
    args = ap.parse_args()

    questions = load_questions()
    if args.question:
        questions = [q for q in questions if q["id"] == args.question]
        if not questions:
            print("[ABORT] 未找到题目 %s" % args.question)
            return 2
    elif not args.all:
        ap.print_help()
        return 0
    if args.limit:
        questions = questions[:args.limit]

    conn = db.connect()
    settings = db.get_settings(conn)
    conn.close()
    if not llm.configured(settings):
        print("[ABORT] 未配置模型 API，无法预生成（请先在设置页配置 DeepSeek）")
        return 2

    results = [generate_one(q, settings, args.force) for q in questions]
    passed = sum(1 for r in results if r["status"] == "passed")
    failed = sum(1 for r in results if r["status"] == "failed")
    errors = sum(1 for r in results if r["status"] == "error")
    skipped = sum(1 for r in results if r["status"] == "skipped")

    print("\n=== 预生成报告 ===")
    print("总数 %d | 通过 %d | 校验失败 %d | 异常 %d | 跳过 %d" % (len(results), passed, failed, errors, skipped))
    for r in results:
        if r["status"] not in ("passed", "skipped"):
            print("  %s %s %s" % (r["question_id"], r["status"], r.get("errors") or r.get("error")))

    out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "total": len(results),
           "passed": passed, "failed": failed, "error": errors, "skipped": skipped,
           "results": results}
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("报告已写入：%s" % REPORT_PATH)
    return 0 if not (failed or errors) else 1


if __name__ == "__main__":
    sys.exit(main())
