#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""knowledge 元信息补齐（幂等）：给句型库/表达库补 content_key / source_id / source_locator / status。

- content_key：归一化 pattern 指纹（去槽位/标点/小写），用于同骨架关联。
- source_id：来源唯一标识；source_locator：来源内定位（当前统一 "0"，待人工细化）。
- status：内容状态，存量内容标记 approved，供未来新增内容先入 candidate。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SOURCE_ID_MAP = {
    "deepseek对话-u9xlbhlqw": "deepseek-u9xlbhlqw",
    "作文PDF-Monkey讲义": "pdf-monkey",
    "作文PDF-27考研小作文模板": "pdf-27",
    "作文PDF-大作文一页纸": "pdf-big27",
    "既往练习对话": "dialogue-practice",
    "项目补充": "project-original",
    "project-original": "project-original",
}


def content_key(pattern):
    s = re.sub(r"\[[^\]]*\]", "___", pattern or "")
    s = re.sub(r"___+", "___", s)
    s = re.sub(r"[^a-zA-Z0-9_]+", " ", s.lower()).strip()
    return s


def source_meta(src):
    return SOURCE_ID_MAP.get(src, src or "unknown"), "0"


def main():
    changed = 0

    # 1) sentence_bank
    p = ROOT / "data" / "sentence_bank.json"
    sb = json.loads(p.read_text(encoding="utf-8"))
    for x in sb.get("sentence_patterns", []):
        if "content_key" not in x:
            x["content_key"] = content_key(x.get("pattern"))
        if "source_id" not in x:
            x["source_id"], x["source_locator"] = source_meta(x.get("source", ""))
        if "status" not in x:
            x["status"] = "approved"
        changed += 1
    for b in sb.get("build_blocks", []):
        if "content_key" not in b:
            b["content_key"] = content_key(b.get("template"))
        if "source_id" not in b:
            b["source_id"], b["source_locator"] = source_meta(b.get("source", ""))
        if "status" not in b:
            b["status"] = "approved"
        changed += 1
    sb["schema_version"] = "2.1"
    p.write_text(json.dumps(sb, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2) expression_notes
    p2 = ROOT / "data" / "expression_notes.json"
    ex = json.loads(p2.read_text(encoding="utf-8"))
    for g in ex.get("expression_groups", []):
        for it in g.get("items", []):
            if "content_key" not in it:
                it["content_key"] = content_key(it.get("en"))
            if "source_id" not in it:
                it["source_id"], it["source_locator"] = source_meta(g.get("source", ""))
            if "status" not in it:
                it["status"] = "approved"
            changed += 1
    p2.write_text(json.dumps(ex, ensure_ascii=False, indent=2), encoding="utf-8")

    print("元信息补齐 %d 条（content_key/source_id/source_locator/status）；sentence_bank schema 2.0→2.1" % changed)


if __name__ == "__main__":
    main()
