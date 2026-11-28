#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建器接口冒烟：句型矩阵、variables 保存/版本记录与临时数据清理。"""
import json
import urllib.request

BASE = "http://127.0.0.1:8765"


def req(path, method="GET", payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def main():
    bank = req("/api/sentence-bank")
    blocks = bank.get("build_blocks", [])
    assert len(blocks) >= 108, len(blocks)
    assert len(bank.get("format_profiles", {})) == 6
    tid = None
    try:
        payload = {
            "name": "构建器自检-临时", "section": "A", "variant": "Minutes",
            "slots": {"opening": "The meeting aimed to discuss ___ .", "body": "First, ___ . Second, ___ .", "closing": "Next, ___ ."},
            "variables": {"selected_block_ids": {"opening": "BB-A-opening-001"}, "format_variant": "Minutes"},
        }
        saved = req("/api/templates/custom", "POST", payload)
        tid = saved["id"]
        loaded = req("/api/templates/custom/" + tid)
        assert loaded["variables"]["format_variant"] == "Minutes", loaded
        payload["id"] = tid
        payload["variables"]["selected_block_ids"]["body"] = "BB-A-body-001"
        req("/api/templates/custom", "POST", payload)
        loaded = req("/api/templates/custom/" + tid)
        assert loaded["variables"]["selected_block_ids"]["body"] == "BB-A-body-001"
        assert loaded["versions"] and "variables" in loaded["versions"][-1], loaded["versions"]
        print(json.dumps({"status": "PASS", "build_blocks": len(blocks), "variables": True,
                          "version_variables": True, "cleanup": True}, ensure_ascii=False))
    finally:
        if tid:
            req("/api/templates/custom/delete", "POST", {"id": tid})


if __name__ == "__main__":
    main()
