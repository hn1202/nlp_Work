#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地网页服务的一键启停控制。

用法：
  python scripts/control.py start [--no-browser]
  python scripts/control.py stop
  python scripts/control.py restart [--no-browser]
  python scripts/control.py status
  python scripts/control.py toggle [--no-browser]

只管理服务在 127.0.0.1:8765，不影响其他端口。PID 与日志放在 app/data/。
"""

import argparse
import os
import re
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PID_FILE = ROOT / "app" / "data" / "server.pid"
LOG_FILE = ROOT / "app" / "data" / "server.log"
SERVER = ROOT / "app" / "server.py"
URL = "http://127.0.0.1:8765"
PORT = 8765


def _run(args, timeout=20):
    return subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def port_pids():
    """返回当前监听 8765 的进程 ID 列表。"""
    pids = set()
    try:
        if os.name == "nt":
            out = _run(["netstat", "-ano", "-p", "tcp"]).stdout
            for line in out.splitlines():
                m = re.match(r"^\s*TCP\s+\S+:%d\s+\S+\s+LISTENING\s+(\d+)\s*$" % PORT, line)
                if m:
                    pids.add(int(m.group(1)))
        else:
            out = _run(["lsof", "-ti", "tcp:%d" % PORT]).stdout
            for token in out.replace(",", " ").split():
                if token.isdigit():
                    pids.add(int(token))
    except Exception:
        pass
    return sorted(pids)


def pid_from_file():
    try:
        return int(PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:
        return None


def alive(pid):
    if not pid:
        return False
    try:
        if os.name == "nt":
            out = _run(["tasklist", "/FI", "PID eq %d" % pid]).stdout
            return str(pid) in out and "INFO:" not in out.upper()
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def running_pids():
    found = set(port_pids())
    saved = pid_from_file()
    if alive(saved):
        found.add(saved)
    return sorted(found)


def health_ok():
    try:
        with urllib.request.urlopen(URL + "/api/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def _kill(pid):
    try:
        if os.name == "nt":
            _run(["taskkill", "/PID", str(pid), "/T", "/F"], timeout=15)
        else:
            try:
                os.killpg(pid, 15)
            except Exception:
                os.kill(pid, 15)
    except Exception:
        pass


def remove_pid_file():
    try:
        PID_FILE.unlink()
    except FileNotFoundError:
        pass
    except Exception:
        pass


def spawn_server():
    """以脱离终端的方式启动服务，尽量跳出调用方的进程组/作业对象。"""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    base_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    candidates = (base_flags | 0x01000000, base_flags) if os.name == "nt" else (None,)
    for flags in candidates:
        try:
            with open(LOG_FILE, "ab") as log:
                kwargs = {
                    "cwd": str(ROOT),
                    "stdin": subprocess.DEVNULL,
                    "stdout": log,
                    "stderr": subprocess.STDOUT,
                    "close_fds": True,
                }
                if os.name == "nt":
                    kwargs["creationflags"] = flags
                else:
                    kwargs["start_new_session"] = True
                return subprocess.Popen([sys.executable, str(SERVER)], **kwargs)
        except OSError:
            continue
    raise RuntimeError("无法脱离终端启动服务，请查看日志：" + str(LOG_FILE))


def wait_ready(timeout=25):
    end = time.time() + timeout
    while time.time() < end:
        if health_ok():
            return True
        time.sleep(0.4)
    return False


def wait_stopped(timeout=12):
    end = time.time() + timeout
    while time.time() < end:
        if not port_pids():
            return True
        time.sleep(0.4)
    return not port_pids()


def status(verbose=True):
    pids = running_pids()
    ok = bool(pids) and health_ok()
    if not pids:
        remove_pid_file()
    if verbose:
        if ok:
            print("状态：运行中")
            print("地址：" + URL)
            print("进程：" + ", ".join(str(p) for p in pids))
        elif pids:
            print("状态：端口被占用但服务未就绪（PID " + ", ".join(str(p) for p in pids) + "）")
        else:
            print("状态：未运行")
            print("启动：双击“启动.bat”或运行 python scripts/control.py start")
    return ok


def start(open_browser=True):
    if status(verbose=False):
        print("服务已经在运行，无需重复启动。")
        print("地址：" + URL)
        if open_browser:
            webbrowser.open(URL)
        return 0

    for pid in running_pids():
        print("清理占用端口的旧进程 PID %d ..." % pid)
        _kill(pid)
    wait_stopped(6)

    proc = spawn_server()
    PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    print("正在启动服务（PID %d）..." % proc.pid)
    if not wait_ready():
        print("启动超时。请查看日志：" + str(LOG_FILE))
        _kill(proc.pid)
        remove_pid_file()
        return 1

    print("启动成功：" + URL)
    print("日志：" + str(LOG_FILE))
    print("停止：双击“停止.bat”或运行 python scripts/control.py stop")
    if open_browser:
        webbrowser.open(URL)
    return 0


def stop():
    pids = running_pids()
    if not pids:
        print("服务当前未运行。")
        remove_pid_file()
        return 0
    for pid in pids:
        print("正在停止 PID %d ..." % pid)
        _kill(pid)
    if wait_stopped():
        print("已停止，" + URL + " 不再可访问。")
        remove_pid_file()
        return 0
    print("未能完全释放端口，请检查残留进程：" + ", ".join(str(p) for p in port_pids()))
    return 1


def restart(open_browser=True):
    stop()
    return start(open_browser=open_browser)


def toggle(open_browser=True):
    if status(verbose=False):
        return stop()
    return start(open_browser=open_browser)


def main():
    ap = argparse.ArgumentParser(description="考研英语一写作工具：本地服务一键启停")
    ap.add_argument("command", choices=("start", "stop", "restart", "status", "toggle"))
    ap.add_argument("--no-browser", action="store_true", help="启动后不自动打开浏览器")
    args = ap.parse_args()
    open_browser = not args.no_browser
    if args.command == "start":
        return start(open_browser)
    if args.command == "stop":
        return stop()
    if args.command == "restart":
        return restart(open_browser)
    if args.command == "status":
        return 0 if status() else 1
    return toggle(open_browser)


if __name__ == "__main__":
    sys.exit(main())
