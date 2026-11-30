#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SQLite 数据层：初始化、种子导入、通用查询。零第三方依赖。"""

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "app" / "data" / "app.db"
SEED_QUESTIONS = ROOT / "data" / "seed" / "exam_data.json"
SEED_TOPICS = ROOT / "data" / "topics.json"
SEED_TEMPLATES = ROOT / "data" / "templates.json"

# 数据库结构版本（R0 起引入）：每次建表/加列/改索引 +1，见 文档/版本管理规范.md
SCHEMA_VERSION = 3


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def connect():
    """打开数据库连接。

    并发要点（服务为 ThreadingHTTPServer，多线程共用同一个库文件）：
    - WAL 模式：读写不互斥，读请求不会被写事务阻塞，避免偶发 "database is locked"；
    - busy_timeout：写锁竞争时等待而非立刻抛异常；
    - timeout=30：与 busy_timeout 配合，锁等待期间不立即失败。
    保留 Python 默认的事务托管（isolation_level 留空），使同一连接内的
    多条语句仍可由调用点用 conn.commit() 一次性提交。
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA synchronous = NORMAL")
    except sqlite3.OperationalError:
        # 某些文件系统（如网络盘）不支持 WAL，退回默认模式即可，不影响功能
        pass
    return conn


def init_db():
    conn = connect()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS content_store (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL,
            raw_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questions (
            id TEXT PRIMARY KEY,
            year INTEGER NOT NULL,
            section TEXT NOT NULL,
            task_type TEXT NOT NULL,
            prompt_text TEXT,
            topic_zh TEXT,
            topic_terms_en TEXT,
            prompt_source_url TEXT,
            verified INTEGER NOT NULL DEFAULT 1,
            note TEXT
        );
        CREATE TABLE IF NOT EXISTS essays (
            id TEXT PRIMARY KEY,
            question_id TEXT NOT NULL REFERENCES questions(id),
            essay_text TEXT NOT NULL,
            source_name TEXT,
            source_url TEXT,
            band_claim TEXT,
            verified INTEGER NOT NULL DEFAULT 1,
            features_json TEXT
        );
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            question_id TEXT,
            section TEXT,
            task_type TEXT,
            prompt_text TEXT NOT NULL,
            essay_text TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            meta_json TEXT,
            stage_a TEXT,
            stage_b TEXT,
            stage_c TEXT,
            status TEXT NOT NULL DEFAULT 'stored'
        );
        CREATE TABLE IF NOT EXISTS topics (
            id TEXT PRIMARY KEY,
            section TEXT NOT NULL,
            title_zh TEXT NOT NULL,
            source TEXT,
            content_zh TEXT,
            keywords_en TEXT,
            tags_json TEXT
        );
        CREATE TABLE IF NOT EXISTS template_sentences (
            id TEXT PRIMARY KEY,
            function_en TEXT NOT NULL,
            pattern TEXT NOT NULL,
            example TEXT,
            tier TEXT,
            usage_zh TEXT,
            topic_hint TEXT
        );
        CREATE TABLE IF NOT EXISTS practice_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL,
            topic_id TEXT,
            template_id TEXT,
            user_text TEXT NOT NULL,
            feedback_json TEXT
        );
        CREATE TABLE IF NOT EXISTS key_descriptions (
            id TEXT PRIMARY KEY,
            question_id TEXT,
            role TEXT NOT NULL,
            en_text TEXT NOT NULL,
            zh_hint TEXT,
            tier TEXT,
            source TEXT NOT NULL DEFAULT 'llm',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS expression_tags (
            id TEXT PRIMARY KEY,
            topic_zh TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL DEFAULT 'llm_generated',
            items_json TEXT NOT NULL,
            note_zh TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS template_custom (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            section TEXT NOT NULL,
            variant TEXT NOT NULL DEFAULT '',
            slots_json TEXT NOT NULL,
            versions_json TEXT NOT NULL DEFAULT '[]',
            variables_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS essay_drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            question_id TEXT,
            section TEXT,
            year INTEGER,
            task_type TEXT,
            content TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'writing',
            word_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_saved_at TEXT NOT NULL,
            latest_submission_id INTEGER,
            latest_reviewed_content_hash TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_essay_drafts_question ON essay_drafts(question_id);
        CREATE TABLE IF NOT EXISTS essay_outlines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year INTEGER,
            essay_type TEXT NOT NULL,
            name TEXT NOT NULL,
            outline_content TEXT NOT NULL DEFAULT '',
            source_question_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_outlines_year_type ON essay_outlines(year, essay_type);
        CREATE TABLE IF NOT EXISTS planner_drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id TEXT NOT NULL,
            section TEXT NOT NULL,
            planner_mode TEXT NOT NULL DEFAULT 'reference',
            topic_json TEXT,
            directions_json TEXT,
            framework_json TEXT,
            outline_json TEXT,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_questions_year_section ON questions(year, section);
        CREATE INDEX IF NOT EXISTS idx_essays_question ON essays(question_id);
        CREATE INDEX IF NOT EXISTS idx_attempts_topic ON practice_attempts(topic_id);

        -- R1 学习数据模型（写作会话 → 版本 → 评审 → 错误实例 → 复习），与旧 submissions 双写并行
        CREATE TABLE IF NOT EXISTS writing_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id TEXT,
            mode TEXT NOT NULL DEFAULT 'practice',
            status TEXT NOT NULL DEFAULT 'draft',
            goal TEXT,
            started_at TEXT NOT NULL,
            completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS essay_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES writing_sessions(id),
            version_no INTEGER NOT NULL DEFAULT 1,
            essay_text TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE(session_id, version_no)
        );
        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            essay_version_id INTEGER NOT NULL REFERENCES essay_versions(id),
            submission_id INTEGER,
            engine TEXT NOT NULL,
            model TEXT,
            prompt_version TEXT,
            rubric_version TEXT,
            stage_json TEXT NOT NULL,
            fallback_reason TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS error_instances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assessment_id INTEGER NOT NULL REFERENCES assessments(id),
            submission_id INTEGER,
            canonical_type TEXT NOT NULL,
            raw_type TEXT,
            skill TEXT,
            span TEXT NOT NULL,
            severity TEXT NOT NULL,
            correction TEXT,
            reason_zh TEXT,
            paragraph_index INTEGER,
            sentence_index INTEGER
        );
        CREATE TABLE IF NOT EXISTS revision_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES writing_sessions(id),
            source_error_id INTEGER,
            action_zh TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            resolved_in_version_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS skill_states (
            skill_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'learning',
            priority REAL NOT NULL DEFAULT 0,
            last_result TEXT,
            due_at TEXT,
            evidence_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS review_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            skill_id TEXT NOT NULL,
            source_id INTEGER,
            question_id TEXT,
            result TEXT NOT NULL,
            reviewed_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_question ON writing_sessions(question_id);
        CREATE INDEX IF NOT EXISTS idx_versions_session ON essay_versions(session_id);
        CREATE INDEX IF NOT EXISTS idx_assessments_version ON assessments(essay_version_id);
        CREATE INDEX IF NOT EXISTS idx_errors_canonical ON error_instances(canonical_type);
        CREATE INDEX IF NOT EXISTS idx_errors_submission ON error_instances(submission_id);
        CREATE INDEX IF NOT EXISTS idx_review_skill ON review_events(skill_id);
        """
    )
    conn.commit()

    # v1.3.0 增量迁移：模板句库增加来源字段，用于区分项目原创与既往练习对话导入。
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(template_sentences)")}
    if "source" not in cols:
        conn.execute("ALTER TABLE template_sentences ADD COLUMN source TEXT DEFAULT 'project-original'")
        conn.commit()

    # v1.8.0：批改记录增加可读名称（批改对象 + 时间），范文增加预评测结果。
    sub_cols = {r["name"] for r in conn.execute("PRAGMA table_info(submissions)")}
    if "title" not in sub_cols:
        conn.execute("ALTER TABLE submissions ADD COLUMN title TEXT")
        conn.commit()
    essay_cols = {r["name"] for r in conn.execute("PRAGMA table_info(essays)")}
    if "review_json" not in essay_cols:
        conn.execute("ALTER TABLE essays ADD COLUMN review_json TEXT")
        conn.commit()

    sub_cols2 = {r["name"] for r in conn.execute("PRAGMA table_info(submissions)")}
    if "fallback_reason" not in sub_cols2:
        conn.execute("ALTER TABLE submissions ADD COLUMN fallback_reason TEXT")
        conn.commit()

    # v1.8.2 遗留：模考复盘结果缓存（F6，模块已移除；列保留以兼容历史数据）。
    sub_cols3 = {r["name"] for r in conn.execute("PRAGMA table_info(submissions)")}
    if "f6_json" not in sub_cols3:
        conn.execute("ALTER TABLE submissions ADD COLUMN f6_json TEXT")
        conn.commit()

    # v1.8.0：回填历史批改记录的可读名称（19大作文 / 20小作文）。
    conn.execute(
        "UPDATE submissions SET title = (SELECT printf('%02d%s作文', q.year % 100, "
        "CASE q.section WHEN 'B' THEN '大' ELSE '小' END) FROM questions q WHERE q.id = submissions.question_id) "
        "WHERE (title IS NULL OR title = '') AND question_id IS NOT NULL AND question_id IN (SELECT id FROM questions)"
    )
    conn.commit()

    # v1.5.0：题目增加英文主题词，供语义相关性判定；每次启动按种子刷新。
    qcols = {r["name"] for r in conn.execute("PRAGMA table_info(questions)")}
    if "topic_terms_en" not in qcols:
        conn.execute("ALTER TABLE questions ADD COLUMN topic_terms_en TEXT")
        conn.commit()
    seed_questions = json.loads(SEED_QUESTIONS.read_text(encoding="utf-8"))["questions"]
    for q in seed_questions:
        conn.execute("UPDATE questions SET topic_terms_en=? WHERE id=?",
                     (q.get("topic_terms_en", ""), q["id"]))
    conn.commit()

    # v1.8.2：追加 2025/2026 真题（INSERT OR IGNORE，幂等，不影响已有题目与范文）。
    for q in seed_questions:
        if q["year"] >= 2025:
            conn.execute(
                "INSERT OR IGNORE INTO questions(id,year,section,task_type,prompt_text,topic_zh,topic_terms_en,prompt_source_url,verified,note) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (q["id"], q["year"], q["section"], q["task_type"], q.get("prompt_text"),
                 q.get("topic_zh"), q.get("topic_terms_en", ""), q.get("prompt_source_url"),
                 int(bool(q.get("verified", True))), q.get("note")),
            )
    conn.commit()

    # v1.8.3：追加 2025/2026 参考范文（INSERT OR IGNORE，幂等；不动已有 80 篇范文）。
    # 注意：essays 只在 questions 表为空时随种子整体导入，故对既有库需单独迁移新增范文。
    seed_essays = json.loads(SEED_QUESTIONS.read_text(encoding="utf-8")).get("essays", [])
    for e in seed_essays:
        qid = e.get("question_id", "")
        m = re.match(r"^E(\d{4})-", qid)
        if not m or int(m.group(1)) < 2025:
            continue
        conn.execute(
            "INSERT OR IGNORE INTO essays(id,question_id,essay_text,source_name,source_url,band_claim,verified,features_json) "
            "VALUES (?,?,?,?,?,?,?,NULL)",
            (e["id"], qid, e.get("essay_text"), e.get("source_name"), e.get("source_url"),
             e.get("band_claim"), int(bool(e.get("verified", True)))),
        )
    conn.commit()

    if conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0:
        seed = json.loads(SEED_QUESTIONS.read_text(encoding="utf-8"))
        for q in seed["questions"]:
            conn.execute(
                "INSERT OR IGNORE INTO questions VALUES (?,?,?,?,?,?,?,?,?,?)",
                (q["id"], q["year"], q["section"], q["task_type"], q.get("prompt_text"),
                 q.get("topic_zh"), q.get("topic_terms_en", ""), q.get("prompt_source_url"),
                 int(bool(q.get("verified", True))), q.get("note")),
            )
        for e in seed["essays"]:
            conn.execute(
                "INSERT OR IGNORE INTO essays VALUES (?,?,?,?,?,?,?,?)",
                (e["id"], e["question_id"], e["essay_text"], e.get("source_name"),
                 e.get("source_url"), e.get("band_claim"), int(bool(e.get("verified", True))), None),
            )
        conn.commit()

    if conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0] == 0:
        seed = json.loads(SEED_TOPICS.read_text(encoding="utf-8"))
        for t in seed["topics"]:
            conn.execute(
                "INSERT OR IGNORE INTO topics VALUES (?,?,?,?,?,?,?)",
                (t["id"], t["section"], t["title_zh"], t.get("source"), t.get("content_zh"),
                 json.dumps(t.get("keywords_en", []), ensure_ascii=False),
                 json.dumps(t.get("tags", []), ensure_ascii=False)),
            )
        conn.commit()

    # 模板句是静态资产：每次启动按文件覆盖写入，确保导入的新句式立即可用；
    # 用户练习记录存放在 practice_attempts，不受模板刷新影响。
    seed = json.loads(SEED_TEMPLATES.read_text(encoding="utf-8"))
    for t in seed["templates"]:
        conn.execute(
            "INSERT OR REPLACE INTO template_sentences VALUES (?,?,?,?,?,?,?,?)",
            (t["id"], t["function"], t["pattern"], t.get("example"), t.get("tier"),
             t.get("usage_zh"), t.get("topic_hint"), t.get("source", "project-original")),
        )
    conn.commit()

    defaults = {
        "api_base": "",
        "api_key": "",
        "model": "",
        "prompt_version": "1.8.3",
    }
    for k, v in defaults.items():
        conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", (k, v))
    conn.execute("UPDATE settings SET value=? WHERE key='prompt_version'", ("1.8.3",))
    conn.commit()
    conn.close()
    return str(DB_PATH)


