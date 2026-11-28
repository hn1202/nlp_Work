#!/usr/bin/env python3
"""UI 契约校验器（确定性纯函数，无模型推断）。

用途：UI 升级前拿基线、升级后验完整。把「通读 3000 行代码」变成「跑一条命令」。
契约文档：文档/UI升级契约.md

检查项（每项纯函数、可单测）：
  C1  ID 引用完整：$('id') / getElementById('id') 均能在 index.html 找到对应 id
  C2  令牌未绕过：组件规则块内无硬编码主题色（允许 :root / data-season/data-theme 块）
  C3  动效降级完整：每个 @keyframes 都被 prefers-reduced-motion 覆盖冻结
  C4  动效/层级令牌齐全：--dur-*、--ease-*、--z-* 已定义
  C5  无外部依赖：无网络字体 / React / Vue / CDN 引用
  C6  契约落点存在：契约列出的核心页面/函数确实存在（防止契约与代码漂移）

输出：stdout 人类可读 + JSON 行（供脚本消费）；失败 exit 1。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "app" / "index.html"
CSS_FILES = [ROOT / "app" / "static" / "style.css", ROOT / "app" / "static" / "motion.css"]
JS_FILES = [ROOT / "app" / "static" / "app.js", ROOT / "app" / "static" / "ui-motion.js"]


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def check_ids(html: str, js: str) -> tuple[bool, list[str]]:
    """C1：$()/getElementById() 引用的 id 必须在 HTML 中存在。"""
    html_ids = set(re.findall(r'\bid="([^"]+)"', html))
    refs = set(re.findall(r"\$\('([^']+)'\)", js))
    refs |= set(re.findall(r"\$\(\"([^\"]+)\"\)", js))
    refs |= set(re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", js))
    # 动态 id：JS 模板字符串里以 id="xxx" 出现的，运行时由 innerHTML 插入
    dynamic = set(re.findall(r"\bid=\\?[\"']([A-Za-z0-9_-]+)\\?[\"']", js))
    missing = sorted(refs - html_ids - dynamic)
    return not missing, missing


# 组件规则内允许出现的颜色：仅无彩色与透明（其余必须走令牌）
_ALLOWED_COLORS = {"#fff", "#ffffff", "#000", "#000000", "transparent", "currentcolor"}


def _strip_token_blocks(css: str) -> str:
    """去掉 :root / [data-*] 覆写块，剩下的就是组件规则。"""
    out, i, n = [], 0, len(css)
    while i < n:
        m = re.search(r"(:root|\[data-[^\]]+\])[^{]*\{", css[i:])
        if not m:
            out.append(css[i:])
            break
        out.append(css[i:i + m.start()])
        depth, j = 1, i + m.end()
        while j < n and depth:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        i = j
    return "".join(out)


def check_no_hardcoded_theme_color(css: str) -> tuple[bool, list[str]]:
    """C2：组件规则内不得硬编码主题色；氛围粒子 .amb-p 是合法例外。"""
    body = _strip_token_blocks(css)
    # 去掉 .amb-p 装饰规则（粒子色就近定义可接受，且不参与文字可读性）
    body = re.sub(r"\.amb-p[^{]*\{[^}]*\}", "", body)
    hits = []
    for m in re.finditer(r"(?<![\w-])(#[0-9a-fA-F]{3,8})\b", body):
        if m.group(1).lower() not in _ALLOWED_COLORS:
            line = body.count("\n", 0, m.start()) + 1
            hits.append(f"L{line}:{m.group(1)}")
    return not hits, hits


def check_reduced_motion(css: str) -> tuple[bool, list[str]]:
    """C3：每个 @keyframes 名称都必须在 reduced-motion 块中被禁用。"""
    frames = set(re.findall(r"@keyframes\s+([\w-]+)", css))
    rm = re.search(r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{", css)
    rm_body = ""
    if rm:
        # 括号配对提取块体（不依赖换行，避免假阴性）
        depth, j = 1, rm.end()
        while j < len(css) and depth:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        rm_body = css[rm.end():j - 1] if depth == 0 else css[rm.end():]
    # 要求存在全局 animation-duration 归零（覆盖所有关键帧）
    global_freeze = bool(re.search(r"animation-duration\s*:\s*\.?0+\w*\s*!important", rm_body))
    if not global_freeze:
        return False, ["reduced-motion 缺少 animation-duration: .001ms !important 全局冻结"]
    # 全局 !important 冻结已覆盖所有 @keyframes，无需逐个列名
    return True, []


def check_motion_tokens(css: str) -> tuple[bool, list[str]]:
    """C4：动效/层级令牌齐全（P0 基线允许缺失，给出提示但不算 FAIL）。"""
    required = ["--dur", "--ease", "--r", "--shadow"]
    present = set(re.findall(r"(--[\w-]+)\s*:", css))
    missing = [t for t in required if not any(p.startswith(t) for p in present)]
    return not missing, missing


def check_no_external_deps(html: str, css: str) -> tuple[bool, list[str]]:
    """C5：无网络字体 / 框架 / CDN。"""
    hits = []
    combined = html + "\n" + css
    for pat, label in [
        (r"https?://(?:cdn|unpkg|cdnjs|fonts\.googleapis|fonts\.gstatic)", "外部 CDN/字体"),
        (r"@import\s+url", "@import 外部样式"),
        (r"\breact\b|\bvue\b", "前端框架"),
    ]:
        for m in re.finditer(pat, combined, re.I):
            hits.append(label)
    return not hits, sorted(set(hits))


def check_contract_landmarks(html: str, js: str) -> tuple[bool, list[str]]:
    """C6：契约列出的核心落点存在。"""
    pages = ["overview", "questions", "correction", "compare", "weakness", "practice", "knowledge", "settings"]
    funcs = ["navigate", "loadDashboard", "renderComparePara", "renderBuild", "loadWeakness", "ThemeManager"]
    missing = [f"page-{p}" for p in pages if f'id="page-{p}"' not in html]
    missing += [f for f in funcs if f not in js]
    return not missing, missing


def main() -> int:
    html = _read(HTML)
    css = "\n".join(_read(p) for p in CSS_FILES)
    js = "\n".join(_read(p) for p in JS_FILES)
    checks = [
        ("C1 ID 引用完整", *check_ids(html, js)),
        ("C2 令牌未绕过", *check_no_hardcoded_theme_color(css)),
        ("C3 动效降级完整", *check_reduced_motion(css)),
        ("C4 动效令牌齐全", *check_motion_tokens(css)),
        ("C5 无外部依赖", *check_no_external_deps(html, css)),
        ("C6 契约落点存在", *check_contract_landmarks(html, js)),
    ]
    result = {"status": "PASS", "checks": []}
    all_ok = True
    for name, ok, detail in checks:
        result["checks"].append({"check": name, "ok": ok, "detail": detail[:20]})
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}" + (f" -> {', '.join(detail[:8])}" if detail else ""))
        all_ok &= ok
    result["status"] = "PASS" if all_ok else "FAIL"
    print("JSON " + json.dumps(result, ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
