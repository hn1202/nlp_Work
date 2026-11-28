#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""§7 REGRESSION_SUITE 可执行回归器。

用法：
  python scripts/regression.py                 # 跑 tests/fixtures/*.json
  python scripts/regression.py --filter R-01   # 只跑指定 regression id

每个 fixture:
{
  "id": "R-06",
  "case": "F3A-T1",
  "request": {"feature": "F3", "stage": "STAGE_A", "payload": {...}, "context": {...}},
  "expected": "PASS" | "FAIL"
}
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
VALIDATE = ROOT / "scripts" / "validate.py"


def run_fixture(fx):
    req = fx["request"]
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        env_path = td / "envelope.json"
        ctx_path = td / "context.json"
        envelope = {
            "feature": req["feature"],
            "stage": req.get("stage", "NA"),
            "prompt_version": req.get("prompt_version", "1.7.0"),
            "payload": req["payload"],
        }
        env_path.write_text(json.dumps(envelope, ensure_ascii=False), encoding="utf-8")
        ctx_path.write_text(json.dumps(req.get("context", {}), ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(VALIDATE), "--envelope", str(env_path), "--context", str(ctx_path)],
            capture_output=True, text=True, encoding="utf-8",
        )
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = {"status": "ERROR", "detail": proc.stdout + proc.stderr}
    actual = report.get("status", "ERROR")
    expected = fx.get("expected", "PASS")
    return {
        "id": fx.get("id"),
        "case": fx.get("case"),
        "expected": expected,
        "actual": actual,
        "pass": actual == expected,
        "violations": report.get("violations", []),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--filter", default=None)
    args = ap.parse_args()

    files = sorted(FIXTURES.glob("*.json"))
    if not files:
        print(json.dumps({"status": "ERROR", "detail": "no fixtures found"}, ensure_ascii=False))
        return 2

    results = []
    for path in files:
        fx = json.loads(path.read_text(encoding="utf-8"))
        if args.filter and fx.get("id") != args.filter:
            continue
        results.append(run_fixture(fx))

    passed = sum(1 for r in results if r["pass"])
    out = {
        "status": "PASS" if passed == len(results) else "FAIL",
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
