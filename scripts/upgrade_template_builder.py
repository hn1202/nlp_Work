#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模版构建六题型三段候选扩充（幂等，schema 2.1→3.0）。

原则：旧 ID 保留；按“题型×段落”去重与补齐；PDF 原文/改编与项目原创分开；
所有数量、共享候选和策略覆盖由 scripts/validate_content.py 确定性复核。
"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "data" / "sentence_bank.json"
MONKEY = ("作文PDF-Monkey讲义", "pdf-monkey")
SMALL = ("作文PDF-27考研小作文模板", "pdf-27")
ONEPAGE = ("作文PDF-大作文一页纸", "pdf-big27")
BIG127 = ("作文PDF-1.27考研大作文模板", "pdf-big127")
ORIGINAL = ("project-original", "project-original")
POSITIONS = ("opening", "body", "closing")
VARIANT_SECTION = {"Letter": "A", "Notice": "A", "Minutes": "A", "Cartoon": "B", "Chart": "B", "Text": "B"}


def content_key(text):
    s = re.sub(r"___+|\{[^}]*\}|【[^】]*】|\[[^\]]*\]", "___", text or "")
    return re.sub(r"[^a-z0-9_]+", " ", s.lower()).strip()


def slot_meta(text):
    return [{"key": "slot_%d" % (i + 1), "required": True} for i in range((text or "").count("___"))]


def c(function, strategy, template, guide, scene, source, locator, difficulty="core", share=False, origin=None):
    return {
        "function_zh": function, "strategy": strategy, "template": template,
        "fill_guide_zh": guide, "scene_zh": scene, "source": source[0], "source_id": source[1],
        "source_locator": locator, "difficulty": difficulty, "share": share,
        "origin": origin or ("original" if source == ORIGINAL else "adapted"),
    }


# 每个单元格按偏好顺序补齐；share=True 时复用同一 ID 并扩展 variants。
P = {}


def series(section, variant, position, items):
    P[(section, variant, position)] = items


