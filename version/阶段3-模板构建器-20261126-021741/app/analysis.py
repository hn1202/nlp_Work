#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地规则引擎：F1 简化审题、F3 三阶段、F8 亮点提取、F10a 句子点评。

设计目标：无外部 API 也能产出符合 §2 schema 与 §1 INV 的结构化结果；
配置 LLM 后由 llm.py 生成并交 validate.py 校验，失败自动回退到本引擎。
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUBRIC = json.loads((ROOT / "data" / "rubric.json").read_text(encoding="utf-8"))
TIER_ORDER = ["T1", "T2", "T3", "T4"]
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "was", "were",
    "be", "been", "this", "that", "these", "those", "it", "its", "we", "you", "they", "he", "she",
    "as", "at", "by", "from", "which", "who", "what", "how", "not", "but", "if", "than", "write",
    "essay", "answer", "sheet", "words", "about", "should", "would", "could", "will", "your", "our",
}


def word_count(text):
    return len(re.findall(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", text or ""))


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def section_of(task_type):
    return "A" if str(task_type or "").startswith("Postgrad1A") else "B"


def threshold_of(section):
    return 100 if section == "A" else 160


def tokens(text):
    return {w.lower() for w in re.findall(r"[A-Za-z]{4,}", text or "") if w.lower() not in STOPWORDS}


def find_copied_spans(prompt, essay):
    pwords = re.findall(r"[A-Za-z]+", prompt or "")
    ewords = re.findall(r"[A-Za-z]+", essay or "")
    joined = " ".join(w.lower() for w in ewords)
    spans = []
    for i in range(len(pwords) - 7):
        chunk = [w.lower() for w in pwords[i:i + 8]]
        if len(set(chunk) - STOPWORDS) < 5:
            continue
        phrase = " ".join(chunk)
        if phrase in joined and phrase not in spans:
            spans.append(phrase)
    return spans[:6]


# ---------- STAGE A ----------

def stage_a(essay, prompt, task_type, topic_terms="", topic_zh=""):
    """STAGE A 合规校验。

    相关性只按「题目主题词」判断，绝不用 Directions 里的 describe/picture 等通用指令词，
    否则像 2019 大作文这种切题但不用题干原词的文章会被误判为完全偏题。
    """
    section = section_of(task_type)
    wc = word_count(essay)
    e_tokens = tokens(essay)
    t_tokens = tokens(topic_terms)
    p_tokens = tokens(prompt)
    topic_overlap = len(t_tokens & e_tokens) / max(1, len(t_tokens)) if t_tokens else None
    prompt_overlap = len(p_tokens & e_tokens) / max(1, len(p_tokens))
    if t_tokens:
        # 有主题词时按主题词判定；零重合也只降为 partially_relevant，留给语义复核，不轻易 HALT。
        if topic_overlap >= 0.18:
            relevance = "relevant"
        elif topic_overlap >= 0.06:
            relevance = "partially_relevant"
        else:
            relevance = "partially_relevant"
    else:
        # 无主题词时不再用通用指令词判偏题，默认给通过，由模型语义复核。
        relevance = "relevant"
    copied = find_copied_spans(prompt, essay)
    copied_ratio = sum(word_count(s) for s in copied) / max(1, wc)
    below = wc < threshold_of(section)
    compliant = relevance != "off_topic" and not below and copied_ratio < 0.20
    issues = []
    if relevance == "partially_relevant" and topic_overlap is not None and topic_overlap < 0.18:
        issues.append("relevance=partially_relevant：主题词重合率 %.2f，建议语义复核（不再据此直接判偏题）" % topic_overlap)
    if below:
        issues.append("word_count %d < threshold %d" % (wc, threshold_of(section)))
    if copied:
        issues.append("copied_spans：检测到连续照搬题干片段 %d 处" % len(copied))
    return {
        "compliant": compliant,
        "relevance": relevance,
        "reason_zh": ("依据主题词重合率 %s、Directions 通用词重合率 %.2f、词数 %d、照搬占比 %.2f 判定；"
                      "相关性只按主题词判断，不因未复述题干指令词而判偏题。"
                      % ("%.2f" % topic_overlap if topic_overlap is not None else "无主题词", prompt_overlap, wc, copied_ratio)),
        "topic_overlap": topic_overlap,
        "topic_zh": topic_zh,
        "word_count": wc,
        "below_threshold": below,
        "copied_spans": copied,
        "task_type_guess": task_type or "Postgrad1B_Cartoon",
        "issues": issues,
    }


# ---------- STAGE B ----------

RULES = [
    (r"\bmore and more\b", "lexis", "basic_repetition", "an increasing number of", "表达重复，可替换为更自然的量化表达。", "T2", "T3", "suggestion"),
    (r"\btake measure\b", "lexis", "collocation", "take measures", "take measures 为固定搭配。", "T2", "T2", "error"),
    (r"\bvery good\b", "lexis", "collocation", "satisfactory", "very good 偏口语，可换更准确的形容词。", "T2", "T3", "suggestion"),
    (r"\ba lot of\b", "lexis", "word_class", "a great deal of / numerous", "a lot of 偏口语，按可数性替换。", "T2", "T3", "suggestion"),
    (r"\bI think\b", "lexis", "chinglish", "In my view", "书面表达宜用更正式的立场标记。", "T2", "T3", "suggestion"),
    (r"\bcan not\b", "grammar", "spelling", "cannot", "cannot 通常连写。", None, None, "error"),
    (r"\b(?:he|she|it)\s+(?:do|have|go)\b", "grammar", "subject_verb_agreement", "第三人称单数形式", "第三人称单数后动词需加 -s/-es。", None, None, "error"),
    (r"\b(\w+)\s+\1\b", "lexis", "basic_repetition", "删除重复词", "相邻重复词应删除其一。", None, None, "error"),
    (r"\bWith the development of society\b", "lexis", "chinglish", "In recent years", "开头套语，建议换成更具体的引入。", "T2", "T3", "suggestion"),
    (r"\bin my opinion\b", "syntax", "structure_monotony", "From my perspective", "立场表达重复，可替换以避免单调。", "T2", "T3", "suggestion"),
]

# 来自用户既往练习对话的纠错规则（F12b）：逐字 span 来自原文，reason 保持一句。
CONVERSATION_RULES = [
    (r"\bas time roll by\b", "grammar", "subject_verb_agreement", "as time rolls by", "time 为第三人称单数，需使用 rolls。", None, None, "error"),
    (r"\bwith time slips\b", "grammar", "with_complex_structure", "with time slipping", "with 复合结构中应使用现在分词 slipping。", None, None, "error"),
    (r"\bas time slipping\b", "grammar", "as_clause_structure", "as time slips", "as 引导从句需接谓语，不能直接接分词。", None, None, "error"),
    (r"\bjust as what\b", "grammar", "structure_mix", "just as + 从句 / just like + 名词", "just as 后不能直接接 what 从句。", None, None, "error"),
    (r"\bjust like (?:his|her|their) \w+ did\b", "grammar", "structure_mix", "just as ... did", "正式写作中 just as 后接从句更稳妥。", None, None, "suggestion"),
    (r"\binto the style of\b", "lexis", "collocation", "in ... style / a ...-style", "into the style of 搭配生硬，改用 in ... style。", "T2", "T3", "suggestion"),
    (r"\bwith time fleeting\b", "lexis", "register", "with time slipping away", "with time fleeting 可懂但偏生硬，建议更自然的表达。", "T3", "T3", "suggestion"),
]


def stage_b(essay):
    errors = []
    used_spans = set()
    for idx, (pattern, dim, etype, correction, reason, tb, ta, severity) in enumerate(RULES + CONVERSATION_RULES, 1):
        for m in re.finditer(pattern, essay or "", flags=re.I):
            span = m.group(0)
            if span in used_spans:
                continue
            used_spans.add(span)
            errors.append({
                "id": "E%03d" % (len(errors) + 1),
                "span": span,
                "paragraph_index": essay[:m.start()].count("\n\n") + 1,
                "sentence_index": len(sentences(essay[:m.start()])),
                "dimension": dim,
                "error_type": etype,
                "severity": severity,
                "correction": correction,
                "reason_zh": reason,
                "tier_before": tb,
                "tier_after": ta,
                "collocation_natural": (True if tb and ta and TIER_ORDER.index(ta) >= TIER_ORDER.index(tb) and ta != tb else (True if dim == "lexis" and etype in ("collocation", "register") else None)),
                "replace_verdict": ("replace" if dim == "lexis" else None),
                "attempted_complexity": False,
            })
            if len(errors) >= 14:
                break
        if len(errors) >= 14:
            break

    # 段落与衔接层面的建议（span 必须来自原文）
    sents = sentences(essay)
    if len(sents) >= 2 and not re.search(r"\b(however|therefore|moreover|furthermore|in addition|by contrast|thus)\b", essay, re.I):
        span = sents[1][:24]
        if span in essay:
            errors.append({
                "id": "E%03d" % (len(errors) + 1), "span": span, "paragraph_index": 2, "sentence_index": 2,
                "dimension": "cohesion", "error_type": "transition_missing", "severity": "suggestion",
                "correction": "在句首添加 However / Moreover / Therefore 等衔接词",
                "reason_zh": "句间缺少明确逻辑关系标记。", "tier_before": None, "tier_after": None,
                "collocation_natural": None, "replace_verdict": None, "attempted_complexity": None,
            })
    if essay.count("\n\n") + 1 < 3 and len(sents) >= 4:
        span = sents[-1][:24]
        if span in essay:
            errors.append({
                "id": "E%03d" % (len(errors) + 1), "span": span, "paragraph_index": 1, "sentence_index": len(sents),
                "dimension": "syntax", "error_type": "structure_monotony", "severity": "suggestion",
                "correction": "按描述—阐释—评论分为三段", "reason_zh": "全文段落过少，层次不够清晰。",
                "tier_before": None, "tier_after": None, "collocation_natural": None,
                "replace_verdict": None, "attempted_complexity": None,
            })

    # 保证 STAGE_C 至少有 2 个可用错误 ID（§3 F3C C4）
    while len(errors) < 2 and sents:
        span = sents[min(len(errors), len(sents) - 1)][:24]
        if not span or span in used_spans:
            break
        used_spans.add(span)
        errors.append({
            "id": "E%03d" % (len(errors) + 1), "span": span, "paragraph_index": 1, "sentence_index": len(errors) + 1,
            "dimension": "lexis", "error_type": "basic_repetition", "severity": "suggestion",
            "correction": "检查该句中的高频词并替换为更精准表达", "reason_zh": "该句表达可进一步精炼。",
            "tier_before": "T2", "tier_after": "T3", "collocation_natural": True,
            "replace_verdict": "replace", "attempted_complexity": None,
        })

    counts = {"grammar": 0, "lexis": 0, "syntax": 0, "cohesion": 0, "content": 0}
    for e in errors:
        if e["dimension"] in counts:
            counts[e["dimension"]] += 1
    return {
        "error_list": errors,
        "dimension_summary": counts,
        "attempted_complexity_count": sum(1 for e in errors if e.get("attempted_complexity")),
    }


# ---------- STAGE C ----------

def stage_c(essay, stage_a_out, stage_b_out, section):
    errors = stage_b_out["error_list"]
    wc = stage_a_out["word_count"]
    density = len(errors) / max(1.0, wc / 100.0)
    if stage_a_out["relevance"] == "partially_relevant":
        density += 1.5
    if density <= 0.8:
        band = 5
    elif density <= 2.0:
        band = 4
    elif density <= 4.0:
        band = 3
    elif density <= 7.0:
        band = 2
    else:
        band = 1
    rubric = RUBRIC["sections"][section]["bands"][str(band)]
    sents = sentences(essay)
    evidence = []
    supports = ["content", "grammar"]
    for i, s in enumerate(sents[:2]):
        if s in essay:
            evidence.append({"span": s, "supports": supports[i % len(supports)]})
    while len(evidence) < 2 and sents:
        s = sents[0]
        if s not in [e["span"] for e in evidence]:
            evidence.append({"span": s, "supports": "content"})
        else:
            break
    trace = [{
        "claim": "依据 STAGE_B 的 %d 条错误与词数 %d 判定档次。" % (len(errors), wc),
        "evidence_span": evidence[0]["span"] if evidence else (sents[0] if sents else essay[:40]),
        "rubric_ref": "grammar",
    }]
    upgrades = []
    for e in errors[:2]:
        upgrades.append({
            "target_error_id": e["id"],
            "action_zh": "针对「%s」：%s" % (e["span"], e["correction"]),
            "expected_effect": e["reason_zh"],
        })
    return {
        "band": band,
        "score_range": rubric["score_range"],
        "within_band": "high" if density <= 1.5 else ("low" if density >= 4.5 else "mid"),
        "rubric_quote": rubric["descriptor"],
        "evidence": evidence,
        "rationale_trace": trace,
        "upgrade_paths": upgrades,
        "cross_check": {"errors_used_only_from_stage_b": True},
    }


def run_pipeline(essay, prompt, task_type, topic_terms="", topic_zh=""):
    a = stage_a(essay, prompt, task_type, topic_terms, topic_zh)
    if not a["compliant"]:
        return {"compliant": False, "halted": True, "stages": {"A": a}, "engine": "local-rule"}
    b = stage_b(essay)
    c = stage_c(essay, a, b, section_of(task_type))
    return {"compliant": True, "halted": False, "stages": {"A": a, "B": b, "C": c}, "engine": "local-rule"}


# ---------- F8 亮点提取 ----------

FEATURE_PATTERNS = [
    (r"As is vividly depicted", "高级图画描述开头", "使用 as is depicted 被动结构，描述与评论分离。"),
    (r"It is (?:apparent|evident) that", "形式主语强调", "用形式主语引出判断，句式更正式。"),
    (r"Not only does[\s\S]{0,120}but it also", "not only 置首倒装", "递进 + 倒装，增强论证力度。"),
    (r"Only in this way can", "only 状语置首倒装", "结尾升华常用倒装，注意情态动词位置。"),
    (r"which in turn", "非限制性定语从句", "用 which 指代前句结果，形成因果链。"),
    (r"rather than", "对比论证搭配", "rather than 连接对立选项，表达精准。"),
    (r"Take [\s\S]{0,60} for example", "举例论证", "例证回扣论点，避免例子悬空。"),
    (r"\b(?:Undoubtedly|Evidently|Admittedly)\b", "副词开篇", "用评注性副词承接上下文。"),
    (r"attributed to", "因果地道搭配", "be attributed to 表示归因，搭配自然。"),
    (r"play an? (?:important|positive|vital) role", "地道动宾搭配", "role 与 play 搭配，描述作用。"),
    (r"pass (?:it )?down|come alive", "话题动词短语", "文化传承类话题的高频地道表达。"),
    (r"not only[\s\S]{0,80}but also", "递进结构", "并列递进增强层次。"),
    (r"With time slipping", "独立主格高级表达", "with + 宾语 + 现在分词，作伴随背景，来自既往练习对话。"),
    (r"As time slips away", "时间流逝地道表达", "as 引导时间状语从句，比 Time flies 更自然。"),
    (r"With the passage of time", "正式时间过渡", "with 复合结构，书面语常用。"),
    (r"just as [\s\S]{0,60} had done", "比较结构", "just as + 从句，动作回扣前文。"),
    (r"[\w-]+-style haircut", "复合形容词搭配", "名词 + -style 构成地道发型表达。"),
    (r"It is not too much to say that", "强调程度句式", "强调某因素不可或缺。"),
    (r"From what has been discussed above", "结论套语", "总结上文并引出结论。"),
    (r"Behind such phenomenon lies", "倒装寓意句", "地点状语置首倒装，点破深层看法。"),
    (r"The picture virtually drips with", "高级图画引入", "drip with 比喻，引入话题态度。"),
    (r"Exhibited in the cartoon is", "倒装图画描述", "过去分词置首倒装，描述更正式。"),
    (r"were it not for", "虚拟倒装", "省略 if 的虚拟条件，强调必要条件。"),
    (r"no better illustration than", "双重否定举例", "比 For example 更有说服力。"),
    (r"In a nutshell", "简洁结论标记", "收束全文，避免引入新论点。"),
    (r"As is vividly depicted in", "经典图画引入", "图画作文首段常用，描述与寓意衔接自然。"),
    (r"There is no denying that", "双重否定强调", "增强论点确定性，语域正式。"),
    (r"plays an (?:important|indispensable) role in", "重要性表达", "论述意义时的稳定搭配。"),
    (r"Only in this way can we", "倒装结论句", "only + 状语前置倒装，收束有力。"),
    (r"It is advisable that", "建议句型", "虚拟语气提出建议，比 should 更书面。"),
    (r"A good case in point is", "例证引导", "比 For example 更正式。"),
    (r"double-edged sword", "辩证表达", "同时呈现利弊，论证更平衡。"),
    (r"With the development of", "背景引入", "常见背景状语，注意避免与主题脱节。"),
]


def extract_features(essay):
    found = []
    for pattern, label, reason in FEATURE_PATTERNS:
        m = re.search(pattern, essay or "", re.I)
        if m:
            found.append({"span": m.group(0)[:120], "label": label, "reason_zh": reason})
    return found[:8]


# ---------- F10a 句子点评 ----------

def review_sentence(user_sentence, template, topic):
    issues = []
    text = (user_sentence or "").strip()
    if not text:
        return {"verdict": "rewrite", "issues": ["句子为空"], "suggestions_zh": "请补全句子后再提交。"}
    if "___" in text:
        issues.append("仍保留占位符 ___，需替换成实际内容")
    if not re.search(r"[.!?]$", text):
        issues.append("缺少句末标点")
    wc = word_count(text)
    if wc < 6:
        issues.append("句子过短（%d 词），建议至少 8 词以承载完整功能" % wc)
    if re.search(r"\b(\w+)\s+\1\b", text, re.I):
        issues.append("存在相邻重复词")
    if re.search(r"\bvery good|more and more|a lot of|I think\b", text, re.I):
        issues.append("含高频泛化表达，建议替换为更精准词汇")
    func = (template or {}).get("function_en", "")
    if func == "describe" and not re.search(r"\b(picture|cartoon|drawing|chart|depict|show)\b", text, re.I):
        issues.append("描述功能句缺少图画/图表类信号词")
    if func == "letter_close" and "Li Ming" not in text:
        issues.append("信件落款需使用 Li Ming")
    improved = None
    for pattern, dim, etype, correction, reason, tb, ta, severity in CONVERSATION_RULES:
        m = re.search(pattern, text, re.I)
        if m:
            issues.append(reason.rstrip("。"))
            if improved is None and "+" not in correction and "/" not in correction:
                improved = _apply_correction(text, m, correction)
    return {
        "verdict": "ok" if not issues else "rewrite",
        "issues": issues,
        "suggestions_zh": ("句子功能与话题匹配，可直接使用。" if not issues
                           else "建议：" + "；".join(issues[:3]) + "。话题提示：" + (topic or "通用")),
        "improved_en": improved,
        "engine": "local-rule",
    }


# ---------- F12b 表达纠错（独立句子，不绑定模板） ----------

EXPRESSION_OK_PATTERNS = [
    (r"With time slipping through our fingers", "with 复合结构正确，放句首加逗号"),
    (r"With time flying by|With time slipping away", "with 复合结构自然，适合作背景状语"),
    (r"As time rolls by|As time rolled by|As time has rolled by|As time slips away|As time slipped away", "as 后接完整从句，语法正确"),
    (r"just as (?:his|her|their) \w+ (?:had )?did", "just as 后接从句，比较结构正确"),
    (r"[\w-]+-style haircut|in [\w'-]+'s style", "发型表达地道，比 into the style of 自然"),
]


def _apply_correction(text, match, correction):
    """替换错误片段时保留原句首字母大小写。"""
    if match.group(0)[:1].isupper():
        correction = correction[:1].upper() + correction[1:]
    return text[:match.start()] + correction + text[match.end():]


def _join_zh(parts):
    return "；".join(str(p).rstrip("。！？!?；;") for p in parts if str(p).strip()) + "。"


def review_expression(text):
    """对既往练习对话中的典型表达做逐条纠错；不打分，不给完整段落。"""
    text = (text or "").strip()
    if not text:
        return {"verdict": "rewrite", "issues": ["句子为空"], "corrected": None,
                "suggestions_zh": "请粘贴需要检查的英文句子。", "engine": "local-rule"}
    issues, corrected = [], None
    for pattern, dim, etype, correction, reason, tb, ta, severity in CONVERSATION_RULES:
        m = re.search(pattern, text, re.I)
        if m:
            issues.append(reason.rstrip("。"))
            if corrected is None and "+" not in correction and "/" not in correction:
                corrected = _apply_correction(text, m, correction)
    if re.search(r"\bvery good|more and more|a lot of|I think\b", text, re.I):
        issues.append("含高频泛化表达，建议替换为更精准词汇")
    if len(text.split()) > 3 and not re.search(r"[.!?]$", text):
        issues.append("缺少句末标点")
    notes = [note for pattern, note in EXPRESSION_OK_PATTERNS if re.search(pattern, text, re.I)]
    if not issues:
        suggestions = "表达检查通过。结构说明：" + _join_zh(notes) if notes else "表达检查通过，可结合话题继续使用。"
    else:
        suggestions = "建议：" + _join_zh(issues[:4])
        if notes:
            suggestions += "结构说明：" + _join_zh(notes)
    return {
        "verdict": "ok" if not issues else "rewrite",
        "issues": issues,
        "corrected": corrected,
        "notes": notes,
        "suggestions_zh": suggestions,
        "engine": "local-rule",
    }
