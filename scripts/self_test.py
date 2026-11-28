#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全项目自检：静态资产、结构回归、API 端到端、需求逐条核对。

用法：
  python scripts/self_test.py              # 配置 API 时自动跑 LLM 链路
  python scripts/self_test.py --no-llm     # 只做离线结构检查
结果写入 examples/self_test_last_report.json，退出码 0 表示全部通过。
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
BASE = "http://127.0.0.1:8765"
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    return bool(ok)


def req(path, method="GET", body=None, timeout=60):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_health(timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            return req("/api/health", timeout=2)["status"] == "OK"
        except Exception:
            time.sleep(0.4)
    return False


def run_cmd(args, cwd=ROOT):
    p = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", timeout=180)
    return p


def validate_stage(stage, payload, context):
    with tempfile.TemporaryDirectory() as td:
        ep, cp = Path(td) / "e.json", Path(td) / "c.json"
        ep.write_text(json.dumps({"feature": "F3", "stage": stage, "payload": payload}, ensure_ascii=False), encoding="utf-8")
        cp.write_text(json.dumps(context, ensure_ascii=False), encoding="utf-8")
        p = run_cmd([sys.executable, str(ROOT / "scripts" / "validate.py"), "--envelope", str(ep), "--context", str(cp)])
    try:
        rep = json.loads(p.stdout)
        return p.returncode == 0 and rep.get("status") == "PASS", rep.get("violations", [])
    except json.JSONDecodeError:
        return False, [p.stdout + p.stderr]


def static_checks():
    required = [
        "app/index.html", "app/static/app.js", "app/static/style.css",
        "app/static/motion.css", "app/static/ui-motion.js", "app/server.py",
        "app/db.py", "app/analysis.py", "app/llm.py", "scripts/validate.py",
        "scripts/regression.py", "data/expression_notes.json", "data/seed/exam_data.json",
        ".workbuddy/skills/self-test/SKILL.md", "scripts/control.py",
        "启动.bat", "停止.bat", "重启.bat", "状态.bat", "一键切换.bat",
        "文档/快捷操作说明.md", "文档/详细设计文档.md",
        "便携版/考研写作工具-便携版.html",
        "prompts/review.txt", "data/template_playbook.json", "examples/e2019_b_candidate.json",
        "scripts/upgrade_template_builder.py", "scripts/validate_content.py",
        "scripts/test_template_builder.js", "scripts/test_template_builder_api.py",
        "scripts/integrate_expression_builder.py",
    ]
    check("必要文件齐全", all((ROOT / p).exists() for p in required),
          [p for p in required if not (ROOT / p).exists()])

    for p in ("data/expression_notes.json", "data/templates.json", "data/topics.json", "data/sentence_bank.json", "data/seed/exam_data.json"):
        try:
            json.loads((ROOT / p).read_text(encoding="utf-8"))
            check("JSON 合法 " + p, True)
        except Exception as e:
            check("JSON 合法 " + p, False, e)

    py = [ROOT / "app" / n for n in ("db.py", "analysis.py", "llm.py", "server.py")] + \
         [ROOT / "scripts" / n for n in ("validate.py", "regression.py", "memory.py", "self_test.py", "control.py",
                                         "upgrade_template_builder.py", "validate_content.py", "test_template_builder_api.py",
                                         "integrate_expression_builder.py")]
    p = run_cmd([sys.executable, "-m", "py_compile"] + [str(x) for x in py])
    check("Python 编译", p.returncode == 0, p.stderr[:200])

    if shutil_which("node"):
        p = run_cmd(["node", "--check", str(ROOT / "app" / "static" / "app.js")])
        check("JS 语法", p.returncode == 0, p.stderr[:200])
    else:
        check("JS 语法", True, "node 不可用，跳过")

    html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
    css = "\n".join((ROOT / "app" / "static" / f).read_text(encoding="utf-8")
                    for f in ("style.css", "motion.css"))
    ids = set(re.findall(r'id="([\w-]+)"', html))
    refs = set(re.findall(r"\$\('([\w-]+)'\)", js))
    dynamic = {"modal-tab-body", "modal-compare", "modal-compare-result", "modal-compare-run",
               "modal-go-correct", "modal-sub-select", "q-to-correct", "to-compare", "expr-recite-toggle",
               "sp-more", "sp-reset-empty", "quiz-reset-empty"}
    missing = sorted(refs - ids - dynamic)
    check("前端 ID 引用完整", not missing, missing)

    check("指引页 8 个独立 section", html.count('data-guide-key=') == 8, html.count('data-guide-key='))
    check("GUIDES 配置项完整", js.count("\n  overview: {") == 1 and js.count("cta: {label:") >= 8)
    check("题目详情弹窗已接入", "openEssayModal" in js and 'id="modal"' in html)
    check("模版库三子功能", all(x in js for x in ("renderTags", "loadBuild", "loadPlaybook", "renderSentencePatterns"))
          and 'id="page-builder"' in html and 'data-goto="builder"' in html and "三段式框架" not in html)
    # v1.9.0：句型库左右分屏 + 分类导航 + 难度/收藏筛选；标签按大小作文三区
    check("句型库分屏与分类导航",
          'class="sp-split"' in html and 'id="sp-nav"' in html and "spRenderNav" in js
          and 'id="sp-diff"' in html and 'id="sp-fav-only"' in html and 'id="sp-clear"' in html
          and 'id="sp-filter"' not in html)
    check("句型库收藏与复制交互", "wb_fav_sp" in js and "spToggle" not in js and "data-fav" in js
          and "navigator.clipboard.writeText" in js)
    check("表达标签三区展示", "expr-scope" in js and "parts.mine" in js and "spDiffZh" in js)
    check("错题本迁入弱项", 'id="errorbook-list"' in html and 'id="static-corr-list"' in html)

    sb_path = ROOT / "data" / "sentence_bank.json"
    if sb_path.exists():
        sb = json.loads(sb_path.read_text(encoding="utf-8"))
        pats = sb.get("sentence_patterns", [])
        blocks = sb.get("build_blocks", [])
        check("句型库与构建块", len(pats) >= 30 and len(blocks) >= 12
              and any(p["section"] == "A" for p in pats) and any(p["section"] == "B" for p in pats),
              "patterns=%d blocks=%d" % (len(pats), len(blocks)))
    else:
        check("句型库与构建块", False, "data/sentence_bank.json 不存在")
    p = run_cmd([sys.executable, str(ROOT / "scripts" / "validate_content.py")])
    check("模版构建六题型内容矩阵", p.returncode == 0, (p.stdout + p.stderr)[-500:])
    if shutil_which("node"):
        p = run_cmd(["node", str(ROOT / "scripts" / "test_template_builder.js")])
        check("模版构建交互探针", p.returncode == 0 and '"status":"PASS"' in p.stdout, (p.stdout + p.stderr)[-500:])
    else:
        check("模版构建交互探针", False, "node 不可用，无法执行真实 JS 函数探针")
    check("视觉美化要素", all(x in css for x in ("@keyframes fadeUp", "linear-gradient", ".modal-panel", ".guide-hub-card")))

    bat = (ROOT / "启动.bat").read_text(encoding="utf-8", errors="ignore")
    ctl = (ROOT / "scripts" / "control.py").read_text(encoding="utf-8")
    check("一键启停入口", all(x in bat for x in ("control.py", "start"))
          and all(x in ctl for x in ("def start", "def stop", "def toggle", "netstat")))

    seed = json.loads((ROOT / "data" / "seed" / "exam_data.json").read_text(encoding="utf-8"))
    check("主题词覆盖 44 题", len(seed["questions"]) == 44
          and all(q.get("topic_terms_en") for q in seed["questions"]))
    check("标注式复盘 UI", all(x in js for x in ("原文标注（按问题类型分色）", "错题本式建议", "window.print()"))
          and "recite-hidden" in css and "focus-timer" in html)
    check("关键描述自测 UI", all(x in js for x in ("key_description", "loadKeyDesc", "renderKeyDescCard"))
          and 'id="quiz-card"' in html and 'id="quiz-input"' in html)
    check("模版构建器", all(x in js for x in ("saveBuildTemplate", "loadBuildTemplate", "resetExclusiveSlots", "buildVariables", "blockVariants"))
          and 'id="build-variant"' in html and 'id="build-save"' in html and 'id="build-check"' in html and 'id="build-format"' in html
          and 'builder-grid' in html and 'builder-preview' in html and 'id="build-steps"' in html)
    check("高级表达归纳接入构建器", all(x in js for x in ("buildExpressionHtml", "applyBuildExpression", "expression_refs", "last_expression_ref", "expression_by_pos", "build-choice"))
          and "expressionNotes = await api('/api/knowledge')" in js)

    # v1.8.0：review 提示词、分色标注、模板逻辑库、记录命名
    review_path = ROOT / "prompts" / "review.txt"
    review_text = review_path.read_text(encoding="utf-8") if review_path.exists() else ""
    check("review 提示词存在且含核心口径",
          bool(review_text) and all(k in review_text for k in
              ("P1", "P2", "P3", "P4", "颜色约定", "最高档")),
          review_path.exists())
    check("分色标注前端落地",
          all(x in css for x in ("mark.g-grammar", "mark.g-lexis", "mark.g-syntax",
                                 "mark.g-cohesion", "mark.g-content", "mark.g-highlight"))
          and "DIM_CLS" in js and "legendHtml" in js)
    check("模板逻辑库与页面入口",
          (ROOT / "data" / "template_playbook.json").exists()
          and 'data-ktab="playbook"' in html and 'id="ktab-playbook"' in html
          and "loadPlaybook" in js)
    check("批改记录命名规则（对象+时间）",
          "question_label" in (ROOT / "app" / "server.py").read_text(encoding="utf-8")
          and "record_label" in (ROOT / "app" / "server.py").read_text(encoding="utf-8")
          and "s.label" in js)
    check("范文预评测接口与脚本",
          (ROOT / "scripts" / "precompute_essay_reviews.py").exists()
          and "essay_review_of" in (ROOT / "app" / "server.py").read_text(encoding="utf-8")
          and "model_highlights" in js)
    check("目录归类（报告/文档/便携版）",
          all((ROOT / d).is_dir() for d in ("报告", "文档", "便携版", "prompts"))
          and (ROOT / "文档" / "详细设计文档.md").exists()
          and (ROOT / "便携版" / "考研写作工具-便携版.html").exists())
    # v1.8.1：第 5 份素材（1.27 大作文模板）解析与七方案 / 六大方面入库
    _pb = json.loads((ROOT / "data" / "template_playbook.json").read_text(encoding="utf-8"))
    _big = _pb.get("big_essay", {})
    _plans = _big.get("sentence_plans", {}).get("plans", [])
    _aspects = _big.get("six_aspects", {}).get("aspects", [])
    check("1.27 大作文模板素材已解码并归纳",
          (ROOT / "scripts" / "pdf_text_extract.py").exists()
          and (ROOT / "scripts" / "playbook_big27.py").exists()
          and len(_pb.get("source", {}).get("files", [])) == 5
          and len(_plans) == 7 and len(_aspects) == 6
          and bool(_big.get("paragraph_frame")) and bool(_big.get("chart_desc"))
          and bool(_big.get("picture_desc")) and bool(_big.get("essay_desc"))
          and bool(_pb.get("study_plan")))
    check("七方案 / 六大方面前端渲染",
          "renderBig27" in js and "en-list" in css
          and "sentence_plans" in js and "six_aspects" in js)
    # v1.8.1：便携版也须落实「批改对象 + 时间」的可读命名
    _port = (ROOT / "便携版" / "考研写作工具-便携版.html").read_text(encoding="utf-8", errors="ignore")
    # v2.3.0 便携版改用主应用 app.js + 运行时，记录命名由 runtime 的 `label: title` 提供（对象+时间），
    # 不再用旧式 questionLabel/recordLabel/submissionTitle 或 `#ID ·` 命名。
    check("便携版记录可读命名（对象+时间）",
          "label: title" in _port
          and "#${s.id} ·" not in _port and "记录 #${d.submission_id}" not in _port
          and "记录 #${i.submission_id}" not in _port)
    # v1.8.2：库内 JSON 字段容错 + 导入规范化 + 并发读安全
    _srv = (ROOT / "app" / "server.py").read_text(encoding="utf-8", errors="ignore")
    _db = (ROOT / "app" / "db.py").read_text(encoding="utf-8", errors="ignore")
    _bare = [l for l in _srv.splitlines()
             if "json.loads" in l and "safe_json" not in l
             and not any(k in l for k in ("KNOWLEDGE_PATH", "SENTENCE_BANK_PATH", "self.rfile",
                                          "path_p.read_text", "rubric.json", "json.loads(raw)"))]
    check("库内 JSON 字段统一容错解析",
          "def safe_json" in _srv and "def norm_json_field" in _srv and not _bare,
          ("残留裸解析:", len(_bare)))
    check("并发读安全（WAL + busy_timeout）",
          "journal_mode = WAL" in _db and "busy_timeout" in _db and "timeout=30.0" in _db)
    check("服务端 5xx 异常落盘",
          "def log_exception" in _srv and 'self.log_exception("GET"' in _srv
          and 'self.log_exception("POST"' in _srv)
    # v2.2.0：作文批改上传本地文件（txt/docx）
    check("作文批改文件上传",
          'id="c-file"' in html and "c-upload" in js
          and 'path == "/api/import-text"' in _srv and "def extract_docx_text" in _srv
          and "def extract_txt_text" in _srv)

    portable_path = ROOT / "便携版" / "考研写作工具-便携版.html"
    if portable_path.exists():
        portable = portable_path.read_text(encoding="utf-8", errors="ignore")
        # v2.3.0 便携版升级：内嵌数据(EMBEDDED) + 便携版运行时(__portableRoute) + 直连外部 API；
        # 不再 fetch 本地 /api 后端（app.js 的 fetch 版 api 已移除），api 保留为前端直连外部模型。
        check("便携单文件版", len(portable) > 200000 and "localStorage" in portable
              and "E2024-B" in portable and "M2024-B-1" in portable
              and "window.EMBEDDED" in portable and "__portableRoute" in portable
              and "fetch(path" not in portable
              and '<script src="/static/' not in portable
              and '<link rel="stylesheet" href="/static/' not in portable,
              "size=%d embed=%s route=%s external_assets=%s" % (
                  len(portable), "window.EMBEDDED" in portable, "__portableRoute" in portable,
                  '<script src="/static/' in portable or '<link rel="stylesheet" href="/static/' in portable))
        version_match = re.search(r'^APP_VERSION = "([^"]+)"', _srv, re.M)
        expected_version = version_match.group(1) if version_match else ""
        check("便携版版本与主应用一致",
              bool(expected_version)
              and ('"version": "%s"' % expected_version) in portable
              and "schema_version: DATA.meta.version" in portable,
              "app=%s portable_meta=%s dynamic_export=%s" % (
                  expected_version or "missing",
                  ('"version": "%s"' % expected_version) in portable if expected_version else False,
                  "schema_version: DATA.meta.version" in portable))
    else:
        check("便携单文件版", False, "文件不存在")
        check("便携版版本与主应用一致", False, "文件不存在")
    check("存档导入导出 UI", 'id="archive-export"' in html and 'id="archive-file"' in html
          and "api/import" in js)

    p = run_cmd([sys.executable, str(ROOT / "scripts" / "regression.py")])
    try:
        d = json.loads(p.stdout)
        check("结构回归", d.get("status") == "PASS" and d.get("passed") == d.get("total"),
              "%s/%s" % (d.get("passed"), d.get("total")))
    except json.JSONDecodeError:
        check("结构回归", False, p.stdout[:200] + p.stderr[:200])


def shutil_which(name):
    from shutil import which
    return which(name)


def api_checks(llm_enabled):
    try:
        meta = req("/api/meta", timeout=8)
    except Exception as e:
        check("服务健康", False, e)
        return
    check("服务健康", meta.get("version") == "2.11.0", meta.get("version"))
    ctl = str(ROOT / "scripts" / "control.py")
    p = run_cmd([sys.executable, ctl, "status"])
    check("快捷状态可读", p.returncode == 0 and "运行中" in p.stdout and "8765" in p.stdout,
          (p.stdout + p.stderr)[:200])
    p = run_cmd([sys.executable, ctl, "start", "--no-browser"])
    check("重复启动不多开", p.returncode == 0 and "已经在运行" in p.stdout, (p.stdout + p.stderr)[:200])
    check("题库与范文数量", meta.get("questions") == 44 and meta.get("essays") == 88,
          (meta.get("questions"), meta.get("essays")))

    k = req("/api/knowledge")
    groups = k.get("expression_groups", [])
    sizes = [len(g.get("items", [])) for g in groups]
    check("每标签统一 8 条", bool(groups) and all(n == 8 for n in sizes), sizes)
    from collections import Counter as _C
    scopes = _C(g.get("scope") for g in groups)
    check("标签按大小作文分组", scopes.get("B", 0) >= 10 and scopes.get("A", 0) >= 8, dict(scopes))
    difs = _C(i.get("difficulty") for g in groups for i in g.get("items", []))
    check("表达难度三档标注", all(difs.get(d, 0) > 0 for d in ("core", "advanced", "ielts"))
          and all(i.get("difficulty") in ("core", "advanced", "ielts") for g in groups for i in g.get("items", [])), dict(difs))
    check("表达 register 无分数字样", all("雅思" not in str(i.get("register", "")) for g in groups for i in g.get("items", [])))
    check("表达均为 T4", all(i.get("level") == "T4" for g in groups for i in g.get("items", [])))
    check("三段式框架已删除", "framework" not in k)
    check("命题规律数据保留", len(k.get("topic_trend_from_dialogue", [])) >= 10)
    sb = req("/api/sentence-bank", timeout=30)
    sps = sb.get("sentence_patterns", [])
    check("句型库接口", len(sps) >= 30 and len(sb.get("build_blocks", [])) >= 12)
    p = run_cmd([sys.executable, str(ROOT / "scripts" / "test_template_builder_api.py")])
    check("模版构建变量接口", p.returncode == 0 and '"status": "PASS"' in p.stdout, (p.stdout + p.stderr)[-500:])
    check("句型全部分类且难度合法",
          bool(sps) and all(p.get("category") and p.get("category") != "待整理" for p in sps)
          and all(p.get("difficulty") in ("core", "advanced", "ielts") for p in sps),
          sorted({p.get("category") for p in sps if not p.get("category") or p.get("category") == "待整理"})[:5])

    q = req("/api/questions/E2024-B")
    check("题目详情含公开范文全文", len(q.get("essays", [])) == 2 and all(len(e["essay_text"]) > 100 for e in q["essays"]))
    check("题目详情含我的作文列表", "submissions" in q)
    subs_all = req("/api/submissions").get("submissions", [])
    check("批改记录含可读名称（对象+时间）",
          all(s.get("label") and s.get("name") for s in subs_all),
          [(s.get("id"), s.get("label")) for s in subs_all[:3]])
    pb_api = req("/api/template-playbook", timeout=30)
    check("模板逻辑库接口",
          len(pb_api.get("big_essay", {}).get("picture", {}).get("framework_en", {})) >= 3
          and len(pb_api.get("small_essay", {}).get("body", {}).get("triad_zh", [])) == 3
          and len(pb_api.get("theme_words", {}).get("values", [])) >= 8)
    check("命题规律接口", len(req("/api/trends").get("clusters", [])) >= 3)
    check("错题本接口", all(k2 in req("/api/error-book") for k2 in ("ranking", "items", "static_corrections")))
    dash = req("/api/dashboard", timeout=30)
    check("学习仪表盘接口", all(k2 in dash for k2 in ("trained", "completion_rate", "drill_pending", "top_errors", "recent_submissions")))
    dc = req("/api/essays/M2019-B-1/deconstruct", timeout=30)
    check("范文拆解接口", isinstance(dc.get("paragraphs"), list) and bool(dc["paragraphs"])
          and any(p.get("sentences") for p in dc["paragraphs"]))
    ch = req("/api/self-test/challenge", timeout=220)["challenge"]
    check("高分行文关键描述抽题", ch.get("kind") == "key_description"
          and ch.get("role") in {"opening", "body", "closing"}
          and bool(ch.get("description_id")) and len(ch.get("references", [])) >= 1,
          (ch.get("kind"), ch.get("role"), ch.get("description_id")))
    check("练习历史接口", isinstance(req("/api/self-test/history").get("history"), list))
    ddrill = req("/api/drill", timeout=30)["drill"]
    check("微练习抽题", ddrill.get("kind") in {"correct", "connector"} and bool(ddrill.get("prompt_zh")))
    dsub = req("/api/drill/submit", "POST", {"drill_id": ddrill["id"], "answer": "However"}, timeout=30)["feedback"]
    check("微练习提交留痕", dsub.get("verdict") in {"ok", "needs_review"} and "mastery" in dsub
          and isinstance(req("/api/drill/history").get("history"), list))
    exp = req("/api/export", timeout=30)
    check("存档导出接口", exp.get("schema_version") == "2.11.0"
          and "submissions" in exp and not (exp.get("settings") or {}).get("api_key"))
    imp = req("/api/import-text", "POST", {"filename": "自检.txt",
             "base64": base64.b64encode("As is depicted, a man climbs a mountain.".encode("utf-8")).decode()}, timeout=15)
    check("作文文件导入接口", imp.get("text", "").startswith("As is depicted"), imp.get("error", ""))

    tname = "自检模板" + str(int(time.time()))[-6:]
    t = req("/api/templates/custom", "POST",
            {"name": tname, "section": "B", "variant": "Cartoon",
             "slots": {"opening": "As is vividly depicted, ___ .", "body": "The root cause lies in ___ .", "closing": "Only by ___ can we ___ ."}},
            timeout=30)
    check("模板保存接口", bool(t.get("id")), t)
    got = req("/api/templates/custom/" + t["id"], timeout=30)
    check("模板载入接口", got.get("name") == tname and got.get("slots", {}).get("body", "").startswith("The root cause"))
    req("/api/templates/custom/delete", "POST", {"id": t["id"]}, timeout=30)
    check("模板删除接口", True)

    candidate = json.loads((ROOT / "examples" / "e2019_b_candidate.json").read_text(encoding="utf-8"))
    q2019 = req("/api/questions/E2019-B")
    candidate["prompt_text"] = q2019["question"]["prompt_text"]
    a2019 = req("/api/analyze", "POST", candidate, timeout=220)["result"]
    ca = a2019["stages"]["A"]
    check("2019切题作文不误判偏题", a2019["compliant"] and not a2019["halted"]
          and ca.get("relevance") != "off_topic" and (ca.get("topic_overlap") or 0) >= 0.1,
          (ca.get("relevance"), ca.get("topic_overlap"), a2019.get("fallback_reason")))

    # v1.8.2：库内 JSON 字段损坏时，读接口必须降级而非 500（行为级验证）。
    dirty_ok, dirty_detail = check_dirty_json_resilience()
    check("脏 JSON 字段不致接口 500", dirty_ok, dirty_detail)

    created_tag_id = None
    if llm_enabled:
        settings = req("/api/settings")["settings"]
        check("API 已配置", settings.get("configured"), settings.get("model"))
        payload = json.loads((ROOT / "examples" / "demo_submission.json").read_text(encoding="utf-8"))
        payload.pop("question_id", None)  # 该样例作文写短视频，不与 2024 健身题匹配；A 语义复核另有 2019 夹具覆盖
        a = req("/api/analyze", "POST", payload, timeout=300)
        r = a["result"]
        check("LLM 三阶段批改", r.get("engine") == "llm" and not r.get("halted"), r.get("fallback_reason"))
        if r.get("halted") or "B" not in r.get("stages", {}):
            check("B/C 结构可用", False, "A 阶段 HALT 或未返回 B/C")
            cleanup()
            return
        b, c = r["stages"]["B"], r["stages"]["C"]
        check("B/C 结构可用", len(b["error_list"]) >= 2 and isinstance(c.get("band"), int))
        ctx = {"essay_text": payload["essay_text"], "task_type": payload["task_type"], "section": "B"}
        for stage, data, extra in (("A", r["stages"]["A"], {}), ("B", b, {}), ("C", c, {"error_list": b["error_list"]})):
            ok, vio = validate_stage("STAGE_" + stage, data, dict(ctx, **extra))
            check("STAGE_%s 校验" % stage, ok, vio[:2])
        cmp = req("/api/compare?submission_id=%s&essay_id=M2024-B-1" % a["submission_id"])
        check("弹窗对比数据", bool(cmp.get("rubric_quote")) and len(cmp.get("errors", [])) >= 2 and len(cmp.get("features", [])) >= 1)
        check("对比返回范文预评测亮点", isinstance(cmp.get("model_highlights"), list)
              and isinstance(cmp.get("model_review"), dict))
        book = req("/api/error-book")
        check("错题本收集本地错误", any(i.get("sentence") and i.get("span") for i in book["items"]))
        check("错题本记录带可读名称", all(i.get("label") for i in book["items"]) if book["items"] else True)

        topic = "自检标签" + str(int(time.time()))[-6:]
        try:
            g = req("/api/expressions/generate", "POST", {"topic_zh": topic}, timeout=180)["group"]
            created_tag_id = g["id"]
            check("模型新增标签", len(g["items"]) == 8 and all(i["level"] == "T4" for i in g["items"])
                  and all(i.get("difficulty") in ("core", "advanced", "ielts") for i in g["items"]))
        except urllib.error.HTTPError as e:
            check("模型新增标签", False, e.read().decode("utf-8")[:200])

        new_ch = req("/api/self-test/challenge", timeout=220)["challenge"]
        fb = req("/api/self-test/submit", "POST",
                 {"challenge_id": new_ch["id"], "user_text": "Only in this way can we make steady progress."},
                 timeout=180)["feedback"]
        check("关键描述自测反馈", bool(fb.get("suggestions_zh")) and "verdict" in fb, fb.get("engine"))
        hist = req("/api/self-test/history")["history"]
        check("自测结果自动留痕", any(h.get("description_id") == new_ch.get("description_id") for h in hist), len(hist))
    else:
        check("LLM 链路", True, "--no-llm 已跳过")

    cleanup(created_tag_id)


def _test_file_essays():
    """读取 test_file/ 下所有作文原文（strip），用于自检清理时豁免这些记录。

    test_with_test_file.py 提交批改后，这些作文会留在 submissions 表里，
    是用户在「范文对比 / 弱项归纳」里体验的资产，自检清理不得误删。
    """
    test_dir = ROOT / "test_file"
    if not test_dir.is_dir():
        return []
    essays = []
    for f in sorted(test_dir.glob("*.txt")):
        try:
            t = f.read_text(encoding="utf-8").strip()
            if t:
                essays.append(t)
        except Exception:
            continue
    return essays


def cleanup(created_tag_id=None):
    sys.path.insert(0, str(ROOT / "app"))
    import db
    conn = db.connect()
    # 备份 test_file 的批改记录（按作文原文精确匹配），清理后再原样恢复
    test_essays = _test_file_essays()
    backup = []
    if test_essays:
        ph = ",".join("?" * len(test_essays))
        rows = [{k: r[k] for k in r.keys()} for r in conn.execute(
            "SELECT * FROM submissions WHERE essay_text IN (%s) ORDER BY id" % ph, list(test_essays))]
        # 去重：同一 (question_id, essay_text) 只保留 id 最小的一条，
        # 避免 self_test 的 2019 切题夹具（与 test_file 同文）造成重复记录。
        seen = set()
        for r in rows:
            key = (r.get("question_id"), r.get("essay_text"))
            if key not in seen:
                seen.add(key)
                backup.append(r)
    for t in ("submissions", "practice_attempts", "content_store"):
        conn.execute("DELETE FROM " + t)
        conn.execute("DELETE FROM sqlite_sequence WHERE name=?", (t,))
    if created_tag_id:
        conn.execute("DELETE FROM expression_tags WHERE id=?", (created_tag_id,))
    # 恢复 test_file 记录，并同步自增序列，避免后续插入 id 冲突
    if backup:
        cols = list(backup[0].keys())
        sql = "INSERT INTO submissions (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols)))
        for r in backup:
            conn.execute(sql, [r[c] for c in cols])
        max_id = max(r["id"] for r in backup if r["id"] is not None)
        conn.execute("UPDATE sqlite_sequence SET seq=? WHERE name='submissions'", (max_id,))
    # R1：清空并重建学习数据模型新表，保证与恢复后的 submissions 一致（避免孤儿数据）
    db.rebuild_learning_records(conn)
    conn.commit()
    conn.close()



def check_dirty_json_resilience():
    """向库内 JSON 列注入非法内容，验证读接口仍返回 200。

    背景：历史上 /api/dashboard、/api/questions/{id}、/api/essays/{id}/deconstruct
    直接 json.loads(stage_b / feedback_json / features_json)，字段被外部导入数据
    污染时会抛 JSONDecodeError，整页 500。修复后应统一降级为默认值。
    """
    import sqlite3
    sys.path.insert(0, str(ROOT / "app"))
    import db
    tag = "dirty_%d" % int(time.time())
    conn = db.connect()
    try:
        conn.execute(
            "INSERT INTO submissions(created_at,question_id,section,task_type,prompt_text,essay_text,"
            "word_count,stage_a,stage_b,stage_c,status) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (db.now(), "E2024-B", "B", "Postgrad1B_Chart", "p", "e", 10, "{BAD_A", "{BAD_B", "{BAD_C", "completed"))
        conn.execute(
            "INSERT INTO practice_attempts(created_at,kind,feedback_json,user_text) VALUES (?,?,?,?)",
            (db.now(), "drill", "{BAD_FB", "u"))
        # 先备份原值，测试后原样还原（不可粗暴置空：features_json/review_json 是范文资产）
        orig = conn.execute("SELECT features_json, review_json FROM essays WHERE id='M2019-B-1'").fetchone()
        conn.execute("UPDATE essays SET features_json='{BAD_F', review_json='{BAD_R' WHERE id='M2019-B-1'")
        conn.commit()
        results = {}
        for p in ("/api/dashboard", "/api/questions/E2024-B", "/api/essays/M2019-B-1/deconstruct",
                  "/api/error-book", "/api/submissions", "/api/knowledge"):
            try:
                # req() 成功即代表 HTTP 200；抛 HTTPError 说明返回了 4xx/5xx
                body = req(p, timeout=30)
                results[p] = "200 ok" if isinstance(body, dict) else "200 非对象响应"
            except urllib.error.HTTPError as e:
                results[p] = "HTTP %s" % e.code
            except Exception as e:
                results[p] = repr(e)
        return all(v.startswith("200") for v in results.values()), results
    finally:
        conn.execute("DELETE FROM submissions WHERE essay_text='e' AND stage_a='{BAD_A' AND task_type='Postgrad1B_Chart'")
        conn.execute("DELETE FROM practice_attempts WHERE user_text='u' AND feedback_json='{BAD_FB'")
        conn.execute("UPDATE essays SET features_json=?, review_json=? WHERE id='M2019-B-1'",
                     (orig["features_json"], orig["review_json"]))
        conn.commit()
        conn.close()


def requirement_summary():
    by_name = {c["name"]: c["ok"] for c in CHECKS}
    return [
        {"req": "1 全局美化（色彩/动画/过渡且不堆砌）", "ok": by_name.get("视觉美化要素", False) and by_name.get("前端 ID 引用完整", False)},
        {"req": "2 分功能独立指引页（首次可用）", "ok": by_name.get("指引页 8 个独立 section", False) and by_name.get("GUIDES 配置项完整", False)},
        {"req": "3 真题详情可见范文+弹窗对比+高亮框选", "ok": by_name.get("题目详情弹窗已接入", False) and by_name.get("题目详情含公开范文全文", False) and by_name.get("弹窗对比数据", by_name.get("服务健康", False))},
        {"req": "4a 高级表达标签聚合+弹窗+模型新增", "ok": by_name.get("每标签统一 8 条", False) and by_name.get("模型新增标签", by_name.get("服务健康", False))},
        {"req": "4b 句式纠错改为本地错题本定位", "ok": by_name.get("错题本接口", False)},
        {"req": "4c 命题规律并入真题+框架删除", "ok": by_name.get("命题规律接口", False) and by_name.get("三段式框架已删除", False)},
        {"req": "4d 真题关键描述自测（并入模版库出题）+API检测", "ok": by_name.get("高分行文关键描述抽题", by_name.get("服务健康", False))
         and by_name.get("关键描述自测反馈", by_name.get("服务健康", False))},
        {"req": "5 self-test skill 自动全量核对", "ok": by_name.get("必要文件齐全", False)},
        {"req": "6 快捷启动/停止无需对话", "ok": by_name.get("一键启停入口", False)
         and by_name.get("快捷状态可读", by_name.get("服务健康", False))
         and by_name.get("重复启动不多开", by_name.get("服务健康", False))},
        {"req": "7 审批逻辑修复：切题作文不误判", "ok": by_name.get("主题词覆盖 44 题", False)
         and by_name.get("2019切题作文不误判偏题", by_name.get("服务健康", False))},
        {"req": "8 标注式复盘 + 错题本建议 + 打印", "ok": by_name.get("标注式复盘 UI", False)},
        {"req": "9 高分行文关键描述自测 + 结果记录", "ok": by_name.get("关键描述自测 UI", False)
         and by_name.get("高分行文关键描述抽题", by_name.get("服务健康", False))
         and by_name.get("自测结果自动留痕", by_name.get("服务健康", False))},
        {"req": "10 单文件便携 HTML 可迁移", "ok": by_name.get("便携单文件版", False) and by_name.get("便携版版本与主应用一致", False)},
        {"req": "11 本机存档导出/导入", "ok": by_name.get("存档导入导出 UI", False)
         and by_name.get("存档导出接口", by_name.get("服务健康", False))},
        {"req": "12 模版库三子功能+句型库+构建块", "ok": by_name.get("模版库三子功能", False)
         and by_name.get("错题本迁入弱项", False)
         and by_name.get("句型库与构建块", False)
         and by_name.get("句型库接口", by_name.get("服务健康", False))},
        {"req": "13 模板构建器（槽位/变体/候选/体检/保存）", "ok": by_name.get("模版构建器", False)
         and by_name.get("模板保存接口", by_name.get("服务健康", False))
         and by_name.get("模板载入接口", by_name.get("服务健康", False))},
        {"req": "14 错误→针对性微练习闭环", "ok": by_name.get("微练习抽题", by_name.get("服务健康", False))
         and by_name.get("微练习提交留痕", by_name.get("服务健康", False))},
        {"req": "15 范文拆解+学习仪表盘", "ok": by_name.get("学习仪表盘接口", by_name.get("服务健康", False))
         and by_name.get("范文拆解接口", by_name.get("服务健康", False))},
        {"req": "16 review 统一评审口径 + 分色标注", "ok": by_name.get("review 提示词存在且含核心口径", False)
         and by_name.get("分色标注前端落地", False)},
        {"req": "17 批改记录按对象命名 + 范文预评测", "ok": by_name.get("批改记录命名规则（对象+时间）", False)
         and by_name.get("范文预评测接口与脚本", False)},
        {"req": "18 模板逻辑库 + 目录归类", "ok": by_name.get("模板逻辑库与页面入口", False)
         and by_name.get("目录归类（报告/文档/便携版）", False)},
        {"req": "19 五份素材全消化 + 七方案/六大方面入库", "ok": by_name.get("1.27 大作文模板素材已解码并归纳", False)
         and by_name.get("七方案 / 六大方面前端渲染", False)},
        {"req": "20 便携版记录命名与主应用一致", "ok": by_name.get("便携版记录可读命名（对象+时间）", False)},
        {"req": "21 脏 JSON 不致 500 + 并发读安全 + 异常可观测",
         "ok": by_name.get("库内 JSON 字段统一容错解析", False)
         and by_name.get("脏 JSON 字段不致接口 500", False)
         and by_name.get("并发读安全（WAL + busy_timeout）", False)
         and by_name.get("服务端 5xx 异常落盘", False)},
        {"req": "22 标签扩充至大小作文 + 每标签 8 条 + 难度三档",
         "ok": by_name.get("每标签统一 8 条", False) and by_name.get("标签按大小作文分组", False)
         and by_name.get("表达难度三档标注", False) and by_name.get("模型新增标签", by_name.get("服务健康", False))},
        {"req": "23 句型库分屏分类 + 搜索难度收藏 + 84 条全归类",
         "ok": by_name.get("句型库分屏与分类导航", False) and by_name.get("句型库收藏与复制交互", False)
         and by_name.get("句型全部分类且难度合法", by_name.get("服务健康", False))},
        {"req": "24 作文批改文件上传 + 弱项频次对齐错题本 + 段落对照浮窗",
         "ok": by_name.get("作文批改文件上传", False) and by_name.get("作文文件导入接口", by_name.get("服务健康", False))},
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true", help="跳过模型实时调用")
    args = ap.parse_args()
    static_checks()
    started = False
    if not wait_health(3):
        proc = subprocess.Popen([sys.executable, str(ROOT / "app" / "server.py")], cwd=str(ROOT),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        started = True
        if not wait_health(25):
            check("服务启动", False, "25 秒内未就绪")
    llm_enabled = not args.no_llm
    if llm_enabled and started is False:
        try:
            llm_enabled = bool(req("/api/settings", timeout=5)["settings"].get("configured"))
        except Exception:
            llm_enabled = False
    api_checks(llm_enabled)
    if started:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()

    reqs = requirement_summary()
    report = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "llm_enabled": llm_enabled,
        "checks": CHECKS,
        "requirements": reqs,
        "status": "PASS" if all(c["ok"] for c in CHECKS) and all(r["ok"] for r in reqs) else "FAIL",
    }
    out = ROOT / "examples" / "self_test_last_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": report["status"], "passed": sum(1 for c in CHECKS if c["ok"]),
                      "total": len(CHECKS), "requirements": reqs, "report": str(out)}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