series("A", "Letter", "opening", [
    c("直接说明写信目的", "direct_purpose", "I am writing this letter to ___ .", "槽位填主要目的动词短语，如提出建议、介绍信息或发出邀请。", "各类书信首段", MONKEY, "PDF p.2 · 三分归元法首段"),
    c("回复信背景提要", "reply_background", "Thanks for your email. I'm so pleased/glad/excited/sorry/disappointed to hear that ___ .", "按来信性质选择情绪词，槽位填来信内容。", "回复信/答复信", SMALL, "PDF p.6 · 被动写信背景提要"),
    c("公务信函自我介绍", "self_introduction", "As a student in the ___ Department, I am writing to ___ .", "依次填院系身份与写信目的；收信人不认识你时使用。", "公务信函/自荐/求职", SMALL, "PDF p.11 · 公务信函自我介绍"),
    c("礼节问候加目的", "greeting_purpose", "I hope this email finds you well. I am writing to ___ .", "槽位填核心目的；题干信息较少时可用通用问候。", "通用书信/回复信", SMALL, "PDF p.6 · 通用寒暄"),
    c("感谢分享加目的", "thanks_purpose", "Thank you for sharing ___ with me. I am writing to ___ .", "第一个槽位填对方分享的内容，第二个填本文目的。", "回复分享/询问类来信", SMALL, "PDF p.6、p.9 · 分享与来信意图"),
    c("正式目的句", "formal_purpose", "The purpose of this letter is to ___ .", "槽位填动词短语，适用于较正式的通知、邀请或建议。", "正式书信", SMALL, "PDF p.10 · 正式开头"),
])
series("A", "Letter", "body", [
    c("三点整体架构", "three_points", "Regarding ___ , there are several points I would like to mention. First of all, ___ . What's more, ___ . In addition, ___ .", "依次填话题和三个论点，论点按是什么/为什么/怎么办组织。", "通用书信主体", MONKEY, "PDF p.3 · 主体段整体架构"),
    c("推荐理由与收益", "recommendation", "I would highly recommend ___ for its/her/his exceptional ___ and remarkable ___ . It will enable you to ___ .", "依次填推荐对象、两个特点和具体收益。", "推荐书籍/地点/活动", SMALL, "PDF p.16-17 · 推荐理由"),
    c("提出需求与建议", "need_suggestion", "We are badly in need of ___ , which can help us ___ . In addition, ___ .", "依次填所需事物、帮助和补充建议。", "建议/投诉/求助", SMALL, "PDF p.19-20 · 通用建议"),
    c("活动信息与目的", "activity_details", "The ___ will be held in ___ at ___ on ___. It is designed to ___ .", "依次填活动、地点、时间、日期和活动目的。", "邀请信/活动介绍", SMALL, "PDF p.13 · 活动基本信息"),
    c("逐项回答问题", "answer_questions", "As for the questions you raised, here are my answers. First, ___ . Second, ___ .", "两个槽位分别填对两个问题的具体回答，可按需增加第三点。", "答复信/咨询回复", SMALL, "PDF p.12 · 过渡句"),
    c("感谢帮助与结果", "gratitude_result", "Thank you for ___ . Without your ___, I would not have ___ .", "依次填对方帮助、具体支持及其带来的结果。", "感谢信/道歉后的弥补", SMALL, "PDF p.18-19 · 感谢和道歉"),
])
series("A", "Letter", "closing", [
    c("重视事项并期待回复", "consideration_reply", "I would appreciate it if you could take my ___ into serious consideration. And I would be much obliged to you for an early and positive reply.", "槽位填 complaint/application/recommendation/invitation 等名词。", "建议/推荐/申请", MONKEY, "PDF p.2-3 · 期待回信"),
    c("简洁期待后续沟通", "brief_reply", "I am looking forward to hearing from you soon. Please let me know if ___ .", "槽位填希望对方进一步确认或补充的事项。", "通用书信", SMALL, "PDF p.28 · 期待回信", origin="adapted"),
    c("感谢对方考虑", "gratitude_consideration", "I would like to express my gratitude for your kind consideration of my ___ .", "槽位填 suggestion/application 等名词。", "建议/申请结尾", SMALL, "PDF p.27 · 表示情感"),
    c("致歉并说明补救", "apology_action", "Please accept my sincere apology for ___ . I will ___ to address the matter.", "依次填造成的问题和具体补救动作。", "道歉信/解释信", SMALL, "PDF p.27、p.19 · 致歉与补救"),
    c("期待接受邀请", "accept_invitation", "We would appreciate it very much if you could accept our invitation to ___ .", "槽位填具体活动或行程。", "邀请信", SMALL, "PDF p.27 · 接受邀请"),
    c("提供进一步联系", "further_contact", "For more information about ___, please do not hesitate to contact me at ___ .", "依次填活动或事项、邮箱或其他联系方式。", "信息介绍/活动邀请", SMALL, "PDF p.27 · 联系信息"),
])
series("A", "Notice", "opening", [
    c("愉快宣布活动", "announce_pleasure", "It is a pleasure to inform everyone that ___ will be held in ___ .", "依次填活动名称和举办地点。", "校园活动通知", SMALL, "PDF p.29 · 通知概况"),
    c("正式发布公告", "formal_announcement", "We are pleased to announce that ___ will be held in ___ .", "依次填活动名称和举办地点。", "比赛/会议/展览通知", SMALL, "PDF p.29 · 通知概况"),
    c("召集目标读者", "audience_attention", "Attention all students interested in ___ ! This notice provides details about ___ .", "依次填兴趣主题和通知事项。", "招募/活动通知", SMALL, "PDF p.29 · 目标读者"),
    c("背景目的加活动", "background_activity", "To enrich ___ and improve ___, our ___ will host ___ .", "依次填校园生活、交流能力、主办单位和活动。", "社团/校园活动", SMALL, "PDF p.29 · 活动背景"),
    c("直接说明通知目的", "notice_purpose", "This notice is intended to introduce the details of ___ .", "槽位填比赛、活动或安排。", "事项说明类通知", SMALL, "PDF p.29 · 通知目的"),
    c("相关事项如下", "details_follow", "The relevant matters concerning ___ are hereby notified as follows.", "槽位填通知主题，后文接时间、地点和要求。", "正式事项通知", SMALL, "PDF p.29 · 通知目的"),
])
series("A", "Notice", "body", [
    c("时间地点与目的", "event_basics", "The ___ will be held in ___ at ___ on ___. It is designed to ___ .", "依次填活动、地点、时间、日期和目的。", "活动基本信息", SMALL, "PDF p.13 · 活动基本信息"),
    c("主题与参与收益", "theme_benefit", "The purpose of the ___ is to discuss ___ . Participants will have the opportunity to ___ .", "依次填活动、讨论主题和参与者收益。", "活动主题目的", SMALL, "PDF p.13-16 · 主题与收获"),
    c("参与范围与规模", "participants_scope", "Students of ___ are eligible to participate in ___ . The event is expected to attract ___ .", "依次填适用人群、活动和预期参与者。", "招募/比赛通知", SMALL, "PDF p.14 · 参与范围"),
    c("活动流程", "event_process", "The event will commence with ___ , followed by ___ . It will conclude with ___ .", "依次填开场、中间环节和结束环节。", "会议/比赛/活动流程", SMALL, "PDF p.14-15 · 流程环节"),
    c("参与要求与秩序", "requirements_order", "Participants should ___ and ___ . Please observe ___ during the event.", "依次填两项要求和现场规则。", "活动要求/注意事项", SMALL, "PDF p.18、p.31 · 要求与秩序"),
    c("收获与奖励", "rewards_benefits", "Participants will have the opportunity to ___ and ___ . In addition, ___ .", "依次填两项收获和奖励或附加机会。", "活动收获/奖项", SMALL, "PDF p.15-16 · 奖品收获"),
])
series("A", "Notice", "closing", [
    c("邮箱报名", "email_registration", "If you are interested in ___ , please email ___ to sign up. We look forward to ___ .", "依次填活动、报名邮箱和期待的参与行动。", "活动报名", SMALL, "PDF p.31 · 发出邀请与报名"),
    c("扫码报名", "qr_registration", "Please scan ___ to register for ___ . We look forward to ___ .", "依次填二维码位置、活动和参与行动；无二维码时改用其他候选。", "线上/线下活动报名", SMALL, "PDF p.31 · 扫码报名"),
    c("欢迎加入与咨询", "welcome_contact", "You are welcome to join us for ___ . Please contact ___ if ___ .", "依次填活动、联系人和需要咨询的情形。", "社团/志愿活动", SMALL, "PDF p.31 · 欢迎加入"),
    c("兴趣号召与申请", "interest_application", "If you are passionate about ___ , this is an ideal opportunity for you. To apply, please ___ .", "依次填兴趣主题和申请方式。", "招募/志愿者通知", SMALL, "PDF p.31 · 兴趣号召"),
    c("截止时间与配合", "deadline_cooperation", "Please complete your registration by ___ and observe ___ . Your cooperation will help ensure ___ .", "依次填截止日期、参与规则和预期效果。", "有截止要求的通知", SMALL, "PDF p.31 · 参与要求", origin="adapted"),
    c("期待参与与收获", "participation_benefit", "We look forward to your active participation in ___ and believe it will bring you ___ .", "依次填活动和参与者将获得的体验。", "通用活动结尾", SMALL, "PDF p.31 · 期待参与"),
])
series("A", "Minutes", "opening", [
    c("欢迎与主题导入", "welcome_introduction", "The meeting commenced with a warm welcome from ___ , followed by an introduction to ___ .", "依次填主持人和会议主题。", "会议纪要开场", SMALL, "PDF p.32 · 导入介绍"),
    c("代表致辞与概览", "representative_overview", "The ___ delivered welcoming remarks and provided a brief overview of ___ .", "依次填发言人身份和会议主题的意义。", "正式会议纪要", SMALL, "PDF p.32 · 欢迎与概览"),
    c("回顾既往活动", "review_purpose", "The meeting aimed to review ___ . Many ___ participated in the discussion.", "依次填回顾对象和参会人员。", "活动复盘纪要", SMALL, "PDF p.32-33 · 会议目的"),
    c("制定后续计划", "planning_purpose", "The meeting aimed to make a plan for ___ . Participants focused on ___ .", "依次填计划事项和讨论重点。", "活动规划纪要", SMALL, "PDF p.32-33 · 会议目的"),
    c("讨论问题与方案", "problem_solutions", "The meeting aimed to discuss ___ and find suitable solutions for ___ .", "依次填问题现象和需要解决的具体问题。", "问题研讨纪要", SMALL, "PDF p.32 · 会议目的"),
    c("专题报告开场", "presentation_overview", "A detailed presentation was delivered by ___ , highlighting ___ and ___ .", "依次填发言人和报告的两个重点。", "报告型会议纪要", SMALL, "PDF p.33 · 详细发言"),
])
series("A", "Minutes", "body", [
    c("主持观点与讨论", "chair_opinion", "The chair expressed the opinion that ___ . Participants then discussed ___ .", "依次填主持观点和与会者讨论内容。", "发言与讨论", SMALL, "PDF p.33 · 大佬发言"),
    c("多数赞成", "majority_support", "The majority of attendees were in favour of ___ . They agreed that ___ .", "依次填获支持的提案和一致意见。", "表决/共识", SMALL, "PDF p.33 · 与会者赞同"),
    c("互动讨论挑战", "interactive_challenges", "Participants engaged in an interactive discussion to address ___ . The main concerns included ___ and ___ .", "依次填主要挑战和两个关注点。", "问题讨论", SMALL, "PDF p.33 · 互动讨论"),
    c("形成具体决定", "concrete_decision", "As a concrete measure, the meeting decided that ___ . It was also agreed that ___ .", "依次填主要决定和补充决议。", "会议决议", SMALL, "PDF p.33 · 最终决定"),
    c("行动项与负责人", "action_items", "The meeting assigned ___ to ___ . The task is expected to be completed by ___ .", "依次填任务、负责人和截止时间。", "行动项纪要", SMALL, "PDF p.33 · 会议决定", origin="adapted"),
    c("总结成果与致谢", "outcomes_thanks", "The meeting concluded with a vote of thanks to ___ for ___ . The main outcomes were summarized as follows: ___ .", "依次填感谢对象、原因和主要成果。", "会议总结", SMALL, "PDF p.33 · 总结与致谢", origin="adapted"),
])
series("A", "Minutes", "closing", [
    c("通知下次会议", "next_meeting_notice", "The date and location of the next meeting will be announced via ___ to ___ .", "依次填通知渠道和接收人；一次性会议不用此候选。", "周期性会议", SMALL, "PDF p.34 · 下次会议"),
    c("行动截止与复查", "followup_review", "All participants are expected to complete ___ by ___ . Progress will be reviewed at ___ .", "依次填行动项、截止时间和复查场合。", "行动项跟进", SMALL, "PDF p.34 · 后续安排", origin="adapted"),
    c("负责人核查", "responsibility_check", "The assigned coordinators will check whether ___ has been completed and report ___ to ___ .", "依次填待核查事项、进展结果和接收人。", "责任落实", ORIGINAL, "agent-curated · Minutes responsibility follow-up"),
    c("收集后续反馈", "feedback_collection", "Participants are invited to submit feedback on ___ to ___ by ___ .", "依次填反馈主题、接收人和截止时间。", "会议反馈", ORIGINAL, "agent-curated · Minutes feedback"),
    c("确认事项后休会", "adjournment_summary", "The meeting was adjourned after confirming ___ and ___ .", "依次填最终决议和后续安排。", "会议结束", SMALL, "PDF p.33-34 · 结束与后续", origin="adapted"),
    c("下次例会安排", "next_regular_schedule", "The next regular meeting is scheduled for ___ at ___ , subject to confirmation via ___ .", "依次填日期、地点和确认渠道。", "周期性例会", SMALL, "PDF p.34 · 下次会议", origin="adapted"),
])
series("B", "Cartoon", "opening", [
    c("生动描述图画", "vivid_description", "As is vividly/ironically depicted in the cartoon, ___ .", "槽位填谁在做什麼；双图可加 while 对照，突出主旨动作。", "单图/双图描述", MONKEY, "PDF p.7-9 · 图画描述"),
    c("简洁画面与寓意", "scene_meaning", "Though deceptively simple, this scene conveys a meaningful message: ___ . It serves as a compelling testament to the significance of ___ .", "依次填图画描述和主题词，注意主题不可拔高。", "图画总起+寓意", ONEPAGE, "PDF p.3-4 + playbook.big_essay.skeleton"),
    c("鲜明对比", "sharp_contrast", "The cartoon presents a sharp contrast between ___ and ___ .", "依次填图中两个对照对象或行为。", "双图对比/人物对照", ORIGINAL, "expression_notes.G-B-PIC · contrast"),
    c("中心人物与特征", "central_figure", "At the center of the picture stands ___ , whose ___ immediately catches our eye.", "依次填主体和关键特征，whose 后接完整描述。", "人物主导型图画", ORIGINAL, "expression_notes.G-B-PIC · central figure"),
    c("画面与标题", "caption_description", "The cartoon depicts ___ , while the caption below reads, '___'.", "依次填主要动作和标题文字；无标题时不用此候选。", "含标题图画", ORIGINAL, "agent-curated · cartoon caption"),
    c("简图折射主旨", "simple_symbol", "Simple as the drawing is, it draws attention to ___ through ___ .", "依次填主题和图中的关键细节。", "寓意型图画", ORIGINAL, "expression_notes.G-B-PIC · simple as"),
])
series("B", "Cartoon", "body", [
    c("引出重要性论述", "introduce_significance", "To examine the significance of ___ , certain factors should be specifically pointed out here. First and foremost, it is widely acknowledged that ___ .", "依次填主题词和首个公认观点。", "重要性分析", MONKEY, "PDF p.8-9 · 引出论述"),
    c("个人层面论证", "personal_effect", "___ has attracted attention, not least because of its far-reaching implications. At the individual level, it is reflected in the way people ___ , ultimately contributing to ___ .", "依次填主题、具体行为和个人成果。", "个人成长类", ONEPAGE, "PDF p.4-5 + playbook.big_essay.skeleton", share=True),
    c("社会层面论证", "social_effect", "Since ___ exerts considerable influence on our shared community, its impact can extend to ___ . This influence can be seen in ___ and ___ .", "依次填主题、受影响对象和两种具体表现。", "社会发展类", MONKEY, "PDF p.8-9 · 社会层面", origin="adapted"),
    c("缺失后果论证", "negative_consequence", "Without ___, individuals may ___ , while communities may ___ . Such consequences would gradually undermine ___ .", "依次填主题、个人后果、社会后果和受损方面。", "反面论证", MONKEY, "PDF p.9 · 反面论证", origin="adapted"),
    c("生活举例论证", "example_argument", "For instance, ___ , which helps ___ . This example shows that ___ .", "依次填生活化例子、直接结果和说明的道理。", "举例论证", BIG127, "playbook.big_essay.sentence_plans.plan1_example"),
    c("群众观点与结果", "majority_argument", "The majority of people believe that ___ will provide ___ , which may enable them to ___ . This belief is reasonable because ___ .", "依次填主题、机会、长期收益和理由。", "群众观点论证", BIG127, "playbook.big_essay.sentence_plans.plan2_object_relative"),
    c("从句强调作用", "clause_argument", "There is no doubt that ___ plays a crucial role in ___ . Moreover, ___ .", "依次填主题、作用领域和补充论据。", "从句论证", BIG127, "playbook.big_essay.sentence_plans.plan3_clause"),
    c("倒装双重收益", "inversion_argument", "Not only does ___ improve ___ , but it also enables people to ___ .", "依次填单数主题、直接改善和间接收益；复数主题改用 do。", "倒装论证", BIG127, "playbook.big_essay.sentence_plans.plan4_inversion", difficulty="advanced"),
    c("对比论证", "contrast_argument", "Compared with ___ , ___ can ___ , leading to ___ .", "依次填对照对象、主要对象、直接作用和长期影响。", "对比论证", BIG127, "playbook.big_essay.sentence_plans.plan6_contrast"),
    c("比喻论证", "metaphor_argument", "___ is the foundation upon which we build ___ . It enables us to ___ .", "依次填主题、目标领域和具体作用；比喻必须贴合题意。", "比喻论证", BIG127, "playbook.big_essay.sentence_plans.plan7_metaphor", difficulty="advanced"),
])
series("B", "Cartoon", "closing", [
    c("总结共同认识", "rational_conclusion", "In conclusion, a rational consensus has emerged that both individuals and communities benefit when ___ guides action. Promoting this principle is therefore essential for ___ .", "依次填主题词和受益领域。", "总结全文", ONEPAGE, "PDF p.4-5 + playbook.big_essay.skeleton", share=True, origin="adapted"),
    c("政府与学校措施", "institutional_actions", "In brief, ___ is of true significance and relevant measures must be taken promptly. Governments should ___ , and educational institutions should ___ .", "依次填主题、政府措施和学校措施；措施必须与题目匹配。", "建议措施", MONKEY, "PDF p.9 · 建议措施", origin="adapted"),
    c("必要性总结", "necessity_conclusion", "The discussion leads us to the realization that ___ is not an option, but a necessity for ___ .", "依次填主题和需要它的领域。", "意义总结", BIG127, "playbook.big_essay.paragraph_frame.third_formulas_zh"),
    c("重视与双方行动", "importance_actions", "The importance of ___ cannot be overstated. Individuals should ___ , while institutions should ___ .", "依次填主题、个人行动和机构行动。", "个人与机构措施", BIG127, "playbook.big_essay.paragraph_frame.third_formulas_zh"),
    c("牢记意义并行动", "remember_action", "We should bear in mind that ___ is of great importance to ___ . Concrete action should be taken to ___ .", "依次填主题、受益领域和行动方向。", "总结+行动", BIG127, "playbook.big_essay.paragraph_frame.third_formulas_zh"),
    c("行动与未来收益", "action_future", "The more rapidly we act to promote ___ , the more effectively ___ will benefit from these efforts.", "依次填主题和受益对象，避免空泛宏大主题。", "展望升华", MONKEY, "PDF p.9 · 行动与收益", origin="adapted"),
])
series("B", "Chart", "opening", [
    c("通用动态数据", "general_dynamic", "As is illustrated in the statistics, the number/percentage of ___ increased/decreased from ___ to ___ between ___ and ___ .", "依次填描述对象、起止数值和起止年份，按实际选择 number/percentage 与趋势词。", "动态图表", MONKEY, "PDF p.12-14 · 图表描述"),
    c("单方向变化", "single_trend", "The line chart above illustrates the changes in ___ from ___ to ___ , during which it rose/fell steadily from ___ to ___ .", "依次填主题、起止年份和起止数值。", "动态·单方向", BIG127, "playbook.big_essay.chart_desc.dynamic_single"),
    c("多方向变化", "multiple_trends", "The bar chart above illustrates divergent trends in ___ from ___ to ___ , with ___ rising while ___ fell.", "依次填总主题、年份区间、上升项和下降项。", "动态·多方向", BIG127, "playbook.big_essay.chart_desc.dynamic_multiple"),
    c("静态占比", "static_distribution", "The chart presents the distribution of ___ in ___ , with ___ accounting for the largest share at ___ .", "依次填主题、年份、最大项和比例。", "静态图/占比", BIG127, "playbook.big_essay.chart_desc.static"),
    c("双图表信息", "double_charts", "The chart on the left illustrates ___ , while the chart on the right presents ___ . Together, they show ___ .", "依次填左图、右图和共同主题。", "双图表", BIG127, "playbook.big_essay.chart_desc.double_charts"),
    c("总体变化与重点", "overall_highlight", "The figures in the ___ chart reveal notable changes/differences concerning ___ . In particular, ___ .", "依次填图表类型、主题和最值得关注的数据。", "图表总体概括", ONEPAGE, "PDF p.4 · 图表总起"),
])
series("B", "Chart", "body", [
    c("环境变化与结果", "conditions_cause", "Several factors contribute to this tendency. To begin with, changes in ___ have made ___ possible. As a result, ___ .", "依次填环境变化、可行条件和直接结果。", "经济/社会条件分析", MONKEY, "PDF p.13 · 成因分析", origin="adapted"),
    c("偏好变化原因", "preferences_cause", "The phenomenon can also be attributed to the diversity/shift of ___ . People increasingly prefer ___ because ___ .", "依次填偏好或价值观、具体选择和原因。", "人群偏好分析", MONKEY, "PDF p.13 · 偏好与价值观"),
    c("传播加速趋势", "media_cause", "Social media platforms facilitate the flow of ___ , thus accelerating ___ . This influence is particularly evident in ___ .", "依次填传播内容、被加速的变化和具体表现。", "社交媒体影响", MONKEY, "PDF p.13 · 传播影响"),
    c("对比解释趋势", "contrast_chart", "Compared with ___ , ___ is more likely to ___ , which explains why ___ .", "依次填对照对象、主要对象、趋势特征和图表结果。", "对比论证", BIG127, "playbook.big_essay.sentence_plans.plan6_contrast"),
    c("实例解释趋势", "example_chart", "For instance, ___ . This case illustrates how ___ contributes to ___ .", "依次填具体实例、影响因素和图表趋势。", "举例论证", BIG127, "playbook.big_essay.sentence_plans.plan1_example"),
    c("个人与社会影响", "individual_social_chart", "At the individual level, this trend enables people to ___ . At the community level, it promotes ___ .", "依次填个人行为或收益、社会层面影响。", "趋势影响分析", ONEPAGE, "PDF p.4-5 + playbook.big_essay.skeleton", origin="adapted"),
])
series("B", "Chart", "closing", [
    c("趋势持续与影响", "trend_continuation", "In conclusion, this tendency is likely to continue in the foreseeable future, and its influence on ___ will become increasingly evident.", "槽位填受趋势影响的领域；只有题干支持持续趋势时使用。", "趋势展望", MONKEY, "PDF p.13 · 趋势总结", origin="adapted"),
    c("基于原因预测", "reasoned_prediction", "Based on the above reasons, we can predict that ___ , and this trend is likely to continue in the near future.", "槽位填由上文原因支持的合理预测。", "趋势预测", BIG127, "playbook.big_essay.paragraph_frame.chart_third_formulas_zh"),
    c("未来发展意义", "future_significance", "Overall, as society keeps moving forward, ___ is likely to gain even greater significance in ___ .", "依次填主题和作用领域。", "未来展望", BIG127, "playbook.big_essay.paragraph_frame.chart_third_formulas_zh"),
    c("趋势与积极影响", "positive_trend", "In conclusion, the phenomenon reflected in the chart is bound to continue, and it will keep exerting a positive influence on ___ .", "槽位填受益领域；负面或中性图表改用其他候选。", "积极趋势总结", BIG127, "playbook.big_essay.paragraph_frame.chart_third_formulas_zh"),
    c("个人与机构应对", "trend_actions", "To make the most of this trend, individuals should ___ , while institutions should ___ .", "依次填个人行动和机构行动，措施须回应图表数据。", "建议措施", ORIGINAL, "agent-curated · chart response"),
    c("欢迎与审慎并重", "balanced_trend", "A balanced approach is therefore required: we should welcome ___ while remaining attentive to ___ .", "依次填积极趋势和潜在问题，适合双面影响图表。", "辩证总结", ORIGINAL, "agent-curated · chart balanced response"),
])
series("B", "Text", "opening", [
    c("材料观点与评价", "passage_evaluation", "The passage offers a fresh perspective on ___ , arguing that ___ . I find this view ___ .", "依次填议题、材料核心观点和自己的评价。", "文字材料评论", ONEPAGE, "PDF p.4 · 文本评论"),
    c("争议背景与立场", "debate_position", "___ has long been a subject of public debate. The passage maintains that ___ , and I agree/disagree for the following reasons.", "依次填争议主题、材料观点和自己的立场。", "争议型材料", ONEPAGE, "PDF p.4 · 文本评论"),
    c("承认与强调", "acknowledge_emphasize", "While the author acknowledges that ___ , the passage emphasizes ___ . This argument deserves careful consideration because ___ .", "依次填材料承认的观点、强调的内容和评价理由。", "含让步的材料", ORIGINAL, "agent-curated · Text concession opening"),
    c("设问与回答", "question_answer", "The passage raises an important question: ___ ? My answer is that ___ .", "依次填材料提出的核心问题和自己的中心论点。", "问题型材料", ORIGINAL, "agent-curated · Text question opening"),
    c("表面合理与深析", "surface_reexamination", "At first glance, the claim that ___ may seem convincing. However, closer examination shows that ___ .", "依次填材料主张和分析后的结论，避免无依据反驳。", "需要辨析的材料", ORIGINAL, "agent-curated · Text critical opening"),
    c("重要性与中心概括", "importance_summary", "The passage highlights the growing importance of ___ in contemporary life. Its central argument can be summarized as ___ .", "依次填主题和材料中心观点。", "现象评论型材料", ORIGINAL, "agent-curated · Text summary opening"),
])
series("B", "Text", "body", [
    c("个人层面论证", "personal_effect", "___ has attracted attention, not least because of its far-reaching implications. At the individual level, it is reflected in the way people ___ , ultimately contributing to ___ .", "依次填主题、具体行为和个人成果。", "个人影响", ONEPAGE, "PDF p.4-5 + playbook.big_essay.skeleton", share=True),
    c("生活实例支持", "example_text", "For instance, ___ , which helps ___ . This example shows that ___ .", "依次填生活实例、直接结果和支撑的观点。", "举例论证", BIG127, "playbook.big_essay.sentence_plans.plan1_example"),
    c("对比不同选择", "contrast_text", "Compared with ___ , ___ can ___ , leading to ___ .", "依次填对照选择、主要选择、作用和结果。", "对比论证", BIG127, "playbook.big_essay.sentence_plans.plan6_contrast"),
    c("因果机制分析", "causal_mechanism", "The primary reason is that ___ . When people ___ , they are more likely to ___ .", "依次填根本原因、行为条件和产生的结果。", "原因分析", ORIGINAL, "agent-curated · Text causal analysis"),
    c("让步与回应", "concession_rebuttal", "Admittedly, ___ . Nevertheless, this does not mean that ___ , because ___ .", "依次填合理让步、需要澄清的结论和理由；不得歪曲材料。", "让步反驳", ORIGINAL, "agent-curated · Text concession rebuttal"),
    c("个人与社会扩展", "individual_social_text", "At the individual level, ___ enables people to ___ . Beyond personal benefits, it can also strengthen ___ by ___ .", "依次填主题、个人收益、社会领域和社会作用。", "个人到社会", ONEPAGE, "PDF p.4-5 + playbook.big_essay.skeleton", origin="adapted"),
])
series("B", "Text", "closing", [
    c("总结共同认识", "rational_conclusion", "In conclusion, a rational consensus has emerged that both individuals and communities benefit when ___ guides action. Promoting this principle is therefore essential for ___ .", "依次填主题和受益领域。", "总结全文", ONEPAGE, "PDF p.4-5 + playbook.big_essay.skeleton", share=True, origin="adapted"),
    c("平衡立场", "balanced_position", "In conclusion, while ___ has its merits, a balanced approach to ___ remains essential.", "依次填材料中的合理观点和需要平衡处理的问题。", "辩证结论", ORIGINAL, "agent-curated · Text balanced conclusion"),
    c("必要性总结", "necessity_conclusion", "The discussion leads us to the realization that ___ is not an option, but a necessity for ___ .", "依次填主题和需要它的领域。", "意义总结", BIG127, "playbook.big_essay.paragraph_frame.third_formulas_zh"),
    c("双方共同行动", "joint_action", "Therefore, both individuals and institutions should act to ___ . Only in this way can ___ .", "依次填共同目标和预期结果。", "建议行动", ORIGINAL, "agent-curated · Text joint action"),
    c("未来持续意义", "future_relevance", "As society continues to evolve, ___ will remain crucial to ___ .", "依次填主题和未来受益领域。", "未来展望", ORIGINAL, "agent-curated · Text future relevance"),
    c("审慎判断与选择", "informed_choice", "Rather than accepting ___ uncritically, we should consider ___ and make informed choices about ___ .", "依次填材料观点、相关证据和需要决定的事项。", "批判性结论", ORIGINAL, "agent-curated · Text informed choice"),
])

