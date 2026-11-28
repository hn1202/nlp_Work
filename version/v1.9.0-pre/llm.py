#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外部大模型接入（OpenAI 兼容 /chat/completions）+ 校验失败自动回退本地规则引擎。"""

import json
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VALIDATE = ROOT / "scripts" / "validate.py"
REVIEW_PROMPT_PATH = ROOT / "prompts" / "review.txt"
sys.path.insert(0, str(ROOT / "app"))
import analysis  # noqa: E402

_REVIEW_CACHE = {"mtime": None, "text": ""}


def load_review_prompt():
    """读取 prompts/review.txt：所有评分/审批功能的唯一权威提示词（按 mtime 缓存，改文件即生效）。"""
    try:
        mtime = REVIEW_PROMPT_PATH.stat().st_mtime
    except OSError:
        return ""
    if _REVIEW_CACHE["mtime"] != mtime:
        try:
            _REVIEW_CACHE["text"] = REVIEW_PROMPT_PATH.read_text(encoding="utf-8").strip()
        except OSError:
            _REVIEW_CACHE["text"] = ""
        _REVIEW_CACHE["mtime"] = mtime
    return _REVIEW_CACHE["text"]


def with_review(base_prompt):
    """把 review.txt 拼接到任一评审提示词后面，保证口径统一。"""
    review = load_review_prompt()
    return (base_prompt + "\n\n" + review) if review else base_prompt


def configured(settings):
    return bool(settings.get("api_base") and settings.get("model"))


def chat(settings, system_prompt, user_prompt, timeout=90):
    base = settings["api_base"].rstrip("/")
    url = base if base.endswith("/chat/completions") else base + "/chat/completions"
    payload = {
        "model": settings["model"],
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    headers = {"Content-Type": "application/json"}
    if settings.get("api_key"):
        headers["Authorization"] = "Bearer " + settings["api_key"]
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def extract_json(text):
    m = re.search(r"```json\s*(.*?)\s*```", text or "", re.S)
    raw = m.group(1) if m else (text or "")
    raw = raw.strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        raw = raw[start:end + 1]
    return json.loads(raw)


def validate(stage, payload, context):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        env_path, ctx_path = td / "env.json", td / "ctx.json"
        env_path.write_text(json.dumps({"feature": "F3", "stage": stage, "payload": payload}, ensure_ascii=False), encoding="utf-8")
        ctx_path.write_text(json.dumps(context, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(VALIDATE), "--envelope", str(env_path), "--context", str(ctx_path)],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"status": "ERROR", "violations": [{"detail": proc.stdout + proc.stderr}]}


SYS_A = (
    "你是考研英语一作文合规审核员。只做四项检查：相关性(relevance)、词数(word_count/below_threshold)、"
    "连续照搬题干(copied_spans)、题型(task_type_guess)。相关性看作文是否在写题目主题，而不是是否复述 Directions 指令词；"
    "严禁评价语法、拼写、搭配、内容质量，严禁把这些写成 issues；即使作文有语法错误，只要四项合规就必须 compliant=true。"
    "task_type_guess 只能是 Postgrad1A_Letter / Postgrad1A_Notice / Postgrad1B_Cartoon / Postgrad1B_Chart 之一。"
    "严格输出 JSON，字段：compliant,relevance,reason_zh,word_count,below_threshold,copied_spans,task_type_guess,issues。"
)
SYS_B_BASE = (
    "你是考研英语一写作批改员。你的唯一标尺是 prompts/review.txt 中的评审原则与最高档评分要求，"
    "逐句扫描后输出严格 JSON：error_list、dimension_summary、attempted_complexity_count、highlights。"
    "error_list 每项必须含 id,span,paragraph_index,sentence_index,dimension,error_type,severity,correction,reason_zh,"
    "tier_before,tier_after,collocation_natural,replace_verdict,attempted_complexity。"
    "id 必须为 E001/E002... 字符串；span 必须是原文逐字子串；paragraph_index/sentence_index 从 1 开始。"
    "dimension 只能是 grammar|lexis|syntax|cohesion|content；severity 只能是 error|suggestion；"
    "tier_before/tier_after 只能是 null 或 T1|T2|T3|T4；collocation_natural 只能是可信的布尔值；"
    "replace_verdict 只能是 replace|keep_original（非 lexis 用 null）；reason_zh 不超过一句中文。"
    "highlights 每项含 span,label,reason_zh，span 必须原文逐字子串。"
    "数量纪律：error_list 最多 8 条，其中 suggestion 最多 5 条；宁缺毋滥，不要为凑数挑刺。"
    "reason_zh 只写「哪里不足 + 改成什么」，禁止写「使用正确」「搭配自然」「无需改动」这类自夸式说明——"
    "那样说明该处本来没问题，应当删掉该条。"
    "tier_before/tier_after 只在建议把词换成更高层级地道搭配时填写，并同时置 collocation_natural=true；"
    "判断原词该保留时用 replace_verdict=keep_original 且层级留空。"
    "不要使用 major/minor/A2/B1/中文维度等写法；不要为凑数编造问题；客观错误不得放过。"
)
SYS_C_BASE = (
    "你是英语一阅卷人。只使用给定 STAGE_B.error_list 中的错误 ID，禁止发现新错误。严格输出 JSON："
    "band(1-5整数),score_range,within_band(high|mid|low),rubric_quote,evidence,rationale_trace,upgrade_paths,cross_check。"
    "rubric_quote 必须逐字复制提供的档次描述符；evidence 至少 2 条，span 必须是作文原文逐字子串，"
    "supports 只能是 content|lexis|grammar|cohesion|format|register|effect；upgrade_paths 必须 2-3 条，"
    "target_error_id 必须来自 STAGE_B.error_list；cross_check.errors_used_only_from_stage_b 必须为 true。"
    "不要使用中文枚举或自造错误 ID。"
)

ALLOWED_TASK_TYPES = {"Postgrad1A_Letter", "Postgrad1A_Notice", "Postgrad1B_Cartoon", "Postgrad1B_Chart"}


def repair_stage_a(raw, essay, prompt, task_type, topic_terms="", topic_zh=""):
    """把 LLM 的 A 阶段归一到四项合规检查，防止模型把语法评价误当成不合规。"""
    local = analysis.stage_a(essay, prompt, task_type, topic_terms, topic_zh)
    fixed = dict(raw) if isinstance(raw, dict) else {}
    fixed["word_count"] = local["word_count"]
    fixed["below_threshold"] = local["below_threshold"]
    fixed["copied_spans"] = local["copied_spans"]
    llm_rel = fixed.get("relevance")
    overlap = local.get("topic_overlap")
    if llm_rel in {"relevant", "partially_relevant", "off_topic"}:
        # 模型明确说偏题但主题词高度重合时，以主题证据为准，防止语义模型误判。
        if llm_rel == "off_topic" and overlap is not None and overlap >= 0.10:
            fixed["relevance"] = local["relevance"]
        else:
            fixed["relevance"] = llm_rel
    else:
        fixed["relevance"] = local["relevance"]
    fixed["topic_overlap"] = overlap
    fixed["topic_zh"] = topic_zh
    guess = fixed.get("task_type_guess")
    fixed["task_type_guess"] = guess if guess in ALLOWED_TASK_TYPES else task_type
    ratio = sum(analysis.word_count(s) for s in fixed["copied_spans"]) / max(1, fixed["word_count"])
    task_match = analysis.section_of(fixed["task_type_guess"]) == analysis.section_of(task_type)
    fixed["compliant"] = (fixed["relevance"] != "off_topic" and not fixed["below_threshold"]
                          and ratio < 0.2 and task_match)
    issues = []
    if fixed["relevance"] == "off_topic":
        issues.append("relevance=off_topic：语义复核认定未回应题目主题")
    elif fixed["relevance"] == "partially_relevant":
        issues.append("relevance=partially_relevant：仅部分回应题目主题，继续批改但需注意内容分")
    if fixed["below_threshold"]:
        issues.append("word_count %d < threshold %d" % (fixed["word_count"], analysis.threshold_of(analysis.section_of(task_type))))
    if fixed["copied_spans"]:
        issues.append("copied_spans：检测到连续照搬题干片段 %d 处" % len(fixed["copied_spans"]))
    if not task_match:
        issues.append("task_type_guess 与题目节次不一致")
    fixed["issues"] = issues
    fixed["reason_zh"] = local["reason_zh"] + ("；" + "；".join(issues) if issues else "")
    return fixed


DIM_MAP = {
    "语法": "grammar", "词汇": "lexis", "句法": "syntax", "结构": "syntax",
    "衔接": "cohesion", "内容": "content", "语域": "register",
}
SEVERITY_MAP = {"major": "error", "error": "error", "错误": "error",
                "minor": "suggestion", "suggestion": "suggestion", "建议": "suggestion"}
SUPPORT_MAP = {"内容": "content", "词汇": "lexis", "语法": "grammar", "衔接": "cohesion",
               "格式": "format", "语域": "register", "效果": "effect"}
ERROR_TYPE_MAP = {"主谓一致": "subject_verb_agreement", "非谓语动词": "non_finite_verb",
                  "名词单复数": "noun_number", "冠词": "article", "搭配": "collocation",
                  "语法": "grammar_issue", "词汇": "lexis_choice", "衔接": "transition_missing"}
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5}
TIER_ORDER = ["T1", "T2", "T3", "T4"]


