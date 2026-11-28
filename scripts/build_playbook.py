#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 data/template_playbook.json：把「作文/」目录模板素材的写作逻辑归纳为结构化资产。

素材来源（仅提炼逻辑与句式骨架，不复制整段范文）：
  · 27考研作文模板入门讲义.pdf（Monkey 考研英语）——三分归元法、图画/图表分类与框架
  · 大作文一页纸（模版部分）.pdf（南萧极简考研）——满分/简化/速通三档骨架
  · 大作文一页纸（语料库部分）.pdf（南萧极简考研）——七类核心价值观主题词与槽位
  · 2.27考研英语小作文模板.pdf（AI 归来）——书信/通知/纪要三分类与主体段语料
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(r"C:\Users\Hhn\AppData\Local\Temp\pdfread\theme_clean.json")

raw = json.loads(SRC.read_text(encoding="utf-8")) if SRC.exists() else {}


def clean(items):
    out = []
    for it in items:
        en = re.sub(r"\s+", " ", it["en"]).strip()
        zh = re.sub(r"\s+", "", it["zh"]).strip(" ○。")
        if len(en.split()) >= 2:
            out.append({"en": en, "zh": zh})
    return out


def take(key, idxs):
    return clean([raw[key][i] for i in idxs if i < len(raw.get(key, []))])


# —— 语料库按语义重新归位（原 PDF 图片页缺失导致抽取错位，这里按中文释义校回）——
THEME = {
    "和谐 Harmony": take("和谐 Harmony", range(0, 18)),
    "富强 Prosperity": take("富强 Prosperity", range(0, 21)),
    "文明 Civilization": take("文明 Civilization", range(0, 21)),
    "敬业 Dedication": take("敬业 Dedication", range(0, 15)) + take("文明 Civilization", range(21, 24)),
    "友善 Kindness": take("友善 Kindness", range(0, 3)) + take("敬业 Dedication", range(15, 31)),
    "爱国 Patriotism": take("友善 Kindness", range(3, 9)) + take("爱国 Patriotism", range(0, 9)),
    "诚信 Integrity": take("爱国 Patriotism", [9]) + take("诚信 Integrity", range(0, 17)),
}

VALUE_NOTE = {
    "和谐 Harmony": "个人与社区的平衡、可持续与互助，适合环境、关系、健康、社区类图画。",
    "富强 Prosperity": "发展、设施与机会，适合图表类「时代变了」与民生改善题材。",
    "文明 Civilization": "文化传承、教育与终身学习，适合读书、文化遗产类图画。",
    "敬业 Dedication": "专业能力、实干与知行合一，适合坚持、选择、专业类图画。",
    "友善 Kindness": "同理心、志愿服务与互助，适合助人、孤独、群体关怀类图画。",
    "爱国 Patriotism": "家国情怀、文化认同与责任，适合传统节日、国家形象类图画。",
    "诚信 Integrity": "守信、透明与制度信任，适合交易、契约、信誉类主题。",
}

