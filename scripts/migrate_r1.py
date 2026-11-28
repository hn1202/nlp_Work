#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R1 迁移：把历史 submissions 回填到学习数据模型新表（幂等，可重复执行）。

步骤：迁移前备份 → 幂等建表 → 回填（writing_sessions/essay_versions/assessments/error_instances）
     → 新旧错误数对比校验。
原则：只新增，不改写 submissions 原文；重复执行跳过已迁移的 submission。
"""
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import db  # noqa: E402

_ET = json.loads((ROOT / "data" / "error_types.json").read_text(encoding="utf-8"))
ALIAS = _ET["alias_map"]
SKILL = {t["canonical"]: t["skill"] for t in _ET["error_types"]}


def canonicalize(raw):
    return ALIAS.get(raw, raw or "unknown")


def main():
    # 1) 迁移前备份
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup = ROOT / "version" / ("R1-迁移前-%s" % ts)
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(db.DB_PATH, backup / "app.db")
    print("[备份] %s/app.db" % backup)

    # 2) 幂等建表（含种子刷新，安全）
    db.init_db()
    conn = db.connect()

    # 3) 回填历史
    migrated = {r[0] for r in conn.execute("SELECT DISTINCT submission_id FROM assessments WHERE submission_id IS NOT NULL")}
    rows = db.rows_to_list(conn.execute("SELECT * FROM submissions ORDER BY id"))
    n_sess = n_ver = n_assess = n_err = 0
    for s in rows:
        sid = s["id"]
        if sid in migrated:
            continue
        stage_b = None
        try:
            stage_b = json.loads(s["stage_b"]) if s.get("stage_b") else None
        except (json.JSONDecodeError, TypeError):
            pass
        if not stage_b:
            continue  # 只迁移有批改结果的记录
        ts_ = s.get("created_at") or db.now()
        status = "completed" if s.get("status") == "completed" else "halted"

        cur = conn.execute(
            "INSERT INTO writing_sessions(question_id,mode,status,started_at) VALUES (?,?,?,?)",
            (s.get("question_id"), "practice", status, ts_))
        session_id = cur.lastrowid
        n_sess += 1

        cur = conn.execute(
            "INSERT INTO essay_versions(session_id,version_no,essay_text,word_count,created_at) VALUES (?,?,?,?,?)",
            (session_id, 1, s.get("essay_text") or "", s.get("word_count") or 0, ts_))
        version_id = cur.lastrowid
        n_ver += 1

        stages = {}
        for k in ("A", "B", "C"):
            v = s.get("stage_" + k.lower())
            if v:
                try:
                    stages[k] = json.loads(v)
                except (json.JSONDecodeError, TypeError):
                    stages[k] = v
        engine = "local-rule" if s.get("fallback_reason") else "llm"  # 近似值，供审计
        cur = conn.execute(
            "INSERT INTO assessments(essay_version_id,submission_id,engine,prompt_version,rubric_version,stage_json,fallback_reason,created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (version_id, sid, engine, "1.8.0", "1.0", json.dumps(stages, ensure_ascii=False),
             s.get("fallback_reason"), ts_))
        assess_id = cur.lastrowid
        n_assess += 1

        for e in stage_b.get("error_list", []):
            raw = e.get("error_type") or ""
            can = canonicalize(raw)
            conn.execute(
                "INSERT INTO error_instances(assessment_id,submission_id,canonical_type,raw_type,skill,span,severity,correction,reason_zh,paragraph_index,sentence_index) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (assess_id, sid, can, raw, SKILL.get(can), e.get("span") or "",
                 e.get("severity") or "suggestion", e.get("correction"), e.get("reason_zh"),
                 e.get("paragraph_index"), e.get("sentence_index")))
            n_err += 1
    conn.commit()

    # 4) 校验：新旧错误数对比
    old_total = 0
    for row in conn.execute("SELECT stage_b FROM submissions WHERE stage_b IS NOT NULL"):
        try:
            old_total += len(json.loads(row["stage_b"]).get("error_list", []))
        except (json.JSONDecodeError, TypeError):
            pass
    new_total = conn.execute("SELECT COUNT(*) FROM error_instances").fetchone()[0]
    conn.close()

    print("[回填] sessions=%d versions=%d assessments=%d errors=%d" % (n_sess, n_ver, n_assess, n_err))
    print("[校验] 旧 stage_b 错误总数=%d ｜ 新 error_instances=%d ｜ 一致=%s" % (
        old_total, new_total, "是" if old_total == new_total else "否(差 %d)" % (new_total - old_total)))


if __name__ == "__main__":
    main()
