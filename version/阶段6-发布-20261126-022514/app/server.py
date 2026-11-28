#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地网页服务：python app/server.py → http://127.0.0.1:8765"""

import json
import mimetypes
import random
import re
import sqlite3
import sys
import time
import traceback
import urllib.parse
import uuid
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import db  # noqa: E402
import analysis  # noqa: E402
import llm  # noqa: E402

PORT = 8765
HOST = "127.0.0.1"
KNOWLEDGE_PATH = ROOT.parent / "data" / "expression_notes.json"
SENTENCE_BANK_PATH = ROOT.parent / "data" / "sentence_bank.json"
SELF_TEST_CHALLENGES = {}
CHALLENGE_TTL = 1800
DRILLS = {}
DRILL_TTL = 1800
CONNECTOR_QUIZ = [
    {"a": "Smartphones bring us convenience.", "b": "they can also isolate people from real contact.",
     "opts": ["Moreover", "However", "Therefore", "For instance"], "ans": "However", "zh": "智能手机带来便利，但也会让人疏离。"},
    {"a": "Practice alone is not enough.", "b": "we should combine it with timely reflection.",
     "opts": ["Nevertheless", "Besides", "As a result", "In other words"], "ans": "Besides", "zh": "仅靠练习不够，还应结合及时反思。"},
    {"a": "He studied the rubric carefully.", "b": "he knew exactly how to structure his essay.",
     "opts": ["Unless", "Even though", "As a result", "In contrast"], "ans": "As a result", "zh": "他仔细研究了评分标准，因此知道如何组织文章。"},
    {"a": "The picture looks simple.", "b": "the symbolic meaning is profound.",
     "opts": ["If", "Because", "Yet", "As long as"], "ans": "Yet", "zh": "图画虽简，寓意深刻。"},
]


def load_knowledge_file():
    return json.loads(KNOWLEDGE_PATH.read_text(encoding="utf-8")) if KNOWLEDGE_PATH.exists() else {}


def expression_groups(conn=None):
    """静态标签库 + 用户通过 API 新增的标签库。"""
    groups = list(load_knowledge_file().get("expression_groups", []))
    if conn is not None:
        for row in conn.execute("SELECT * FROM expression_tags ORDER BY created_at DESC"):
            groups.append({
                "id": row["id"], "topic_zh": row["topic_zh"], "source": row["source"],
                "items": json.loads(row["items_json"]), "note_zh": row["note_zh"],
                "created_at": row["created_at"], "llm_generated": True,
            })
    return groups


def sentence_containing(text, span):
    """把错误片段扩展为所在完整句，供错题本定位。"""
    if not span or span not in text:
        return ""
    start = text.rfind(span)
    left = max([text.rfind(p, 0, start) for p in ".!?。！？\n"] + [-1]) + 1
    ends = [text.find(p, start) for p in ".!?。！？\n" if text.find(p, start) >= 0]
    right = min(ends) + 1 if ends else len(text)
    return text[left:right].strip()


ROLE_ZH = {"opening": "开头", "body": "主体", "closing": "结尾"}


def _local_key_descriptions(conn, q):
    """模型不可用时的回退：从该题公开范文抽取 3 个关键句，仍是可练习的真实行文。"""
    essay = conn.execute("SELECT essay_text FROM essays WHERE question_id=? ORDER BY id LIMIT 1", (q["id"],)).fetchone()
    sents = analysis.sentences(essay["essay_text"]) if essay else []
    sents = [s.strip() for s in sents if 8 <= len(s.split()) <= 32][:3]
    if len(sents) < 3:
        sents = ["In recent years, this issue has aroused wide public concern.",
                 "The picture conveys a meaningful message about real-life choices.",
                 "Only in this way can we make steady progress."]
    roles = ["opening", "body", "closing"]
    hints = {
        "opening": "用一句高级句式点明写信目的或图画主题：%s" % q["topic_zh"],
        "body": "写一句描述该题核心内容的主体句：%s" % q["topic_zh"],
        "closing": "写一句总结升华或表达期待的结尾句：%s" % q["topic_zh"],
    }
    return [{"role": r, "en": s, "zh_hint": hints[r], "tier": "T3"} for r, s in zip(roles, sents)]


def _ensure_key_descriptions(conn):
    """缓存池不足时为一道未覆盖真题生成最高档关键描述。"""
    count = conn.execute("SELECT COUNT(*) FROM key_descriptions").fetchone()[0]
    if count >= 6:
        return
    q = conn.execute(
        "SELECT q.* FROM questions q WHERE q.topic_zh IS NOT NULL "
        "AND q.id NOT IN (SELECT question_id FROM key_descriptions) ORDER BY RANDOM() LIMIT 1").fetchone()
    if not q:
        return
    qd = dict(q)
    data = llm.llm_generate_key_descriptions(db.get_settings(conn), qd)
    items = data.get("items") or _local_key_descriptions(conn, qd)
    for i, item in enumerate(items[:5], 1):
        conn.execute(
            "INSERT OR REPLACE INTO key_descriptions(id,question_id,role,en_text,zh_hint,tier,source,created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            ("KD-%s-%d" % (qd["id"], i), qd["id"], item["role"], item["en"],
             item.get("zh_hint", ""), item.get("tier", "T3"), data.get("engine", "local-rule"), db.now()),
        )
    conn.commit()