PLAYBOOK = {
    "schema_version": "1.0",
    "updated_at": "2026-11-26",
    "source": {
        "title": "27 考研作文模板素材（南萧极简考研 · Monkey 考研英语 · AI 归来）",
        "files": [
            "27考研作文模板入门讲义.pdf",
            "大作文一页纸（模版部分）.pdf",
            "大作文一页纸（语料库部分）.pdf",
            "2.27考研英语小作文模板（英一英二通用）.pdf",
        ],
        "note_zh": "本库只保留可迁移的写作逻辑与句式骨架，不复制整段范文；原素材声明允许转载与二创，注明来源即可。",
        "license_note_zh": "原素材作者声明：允许转载与二创，注明来源「b站 up主 南萧时刻自信冷静」即可。",
    },
    "usage_zh": [
        "先定「主题词」再套骨架：所有题材都可套同一骨架，真正要准备的是主题词与语料。",
        "立意过高要往下走：写 2020/2021 类题目时强行套宏大价值观容易偏题，改写自律、时间管理、脚踏实地的个人努力更贴题。",
        "骨架只给结构，句子必须自己写：槽位里的图画描述与数据要按题目重写，禁止整段照搬。",
        "英语一要同时掌握图画与图表两种模板（23 大纲起英语一不再只考图画）。",
    ],
    "big_essay": {
        "picture": {
            "name_zh": "图画作文（英语一重点）",
            "categories": [
                {"name_zh": "优秀品质", "examples_zh": "19 坚持不懈 / 21 文化自信（坚持做自己）/ 23 龙舟赛越来越热闹"},
                {"name_zh": "不良问题", "examples_zh": "15 聚会沉迷手机 / 11 乱扔垃圾 / 10 文化火锅"},
                {"name_zh": "鲜明对比", "examples_zh": "12 乐观与悲观 / 14 母女相伴 / 16 家长以身作则 / 17 读书应脚踏实地 / 20 拖延症 / 22 是否要听非本专业校园讲座"},
                {"name_zh": "选择平衡", "examples_zh": "13 毕业选择 / 18 硬课与水课"},
            ],
            "impact_zh": ["个人成长", "社会发展"],
            "logic_zh": [
                "结构主线：描述图片 → 初步解读主旨 → 展开论证主旨 → 总结升华主旨。",
                "共性主旨：对个人成长或社会发展有影响的优秀品质、良好意识。",
                "不良问题要正话反说转成优秀品质；鲜明对比要落到优秀品质；选择平衡类落到「选择/平衡的能力」。",
                "描图为主旨服务：细节不要多，否则自己为难。",
            ],
            "framework_en": {
                "opening": [
                    "As is vividly/ironically depicted in the cartoon, doing/done sth, A is doing/done/adj ..., while B is doing/done/adj ...",
                    "The symbolic meaning behind the picture is rather explicit: the virtue/awareness/issue of xx deserves our due attention.",
                ],
                "body": [
                    "First and foremost, it is a truth widely acknowledged that all other factors being equal, xx could be the decisive difference between academic/professional/social success or not.",
                    "In addition, since young people always play a vanguard role in promoting social progress, and xx exerts remarkable influence on the development of their characters, it will inevitably shape multiple aspects of China in the foreseeable future.",
                    "We are living in a world with common interest, and since xx exerts remarkable influence on our shared community, its impact will inevitably extend to each and every single one of us.",
                    "Consequently, the lack of xx will hinder us from making substantial progress and eventually cost us dearly.",
                ],
                "closing": [
                    "In brief, xx is of true significance and relevant measures must be taken promptly.",
                    "To be specific, governments should implement proper policies and launch mass media campaigns; education institutions should provide necessary guidance to infuse such an indispensable virtue/awareness into everyone.",
                    "The more rapidly concrete efforts are made, the more effectively this virtue/awareness will benefit us in the upcoming future.",
                ],
            },
            "theme_steps_zh": [
                "第 1 步：看图解读主旨，转化为优秀品质，并做个人 / 社会分类。",
                "第 2 步：确定英文主题词——全部处理成名词；只会写形容词时加 being；实在不会时正话反说。",
                "第 3 步：确定与主旨有关的主要信息：次要信息交代必要背景，主要信息是体现主旨的关键动作（谁做了什么），对照组信息是形成对比的另一动作。",
                "第 4 步：构思描图句 doing/done sth, A is doing sth, while B is doing sth。",
            ],
        },
        "chart": {
            "name_zh": "图表作文（英语一与英语二都要能写）",
            "types": [
                {"name_zh": "时代变了", "logic_zh": "多个时间点，柱状图/折线图居多",
                 "examples_zh": "2010 手机数量 / 2011 轿车品牌占有率 / 2014 城乡人口变化 / 2017 博物馆数量与参观人数 / 2019 毕业后选择"},
                {"name_zh": "当前趋势特点", "logic_zh": "饼状图居多",
                 "examples_zh": "2012 员工满意度 / 2013 各年级兼职率 / 2015 春节花销 / 2016 旅游目的 / 2018 选餐厅关注因素 / 2020 手机阅读目的"},
            ],
            "logic_zh": [
                "结构主线：描述图表数据 → 点出趋势（正能量居多）→ 成因解读 → 总结升华。",
                "共性主旨：当前社会的趋势或潮流。",
            ],
            "framework_en": {
                "opening": [
                    "As is illustrated in the statistics (among sb about sth), the number/percentage of sth/those who xx is xx/increased/decreased from 数字1 to 数字2 in the xx years between 年份1 and 年份2.",
                    "From my perspective, the above figures reveal a currently prevailing tendency among contemporary society.",
                ],
                "body": [
                    "First and foremost, just as Karl Marx once said, the economic basis determines the superstructure. Given the shifting economic atmosphere and the state of affairs, it is not surprising for us to witness the above-mentioned tendency.",
                    "What's more, the phenomenon under discussion could be attributed to the diversity/shift of relevant population's preferences/interests/values.",
                    "In addition, social media platforms substantially facilitate the flow and intensification of certain awareness, thus accelerating the transition from an emerging phenomenon into the new reality.",
                ],
                "closing": [
                    "In conclusion, this tendency is of profound inevitability, and will continue to exist in the foreseeable future.",
                    "Correspondingly, as the vanguard and successor of our society, we should grasp the pulse of this trend, surf the wave of this era, and actively meet whatever challenges and opportunities it may bring forth.",
                ],
            },
            "data_wording_zh": [
                "数字还是百分比：数字用 number，百分比用 percentage。",
                "对象是人且复杂用 those who...，是事物用 sth。",
                "有年份变化用 increased/decreased from 数字1 to 数字2 in the xx years between 年份1 and 年份2；没有则用 is xx。",
                "特殊图表先自己解读主旨，再选对主旨有论证作用的关键数据。",
            ],
        },
        "skeleton": {
            "name_zh": "大作文三段骨架（三档难度）",
            "levels": [
                {
                    "name_zh": "满分版本",
                    "desc_zh": "点题句 + 现象解读 + 主体论证（现象→原因→意义）+ 总结升华，适合冲最高档。",
                    "opening_en": "Though deceptively simple, this scene conveys a meaningful message: 【图画描述】. It serves as a compelling testament to the significance of 【主题词】.",
                    "body_en": "【主题词】 has attracted attention, not least because of its far-reaching implications. At the individual level, it is reflected in the way people 【具体行为】, ultimately contributing to 【可见成果】. National policies on 【相关领域】 likewise focus on empowering individuals to 【个人能力/行为】. Beyond personal advancement, this principle can strengthen communities by 【社会效果】, laying the groundwork for sustainable progress. This is in line with national strategies for 【相关战略】: as this principle takes root, 【社会变化】.",
                    "closing_en": "In conclusion, a rational consensus has emerged that both individuals and communities benefit immeasurably when 【主题词】 guides action. Promoting this principle is therefore not merely advisable but essential for holistic development.",
                },
                {
                    "name_zh": "简化版本",
                    "desc_zh": "只保留点题 + 意义 + 结论三块，需背诵填写的语料最少。",
                    "opening_en": "Though deceptively simple, this scene conveys a meaningful message: 【图画描述】. It serves as a compelling testament to the significance of 【主题词】.",
                    "body_en": "【主题词】 has attracted attention, not least because of its far-reaching implications. At the individual level, it is reflected in the way people 【具体行为】, ultimately contributing to personal development and well-being. National policies on 【相关领域】 likewise focus on empowering individuals to achieve their full potential. Beyond personal advancement, this principle can strengthen communities by 【社会效果】, laying the groundwork for sustainable progress.",
                    "closing_en": "In conclusion, a rational consensus has emerged that both individuals and communities benefit immeasurably when 【主题词】 guides action.",
                },
                {
                    "name_zh": "速通版本",
                    "desc_zh": "五步推进式（经验→常规→社会条件→国家战略→研究佐证），考场保底可写。",
                    "steps_en": [
                        "To begin with, experience suggests that 【主题词】 finds direct expression in phenomena exemplified by the way people 【具体行为】.〔1〕",
                        "This is hardly surprising, as people tend to favour behaviour they believe will have desirable consequences.〔2〕",
                        "However, we should recognise that social conditions fundamentally shape the choices available to individuals.〔3〕",
                        "From this perspective, a shared commitment to 【相关战略】 can create the conditions for communities and nations to flourish in harmony, laying the groundwork for sustainable progress.〔4〕",
                        "A study published by 【权威机构/期刊】 lends support to the view that societies placing greater emphasis on 【主题词】 enjoy higher levels of vitality and prosperity.〔5〕",
                    ],
                },
            ],
            "slots_zh": [
                {"key": "图画描述", "desc_zh": "谁在做什么、状态如何，一到两句，动作为主。"},
                {"key": "主题词", "desc_zh": "英文名词短语，见「主题词库」七类核心价值观。"},
                {"key": "具体行为", "desc_zh": "人们因该主题词表现出的具体动作。"},
                {"key": "可见成果", "desc_zh": "个人层面由此得到的看得见的收获。"},
                {"key": "相关领域", "desc_zh": "政策所涉领域，如教育、就业、生态。"},
                {"key": "个人能力/行为", "desc_zh": "政策鼓励个人具备的能力或行为。"},
                {"key": "社会效果", "desc_zh": "社区与社会层面的改善。"},
                {"key": "相关战略", "desc_zh": "国家战略或政策名词，可直接作主题词。"},
                {"key": "社会变化", "desc_zh": "理念扎根后带来的社会变化。"},
            ],
        },
    },
    "small_essay": {
        "name_zh": "小作文三分归元法（英语一英语二通用）",
        "logic_zh": [
            "首段 = 次要目的（客套礼节）+ 主要目的（题干重点要求的部分）。",
            "主体段 = 过渡句 + 分点阐述（三元：是什么 / 为什么 / 怎么办）。",
            "尾段 = 对读信人的期望；按是否需要对方回信分两种写法。",
            "不要按信件类型背十几套模板：弱化题型区分、强化功能表达，第二段可与大作文模板合用。",
        ],
        "salutation": [
            {"case_zh": "只知道姓", "en": "Dear Mr. Lee / Dear Ms. Lee"},
            {"case_zh": "只知道名", "en": "Dear Paul / Dear John"},
            {"case_zh": "只知道职位", "en": "Dear Manager / Dear President / Dear Editor / Dear Professor"},
            {"case_zh": "完全不知道", "en": "Dear Sir or Madam / Dear Friends"},
        ],
        "opening": {
            "minor_purpose_en": [
                "thank you for ... / congratulate you on ... / apologize for ... ",
            ],
            "main_purpose_en": [
                "I am writing this letter to ... / This notice is to ...",
                "offer you some suggestions/information about sth / how to do sth",
                "extend you an invitation to do sth",
                "recommend you sth",
            ],
            "active_vs_passive_zh": [
                "被动写信（回复信、答复信）：收件人认识你，首段不需要自我介绍，直接写来信意图。",
                "主动写信（邀请、投诉、建议）：收件人不认识你，首段先自我介绍（默认是学生），再写意图。",
            ],
            "self_intro_en": [
                "I am a student from the department of Art at a university.",
                "As a student in the Art Department, I am writing to ...",
            ],
        },
        "body": {
            "transition_en": [
                "Regarding ..., there are several points I would like to mention.",
                "First of all, ... What's more, ... In addition, ...",
                "The reasons for my ... are outlined below.",
                "As for the questions you raised, here are my answers.",
            ],
            "triad_zh": [
                {"name_zh": "是什么（说明介绍）", "en": "it will be held / it is located in ... / our staff will be there to provide you necessary orientation / it is highly recommended to be properly dressed for the occasion"},
                {"name_zh": "为什么（分析利弊）", "en": "have an official award/recognition from the authority / enjoy a widespread reputation among ... / I personally find it attractive to do sth"},
                {"name_zh": "怎么办（建议意见）", "en": "it is advisable to put things into perspective / a practical and reasonable plan should be promptly carried out"},
            ],
            "detail_sentences_en": [
                "The meeting will be held in 地点 at 8:00 a.m. on Sunday, December 19th.",
                "The subject/theme of the conference is 某事. / The purpose of the conference is to discuss 某事.",
                "The event is anticipated to attract wide participation from both students and faculty members.",
                "Interesting activities such as singing contests and debate competitions will be held to arouse students' enthusiasm for ...",
                "To encourage more students to join, the top three winners will receive trophies and certificates.",
                "I would highly recommend 推荐对象 for its exceptional 特点1 and remarkable 特点2.",
                "I am extremely grateful to you for your unselfish assistance during the period of ...",
                "We are badly in need of ..., which can help us ...",
                "It is advisable to ..., which can really help us ...",
                "I would appreciate it if you could take my complaint / application / resignation / recommendation into serious consideration.",
            ],
        },
        "ending": [
            {"case_zh": "不需要回信（公告、招募、问询）→ 创造需求", "en": "I would be glad if you found the information/suggestions mentioned above helpful. Should you have any further questions, please feel free to contact me. Yours truly, Li Ming"},
            {"case_zh": "需要回信（建议、介绍、推荐、感谢、道歉、邀请、投诉、申请）→ 期待回复", "en": "I would appreciate it if you could take my ... into serious consideration. And I would be much obliged to you for an early and positive reply. Yours truly, Li Ming"},
        ],
        "review_questions_zh": [
            "对方是谁？",
            "是不是 notice？",
            "次要目的是什么？",
            "主要目的是什么？",
            "主要目的涉及「是什么 / 为什么 / 怎么办」中的哪些元素？",
            "是否必须需要对方回信？",
        ],
    },
    "theme_words": {
        "name_zh": "主题词库（七类核心价值观 · 大作文立意）",
        "note_zh": "主题词一律写成英文名词短语；同一价值范畴下若立意过高，顺藤摸瓜往下找更贴近题面的表述。",
        "slots_zh": ["具体行为", "可见成果", "相关领域", "个人能力/行为", "社会效果", "相关战略", "社会变化"],
        "values": [
            {"name_zh": zh, "name_en": en.split()[1] if len(en.split()) > 1 else en, "note_zh": VALUE_NOTE.get(en, ""), "phrases": THEME.get(en, [])}
            for en, zh in [
                ("和谐 Harmony", "和谐"), ("富强 Prosperity", "富强"), ("文明 Civilization", "文明"),
                ("敬业 Dedication", "敬业"), ("友善 Kindness", "友善"), ("爱国 Patriotism", "爱国"), ("诚信 Integrity", "诚信"),
            ]
        ],
    },
}