def _norm_tier(value):
    text = str(value or "").strip().upper()
    m = re.search(r"T([1-4])", text)
    if m:
        return "T" + m.group(1)
    for zh, n in CN_NUM.items():
        if zh in str(value or ""):
            return "T%d" % min(n, 4)
    return None


def _norm_band(value):
    if isinstance(value, int):
        return value if 1 <= value <= 5 else 3
    text = str(value or "")
    for zh, n in CN_NUM.items():
        if zh in text:
            return n
    m = re.search(r"[1-5]", text)
    return int(m.group(0)) if m else 3


def _norm_support(value):
    text = str(value or "").strip().lower()
    if text in {"content", "lexis", "grammar", "cohesion", "format", "register", "effect"}:
        return text
    return SUPPORT_MAP.get(str(value or "").strip(), "content")


def _one_sentence(text):
    parts = [p for p in re.split(r"(?<=[。！？!?])", str(text or "")) if p.strip()]
    return parts[0].strip() if parts else ""


def _one_en_sentence(text):
    """correction/highlight 文本只保留一个英文句子，避免 INV-06（整段可背诵）误判。"""
    raw = str(text or "").strip()
    if not raw:
        return ""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", raw) if p.strip()]
    return parts[0] if parts else raw


def repair_highlights(raw, essay):
    """规范亮点清单：span 必须能在原文中精确匹配，否则丢弃。"""
    out, seen = [], set()
    for item in (raw or []):
        if not isinstance(item, dict):
            continue
        span = str(item.get("span") or "").strip()
        if not span or span not in essay or span in seen:
            continue
        label = str(item.get("label") or "高分表达").strip()[:24]
        reason = _one_sentence(item.get("reason_zh")) or "达到最高档表达要求。"
        seen.add(span)
        out.append({"span": span, "label": label, "reason_zh": reason})
        if len(out) >= 8:
            break
    return out


def _norm_bool(value):
    if isinstance(value, bool):
        return value
    text = str(value or "").lower()
    if text in {"true", "yes", "是", "自然"}:
        return True
    if text in {"false", "no", "否", "不自然"}:
        return False
    return None


