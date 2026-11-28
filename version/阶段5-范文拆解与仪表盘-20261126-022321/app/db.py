#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SQLite 数据层：初始化、种子导入、通用查询。零第三方依赖。"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "app" / "data" / "app.db"
SEED_QUESTIONS = ROOT / "data" / "seed" / "exam_data.json"
SEED_TOPICS = ROOT / "data" / "topics.json"
SEED_TEMPLATES = ROOT / "data" / "templates.json"


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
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
        CREATE INDEX IF NOT EXISTS idx_questions_year_section ON questions(year, section);
        CREATE INDEX IF NOT EXISTS idx_essays_question ON essays(question_id);
        CREATE INDEX IF NOT EXISTS idx_attempts_topic ON practice_attempts(topic_id);
        """
    )
    conn.commit()

    # v1.3.0 增量迁移：模板句库增加来源字段，用于区分项目原创与既往练习对话导入。
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(template_sentences)")}
    if "source" not in cols:
        conn.execute("ALTER TABLE template_sentences ADD COLUMN source TEXT DEFAULT 'project-original'")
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
        "prompt_version": "1.2.0",
    }
    for k, v in defaults.items():
        conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", (k, v))
    conn.commit()
    conn.close()
    return str(DB_PATH)


def rows_to_list(rows):
    return [dict(r) for r in rows]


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
