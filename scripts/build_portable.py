#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成单文件便携版 HTML（内嵌数据 + localStorage + 前端直连外部 API）。

产物：便携版/考研写作工具-便携版.html（双击即用，file:// 打开）。
原理：把主应用 index.html + style.css + app.js（去掉 fetch 版 api/post）内嵌，
      用 scripts/portable_runtime.js 提供「数据路由 + localStorage + 本地批改 + 模型直连」，
      并把题库/范文/模板库/句型库/表达/主题词/playbook/rubric 等全部数据内嵌为 window.EMBEDDED。

注意：本脚本只读主应用与数据库，不改动任何源文件；仅写入便携版 HTML。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

import db  # noqa: E402
import server  # noqa: E402


def _list(cur):
    return [dict(r) for r in cur.fetchall()]


def build_trends(questions):
    rows = [q for q in questions if q.get("topic_zh")]
    by_year = {}
    for r in rows:
        by_year.setdefault(r["year"], {})[r["section"]] = r["topic_zh"]
    years = [{"year": y, "A": v.get("A"), "B": v.get("B")} for y, v in sorted(by_year.items(), reverse=True)]
    clusters_def = {
        "坚持与奋斗": ["坚持", "奋斗", "毅力", "爬", "京剧"],
        "文化与传承": ["文化", "传统", "龙舟", "京剧", "国粹"],
        "科技与网络": ["手机", "网络", "互联网", "科技", "信息", "智能"],
        "教育与学习": ["读书", "学习", "教育", "讲座", "课程", "选课"],
        "家庭与责任": ["父", "母", "家庭", "赡养", "老人", "责任"],
        "环保与健康": ["环境", "污染", "健身", "健康", "公园", "低碳"],
    }
    clusters = []
    for name, keys in clusters_def.items():
        hit = [r["year"] for r in rows if any(k in (r["topic_zh"] or "") for k in keys)]
        if hit:
            clusters.append({"name": name, "count": len(hit), "years": sorted(set(hit), reverse=True)})
    clusters.sort(key=lambda x: (-x["count"], x["name"]))
    return {
        "dialogue_trend": server.load_knowledge_file().get("topic_trend_from_dialogue", []),
        "bank_by_year": years,
        "clusters": clusters,
        "note_zh": "趋势按已核实题库（2005—2026）主题词聚类，仅作备考参考。",
    }


def build_key_descriptions(conn, questions):
    kd = _list(conn.execute(
        "SELECT k.id,k.question_id,k.role,k.en_text,k.zh_hint,k.tier,q.year,q.section,q.topic_zh "
        "FROM key_descriptions k LEFT JOIN questions q ON q.id=k.question_id"))
    covered = {k["question_id"] for k in kd if k.get("question_id")}
    # 兜底补全：对没有关键描述的真题，从范文抽取关键句（保证真题关键描述自测覆盖全部真题）
    for q in questions:
        if q["id"] in covered:
            continue
        items = server._local_key_descriptions(conn, q)
        for i, it in enumerate(items):
            kd.append({
                "id": "KD-%s-%d" % (q["id"], i),
                "question_id": q["id"], "role": it["role"],
                "en_text": it.get("en") or it.get("en_text") or "",
                "zh_hint": it.get("zh_hint") or "", "tier": it.get("tier") or "T3",
                "year": q["year"], "section": q["section"], "topic_zh": q.get("topic_zh") or "",
            })
    return kd


