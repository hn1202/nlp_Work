#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""weakness 规范聚合夹具验证。

验证：parallelism / parallel_structure / comparison_parallelism 合并为一个「平行结构」词条，
代表项只有一个（error 优先），总频次保持不变（3），原始历史实例仍可查（3 条）。
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import server  # noqa: E402


def main():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE submissions(id INTEGER PRIMARY KEY, created_at TEXT, question_id TEXT, "
        "title TEXT, essay_text TEXT, stage_b TEXT)")
    rows = [
        (1, "2026-01-01T00:00:00", "E2020-B", "t", "a b c",
         json.dumps({"error_list": [{"error_type": "parallelism", "severity": "suggestion",
                                     "span": "a", "correction": "c", "reason_zh": "r"}]})),
        (2, "2026-01-02T00:00:00", "E2020-B", "t", "d e f",
         json.dumps({"error_list": [{"error_type": "parallel_structure", "severity": "error",
                                     "span": "d", "correction": "c", "reason_zh": "r"}]})),
        (3, "2026-01-03T00:00:00", "E2020-B", "t", "g h i",
         json.dumps({"error_list": [{"error_type": "comparison_parallelism", "severity": "suggestion",
                                     "span": "g", "correction": "c", "reason_zh": "r"}]})),
    ]
    conn.executemany("INSERT INTO submissions VALUES (?,?,?,?,?,?)", rows)
    conn.commit()

    ranking, instances = server.weakness_ranking(conn)
    can = [r for r in ranking if r["error_type"] == "parallel_structure"]
    assert len(can) == 1, "应合并为一个平行结构词条，实际 %d 个" % len(can)
    c = can[0]
    assert c["count"] == 3, "总频次应保持 3，实际 %d" % c["count"]
    assert set(c["raw_types"]) == {"parallelism", "parallel_structure", "comparison_parallelism"}, \
        "raw_types 应保留全部原始类型，实际 %s" % c["raw_types"]
    assert c["representative"]["severity"] == "error", "代表项应 error 优先"
    assert c["representative"]["raw_type"] == "parallel_structure", "代表项应是 parallel_structure"
    assert len(instances) == 3, "原始历史应保留 3 条实例，实际 %d" % len(instances)

    print("PASS: parallelism/parallel_structure/comparison_parallelism → 1 个「平行结构」词条；"
          "count=3；代表项唯一(error 优先)；原始历史 3 条可查。")
    conn.close()


if __name__ == "__main__":
    main()
