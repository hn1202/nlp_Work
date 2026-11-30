#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写作构思工作台（Writing Planner）后端逻辑。

与评审体系（prompts/review.txt、llm.SYS_A/B/C、llm.llm_pipeline）完全隔离：
- 独立的 PLANNER_PROMPT_VER（不触碰评审 prompt 版本）
- 独立的 prompt 常量与生成函数
- 审题 / 方向 / 框架 / 逐句 / 体检 各有独立 schema、归一化与本地回退

本模块只负责「构思」类能力，不评分、不批改、不生成完整可背诵段落。
"""

import json
import re
from pathlib import Path

import llm

ROOT = Path(__file__).resolve().parent.parent  # 项目根目录
PLANNER_PROMPT_VER = "1.0.0"

TYPE_ZH = {
    "Postgrad1A_Letter": "书信",
    "Postgrad1A_Notice": "通知",
    "Postgrad1B_Cartoon": "图画作文",
    "Postgrad1B_Chart": "图表作文",
    "Postgrad1B_TextPrompt": "文字观点作文",
}

# --------------------------------------------------------------------------
# 审题（Batch 2）
# --------------------------------------------------------------------------

SYS_TOPIC_B = (
    "你是考研英语一大作文审题专家。基于给定真题 Directions 原文与中文主题摘要，做审题定位。\n"
    "只输出一个 JSON 对象，字段：task_type, visual_info_zh, core_message_zh, message_reason_zh, "
    "alternative_angles_zh, requirements_zh, deviation_traps, confidence, uncertainty_note_zh。\n"
    "task_type 只能是 Postgrad1B_Cartoon / Postgrad1B_Chart / Postgrad1B_TextPrompt 之一。\n"
    "visual_info_zh：画面/数据的关键可观察信息（看到了什么，不含解读）。\n"
    "core_message_zh：推荐核心主旨（这说明什么，≤1 句）。\n"
    "message_reason_zh：画面/数据为何支持该主旨（≤2 句）。\n"
    "alternative_angles_zh：其他合理立意（仅当确有合理差异，0-2 条）。\n"
    "requirements_zh：题目明确要求（描述/阐释/评论/论证等，1-3 条）。\n"
    "deviation_traps：2-3 条，每条含 direction（偏题方向）与 reason（为何偏题）。\n"
    "confidence：high / medium / low。\n"
    "uncertainty_note_zh：confidence 非 high 时必填的不确定性说明。\n"
    "规则：图画作文先提取画面主体/行为/对比/图注再推导主旨，不得把画面表层描述当主旨；"
    "图表作文围绕数据趋势/差异/分布推导，不得套用人物行为-道德品质逻辑；"
    "文字观点作文识别给定观点与态度要求。不得声称唯一正确，多立意时标注推荐与依据；"
    "低置信必须标 confidence 并说明。"
)

SYS_TOPIC_A = (
    "你是考研英语一小作文审题专家。基于给定真题 Directions 原文，做应用文审题定位。\n"
    "只输出一个 JSON 对象，字段：task_type, letter_type_zh, recipient_zh, purpose_zh, tone_zh, "
    "task_points, format_risks, omission_risks。\n"
    "task_type 只能是 Postgrad1A_Letter / Postgrad1A_Notice 之一。\n"
    "letter_type_zh：应用文类型（建议信/邀请信/感谢信/道歉信/推荐信/申请信/投诉信/请求信/辞职信/通知等）。\n"
    "recipient_zh：写作对象。purpose_zh：交际目的（≤1 句）。tone_zh：语气/正式程度。\n"
    "task_points：逐条拆 Directions 任务点，每项含 task_id(T1/T2/...)、source_text(Directions 对应原文或可定位片段)、"
    "requirement_level(required|recommended|optional)、content_goal_zh(需完成的交际内容)。\n"
    "requirement_level 规则：required 只能来自 Directions 原文明确要求；为完成交际目的而建议的标 recommended；"
    "可选扩展标 optional。绝不能把自行推断的补充内容标为 required；每个 required 必须能追溯到 Directions 原文。\n"
    "format_risks：格式风险（称呼/落款/署名 Li Ming 等）。omission_risks：遗漏风险。"
)


def _clean_str(v, limit=200):
    if not isinstance(v, str):
        return ""
    return v.strip()[:limit]


def _clean_list(v, limit=8):
    if not isinstance(v, list):
        return []
    return [x for x in v if isinstance(x, str) and x.strip()][:limit]


def repair_topic_b(raw, q):
    """把 LLM 大作文审题归一到合法 schema；失败时降级本地规则。"""
    if not isinstance(raw, dict):
        return local_topic_b(q)
    task_type = raw.get("task_type") if raw.get("task_type") in (
        "Postgrad1B_Cartoon", "Postgrad1B_Chart", "Postgrad1B_TextPrompt") else (q.get("task_type") or "Postgrad1B_Cartoon")
    traps = []
    for t in (raw.get("deviation_traps") or [])[:3]:
        if isinstance(t, dict) and t.get("direction"):
            traps.append({"direction": _clean_str(t.get("direction"), 60),
                          "reason": _clean_str(t.get("reason"), 120)})
    confidence = raw.get("confidence") if raw.get("confidence") in ("high", "medium", "low") else "medium"
    return {
        "task_type": task_type,
        "type_zh": TYPE_ZH.get(task_type, task_type),
        "visual_info_zh": _clean_str(raw.get("visual_info_zh"), 300),
        "core_message_zh": _clean_str(raw.get("core_message_zh"), 120),
        "message_reason_zh": _clean_str(raw.get("message_reason_zh"), 200),
        "alternative_angles_zh": _clean_list(raw.get("alternative_angles_zh"), 2),
        "requirements_zh": _clean_list(raw.get("requirements_zh"), 3),
        "deviation_traps": traps,
        "confidence": confidence,
        "uncertainty_note_zh": _clean_str(raw.get("uncertainty_note_zh"), 200),
    }


def repair_topic_a(raw, q):
    """把 LLM 小作文审题归一到合法 schema；失败时降级本地规则。"""
    if not isinstance(raw, dict):
        return local_topic_a(q)
    task_type = raw.get("task_type") if raw.get("task_type") in (
        "Postgrad1A_Letter", "Postgrad1A_Notice") else (q.get("task_type") or "Postgrad1A_Letter")
    points = []
    for i, t in enumerate((raw.get("task_points") or [])[:6], 1):
        if isinstance(t, dict) and t.get("content_goal_zh"):
            level = t.get("requirement_level") if t.get("requirement_level") in (
                "required", "recommended", "optional") else "recommended"
            points.append({
                "task_id": "T%d" % i,
                "source_text": _clean_str(t.get("source_text"), 120),
                "requirement_level": level,
                "content_goal_zh": _clean_str(t.get("content_goal_zh"), 120),
            })
    return {
        "task_type": task_type,
        "type_zh": TYPE_ZH.get(task_type, task_type),
        "letter_type_zh": _clean_str(raw.get("letter_type_zh"), 40),
        "recipient_zh": _clean_str(raw.get("recipient_zh"), 60),
        "purpose_zh": _clean_str(raw.get("purpose_zh"), 120),
        "tone_zh": _clean_str(raw.get("tone_zh"), 60),
        "task_points": points,
        "format_risks": _clean_list(raw.get("format_risks"), 4),
        "omission_risks": _clean_list(raw.get("omission_risks"), 4),
    }


def local_topic_b(q):
    """大作文审题本地规则回退（无法读图，仅基于主题摘要；置信度标 low）。"""
    task_type = q.get("task_type") or "Postgrad1B_Cartoon"
    topic_zh = q.get("topic_zh") or ""
    return {
        "task_type": task_type,
        "type_zh": TYPE_ZH.get(task_type, task_type),
        "visual_info_zh": "（本地规则未接入模型，无法读取图画/图表细节）题目主题摘要：" + topic_zh,
        "core_message_zh": topic_zh,
        "message_reason_zh": "该主旨由题目中文主题摘要归纳，未经画面/数据细节复核。",
        "alternative_angles_zh": [],
        "requirements_zh": ["简要描述图画/图表内容", "阐释寓意/趋势", "给出评论或建议"],
        "deviation_traps": [
            {"direction": "只描述不阐释", "reason": "缺少寓意指向，内容项不完整"},
            {"direction": "脱离题面泛泛议论", "reason": "与题目核心信息脱节"},
        ],
        "confidence": "low",
        "uncertainty_note_zh": "未配置模型，无法读取图画/图表细节；建议配置 DeepSeek 后点「重新分析」获取更准确的审题。",
    }


def local_topic_a(q):
    """小作文审题本地规则回退：从 Directions 原文提取任务点。"""
    task_type = q.get("task_type") or "Postgrad1A_Letter"
    prompt = q.get("prompt_text") or ""
    topic_zh = q.get("topic_zh") or ""
    letter = _infer_letter_type(topic_zh, prompt)
    points = []
    # 抽取 Directions 中编号任务点（1) / 2) / 3)... 或含 "write a" 的句子）
    for i, line in enumerate(prompt.splitlines(), 1):
        line = line.strip()
        if re.match(r"^\d\)", line) and len(line) > 4:
            points.append({"task_id": "T%d" % len(points) + "", "source_text": line[:120],
                           "requirement_level": "required", "content_goal_zh": line[:120]})
    # 补充通用信息点（信头目的/正文/落款）
    generic = [
        {"task_id": "T0", "source_text": "", "requirement_level": "required", "content_goal_zh": "表明写信/通知目的"},
        {"task_id": "T0", "source_text": "", "requirement_level": "required", "content_goal_zh": "以 Li Ming 署名"},
    ]
    for g in generic:
        points.append(g)
    # 重新编号
    seen, ordered = set(), []
    for p in points:
        key = p["content_goal_zh"]
        if key in seen:
            continue
        seen.add(key)
        ordered.append(p)
    for i, p in enumerate(ordered, 1):
        p["task_id"] = "T%d" % i
    return {
        "task_type": task_type,
        "type_zh": TYPE_ZH.get(task_type, task_type),
        "letter_type_zh": letter,
        "recipient_zh": _infer_recipient(prompt),
        "purpose_zh": topic_zh or "完成题目要求的应用文写作任务",
        "tone_zh": "正式、礼貌（书面语域）",
        "task_points": ordered[:6],
        "format_risks": ["缺少称呼或落款", "未使用 Li Ming 署名"] if task_type == "Postgrad1A_Letter"
        else ["通知缺少标题/署名", "缺少时间地点等关键信息"],
        "omission_risks": ["遗漏 Directions 明确要求的信息点"],
    }


def _infer_letter_type(topic_zh, prompt):
    text = (topic_zh + " " + prompt).lower()
    for kw, name in (("建议", "建议信"), ("邀请", "邀请信"), ("感谢", "感谢信"), ("道歉", "道歉信"),
                     ("推荐", "推荐信"), ("申请", "申请信"), ("投诉", "投诉信"), ("通知", "通知"),
                     ("辞职", "辞职信"), ("请求", "请求信"), ("quit", "辞职信"), ("invit", "邀请信"),
                     ("suggest", "建议信"), ("recommend", "推荐信"), ("apolog", "道歉信"), ("thanks", "感谢信"),
                     ("notice", "通知")):
        if kw in text:
            return name
    return "书信"


def _infer_recipient(prompt):
    m = re.search(r"(?:to|your)\s+([A-Za-z][\w\s]+?)(?:\.|\n)", prompt or "")
    if m:
        return m.group(1).strip()[:60]
    return "（见 Directions）"


def planner_topic(question, settings=None):
    """审题定位主入口：大作文 / 小作文分流。返回 (payload, engine)。"""
    section = question.get("section") or ("A" if str(question.get("task_type", "")).startswith("Postgrad1A") else "B")
    q = dict(question)
    q["prompt_text"] = question.get("prompt_text") or ""
    q["topic_zh"] = question.get("topic_zh") or ""
    q["topic_terms_en"] = question.get("topic_terms_en") or ""
    engine = "local-rule"
    if settings is not None and llm.configured(settings):
        try:
            if section == "B":
                user = "Directions：%s\n中文主题摘要：%s\n主题英文词：%s" % (
                    q["prompt_text"], q["topic_zh"] or "（无）", q["topic_terms_en"] or "（无）")
                raw = llm.extract_json(llm.chat(settings, SYS_TOPIC_B, user, timeout=90))
                return repair_topic_b(raw, q), "llm"
            else:
                user = "Directions：%s\n中文主题摘要：%s" % (q["prompt_text"], q["topic_zh"] or "（无）")
                raw = llm.extract_json(llm.chat(settings, SYS_TOPIC_A, user, timeout=90))
                return repair_topic_a(raw, q), "llm"
        except Exception:
            pass
    # 本地规则回退
    if section == "B":
        return local_topic_b(q), "local-rule"
    return local_topic_a(q), "local-rule"


# --------------------------------------------------------------------------
# 内容构思（Batch 3）：模式 A 自主构思（方向）+ 模式 B 框架参考（段落框架）
# --------------------------------------------------------------------------

SYS_DIRECTIONS_B = (
    "你是考研英语一大作文构思专家，论证质量对标英语一第五档、并向 IELTS 7.5 的论证深度与语言自然度延伸。\n"
    "基于给定真题与已确认主旨，提供多个真正差异化的思考方向。\n"
    "只输出 JSON：{\"directions\":[{\"direction_id\":\"D1\",\"title\":\"方向名\",\"core_idea_zh\":\"核心观点\","
    "\"relevance_reason_zh\":\"与主旨的关联\",\"logic_relation\":\"parallel|causal|progressive|contrast|other\","
    "\"paragraph_function\":\"analyze|explain|impact|example|suggestion|conclusion\","
    "\"logic_chain\":[{\"node_id\":\"N1\",\"content_zh\":\"分论点/论证节点\",\"detail_zh\":\"具体论证内容(解释为何+如何+机制/例证)\",\"keywords_en\":[\"英文关键概念\"]}],"
    "\"risk_note_zh\":\"适用边界/偏题风险\"}]}\n"
    "硬性要求：1) 3-5 个方向必须实质不同（并列/因果/递进/对比/不同维度），标明 logic_relation，禁止把因果链连续步骤当独立论点；"
    "2) 每个方向的 logic_chain 至少 3 个节点，覆盖「分论点→解释/原因机制→例证或应用场景→与中心论点的联系」；"
    "3) detail_zh 必须具体解释「能力如何提升、通过什么机制、怎样形成可写入文章的具体论证」，禁止只写「个人层面：提升能力」这类空泛标题；"
    "4) keywords_en 给出可转化为英文表达的关键概念（名词短语或搭配），不堆砌生僻词、不机械模板腔；"
    "5) 紧扣主旨、不跑题，内容控制在考研英语一篇幅内。"
)

SYS_DIRECTIONS_A = (
    "你是考研英语一小作文构思专家。围绕 Directions 任务点，提供不同的正文组织方案。\n"
    "只输出 JSON：{\"organizations\":[{\"direction_id\":\"D1\",\"title\":\"正文组织方案名\",\"purpose_zh\":\"该方案对应交际目的\","
    "\"task_refs\":[\"T1\"],\"content_plan\":[{\"node_id\":\"N1\",\"content_zh\":\"内容块\",\"detail_zh\":\"展开提示\",\"task_ref\":\"T1\",\"keywords_en\":[]}],"
    "\"risk_note_zh\":\"风险\"}]}\n"
    "硬性要求：1) 每个方案必须覆盖所有 required 任务点（task_ref 引用给定任务点 ID）；"
    "2) 每个 content_plan 节点的 detail_zh 写清该内容块要写什么、语气如何、与交际目的的关系；"
    "3) 按 Letter/Notice 等实际题型组织（首段目的→主体任务→尾段期待/礼貌），不套大作文论证体系；"
    "4) 不加入与交际目的无关的长篇议论。"
)

SYS_FRAMEWORK_B = (
    "你是考研英语一大作文框架设计专家，框架深度对标英语一第五档、并向 IELTS 7.5 延伸。\n"
    "基于给定真题、主旨与题型，生成段落级 B 框架。\n"
    "只输出 JSON：{\"paragraphs\":[{\"paragraph_id\":\"P1\",\"paragraph_name_zh\":\"第一段\",\"paragraph_function\":\"段落功能\","
    "\"core_idea_zh\":\"核心观点/交际任务\",\"logic_nodes\":[{\"node_id\":\"N1\",\"content_zh\":\"分论点/论证节点\","
    "\"detail_zh\":\"具体论证内容\",\"keywords_en\":[\"英文关键词\"]}],\"writing_notes\":[\"写作提醒\"],\"relation_zh\":\"与其他段落的逻辑关系\"}]}\n"
    "硬性要求：1) 主体段(第二段)的 logic_nodes 至少 3-4 个，覆盖「分论点→观点解释→原因或机制→例证或应用场景→与中心论点的联系」，"
    "每节点 detail_zh 具体解释「如何/为什么」，禁止只写抽象标题；"
    "2) 图画：图画信息→主旨→分析论证→总结/建议；图表：数据特征→解释趋势→意义/原因/预测；文字观点：观点改写→分析论证→总结；"
    "3) 主体段之间有明显区分度、逻辑不重复；结尾有升华而非空喊口号；"
    "4) keywords_en 是可写入英文的搭配/概念；内容可转化为考研英语一篇幅内的文章。"
)

SYS_FRAMEWORK_A = (
    "你是考研英语一小作文框架设计专家。基于给定真题与任务点，生成正文 B 框架。\n"
    "只输出 JSON：{\"paragraphs\":[{\"paragraph_id\":\"P1\",\"paragraph_name_zh\":\"第一段\",\"paragraph_function\":\"段落功能\","
    "\"core_idea_zh\":\"交际任务\",\"logic_nodes\":[{\"node_id\":\"N1\",\"content_zh\":\"信息节点\",\"detail_zh\":\"展开提示\",\"keywords_en\":[],\"task_refs\":[\"T1\"]}],"
    "\"writing_notes\":[],\"required_coverage\":[\"T1\"],\"relation_zh\":\"与其他段落的关系\"}]}\n"
    "硬性要求：1) 按 Letter/Notice 等实际题型组织，不硬套大作文三段论证；"
    "2) 每个 logic_node 的 detail_zh 写清该信息点具体内容、语气和表达风格；"
    "3) required_coverage 列出所有必写任务点 ID，每项交际任务都有对应内容；"
    "4) 结尾写清所需的行动要求或礼貌表达，不加入与交际目的无关的长篇议论。"
)


def _node(v):
    if not isinstance(v, dict):
        return None
    n = {"node_id": _clean_str(v.get("node_id"), 20) or ("N%d" % (0,)),
         "content_zh": _clean_str(v.get("content_zh"), 200)}
    if not n["content_zh"]:
        return None
    n["detail_zh"] = _clean_str(v.get("detail_zh"), 200)
    kw = v.get("keywords_en") or []
    n["keywords_en"] = [x for x in kw if isinstance(x, str) and x.strip()][:6]
    return n


def repair_directions_b(raw, topic, q):
    if not isinstance(raw, dict):
        return local_directions_b(q, topic)
    out = []
    for i, d in enumerate((raw.get("directions") or [])[:5], 1):
        if not isinstance(d, dict) or not d.get("title"):
            continue
        chain = [x for x in (_node(n) for n in (d.get("logic_chain") or [])) if x][:5]
        out.append({
            "direction_id": "D%d" % i, "title": _clean_str(d.get("title"), 60),
            "core_idea_zh": _clean_str(d.get("core_idea_zh"), 200),
            "relevance_reason_zh": _clean_str(d.get("relevance_reason_zh"), 200),
            "logic_relation": d.get("logic_relation") if d.get("logic_relation") in (
                "parallel", "causal", "progressive", "contrast", "other") else "parallel",
            "paragraph_function": _clean_str(d.get("paragraph_function"), 40),
            "logic_chain": chain, "risk_note_zh": _clean_str(d.get("risk_note_zh"), 200),
        })
    if not out:
        return local_directions_b(q, topic)
    return {"directions": out}


def repair_directions_a(raw, topic, q):
    if not isinstance(raw, dict):
        return local_directions_a(q, topic)
    out = []
    for i, d in enumerate((raw.get("organizations") or [])[:5], 1):
        if not isinstance(d, dict) or not d.get("title"):
            continue
        plan = [x for x in (_node(n) for n in (d.get("content_plan") or [])) if x][:6]
        out.append({
            "direction_id": "D%d" % i, "title": _clean_str(d.get("title"), 60),
            "purpose_zh": _clean_str(d.get("purpose_zh"), 200),
            "task_refs": [x for x in (d.get("task_refs") or []) if isinstance(x, str)][:8],
            "content_plan": plan, "risk_note_zh": _clean_str(d.get("risk_note_zh"), 200),
        })
    if not out:
        return local_directions_a(q, topic)
    return {"organizations": out}


def repair_framework(raw, q, topic):
    if not isinstance(raw, dict):
        return local_framework(q, topic)
    out = []
    for i, p in enumerate((raw.get("paragraphs") or [])[:4], 1):
        if not isinstance(p, dict) or not p.get("core_idea_zh"):
            continue
        nodes = []
        for j, n in enumerate(p.get("logic_nodes") or [], 1):
            x = _node(n)
            if x:
                x["node_id"] = "N%d" % j
                x["task_refs"] = [t for t in (n.get("task_refs") or []) if isinstance(t, str)][:6]
                nodes.append(x)
        out.append({
            "paragraph_id": "P%d" % i, "paragraph_name_zh": _clean_str(p.get("paragraph_name_zh"), 20) or ("第%d段" % i),
            "paragraph_function": _clean_str(p.get("paragraph_function"), 40),
            "core_idea_zh": _clean_str(p.get("core_idea_zh"), 200),
            "logic_nodes": nodes, "writing_notes": _clean_list(p.get("writing_notes"), 4),
            "required_coverage": [t for t in (p.get("required_coverage") or []) if isinstance(t, str)][:8],
            "relation_zh": _clean_str(p.get("relation_zh"), 200),
        })
    if not out:
        return local_framework(q, topic)
    return {"paragraphs": out}


def local_directions_b(q, topic):
    tzh = topic.get("core_message_zh") or q.get("topic_zh") or ""
    return {"directions": [
        {"direction_id": "D1", "title": "个人成长层面", "core_idea_zh": "从个体习惯、努力与自律切入论证「%s」" % tzh,
         "relevance_reason_zh": "把主旨落到具体个人行为，贴近题面", "logic_relation": "parallel",
         "paragraph_function": "analyze", "logic_chain": [
             {"node_id": "N1", "content_zh": "现象描述", "detail_zh": "点明主题相关的普遍现象", "keywords_en": ["phenomenon"]},
             {"node_id": "N2", "content_zh": "原因分析", "detail_zh": "从个人动机/环境解释", "keywords_en": ["motivation"]}],
         "risk_note_zh": "避免只讲大道理，落到具体行为"},
        {"direction_id": "D2", "title": "社会价值层面", "core_idea_zh": "从社会影响与共同价值论证「%s」" % tzh,
         "relevance_reason_zh": "由个人扩展到社会意义", "logic_relation": "progressive",
         "paragraph_function": "impact", "logic_chain": [
             {"node_id": "N1", "content_zh": "社会影响", "detail_zh": "说明该主旨对社会的作用", "keywords_en": ["society", "impact"]}],
         "risk_note_zh": "避免过度拔高、脱离题面"},
        {"direction_id": "D3", "title": "对比/辩证层面", "core_idea_zh": "从正反对比或条件限定论证「%s」" % tzh,
         "relevance_reason_zh": "增加论证深度与平衡", "logic_relation": "contrast",
         "paragraph_function": "analyze", "logic_chain": [
             {"node_id": "N1", "content_zh": "正面对比", "detail_zh": "正面坚持 vs 反面忽视的后果", "keywords_en": ["contrast"]}],
         "risk_note_zh": "保持主次，勿喧宾夺主"},
    ]}


def local_directions_a(q, topic):
    pts = topic.get("task_points") or []
    return {"organizations": [
        {"direction_id": "D1", "title": "按 Directions 顺序组织",
         "purpose_zh": topic.get("purpose_zh") or "完成交际任务",
         "task_refs": [p.get("task_id") for p in pts if p.get("requirement_level") == "required"],
         "content_plan": [{"node_id": "N%d" % (i + 1), "content_zh": p.get("content_goal_zh"),
                           "detail_zh": "按 Directions 原文展开", "keywords_en": [],
                           "task_ref": p.get("task_id")} for i, p in enumerate(pts)],
         "risk_note_zh": "逐点覆盖，避免遗漏"},
        {"direction_id": "D2", "title": "目的→主体→收尾组织",
         "purpose_zh": topic.get("purpose_zh") or "完成交际任务",
         "task_refs": [p.get("task_id") for p in pts if p.get("requirement_level") in ("required", "recommended")],
         "content_plan": [{"node_id": "N1", "content_zh": "表明目的", "detail_zh": "开头点明写信/通知目的", "keywords_en": [], "task_ref": ""},
                          {"node_id": "N2", "content_zh": "展开任务点", "detail_zh": "主体段逐条完成", "keywords_en": [], "task_ref": ""}],
         "risk_note_zh": "确保交际目的清晰"},
    ]}


def local_framework(q, topic):
    task_type = q.get("task_type") or ""
    if str(task_type).startswith("Postgrad1B"):
        # 大作文：三段式（描述→分析→总结），图表/文字观点调整
        if task_type == "Postgrad1B_Chart":
            p2fn = "解释趋势/现象"
        elif task_type == "Postgrad1B_TextPrompt":
            p2fn = "观点分析与论证"
        else:
            p2fn = "分析论证"
        return {"paragraphs": [
            {"paragraph_id": "P1", "paragraph_name_zh": "第一段", "paragraph_function": "描述",
             "core_idea_zh": "描述图画/图表/观点的关键信息",
             "logic_nodes": [{"node_id": "N1", "content_zh": "描述关键信息", "detail_zh": "主体/行为/对比/数据特征",
                             "keywords_en": ["depict", "describe"], "task_refs": []}],
             "writing_notes": ["描述要为主旨服务，细节不要多"], "required_coverage": [], "relation_zh": "引出主题"},
            {"paragraph_id": "P2", "paragraph_name_zh": "第二段", "paragraph_function": p2fn,
             "core_idea_zh": topic.get("core_message_zh") or "阐释主旨并展开论证",
             "logic_nodes": [{"node_id": "N1", "content_zh": "阐释主旨", "detail_zh": "解读寓意/趋势", "keywords_en": ["meaning"], "task_refs": []},
                             {"node_id": "N2", "content_zh": "展开论证", "detail_zh": "原因/影响/举例", "keywords_en": ["reason", "example"], "task_refs": []}],
             "writing_notes": ["论证紧扣主旨，不空泛"], "required_coverage": [], "relation_zh": "承接第一段，展开主题"},
            {"paragraph_id": "P3", "paragraph_name_zh": "第三段", "paragraph_function": "总结/建议",
             "core_idea_zh": "总结升华或提出建议",
             "logic_nodes": [{"node_id": "N1", "content_zh": "总结/建议", "detail_zh": "呼应主旨，给出态度或建议", "keywords_en": ["conclusion"], "task_refs": []}],
             "writing_notes": ["收束全文，不引入新论点"], "required_coverage": [], "relation_zh": "收束全文"},
        ]}
    # 小作文：首段目的 → 主体任务 → 尾段期望
    pts = topic.get("task_points") or []
    body_nodes = [{"node_id": "N%d" % (i + 1), "content_zh": p.get("content_goal_zh"),
                   "detail_zh": "按 Directions 展开", "keywords_en": [], "task_refs": [p.get("task_id")]}
                  for i, p in enumerate(pts)]
    return {"paragraphs": [
        {"paragraph_id": "P1", "paragraph_name_zh": "首段", "paragraph_function": "表明目的",
         "core_idea_zh": topic.get("purpose_zh") or "表明写信/通知目的",
         "logic_nodes": [{"node_id": "N1", "content_zh": "表明目的", "detail_zh": "开门见山说明来意", "keywords_en": [], "task_refs": []}],
         "writing_notes": ["格式：称呼 + 目的"], "required_coverage": [], "relation_zh": "引出正文"},
        {"paragraph_id": "P2", "paragraph_name_zh": "主体段", "paragraph_function": "展开任务点",
         "core_idea_zh": "逐条完成 Directions 任务点",
         "logic_nodes": body_nodes[:6],
         "writing_notes": ["覆盖全部必写点"], "required_coverage": [p.get("task_id") for p in pts if p.get("requirement_level") == "required"],
         "relation_zh": "承接目的，完成任务"},
        {"paragraph_id": "P3", "paragraph_name_zh": "尾段", "paragraph_function": "期待/礼貌收尾",
         "core_idea_zh": "表达期待或提供后续",
         "logic_nodes": [{"node_id": "N1", "content_zh": "期待/收尾", "detail_zh": "表达期待回复或感谢", "keywords_en": [], "task_refs": []}],
         "writing_notes": ["落款 Li Ming"], "required_coverage": [], "relation_zh": "礼貌收束"},
    ]}


def _call(section, sys_prompt, user, settings):
    raw = llm.extract_json(llm.chat(settings, sys_prompt, user, timeout=120))
    return raw


def planner_directions(question, topic, settings=None):
    q = dict(question)
    section = "A" if str(q.get("task_type", "")).startswith("Postgrad1A") else "B"
    if settings is not None and llm.configured(settings):
        try:
            if section == "B":
                user = "真题 Directions：%s\n中文主题摘要：%s\n已确认主旨：%s" % (
                    q.get("prompt_text") or "", q.get("topic_zh") or "", topic.get("core_message_zh") or "")
                return repair_directions_b(_call(section, SYS_DIRECTIONS_B, user, settings), topic, q), "llm"
            user = "真题 Directions：%s\n任务点：%s\n交际目的：%s" % (
                q.get("prompt_text") or "", json.dumps(topic.get("task_points") or [], ensure_ascii=False),
                topic.get("purpose_zh") or "")
            return repair_directions_a(_call(section, SYS_DIRECTIONS_A, user, settings), topic, q), "llm"
        except Exception:
            pass
    if section == "B":
        return local_directions_b(q, topic), "local-rule"
    return local_directions_a(q, topic), "local-rule"


def planner_framework(question, topic, settings=None):
    q = dict(question)
    section = "A" if str(q.get("task_type", "")).startswith("Postgrad1A") else "B"
    if settings is not None and llm.configured(settings):
        try:
            if section == "B":
                user = "真题 Directions：%s\n题型：%s\n主旨：%s\n主题摘要：%s" % (
                    q.get("prompt_text") or "", q.get("task_type") or "",
                    topic.get("core_message_zh") or "", q.get("topic_zh") or "")
                return repair_framework(_call(section, SYS_FRAMEWORK_B, user, settings), q, topic), "llm"
            user = "真题 Directions：%s\n任务点：%s\n交际目的：%s" % (
                q.get("prompt_text") or "", json.dumps(topic.get("task_points") or [], ensure_ascii=False),
                topic.get("purpose_zh") or "")
            return repair_framework(_call(section, SYS_FRAMEWORK_A, user, settings), q, topic), "llm"
        except Exception:
            pass
    return local_framework(q, topic), "local-rule"


# --------------------------------------------------------------------------
# C 逐句英文功能句（Batch 4）：按需生成，逐句映射 B 节点
# --------------------------------------------------------------------------

SYS_SENTENCES = (
    "你是考研英语一写作功能句专家。基于给定段落框架，逐句生成英文功能句。\n"
    "只输出 JSON：{\"sentences\":[{\"sentence_id\":\"S01\",\"function_label_zh\":\"功能标签\",\"function_type\":\"claim\","
    "\"english\":\"英文功能句\",\"meaning_zh\":\"中文释义\",\"logic_explanation_zh\":\"该句在本段的逻辑作用\","
    "\"maps_to_node_ids\":[\"N1\"],\"relation_to_previous\":\"none|explanation|example|cause|result|contrast|addition|conclusion\","
    "\"source_type\":\"library_matched|library_adapted|ai_generated\",\"source_refs\":[],\"replaceable_parts\":[]}]}\n"
    "逐句展示，不得输出完整段落或可直接背诵的整段范文；每句必须映射到给定段落的一个或多个逻辑节点（maps_to_node_ids）；"
    "每句说明「为什么在这里写这句话」（logic_explanation_zh）；英文自然、语法正确、搭配得当，不堆砌生僻词；"
    "来源标记用 library_matched（库匹配）/ library_adapted（库改写）/ ai_generated（AI 生成）；"
    "不能映射到节点的句子不得输出。"
)


def local_sentences(para):
    nodes = para.get("logic_nodes") or []
    out = []
    for i, n in enumerate(nodes[:6], 1):
        kw = (n.get("keywords_en") or ["aspect"])[0]
        out.append({
            "sentence_id": "S%02d" % i,
            "function_label_zh": "功能句",
            "function_type": "claim",
            "english": "One notable aspect is %s, which deserves close attention." % (kw or "this point"),
            "meaning_zh": (n.get("content_zh") or "")[:100],
            "logic_explanation_zh": "对应节点「%s」的展开句" % (n.get("content_zh") or "")[:40],
            "maps_to_node_ids": [n.get("node_id")] if n.get("node_id") else [],
            "relation_to_previous": "addition" if i > 1 else "none",
            "source_type": "ai_generated", "source_refs": [], "replaceable_parts": [kw or "this point"],
        })
    return {"paragraph_id": para.get("paragraph_id"), "sentences": out}


def repair_sentences(raw, para):
    if not isinstance(raw, dict):
        return local_sentences(para)
    out = []
    for i, s in enumerate((raw.get("sentences") or [])[:8], 1):
        if not isinstance(s, dict) or not s.get("english"):
            continue
        out.append({
            "sentence_id": "S%02d" % i,
            "function_label_zh": _clean_str(s.get("function_label_zh"), 30) or "功能句",
            "function_type": _clean_str(s.get("function_type"), 30),
            "english": _clean_str(s.get("english"), 400),
            "meaning_zh": _clean_str(s.get("meaning_zh"), 200),
            "logic_explanation_zh": _clean_str(s.get("logic_explanation_zh"), 200),
            "maps_to_node_ids": [x for x in (s.get("maps_to_node_ids") or []) if isinstance(x, str)][:6],
            "relation_to_previous": s.get("relation_to_previous") if s.get("relation_to_previous") in (
                "none", "explanation", "example", "cause", "result", "contrast", "addition", "conclusion") else "none",
            "source_type": s.get("source_type") if s.get("source_type") in (
                "library_matched", "library_adapted", "ai_generated") else "ai_generated",
            "source_refs": [x for x in (s.get("source_refs") or []) if isinstance(x, str)][:4],
            "replaceable_parts": [x for x in (s.get("replaceable_parts") or []) if isinstance(x, str)][:4],
        })
    if not out:
        return local_sentences(para)
    return {"paragraph_id": para.get("paragraph_id"), "sentences": out}


def planner_sentences(question, topic, paragraph, settings=None):
    q = dict(question)
    section = "A" if str(q.get("task_type", "")).startswith("Postgrad1A") else "B"
    if settings is not None and llm.configured(settings):
        try:
            user = "真题 Directions：%s\n题型：%s\n主旨/目的：%s\n段落框架：%s" % (
                q.get("prompt_text") or "", q.get("task_type") or "",
                topic.get("core_message_zh") or topic.get("purpose_zh") or "",
                json.dumps(paragraph, ensure_ascii=False))
            return repair_sentences(llm.extract_json(llm.chat(settings, SYS_SENTENCES, user, timeout=120)), paragraph), "llm"
        except Exception:
            pass
    return local_sentences(paragraph), "local-rule"


# --------------------------------------------------------------------------
# 提纲体检（Batch 5）：切题 / 覆盖 / 完整 / 逻辑 / 重复 / 段落分工 / 英文准备
# --------------------------------------------------------------------------

def planner_check(question, topic, outline, settings=None):
    """提纲体检（本地规则，确定性强、可离线）。返回 checks + summary_zh。"""
    q = dict(question)
    section = "A" if str(q.get("task_type", "")).startswith("Postgrad1A") else "B"
    paragraphs = outline.get("paragraphs") or []
    topic_core = (outline.get("topic_core") or "").strip() or (topic.get("core_message_zh") or "").strip()
    checks = []

    if not topic_core:
        checks.append({"item": "切题性", "status": "fail", "detail": "未确认核心主旨", "location": "全局"})
    else:
        checks.append({"item": "切题性", "status": "ok", "detail": "已确认主旨", "location": "全局"})

    if len(paragraphs) < 2:
        checks.append({"item": "内容完整性", "status": "fail", "detail": "段落数不足（%d 段），至少 2 段" % len(paragraphs), "location": "全局"})
    else:
        empty = [p.get("paragraph_id") for p in paragraphs if not (p.get("core_idea_zh") or "").strip()]
        if empty:
            checks.append({"item": "内容完整性", "status": "warn", "detail": "段落缺核心观点", "location": "、".join(empty)})
        else:
            checks.append({"item": "内容完整性", "status": "ok", "detail": "%d 段均有核心观点" % len(paragraphs), "location": "全局"})

    ideas = [(p.get("core_idea_zh") or "").strip() for p in paragraphs if (p.get("core_idea_zh") or "").strip()]
    dup = sorted({i for i in ideas if ideas.count(i) > 1})
    if dup:
        checks.append({"item": "内容重复", "status": "warn", "detail": "段落核心观点重复", "location": "段落"})
    else:
        checks.append({"item": "内容重复", "status": "ok", "detail": "段落分工未见明显重复", "location": "段落"})

    no_nodes = [p.get("paragraph_id") for p in paragraphs if not (p.get("logic_nodes") or [])]
    if no_nodes:
        checks.append({"item": "论证/信息组织", "status": "warn", "detail": "段落缺论证节点", "location": "、".join(no_nodes)})
    else:
        checks.append({"item": "论证/信息组织", "status": "ok", "detail": "各段均有论证节点", "location": "全局"})

    kw = sum(len(n.get("keywords_en") or []) for p in paragraphs for n in (p.get("logic_nodes") or []))
    checks.append({"item": "英文表达准备度", "status": "ok" if kw else "warn",
                   "detail": ("已准备 %d 个英文关键词" % kw) if kw else "未准备英文关键词，建议打开 C 参考", "location": "全局"})

    if section == "A":
        required = [t.get("content_goal_zh") for t in (topic.get("task_points") or []) if t.get("requirement_level") == "required"]
        if required:
            checks.append({"item": "Directions 覆盖", "status": "warn" if len(required) > len(paragraphs) else "ok",
                           "detail": "必写任务点 %d 个，正文 %d 段" % (len(required), len(paragraphs)), "location": "全局"})

    fails = [c for c in checks if c["status"] == "fail"]
    warns = [c for c in checks if c["status"] == "warn"]
    if fails:
        summary = "存在 %d 项问题需处理" % len(fails)
    elif warns:
        summary = "基本完成，%d 项可优化" % len(warns)
    else:
        summary = "提纲体检通过，可进入写作"
    return {"checks": checks, "summary_zh": summary}


# --------------------------------------------------------------------------
# 本地预生成数据读取（阶段2 Batch 3）
# --------------------------------------------------------------------------

def load_precomputed(question_id):
    """读取本地预生成数据 data/writing_planner/<question_id>.json；不存在返回 None。"""
    path = ROOT / "data" / "writing_planner" / (question_id + ".json")
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