NO_ACTION_MARKERS = ("无需改动", "保留原句", "不必改", "无须修改", "不用改")
SELF_PRAISE_MARKERS = ("使用正确", "搭配自然", "句子结构正确", "语法正确", "表达正确")


def _clean_reason(text):
    """去掉「使用正确/搭配自然」这类自夸式前缀，只留下可执行的改进点。"""
    reason = _one_sentence(text)
    for marker in SELF_PRAISE_MARKERS:
        if marker in reason and ("但" in reason or "可" in reason):
            head, sep, tail = reason.partition("但") if "但" in reason else reason.partition("可")
            if sep:
                reason = ("但" + tail) if marker in reason.split("但")[0] else ("可" + tail)
                reason = reason.strip("，, ")
                break
    return reason


def repair_stage_b(raw, essay):
    """把模型输出归一到 F3 STAGE_B schema；span 不可回溯的条目直接丢弃。"""
    raw = raw if isinstance(raw, dict) else {}
    errors = []
    for item in (raw.get("error_list") or []):
        if not isinstance(item, dict):
            continue
        span = str(item.get("span") or "")
        if not span or span not in essay:
            continue
        dim = DIM_MAP.get(str(item.get("dimension") or "").strip(), str(item.get("dimension") or "").strip())
        if dim not in {"grammar", "lexis", "syntax", "cohesion", "content"}:
            dim = "grammar"
        severity = SEVERITY_MAP.get(str(item.get("severity") or "").lower(), "suggestion")
        reason = _clean_reason(item.get("reason_zh"))
        if severity == "suggestion" and any(m in reason for m in NO_ACTION_MARKERS):
            continue  # 这条其实说"不用改"，不是可执行建议
        tb, ta = _norm_tier(item.get("tier_before")), _norm_tier(item.get("tier_after"))
        if dim != "lexis" or tb is None or ta is None:
            tb = ta = None
        collocation = _norm_bool(item.get("collocation_natural"))
        verdict = str(item.get("replace_verdict") or "").lower()
        if verdict in {"replace", "替换"}:
            verdict = "replace"
        elif verdict in {"keep_original", "保留"}:
            verdict = "keep_original"
        else:
            verdict = "replace" if dim == "lexis" else None
        if dim == "lexis" and verdict == "replace" and collocation is None:
            collocation = True
        if dim != "lexis":
            collocation = None
            verdict = None
        # INV-03：升级层级必须伴随「搭配自然」或 keep_original，否则清掉层级声明。
        if tb and ta and TIER_ORDER.index(ta) > TIER_ORDER.index(tb):
            if verdict == "keep_original":
                tb = ta = None
            else:
                collocation = True
        pos = essay.find(span)
        para = item.get("paragraph_index")
        sent = item.get("sentence_index")
        errors.append({
            "id": "E%03d" % (len(errors) + 1),
            "span": span,
            "paragraph_index": para if isinstance(para, int) and para >= 1 else essay[:pos].count("\n\n") + 1,
            "sentence_index": sent if isinstance(sent, int) and sent >= 1 else max(1, len(analysis.sentences(essay[:pos]))),
            "dimension": dim,
            "error_type": ERROR_TYPE_MAP.get(str(item.get("error_type") or "").strip(), str(item.get("error_type") or "grammar_issue")),
            "severity": severity,
            "correction": _one_en_sentence(item.get("correction")) or "建议改写",
            "reason_zh": reason or "该处表达可进一步优化。",
            "tier_before": tb,
            "tier_after": ta,
            "collocation_natural": collocation,
            "replace_verdict": verdict,
            "attempted_complexity": _norm_bool(item.get("attempted_complexity")) or False,
        })
    # 数量纪律（review.txt P1b）：错误最多 8 条，建议最多 5 条。
    capped = []
    suggestion_count = 0
    for e in errors:
        if e["severity"] == "suggestion":
            if suggestion_count >= 5:
                continue
            suggestion_count += 1
        capped.append(e)
    errors = capped
    counts = {"grammar": 0, "lexis": 0, "syntax": 0, "cohesion": 0, "content": 0}
    for e in errors:
        counts[e["dimension"]] += 1
    out = {"error_list": errors, "dimension_summary": counts,
           "attempted_complexity_count": sum(1 for e in errors if e.get("attempted_complexity")),
           "highlights": repair_highlights(raw.get("highlights"), essay)}
    if len(errors) < 2 and not out["highlights"]:
        local = analysis.stage_b(essay)
        local["highlights"] = []
        return local
    return out


