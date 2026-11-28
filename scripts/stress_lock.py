#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并发压力验证：真实 LLM 写请求 + 多读线程 + cleanup 式 DELETE 并发。

场景对齐 self_test.py 的真实执行形态：
  - POST /api/analyze（LLM 长写事务）
  - GET  /api/questions/E2024-B、/api/dashboard、/api/essays/.../deconstruct
  - cleanup()：DELETE FROM submissions / practice_attempts / content_store

验证目标：并发期间读接口不得出现 5xx。
"""
import json
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8765"
READ_PATHS = ["/api/questions/E2024-B", "/api/dashboard", "/api/essays/M2019-B-1/deconstruct",
              "/api/submissions", "/api/error-book"]

_c = sqlite3.connect(str(ROOT / "app" / "data" / "app.db"))
_r = _c.execute("SELECT essay_text FROM essays WHERE id='M2024-B-2'").fetchone()
ESSAY = _r[0] if _r else "test"
PROMPT = ("Part B 52. Directions: Write an essay based on the picture below. In your essay. "
          "you should 1) describe the picture and the chart briefly. 2) interpret the implied meaning. "
          "and 3) give your comments. Write your answer in 160-200 words on the ANSWER SHEET. (20 points)")


def req(path, payload=None, timeout=300):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    r = urllib.request.Request(BASE + path, data=data,
                               headers={"Content-Type": "application/json"} if data else {},
                               method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, repr(e)


def main():
    errors = []
    lock = threading.Lock()
    stop = threading.Event()
    counts = {"read": 0, "err": 0}

    def reader(path):
        while not stop.is_set():
            code, body = req(path, timeout=60)
            with lock:
                counts["read"] += 1
                if code >= 500 or code == -1:
                    counts["err"] += 1
                    errors.append((path, code, body[:800]))
            time.sleep(0.05)

    def deleter():
        """模拟 self_test.cleanup()：删表 + 重置自增序列。"""
        try:
            c = sqlite3.connect(str(ROOT / "app" / "data" / "app.db"), timeout=30)
            for t in ("submissions", "practice_attempts", "content_store"):
                c.execute("DELETE FROM " + t)
                c.execute("DELETE FROM sqlite_sequence WHERE name=?", (t,))
            c.commit()
            c.close()
        except Exception as e:
            with lock:
                errors.append(("DELETE", -1, repr(e)))

    rs = [threading.Thread(target=reader, args=(p,), daemon=True) for p in READ_PATHS]
    for t in rs:
        t.start()
    time.sleep(0.5)

    print("[1/3] DELETE（cleanup 场景）...", flush=True)
    dt = threading.Thread(target=deleter, daemon=True)
    dt.start()

    print("[2/3] POST /api/analyze（LLM 写路径）...", flush=True)
    t0 = time.time()
    code, body = req("/api/analyze", {"question_id": "E2024-B", "essay_text": ESSAY,
                                       "prompt_text": PROMPT, "task_type": "Postgrad1B_Chart"})
    print("      -> %s，耗时 %.1fs" % (code, time.time() - t0), flush=True)

    print("[3/3] 再次 DELETE（清理写事务）...", flush=True)
    dt2 = threading.Thread(target=deleter, daemon=True)
    dt2.start()

    time.sleep(2.0)
    stop.set()
    for t in rs:
        t.join(timeout=30)

    print("=" * 66)
    print("读请求 %d 次，错误 %d 次" % (counts["read"], counts["err"]))
    if errors:
        seen = set()
        for path, code, body in errors:
            if path in seen:
                continue
            seen.add(path)
            print("-" * 66)
            print("%s -> %s" % (path, code))
            try:
                d = json.loads(body)
                print("  error:", str(d.get("error"))[:250])
                if d.get("trace"):
                    print("  trace:", d["trace"][-400:])
            except Exception:
                print("  body:", body[:300])
        return 1
    print("✅ 并发期间读接口无 5xx")
    return 0


if __name__ == "__main__":
    sys.exit(main())
