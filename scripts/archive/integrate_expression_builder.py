#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 expression_notes 的 176 个词条按题型/段落/策略接入 build_blocks（幂等）。

不改表达原文、不改骨架文本；只生成稳定词条 ID 与 expression_refs。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPR_PATH = ROOT / "data" / "expression_notes.json"
BANK_PATH = ROOT / "data" / "sentence_bank.json"

BASE = {
    ("Letter", "opening"): ["G-A-OPEN"],
    ("Letter", "closing"): ["G-A-CLOSE"],
    ("Notice", "opening"): ["G-A-NOTICE"],
    ("Notice", "body"): ["G-A-NOTICE"],
    ("Notice", "closing"): ["G-A-NOTICE"],
    ("Cartoon", "opening"): ["G-B-PIC", "G-B-INTRO"],
    ("Cartoon", "closing"): ["G-B-CONCLUSION"],
    ("Chart", "opening"): ["G-B-CHART", "G-B-TREND"],
    ("Chart", "closing"): ["G-B-TREND", "G-B-CONCLUSION"],
    ("Text", "opening"): ["G-B-INTRO"],
    ("Text", "closing"): ["G-B-CONCLUSION"],
}

STRATEGY = {
    "self_introduction": ["G-A-OPEN", "G-A-APPLY"],
    "recommendation": ["G-A-RECOMMEND"],
    "need_suggestion": ["G-A-SUGGEST", "G-A-COMPLAIN"],
    "activity_details": ["G-A-INVITE"],
    "gratitude_result": ["G-A-THANK", "G-A-APOLOGIZE"],
    "consideration_reply": ["G-A-CLOSE", "G-A-APPLY"],
    "gratitude_consideration": ["G-A-CLOSE", "G-A-THANK"],
    "apology_action": ["G-A-APOLOGIZE", "G-A-CLOSE"],
    "accept_invitation": ["G-A-INVITE", "G-A-CLOSE"],
    "further_contact": ["G-A-CLOSE", "G-A-RECOMMEND"],
    "event_basics": ["G-A-INVITE"], "theme_benefit": ["G-A-INVITE"],
    "participants_scope": ["G-A-INVITE"], "event_process": ["G-A-INVITE"],
    "requirements_order": ["G-A-NOTICE"], "rewards_benefits": ["G-A-INVITE"],
    "email_registration": ["G-A-NOTICE"], "qr_registration": ["G-A-NOTICE"],
    "welcome_contact": ["G-A-INVITE"], "interest_application": ["G-A-INVITE"],
    "deadline_cooperation": ["G-A-NOTICE"], "participation_benefit": ["G-A-INVITE"],
    "sharp_contrast": ["G-B-CONTRAST"], "simple_symbol": ["G-B-EMPH"],
    "introduce_significance": ["G-B-EMPH", "G-B-CAUSE"],
    "personal_effect": ["G-B-EFFECT", "G-B-VALUE"],
    "social_effect": ["G-B-EFFECT", "G-B-VALUE"],
    "negative_consequence": ["G-B-EFFECT", "G-B-CAUSE"],
    "example_argument": ["G-B-EXAMPLE"], "majority_argument": ["G-B-EXAMPLE", "G-B-EMPH"],
    "clause_argument": ["G-B-EMPH", "G-B-VALUE"],
    "inversion_argument": ["G-B-EMPH", "G-B-EFFECT"],
    "contrast_argument": ["G-B-CONTRAST"], "metaphor_argument": ["G-B-VALUE", "G-B-EMPH"],
    "rational_conclusion": ["G-B-CONCLUSION", "G-B-VALUE"],
    "institutional_actions": ["G-B-ADVICE"],
    "necessity_conclusion": ["G-B-CONCLUSION", "G-B-VALUE"],
    "importance_actions": ["G-B-ADVICE", "G-B-VALUE"],
    "remember_action": ["G-B-ADVICE", "G-B-VALUE"],
    "action_future": ["G-B-TREND", "G-B-ADVICE"],
    "conditions_cause": ["G-B-CAUSE", "G-B-EFFECT"],
    "preferences_cause": ["G-B-CAUSE", "G-B-EFFECT"],
    "media_cause": ["G-B-CAUSE", "G-B-EFFECT"],
    "contrast_chart": ["G-B-CONTRAST", "G-B-CAUSE"],
    "example_chart": ["G-B-EXAMPLE", "G-B-CAUSE"],
    "individual_social_chart": ["G-B-EFFECT", "G-B-VALUE"],
    "trend_continuation": ["G-B-TREND", "G-B-CONCLUSION"],
    "reasoned_prediction": ["G-B-TREND", "G-B-CONCLUSION"],
    "future_significance": ["G-B-TREND", "G-B-CONCLUSION"],
    "positive_trend": ["G-B-TREND", "G-B-CONCLUSION"],
    "trend_actions": ["G-B-ADVICE", "G-B-TREND"],
    "balanced_trend": ["G-B-CONTRAST", "G-B-ADVICE"],
    "passage_evaluation": ["G-B-INTRO", "G-B-CONTRAST"],
    "debate_position": ["G-B-INTRO", "G-B-CONTRAST"],
    "acknowledge_emphasize": ["G-B-CONTRAST", "G-B-INTRO"],
    "question_answer": ["G-B-INTRO", "G-B-EMPH"],
    "surface_reexamination": ["G-B-CONTRAST", "G-B-INTRO"],
    "importance_summary": ["G-B-INTRO", "G-B-EMPH"],
    "example_text": ["G-B-EXAMPLE"], "contrast_text": ["G-B-CONTRAST"],
    "causal_mechanism": ["G-B-CAUSE"],
    "concession_rebuttal": ["G-B-CONTRAST", "G-B-CAUSE"],
    "individual_social_text": ["G-B-EFFECT", "G-B-VALUE"],
    "balanced_position": ["G-B-CONTRAST", "G-B-CONCLUSION"],
    "joint_action": ["G-B-ADVICE", "G-B-CONCLUSION"],
    "future_relevance": ["G-B-TREND", "G-B-CONCLUSION"],
    "informed_choice": ["G-B-CONTRAST", "G-B-ADVICE"],
}


