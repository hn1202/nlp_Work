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

import llm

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