OLD_TEXT_FIXES = {
    "BB-A-body-002": "The ___ will be held in ___ at ___ on ___. It is designed to ___ .",
    "BB-A-body-003": "The purpose of the ___ is to discuss ___ . Participants will have the opportunity to ___ .",
    "BB-A-body-004": "I would highly recommend ___ for its/her/his exceptional ___ and remarkable ___ . It will enable you to ___ .",
    "BB-A-body-005": "We are badly in need of ___ , which can help us ___ . In addition, ___ .",
    "BB-A-closing-001": "I would be glad if you found the ___ mentioned above helpful. Should you have any further questions about ___ , please feel free to contact me.",
    "BB-A-closing-003": "I am looking forward to hearing from you soon. Please let me know if ___ .",
    "BB-B-opening-002": "As is illustrated in the statistics, the number/percentage of ___ increased/decreased from ___ to ___ between ___ and ___ .",
    "BB-B-body-003": "Since ___ exerts considerable influence on our shared community, its impact can extend to ___ . This influence can be seen in ___ and ___ .",
    "BB-B-body-004": "Without ___, individuals may ___ , while communities may ___ . Such consequences would gradually undermine ___ .",
    "BB-B-closing-003": "In conclusion, this tendency is likely to continue in the foreseeable future, and its influence on ___ will become increasingly evident.",
}
OLD_VARIANTS = {
    "BB-A-closing-001": ["Letter", "Notice"],
    "BB-B-closing-003": ["Chart"],
}
OLD_STRATEGY = {
    "BB-A-opening-001": "direct_purpose", "BB-A-opening-002": "emotion_purpose",
    "BB-A-opening-003": "reply_background", "BB-A-opening-004": "self_introduction",
    "BB-A-body-001": "three_points", "BB-A-body-002": "event_basics",
    "BB-A-body-003": "theme_benefit", "BB-A-body-004": "recommendation",
    "BB-A-body-005": "need_suggestion", "BB-A-closing-001": "contact_optional",
    "BB-A-closing-002": "consideration_reply", "BB-A-closing-003": "brief_reply",
    "BB-B-opening-001": "vivid_description", "BB-B-opening-002": "general_dynamic",
    "BB-B-opening-003": "scene_meaning", "BB-B-body-001": "introduce_significance",
    "BB-B-body-002": "personal_effect", "BB-B-body-003": "social_effect",
    "BB-B-body-004": "negative_consequence", "BB-B-closing-001": "rational_conclusion",
    "BB-B-closing-002": "institutional_actions", "BB-B-closing-003": "trend_continuation",
}
OLD_LOCATOR = {
    "作文PDF-Monkey讲义": "PDF p.2-14 · Monkey 三分归元法与图画/图表框架",
    "作文PDF-27考研小作文模板": "PDF p.6-34 · 小作文模板",
    "作文PDF-大作文一页纸": "PDF p.3-7 + template_playbook 交叉核对",
}