def build_challenge(conn):
    """随机抽一道题的高分行文关键描述，给用户写出自己的英文句子。"""
    _ensure_key_descriptions(conn)
    rows = conn.execute(
        "SELECT k.*, q.year, q.section, q.topic_zh FROM key_descriptions k "
        "LEFT JOIN questions q ON q.id=k.question_id").fetchall()
    if not rows:
        raise ValueError("题库为空，无法生成自测题")
    row = random.choice(rows)
    role = row["role"]
    cid = uuid.uuid4().hex[:10]
    challenge = {
        "id": cid,
        "kind": "key_description",
        "role": role,
        "prompt_zh": str(row["zh_hint"] or "").strip()
                     or ("写出该题%s的一句高分段英文描述：%s" % (ROLE_ZH.get(role, "主体"), row["topic_zh"] or "")),
        "hint": "%s 年 %s 节 · %s关键描述 · %s" % (
            row["year"] or "", "小作文" if row["section"] == "A" else "大作文",
            ROLE_ZH.get(role, "主体"), row["tier"] or ""),
        "topic_zh": row["topic_zh"] or "",
        "question_id": row["question_id"],
        "description_id": row["id"],
        "references": [row["en_text"]],
        "created_at": time.time(),
    }
    SELF_TEST_CHALLENGES[cid] = challenge
    for key, val in list(SELF_TEST_CHALLENGES.items()):
        if time.time() - val.get("created_at", 0) > CHALLENGE_TTL:
            SELF_TEST_CHALLENGES.pop(key, None)
    public = {k: v for k, v in challenge.items() if k != "created_at"}
    return public


def _drill_pool(conn):
    """从已批改作文的真实错误构建改错题池。"""
    items = []
    for row in conn.execute("SELECT essay_text,stage_b FROM submissions WHERE stage_b IS NOT NULL ORDER BY id DESC LIMIT 60"):
        try:
            for e in json.loads(row["stage_b"]).get("error_list", []):
                span = str(e.get("span") or "").strip()
                if not span:
                    continue
                items.append({
                    "span": span, "correction": e.get("correction"), "error_type": e.get("error_type"),
                    "sentence": sentence_containing(row["essay_text"], span), "reason_zh": e.get("reason_zh"),
                })
        except Exception:
            continue
    return items


def build_drill(conn):
    pool = _drill_pool(conn)
    did = uuid.uuid4().hex[:10]
    if pool and random.random() < 0.7:
        it = random.choice(pool)
        drill = {
            "id": did, "kind": "correct", "error_type": it["error_type"],
            "prompt_zh": "请把下面句子中的错误改正确，只写改后的完整句子。\n原句：%s\n错误片段：%s" % (it["sentence"] or it["span"], it["span"]),
            "references": [it["correction"] or ""], "sample_count": len(pool), "created_at": time.time(),
            "span": it["span"],
        }
    else:
        q = random.choice(CONNECTOR_QUIZ)
        drill = {
            "id": did, "kind": "connector", "error_type": "cohesion",
            "prompt_zh": "选择合适的连接词使两句连贯：%s ___ %s" % (q["a"], q["b"]),
            "options": q["opts"], "answer": q["ans"], "zh": q["zh"],
            "references": [], "sample_count": len(pool), "created_at": time.time(),
        }
    DRILLS[did] = drill
    for key, val in list(DRILLS.items()):
        if time.time() - val.get("created_at", 0) > DRILL_TTL:
            DRILLS.pop(key, None)
    return {k: v for k, v in drill.items() if k not in ("created_at", "answer", "span")}


