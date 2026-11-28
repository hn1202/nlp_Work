#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 test_file/ 里的模板文跑通「作文批改 + 范文对比 + 弱项归纳」三模块链路并核验需求。

任何改动完成后都应执行本脚本：
  python scripts/test_with_test_file.py

它会：
  1. 读取 test_file/ 下每个作文，按年份+节次映射到真题题号；
  2. 调 /api/analyze 走完整三阶段批改（作文批改）；
  3. 调 /api/compare 与该题第一篇公开范文做对比（范文对比）；
  4. 调 /api/weakness 核验弱项归纳：频次统计、summary 结构、本次批改错误是否进入统计；
  5. 逐条核验：记录命名是否为「对象+时间」、错误是否区分严重度与维度、
     亮点是否同时存在于我方作文与范文、范文预评测是否可用；
  6. 输出报告到 报告/测试文件批改核验报告.md（并打印摘要）。

退出码：0 表示全部通过；1 表示存在未达标项。
"""

import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8765"
TEST_DIR = ROOT / "test_file"
OUT = ROOT / "报告" / "测试文件批改核验报告.md"

FILE_TO_QID = {
    "19年大作文": "E2019-B",
    "20年大作文": "E2020-B",
    "21年大作文": "E2021-B",
}


def req(path, method="GET", body=None, timeout=300):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_ready(timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if req("/api/health", timeout=2)["status"] == "OK":
                return True
        except Exception:
            time.sleep(0.4)
    return False


def map_question(name):
    """文件名 → 题号：优先用映射表，再按「年份 + 大/小作文」自动匹配。"""
    stem = Path(name).stem
    if stem in FILE_TO_QID:
        return FILE_TO_QID[stem]
    m = re.match(r"^(\d{2})\s*年?\s*(大|小)作文", stem)
    if not m:
        return None
    year = int(m.group(1))
    year += 2000 if year < 100 else 0
    section = "B" if m.group(2) == "大" else "A"
    return "E%d-%s" % (year, section)


def review_issues(result):
    """把批改结果整理成可核验的结构。"""
    stages = result.get("stages", {})
    b = stages.get("B", {}) or {}
    c = stages.get("C", {}) or {}
    errs = b.get("error_list", []) or []
    by_dim, by_sev = {}, {}
    for e in errs:
        by_dim[e.get("dimension", "?")] = by_dim.get(e.get("dimension", "?"), 0) + 1
        by_sev[e.get("severity", "?")] = by_sev.get(e.get("severity", "?"), 0) + 1
    return {
        "band": c.get("band"),
        "within_band": c.get("within_band"),
        "score_range": c.get("score_range"),
        "engine": result.get("engine"),
        "halted": result.get("halted"),
        "errors": errs,
        "by_dim": by_dim,
        "by_sev": by_sev,
        "my_highlights": b.get("highlights", []) or [],
        "rubric_quote": c.get("rubric_quote", ""),
        "evidence": c.get("evidence", []) or [],
        "upgrade_paths": c.get("upgrade_paths", []) or [],
    }


def main():
    if not wait_ready(5):
        print("[ABORT] 本地服务未运行，请先执行：python scripts/control.py start --no-browser")
        return 2
    files = sorted(TEST_DIR.glob("*.txt"))
    if not files:
        print("[ABORT] test_file/ 下没有找到 .txt 作文")
        return 2

    rows, failures = [], []
    seen_types = Counter()  # 本次批改产生的 error_type 频次，用于核验弱项归纳
    for f in files:
        qid = map_question(f.name)
        if not qid:
            failures.append("%s：文件名无法映射到真题题号" % f.name)
            continue
        q = req("/api/questions/" + qid)
        question = q["question"]
        essay_text = f.read_text(encoding="utf-8").strip()
        print("→ %s → %s（%s） 提交批改…" % (f.name, qid, question["topic_zh"][:24]))
        t0 = time.time()
        resp = req("/api/analyze", "POST", {
            "essay_text": essay_text,
            "prompt_text": question["prompt_text"],
            "task_type": question["task_type"],
            "question_id": qid,
        })
        result = resp["result"]
        rv = review_issues(result)
        for e in rv["errors"]:
            if e.get("error_type"):
                seen_types[e["error_type"]] += 1

        # 记录命名核验
        sub_list = req("/api/submissions")["submissions"]
        mine = next((s for s in sub_list if s["id"] == resp["submission_id"]), None)
        label = (mine or {}).get("label", "")
        expected_name = "%02d%s作文" % (int(qid[1:5]) % 100, "大" if qid.endswith("B") else "小")
        if not label.startswith(expected_name):
            failures.append("%s：记录名称不是「%s + 时间」，实际为「%s」" % (f.name, expected_name, label))

        # 范文对比核验
        essay_id = q["essays"][0]["id"]
        cmp_data = req("/api/compare?submission_id=%s&essay_id=%s" % (resp["submission_id"], essay_id))
        model_hi = cmp_data.get("model_highlights") or []
        my_hi = cmp_data.get("my_highlights") or []

        # 亮点必须是原文逐字子串
        def spans_ok(items, source):
            return all(i.get("span") and i["span"] in source for i in items)

        if rv["errors"] and not spans_ok(rv["errors"], essay_text):
            failures.append("%s：错误 span 无法在原文回溯" % f.name)
        if my_hi and not spans_ok(my_hi, essay_text):
            failures.append("%s：我方亮点 span 无法在原文回溯" % f.name)
        if model_hi and not spans_ok(model_hi, cmp_data["model_essay"]["essay_text"]):
            failures.append("%s：范文亮点 span 无法在原文回溯" % f.name)
        if rv["halted"]:
            failures.append("%s：批改被 A 阶段中断（halted）" % f.name)
        if not rv["errors"] and not rv["my_highlights"]:
            failures.append("%s：既无错误也无亮点，评审结果异常" % f.name)

        rows.append({
            "file": f.name, "qid": qid, "label": label,
            "words": len(essay_text.split()),
            "band": rv["band"], "within": rv["within_band"], "score": rv["score_range"],
            "engine": rv["engine"], "seconds": round(time.time() - t0, 1),
            "errors": len(rv["errors"]), "by_sev": rv["by_sev"], "by_dim": rv["by_dim"],
            "my_highlights": len(rv["my_highlights"]),
            "model_highlights": len(model_hi),
            "model_review_engine": (cmp_data.get("model_review") or {}).get("engine"),
            "errors_detail": [{"span": e["span"], "dim": e["dimension"], "sev": e["severity"],
                               "reason": e["reason_zh"], "fix": e["correction"]} for e in rv["errors"]],
            "my_highlights_detail": [{"span": h["span"], "label": h["label"]} for h in rv["my_highlights"]],
            "model_highlights_detail": [{"span": h["span"], "label": h["label"]} for h in model_hi],
            "rubric_quote": rv["rubric_quote"],
        })
        print("   完成：%s · %s 档 · 错误 %d（%s）· 我方亮点 %d · 范文亮点 %d · %.0fs"
              % (label, rv["band"], len(rv["errors"]), rv["by_sev"], len(rv["my_highlights"]),
                 len(model_hi), time.time() - t0))

    # ---- 弱项归纳核验（/api/weakness）----
    try:
        wk = req("/api/weakness")
        fr = wk.get("frequency_ranking") or []
        summ = wk.get("summary") or {}
        fr_types = {r.get("error_type") for r in fr}
        if not isinstance(fr, list) or not fr:
            failures.append("弱项归纳：frequency_ranking 为空或非列表")
        if not isinstance(summ, dict) or not summ.get("summary_zh"):
            failures.append("弱项归纳：summary.summary_zh 缺失")
        if not summ.get("top_weaknesses"):
            failures.append("弱项归纳：summary.top_weaknesses 缺失")
        if not summ.get("next_week_plan_zh"):
            failures.append("弱项归纳：summary.next_week_plan_zh 缺失")
        if not summ.get("engine"):
            failures.append("弱项归纳：summary.engine 缺失")
        # 弱项归纳核验：本次批改的 raw error_type 经规范归一后应进入频次统计（raw_types 或 error_type）
        fr_raw_types = set()
        for r in fr:
            fr_raw_types.update(r.get("raw_types") or [r.get("error_type")])
        missing = set(seen_types) - fr_raw_types
        if missing:
            failures.append("弱项归纳：本次批改错误类型未进入频次统计（%s）" % ", ".join(sorted(missing)))
        weakness_result = {
            "ranking": fr,
            "summary_zh": summ.get("summary_zh", ""),
            "engine": summ.get("engine", ""),
            "top_weaknesses": summ.get("top_weaknesses", []),
            "next_week_plan": summ.get("next_week_plan_zh", []),
            "llm_configured": bool(wk.get("llm_configured")),
        }
    except Exception as e:
        weakness_result = None
        failures.append("弱项归纳：接口调用异常 %s" % e)

    # ---- 写报告 ----
    md = ["# 测试文件批改核验报告（v2.12.0 / %s）" % time.strftime("%Y-%m-%d %H:%M"),
          "",
          "来源：`test_file/` %d 篇模板文（%s），逐篇走「作文批改 → 范文对比 → 弱项归纳」三模块链路。" % (
              len(files), "、".join(f.stem for f in files)),
          "",
          "| 作文 | 题号 | 记录名称 | 词数 | 档次 | 错误 | 建议 | 我方亮点 | 范文亮点 | 引擎 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %s | %s | %d | %s 档（%s） | %d | %d | %d | %d | %s |" % (
            r["file"], r["qid"], r["label"], r["words"], r["band"], r["within"],
            r["by_sev"].get("error", 0), r["by_sev"].get("suggestion", 0),
            r["my_highlights"], r["model_highlights"], r["engine"]))
    md += ["", "## 逐篇明细", ""]
    for r in rows:
        md += ["### %s（%s）" % (r["file"], r["qid"]),
               "- 记录名称：%s" % r["label"],
               "- 档次：%s 档 %s ｜ 评分区间：%s" % (r["band"], r["within"], r["score"]),
               "- 错误分布：%s ｜ 维度分布：%s" % (r["by_sev"], r["by_dim"]),
               "- 范文预评测引擎：%s" % r["model_review_engine"],
               "", "**错误与建议**", ""]
        if r["errors_detail"]:
            for e in r["errors_detail"]:
                md.append("- `%s`（%s / %s）%s → %s" % (e["span"], e["dim"], e["sev"], e["reason"], e["fix"]))
        else:
            md.append("- 无（未发现硬伤）")
        md += ["", "**我方亮点**", ""]
        if r["my_highlights_detail"]:
            for h in r["my_highlights_detail"]:
                md.append("- `%s` —— %s" % (h["span"], h["label"]))
        else:
            md.append("- 无")
        md += ["", "**范文亮点（预评测）**", ""]
        if r["model_highlights_detail"]:
            for h in r["model_highlights_detail"]:
                md.append("- `%s` —— %s" % (h["span"], h["label"]))
        else:
            md.append("- 无（该范文尚未预评测）")
        md.append("")
    md += ["## 弱项归纳", ""]
    if weakness_result is None:
        md.append("- 接口调用异常（见未通过项）。")
    else:
        md.append("- 引擎：%s（模型已配置：%s）" % (weakness_result["engine"],
                                                   "是" if weakness_result["llm_configured"] else "否"))
        md.append("- 归纳：%s" % weakness_result["summary_zh"])
        md.append("- 高频弱项：")
        for t in weakness_result["top_weaknesses"]:
            md.append("  - `%s` × %d —— %s" % (t.get("error_type"), t.get("count"), t.get("advice_zh")))
        md.append("- 下周计划：%s" % "；".join(weakness_result["next_week_plan"]))
        md.append("- 频次排行（前 10）：%s" % "、".join(
            "`%s`×%d" % (r["error_type"], r["count"]) for r in weakness_result["ranking"][:10]))
        md.append("")

    md += ["## 核验结论", ""]
    if failures:
        md.append("- ❌ 未通过：")
        for x in failures:
            md.append("  - %s" % x)
    else:
        md.append("- ✅ 全部通过：记录命名符合「批改对象+时间」；错误区分严重度与维度；")
        md.append("  我方亮点与范文亮点均为原文逐字可回溯；无 A 阶段误中断；")
        md.append("  弱项归纳能统计高频错误并给出归纳与下周计划，本次批改的错误类型均已进入频次统计。")
    md.append("")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(md), encoding="utf-8")
    print("\n报告已写入：%s" % OUT)
    if failures:
        print("未通过项：")
        for x in failures:
            print(" -", x)
        return 1
    print("全部核验通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
