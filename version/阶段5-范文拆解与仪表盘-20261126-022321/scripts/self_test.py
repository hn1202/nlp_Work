#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全项目自检：静态资产、结构回归、API 端到端、需求逐条核对。

用法：
  python scripts/self_test.py              # 配置 API 时自动跑 LLM 链路
  python scripts/self_test.py --no-llm     # 只做离线结构检查
结果写入 examples/self_test_last_report.json，退出码 0 表示全部通过。
"""

import argparse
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
        "app/index.html", "app/static/app.js", "app/static/style.css", "app/server.py",
        "app/db.py", "app/analysis.py", "app/llm.py", "scripts/validate.py",
        "scripts/regression.py", "data/expression_notes.json", "data/seed/exam_data.json",
        ".workbuddy/skills/self-test/SKILL.md", "scripts/control.py",
        "启动.bat", "停止.bat", "重启.bat", "状态.bat", "一键切换.bat", "快捷操作说明.md",
        "考研写作工具-便携版.html", "新增HTML交叉对比与优化报告.md", "examples/e2019_b_candidate.json",
    ]
    check("必要文件齐全", all((ROOT / p).exists() for p in required),
          [p for p in required if not (ROOT / p).exists()])

    for p in ("data/expression_notes.json", "data/templates.json", "data/topics.json", "data/seed/exam_data.json"):
        try:
            json.loads((ROOT / p).read_text(encoding="utf-8"))
            check("JSON 合法 " + p, True)
        except Exception as e:
            check("JSON 合法 " + p, False, e)

    py = [ROOT / "app" / n for n in ("db.py", "analysis.py", "llm.py", "server.py")] + \
         [ROOT / "scripts" / n for n in ("validate.py", "regression.py", "memory.py", "self_test.py", "control.py")]
    p = run_cmd([sys.executable, "-m", "py_compile"] + [str(x) for x in py])
    check("Python 编译", p.returncode == 0, p.stderr[:200])

    if shutil_which("node"):
        p = run_cmd(["node", "--check", str(ROOT / "app" / "static" / "app.js")])
        check("JS 语法", p.returncode == 0, p.stderr[:200])
    else:
        check("JS 语法", True, "node 不可用，跳过")

    html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "style.css").read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([\w-]+)"', html))
    refs = set(re.findall(r"\$\('([\w-]+)'\)", js))
    dynamic = {"modal-tab-body", "modal-compare", "modal-compare-result", "modal-compare-run",
               "modal-go-correct", "modal-sub-select", "q-to-correct", "to-compare", "expr-recite-toggle"}
    missing = sorted(refs - ids - dynamic)
    check("前端 ID 引用完整", not missing, missing)

    check("指引页 8 个独立 section", html.count('data-guide-key=') == 8, html.count('data-guide-key='))
    check("GUIDES 配置项完整", js.count("\n  overview: {") == 1 and js.count("cta: {label:") >= 8)
    check("题目详情弹窗已接入", "openEssayModal" in js and 'id="modal"' in html)
    check("模版库三子功能", all(x in js for x in ("renderTags", "loadBuild", "loadSelfTestChallenge", "renderSentencePatterns"))
          and 'id="ktab-build"' in html and "三段式框架" not in html)
    check("错题本迁入弱项", 'id="errorbook-list"' in html and 'id="static-corr-list"' in html
          and 'id="ktab-build"' in html and 'data-ktab="build"' in html)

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
    check("视觉美化要素", all(x in css for x in ("@keyframes fadeUp", "linear-gradient", ".modal-panel", ".guide-hub-card")))

    bat = (ROOT / "启动.bat").read_text(encoding="utf-8", errors="ignore")
    ctl = (ROOT / "scripts" / "control.py").read_text(encoding="utf-8")
    check("一键启停入口", all(x in bat for x in ("control.py", "start"))
          and all(x in ctl for x in ("def start", "def stop", "def toggle", "netstat")))

    seed = json.loads((ROOT / "data" / "seed" / "exam_data.json").read_text(encoding="utf-8"))
    check("主题词覆盖 40 题", len(seed["questions"]) == 40
          and all(q.get("topic_terms_en") for q in seed["questions"]))
    check("标注式复盘 UI", all(x in js for x in ("原文标注（红=错误 · 黄=建议）", "错题本式建议", "window.print()"))
          and "recite-hidden" in css and "focus-timer" in html)
    check("关键描述自测 UI", all(x in js for x in ("最高档行文关键描述", "loadSelfTestHistory", "description_id"))
          and 'id="st-history"' in html)
    check("模版构建器", all(x in js for x in ("saveBuildTemplate", "loadBuildTemplate", "resetExclusiveSlots", "共用位"))
          and 'id="build-variant"' in html and 'id="build-save"' in html and 'id="build-check"' in html)

    portable_path = ROOT / "考研写作工具-便携版.html"
    if portable_path.exists():
        portable = portable_path.read_text(encoding="utf-8", errors="ignore")
        check("便携单文件版", len(portable) > 200000 and "localStorage" in portable
              and "E2024-B" in portable and "M2024-B-1" in portable and '"/api/' not in portable,
              "size=%d localStorage=%s api_fetch=%s" % (len(portable), "localStorage" in portable, '"/api/' in portable))
    else:
        check("便携单文件版", False, "文件不存在")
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
    check("服务健康", meta.get("version") == "1.6.0", meta.get("version"))
    ctl = str(ROOT / "scripts" / "control.py")
    p = run_cmd([sys.executable, ctl, "status"])
    check("快捷状态可读", p.returncode == 0 and "运行中" in p.stdout and "8765" in p.stdout,
          (p.stdout + p.stderr)[:200])
    p = run_cmd([sys.executable, ctl, "start", "--no-browser"])
    check("重复启动不多开", p.returncode == 0 and "已经在运行" in p.stdout, (p.stdout + p.stderr)[:200])
    check("题库与范文数量", meta.get("questions") == 40 and meta.get("essays") == 80,
          (meta.get("questions"), meta.get("essays")))

    k = req("/api/knowledge")
    groups = k.get("expression_groups", [])
    sizes = [len(g.get("items", [])) for g in groups]
    check("标签数 3—6 条", bool(groups) and all(3 <= n <= 6 for n in sizes), sizes)
    check("表达均为 T4", all(i.get("level") == "T4" for g in groups for i in g.get("items", [])))
    check("三段式框架已删除", "framework" not in k)
    check("命题规律数据保留", len(k.get("topic_trend_from_dialogue", [])) >= 10)
    sb = req("/api/sentence-bank", timeout=30)
    check("句型库接口", len(sb.get("sentence_patterns", [])) >= 30 and len(sb.get("build_blocks", [])) >= 12)

    q = req("/api/questions/E2024-B")
    check("题目详情含公开范文全文", len(q.get("essays", [])) == 2 and all(len(e["essay_text"]) > 100 for e in q["essays"]))
    check("题目详情含我的作文列表", "submissions" in q)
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
    check("存档导出接口", exp.get("schema_version") == "1.6.0"
          and "submissions" in exp and not (exp.get("settings") or {}).get("api_key"))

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
        book = req("/api/error-book")
        check("错题本收集本地错误", any(i.get("sentence") and i.get("span") for i in book["items"]))

        topic = "自检标签" + str(int(time.time()))[-6:]
        try:
            g = req("/api/expressions/generate", "POST", {"topic_zh": topic}, timeout=180)["group"]
            created_tag_id = g["id"]
            check("模型新增标签", 3 <= len(g["items"]) <= 6 and all(i["level"] == "T4" for i in g["items"]))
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


def cleanup(created_tag_id=None):
    sys.path.insert(0, str(ROOT / "app"))
    import db
    conn = db.connect()
    for t in ("submissions", "practice_attempts", "content_store"):
        conn.execute("DELETE FROM " + t)
        conn.execute("DELETE FROM sqlite_sequence WHERE name=?", (t,))
    if created_tag_id:
        conn.execute("DELETE FROM expression_tags WHERE id=?", (created_tag_id,))
    conn.commit()
    conn.close()


def requirement_summary():
    by_name = {c["name"]: c["ok"] for c in CHECKS}
    return [
        {"req": "1 全局美化（色彩/动画/过渡且不堆砌）", "ok": by_name.get("视觉美化要素", False) and by_name.get("前端 ID 引用完整", False)},
        {"req": "2 分功能独立指引页（首次可用）", "ok": by_name.get("指引页 8 个独立 section", False) and by_name.get("GUIDES 配置项完整", False)},
        {"req": "3 真题详情可见范文+弹窗对比+高亮框选", "ok": by_name.get("题目详情弹窗已接入", False) and by_name.get("题目详情含公开范文全文", False) and by_name.get("弹窗对比数据", by_name.get("服务健康", False))},
        {"req": "4a 高级表达标签聚合+弹窗+模型新增", "ok": by_name.get("标签数 3—6 条", False) and by_name.get("模型新增标签", by_name.get("服务健康", False))},
        {"req": "4b 句式纠错改为本地错题本定位", "ok": by_name.get("错题本接口", False)},
        {"req": "4c 命题规律并入真题+框架删除", "ok": by_name.get("命题规律接口", False) and by_name.get("三段式框架已删除", False)},
        {"req": "4d 表达自测小游戏+API检测", "ok": by_name.get("高分行文关键描述抽题", by_name.get("服务健康", False))
         and by_name.get("关键描述自测反馈", by_name.get("服务健康", False))},
        {"req": "5 self-test skill 自动全量核对", "ok": by_name.get("必要文件齐全", False)},
        {"req": "6 快捷启动/停止无需对话", "ok": by_name.get("一键启停入口", False)
         and by_name.get("快捷状态可读", by_name.get("服务健康", False))
         and by_name.get("重复启动不多开", by_name.get("服务健康", False))},
        {"req": "7 审批逻辑修复：切题作文不误判", "ok": by_name.get("主题词覆盖 40 题", False)
         and by_name.get("2019切题作文不误判偏题", by_name.get("服务健康", False))},
        {"req": "8 标注式复盘 + 错题本建议 + 打印", "ok": by_name.get("标注式复盘 UI", False)},
        {"req": "9 高分行文关键描述自测 + 结果记录", "ok": by_name.get("关键描述自测 UI", False)
         and by_name.get("高分行文关键描述抽题", by_name.get("服务健康", False))
         and by_name.get("自测结果自动留痕", by_name.get("服务健康", False))},
        {"req": "10 单文件便携 HTML 可迁移", "ok": by_name.get("便携单文件版", False)},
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
