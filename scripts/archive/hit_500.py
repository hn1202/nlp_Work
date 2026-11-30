#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""高频并发撞击：用多线程持续压三个曾出 500 的读接口，
同时由后台执行 self_test 的真实写操作（analyze / self-test submit / cleanup）。

服务端已开启 [app][ERROR] 异常落盘，一旦复现 500 即可从日志读到真实 traceback。
用法：python scripts/hit_500.py [秒数]
"""
import json
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8765"
HOT = ["/api/questions/E2024-B", "/api/dashboard", "/api/essays/M2019-B-1/deconstruct",
       "/api/submissions", "/api/error-book", "/api/drill"]


def req(path, payload=None, timeout=120):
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
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 120.0
    stop = threading.Event()
    lock = threading.Lock()
    hits = []
    counts = {"n": 0, "err": 0}

    def worker(path):
        while not stop.is_set():
            code, body = req(path, timeout=30)
            with lock:
                counts["n"] += 1
                if code >= 500 or code == -1:
                    counts["err"] += 1
                    hits.append((path, code, body[:900]))
                    stop.set()   # 撞到即停，尽快固化现场

    ts = []
    for p in HOT:
        for _ in range(3):        # 每个接口 3 个线程 = 18 并发
            ts.append(threading.Thread(target=worker, args=(p,), daemon=True))
    for t in ts:
        t.start()

    t0 = time.time()
    while time.time() - t0 < seconds and not stop.is_set():
        time.sleep(0.5)

    stop.set()
    for t in ts:
        t.join(timeout=10)

    print("=" * 66)
    print("总请求 %d，错误 %d，耗时 %.1fs" % (counts["n"], counts["err"], time.time() - t0))
    seen = set()
    for path, code, body in hits:
        if path in seen:
            continue
        seen.add(path)
        print("-" * 66)
        print("%s -> %s" % (path, code))
        try:
            d = json.loads(body)
            print("  error:", str(d.get("error"))[:300])
            if d.get("trace"):
                print("  trace:", d["trace"][-600:])
        except Exception:
            print("  body:", body[:400])
    if not hits:
        print("未撞出 5xx")
    return 0


if __name__ == "__main__":
    sys.exit(main())