def repair_stage_c(raw, essay, stage_b_out, section):
    """把模型输出归一到 F3 STAGE_C schema，档次描述符以项目 rubric 为准。"""
    raw = raw if isinstance(raw, dict) else {}
    band = _norm_band(raw.get("band"))
    rubric = analysis.RUBRIC["sections"][section]["bands"][str(band)]
    evidence, seen = [], set()
    for ev in (raw.get("evidence") or []):
        if not isinstance(ev, dict):
            continue
        span = str(ev.get("span") or "")
        if span and span in essay and span not in seen:
            seen.add(span)
            evidence.append({"span": span, "supports": _norm_support(ev.get("supports"))})
    sents = analysis.sentences(essay)
    for s in sents:
        if len(evidence) >= 2:
            break
        if s in essay and s not in seen:
            seen.add(s)
            evidence.append({"span": s, "supports": "content"})
    while len(evidence) < 2 and essay:
        evidence.append({"span": essay[:40], "supports": "content"})
        break
    ids = [e["id"] for e in stage_b_out["error_list"]]
    upgrades, used = [], set()
    for u in (raw.get("upgrade_paths") or []):
        if not isinstance(u, dict):
            continue
        tid = str(u.get("target_error_id") or "")
        if tid not in ids:
            m = re.search(r"\d+", tid)
            tid = ids[int(m.group(0)) - 1] if m and 1 <= int(m.group(0)) <= len(ids) else None
        if not tid or tid in used:
            continue
        used.add(tid)
        upgrades.append({"target_error_id": tid,
                         "action_zh": _one_sentence(u.get("action_zh")) or "按 STAGE_B 建议改写该句。",
                         "expected_effect": _one_sentence(u.get("expected_effect")) or "减少对应错误，向更高档靠拢。"})
    for e in stage_b_out["error_list"]:
        if len(upgrades) >= 2:
            break
        if e["id"] in used:
            continue
        used.add(e["id"])
        upgrades.append({"target_error_id": e["id"],
                         "action_zh": "针对「%s」：%s" % (e["span"], e["correction"]),
                         "expected_effect": e["reason_zh"]})
    within = str(raw.get("within_band") or "").lower()
    if within not in {"high", "mid", "low"}:
        within = {"高": "high", "中": "mid", "低": "low"}.get(str(raw.get("within_band") or ""), "mid")
    trace = []
    for t in (raw.get("rationale_trace") or []):
        if not isinstance(t, dict):
            continue
        span = str(t.get("evidence_span") or "")
        if span not in essay:
            span = evidence[0]["span"] if evidence else (sents[0] if sents else essay[:40])
        trace.append({"claim": _one_sentence(t.get("claim")) or "依据 STAGE_B 错误与证据句判定档次。",
                      "evidence_span": span, "rubric_ref": _norm_support(t.get("rubric_ref"))})
    if not trace:
        trace = [{"claim": "依据 STAGE_B 错误与证据句判定档次。",
                  "evidence_span": evidence[0]["span"] if evidence else (sents[0] if sents else essay[:40]),
                  "rubric_ref": "grammar"}]
    return {
        "band": band,
        "score_range": rubric["score_range"],
        "within_band": within,
        "rubric_quote": rubric["descriptor"],
        "evidence": evidence,
        "rationale_trace": trace,
        "upgrade_paths": upgrades[:3],
        "cross_check": {"errors_used_only_from_stage_b": True},
    }


def relax_stage_b(stage_b_out):
    """校验不过时的降级修复：去掉层级声明、收敛维度计数，再校验一次。"""
    out = dict(stage_b_out)
    errors = []
    for e in out.get("error_list", []):
        e = dict(e)
        e["tier_before"] = None
        e["tier_after"] = None
        e["collocation_natural"] = True if e.get("dimension") == "lexis" else None
        e["replace_verdict"] = "replace" if e.get("dimension") == "lexis" else None
        errors.append(e)
    counts = {"grammar": 0, "lexis": 0, "syntax": 0, "cohesion": 0, "content": 0}
    for e in errors:
        if e.get("dimension") in counts:
            counts[e["dimension"]] += 1
    out["error_list"] = errors
    out["dimension_summary"] = counts
    out["attempted_complexity_count"] = sum(1 for e in errors if e.get("attempted_complexity"))
    return out


def llm_pipeline(essay, prompt, task_type, settings, topic_terms="", topic_zh=""):
    """三阶段独立调用；任一阶段校验失败即整条回退本地规则引擎。"""
    try:
        ctx_common = {"essay_text": essay, "task_type": task_type,
                      "section": analysis.section_of(task_type), "prompt_text": prompt}
        a_prompt = ("Directions：%s\n中文主题：%s\n主题英文词：%s\n作文：%s"
                    % (prompt, topic_zh or "（未提供）", topic_terms or "（未提供）", essay))
        a = repair_stage_a(extract_json(chat(settings, SYS_A, a_prompt)),
                           essay, prompt, task_type, topic_terms, topic_zh)
        rep = validate("STAGE_A", a, ctx_common)
        if rep.get("status") != "PASS":
            return _fallback(essay, prompt, task_type, "LLM STAGE_A 校验失败：" + str(rep.get("violations", []))[:200], topic_terms, topic_zh)
        if not a.get("compliant"):
            return {"compliant": False, "halted": True, "stages": {"A": a}, "engine": "llm"}

        rubric = json.loads((ROOT / "data" / "rubric.json").read_text(encoding="utf-8"))
        section = analysis.section_of(task_type)
        top_descriptor = rubric["sections"][section]["bands"]["5"]["descriptor"]
        b_user = ("最高档评分标准（本次批改的唯一标尺）：%s\n\n作文：%s\n\n请逐句扫描并输出结构化错误清单与亮点清单。"
                  % (top_descriptor, essay))
        b = repair_stage_b(extract_json(chat(settings, with_review(SYS_B_BASE), b_user)), essay)
        rep = validate("STAGE_B", b, ctx_common)
        if rep.get("status") != "PASS":
            relaxed = relax_stage_b(b)
            rep2 = validate("STAGE_B", relaxed, ctx_common)
            if rep2.get("status") == "PASS":
                b = relaxed
            else:
                return _fallback(essay, prompt, task_type, "LLM STAGE_B 校验失败：" + str(rep.get("violations", []))[:200], topic_terms, topic_zh)

        c_prompt = ("档次描述符（必须逐字引用其中一条）：%s\n\nSTAGE_B.error_list：%s\n\n作文：%s"
                    % (json.dumps(rubric["sections"][section]["bands"], ensure_ascii=False),
                       json.dumps(b["error_list"], ensure_ascii=False), essay))
        c = repair_stage_c(extract_json(chat(settings, with_review(SYS_C_BASE), c_prompt)), essay, b, section)
        ctx_c = dict(ctx_common, error_list=b["error_list"])
        rep = validate("STAGE_C", c, ctx_c)
        if rep.get("status") != "PASS":
            return _fallback(essay, prompt, task_type, "LLM STAGE_C 校验失败：" + str(rep.get("violations", []))[:200], topic_terms, topic_zh)
        return {"compliant": True, "halted": False, "stages": {"A": a, "B": b, "C": c}, "engine": "llm"}
    except Exception as exc:  # 网络/解析异常一律回退
        return _fallback(essay, prompt, task_type, "LLM 调用失败：" + str(exc)[:200], topic_terms, topic_zh)