def rows_to_list(rows):
    return [dict(r) for r in rows]


def rebuild_learning_records(conn):
    """重建学习数据模型新表：清空 5 张核心表后按 submissions 回填（幂等）。

    供 R1 迁移脚本与 self_test 清理共用，保证「新旧一致」。revision_tasks 的
    session_id 外键引用 writing_sessions，必须随 writing_sessions 一并清空；
    skill_states / review_events 无外键、由 sync_skill_states / record_review_event
    另行维护，当前不在本函数重建。
    """
    et_path = ROOT / "data" / "error_types.json"
    alias, skill = {}, {}
    try:
        d = json.loads(et_path.read_text(encoding="utf-8"))
        alias = d.get("alias_map", {})
        skill = {t.get("canonical"): t.get("skill") for t in d.get("error_types", [])}
    except (OSError, ValueError):
        pass

    for t in ("error_instances", "revision_tasks", "assessments", "essay_versions", "writing_sessions"):
        conn.execute("DELETE FROM " + t)
        conn.execute("DELETE FROM sqlite_sequence WHERE name=?", (t,))

    for s in rows_to_list(conn.execute("SELECT * FROM submissions ORDER BY id")):
        stage_b = None
        try:
            stage_b = json.loads(s["stage_b"]) if s.get("stage_b") else None
        except (json.JSONDecodeError, TypeError):
            pass
        if not stage_b:
            continue
        ts_ = s.get("created_at") or now()
        status = "completed" if s.get("status") == "completed" else "halted"
        sid = s["id"]
        cur = conn.execute(
            "INSERT INTO writing_sessions(question_id,mode,status,started_at) VALUES (?,?,?,?)",
            (s.get("question_id"), "practice", status, ts_))
        session_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO essay_versions(session_id,version_no,essay_text,word_count,created_at) VALUES (?,?,?,?,?)",
            (session_id, 1, s.get("essay_text") or "", s.get("word_count") or 0, ts_))
        version_id = cur.lastrowid
        stages = {}
        for k in ("A", "B", "C"):
            v = s.get("stage_" + k.lower())
            if v:
                try:
                    stages[k] = json.loads(v)
                except (json.JSONDecodeError, TypeError):
                    stages[k] = v
        engine = "local-rule" if s.get("fallback_reason") else "llm"
        cur = conn.execute(
            "INSERT INTO assessments(essay_version_id,submission_id,engine,prompt_version,rubric_version,stage_json,fallback_reason,created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (version_id, sid, engine, "1.8.0", "1.0", json.dumps(stages, ensure_ascii=False),
             s.get("fallback_reason"), ts_))
        assess_id = cur.lastrowid
        for e in stage_b.get("error_list", []):
            raw = e.get("error_type") or ""
            can = alias.get(raw, raw or "unknown")
            cur = conn.execute(
                "INSERT INTO error_instances(assessment_id,submission_id,canonical_type,raw_type,skill,span,severity,correction,reason_zh,paragraph_index,sentence_index) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (assess_id, sid, can, raw, skill.get(can), e.get("span") or "",
                 e.get("severity") or "suggestion", e.get("correction"), e.get("reason_zh"),
                 e.get("paragraph_index"), e.get("sentence_index")))
            # 与 write_r1_learning_records 一致：每条错误生成一条待办修改任务
            action = "修改「%s」：%s" % (e.get("span") or "", e.get("correction") or "")
            conn.execute(
                "INSERT INTO revision_tasks(session_id,source_error_id,action_zh,status) VALUES (?,?,?,?)",
                (session_id, cur.lastrowid, action[:200], "pending"))
    conn.commit()


def log_upload(conn, kind, payload):
    conn.execute(
        "INSERT INTO content_store(created_at,kind,raw_json) VALUES (?,?,?)",
        (now(), kind, json.dumps(payload, ensure_ascii=False)),
    )
    conn.commit()


def get_settings(conn):
    return {r["key"]: r["value"] for r in conn.execute("SELECT key,value FROM settings")}


if __name__ == "__main__":
    print(init_db())