def compatible(block, variant):
    variants = block.get("variants") or ([block.get("variant")] if block.get("variant") else [])
    return variant in variants


def next_id(blocks, section, position):
    nums = []
    prefix = "BB-%s-%s-" % (section, position)
    for b in blocks:
        if b.get("id", "").startswith(prefix):
            try:
                nums.append(int(b["id"].rsplit("-", 1)[1]))
            except ValueError:
                pass
    return "%s%03d" % (prefix, max(nums or [0]) + 1)


def main():
    data = json.loads(TARGET.read_text(encoding="utf-8"))
    blocks = data.setdefault("build_blocks", [])
    original_ids = {b.get("id") for b in blocks}
    assert len(original_ids) >= 22, "旧构建块基线异常"

    for b in blocks:
        if b["id"] in OLD_TEXT_FIXES:
            b["template"] = OLD_TEXT_FIXES[b["id"]]
        variants = OLD_VARIANTS.get(b["id"]) or b.get("variants") or [b.get("variant")]
        b["variants"] = [v for v in variants if v]
        b["strategy"] = OLD_STRATEGY.get(b["id"], b.get("strategy", "legacy"))
        b["scene_tags"] = b.get("scene_tags") or ([b.get("scene_zh")] if b.get("scene_zh") else [])
        b["origin"] = b.get("origin") or ("original" if b.get("source") == "project-original" else "adapted")
        b["quality_status"] = "agent_reviewed"
        if b.get("source_locator") in (None, "", "0"):
            b["source_locator"] = OLD_LOCATOR.get(b.get("source"), "agent-curated")

    added, reused = 0, 0
    for (section, variant, position), candidates in P.items():
        for spec in candidates:
            key = content_key(spec["template"])
            match = next((b for b in blocks if b.get("section") == section and b.get("position") == position
                          and content_key(b.get("template")) == key and compatible(b, variant)), None)
            if match is None and spec.get("share"):
                match = next((b for b in blocks if b.get("section") == section and b.get("position") == position
                              and content_key(b.get("template")) == key), None)
            if match is not None:
                if spec["share"] and variant not in match.setdefault("variants", [match.get("variant")]):
                    match["variants"].append(variant)
                for field in ("function_zh", "strategy", "fill_guide_zh", "scene_zh", "source", "source_id",
                              "source_locator", "difficulty", "origin"):
                    if field in spec and spec[field] is not None:
                        match[field] = spec[field]
                match["quality_status"] = "agent_reviewed"
                reused += 1
                continue
            new = {k: v for k, v in spec.items() if k != "share"}
            new.update({
                "id": next_id(blocks, section, position), "section": section, "position": position,
                "variant": variant, "variants": [variant], "status": "approved",
                "quality_status": "agent_reviewed", "scene_tags": [spec["scene_zh"]],
            })
            blocks.append(new)
            added += 1

    for b in blocks:
        b["content_key"] = content_key(b.get("template"))
        b["slots"] = slot_meta(b.get("template"))
        b.setdefault("variants", [b.get("variant")] if b.get("variant") else [])
        b.setdefault("scene_tags", [b.get("scene_zh")] if b.get("scene_zh") else [])
        b.setdefault("quality_status", "agent_reviewed")

    data["format_profiles"] = {
        "Letter": {"prefix": "Dear ___ ,", "suffix": "Yours sincerely,\nLi Ming", "note_zh": "称呼与落款独立于正文候选。"},
        "Notice": {"prefix": "Notice", "suffix": "___\n___", "note_zh": "标题、署名和日期独立于正文候选。"},
        "Minutes": {"prefix": "Minutes of Meeting\nDate: ___\nTime: ___\nLocation: ___\nObjective: ___\nAttendees: ___\n\nMeeting content:", "suffix": "Recorded by: ___\nDate: ___", "note_zh": "纪要元数据独立于正文候选。"},
        "Cartoon": {"prefix": "", "suffix": "", "note_zh": "大作文无应用文格式。"},
        "Chart": {"prefix": "", "suffix": "", "note_zh": "大作文无应用文格式。"},
        "Text": {"prefix": "", "suffix": "", "note_zh": "材料评论无应用文格式。"},
    }
    data["builder_meta"] = {
        "matrix_version": "1.0", "minimum_candidates_per_cell": 6,
        "minimum_specific_candidates": 4, "maximum_shared_candidates": 2,
        "minimum_strategies": 4, "updated_at": "2026-11-28",
        "source_note_zh": "PDF 提取/改编与项目原创分标；1.27 使用项目专用解码与 playbook 交叉核对。",
    }
    data["schema_version"] = "3.0"
    marker = "v3.0：扩充 Letter/Notice/Minutes/Cartoon/Chart/Text 六题型三段候选"
    source_base = data.get("source_note", "").split(" v3.0：", 1)[0].rstrip()
    data["source_note"] = source_base + " v3.0：扩充 Letter/Notice/Minutes/Cartoon/Chart/Text 六题型三段候选，补题型、策略、槽位、来源定位和格式配置。"

    counts = Counter((b["section"], v, b["position"]) for b in blocks for v in b.get("variants", []))
    failures = []
    for variant, section in VARIANT_SECTION.items():
        for position in POSITIONS:
            cell = [b for b in blocks if b["section"] == section and b["position"] == position and compatible(b, variant)]
            if len(cell) < 6:
                failures.append("%s/%s=%d" % (variant, position, len(cell)))
            if len({b.get("strategy") for b in cell}) < 4:
                failures.append("%s/%s 策略不足" % (variant, position))
            keys = [b.get("content_key") for b in cell]
            if len(keys) != len(set(keys)):
                failures.append("%s/%s content_key 重复" % (variant, position))
    if failures:
        raise SystemExit("候选矩阵校验失败：\n" + "\n".join(failures))

    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("模版构建迁移完成：新增 %d，复用/更新 %d，总构建块 %d；schema=3.0" % (added, reused, len(blocks)))
    for variant in VARIANT_SECTION:
        print(variant, {pos: counts[(VARIANT_SECTION[variant], variant, pos)] for pos in POSITIONS})


if __name__ == "__main__":
    main()
