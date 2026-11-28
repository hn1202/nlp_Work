#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地记忆写入/聚合工具（PG1-WRITING-TOOL-SPEC §2.4 / O2 / O4）。

用法：
  python scripts/memory.py init
  python scripts/memory.py record --feature F3 --stage STAGE_B --payload stage_b.json --task-type Postgrad1B_Cartoon
  python scripts/memory.py record --feature F3 --stage STAGE_C --payload stage_c.json
  python scripts/memory.py record --feature F4 --payload f4.json
  python scripts/memory.py aggregate          # 输出 F5 用的 error_type 频次降序 JSON
  python scripts/memory.py show
"""

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "memory" / "error_history.json"
SESSION = ROOT / "memory" / "session_state.json"


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load(path, default):
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def cmd_init(_args):
    save(HISTORY, load(HISTORY, {"schema_version": "1.0", "records": []}))
    save(SESSION, load(SESSION, {
        "schema_version": "1.0",
        "last_completed_feature": None,
        "last_stage": None,
        "last_error_list": [],
        "last_band_verdict": None,
        "f4_reusable": {"skeleton_patterns": [], "topic_lexicon": []},
        "updated_at": None,
    }))
    print(json.dumps({"status": "OK", "history": str(HISTORY), "session": str(SESSION)}, ensure_ascii=False))


def cmd_record(args):
    payload_path = Path(args.payload)
    with open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    if isinstance(payload, dict) and "payload" in payload:
        payload = payload["payload"]

    hist = load(HISTORY, {"schema_version": "1.0", "records": []})
    sess = load(SESSION, {"schema_version": "1.0", "last_completed_feature": None,
                          "last_stage": None, "last_error_list": [], "last_band_verdict": None,
                          "f4_reusable": {"skeleton_patterns": [], "topic_lexicon": []},
                          "updated_at": None})
    ts = now()

    if args.feature == "F3" and args.stage == "STAGE_B":
        errors = payload.get("error_list", [])
        sess["last_error_list"] = errors
        sess["last_stage"] = "STAGE_B"
        sess["last_completed_feature"] = "F3"
        hist["records"].append({
            "ts": ts,
            "feature": "F3",
            "stage": "STAGE_B",
            "task_type": args.task_type,
            "error_list": errors,
        })
    elif args.feature == "F3" and args.stage == "STAGE_C":
        sess["last_band_verdict"] = payload
        sess["last_stage"] = "STAGE_C"
        sess["last_completed_feature"] = "F3"
    elif args.feature == "F3" and args.stage == "STAGE_A":
        sess["last_stage"] = "STAGE_A"
        sess["last_completed_feature"] = None
        if payload.get("compliant") is False:
            sess["last_error_list"] = []
            sess["last_band_verdict"] = None
    elif args.feature == "F4":
        sess["f4_reusable"] = {
            "skeleton_patterns": payload.get("skeleton_patterns", []),
            "topic_lexicon": payload.get("topic_lexicon", []),
        }
        sess["last_completed_feature"] = "F4"
    else:
        sess["last_completed_feature"] = args.feature

    sess["updated_at"] = ts
    save(HISTORY, hist)
    save(SESSION, sess)
    print(json.dumps({"status": "OK", "feature": args.feature, "stage": args.stage,
                      "records": len(hist["records"]), "updated_at": ts}, ensure_ascii=False))


def cmd_aggregate(_args):
    hist = load(HISTORY, {"records": []})
    counter = Counter()
    for rec in hist.get("records", []):
        for err in rec.get("error_list", []):
            if isinstance(err, dict) and err.get("error_type"):
                counter[err["error_type"]] += 1
    ranking = [{"error_type": k, "count": v} for k, v in counter.most_common()]
    print(json.dumps({"total_records": len(hist.get("records", [])),
                      "frequency_ranking": ranking}, ensure_ascii=False, indent=2))


def cmd_show(_args):
    print(json.dumps({"error_history": load(HISTORY, {}), "session_state": load(SESSION, {})},
                     ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init")

    rec = sub.add_parser("record")
    rec.add_argument("--feature", required=True)
    rec.add_argument("--stage", default="NA")
    rec.add_argument("--payload", required=True)
    rec.add_argument("--task-type", default=None)

    sub.add_parser("aggregate")
    sub.add_parser("show")

    args = ap.parse_args()
    cmds = {"init": cmd_init, "record": cmd_record, "aggregate": cmd_aggregate, "show": cmd_show}
    return cmds[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
