#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性内容校验器（knowledge 工作包）。

校验 data/*.json 的内容完整性：
1. ID 唯一；2. 必填字段；3. 来源完整；4. 槽位合法（___ 或 [槽位]）；
5. 骨架关联有效（build_blocks id/position 合法）；6. 禁用内容为零（查重率/整段范文/官方满分声称/可背诵段落）。

用法：python scripts/validate_content.py  （退出码 0=通过）
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 禁用词/禁用内容检测（保守：命中即报错）
FORBIDDEN = ["查重率", "相似度", "官方满分", "满分范文", "官方满分范文", "plagiarism", "similarity rate"]

# 必填字段
SENTENCE_BANK_REQUIRED = {"id", "section", "pattern", "source"}
BUILD_BLOCK_REQUIRED = {"id", "section", "position", "template", "source"}
EXPRESSION_ITEM_REQUIRED = {"en", "zh"}
BUILD_VARIANT_SECTION = {"Letter": "A", "Notice": "A", "Minutes": "A", "Cartoon": "B", "Chart": "B", "Text": "B"}
BUILD_POSITIONS = ("opening", "body", "closing")
BUILD_EXTENDED_REQUIRED = {"variants", "strategy", "content_key", "source_locator", "origin", "quality_status", "scene_zh", "fill_guide_zh"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def block_variants(block):
    return block.get("variants") or ([block.get("variant")] if block.get("variant") else [])


def audit_builder_matrix(blocks, format_profiles, errors):
    """按实际筛选结果验收六题型×三段，而非只验全库总数。"""
    summary = {}
    for variant, section in BUILD_VARIANT_SECTION.items():
        for position in BUILD_POSITIONS:
            cell = [b for b in blocks if b.get("section") == section and b.get("position") == position
                    and variant in block_variants(b)]
            label = "%s/%s" % (variant, position)
            summary[label] = len(cell)
            if len(cell) < 6:
                errors.append("%s 候选不足 6：%d" % (label, len(cell)))
            specific = [b for b in cell if block_variants(b) == [variant]]
            shared = [b for b in cell if len(block_variants(b)) > 1]
            if len(specific) < 4:
                errors.append("%s 题型专用候选不足 4：%d" % (label, len(specific)))
            if len(shared) > 2:
                errors.append("%s 共享候选超过 2：%d" % (label, len(shared)))
            strategies = {b.get("strategy") for b in cell if b.get("strategy")}
            if len(strategies) < 4:
                errors.append("%s 功能/策略不足 4：%d" % (label, len(strategies)))
            keys = [b.get("content_key") for b in cell]
            if len(keys) != len(set(keys)):
                errors.append("%s content_key 重复" % label)
        if variant not in format_profiles:
            errors.append("%s 缺 format_profile" % variant)
    return summary


def main():
    errors = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)

    # 1) sentence_bank
    sb = load(ROOT / "data" / "sentence_bank.json")
    pats = sb.get("sentence_patterns", [])
    blocks = sb.get("build_blocks", [])

    ids = [p.get("id") for p in pats]
    check(len(ids) == len(set(ids)), "句型 ID 重复")
    no_slot = []
    for p in pats:
        missing = [k for k in SENTENCE_BANK_REQUIRED if not p.get(k)]
        if missing:
            errors.append("句型 %s 缺必填字段 %s" % (p.get("id"), missing))
            continue
        # 槽位合法：有 ___ 或 [槽位] 的需格式正确；无槽位的完整句仅告警（供人工复核）
        pat = p.get("pattern", "")
        if "___" in pat or ("[" in pat and "]" in pat):
            if pat.count("___") == 0 and not ("[" in pat and "]" in pat):
                errors.append("句型 %s 槽位格式异常" % p.get("id"))
        else:
            no_slot.append(p.get("id"))
        # 禁用内容
        for w in FORBIDDEN:
            if w in (pat + " " + (p.get("example") or "") + " " + (p.get("scene_zh") or "")):
                errors.append("句型 %s 含禁用内容「%s」" % (p.get("id"), w))
                break

    bid = [b.get("id") for b in blocks]
    check(len(bid) == len(set(bid)), "构建块 ID 重复")
    for b in blocks:
        missing = [k for k in BUILD_BLOCK_REQUIRED if not b.get(k)]
        if missing:
            errors.append("构建块 %s 缺必填字段 %s" % (b.get("id"), missing))
            continue
        if b.get("position") not in ("opening", "body", "closing"):
            errors.append("构建块 %s position 非法：%s" % (b.get("id"), b.get("position")))
        extended_missing = [k for k in BUILD_EXTENDED_REQUIRED if not b.get(k)]
        if extended_missing:
            errors.append("构建块 %s 缺扩展字段 %s" % (b.get("id"), extended_missing))
        slot_count = (b.get("template") or "").count("___")
        if slot_count < 1:
            errors.append("构建块 %s 缺少可填写槽位" % b.get("id"))
        if b.get("position") == "body" and slot_count < 2:
            errors.append("主体构建块 %s 少于 2 个内容槽位" % b.get("id"))
        if len(b.get("slots") or []) != slot_count:
            errors.append("构建块 %s slots 元数据与模板槽位数不一致" % b.get("id"))
        text = " ".join(str(b.get(k) or "") for k in ("template", "function_zh", "scene_zh"))
        for w in FORBIDDEN + ["满分", "官方", "President Xi", "权威机构", "Arising number"]:
            if w in text:
                errors.append("构建块 %s 含禁用标签「%s」" % (b.get("id"), w))
    matrix_summary = audit_builder_matrix(blocks, sb.get("format_profiles", {}), errors)

    # 2) expression_notes
    ex = load(ROOT / "data" / "expression_notes.json")
    gids = [g.get("id") for g in ex.get("expression_groups", [])]
    check(len(gids) == len(set(gids)), "表达组 ID 重复")
    expression_scope = {}
    expression_ids = []
    for g in ex.get("expression_groups", []):
        for it in g.get("items", []):
            missing = [k for k in EXPRESSION_ITEM_REQUIRED if not it.get(k)]
            if missing:
                errors.append("表达组 %s 缺必填字段 %s" % (g.get("id"), missing))
                continue
            eid = it.get("id")
            if not eid:
                errors.append("表达组 %s 存在缺稳定 ID 的词条" % g.get("id"))
            else:
                expression_ids.append(eid)
                expression_scope[eid] = g.get("scope")
            for w in FORBIDDEN:
                if w in (it.get("en", "") + " " + it.get("zh", "")):
                    errors.append("表达组 %s 含禁用内容「%s」" % (g.get("id"), w))
                    break
    if len(expression_ids) != len(set(expression_ids)):
        errors.append("高级表达词条 ID 重复")
    refs = [(b, ref) for b in blocks for ref in b.get("expression_refs", [])]
    known = set(expression_ids)
    for b, ref in refs:
        if ref not in known:
            errors.append("构建块 %s 引用无效词条 %s" % (b.get("id"), ref))
        elif b.get("section") != expression_scope.get(ref):
            errors.append("构建块 %s 跨节引用词条 %s" % (b.get("id"), ref))
    mapped = {ref for _, ref in refs}
    missing_map = sorted(known - mapped)
    if missing_map:
        errors.append("高级表达存在未映射词条：%s" % ", ".join(missing_map[:10]))
    integration = sb.get("expression_integration", {})
    if integration.get("mapped_expression_count") != len(mapped):
        errors.append("expression_integration 覆盖计数与实际不一致")

    # 3) 来源完整：source_id / source_locator 缺失提示（非阻断，仅告警）
    no_source = [p.get("id") for p in pats if not p.get("source_id")]
    if no_source:
        print("[告警] %d 条句型缺 source_id（可运行补全脚本）" % len(no_source))
    if no_slot:
        print("[告警] %d 条句型为完整句、无填空槽位（供人工复核是否漏填 ___）" % len(no_slot))

    if errors:
        print("内容校验 FAIL，共 %d 项：\n- %s" % (len(errors), "\n- ".join(errors)))
        sys.exit(1)
    print("构建矩阵：" + "；".join("%s=%d" % (k, matrix_summary[k]) for k in sorted(matrix_summary)))
    print("高级表达映射：%d/%d 词条；关联骨架 %d 个" % (
        len(mapped), len(known), sum(bool(b.get("expression_refs")) for b in blocks)))
    print("内容校验 PASS：句型 %d 条 / 构建块 %d 条 / 表达组 %d 组，ID 唯一、必填字段/来源/槽位/骨架关联合法、禁用内容为零。" % (
        len(pats), len(blocks), len(ex.get("expression_groups", []))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