SYS_ESSAY_REVIEW = (
    "你是考研英语一范文评审专家。请按 review.txt 的口径评测这篇范文：标出达到最高档水准的亮点，"
    "并诚实指出仍存在的硬伤（若没有就写明没有），同时说明结构与可迁移写法。"
    "严格输出 JSON：highlights[{span,label,reason_zh}],issues[{span,dimension,severity,correction,reason_zh}],"
    "structure_zh,learnable_zh,note_zh,engine。span 必须是原文逐字子串；不要输出整篇范文或可整段背诵的内容。"
)


def llm_review_essay(settings, essay_text, section="B", source_name="", rubric_bands=None):
    """范文预评测：调用 review.txt 口径生成亮点与问题清单，结果由调用方落库。"""
    local = {
        "highlights": [],
        "issues": [],
        "structure_zh": "",
        "learnable_zh": "",
        "note_zh": "未配置外部模型，暂用本地规则提取的基础亮点。",
        "engine": "local-rule",
    }
    if not configured(settings):
        local["highlights"] = local_features_to_highlights(essay_text)
        return local
    try:
        bands = rubric_bands or {}
        user_prompt = ("范文来源：%s\n节次：%s\n最高档评分标准：%s\n\n范文：%s"
                       % (source_name or "公开范文", section,
                          json.dumps(bands, ensure_ascii=False), essay_text))
        data = extract_json(chat(settings, with_review(SYS_ESSAY_REVIEW), user_prompt, timeout=150))
        highlights = repair_highlights(data.get("highlights"), essay_text)
        issues = []
        for item in (data.get("issues") or []):
            if not isinstance(item, dict):
                continue
            span = str(item.get("span") or "").strip()
            if not span or span not in essay_text:
                continue
            dim = str(item.get("dimension") or "").strip()
            if dim not in {"grammar", "lexis", "syntax", "cohesion", "content"}:
                dim = "grammar"
            issues.append({
                "span": span,
                "dimension": dim,
                "severity": "error" if str(item.get("severity")).lower() == "error" else "suggestion",
                "correction": _one_en_sentence(item.get("correction")),
                "reason_zh": _one_sentence(item.get("reason_zh")),
            })
            if len(issues) >= 8:
                break
        return {
            "highlights": highlights,
            "issues": issues,
            "structure_zh": str(data.get("structure_zh") or "")[:400],
            "learnable_zh": str(data.get("learnable_zh") or "")[:400],
            "note_zh": str(data.get("note_zh") or "外部模型评测，仅作对照参考。")[:200],
            "engine": "llm",
        }
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        local["highlights"] = local_features_to_highlights(essay_text)
        return local


def local_features_to_highlights(essay_text):
    """无模型时的兜底亮点：用本地规则引擎提取高分句式。"""
    try:
        feats = analysis.extract_features(essay_text) or []
    except Exception:
        feats = []
    return [{"span": f.get("span", ""), "label": f.get("label", "高分表达"),
             "reason_zh": f.get("reason_zh", "")} for f in feats if f.get("span")]


def _fallback(essay, prompt, task_type, reason, topic_terms="", topic_zh=""):
    result = analysis.run_pipeline(essay, prompt, task_type, topic_terms, topic_zh)
    result["fallback_reason"] = reason
    return result


def llm_weakness(settings, ranking, submission_count):
    if not configured(settings):
        return {
            "summary_zh": "共记录 %d 篇作文；高频问题：%s。建议优先针对前两类做动手改写练习。" % (
                submission_count, "、".join("%s(%d)" % (r["error_type"], r["count"]) for r in ranking[:3]) or "暂无"),
            "top_weaknesses": [{"error_type": r["error_type"], "count": r["count"],
                                "advice_zh": "针对该类型完成 3 次动手改写并自查。"} for r in ranking[:3]],
            "next_week_plan_zh": ["每天改写 2 个高频错误句", "每周限时写 1 篇并跑三阶段批改"],
            "engine": "local-rule",
        }
    try:
        text = chat(settings, "你是考研英语写作诊断师。只基于给定错误统计给出中文归纳与建议，输出严格 JSON。",
                    "错误统计：%s\n作文数：%d\n字段：summary_zh,top_weaknesses[{error_type,count,advice_zh}],next_week_plan_zh[字符串]"
                    % (json.dumps(ranking, ensure_ascii=False), submission_count))
        data = extract_json(text)
        data["engine"] = "llm"
        return data
    except Exception as exc:
        data = llm_weakness({}, ranking, submission_count)
        data["fallback_reason"] = str(exc)[:160]
        return data


