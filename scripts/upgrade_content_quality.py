#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.3.0：内容质量修正 + 主题词 7→8 补齐（幂等）。

1. templates TPL025「virtually drips with」→「is replete with」（去浮夸，更稳）。
2. expression_notes G-B-PIC 的 ielts 条「virtually drips with inspiration」→「mirrors a real-life phenomenon」（去浮夸，换高迁移价值的图画→现实桥接方向）。
3. template_playbook theme_words 补第 8 类「公正」，使主题词达到 8 类（quiz 主题词填空 7→8 题）。
可重复执行。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fix_templates():
    p = ROOT / "data" / "templates.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    changed = 0
    for t in d["templates"]:
        if t["id"] == "TPL025" and "drips with" in t.get("pattern", ""):
            t["pattern"] = "The picture is replete with ___ when it comes to ___ ."
            t["example"] = "The picture is replete with inspiration when it comes to how we perceive losses in life."
            t["usage_zh"] = "高级图画引入；replete with 意为『充满、饱含』，后接抽象名词，比 drips with 更自然。"
            changed += 1
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[templates] 修正 %d 条" % changed)


def fix_expressions():
    p = ROOT / "data" / "expression_notes.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    changed = 0
    for g in d["expression_groups"]:
        if g["id"] != "G-B-PIC":
            continue
        for i in g["items"]:
            if "drips with" in i.get("en", ""):
                i["en"] = "The scenario in the picture mirrors a real-life phenomenon in which [现象]."
                i["zh"] = "图中的情景折射出现实中……的现象。"
                i["note"] = "mirror 作动词『折射、反映』，把图画内容与真实社会现象桥接，适合图画作文首段末句或第二段过渡。"
                i["recommended"] = True
                changed += 1
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[expression_notes] 修正 %d 条" % changed)


def add_theme_word():
    p = ROOT / "data" / "template_playbook.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    tw = d["theme_words"]
    names = [v.get("name_zh") for v in tw.get("values", [])]
    if "公正" in names:
        print("[theme_words] 已存在『公正』，跳过")
        return
    tw["values"].append({
        "name_zh": "公正",
        "name_en": "Justice",
        "note_zh": "规则意识、公平竞争与制度信任，适合诚信之外的权利、规则、公平类主题。",
        "phrases": [
            {"en": "uphold fairness and follow due process", "zh": "维护公平并遵循正当程序"},
            {"en": "compete on a level playing field", "zh": "在公平的竞争环境中竞争"},
            {"en": "treat everyone by the same rules", "zh": "用同一套规则对待每个人"},
            {"en": "fair opportunities and equal access to resources", "zh": "公平的机会与平等的资源获取"},
            {"en": "trust in institutions and the rule of law", "zh": "对制度与法治的信任"},
            {"en": "social justice and equal opportunity", "zh": "社会公正与机会均等"},
            {"en": "uphold the rule of law and ensure fair competition", "zh": "坚持法治并确保公平竞争"},
            {"en": "create transparent rules and impartial procedures", "zh": "建立透明的规则与公正的程序"},
            {"en": "narrowing inequality and protecting legitimate rights", "zh": "缩小不平等并保护合法权益"},
            {"en": "strengthening institutional trust and social fairness", "zh": "增强制度信任与社会公平"},
            {"en": "fair competition replaces favoritism and merit is rewarded", "zh": "公平竞争取代了偏袒，才能得到回报"},
            {"en": "the rule of law gains respect and disputes are settled fairly", "zh": "法治获得尊重，纠纷得到公正解决"},
        ],
    })
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[theme_words] 新增第 8 类『公正』")


if __name__ == "__main__":
    fix_templates()
    fix_expressions()
    add_theme_word()
