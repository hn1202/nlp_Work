#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.3.0：句型库分类树化 + 建议碎片合并 + 去重（幂等）。

改动：
1. 给 sentence_patterns 每条补 `group`（4 大类：书信功能 / 大作文功能 / 高级句式 / 建议与请求）。
2. 合并「建议与请求」「建议与表达观点」「提出建议」三个碎片 category 为「建议与请求」一大类，
   并以 `sub` 字段分四小类（委婉建议 / 明确建议 / 条件建议 / 请求与需求）。
3. 删除字面/功能重复条目（SP-B-016、SP-B-017、SP-B-004）。
build_blocks 不动。可重复执行（幂等，按 ID 判断，不重复删除）。
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sentence_bank.json"

# 去重（字面/功能重复，保留更常用或更完整的一条）
DUP_DELETE = {"SP-B-016", "SP-B-017", "SP-B-004"}

# 建议类四小类（sub）
SUGGEST_SUB = {
    "SP-A-003": "委婉建议", "SP-A-034": "委婉建议", "SP-通用-006": "委婉建议",
    "SP-A-004": "明确建议", "SP-A-005": "明确建议", "SP-A-006": "明确建议",
    "SP-B-011": "明确建议", "SP-B-012": "明确建议", "SP-通用-008": "明确建议",
    "SP-通用-009": "条件建议", "SP-通用-010": "条件建议",
    "SP-A-014": "请求与需求", "SP-A-033": "请求与需求",
}
SUGGEST_IDS = set(SUGGEST_SUB)


def group_of(p):
    if p["id"] in SUGGEST_IDS:
        return "建议与请求"
    if p["section"] == "A":
        return "书信功能"
    if p["section"] == "B":
        return "大作文功能"
    return "高级句式"


def category_of(p):
    if p["id"] in SUGGEST_IDS:
        return "建议与请求"
    return p["category"]


def main():
    d = json.loads(SRC.read_text(encoding="utf-8"))
    pats = d["sentence_patterns"]
    out, deleted = [], []
    for p in pats:
        if p["id"] in DUP_DELETE:
            deleted.append(p["id"])
            continue
        p = dict(p)
        p["group"] = group_of(p)
        p["category"] = category_of(p)
        if p["id"] in SUGGEST_IDS:
            p["sub"] = SUGGEST_SUB[p["id"]]
        out.append(p)
    d["sentence_patterns"] = out
    d["schema_version"] = "2.0"
    d["group_note_zh"] = "句型库树结构：group(大类) → category(小类)；「建议与请求」大类下按 sub 分四小类。"
    SRC.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print("原 %d 条 → 现 %d 条；删除 %s" % (len(pats), len(out), deleted or "无"))
    print("group 分布:", dict(Counter(p["group"] for p in out)))
    print("建议 sub 分布:", dict(Counter(p.get("sub") for p in out if p.get("sub"))))


if __name__ == "__main__":
    main()