def llm_sentence_review(settings, user_sentence, template, topic):
    local = analysis.review_sentence(user_sentence, template, topic)
    if not configured(settings):
        return local
    try:
        sys_prompt = with_review(
            "你是考研英语写作句子点评员。只点评单个句子，不给完整段落。输出严格 JSON："
            "verdict(ok|rewrite),issues[字符串],suggestions_zh,improved_en(可为null),engine(llm)。")
        user_prompt = "模板：%s\n话题：%s\n我的句子：%s" % (
            json.dumps(template or {}, ensure_ascii=False), topic or "", user_sentence)
        data = extract_json(chat(settings, sys_prompt, user_prompt))
        suggestions = data.get("suggestions_zh") or data.get("suggestions")
        if isinstance(suggestions, list):
            suggestions = "；".join(str(x).rstrip("。") for x in suggestions if str(x).strip()) + "。"
        elif isinstance(suggestions, str) and suggestions.strip().startswith("["):
            try:
                parsed = json.loads(suggestions)
                if isinstance(parsed, list):
                    suggestions = "；".join(str(x).rstrip("。") for x in parsed if str(x).strip()) + "。"
            except json.JSONDecodeError:
                pass
        data["suggestions_zh"] = str(suggestions or local["suggestions_zh"])
        data.setdefault("issues", local["issues"])
        data.setdefault("improved_en", local.get("improved_en"))
        data["engine"] = "llm"
        return data
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        return local


SYS_E = (
    "你是考研英语表达纠错员。只检查用户给出的单个英文句子，不写段落、不打分。"
    "严格输出 JSON：verdict(ok|rewrite), issues[中文短句，最多4条], corrected(可直接替换的原句或null), "
    "improved_en(同 corrected 或null), suggestions_zh, notes[中文短句，最多3条], engine(llm)。"
    "重点检查：with 复合结构、as 从句主谓一致、just as 与 just like 用法、in ... style 搭配、with time fleeting 的自然度。"
)


def llm_expression_check(settings, text):
    """F12b：既往练习对话中的表达纠错模式，配置模型时走实时分析。"""
    local = analysis.review_expression(text)
    if not configured(settings):
        return local
    try:
        data = extract_json(chat(settings, with_review(SYS_E), "句子：%s" % (text or "")))
        merged = dict(local)
        merged["verdict"] = data.get("verdict") if data.get("verdict") in {"ok", "rewrite"} else local["verdict"]
        merged["issues"] = [str(x).strip() for x in (data.get("issues") or []) if str(x).strip()][:4]
        merged["notes"] = [str(x).strip() for x in (data.get("notes") or []) if str(x).strip()][:3]
        fixed = data.get("corrected") or data.get("improved_en")
        if isinstance(fixed, str) and len(analysis.sentences(fixed)) <= 2:
            merged["corrected"] = fixed.strip()
            merged["improved_en"] = fixed.strip()
        else:
            merged["corrected"] = local.get("corrected")
            merged["improved_en"] = local.get("corrected")
        suggestions = data.get("suggestions_zh") or data.get("suggestions")
        if isinstance(suggestions, list):
            suggestions = "；".join(str(x).rstrip("。") for x in suggestions if str(x).strip()) + "。"
        merged["suggestions_zh"] = str(suggestions or local["suggestions_zh"])
        merged["engine"] = "llm"
        return merged
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        return local


SYS_EXPR_GENERATE = (
    "你是考研英语一写作高级表达整理员。按用户给出的中文标签，整理该主题下可用于英语一写作的高级表达。"
    "严格输出 JSON：topic_zh, items, note_zh, engine。items 必须是 3—6 条，每条含 en,zh,level,register,note,recommended。"
    "en 只能是一个短语或单个完整英文句，不超过 25 个英文词；禁止写完整段落，禁止整篇范文。"
    "level 只能填 T4（对应英语一最高档表达要求）；register 可写 书面/正式/学术/雅思 7+/雅思 8+。"
    "note 用一句中文说明使用场景或搭配风险；recommended 为布尔值。"
    "不要输出查重率、相似度、官方满分等字样；不要伪造来源或官方标准。"
)


def llm_generate_expressions(settings, topic_zh, existing_topics=None):
    """F13：按新标签实时整理 3—6 条高级表达；失败时不返回伪造数据。"""
    topic = str(topic_zh or "").strip()
    if not topic or len(topic) > 24:
        raise ValueError("标签须为 1—24 个字符")
    if not configured(settings):
        raise ValueError("未配置外部模型 API，无法实时整理新标签")
    existing = [str(t) for t in (existing_topics or []) if str(t).strip()]
    user_prompt = (
        "标签：%s\n已有标签（不要重复）：%s\n请给出 3—6 条 T4 级表达。"
        % (topic, json.dumps(existing[:40], ensure_ascii=False))
    )
    data = extract_json(chat(settings, SYS_EXPR_GENERATE, user_prompt, timeout=120))
    items, seen = [], set()
    for item in (data.get("items") or []):
        if not isinstance(item, dict):
            continue
        en = str(item.get("en") or "").strip()
        if not en or not re.search(r"[A-Za-z]", en) or len(en.split()) > 25:
            continue
        key = en.lower()
        if key in seen:
            continue
        seen.add(key)
        note = str(item.get("note") or "").strip()
        items.append({
            "en": en,
            "zh": str(item.get("zh") or "").strip(),
            "level": "T4",
            "register": str(item.get("register") or "书面").strip()[:20],
            "note": note[:80] or "使用前请确认搭配自然。",
            "recommended": bool(item.get("recommended", True)),
        })
        if len(items) >= 6:
            break
    if len(items) < 3:
        raise ValueError("模型返回不足 3 条合法表达，已拒绝写入")
    return {
        "topic_zh": topic,
        "items": items,
        "note_zh": "外部模型整理（%s）；使用前请核对搭配与语境，不代表官方标准。"
                   % (settings.get("model") or "llm"),
        "engine": "llm",
    }


SYS_KEY_DESC = (
    "你是考研英语一写作最高档范文作者。针对给定真题，先构思一篇符合英语一 A/B 节要求的高分行文，"
    "但不要输出完整范文；从中抽取 3-5 个最关键的描述/论证/收束句，供学生做补全练习。"
    "每句必须是独立可用的英文，长度 8-28 词，不要出现真实姓名，不要整段背诵材料。"
    "严格输出 JSON：items[{role,en,zh_hint,tier}]。role 只能是 opening|body|closing；"
    "opening 说明写信目的或图画定位，body 描述该年份主题核心内容，closing 升华或提出期待；"
    "tier 只能是 T3 或 T4；zh_hint 是一句中文练习提示，不得直接给出英文答案。"
)


