#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""句型库分类迁移（v1.9.0，幂等可重复执行）。

给 data/sentence_bank.json 的全部 sentence_patterns 逐条补充：
- category  二级写作功能分类（按 function_zh 映射；未命中 → 待整理）
- subcategory 保留原 function_zh 作为三级细分（不新增数据，只是换个字段视角）
- difficulty 难度（core 考研核心 / advanced 进阶 / ielts 雅思可借鉴）

规则：
- 幂等：已有 category 字段的条目跳过（--force 可强制重算）。
- 不删除任何原有字段（id/section/function_zh/pattern/example/... 原样保留）。
- 未匹配的 function_zh 归入「待整理」，绝不丢弃。

用法：python scripts/upgrade_sentence_bank.py [--force]
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "sentence_bank.json"

# ---- 二级分类映射（function_zh → category），按 section 区分 ----
MAP_A = {
    "开头说明目的": "开头与写信目的", "建议信开头": "开头与写信目的", "说明写信目的": "开头与写信目的",
    "说明写信目的（正式）": "开头与写信目的", "公告说明目的": "开头与写信目的",
    "次要目的（客套礼节）": "开头与写信目的", "回复信背景提要": "开头与写信目的",
    "邀请开头": "开头与写信目的", "活动主题目的": "开头与写信目的", "活动目的": "开头与写信目的",
    "主体段架构": "开头与写信目的",
    "委婉建议": "建议与请求", "明确建议": "建议与请求", "建议/推荐": "建议与请求",
    "建议分点": "建议与请求", "礼貌请求": "建议与请求", "提出需求": "建议与请求",
    "活动信息": "邀请与活动", "活动注意事项": "邀请与活动",
    "推荐核心句": "推荐与通知", "推荐理由": "推荐与通知", "突出独特性": "推荐与通知",
    "说明知名度/好处": "推荐与通知", "通知核心句": "推荐与通知",
    "表达感谢": "感谢与道歉", "感谢（虚拟语气）": "感谢与道歉",
    "期待回复": "结尾与期待", "期待回复（需回信）": "结尾与期待",
    "表达期望（无需回信）": "结尾与期待", "礼貌结尾": "结尾与期待",
}

MAP_B = {
    "图画描述": "描述图画与图表", "图表描述": "描述图画与图表", "图画总起（让步）": "描述图画与图表",
    "图表总起": "描述图画与图表", "细节聚焦": "描述图画与图表", "趋势揭示": "描述图画与图表",
    "现象引入": "引入主题与寓意", "寓意揭示": "引入主题与寓意",
    "过渡": "引入主题与寓意", "过渡引出论述": "引入主题与寓意",
    "原因分析": "分析原因", "原因分析（偏好多样性）": "分析原因", "原因分析（社交媒体）": "分析原因",
    "举例论证": "论证展开", "个人成长论证": "论证展开", "个人层面论证": "论证展开",
    "社会发展论证": "论证展开", "社会层面论证": "论证展开", "反面论证": "论证展开",
    "群体行为": "论证展开", "强调句": "论证展开", "强调重要性": "论证展开",
    "倒装强调重要性": "论证展开", "让步倒装": "论证展开",
    "建议措施": "提出建议", "个人建议": "提出建议",
    "总结": "总结与展望", "总结（图表）": "总结与展望", "结论+措施": "总结与展望",
    "结论倒装": "总结与展望", "展望": "总结与展望", "展望（the more 句型）": "总结与展望",
    "展望升华（图表）": "总结与展望",
}

MAP_COMMON = {
    "not only 倒装": "倒装与强调", "倒装强调": "倒装与强调", "否定倒装": "倒装与强调",
    "状语倒装": "倒装与强调", "让步倒装 + 省略关系代词定语从句": "倒装与强调",
    "委婉建议": "建议与表达观点", "提出建议": "建议与表达观点",
    "条件+建议": "建议与表达观点", "原因/条件": "建议与表达观点",
    "of + 名词结构": "名词化与说明好处", "说明好处": "名词化与说明好处",
}

# ---- 难度规则 ----
ADVANCED_MARKS = ("倒装", "虚拟", "the more", "not only", "of + ", "强调")
IELTS_MARKS = ("雅思",)


def pick_difficulty(p):
    text = "%s %s" % (p.get("function_zh", ""), p.get("pattern", ""))
    if any(m in text for m in IELTS_MARKS):
        return "ielts"
    if any(m in text for m in ADVANCED_MARKS):
        return "advanced"
    return "core"


def category_of(p):
    fn = p.get("function_zh", "")
    if p.get("section") == "A":
        return MAP_A.get(fn, "待整理")
    if p.get("section") == "B":
        return MAP_B.get(fn, "待整理")
    return MAP_COMMON.get(fn, "待整理")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="已有 category 的条目也重算")
    args = ap.parse_args()

    data = json.loads(BANK.read_text(encoding="utf-8"))
    pats = data.get("sentence_patterns", [])
    changed, skipped, pending = 0, 0, []
    for p in pats:
        if p.get("category") and not args.force:
            skipped += 1
            continue
        p["category"] = category_of(p)
        if not p.get("difficulty"):
            p["difficulty"] = pick_difficulty(p)
        if p["category"] == "待整理":
            pending.append("%s|%s" % (p.get("id"), p.get("function_zh")))
        changed += 1

    BANK.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print("句型总数：%d | 本次写入：%d | 已有跳过：%d | 待整理：%d" % (len(pats), changed, skipped, len(pending)))
    for sec in ("A", "B", "通用"):
        cats = Counter(p.get("category") for p in pats if p.get("section") == sec)
        print("--- %s ---" % sec)
        for c, n in sorted(cats.items(), key=lambda x: -x[1]):
            print("   %-14s %d" % (c, n))
    dif = Counter(p.get("difficulty") for p in pats)
    print("难度分布:", dict(dif))
    if pending:
        print("未归类清单（须人工归入，不得丢弃）：")
        for x in pending:
            print("   ", x)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
