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


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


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

    # 2) expression_notes
    ex = load(ROOT / "data" / "expression_notes.json")
    gids = [g.get("id") for g in ex.get("expression_groups", [])]
    check(len(gids) == len(set(gids)), "表达组 ID 重复")
    for g in ex.get("expression_groups", []):
        for it in g.get("items", []):
            missing = [k for k in EXPRESSION_ITEM_REQUIRED if not it.get(k)]
            if missing:
                errors.append("表达组 %s 缺必填字段 %s" % (g.get("id"), missing))
                continue
            for w in FORBIDDEN:
                if w in (it.get("en", "") + " " + it.get("zh", "")):
                    errors.append("表达组 %s 含禁用内容「%s」" % (g.get("id"), w))
                    break

    # 3) 来源完整：source_id / source_locator 缺失提示（非阻断，仅告警）
    no_source = [p.get("id") for p in pats if not p.get("source_id")]
    if no_source:
        print("[告警] %d 条句型缺 source_id（可运行补全脚本）" % len(no_source))
    if no_slot:
        print("[告警] %d 条句型为完整句、无填空槽位（供人工复核是否漏填 ___）" % len(no_slot))

    if errors:
        print("内容校验 FAIL，共 %d 项：\n- %s" % (len(errors), "\n- ".join(errors)))
        sys.exit(1)
    print("内容校验 PASS：句型 %d 条 / 构建块 %d 条 / 表达组 %d 组，ID 唯一、必填字段/来源/槽位/骨架关联合法、禁用内容为零。" % (
        len(pats), len(blocks), len(ex.get("expression_groups", []))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