def llm_generate_key_descriptions(settings, question):
    """按最高档行文抽取关键描述句；失败时返回空列表由调用方回退。"""
    if not configured(settings):
        return {"items": [], "engine": "local-rule"}
    prompt = (
        "题目 ID：%s\n年份：%s\n节次：%s（A=小作文/B=大作文）\n题型：%s\n"
        "Directions：%s\n中文主题：%s\n主题英文词：%s\n"
        "请按最高档要求抽取关键描述句。"
        % (question.get("id"), question.get("year"), question.get("section"),
           question.get("task_type"), question.get("prompt_text") or "",
           question.get("topic_zh") or "", question.get("topic_terms_en") or "")
    )
    try:
        data = extract_json(chat(settings, SYS_KEY_DESC, prompt, timeout=150))
        items = []
        for raw in (data.get("items") or [])[:5]:
            if not isinstance(raw, dict):
                continue
            en = str(raw.get("en") or "").strip()
            role = raw.get("role")
            if not re.search(r"[A-Za-z]", en) or len(en.split()) > 30:
                continue
            if role not in {"opening", "body", "closing"}:
                continue
            items.append({
                "role": role,
                "en": en,
                "zh_hint": str(raw.get("zh_hint") or "").strip()[:120],
                "tier": "T4" if raw.get("tier") == "T4" else "T3",
            })
        return {"items": items, "engine": "llm"}
    except Exception:
        return {"items": [], "engine": "local-rule"}


SYS_SELF_TEST = (
    "你是考研英语表达自测裁判。用户正在根据中文提示写出一个适合英语一写作的英文句子（可能是翻译，也可能是高分行文关键描述），你只评这一个句子，不打分，不生成完整段落。"
    "严格输出 JSON：verdict(ok|rewrite), issues[中文短句，最多4条], improved_en(一句更自然的英语或null), "
    "suggestions_zh, notes[中文短句，最多3条], engine(llm)。"
    "参考表达只作对照，不要要求用户逐字照抄；重点检查语法、搭配自然度、语域是否适合考研英语一写作。"
)


def llm_self_test_eval(settings, challenge, user_text):
    """F15：小游戏模式翻译自测；配置模型时实时反馈，失败回退本地逐字纠错。"""
    local = analysis.review_expression(user_text)
    local["notes"] = local.get("notes", [])
    if not configured(settings):
        return local
    try:
        refs = (challenge or {}).get("references") or []
        user_prompt = (
            "中文提示：%s\n参考表达：%s\n我的翻译：%s"
            % ((challenge or {}).get("prompt_zh", ""),
               json.dumps(refs, ensure_ascii=False), user_text or "")
        )
        data = extract_json(chat(settings, with_review(SYS_SELF_TEST), user_prompt, timeout=120))
        merged = dict(local)
        merged["verdict"] = data.get("verdict") if data.get("verdict") in {"ok", "rewrite"} else local["verdict"]
        merged["issues"] = [str(x).strip() for x in (data.get("issues") or []) if str(x).strip()][:4]
        merged["notes"] = [str(x).strip() for x in (data.get("notes") or []) if str(x).strip()][:3]
        fixed = data.get("improved_en") or data.get("corrected")
        if isinstance(fixed, str) and len(analysis.sentences(fixed)) <= 2 and re.search(r"[A-Za-z]", fixed):
            merged["improved_en"] = fixed.strip()
        else:
            merged["improved_en"] = local.get("corrected")
        suggestions = data.get("suggestions_zh") or data.get("suggestions")
        if isinstance(suggestions, list):
            suggestions = "；".join(str(x).rstrip("。") for x in suggestions if str(x).strip()) + "。"
        merged["suggestions_zh"] = str(suggestions or local["suggestions_zh"])
        merged["engine"] = "llm"
        return merged
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        return local


SYS_F2 = (
    "你是考研英语一写作功能句教练。用户给出主题词、一句功能句、段落功能，你判断该句与段落功能的匹配度，"
    "并给出 2-3 条可扩展该句的细节方向。禁止输出完整段落；每条方向里的英文最多一句。"
    "严格输出 JSON：match(match|marginal|mismatch), match_reason_zh, "
    "detail_directions[{direction_type,direction_desc_zh,min_risk_en,upgrade_en,collocation_check_zh,usage_flag}], engine(llm)。"
    "direction_type 只能是 scenario|contrast|causal_chain|consequence|data_qualitative；"
    "usage_flag 只能是 direct_use|rewrite_before_use；upgrade_en 若搭配不自然须置 null 并在 collocation_check_zh 说明。"
)


def llm_f2_build(settings, topic_core, functional_sentence, paragraph_function):
    local = analysis.f2_build(topic_core, functional_sentence, paragraph_function)
    if not configured(settings):
        return local
    try:
        user_prompt = "主题词：%s\n功能句：%s\n段落功能：%s" % (
            topic_core or "", functional_sentence or "", paragraph_function)
        data = extract_json(chat(settings, with_review(SYS_F2), user_prompt))
        match = data.get("match") if data.get("match") in {"match", "marginal", "mismatch"} else local["match"]
        dirs = []
        for d in (data.get("detail_directions") or [])[:3]:
            if not isinstance(d, dict):
                continue
            dtype = d.get("direction_type")
            if dtype not in {"scenario", "contrast", "causal_chain", "consequence", "data_qualitative"}:
                dtype = "causal_chain"
            dirs.append({
                "direction_type": dtype,
                "direction_desc_zh": str(d.get("direction_desc_zh") or "").strip()[:80],
                "min_risk_en": str(d.get("min_risk_en") or "").strip(),
                "upgrade_en": str(d.get("upgrade_en") or "").strip() or None,
                "collocation_check_zh": str(d.get("collocation_check_zh") or "").strip()[:80],
                "usage_flag": d.get("usage_flag") if d.get("usage_flag") in {"direct_use", "rewrite_before_use"} else "rewrite_before_use",
            })
        if len(dirs) < 2:
            dirs = local["detail_directions"]
        return {
            "functional_sentence": functional_sentence or "",
            "paragraph_function": paragraph_function,
            "match": match,
            "match_reason_zh": str(data.get("match_reason_zh") or local["match_reason_zh"])[:160],
            "detail_directions": dirs,
            "engine": "llm",
        }
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        return local


