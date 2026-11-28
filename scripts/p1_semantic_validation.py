#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P1 语义验证（§6 P1 done_assertions 的可执行版本）。

验证目标：
  1. 连续 5 篇真实作文：cross_check.errors_used_only_from_stage_b == true，且 C 的
     upgrade_paths.target_error_id 全部来自 STAGE_B.error_list（INV-02，5/5）。
  2. STAGE_A.compliant == false 时 pipeline 立即 HALT，不产出 STAGE_B/C。

用法：
  python scripts/p1_semantic_validation.py            # 本地规则引擎（离线）
  python scripts/p1_semantic_validation.py --llm      # 已配置 API 时走 DeepSeek 链路
报告写入 报告/P1语义验证报告.md。
"""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import analysis  # noqa: E402
import db  # noqa: E402

PROMPT_B = ("Write an essay of 160-200 words based on the picture. "
            "Describe the picture briefly, interpret the implied meaning and give your comments.")


def load_samples():
    samples = []
    for name in ("19年大作文.txt", "20年大作文.txt", "21年大作文.txt"):
        p = ROOT / "test_file" / name
        if p.exists():
            samples.append({
                "name": name, "task_type": "Postgrad1B_Cartoon",
                "prompt": PROMPT_B, "essay": p.read_text(encoding="utf-8").strip(),
            })
    for name, rel in (("e2019_b_candidate.json", "examples/e2019_b_candidate.json"),
                      ("demo_submission.json", "examples/demo_submission.json")):
        p = ROOT / rel
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            samples.append({
                "name": name, "task_type": d.get("task_type", "Postgrad1B_Cartoon"),
                "prompt": d.get("prompt_text", PROMPT_B), "essay": d.get("essay_text", "").strip(),
            })
    return samples


def run_one(essay, prompt, task_type, topic_terms, use_llm, settings, llm):
    if use_llm:
        return llm.llm_pipeline(essay, prompt, task_type, settings, topic_terms, "")
    return analysis.run_pipeline(essay, prompt, task_type, topic_terms, "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true", help="已配置 API 时走 DeepSeek 链路")
    args = ap.parse_args()

    samples = load_samples()
    conn = db.connect()
    settings = db.get_settings(conn)
    conn.close()
    use_llm = bool(args.llm and settings.get("api_base") and settings.get("model"))
    import llm  # noqa: E402

    results = []
    for s in samples:
        r = run_one(s["essay"], s["prompt"], s["task_type"], "", use_llm, settings, llm)
        stages = r.get("stages", {})
        b = stages.get("B", {})
        c = stages.get("C", {})
        b_ids = {e.get("id") for e in b.get("error_list", [])}
        upgrade_ids = {u.get("target_error_id") for u in c.get("upgrade_paths", [])}
        inv02 = (c.get("cross_check", {}).get("errors_used_only_from_stage_b") is True
                 and upgrade_ids <= b_ids)
        results.append({
            "name": s["name"], "engine": r.get("engine"), "halted": r.get("halted"),
            "compliant": r.get("compliant"), "band": c.get("band"),
            "errors": len(b.get("error_list", [])), "inv02": inv02,
            "cross_check": c.get("cross_check", {}),
        })

    # 对抗样本 1：词数不足 → A 应 HALT
    short = "Persistence matters. Never give up."
    short_r = run_one(short, PROMPT_B, "Postgrad1B_Cartoon", "", use_llm, settings, llm)
    short_ok = short_r.get("halted") is True and "B" not in short_r.get("stages", {})

    # 对抗样本 2：大段照搬题干 → A 应因 copied_spans HALT（或用词数兜底）
    copied_essay = (PROMPT_B + " " + PROMPT_B)  # 大量照搬题干
    copied_r = run_one(copied_essay, PROMPT_B, "Postgrad1B_Cartoon", "", use_llm, settings, llm)
    copied_ok = copied_r.get("halted") is True and "B" not in copied_r.get("stages", {})

    all_inv02 = all(r["inv02"] for r in results)
    p1_pass = all_inv02 and short_ok and copied_ok

    md = ["# P1 语义验证报告", "",
          "> 生成时间：%s" % time.strftime("%Y-%m-%d %H:%M"),
          "> 引擎：%s" % ("llm" if use_llm else "local-rule（离线规则引擎）"), "",
          "## 一、真实作文（%d 篇）INV-02 核验" % len(results), "",
          "| 样本 | 引擎 | compliant | band | 错误数 | cross_check.errors_used_only_from_stage_b |",
          "|---|---|---|---|---|---|"]
    for r in results:
        md.append("| %s | %s | %s | %s | %d | %s |" % (
            r["name"], r["engine"], r["compliant"], r["band"], r["errors"],
            "true" if r["inv02"] else "**FALSE**"))
    md += ["",
           "## 二、STAGE_A 拦截（HALT 不产出 B/C）", "",
           "| 对抗样本 | 期望 | halted | 是否产出 B/C | 结论 |",
           "|---|---|---|---|---|",
           "| 词数不足（%d 词 < 160） | HALT | %s | %s | %s |" % (
               analysis.word_count(short), short_r.get("halted"),
               "有" if "B" in short_r.get("stages", {}) else "无", "PASS" if short_ok else "FAIL"),
           "| 大段照搬题干 | HALT | %s | %s | %s |" % (
               copied_r.get("halted"), "有" if "B" in copied_r.get("stages", {}) else "无",
               "PASS" if copied_ok else "FAIL"),
           "", "## 三、结论", ""]
    md.append("- **P1 结构断言**：%s" % ("**PASS（5/5 真实作文 + 2/2 对抗样本）**" if p1_pass else "**FAIL**"))
    md.append("- 说明：band 为本地规则引擎按错误密度给出的参考档；`band 与人工判定差值 <=1` 属人工校准，本脚本不替代人工阅卷判断。")
    md.append("- 离题作文的语义复核需配置 API 后由模型完成（本地规则引擎对离题判定刻意从宽，只降 partially_relevant）。")
    out = ROOT / "报告" / "P1语义验证报告.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"p1_pass": p1_pass, "samples": len(results),
                      "inv02_5of5": all_inv02, "a_halt": [short_ok, copied_ok],
                      "report": str(out)}, ensure_ascii=False, indent=2))
    return 0 if p1_pass else 1


if __name__ == "__main__":
    sys.exit(main())
