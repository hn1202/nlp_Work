#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地网页服务：python app/server.py → http://127.0.0.1:8765"""

import base64
import io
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
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import db  # noqa: E402
import analysis  # noqa: E402
import llm  # noqa: E402
import planner  # noqa: E402

PORT = 8765
HOST = "127.0.0.1"
APP_VERSION = "2.20.0"
KNOWLEDGE_PATH = ROOT.parent / "data" / "expression_notes.json"
SENTENCE_BANK_PATH = ROOT.parent / "data" / "sentence_bank.json"
TEMPLATES_PATH = ROOT.parent / "data" / "templates.json"
PLAYBOOK_PATH = ROOT.parent / "data" / "template_playbook.json"
ERROR_TYPES_PATH = ROOT.parent / "data" / "error_types.json"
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


# ---------- R1 学习数据模型：error_type 规范枚举 + 双写辅助 ----------
def _etype_maps():
    """加载 data/error_types.json 的别名与技能映射（缺失时安全降级为空映射）。"""
    d = _load_json(ERROR_TYPES_PATH) or {}
    alias = d.get("alias_map", {})
    skill = {t.get("canonical"): t.get("skill") for t in d.get("error_types", [])}
    zh = {t.get("canonical"): t.get("zh") for t in d.get("error_types", [])}
    return alias, skill, zh


def error_canonical(raw):
    """raw error_type → 规范枚举（未命中保留原值，供审计）。"""
    alias, _, _ = _etype_maps()
    return alias.get(raw, raw or "unknown")


def weakness_ranking(conn):
    """确定性只读聚合：按 canonical_type 归一弱项与错题本。

    返回 (ranking, instances)：
    - instances：全部错误实例（含 canonical_type/raw_type/severity/sentence），供错题本与审计。
    - ranking：每个 canonical 一条，count=全部实例数，raw_types=原始类型列表，representative=代表项。
    未命中别名的 raw 类型独立保留（canonical=raw），不强行归类；不跨作文删除相同 span（复发即证据）。
    """
    alias, _, zh_map = _etype_maps()
    instances = []
    for row in conn.execute(
            "SELECT id,created_at,question_id,title,essay_text,stage_b FROM submissions "
            "WHERE stage_b IS NOT NULL ORDER BY id DESC"):
        errs = safe_json(row["stage_b"], {}).get("error_list", [])
        for e in errs:
            raw = str(e.get("error_type") or "grammar_issue")
            can = alias.get(raw, raw)
            span = str(e.get("span") or "")
            instances.append({
                "submission_id": row["id"], "question_id": row["question_id"],
                "created_at": row["created_at"], "id": e.get("id"),
                "label": record_label(row), "name": submission_title(row),
                "canonical_type": can, "raw_type": raw,
                "dimension": e.get("dimension"), "severity": e.get("severity"),
                "span": span, "sentence": sentence_containing(row["essay_text"], span),
                "correction": e.get("correction"), "reason_zh": e.get("reason_zh"),
            })
    by_can = {}
    for inst in instances:
        can = inst["canonical_type"]
        g = by_can.setdefault(can, {"error_type": can, "count": 0, "raw_types": [], "items": []})
        g["count"] += 1
        if inst["raw_type"] not in g["raw_types"]:
            g["raw_types"].append(inst["raw_type"])
        g["items"].append(inst)
    ranking = []
    for can, g in by_can.items():
        items = g["items"]  # 遍历顺序即时间倒序
        rep = next((it for it in items if it.get("severity") == "error"), None)
        if rep is None:
            rep = next((it for it in items if it.get("span") and it.get("correction") and it.get("reason_zh")), None)
        if rep is None:
            rep = items[0]
        ranking.append({
            "error_type": can, "count": g["count"], "raw_types": g["raw_types"],
            "zh": zh_map.get(can, can), "representative": rep,
        })
    ranking.sort(key=lambda x: (-x["count"], x["error_type"]))
    return ranking, instances


def write_r1_learning_records(conn, sid, result, task_type, essay, qid, word_count):
    """双写学习数据模型（writing_sessions/essay_versions/assessments/error_instances）。

    与旧 submissions 并行，不替代；失败仅记录日志，不影响 /api/analyze 主流程。
    """
    try:
        stages = result.get("stages", {}) or {}
        status = "halted" if result.get("halted") else "completed"
        engine = str(result.get("engine") or ("local-rule" if result.get("fallback_reason") else "llm"))
        alias, skill_map, _ = _etype_maps()
        ts = db.now()

        cur = conn.execute(
            "INSERT INTO writing_sessions(question_id,mode,status,started_at) VALUES (?,?,?,?)",
            (qid, "practice", status, ts))
        session_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO essay_versions(session_id,version_no,essay_text,word_count,created_at) VALUES (?,?,?,?,?)",
            (session_id, 1, essay or "", word_count or 0, ts))
        version_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO assessments(essay_version_id,submission_id,engine,prompt_version,rubric_version,stage_json,fallback_reason,created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (version_id, sid, engine, "1.8.0", "1.0", json.dumps(stages, ensure_ascii=False),
             str(result.get("fallback_reason") or "")[:400] or None, ts))
        assess_id = cur.lastrowid
        for e in (stages.get("B") or {}).get("error_list", []):
            raw = e.get("error_type") or ""
            can = alias.get(raw, raw or "unknown")
            cur = conn.execute(
                "INSERT INTO error_instances(assessment_id,submission_id,canonical_type,raw_type,skill,span,severity,correction,reason_zh,paragraph_index,sentence_index) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (assess_id, sid, can, raw, skill_map.get(can), e.get("span") or "",
                 e.get("severity") or "suggestion", e.get("correction"), e.get("reason_zh"),
                 e.get("paragraph_index"), e.get("sentence_index")))
            # 从错误生成修改任务（revision_tasks，pending）
            action = "修改「%s」：%s" % (e.get("span") or "", e.get("correction") or "")
            conn.execute(
                "INSERT INTO revision_tasks(session_id,source_error_id,action_zh,status) VALUES (?,?,?,?)",
                (session_id, cur.lastrowid, action[:200], "pending"))
    except Exception as exc:  # noqa: BLE001 —— 双写失败绝不阻断主流程
        try:
            print("[r1-double-write] failed:", exc, file=sys.stderr)
        except Exception:
            pass


def sync_skill_states(conn):
    """从 error_instances 聚合 canonical_type → 更新 skill_states（priority/evidence_count）。"""
    try:
        rows = conn.execute(
            "SELECT canonical_type AS skill_id, COUNT(*) AS cnt "
            "FROM error_instances GROUP BY canonical_type").fetchall()
        for r in rows:
            conn.execute(
                "INSERT INTO skill_states(skill_id,status,priority,evidence_count) VALUES (?,?,?,?) "
                "ON CONFLICT(skill_id) DO UPDATE SET priority=excluded.priority, evidence_count=excluded.evidence_count",
                (r["skill_id"], "learning", r["cnt"], r["cnt"]))
        conn.commit()
    except Exception as exc:  # noqa: BLE001 —— 聚合失败不阻断弱项主流程
        try:
            print("[skill-sync] failed:", exc, file=sys.stderr)
        except Exception:
            pass