def main():
    conn = db.connect()
    questions = _list(conn.execute("SELECT * FROM questions ORDER BY year DESC, section"))
    for r in questions:
        r["essay_count"] = conn.execute("SELECT COUNT(*) FROM essays WHERE question_id=?", (r["id"],)).fetchone()[0]

    essays = _list(conn.execute("SELECT * FROM essays"))
    for e in essays:
        e["review_json"] = server.safe_json(e.get("review_json"), {})
        e["features"] = server.safe_json(e.get("features_json"), []) or []
        e.pop("features_json", None)

    kd = build_key_descriptions(conn, questions)
    tags = _list(conn.execute("SELECT * FROM expression_tags ORDER BY created_at DESC"))
    conn.close()

    # 表达标签库 = 文件 22 组 + 用户新增标签
    knowledge = server.load_knowledge_file()
    groups = list(knowledge.get("expression_groups", []))
    for row in tags:
        groups.append({
            "id": row["id"], "topic_zh": row["topic_zh"], "source": row["source"],
            "items": server.safe_json(row["items_json"], []), "note_zh": row["note_zh"],
            "created_at": row["created_at"], "llm_generated": True,
        })
    knowledge["expression_groups"] = groups
    knowledge.pop("framework", None)

    bank = server.quiz_bank(None)
    sb = server._load_json(server.SENTENCE_BANK_PATH)
    topics_count = len(server._load_json(ROOT / "data" / "topics.json").get("topics", []))

    DATA = {
        "meta": {
            "version": server.APP_VERSION,
            "questions": len(questions), "essays": len(essays), "topics": topics_count,
            "templates": 40, "submissions": 0, "uploads": 0,
            "expression_tags": len(groups), "expressions": sum(len(g.get("items", [])) for g in groups),
            "corrections": len(knowledge.get("corrections", [])),
            "sentence_patterns": len(sb.get("sentence_patterns", [])),
            "build_blocks": len(sb.get("build_blocks", [])),
            "coverage": [2005 + i for i in range(22)], "pipeline_verified_pending": False, "db_path": "",
        },
        "questions": questions,
        "essays": essays,
        "key_descriptions": kd,
        "quiz_bank": {"exercises": bank, "meta": server.quiz_bank_meta(bank)},
        "trends": build_trends(questions),
        "expression_notes": knowledge,
        "sentence_bank": sb,
        "playbook": server._load_json(server.PLAYBOOK_PATH),
        "rubric": server._load_json(ROOT / "data" / "rubric.json"),
        "lexical_tier": server._load_json(ROOT / "data" / "lexical_tier.json"),
        "review_prompt": (ROOT / "prompts" / "review.txt").read_text(encoding="utf-8"),
    }

    # 组装 HTML：全部 CSS/JS 必须内嵌，保证 file:// 单文件可运行
    index_html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "style.css").read_text(encoding="utf-8")
    motion_css = (ROOT / "app" / "static" / "motion.css").read_text(encoding="utf-8")
    appjs = (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
    icons_js = (ROOT / "app" / "static" / "icons.js").read_text(encoding="utf-8")
    charts_js = (ROOT / "app" / "static" / "charts.js").read_text(encoding="utf-8")
    ui_motion_js = (ROOT / "app" / "static" / "ui-motion.js").read_text(encoding="utf-8")
    runtime = (ROOT / "scripts" / "portable_runtime.js").read_text(encoding="utf-8")

    # 1) 替换全部样式外链
    index_html = index_html.replace('<link rel="stylesheet" href="/static/style.css">', '<style>\n' + css + '\n</style>')
    index_html = index_html.replace('<link rel="stylesheet" href="/static/motion.css">', '<style>\n' + motion_css + '\n</style>')

    # 2) 去掉 app.js 顶部的 fetch 版 api/post（由 runtime 提供 window.api/window.post）
    api_def = '''async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({error: '返回不是合法 JSON'}));
  if (!res.ok || data.error) throw new Error(data.error || ('HTTP ' + res.status));
  return data;
}
const post = (path, body) => api(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});'''
    assert api_def in appjs, 'app.js 顶部 api/post 定义文本未匹配，请核对'
    appjs = appjs.replace(api_def, '/* api / post 由便携版运行时提供 */')

    # 3) 替换全部脚本外链为内嵌（EMBEDDED → runtime → 图标/图表 → app.js → 动效控制器）
    for src in ("icons.js", "charts.js", "ui-motion.js"):
        index_html = index_html.replace('<script src="/static/%s"></script>' % src, '')
    embed_js = 'window.EMBEDDED = ' + json.dumps(DATA, ensure_ascii=False) + ';\n'
    inline_scripts = [embed_js, runtime, icons_js, charts_js, appjs, ui_motion_js]
    script_block = '\n'.join('<script>\n' + code + '\n</script>' for code in inline_scripts)
    index_html = index_html.replace('<script src="/static/app.js"></script>', script_block)
    assert '<script src="/static/' not in index_html, '仍有未内嵌的脚本资源'
    assert '<link rel="stylesheet" href="/static/' not in index_html, '仍有未内嵌的样式资源'

    out = ROOT / "便携版" / "考研写作工具-便携版.html"
    out.write_text(index_html, encoding="utf-8")
    size = out.stat().st_size
    print("已生成：%s" % out)
    print("大小：%.1f KB" % (size / 1024))
    print("数据：%d 题 / %d 范文 / %d 关键描述 / %d 题库练习 / %d 句型" % (
        len(questions), len(essays), len(kd), len(bank), len(sb.get("sentence_patterns", []))))


if __name__ == "__main__":
    main()