def f1_analysis(q):
    section = q["section"]
    prompt = q.get("prompt_text") or ""
    if section == "A":
        points = []
        for line in prompt.splitlines():
            line = line.strip()
            if re.match(r"^\d\)", line) or "Write a letter" in line or "write a" in line.lower():
                points.append(line[:120])
        points += ["说明写信/通知目的", "覆盖全部信息点", "使用恰当格式与语域", "以 Li Ming 署名"]
        return {
            "task_type": q["task_type"],
            "core_message_zh": q.get("topic_zh") or "完成应用文写作任务",
            "required_points": list(dict.fromkeys(points))[:6],
            "deviation_traps": [
                {"direction": "遗漏信息点", "reason": "小作文按要点给分，漏点直接压档"},
                {"direction": "格式错误", "reason": "通知/信件格式与署名是硬性要求"},
            ],
            "outline_check": [],
        }
    return {
        "task_type": q["task_type"],
        "core_message_zh": q.get("topic_zh") or "描述图画并阐释寓意",
        "required_points": ["简要描述图画内容", "指出图画寓意", "给出评论或建议", "论证层次清晰"],
        "deviation_traps": [
            {"direction": "只描述不阐释", "reason": "缺少寓意指向，内容项不完整"},
            {"direction": "脱离图画的泛泛议论", "reason": "与题目核心信息脱节"},
            {"direction": "照搬题干句子", "reason": "合规校验会标记连续 8 词照搬"},
        ],
        "outline_check": [],
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[app] " + (fmt % args) + "\n")

    # ---------- helpers ----------
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body_json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    # ---------- routing ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path, qs = parsed.path, urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/":
                return self.send_file(ROOT / "index.html")
            if path.startswith("/static/"):
                rel = path[len("/static/"):]
                return self.send_file((ROOT / "static" / rel).resolve())
            if path == "/api/health":
                return self.send_json({"status": "OK", "host": HOST, "port": PORT})
            if path == "/api/sentence-bank":
                data = json.loads(SENTENCE_BANK_PATH.read_text(encoding="utf-8")) if SENTENCE_BANK_PATH.exists() else {}
                return self.send_json(data)
            if path == "/api/knowledge":
                conn = db.connect()
                try:
                    data = load_knowledge_file()
                    data["expression_groups"] = expression_groups(conn)
                    data.pop("framework", None)
                    return self.send_json(data)
                finally:
                    conn.close()
            conn = db.connect()
            if path == "/api/dashboard":
                total = conn.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
                completed = conn.execute("SELECT COUNT(*) FROM submissions WHERE status='completed'").fetchone()[0]
                drills = [json.loads(r["feedback_json"] or "{}") for r in conn.execute("SELECT feedback_json FROM practice_attempts WHERE kind='drill'")]
                pending = sum(1 for f in drills if f.get("mastery") == "待复习")
                mastered = sum(1 for f in drills if f.get("mastery") == "掌握")
                top = [{"error_type": k, "count": v} for k, v in Counter(
                    e.get("error_type") for row in conn.execute("SELECT stage_b FROM submissions WHERE stage_b IS NOT NULL")
                    for e in (json.loads(row["stage_b"]).get("error_list", []) if row["stage_b"] else [])).most_common(3)]
                recent_subs = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,question_id,word_count,status FROM submissions ORDER BY id DESC LIMIT 5"))
                recent_att = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,kind,user_text FROM practice_attempts ORDER BY id DESC LIMIT 5"))
                return self.send_json({
                    "trained": total, "completed": completed, "completion_rate": round(completed / max(1, total) * 100),
                    "drill_pending": pending, "drill_mastered": mastered,
                    "top_errors": top, "recent_submissions": recent_subs, "recent_activity": recent_att,
                })
            m = re.match(r"^/api/essays/([A-Za-z0-9_-]+)/deconstruct$", path)
            if m:
                row = conn.execute("SELECT * FROM essays WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                text = row["essay_text"]
                feats = analysis.extract_features(text)
                by_para = text.split("\n\n")
                paragraphs = []
                for pi, para in enumerate(by_para, 1):
                    sents = [s.strip() for s in analysis.sentences(para) if s.strip()]
                    paragraphs.append({
                        "index": pi,
                        "role": "opening" if pi == 1 else ("closing" if pi == len(by_para) else "body"),
                        "sentences": [{
                            "index": si + 1, "text": s,
                            "features": [f["label"] for f in feats if f.get("span") and f["span"] in s],
                            "cohesive": [w for w in ("However", "Moreover", "Therefore", "On the one hand", "On the other hand", "As a result", "In conclusion", "Furthermore", "Nevertheless") if w in s],
                        } for si, s in enumerate(sents)],
                    })
                return self.send_json({"essay_id": row["id"], "paragraphs": paragraphs})
            if path == "/api/meta":
                return self.send_json({
                    "version": "1.7.0",
                    "questions": conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
                    "essays": conn.execute("SELECT COUNT(*) FROM essays").fetchone()[0],
                    "topics": conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0],
                    "templates": conn.execute("SELECT COUNT(*) FROM template_sentences").fetchone()[0],
                    "submissions": conn.execute("SELECT COUNT(*) FROM submissions").fetchone()[0],
                    "uploads": conn.execute("SELECT COUNT(*) FROM content_store").fetchone()[0],
                    "expression_tags": len(expression_groups(conn)),
                    "expressions": sum(len(g.get("items", [])) for g in expression_groups(conn)),
                    "corrections": len(load_knowledge_file().get("corrections", [])),
                    "sentence_patterns": (len(json.loads(SENTENCE_BANK_PATH.read_text(encoding="utf-8")).get("sentence_patterns", [])) if SENTENCE_BANK_PATH.exists() else 0),
                    "build_blocks": (len(json.loads(SENTENCE_BANK_PATH.read_text(encoding="utf-8")).get("build_blocks", [])) if SENTENCE_BANK_PATH.exists() else 0),
                    "coverage": [2005 + i for i in range(20)],
                    "pipeline_verified_pending": True,
                    "db_path": str(db.DB_PATH),
                })
            if path == "/api/questions":
                section, year, q = qs.get("section", [None])[0], qs.get("year", [None])[0], qs.get("q", [""])[0]
                sql, args = "SELECT * FROM questions WHERE 1=1", []
                if section:
                    sql += " AND section=?"; args.append(section)
                if year:
                    sql += " AND year=?"; args.append(year)
                if q:
                    sql += " AND (topic_zh LIKE ? OR prompt_text LIKE ?)"; args += ["%" + q + "%", "%" + q + "%"]
                sql += " ORDER BY year DESC, section"
                rows = db.rows_to_list(conn.execute(sql, args))
                counts = {r["id"]: conn.execute("SELECT COUNT(*) FROM essays WHERE question_id=?", (r["id"],)).fetchone()[0] for r in rows}
                for r in rows:
                    r["essay_count"] = counts[r["id"]]
                return self.send_json({"questions": rows})
            m = re.match(r"^/api/questions/([A-Za-z0-9_-]+)$", path)
            if m:
                row = conn.execute("SELECT * FROM questions WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                essays = db.rows_to_list(conn.execute("SELECT * FROM essays WHERE question_id=?", (m.group(1),)))
                for e in essays:
                    e["features"] = json.loads(e.get("features_json") or "[]") or analysis.extract_features(e["essay_text"])
                subs = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,essay_text,word_count,status,stage_c FROM submissions "
                    "WHERE question_id=? ORDER BY id DESC", (m.group(1),)))
                for s in subs:
                    try:
                        s["band"] = json.loads(s.get("stage_c") or "{}").get("band")
                    except json.JSONDecodeError:
                        s["band"] = None
                    s.pop("stage_c", None)
                return self.send_json({"question": dict(row), "essays": essays,
                                       "submissions": subs, "f1": f1_analysis(dict(row))})
            if path == "/api/submissions":
                rows = db.rows_to_list(conn.execute("SELECT id,created_at,question_id,section,word_count,status FROM submissions ORDER BY id DESC LIMIT 50"))
                return self.send_json({"submissions": rows})
            m = re.match(r"^/api/submissions/(\d+)$", path)
            if m:
                row = conn.execute("SELECT * FROM submissions WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                data = dict(row)
                for k in ("stage_a", "stage_b", "stage_c", "meta_json"):
                    if data.get(k):
                        try:
                            data[k] = json.loads(data[k])
                        except json.JSONDecodeError:
                            pass
                return self.send_json({"submission": data})
            if path == "/api/compare":
                sid = qs.get("submission_id", [None])[0]
                eid = qs.get("essay_id", [None])[0]
                sub = conn.execute("SELECT * FROM submissions WHERE id=?", (sid,)).fetchone()
                essay = conn.execute("SELECT * FROM essays WHERE id=?", (eid,)).fetchone()
                if not sub or not essay:
                    return self.send_json({"error": "not found"}, 404)
                c = json.loads(sub["stage_c"] or "{}")
                b = json.loads(sub["stage_b"] or "{}")
                return self.send_json({
                    "submission": {"id": sub["id"], "essay_text": sub["essay_text"]},
                    "model_essay": {"id": essay["id"], "essay_text": essay["essay_text"],
                                    "source_name": essay["source_name"], "source_url": essay["source_url"],
                                    "band_claim": essay["band_claim"]},
                    "rubric_quote": c.get("rubric_quote", ""),
                    "band": c.get("band"),
                    "evidence": c.get("evidence", []),
                    "errors": b.get("error_list", []),
                    "features": json.loads(essay["features_json"] or "[]") or analysis.extract_features(essay["essay_text"]),
                })
            if path == "/api/trends":
                knowledge = load_knowledge_file()
                rows = db.rows_to_list(conn.execute("SELECT year,section,topic_zh FROM questions WHERE topic_zh IS NOT NULL ORDER BY year,section"))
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
                return self.send_json({
                    "dialogue_trend": knowledge.get("topic_trend_from_dialogue", []),
                    "bank_by_year": years,
                    "clusters": clusters,
                    "note_zh": "趋势按已核实题库主题词聚类，仅作备考参考；2025 年信息来自既往对话，未写入真题表。",
                })
            if path == "/api/error-book":
                knowledge = load_knowledge_file()
                groups, items = {}, []
                for row in conn.execute("SELECT id,created_at,question_id,essay_text,stage_b FROM submissions WHERE stage_b IS NOT NULL ORDER BY id DESC"):
                    try:
                        errs = json.loads(row["stage_b"]).get("error_list", [])
                    except (json.JSONDecodeError, AttributeError):
                        continue
                    for e in errs:
                        span = str(e.get("span") or "")
                        etype = str(e.get("error_type") or "grammar_issue")
                        groups[etype] = groups.get(etype, 0) + 1
                        items.append({
                            "submission_id": row["id"], "question_id": row["question_id"],
                            "created_at": row["created_at"], "id": e.get("id"),
                            "error_type": etype, "dimension": e.get("dimension"),
                            "severity": e.get("severity"), "span": span,
                            "sentence": sentence_containing(row["essay_text"], span),
                            "correction": e.get("correction"), "reason_zh": e.get("reason_zh"),
                        })
                ranking = [{"error_type": k, "count": v} for k, v in sorted(groups.items(), key=lambda x: (-x[1], x[0]))]
                return self.send_json({"ranking": ranking, "items": items,
                                       "static_corrections": knowledge.get("corrections", []),
                                       "note_zh": "错题本仅收集你本地上传并经批改暴露的错误句；示例纠错来自既往练习对话。"})
            if path == "/api/self-test/history":
                rows = conn.execute(
                    "SELECT id,created_at,user_text,topic_id,feedback_json FROM practice_attempts "
                    "WHERE kind='self_test' ORDER BY id DESC LIMIT 30")
                history = []
                for row in rows:
                    fb = json.loads(row["feedback_json"] or "{}")
                    history.append({
                        "id": row["id"], "created_at": row["created_at"],
                        "description_id": row["topic_id"], "user_text": row["user_text"],
                        "prompt_zh": fb.get("prompt_zh", ""), "role": fb.get("role", ""),
                        "feedback": fb,
                    })
                return self.send_json({"history": history})
            if path == "/api/self-test/challenge":
                return self.send_json({"challenge": build_challenge(conn)})
            if path == "/api/drill":
                return self.send_json({"drill": build_drill(conn)})
            if path == "/api/drill/history":
                rows = conn.execute(
                    "SELECT id,created_at,topic_id,user_text,feedback_json FROM practice_attempts "
                    "WHERE kind='drill' ORDER BY id DESC LIMIT 30")
                return self.send_json({"history": [dict(r, feedback=json.loads(r["feedback_json"] or "{}")) for r in rows]})
            if path == "/api/topics":
                section = qs.get("section", [None])[0]
                rows = db.rows_to_list(conn.execute("SELECT * FROM topics WHERE section=? ORDER BY id", (section or "A",)))
                for r in rows:
                    r["keywords_en"] = json.loads(r["keywords_en"] or "[]")
                return self.send_json({"topics": rows})
            if path == "/api/topics/random":
                section = qs.get("section", ["A"])[0]
                rows = db.rows_to_list(conn.execute("SELECT * FROM topics WHERE section=?", (section,)))
                pick = random.choice(rows)
                pick["keywords_en"] = json.loads(pick["keywords_en"] or "[]")
                return self.send_json({"topic": pick})
            m = re.match(r"^/api/topics/([A-Za-z0-9_-]+)$", path)
            if m:
                row = conn.execute("SELECT * FROM topics WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                attempts = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,user_text FROM practice_attempts WHERE topic_id=? ORDER BY id DESC LIMIT 20", (m.group(1),)))
                data = dict(row)
                data["keywords_en"] = json.loads(data["keywords_en"] or "[]")
                return self.send_json({"topic": data, "history": attempts})
            if path == "/api/templates/custom":
                rows = conn.execute("SELECT id,name,section,variant,updated_at FROM template_custom ORDER BY updated_at DESC").fetchall()
                return self.send_json({"templates": db.rows_to_list(rows)})
            m = re.match(r"^/api/templates/custom/([A-Za-z0-9_-]+)$", path)
            if m:
                row = conn.execute("SELECT * FROM template_custom WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                data = dict(row)
                data["slots"] = json.loads(data["slots_json"] or "{}")
                data["versions"] = json.loads(data["versions_json"] or "[]")
                data["variables"] = json.loads(data["variables_json"] or "{}")
                return self.send_json(data)
            if path == "/api/templates":
                func = qs.get("function", [None])[0]
                sql = "SELECT * FROM template_sentences"
                args = []
                if func:
                    sql += " WHERE function_en=?"; args.append(func)
                return self.send_json({"templates": db.rows_to_list(conn.execute(sql, args))})
            if path == "/api/weakness":
                ranking = []
                uploads = conn.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
                for row in conn.execute("SELECT stage_b FROM submissions WHERE stage_b IS NOT NULL"):
                    try:
                        for e in json.loads(row["stage_b"]).get("error_list", []):
                            ranking.append(e.get("error_type"))
                    except (json.JSONDecodeError, AttributeError):
                        continue
                top = [{"error_type": k, "count": v} for k, v in Counter(ranking).most_common()]
                settings = db.get_settings(conn)
                summary = llm.llm_weakness(settings, top, uploads)
                return self.send_json({"frequency_ranking": top, "summary": summary,
                                       "llm_configured": llm.configured(settings)})
            if path == "/api/export":
                settings = db.get_settings(conn)
                if settings.get("api_key"):
                    settings["api_key"] = ""
                return self.send_json({
                    "schema_version": "1.7.0", "exported_at": db.now(),
                    "submissions": db.rows_to_list(conn.execute("SELECT * FROM submissions ORDER BY id")),
                    "practice_attempts": db.rows_to_list(conn.execute("SELECT * FROM practice_attempts ORDER BY id")),
                    "expression_tags": db.rows_to_list(conn.execute("SELECT * FROM expression_tags ORDER BY id")),
                    "key_descriptions": db.rows_to_list(conn.execute("SELECT * FROM key_descriptions ORDER BY id")),
                    "template_custom": db.rows_to_list(conn.execute("SELECT * FROM template_custom ORDER BY id")),
                    "settings": settings,
                })
            if path == "/api/settings":
                settings = db.get_settings(conn)
                settings["configured"] = llm.configured(settings)
                settings["api_key"] = ("*" * 8 + settings["api_key"][-4:]) if settings.get("api_key") else ""
                return self.send_json({"settings": settings})
            if path == "/api/uploads":
                rows = db.rows_to_list(conn.execute("SELECT id,created_at,kind,length(raw_json) AS size FROM content_store ORDER BY id DESC LIMIT 100"))
                return self.send_json({"uploads": rows})
            return self.send_json({"error": "unknown endpoint", "path": path}, 404)
        except Exception as exc:
            return self.send_json({"error": str(exc), "trace": traceback.format_exc()[-800:]}, 500)
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            payload = self.body_json()
            conn = db.connect()
            upload_payload = payload
            if path == "/api/settings" and "api_key" in upload_payload:
                upload_payload = dict(upload_payload)
                upload_payload["api_key"] = "***redacted***"
            db.log_upload(conn, path.strip("/").replace("/", "_"), upload_payload)

            if path == "/api/submissions":
                cur = conn.execute(
                    "INSERT INTO submissions(created_at,question_id,section,task_type,prompt_text,essay_text,word_count,meta_json) VALUES (?,?,?,?,?,?,?,?)",
                    (db.now(), payload.get("question_id"), payload.get("section"), payload.get("task_type"),
                     payload.get("prompt_text", ""), payload.get("essay_text", ""),
                     analysis.word_count(payload.get("essay_text", "")),
                     json.dumps(payload.get("meta", {}), ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"submission_id": cur.lastrowid})

            if path == "/api/analyze":
                essay = payload.get("essay_text", "")
                prompt = payload.get("prompt_text", "")
                task_type = payload.get("task_type") or "Postgrad1B_Cartoon"
                topic_terms, topic_zh = "", ""
                qid = payload.get("question_id")
                if qid:
                    qrow = conn.execute("SELECT topic_terms_en,topic_zh FROM questions WHERE id=?", (qid,)).fetchone()
                    if qrow:
                        topic_terms, topic_zh = qrow["topic_terms_en"] or "", qrow["topic_zh"] or ""
                settings = db.get_settings(conn)
                result = (llm.llm_pipeline(essay, prompt, task_type, settings, topic_terms, topic_zh)
                          if llm.configured(settings)
                          else analysis.run_pipeline(essay, prompt, task_type, topic_terms, topic_zh))
                sid = payload.get("submission_id")
                if not sid:
                    cur = conn.execute(
                        "INSERT INTO submissions(created_at,question_id,section,task_type,prompt_text,essay_text,word_count,meta_json) VALUES (?,?,?,?,?,?,?,?)",
                        (db.now(), payload.get("question_id"), analysis.section_of(task_type), task_type, prompt, essay,
                         analysis.word_count(essay), json.dumps(payload.get("meta", {}), ensure_ascii=False)),
                    )
                    sid = cur.lastrowid
                stages = result.get("stages", {})
                status = "halted" if result.get("halted") else "completed"
                conn.execute(
                    "UPDATE submissions SET stage_a=?,stage_b=?,stage_c=?,status=? WHERE id=?",
                    (json.dumps(stages.get("A"), ensure_ascii=False) if stages.get("A") else None,
                     json.dumps(stages.get("B"), ensure_ascii=False) if stages.get("B") else None,
                     json.dumps(stages.get("C"), ensure_ascii=False) if stages.get("C") else None,
                     status, sid),
                )
                conn.commit()
                return self.send_json({"submission_id": sid, "result": result})

            if path == "/api/expression/check":
                feedback = llm.llm_expression_check(db.get_settings(conn), payload.get("text", ""))
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,user_text,feedback_json) VALUES (?,?,?,?)",
                    (db.now(), "expression", payload.get("text", ""), json.dumps(feedback, ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"feedback": feedback, "scored": False})

            if path == "/api/practice/topic":
                topic_id = payload.get("topic_id")
                row = conn.execute("SELECT * FROM topics WHERE id=?", (topic_id,)).fetchone()
                if not row:
                    return self.send_json({"error": "topic not found"}, 404)
                topic_dict = dict(row)
                topic_dict["keywords_en"] = json.loads(row["keywords_en"] or "[]")
                content = llm.llm_topic_content(db.get_settings(conn), topic_dict)
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,topic_id,user_text,feedback_json) VALUES (?,?,?,?,?)",
                    (db.now(), "topic", topic_id, payload.get("user_text", ""),
                     json.dumps({"content_zh": content.get("content_zh"), "bullets": content.get("bullets", []),
                                 "engine": content.get("engine"), "note_zh": content.get("note_zh")},
                                ensure_ascii=False)),
                )
                conn.commit()
                history = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,user_text FROM practice_attempts WHERE topic_id=? ORDER BY id DESC LIMIT 20", (topic_id,)))
                return self.send_json({"content_zh": content.get("content_zh", row["content_zh"]),
                                       "bullets": content.get("bullets", []),
                                       "keywords_en": content.get("keywords_en", topic_dict["keywords_en"]),
                                       "note_zh": content.get("note_zh"),
                                       "engine": content.get("engine"),
                                       "history": history, "scored": False})

            if path == "/api/practice/template":
                template = payload.get("template") or {}
                feedback = llm.llm_sentence_review(db.get_settings(conn), payload.get("user_text", ""),
                                                   template, payload.get("topic_zh", ""))
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,topic_id,template_id,user_text,feedback_json) VALUES (?,?,?,?,?,?)",
                    (db.now(), "template", payload.get("topic_id"), template.get("id"),
                     payload.get("user_text", ""), json.dumps(feedback, ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"feedback": feedback, "scored": False})

            if path == "/api/expressions/generate":
                topic = str(payload.get("topic_zh") or "").strip()
                groups = expression_groups(conn)
                dup = next((g for g in groups if str(g.get("topic_zh", "")).strip() == topic), None)
                if dup:
                    return self.send_json({"error": "该标签已存在，请直接查看", "group": dup}, 409)
                data = llm.llm_generate_expressions(db.get_settings(conn), topic,
                                                    [g.get("topic_zh", "") for g in groups])
                gid = "G-LLM-" + uuid.uuid4().hex[:8]
                conn.execute(
                    "INSERT INTO expression_tags(id,topic_zh,source,items_json,note_zh,created_at) VALUES (?,?,?,?,?,?)",
                    (gid, topic, "llm_generated", json.dumps(data["items"], ensure_ascii=False),
                     data.get("note_zh"), db.now()),
                )
                group = {"id": gid, "topic_zh": topic, "source": "llm_generated",
                         "items": data["items"], "note_zh": data.get("note_zh"),
                         "llm_generated": True, "created_at": db.now()}
                db.log_upload(conn, "expression_generated", group)
                conn.commit()
                return self.send_json({"group": group, "engine": data.get("engine", "llm")})

            if path == "/api/drill/submit":
                did = str(payload.get("drill_id") or "")
                drill = DRILLS.get(did)
                if not drill:
                    return self.send_json({"error": "练习已过期，请重新抽取"}, 410)
                text = str(payload.get("answer") or "").strip()
                if not text:
                    return self.send_json({"error": "请先作答"}, 400)
                if drill["kind"] == "connector":
                    verdict = "ok" if text.lower() == drill["answer"].lower() else "needs_review"
                    improved = drill["answer"]
                    suggestions = "正确答案：%s。%s" % (drill["answer"], drill.get("zh", ""))
                else:
                    span = drill.get("span", "")
                    verdict = "ok" if (span and span not in text and len(text.split()) >= 3) else "needs_review"
                    improved = drill["references"][0] if drill.get("references") else ""
                    suggestions = "参考改法：%s" % (improved or "（无参考，请自查搭配）")
                feedback = {
                    "kind": drill["kind"], "verdict": verdict, "improved_en": improved,
                    "suggestions_zh": suggestions, "error_type": drill.get("error_type"),
                    "mastery": "掌握" if verdict == "ok" else "待复习", "scored": False,
                }
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,topic_id,user_text,feedback_json) VALUES (?,?,?,?,?)",
                    (db.now(), "drill", drill.get("error_type"), text, json.dumps(feedback, ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"feedback": feedback})

            if path == "/api/self-test/submit":
                cid = str(payload.get("challenge_id") or "")
                challenge = SELF_TEST_CHALLENGES.get(cid)
                if not challenge or time.time() - challenge.get("created_at", 0) > CHALLENGE_TTL:
                    return self.send_json({"error": "题目已过期，请重新抽取"}, 410)
                text = str(payload.get("user_text") or "").strip()
                if not text:
                    return self.send_json({"error": "请先写出你的翻译"}, 400)
                feedback = llm.llm_self_test_eval(db.get_settings(conn), challenge, text)
                feedback["prompt_zh"] = challenge["prompt_zh"]
                feedback["kind"] = challenge["kind"]
                feedback["role"] = challenge.get("role", "")
                feedback["description_id"] = challenge.get("description_id")
                feedback["references"] = challenge.get("references", [])
                feedback["scored"] = False
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,topic_id,user_text,feedback_json) VALUES (?,?,?,?,?)",
                    (db.now(), "self_test", challenge.get("description_id"), text,
                     json.dumps(feedback, ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"feedback": feedback, "scored": False})

            if path == "/api/import":
                data = payload.get("data") or payload
                counts = {}
                for row in (data.get("submissions") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO submissions(id,created_at,question_id,section,task_type,prompt_text,"
                        "essay_text,word_count,meta_json,stage_a,stage_b,stage_c,status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (row.get("id"), row.get("created_at") or db.now(), row.get("question_id"), row.get("section"),
                         row.get("task_type"), row.get("prompt_text") or "", row.get("essay_text") or "",
                         row.get("word_count") or 0, row.get("meta_json"), row.get("stage_a"),
                         row.get("stage_b"), row.get("stage_c"), row.get("status") or "imported"))
                counts["submissions"] = len(data.get("submissions") or [])
                for row in (data.get("practice_attempts") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO practice_attempts(id,created_at,kind,topic_id,template_id,user_text,feedback_json) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (row.get("id"), row.get("created_at") or db.now(), row.get("kind"), row.get("topic_id"),
                         row.get("template_id"), row.get("user_text") or "", row.get("feedback_json")))
                counts["practice_attempts"] = len(data.get("practice_attempts") or [])
                for row in (data.get("expression_tags") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO expression_tags(id,topic_zh,source,items_json,note_zh,created_at) VALUES (?,?,?,?,?,?)",
                        (row.get("id"), row.get("topic_zh"), row.get("source") or "llm_generated",
                         row.get("items_json") or "[]", row.get("note_zh"), row.get("created_at") or db.now()))
                counts["expression_tags"] = len(data.get("expression_tags") or [])
                for row in (data.get("key_descriptions") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO key_descriptions(id,question_id,role,en_text,zh_hint,tier,source,created_at) "
                        "VALUES (?,?,?,?,?,?,?,?)",
                        (row.get("id"), row.get("question_id"), row.get("role"), row.get("en_text"),
                         row.get("zh_hint"), row.get("tier"), row.get("source") or "llm", row.get("created_at") or db.now()))
                counts["key_descriptions"] = len(data.get("key_descriptions") or [])
                for row in (data.get("template_custom") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO template_custom(id,name,section,variant,slots_json,versions_json,variables_json,created_at,updated_at) "
                        "VALUES (?,?,?,?,?,?,?,?,?)",
                        (row.get("id"), row.get("name"), row.get("section"), row.get("variant") or "",
                         row.get("slots_json") or "{}", row.get("versions_json") or "[]", row.get("variables_json") or "{}",
                         row.get("created_at") or db.now(), row.get("updated_at") or db.now()))
                counts["template_custom"] = len(data.get("template_custom") or [])
                settings = data.get("settings") or {}
                for key in ("api_base", "model"):
                    if settings.get(key):
                        conn.execute("INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)", (key, str(settings[key])))
                if settings.get("api_key") and "redacted" not in str(settings["api_key"]):
                    conn.execute("INSERT OR REPLACE INTO settings(key,value) VALUES ('api_key',?)", (str(settings["api_key"]),))
                safe = dict(data)
                if isinstance(safe.get("settings"), dict):
                    safe["settings"] = dict(safe["settings"])
                    safe["settings"]["api_key"] = "***redacted***" if safe["settings"].get("api_key") else ""
                db.log_upload(conn, "archive_import", safe)
                conn.commit()
                return self.send_json({"status": "OK", "imported": counts})

            if path == "/api/templates/custom":
                name = str(payload.get("name") or "").strip()
                if not name:
                    return self.send_json({"error": "模板名不能为空"}, 400)
                section = payload.get("section") or "B"
                variant = str(payload.get("variant") or "")
                slots = payload.get("slots") or {}
                tid = payload.get("id") or ""
                now = db.now()
                new_version = False
                if tid and conn.execute("SELECT 1 FROM template_custom WHERE id=?", (tid,)).fetchone():
                    old = conn.execute("SELECT slots_json,versions_json FROM template_custom WHERE id=?", (tid,)).fetchone()
                    versions = json.loads(old["versions_json"] or "[]")
                    versions.append({"at": now, "slots": json.loads(old["slots_json"] or "{}")})
                    conn.execute(
                        "UPDATE template_custom SET name=?,section=?,variant=?,slots_json=?,versions_json=?,updated_at=? WHERE id=?",
                        (name, section, variant, json.dumps(slots, ensure_ascii=False), json.dumps(versions, ensure_ascii=False), now, tid))
                    new_version = bool(slots)
                else:
                    tid = "TPL-" + uuid.uuid4().hex[:8]
                    conn.execute(
                        "INSERT INTO template_custom(id,name,section,variant,slots_json,versions_json,variables_json,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (tid, name, section, variant, json.dumps(slots, ensure_ascii=False), "[]", "{}", now, now))
                conn.commit()
                db.log_upload(conn, "template_saved", {"id": tid, "name": name, "section": section})
                conn.commit()
                return self.send_json({"id": tid, "name": name, "new_version": new_version})

            if path == "/api/templates/adapt":
                slots = payload.get("slots") or {}
                variables = payload.get("variables") or {}
                question_id = payload.get("question_id") or ""
                checks = []
                for pos, label in (("opening", "开头"), ("body", "主体"), ("closing", "结尾")):
                    txt = str(slots.get(pos) or "").strip()
                    if not txt:
                        checks.append({"level": "error", "msg": label + "段为空"})
                    elif "___" in txt:
                        checks.append({"level": "warning", "msg": label + "段存在未填充槽位 ___"})
                topic_terms = ""
                if question_id:
                    qrow = conn.execute("SELECT topic_terms_en FROM questions WHERE id=?", (question_id,)).fetchone()
                    if qrow:
                        topic_terms = qrow["topic_terms_en"] or ""
                        body = str(slots.get("body") or "")
                        if topic_terms and not any(t in body.lower() for t in topic_terms.split()):
                            checks.append({"level": "suggestion", "msg": "主体段未出现该题主题词，存在跑题风险"})
                if not checks:
                    checks.append({"level": "suggestion", "msg": "未发现明显空槽或跑题风险（结果仅供参考）"})
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,topic_id,user_text,feedback_json) VALUES (?,?,?,?,?)",
                    (db.now(), "template_adapt", question_id or "", json.dumps(slots, ensure_ascii=False),
                     json.dumps({"checks": checks, "variables": variables}, ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"checks": checks})

            if path == "/api/templates/custom/delete":
                tid = str(payload.get("id") or "")
                if tid:
                    conn.execute("DELETE FROM template_custom WHERE id=?", (tid,))
                    conn.commit()
                return self.send_json({"status": "OK"})

            if path == "/api/settings":
                for key in ("api_base", "api_key", "model"):
                    if key in payload:
                        conn.execute("INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)", (key, str(payload[key])))
                conn.commit()
                return self.send_json({"status": "OK"})

            return self.send_json({"error": "unknown endpoint", "path": path}, 404)
        except Exception as exc:
            return self.send_json({"error": str(exc), "trace": traceback.format_exc()[-800:]}, 500)
        finally:
            try:
                conn.close()
            except Exception:
                pass


def main():
    db.init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("考研英语写作工具已启动：http://%s:%d" % (HOST, PORT))
    print("数据库：%s" % db.DB_PATH)
    print("按 Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
        server.server_close()


if __name__ == "__main__":
    main()