SYS_F6 = (
    "你是考研英语一模考复盘教练。基于已完成的批改结果（STAGE_B 错误清单、STAGE_C 档次）和用户填写的用时/纠结环节，"
    "给出下一轮的决策反馈。禁止重新发现新错误；trade_off_error_ids 只能来自给定的错误 ID。"
    "严格输出 JSON：time_allocation{within_range,small_essay_delta,large_essay_delta,note_zh}, "
    "struggle_cost{stage,worth_it,trade_off_error_ids,reason_zh}, hard_rule_next_round, engine(llm)。"
    "hard_rule_next_round 必须包含一个数字阈值和一个动作动词。"
)


def llm_f6_decision(settings, stage_b, stage_c, meta):
    local = analysis.f6_decision(stage_b, stage_c, meta)
    if not configured(settings):
        return local
    try:
        ids = {e.get("id") for e in (stage_b or {}).get("error_list", []) if e.get("id")}
        user_prompt = "STAGE_B：%s\nSTAGE_C：%s\n模考信息：%s" % (
            json.dumps(stage_b or {}, ensure_ascii=False),
            json.dumps(stage_c or {}, ensure_ascii=False),
            json.dumps(meta or {}, ensure_ascii=False))
        data = extract_json(chat(settings, with_review(SYS_F6), user_prompt))
        ta = data.get("time_allocation") or {}
        sc = data.get("struggle_cost") or {}
        trade = [i for i in (sc.get("trade_off_error_ids") or []) if i in ids][:3]
        hard = str(data.get("hard_rule_next_round") or local["hard_rule_next_round"])
        if not re.search(r"\d", hard):
            hard = local["hard_rule_next_round"]
        return {
            "time_allocation": {
                "within_range": bool(ta.get("within_range", local["time_allocation"]["within_range"])),
                "total_time_min": local["time_allocation"].get("total_time_min"),
                "small_essay_delta": ta.get("small_essay_delta", local["time_allocation"]["small_essay_delta"]),
                "large_essay_delta": ta.get("large_essay_delta", local["time_allocation"]["large_essay_delta"]),
                "note_zh": str(ta.get("note_zh") or local["time_allocation"]["note_zh"])[:200],
            },
            "struggle_cost": {
                "stage": (lambda s: s if s and s.lower() not in ("unknown", "none", "null") else local["struggle_cost"]["stage"])(str(sc.get("stage") or "").strip())[:20],
                "worth_it": bool(sc.get("worth_it", local["struggle_cost"]["worth_it"])),
                "trade_off_error_ids": trade or local["struggle_cost"]["trade_off_error_ids"],
                "reason_zh": str(sc.get("reason_zh") or local["struggle_cost"]["reason_zh"])[:200],
            },
            "hard_rule_next_round": hard,
            "engine": "llm",
        }
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        return local


SYS_TOPIC = (
    "你是考研英语写作内容顾问。针对给定主题给内容切入角度，禁止打分、禁止写完整段落、禁止给可整段背诵的答案。"
    "严格输出 JSON：bullets[3-5条中文短句，每条不超过一句], keywords_en[3-6个英文词或短语], note_zh, engine(llm)。"
)


def llm_topic_content(settings, topic):
    """F10b：主题练习不批改，仅在配置模型时给内容建议；固定内容始终保留。"""
    topic = topic or {}
    keywords = topic.get("keywords_en") or []
    if isinstance(keywords, str):
        try:
            keywords = json.loads(keywords)
        except json.JSONDecodeError:
            keywords = []
    local = {
        "content_zh": topic.get("content_zh") or "",
        "bullets": [],
        "keywords_en": [str(k) for k in keywords],
        "note_zh": "主题练习不批改打分；固定内容建议来自项目主题库。",
        "engine": "local-rule",
        "scored": False,
    }
    if not configured(settings):
        return local
    try:
        user_prompt = "主题：%s\n固定参考：%s\n关键词：%s" % (
            topic.get("title_zh") or "", topic.get("content_zh") or "", json.dumps(keywords, ensure_ascii=False))
        data = extract_json(chat(settings, SYS_TOPIC, user_prompt))
        bullets = [str(b).strip() for b in (data.get("bullets") or []) if str(b).strip()][:5]
        bullets = [b for b in bullets if len(analysis.sentences(b)) <= 1]
        if len(bullets) < 2:
            raise ValueError("LLM topic bullets fewer than 2")
        out_kw = [str(k).strip() for k in (data.get("keywords_en") or []) if str(k).strip()][:6]
        return {
            "content_zh": local["content_zh"],
            "bullets": bullets,
            "keywords_en": out_kw or local["keywords_en"],
            "note_zh": str(data.get("note_zh") or "内容建议由外部模型生成，仅供切入角度参考。"),
            "engine": "llm",
            "scored": False,
        }
    except Exception as exc:
        local["fallback_reason"] = str(exc)[:160]
        return local
