#!/usr/bin/env python3
"""ui_contract_check 纯函数单元测试：验证检查器既不漏报也不误报。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ui_contract_check as u  # noqa: E402


def test_ids_ok_dynamic():
    html = '<div id="a"></div>'
    js = "$('a'); $('b').innerHTML='<button id=\"b\">'; getElementById('b');"
    ok, miss = u.check_ids(html, js)
    assert ok and not miss, (ok, miss)


def test_ids_catch_missing():
    ok, miss = u.check_ids('<div id="a"></div>', "$('ghost');")
    assert not ok and "ghost" in miss


def test_hardcode_catch_and_exempt():
    ok, hits = u.check_no_hardcoded_theme_color(":root{--x:#c07a2e}.card{color:red}")
    assert ok and not hits, hits  # :root 令牌 + red 关键字均合法
    ok, hits = u.check_no_hardcoded_theme_color(".card{color:#123456}")
    assert not ok and hits
    ok, hits = u.check_no_hardcoded_theme_color(".amb-p.amb-spring{background:#f2a7bd}")
    assert ok and not hits  # 粒子例外


def test_reduced_motion():
    css = "@keyframes a{}@media (prefers-reduced-motion: reduce){*{animation-duration:.001ms !important}}"
    assert u.check_reduced_motion(css)[0]
    css2 = "@keyframes a{}@media (prefers-reduced-motion: reduce){.x{opacity:1}}"
    assert not u.check_reduced_motion(css2)[0]


def test_external_deps():
    assert u.check_no_external_deps("<link href='https://fonts.googleapis.com/x'>", "")[0] is False
    assert u.check_no_external_deps('<script src="/static/app.js"></script>', "")[0]


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)}/{len(tests)} passed")