def record_review_event(conn, skill_id, result, source_id=None, question_id=None):
    """复练提交后写 review_events，并更新 skill_states（证据计数 + 掌握状态）。"""
    try:
        conn.execute(
            "INSERT INTO review_events(skill_id,source_id,question_id,result,reviewed_at) VALUES (?,?,?,?,?)",
            (skill_id, source_id, question_id, result, db.now()))
        row = conn.execute(
            "SELECT status, evidence_count FROM skill_states WHERE skill_id=?", (skill_id,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO skill_states(skill_id,status,priority,last_result,due_at,evidence_count) "
                "VALUES (?,?,?,?,?,?)",
                (skill_id, "learning", 0, result, None, 1))
        else:
            new_count = (row["evidence_count"] or 0) + 1
            new_status = ("mastered" if (result == "ok" and new_count >= 2)
                          else ("reviewing" if result != "ok" else row["status"]))
            conn.execute(
                "UPDATE skill_states SET last_result=?, evidence_count=?, status=? WHERE skill_id=?",
                (result, new_count, new_status, skill_id))
        conn.commit()
    except Exception as exc:  # noqa: BLE001 —— 复练记录失败不阻断练习提交
        try:
            print("[review-event] failed:", exc, file=sys.stderr)
        except Exception:
            pass


def safe_json(raw, default=None):
    """容错解析库内 JSON 字段。

    库里的 TEXT 列（stage_b / feedback_json / items_json 等）可能因导入脏数据、
    历史写入或外部回灌而不是合法 JSON。此时单个字段损坏不应让整个接口 500，
    故统一降级为默认值。
    """
    if raw is None or raw == "":
        return default if default is not None else {}
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError, ValueError):
        return default if default is not None else {}


def norm_json_field(raw, empty="{}"):
    """把导入数据里的 JSON 字段规范化为可入库的 TEXT。

    - dict / list：序列化成 JSON 字符串（外部数据常直接给对象）；
    - 合法 JSON 字符串：原样保留；
    - 非法字符串或 None：写入 empty（NULL），杜绝脏数据污染库表。
    """
    if raw is None or raw == "":
        return None
    if isinstance(raw, (dict, list)):
        return json.dumps(raw, ensure_ascii=False)
    try:
        json.loads(raw)
        return raw
    except (json.JSONDecodeError, TypeError, ValueError):
        return None


def expression_groups(conn=None):
    """静态标签库 + 用户通过 API 新增的标签库。"""
    groups = list(load_knowledge_file().get("expression_groups", []))
    if conn is not None:
        for row in conn.execute("SELECT * FROM expression_tags ORDER BY created_at DESC"):
            groups.append({
                "id": row["id"], "topic_zh": row["topic_zh"], "source": row["source"],
                "items": safe_json(row["items_json"], []), "note_zh": row["note_zh"],
                "created_at": row["created_at"], "llm_generated": True,
            })
    return groups


# ---------- 写作练习出题库（以模版库内容为题库） ----------
TEMPLATE_FUNC_ZH = {
    "describe": "图画/图表描述", "interpret": "阐释寓意", "analyze": "原因分析",
    "suggest": "提出建议", "conclude": "总结升华",
    "letter_open": "书信开头", "letter_body": "书信主体", "letter_close": "书信结尾",
    "notice_open": "通知开头", "notice_body": "通知主体", "notice_close": "通知结尾",
}
TIER_TO_DIFF = {"T1": "core", "T2": "core", "T3": "advanced", "T4": "ielts"}
POS_ZH = {"opening": "开头", "body": "主体", "closing": "结尾"}


def _load_json(path_p):
    return json.loads(path_p.read_text(encoding="utf-8")) if path_p.exists() else {}


def quiz_bank(conn=None):
    """把模版库内容（模板句库 / 句型库 / 构建块 / 高级表达 / 模板逻辑主题词与骨架）规范化为统一练习题。

    返回 [{id,type,section,category,difficulty,stem_en,stem_zh,fill_guide_zh,example,scene_zh,source,reference_en,function_en}]。
    仅读取静态数据文件，不改动任何数据。
    """
    bank = []

    # 1) 模板句库（data/templates.json，40 条）→ 句子补全
    for t in _load_json(TEMPLATES_PATH).get("templates", []):
        func = str(t.get("function") or "describe")
        section = "A" if (func.startswith("letter") or func.startswith("notice")) else "B"
        bank.append({
            "id": "tpl-" + str(t.get("id") or ""), "type": "sentence_completion",
            "section": section, "category": TEMPLATE_FUNC_ZH.get(func, "通用表达"),
            "difficulty": TIER_TO_DIFF.get(str(t.get("tier") or ""), "core"),
            "stem_en": t.get("pattern") or "", "stem_zh": t.get("usage_zh") or t.get("topic_hint") or "",
            "fill_guide_zh": t.get("topic_hint") or "", "example": t.get("example") or "",
            "scene_zh": TEMPLATE_FUNC_ZH.get(func, "通用"), "source": t.get("source") or "模板句库",
            "reference_en": "", "function_en": func,
        })

    # 2) 通用句型库（data/sentence_bank.json，84 句）→ 句子补全
    for p in _load_json(SENTENCE_BANK_PATH).get("sentence_patterns", []):
        bank.append({
            "id": "sp-" + str(p.get("id") or ""), "type": "sentence_completion",
            "section": p.get("section") or "通用", "category": p.get("category") or "待整理",
            "difficulty": p.get("difficulty") or "core",
            "stem_en": p.get("pattern") or "", "stem_zh": p.get("function_zh") or "",
            "fill_guide_zh": p.get("fill_guide_zh") or "", "example": p.get("example") or "",
            "scene_zh": p.get("scene_zh") or "", "source": p.get("source") or "句型库",
            "reference_en": "", "function_en": "",
        })

    # 3) 构建块（22 条）→ 段落骨架
    for b in _load_json(SENTENCE_BANK_PATH).get("build_blocks", []):
        pos = b.get("position") or "body"
        bank.append({
            "id": "bb-" + str(b.get("id") or ""), "type": "paragraph_skeleton",
            "section": b.get("section") or "B", "category": "段落骨架 · " + POS_ZH.get(pos, pos),
            "difficulty": "core",
            "stem_en": b.get("template") or "", "stem_zh": b.get("function_zh") or "",
            "fill_guide_zh": b.get("fill_guide_zh") or "", "example": "",
            "scene_zh": b.get("scene_zh") or "", "source": b.get("source") or "构建块",
            "reference_en": "", "function_en": "",
        })

    # 4) 高级表达（22 组 × 8 条）→ 表达练习（给中文写英文）
    for g in expression_groups(conn):
        scope = g.get("scope") or "B"
        for i, it in enumerate(g.get("items", []) or []):
            bank.append({
                "id": "expr-%s-%d" % (g.get("id") or g.get("topic_zh"), i), "type": "expression_practice",
                "section": scope, "category": g.get("topic_zh") or "表达",
                "difficulty": it.get("difficulty") or "core",
                "stem_en": "", "stem_zh": it.get("zh") or "",
                "fill_guide_zh": (it.get("note") or g.get("note_zh") or "按中文释义写出对应英文表达"),
                "example": it.get("en") or "", "scene_zh": "",
                "source": g.get("source") or "高级表达",
                "reference_en": it.get("en") or "", "function_en": "",
            })

    # 5) 模板逻辑 · 主题词库（七类核心价值观）→ 主题词填空
    tw = _load_json(PLAYBOOK_PATH).get("theme_words") or {}
    for i, v in enumerate(tw.get("values", []) or []):
        phrases = v.get("phrases") or []
        bank.append({
            "id": "tw-%d" % i, "type": "theme_word_fill",
            "section": "通用", "category": "主题词库 · " + (v.get("name_zh") or ""),
            "difficulty": "core",
            "stem_en": "", "stem_zh": "%s（%s）" % (v.get("name_zh") or "", v.get("name_en") or ""),
            "fill_guide_zh": v.get("note_zh") or "写出该主题相关的英文名词短语（可多条）",
            "example": (phrases[0].get("en") + " ｜ " + phrases[0].get("zh")) if phrases else "",
            "scene_zh": "主题词", "source": "模板逻辑 · 主题词库",
            "reference_en": "；".join(p.get("en") or "" for p in phrases),
            "function_en": "",
        })

    # 6) 模板逻辑 · 三档骨架 → 段落骨架
    sk = (_load_json(PLAYBOOK_PATH).get("big_essay") or {}).get("skeleton") or {}
    for l in (sk.get("levels") or []):
        for pos in ("opening", "body", "closing"):
            en = l.get(pos + "_en")
            if not en:
                continue
            bank.append({
                "id": "sk-%s-%s" % (l.get("name_zh") or "骨架", pos), "type": "paragraph_skeleton",
                "section": "B", "category": "三档骨架 · " + (l.get("name_zh") or "") + " · " + POS_ZH.get(pos, pos),
                "difficulty": "advanced",
                "stem_en": en, "stem_zh": "按该档骨架写出" + POS_ZH.get(pos, pos) + "段",
                "fill_guide_zh": "把槽位 ______ 换成你的话题内容", "example": "",
                "scene_zh": l.get("desc_zh") or "", "source": "模板逻辑 · 三档骨架",
                "reference_en": "", "function_en": "",
            })

    return bank