out = ROOT / "data" / "template_playbook.json"
out.parent.mkdir(parents=True, exist_ok=True)

# —— 合并第 5 份素材（1.27 大作文模板）的归纳结果 ——
import playbook_big27 as BIG27

PLAYBOOK["source"]["files"].append("1.27考研英语大作文模板（英一英二通用）.pdf")
PLAYBOOK["source"]["note_zh"] = (
    "本库只保留可迁移的写作逻辑与句式骨架，不复制整段范文；"
    "原素材声明允许转载与二创，注明来源即可。"
)
PLAYBOOK["big_essay"]["sentence_plans"] = {
    "name_zh": "原因分析七方案（第二段核心）",
    "note_zh": "七方案中至少掌握五个，方案一、三、五必须掌握；第二段只写三点原因，七选三后套用。",
    "plans": BIG27.SEVEN_PLANS,
}
PLAYBOOK["big_essay"]["six_aspects"] = {
    "name_zh": "六大方面主题词库",
    "note_zh": "第二段「某方面」的素材来源；一个主题词配一个方面，方面要与主题逻辑匹配。",
    "aspects": BIG27.SIX_ASPECTS,
}
PLAYBOOK["big_essay"]["paragraph_frame"] = BIG27.PARAGRAPH_FRAME
PLAYBOOK["big_essay"]["chart_desc"] = BIG27.CHART_DESC
PLAYBOOK["big_essay"]["picture_desc"] = BIG27.PICTURE_DESC
PLAYBOOK["big_essay"]["essay_desc"] = BIG27.ESSAY_DESC
PLAYBOOK["study_plan"] = BIG27.STUDY_PLAN

out.write_text(json.dumps(PLAYBOOK, ensure_ascii=False, indent=2), encoding="utf-8")
print("written:", out, out.stat().st_size, "bytes")
for v in PLAYBOOK["theme_words"]["values"]:
    print(" -", v["name_zh"], len(v["phrases"]))
print(" - seven_plans:", len(PLAYBOOK["big_essay"]["sentence_plans"]["plans"]))
print(" - six_aspects:", len(PLAYBOOK["big_essay"]["six_aspects"]["aspects"]))
print(" - source files:", len(PLAYBOOK["source"]["files"]))