def main():
    ex = json.loads(EXPR_PATH.read_text(encoding="utf-8"))
    bank = json.loads(BANK_PATH.read_text(encoding="utf-8"))
    ref_group = {}
    all_ids = []
    for group in ex.get("expression_groups", []):
        for index, item in enumerate(group.get("items", []), 1):
            eid = item.get("id") or "EX-%s-%03d" % (group["id"], index)
            item["id"] = eid
            ref_group[eid] = group["id"]
            all_ids.append(eid)
    if len(all_ids) != 176 or len(set(all_ids)) != 176:
        raise SystemExit("词条基线异常：应为 176 个唯一 ID")

    for block in bank.get("build_blocks", []):
        variants = block.get("variants") or ([block.get("variant")] if block.get("variant") else [])
        groups = []
        for variant in variants:
            for gid in BASE.get((variant, block.get("position")), []) + STRATEGY.get(block.get("strategy"), []):
                if gid not in groups:
                    groups.append(gid)
        refs = []
        for eid in all_ids:
            if ref_group[eid] in groups and eid not in refs:
                refs.append(eid)
        block["expression_refs"] = refs

    mapped = {eid for b in bank.get("build_blocks", []) for eid in b.get("expression_refs", [])}
    missing = sorted(set(all_ids) - mapped)
    if missing:
        raise SystemExit("存在未映射词条：" + ", ".join(missing))
    bad_refs = sorted({eid for b in bank.get("build_blocks", []) for eid in b.get("expression_refs", []) if eid not in ref_group})
    if bad_refs:
        raise SystemExit("存在无效引用：" + ", ".join(bad_refs))

    ex["schema_version"] = "3.1"
    bank["schema_version"] = "3.1"
    bank["expression_integration"] = {
        "version": "1.0", "expression_count": 176, "group_count": 22,
        "mapped_expression_count": len(mapped), "mapping_rule": "variant + position + strategy",
        "note_zh": "词条是可选表达，不替代段落骨架；Minutes 无专属组时保持为空。",
        "updated_at": "2026-11-28",
    }
    EXPR_PATH.write_text(json.dumps(ex, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    BANK_PATH.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    linked = sum(bool(b.get("expression_refs")) for b in bank.get("build_blocks", []))
    print("高级表达接入完成：词条 %d / 分组 %d / 覆盖 %d；关联骨架 %d / %d" % (
        len(all_ids), len(ex.get("expression_groups", [])), len(mapped), linked, len(bank.get("build_blocks", []))))


if __name__ == "__main__":
    main()