def quiz_bank_meta(bank):
    """按类型/节次/分类/难度聚合统计，供前端左栏导航。"""
    types = {}
    for e in bank:
        t = types.setdefault(e["type"], {"count": 0, "sections": {}, "categories": {}})
        t["count"] += 1
        t["sections"][e["section"]] = t["sections"].get(e["section"], 0) + 1
        t["categories"][e["category"]] = t["categories"].get(e["category"], 0) + 1
    return {"total": len(bank), "types": types}


def extract_docx_text(data):
    """从 .docx（ZIP + word/document.xml）抽取纯文本，按段落换行。解析失败返回 None。"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml")
        W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        root = ET.fromstring(xml)
        paras = []
        for p in root.iter(W + "p"):
            texts = [t.text or "" for t in p.iter(W + "t")]
            line = "".join(texts).strip()
            if line:
                paras.append(line)
        return "\n".join(paras)
    except Exception:
        return None


def extract_txt_text(data):
    """按 utf-8 → gbk → latin-1 依次解码 .txt 内容。"""
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def sentence_containing(text, span):
    """把错误片段扩展为所在完整句，供错题本定位。"""
    if not span or span not in text:
        return ""
    start = text.rfind(span)
    left = max([text.rfind(p, 0, start) for p in ".!?。！？\n"] + [-1]) + 1
    ends = [text.find(p, start) for p in ".!?。！？\n" if text.find(p, start) >= 0]
    right = min(ends) + 1 if ends else len(text)
    return text[left:right].strip()


def question_label(year, section, question_id=None):
    """真题的可读短名：19大作文 / 20小作文；无法解析时退回题号。"""
    if isinstance(year, int) and section:
        return "%02d%s作文" % (year % 100, "大" if section == "B" else "小")
    if question_id:
        m = re.match(r"^E(\d{4})-([AB])$", str(question_id))
        if m:
            return "%02d%s作文" % (int(m.group(1)) % 100, "大" if m.group(2) == "B" else "小")
    return ""


def submission_title(row):
    """批改记录的可读名称：优先 title，其次按题号推导，最后按题型兜底。"""
    title = str(row["title"] or "").strip() if "title" in row.keys() else ""
    if title:
        return title
    qid = row["question_id"]
    if qid:
        return question_label(None, None, qid)
    task_type = row["task_type"] if "task_type" in row.keys() else ""
    if task_type:
        return "自定义%s" % ("大作文" if task_type.startswith("Postgrad1B") else "小作文")
    return "未命名作文"


def record_label(row, created_at=None):
    """记录在界面上的完整标识：19大作文 + 时间。"""
    name = submission_title(row)
    stamp = str(created_at or row["created_at"] or "")[:16].replace("T", " ")
    return ("%s · %s" % (name, stamp)).strip(" ·")


def essay_review_of(row):
    """取回范文的预评测结果（亮点 + 问题），没有预评测时回退到本地规则亮点。"""
    review = {}
    try:
        review = safe_json(row["review_json"], {}) if "review_json" in row.keys() else {}
    except json.JSONDecodeError:
        review = {}
    if not review.get("highlights"):
        review = dict(review)
        review["highlights"] = llm.local_features_to_highlights(row["essay_text"])
        review.setdefault("engine", "local-rule")
        review.setdefault("note_zh", "尚未生成模型预评测，当前显示本地规则提取的亮点。")
    return review


def compare_gap_analysis(sub_row, essay_row, review, topic_terms):
    """本地规则生成范文对比的内容差距诊断（不调模型，优先复用已有 review）。

    返回 content_points（要点覆盖）/ paragraph_map（段落功能映射）/ transfer_items（迁移项）/
    priority_actions（≤3 优先行动）。
    """
    sub_text = sub_row["essay_text"] or ""
    essay_text = essay_row["essay_text"] or ""
    terms = [t for t in re.split(r"[,\s;]+", topic_terms or "") if len(t) >= 3][:8]

    # 内容要点：状态 covered / missing / unknown（unknown 不强行判断）
    content_points = []
    for term in terms:
        m_essay = re.search(r"\b" + re.escape(term) + r"\b", essay_text, re.I)
        m_sub = re.search(r"\b" + re.escape(term) + r"\b", sub_text, re.I)
        if m_sub:
            status = "covered"
        elif m_essay:
            status = "missing"
        else:
            status = "unknown"
        content_points.append({
            "term": term, "status": status,
            "model_evidence": sentence_containing(essay_text, m_essay.group(0)) if m_essay else "",
            "mine_evidence": sentence_containing(sub_text, m_sub.group(0)) if m_sub else "",
        })

    # 段落功能映射（首段 opening / 末段 closing / 中间 body；支持一对多、缺失）
    paras = [p.strip() for p in essay_text.split("\n\n") if p.strip()]
    paragraph_map = []
    for i, p in enumerate(paras):
        role = "opening" if i == 0 else ("closing" if i == len(paras) - 1 else "body")
        covered_terms = [t for t in terms if re.search(r"\b" + re.escape(t) + r"\b", p, re.I)]
        paragraph_map.append({"index": i + 1, "role": role, "text": p[:120], "covered_terms": covered_terms})

    # 迁移项：从已有 review.highlights 提取（槽位 + 仿写任务，不生成整段）
    transfer_items = []
    for h in (review.get("highlights") or [])[:5]:
        span = str(h.get("span") or "")
        slot = re.sub(r"[A-Za-z]+", "___", span) if span else ""
        transfer_items.append({
            "span": span, "label": h.get("label", ""), "reason_zh": h.get("reason_zh", ""),
            "slot": slot, "scene": "大小作文通用",
            "limit": "不可整句照搬范文",
            "task_zh": "模仿该句结构，用你自己的话题词替换槽位写一句（不写整段）。",
        })

    # 优先行动（≤3）
    priority_actions = []
    for cp in content_points:
        if cp["status"] == "missing" and len(priority_actions) < 3:
            priority_actions.append({
                "kind": "content_point", "term": cp["term"],
                "action_zh": "补充主题要点「%s」：%s" % (cp["term"], cp["model_evidence"][:60] or "参考范文对应段落"),
            })
    for ti in transfer_items:
        if len(priority_actions) < 3:
            priority_actions.append({"kind": "transfer", "span": ti["span"], "action_zh": "仿写句式「%s」" % ti["span"][:60]})

    return {
        "content_points": content_points, "paragraph_map": paragraph_map,
        "transfer_items": transfer_items, "priority_actions": priority_actions,
        "fallback_note": "内容要点与迁移项由本地规则生成（未调用模型）；范文 issues 优先复用已有预评测。",
    }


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
            for e in safe_json(row["stage_b"], {}).get("error_list", []):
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

    def log_exception(self, method, path, exc):
        """把 5xx 的真实异常落盘，避免日志里只有状态码、查不到原因。"""
        try:
            tb = traceback.format_exc()
            sys.stderr.write("[app][ERROR] %s %s -> %s: %s\n%s\n"
                             % (method, path, type(exc).__name__, exc, tb[-1500:]))
            sys.stderr.flush()
        except Exception:
            pass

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
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def body_json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    # ---------- routing ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path, qs = parsed.path, urllib.parse.parse_qs(parsed.query)
        conn = None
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
                drills = [safe_json(r["feedback_json"], {}) for r in conn.execute("SELECT feedback_json FROM practice_attempts WHERE kind='drill'")]
                pending = sum(1 for f in drills if f.get("mastery") == "待复习")
                mastered = sum(1 for f in drills if f.get("mastery") == "掌握")
                top = [{"error_type": r["error_type"], "count": r["count"], "zh": r["zh"]}
                       for r in weakness_ranking(conn)[0][:3]]
                recent_subs = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,question_id,word_count,status,title FROM submissions ORDER BY id DESC LIMIT 5"))
                for s in recent_subs:
                    s["label"] = record_label(s)
                    s["name"] = submission_title(s)
                recent_att = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,kind,user_text FROM practice_attempts ORDER BY id DESC LIMIT 5"))
                # 统一作文数据（essay_drafts）统计：两条入口共用
                essay_total = conn.execute("SELECT COUNT(*) FROM essay_drafts").fetchone()[0]
                essay_writing = conn.execute("SELECT COUNT(*) FROM essay_drafts WHERE status='writing'").fetchone()[0]
                essay_pending = conn.execute("SELECT COUNT(*) FROM essay_drafts WHERE status='pending'").fetchone()[0]
                essay_completed = conn.execute("SELECT COUNT(*) FROM essay_drafts WHERE status='completed'").fetchone()[0]
                recent_writing = db.rows_to_list(conn.execute(
                    "SELECT id,title,year,section,status,word_count,updated_at,last_saved_at,question_id "
                    "FROM essay_drafts WHERE status='writing' ORDER BY COALESCE(updated_at, created_at) DESC LIMIT 5"))
                return self.send_json({
                    "trained": total, "completed": completed, "completion_rate": round(completed / max(1, total) * 100),
                    "drill_pending": pending, "drill_mastered": mastered,
                    "top_errors": top, "recent_submissions": recent_subs, "recent_activity": recent_att,
                    "essay_total": essay_total, "essay_writing": essay_writing,
                    "essay_pending": essay_pending, "essay_completed": essay_completed,
                    "recent_writing": recent_writing,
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
                return self.send_json({"essay_id": row["id"], "paragraphs": paragraphs,
                                       "review": essay_review_of(row)})
            if path == "/api/meta":
                return self.send_json({
                    "version": APP_VERSION,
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
                    "coverage": [2005 + i for i in range(22)],
                    "pipeline_verified_pending": False,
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
                    e["features"] = safe_json(e.get("features_json"), []) or analysis.extract_features(e["essay_text"])
                    e["review"] = essay_review_of(e)
                subs = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,essay_text,word_count,status,stage_c,title,question_id FROM submissions "
                    "WHERE question_id=? ORDER BY id DESC", (m.group(1),)))
                for s in subs:
                    try:
                        s["band"] = safe_json(s.get("stage_c"), {}).get("band")
                    except json.JSONDecodeError:
                        s["band"] = None
                    s["label"] = record_label(s)
                    s["name"] = submission_title(s)
                    s.pop("stage_c", None)
                return self.send_json({"question": dict(row), "essays": essays,
                                       "submissions": subs, "f1": f1_analysis(dict(row))})
            m = re.match(r"^/api/planner/topic$", path)
            if m:
                qid = qs.get("question_id", [None])[0]
                row = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                if not row:
                    return self.send_json({"error": "question_not_found"}, 404)
                topic, engine = planner.planner_topic(dict(row), db.get_settings(conn))
                return self.send_json({"question_id": qid, "section": row["section"],
                                       "topic": topic, "engine": engine,
                                       "planner_prompt_ver": planner.PLANNER_PROMPT_VER})
            m = re.match(r"^/api/planner/draft$", path)
            if m:
                qid = qs.get("question_id", [None])[0]
                row = conn.execute("SELECT * FROM planner_drafts WHERE question_id=? ORDER BY id DESC LIMIT 1", (qid,)).fetchone() if qid else None
                if not row:
                    return self.send_json({"question_id": qid, "draft": None})
                d = dict(row)
                out = {"question_id": qid, "section": d.pop("section", ""), "planner_mode": d.pop("planner_mode", "reference"),
                       "updated_at": d.pop("updated_at", "")}
                for k in ("topic_json", "directions_json", "framework_json", "outline_json"):
                    out[k.replace("_json", "")] = safe_json(d.get(k), None)
                    d.pop(k, None)
                return self.send_json({"question_id": qid, "draft": out})
            m = re.match(r"^/api/planner/precomputed$", path)
            if m:
                qid = qs.get("question_id", [None])[0]
                data = planner.load_precomputed(qid) if qid else None
                return self.send_json({"question_id": qid, "available": bool(data), "data": data})
            m = re.match(r"^/api/essay-drafts$", path)
            if m:
                rows = db.rows_to_list(conn.execute("SELECT * FROM essay_drafts ORDER BY updated_at DESC"))
                for r in rows:
                    r["has_review"] = bool(r.get("latest_submission_id"))
                return self.send_json({"drafts": rows})
            m = re.match(r"^/api/essay-drafts/(\d+)$", path)
            if m:
                row = conn.execute("SELECT * FROM essay_drafts WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not_found"}, 404)
                return self.send_json({"draft": dict(row)})
            m = re.match(r"^/api/outlines$", path)
            if m:
                year, etype, qkw = qs.get("year", [None])[0], qs.get("essay_type", [None])[0], qs.get("q", [""])[0]
                sql, args = "SELECT * FROM essay_outlines WHERE 1=1", []
                if year:
                    sql += " AND year=?"; args.append(int(year))
                if etype:
                    sql += " AND essay_type=?"; args.append(etype)
                if qkw:
                    sql += " AND name LIKE ?"; args.append("%" + qkw + "%")
                sql += " ORDER BY updated_at DESC"
                return self.send_json({"outlines": db.rows_to_list(conn.execute(sql, args))})
            m = re.match(r"^/api/outlines/(\d+)$", path)
            if m:
                row = conn.execute("SELECT * FROM essay_outlines WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not_found"}, 404)
                return self.send_json({"outline": dict(row)})
            if path == "/api/submissions":
                rows = db.rows_to_list(conn.execute(
                    "SELECT id,created_at,question_id,section,task_type,word_count,status,title FROM submissions ORDER BY id DESC LIMIT 50"))
                for r in rows:
                    r["label"] = record_label(r)
                    r["name"] = submission_title(r)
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
                            data[k] = safe_json(data[k], {})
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
                # 拒绝跨题组合：submission 与 essay 必须属于同一道题
                if (sub["question_id"] or "") != (essay["question_id"] or ""):
                    return self.send_json({
                        "error": "cross_question", "message": "批改记录与范文不属于同一道题，请选择同题的范文对比。",
                        "submission_question": sub["question_id"], "essay_question": essay["question_id"]}, 400)
                c = safe_json(sub["stage_c"], {})
                b = safe_json(sub["stage_b"], {})
                review = essay_review_of(essay)
                features = safe_json(essay["features_json"], []) or analysis.extract_features(essay["essay_text"])
                # 题目主题词（用于内容要点诊断）
                topic_terms = ""
                if essay["question_id"]:
                    qrow = conn.execute("SELECT topic_terms_en FROM questions WHERE id=?", (essay["question_id"],)).fetchone()
                    topic_terms = (qrow["topic_terms_en"] if qrow else "") or ""
                gap = compare_gap_analysis(sub, essay, review, topic_terms)
                return self.send_json({
                    "submission": {"id": sub["id"], "essay_text": sub["essay_text"],
                                   "label": record_label(sub), "name": submission_title(sub),
                                   "fallback_reason": sub["fallback_reason"] if "fallback_reason" in sub.keys() else ""},
                    "model_essay": {"id": essay["id"], "essay_text": essay["essay_text"],
                                    "source_name": essay["source_name"], "source_url": essay["source_url"],
                                    "band_claim": essay["band_claim"]},
                    "rubric_quote": c.get("rubric_quote", ""),
                    "band": c.get("band"),
                    "evidence": c.get("evidence", []),
                    "errors": b.get("error_list", []),
                    "features": features,
                    "my_highlights": b.get("highlights", []),
                    "model_review": review,
                    "model_highlights": review.get("highlights", []),
                    # v2.5.1 增量：内容差距诊断
                    "content_points": gap["content_points"],
                    "paragraph_map": gap["paragraph_map"],
                    "transfer_items": gap["transfer_items"],
                    "priority_actions": gap["priority_actions"],
                    "gap_fallback_note": gap["fallback_note"],
                })
            if path == "/api/template-playbook":
                path_p = ROOT.parent / "data" / "template_playbook.json"
                data = json.loads(path_p.read_text(encoding="utf-8")) if path_p.exists() else {}
                return self.send_json(data)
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
                    "note_zh": "趋势按已核实题库（2005—2026）主题词聚类，仅作备考参考；2025、2026 年真题与参考范文均已入库。",
                })
            if path == "/api/error-book":
                knowledge = load_knowledge_file()
                ranking, instances = weakness_ranking(conn)
                # items 保留旧字段名 error_type=canonical，同时增量暴露 canonical_type/raw_type
                items = [dict(it, error_type=it["canonical_type"]) for it in instances]
                return self.send_json({
                    "ranking": [{"error_type": r["error_type"], "count": r["count"],
                                 "raw_types": r["raw_types"], "zh": r["zh"]} for r in ranking],
                    "items": items,
                    "static_corrections": knowledge.get("corrections", []),
                    "note_zh": "错题本仅收集你本地上传并经批改暴露的错误句；示例纠错来自既往练习对话。"})
            if path == "/api/self-test/history":
                rows = conn.execute(
                    "SELECT id,created_at,user_text,topic_id,feedback_json FROM practice_attempts "
                    "WHERE kind='self_test' ORDER BY id DESC LIMIT 30")
                history = []
                for row in rows:
                    fb = safe_json(row["feedback_json"], {})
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
                return self.send_json({"history": [dict(r, feedback=safe_json(r["feedback_json"], {})) for r in rows]})
            if path == "/api/templates/custom":
                rows = conn.execute("SELECT id,name,section,variant,updated_at FROM template_custom ORDER BY updated_at DESC").fetchall()
                return self.send_json({"templates": db.rows_to_list(rows)})
            m = re.match(r"^/api/templates/custom/([A-Za-z0-9_-]+)$", path)
            if m:
                row = conn.execute("SELECT * FROM template_custom WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                data = dict(row)
                data["slots"] = safe_json(data["slots_json"], {})
                data["versions"] = safe_json(data["versions_json"], [])
                data["variables"] = safe_json(data["variables_json"], {})
                return self.send_json(data)
            if path == "/api/templates":
                func = qs.get("function", [None])[0]
                sql = "SELECT * FROM template_sentences"
                args = []
                if func:
                    sql += " WHERE function_en=?"; args.append(func)
                return self.send_json({"templates": db.rows_to_list(conn.execute(sql, args))})
            if path == "/api/practice/bank":
                bank = quiz_bank(conn)
                return self.send_json({"exercises": bank, "meta": quiz_bank_meta(bank)})
            if path == "/api/quiz/history":
                kinds = ("sentence_completion", "paragraph_skeleton", "expression_practice", "theme_word_fill")
                ph = ",".join("?" for _ in kinds)
                rows = conn.execute(
                    "SELECT id,created_at,kind,topic_id,user_text,feedback_json FROM practice_attempts "
                    "WHERE kind IN (%s) ORDER BY id DESC LIMIT 30" % ph, kinds)
                history = [{"id": r["id"], "created_at": r["created_at"], "kind": r["kind"],
                            "topic_id": r["topic_id"], "user_text": r["user_text"],
                            "feedback": safe_json(r["feedback_json"], {})} for r in rows]
                return self.send_json({"history": history})
            if path == "/api/weakness":
                uploads = conn.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
                ranking, _instances = weakness_ranking(conn)
                top = [{"error_type": r["error_type"], "count": r["count"]} for r in ranking]
                settings = db.get_settings(conn)
                summary = llm.llm_weakness(settings, top, uploads)
                # 模型归纳按规范键去重并回填确定性 count，禁止新增统计类型
                count_map = {r["error_type"]: r["count"] for r in ranking}
                for w in (summary.get("top_weaknesses") or []):
                    if w.get("error_type") in count_map:
                        w["count"] = count_map[w["error_type"]]
                # 学习闭环：从 error_instances 聚合 skill_states（待复练 + 掌握状态）
                sync_skill_states(conn)
                skill_states = db.rows_to_list(conn.execute(
                    "SELECT skill_id,status,priority,last_result,due_at,evidence_count "
                    "FROM skill_states ORDER BY priority DESC, skill_id LIMIT 20"))
                revision_tasks = db.rows_to_list(conn.execute(
                    "SELECT rt.id, rt.action_zh, rt.status, ei.span, ei.correction, ei.canonical_type "
                    "FROM revision_tasks rt LEFT JOIN error_instances ei ON ei.id = rt.source_error_id "
                    "WHERE rt.status = 'pending' ORDER BY rt.id DESC LIMIT 20"))
                return self.send_json({
                    "frequency_ranking": [{"error_type": r["error_type"], "count": r["count"],
                                           "raw_types": r["raw_types"], "zh": r["zh"],
                                           "representative": r["representative"]} for r in ranking],
                    "summary": summary,
                    "skill_states": skill_states,
                    "revision_tasks": revision_tasks,
                    "llm_configured": llm.configured(settings)})
            if path == "/api/export":
                settings = db.get_settings(conn)
                if settings.get("api_key"):
                    settings["api_key"] = ""
                return self.send_json({
                    "schema_version": APP_VERSION, "exported_at": db.now(),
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
            self.log_exception("GET", path, exc)
            return self.send_json({"error": str(exc), "trace": traceback.format_exc()[-800:]}, 500)
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        conn = None
        try:
            payload = self.body_json()
            conn = db.connect()
            upload_payload = payload
            if path == "/api/settings" and "api_key" in upload_payload:
                upload_payload = dict(upload_payload)
                upload_payload["api_key"] = "***redacted***"
            db.log_upload(conn, path.strip("/").replace("/", "_"), upload_payload)

            if path == "/api/submissions":
                qid = payload.get("question_id")
                title = ""
                if qid:
                    qrow = conn.execute("SELECT year,section FROM questions WHERE id=?", (qid,)).fetchone()
                    if qrow:
                        title = question_label(qrow["year"], qrow["section"], qid)
                if not title:
                    task_type = payload.get("task_type") or ""
                    title = "自定义%s" % ("大作文" if analysis.section_of(task_type) == "B" else "小作文") if task_type else "未命名作文"
                cur = conn.execute(
                    "INSERT INTO submissions(created_at,question_id,section,task_type,prompt_text,essay_text,word_count,title) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (db.now(), qid, payload.get("section"), payload.get("task_type"),
                     payload.get("prompt_text", ""), payload.get("essay_text", ""),
                     analysis.word_count(payload.get("essay_text", "")), title),
                )
                conn.commit()
                return self.send_json({"submission_id": cur.lastrowid, "label": "%s · %s" % (title, db.now()[:16])})

            if path == "/api/import-text":
                filename = str(payload.get("filename") or "")
                b64 = str(payload.get("base64") or "")
                if not b64:
                    return self.send_json({"error": "缺少文件内容"}, 400)
                try:
                    data = base64.b64decode(b64)
                except Exception:
                    return self.send_json({"error": "文件内容解码失败"}, 400)
                lower = filename.lower()
                if lower.endswith(".doc"):
                    return self.send_json({"error": "旧 .doc 格式请另存为 .docx 后上传"}, 400)
                if lower.endswith(".docx"):
                    text = extract_docx_text(data)
                    if text is None:
                        return self.send_json({"error": "无法解析 .docx（请确认是 Word 2007+ 格式）"}, 400)
                else:
                    text = extract_txt_text(data)
                text = (text or "").strip()
                if not text:
                    return self.send_json({"error": "文件为空或无法提取文本"}, 400)
                return self.send_json({"text": text, "filename": filename})

            if path == "/api/analyze":
                essay = payload.get("essay_text", "")
                prompt = payload.get("prompt_text", "")
                task_type = payload.get("task_type") or "Postgrad1B_Cartoon"
                topic_terms, topic_zh = "", ""
                qid = payload.get("question_id")
                title = ""
                if qid:
                    qrow = conn.execute("SELECT topic_terms_en,topic_zh,year,section FROM questions WHERE id=?", (qid,)).fetchone()
                    if qrow:
                        topic_terms, topic_zh = qrow["topic_terms_en"] or "", qrow["topic_zh"] or ""
                        title = question_label(qrow["year"], qrow["section"], qid)
                if not title:
                    title = "自定义%s" % ("大作文" if analysis.section_of(task_type) == "B" else "小作文")
                settings = db.get_settings(conn)
                result = (llm.llm_pipeline(essay, prompt, task_type, settings, topic_terms, topic_zh)
                          if llm.configured(settings)
                          else analysis.run_pipeline(essay, prompt, task_type, topic_terms, topic_zh))
                sid = payload.get("submission_id")
                if not sid:
                    cur = conn.execute(
                        "INSERT INTO submissions(created_at,question_id,section,task_type,prompt_text,essay_text,word_count,title) "
                        "VALUES (?,?,?,?,?,?,?,?)",
                        (db.now(), payload.get("question_id"), analysis.section_of(task_type), task_type, prompt, essay,
                         analysis.word_count(essay), title),
                    )
                    sid = cur.lastrowid
                stages = result.get("stages", {})
                status = "halted" if result.get("halted") else "completed"
                fallback_reason = str(result.get("fallback_reason") or "")[:400]
                conn.execute(
                    "UPDATE submissions SET stage_a=?,stage_b=?,stage_c=?,status=?,title=?,fallback_reason=? WHERE id=?",
                    (json.dumps(stages.get("A"), ensure_ascii=False) if stages.get("A") else None,
                     json.dumps(stages.get("B"), ensure_ascii=False) if stages.get("B") else None,
                     json.dumps(stages.get("C"), ensure_ascii=False) if stages.get("C") else None,
                     status, title, fallback_reason or None, sid),
                )
                # R1 双写：同步写入学习数据模型新表（失败不阻断主流程）
                write_r1_learning_records(conn, sid, result, task_type, essay,
                                          payload.get("question_id"), analysis.word_count(essay))
                # 统一作文保存 + 批改结果关联：只有完整批改成功（非 halted）才回写 submission_id
                draft_id = payload.get("draft_id")
                if not draft_id:
                    # 直接批改入口：自动统一保存为 essay_draft（同一套作文数据管理）
                    qyear = None
                    if qid:
                        yr = conn.execute("SELECT year FROM questions WHERE id=?", (qid,)).fetchone()
                        if yr:
                            qyear = yr["year"]
                    cur = conn.execute(
                        "INSERT INTO essay_drafts(title,question_id,section,year,task_type,content,status,word_count,created_at,updated_at,last_saved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (title, qid, analysis.section_of(task_type), qyear, task_type, essay,
                         "completed" if status == "completed" else "pending",
                         analysis.word_count(essay), db.now(), db.now(), db.now()))
                    draft_id = cur.lastrowid
                if draft_id:
                    if status == "completed":
                        import hashlib
                        content_hash = hashlib.sha256((essay or "").encode("utf-8")).hexdigest()
                        conn.execute(
                            "UPDATE essay_drafts SET latest_submission_id=?, latest_reviewed_content_hash=?, status='completed' WHERE id=?",
                            (sid, content_hash, draft_id))
                    else:
                        # HALT / 批改失败：回退为待批改，不产生虚假关联
                        conn.execute("UPDATE essay_drafts SET status='pending' WHERE id=?", (draft_id,))
                conn.commit()
                return self.send_json({"submission_id": sid, "result": result,
                                       "label": "%s · %s" % (title, db.now()[:16]),
                                       "fallback_reason": fallback_reason})

            m = re.match(r"^/api/essays/([A-Za-z0-9_-]+)/review$", path)
            if m:
                row = conn.execute("SELECT * FROM essays WHERE id=?", (m.group(1),)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                settings = db.get_settings(conn)
                rubric = json.loads((ROOT.parent / "data" / "rubric.json").read_text(encoding="utf-8"))
                qrow = conn.execute("SELECT section FROM questions WHERE id=?", (row["question_id"],)).fetchone()
                section = qrow["section"] if qrow else "B"
                review = llm.llm_review_essay(settings, row["essay_text"], section, row["source_name"] or "",
                                              rubric["sections"][section]["bands"])
                review["updated_at"] = db.now()
                conn.execute("UPDATE essays SET review_json=? WHERE id=?", (json.dumps(review, ensure_ascii=False), row["id"]))
                conn.commit()
                return self.send_json({"review": review})

            if path == "/api/planner/directions":
                qid = payload.get("question_id")
                row = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                if not row:
                    return self.send_json({"error": "question_not_found"}, 404)
                topic = payload.get("topic") or {}
                data, engine = planner.planner_directions(dict(row), topic, db.get_settings(conn))
                return self.send_json({"question_id": qid, "data": data, "engine": engine,
                                       "planner_prompt_ver": planner.PLANNER_PROMPT_VER})

            if path == "/api/planner/framework":
                qid = payload.get("question_id")
                row = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                if not row:
                    return self.send_json({"error": "question_not_found"}, 404)
                topic = payload.get("topic") or {}
                data, engine = planner.planner_framework(dict(row), topic, db.get_settings(conn))
                return self.send_json({"question_id": qid, "data": data, "engine": engine,
                                       "planner_prompt_ver": planner.PLANNER_PROMPT_VER})

            if path == "/api/planner/sentences":
                qid = payload.get("question_id")
                row = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                if not row:
                    return self.send_json({"error": "question_not_found"}, 404)
                topic = payload.get("topic") or {}
                para = payload.get("paragraph") or {}
                data, engine = planner.planner_sentences(dict(row), topic, para, db.get_settings(conn))
                return self.send_json({"question_id": qid, "data": data, "engine": engine,
                                       "planner_prompt_ver": planner.PLANNER_PROMPT_VER})

            if path == "/api/planner/draft":
                qid = payload.get("question_id")
                qrow = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                if not qrow:
                    return self.send_json({"error": "question_not_found"}, 404)
                mode = payload.get("planner_mode") or "reference"
                topic_j = json.dumps(payload.get("topic") or {}, ensure_ascii=False)
                dirs_j = json.dumps(payload.get("directions") or {}, ensure_ascii=False)
                fw_j = json.dumps(payload.get("framework") or {}, ensure_ascii=False)
                ol_j = json.dumps(payload.get("outline") or {}, ensure_ascii=False)
                if conn.execute("SELECT id FROM planner_drafts WHERE question_id=?", (qid,)).fetchone():
                    conn.execute("UPDATE planner_drafts SET planner_mode=?, topic_json=?, directions_json=?, framework_json=?, outline_json=?, updated_at=? WHERE question_id=?",
                                 (mode, topic_j, dirs_j, fw_j, ol_j, db.now(), qid))
                else:
                    conn.execute("INSERT INTO planner_drafts(question_id,section,planner_mode,topic_json,directions_json,framework_json,outline_json,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                                 (qid, qrow["section"], mode, topic_j, dirs_j, fw_j, ol_j, db.now()))
                conn.commit()
                return self.send_json({"saved": True, "question_id": qid})

            if path == "/api/planner/check":
                qid = payload.get("question_id")
                qrow = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                if not qrow:
                    return self.send_json({"error": "question_not_found"}, 404)
                topic = payload.get("topic") or {}
                outline = payload.get("outline") or {}
                return self.send_json(planner.planner_check(dict(qrow), topic, outline, db.get_settings(conn)))

            if path == "/api/essay-drafts":
                did = payload.get("id")
                title = (payload.get("title") or "未命名作文").strip()[:200]
                content = payload.get("content") or ""
                status = payload.get("status") or "writing"
                if status not in ("writing", "pending", "reviewing", "completed"):
                    status = "writing"
                word_count = len(content.split())
                now = db.now()
                if did:
                    row = conn.execute("SELECT * FROM essay_drafts WHERE id=?", (did,)).fetchone()
                    if not row:
                        return self.send_json({"error": "not_found"}, 404)
                    new_status = status
                    if row["status"] == "completed" and content != (row["content"] or ""):
                        new_status = "writing"  # 已批改作文修改后恢复写作中
                    conn.execute("UPDATE essay_drafts SET title=?, content=?, status=?, word_count=?, updated_at=?, last_saved_at=? WHERE id=?",
                                 (title, content, new_status, word_count, now, now, did))
                    conn.commit()
                    return self.send_json({"draft_id": did, "status": new_status, "saved": True})
                qid = payload.get("question_id")
                qrow = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone() if qid else None
                cur = conn.execute(
                    "INSERT INTO essay_drafts(title,question_id,section,year,task_type,content,status,word_count,created_at,updated_at,last_saved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (title, qid, qrow["section"] if qrow else (payload.get("section") or ""),
                     qrow["year"] if qrow else (payload.get("year") or 0),
                     qrow["task_type"] if qrow else (payload.get("task_type") or ""),
                     content, status, word_count, now, now, now))
                conn.commit()
                return self.send_json({"draft_id": cur.lastrowid, "status": status, "saved": True})

            if path == "/api/essay-drafts/delete":
                did = payload.get("id")
                conn.execute("DELETE FROM essay_drafts WHERE id=?", (did,))
                conn.commit()
                return self.send_json({"deleted": True, "id": did})

            if path == "/api/outlines":
                oid = payload.get("id")
                name = (payload.get("name") or "").strip()[:200]
                content = payload.get("outline_content") or ""
                etype = payload.get("essay_type") or ""
                year = payload.get("year")
                if etype not in ("A", "B"):
                    return self.send_json({"error": "invalid_essay_type"}, 400)
                if not name:
                    return self.send_json({"error": "name_required"}, 400)
                if not (content or "").strip():
                    return self.send_json({"error": "content_required"}, 400)
                if year is not None:
                    try:
                        year = int(year)
                    except (TypeError, ValueError):
                        return self.send_json({"error": "invalid_year"}, 400)
                    if year < 2005 or year > 2026:
                        return self.send_json({"error": "invalid_year"}, 400)
                now = db.now()
                if oid:
                    row = conn.execute("SELECT id FROM essay_outlines WHERE id=?", (oid,)).fetchone()
                    if not row:
                        return self.send_json({"error": "not_found"}, 404)
                    conn.execute("UPDATE essay_outlines SET name=?, essay_type=?, year=?, outline_content=?, source_question_id=?, updated_at=? WHERE id=?",
                                 (name, etype, year, content, payload.get("source_question_id"), now, oid))
                    conn.commit()
                    return self.send_json({"outline_id": oid, "saved": True})
                cur = conn.execute("INSERT INTO essay_outlines(year,essay_type,name,outline_content,source_question_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                                   (year, etype, name, content, payload.get("source_question_id"), now, now))
                conn.commit()
                return self.send_json({"outline_id": cur.lastrowid, "saved": True})

            if path == "/api/outlines/delete":
                oid = payload.get("id")
                conn.execute("DELETE FROM essay_outlines WHERE id=?", (oid,))
                conn.commit()
                return self.send_json({"deleted": True, "id": oid})

            if path == "/api/expression/check":
                feedback = llm.llm_expression_check(db.get_settings(conn), payload.get("text", ""))
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,user_text,feedback_json) VALUES (?,?,?,?)",
                    (db.now(), "expression", payload.get("text", ""), json.dumps(feedback, ensure_ascii=False)),
                )
                conn.commit()
                return self.send_json({"feedback": feedback, "scored": False})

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

            if path == "/api/practice/quiz":
                ex = payload.get("exercise") or {}
                text = str(payload.get("user_text") or "").strip()
                if not text:
                    return self.send_json({"error": "请先作答"}, 400)
                etype = str(ex.get("type") or "sentence_completion")
                settings = db.get_settings(conn)
                tpl = {
                    "pattern": ex.get("stem_en") or "",
                    "function_en": ex.get("function_en") or "",
                    "topic_hint": ex.get("stem_zh") or "",
                    "usage_zh": ex.get("fill_guide_zh") or "",
                    "example": ex.get("example") or "",
                }
                feedback = llm.llm_sentence_review(settings, text, tpl, ex.get("stem_zh") or "")
                conn.execute(
                    "INSERT INTO practice_attempts(created_at,kind,topic_id,user_text,feedback_json) VALUES (?,?,?,?,?)",
                    (db.now(), etype, ex.get("id"), text, json.dumps(feedback, ensure_ascii=False)),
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
                # 学习闭环：复练结果写 review_events + 更新 skill_states（掌握验证）
                if drill.get("error_type"):
                    record_review_event(conn, drill["error_type"], verdict)
                conn.commit()
                return self.send_json({"feedback": feedback})

            if path == "/api/revision-tasks/complete":
                tid = payload.get("task_id")
                conn.execute("UPDATE revision_tasks SET status='resolved' WHERE id=?", (tid,))
                conn.commit()
                return self.send_json({"ok": True})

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
                         row.get("word_count") or 0, norm_json_field(row.get("meta_json")),
                         norm_json_field(row.get("stage_a")), norm_json_field(row.get("stage_b")),
                         norm_json_field(row.get("stage_c")), row.get("status") or "imported"))
                counts["submissions"] = len(data.get("submissions") or [])
                for row in (data.get("practice_attempts") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO practice_attempts(id,created_at,kind,topic_id,template_id,user_text,feedback_json) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (row.get("id"), row.get("created_at") or db.now(), row.get("kind"), row.get("topic_id"),
                         row.get("template_id"), row.get("user_text") or "",
                         norm_json_field(row.get("feedback_json"))))
                counts["practice_attempts"] = len(data.get("practice_attempts") or [])
                for row in (data.get("expression_tags") or []):
                    conn.execute(
                        "INSERT OR REPLACE INTO expression_tags(id,topic_zh,source,items_json,note_zh,created_at) VALUES (?,?,?,?,?,?)",
                        (row.get("id"), row.get("topic_zh"), row.get("source") or "llm_generated",
                         norm_json_field(row.get("items_json"), "[]"), row.get("note_zh"), row.get("created_at") or db.now()))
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
                         norm_json_field(row.get("slots_json"), "{}") or "{}",
                         norm_json_field(row.get("versions_json"), "[]") or "[]",
                         norm_json_field(row.get("variables_json"), "{}") or "{}",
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
                variables = payload.get("variables") or {}
                tid = payload.get("id") or ""
                now = db.now()
                new_version = False
                if tid and conn.execute("SELECT 1 FROM template_custom WHERE id=?", (tid,)).fetchone():
                    old = conn.execute("SELECT slots_json,versions_json,variables_json FROM template_custom WHERE id=?", (tid,)).fetchone()
                    versions = safe_json(old["versions_json"], [])
                    versions.append({"at": now, "slots": safe_json(old["slots_json"], {}),
                                     "variables": safe_json(old["variables_json"], {})})
                    conn.execute(
                        "UPDATE template_custom SET name=?,section=?,variant=?,slots_json=?,versions_json=?,variables_json=?,updated_at=? WHERE id=?",
                        (name, section, variant, json.dumps(slots, ensure_ascii=False), json.dumps(versions, ensure_ascii=False),
                         json.dumps(variables, ensure_ascii=False), now, tid))
                    new_version = bool(slots)
                else:
                    tid = "TPL-" + uuid.uuid4().hex[:8]
                    conn.execute(
                        "INSERT INTO template_custom(id,name,section,variant,slots_json,versions_json,variables_json,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (tid, name, section, variant, json.dumps(slots, ensure_ascii=False), "[]",
                         json.dumps(variables, ensure_ascii=False), now, now))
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
            self.log_exception("POST", path, exc)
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
