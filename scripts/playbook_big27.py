# -*- coding: utf-8 -*-
"""从「1.27考研英语大作文模板（英一英二通用）.pdf」归纳的资产。

该 PDF 的文本层是 Identity-H + ToUnicode 编码，workbuddy-pdf CLI 无法读取
（报 "cannot read the input PDF"），改用 scripts/pdf_text_extract.py 零依赖
解码后逐页归纳。这里只保留**可迁移的写作逻辑与句式骨架**，不复制整段范文。
"""

# —— 第二段「原因分析」七方案 ——
SEVEN_PLANS = [
    {
        "key": "plan1_example",
        "name_zh": "方案一 · 举例论证（个人路线）",
        "formula_zh": "过渡句 + For instance 例子 + 例子带来的结果/好处",
        "pattern_en": "For instance, {subject example}, which {helps/enables/provides} {benefit}.",
        "steps_zh": [
            "第 1 步：用短语写简单句描述现状（一般现在时）",
            "第 2 步：加逗号 + which 引导非限定性定语从句表示结果",
            "第 3 步：另起一句描述主语心态 / 他人看法 / 导致的结果",
            "第 4 步（可选）：During this period, ... 收束（可换 Consequently / As a result / Gradually）",
        ],
        "example_en": "For instance, my roommate, Kevin, is passionate about reading, which brings him exceptional writing skills.",
        "note_zh": "例子取自生活/经历/社会，不背名人轶事（适用面窄、套用概率低）；英语一写 3 点原因、英语二写 2~3 点。",
        "connectors_en": [
            "First and foremost, ... / Furthermore, ... / Last but not least, ...",
            "For one thing, ... / For another, ...",
            "To begin with, ... / More importantly, ... / Most importantly, ...",
            "Firstly, ... / Secondly, ... / Thirdly, ...",
        ],
        "phrase_bank_zh": [
            "积极投入类：be engaged in 从事 / be occupied with 忙于 / dedicate oneself to 致力于 / be committed to 致力于",
            "重视热爱类：value ... highly 重视 / be enthusiastic about 热衷于 / place a high value on 重视 / be passionate about 有激情 / attach importance to 重视 / be interested in 感兴趣 / place a high priority on 重视",
            "负面倦怠类：be indifferent to 漠不关心 / be bored with 厌烦 / be tired of 厌烦 / be addicted to 沉迷于",
        ],
    },
    {
        "key": "plan2_object_relative",
        "name_zh": "方案二 · 宾语从句 + 定语从句（群众路线）",
        "formula_zh": "The majority of people believe that {主题词} will {do sth}, which {结果/好处}.",
        "pattern_en": "The majority of people believe that {主题词} will {bring/provide/create} {机会/平台}, which {may put them in a beneficial position in the future}.",
        "variants_zh": [
            "变体一：which is likely to secure a competitive edge in the future（个人发展）",
            "变体二：which may relieve the pressure of {主题词} on families and society（社会层面）",
            "变体三：which is likely to ensure a safer and more comfortable life for them（民生层面）",
            "变体四：which may contribute to {社会进步}（行业/社会层面）",
        ],
        "note_zh": "which 从句的逻辑必须与主题匹配；主题词与好处为可变部分，其余可固定不变。",
    },
    {
        "key": "plan3_clause",
        "name_zh": "方案三 · 主语从句 / 宾语从句 / 同位语从句",
        "formula_zh": "There is no doubt that {主题词} plays a crucial role in {某方面}.",
        "pattern_en": "Definitely no one can deny the fact that {主题词} plays a crucial role in {某方面}.",
        "candidates_en": [
            "There is no doubt that ... / Nobody can deny that ...",
            "We cannot ignore the fact that ...",
            "We must acknowledge the fact that ...",
            "An increasing number of people are beginning to realize that ...",
            "Arising number of individuals are coming to the realization that ...",
            "It has been widely accepted / reported that ...",
            "It is well / commonly / universally known that ...",
            "It is generally agreed that ...",
            "It is widely believed that ...",
        ],
        "relation_zh": "主语从句（it 作形式主语放句首防头重脚轻）/ 宾语从句（作宾语）/ 同位语从句（解释前面的名词）——三者作用都是拉长句子，任选三个待选句记住即可，不必纠结语法。",
    },
    {
        "key": "plan4_inversion",
        "name_zh": "方案四 · not only ... but also ... 倒装",
        "formula_zh": "Not only does {主题词} increase {某方面}, but it also enables them to {某方面}.",
        "pattern_en": "Not only does {主题词} increase {某方面}, but it also enables them to {某方面}.",
        "substitutions_zh": [
            "increase 可替换为 improve / enhance / promote / boost",
            "enable 可替换为 help / allow / encourage / deepen / cultivate / facilitate / indicate / demonstrate",
            "主题词为单数用 does 引导；复数主题词改用 do，but also 后用 their",
        ],
        "note_zh": "适用于意志品质类主题（如 the spirit of perseverance / never giving up）。",
    },
    {
        "key": "plan5_scare",
        "name_zh": "方案五 · 虚拟语气恐吓法（扣帽子、上高度）",
        "formula_zh": "If {主题词} were not {…}, our society would face a serious problem.",
        "pattern_en": "We should be aware that without {主题词}, {某方面} would be seriously undermined.",
        "note_zh": "拿不准扣帽子上高度时应急使用；段尾给出警醒，适用性强。但 2025 英一（家用电器）不适用——家电很难扣帽子上高度。",
    },
    {
        "key": "plan6_contrast",
        "name_zh": "方案六 · 对比论证",
        "formula_zh": "Compared with {B}, {A} can {小方面}, so as to {大方面}.",
        "pattern_en": "Compared with {B}, {A} can {小方面}, so as to {大方面}.",
        "alternative_en": "In contrast to {B}, the advantage of {A} lies in {某方面}.",
        "note_zh": "A 是主要内容、B 是次要内容；「方面」仍取自六大方面。图表作文没有现成对比时可创造对比（如「与室内活动相比，户外活动……」）。",
    },
    {
        "key": "plan7_metaphor",
        "name_zh": "方案七 · 比喻句",
        "formula_zh": "主题词是 {基石 / 桥梁 / 引擎 / 钥匙}, {…}.",
        "pattern_en": "{主题词} is the foundation upon which we build a sustainable future.",
        "variants_en": [
            "{主题词} is the bridge between goals and accomplishments.",
            "{主题词} is the engine that propels personal growth and social progress.",
            "{主题词} is the key that unlocks the door to success.",
            "{主题词} is as essential as a compass, helping us navigate through life's challenges.",
            "{主题词} is as important as a lighthouse, providing guidance in difficult times.",
        ],
        "note_zh": "明喻/暗喻更高级；写不出别硬套，建议背诵仿写两句。可用插入语拉长句子（插在主谓之间）。",
    },
]

# —— 六大方面主题词库（第二段原因分析的「某方面」素材）——
SIX_ASPECTS = [
    {
        "key": "society",
        "name_zh": "社会方面",
        "core_zh": "社会进步 / 社会发展",
        "goals_zh": ["共同富裕 common prosperity", "社会公正 social justice", "人民幸福 happiness of the people",
                     "国家富强 prosperity of the country", "社会和谐 social harmony", "社会凝聚力 social cohesion",
                     "公德心 a sense of public morality", "教育公平 education equity"],
        "ways_zh": ["政策推动 policy-driven", "基础设施建设 infrastructure development", "公共服务 public services",
                    "民生 people's livelihood", "经济发展方式 economic development mode", "消费促进 promote consumption",
                    "市场开拓 expand the market", "就业促进 employment promotion", "可支配收入 disposable income",
                    "快速经济增长 rapid economic growth", "高质量发展 high-quality development"],
        "topics_zh": ["基本医疗保险 basic medical insurance", "养老服务 elderly care services",
                      "社保体系 social security system", "公共卫生安全 public health security",
                      "绿色经济 green economy", "农村振兴 rural revitalization", "经济繁荣 economic prosperity",
                      "持续健康发展 sustained and healthy growth", "社会进步 social progress",
                      "可持续发展 sustainable development", "智慧城市建设 smart city construction",
                      "高端制造 high-end manufacturing"],
    },
    {
        "key": "culture",
        "name_zh": "文化方面",
        "core_zh": "传承 inheritance",
        "goals_zh": ["文化繁荣 cultural prosperity", "文化软实力 cultural soft power", "文化认同 cultural identity",
                     "文化自信 cultural confidence"],
        "ways_zh": ["文化交流 cultural exchange", "数字化保护 digital preservation", "文化保护 cultural protection",
                    "交流方式 means of exchange", "网红营销 influencer marketing", "短视频平台 short video platforms",
                    "人文交流 people-to-people exchange"],
        "topics_zh": ["学习/了解/尊重历史 study / understand / respect history", "享受和学习历史古迹",
                      "组织文化交流展览", "继承和发扬传统文化 inherit and develop traditional culture",
                      "促进文化多样性 promotion of cultural diversity", "拥抱文化多样性 embrace cultural diversity",
                      "尊重不同的风俗 respect different customs", "宽容与相互欣赏 tolerance and mutual appreciation",
                      "开放和包容的态度 open and inclusive attitude", "多元化与包容性 diversity and inclusion"],
    },
    {
        "key": "nature",
        "name_zh": "自然方面",
        "core_zh": "持续 sustainability",
        "goals_zh": ["和谐 harmony", "优美自然环境 beautiful natural environment"],
        "ways_zh": ["保护 protection", "可持续 sustainable development", "绿色转型 green transformation"],
        "topics_zh": ["户外休闲 outdoor recreation", "生态平衡 ecological balance", "宜居环境 liveable environment",
                      "人与自然的联结 connection with nature", "人与自然和谐共生 harmony between humanity and nature",
                      "预防污染 prevent pollution", "改善生态环境 improve ecological environment",
                      "垃圾分类与回收 waste classification and recycling", "绿色出行 green transportation",
                      "碳减排 carbon emissions reduction", "环保意识 environmental awareness",
                      "自然资源保护 natural resource conservation", "维持自然生态平衡 maintain natural ecological balance"],
    },
    {
        "key": "self",
        "name_zh": "个人方面",
        "core_zh": "成长 growth",
        "goals_zh": ["全面成长 all-round development", "自我实现 self-realization", "个人福祉 individual well-being"],
        "ways_zh": ["学习 learning", "健康 health", "提升 improvement"],
        "topics_zh": ["动手能力 hands-on ability", "实践技能 practical skills", "观察力 observational skills",
                      "知识/技巧/能力 knowledge / skill / ability", "终身教育和学习 lifelong education and learning",
                      "培养积极有活力的心态 foster a positive and dynamic mindset", "保持思维敏锐 keep one's mind sharp",
                      "缓解困难 alleviate difficulties", "缓解压力 relieve stress", "工作与生活平衡 work-life balance",
                      "自我保护意识 self-protection awareness", "心理素质 psychological resilience",
                      "生活质量 quality of life", "健康生活方式 healthy lifestyle", "身体和心理健康 physical and mental health",
                      "自我提升 self-improvement", "全面发展 all-round development", "青年发展 youth development",
                      "个人成长 personal growth"],
    },
    {
        "key": "communication",
        "name_zh": "交流方面",
        "core_zh": "沟通 communication",
        "goals_zh": ["和谐 harmony", "理解 understanding"],
        "ways_zh": ["连接 connection", "交流方式 means of communication"],
        "topics_zh": ["弥合沟通鸿沟 bridge communication gaps", "隐私保护 privacy protection", "信息安全 information security",
                      "提高交流效率 promote the efficiency of communication", "促进有效沟通 facilitate effective communication",
                      "交流效率 the efficiency of communication", "有效沟通 effective communication",
                      "减少误解与偏见 reduce misunderstanding and prejudice", "推动社会进步 drive social progress",
                      "增进友谊/亲情 deepen friendship / kinship", "合作共赢 collaborate for win-win outcomes",
                      "建立共识 build consensus", "增进相互理解 enhance mutual understanding",
                      "促进信息共享 facilitate information sharing", "缩短距离 narrow / shorten the distance",
                      "搜集信息 collect / gather information", "建立沟通桥梁 establish communication bridges",
                      "加强人际联系 strengthen interpersonal ties"],
    },
    {
        "key": "technology",
        "name_zh": "科技方面",
        "core_zh": "创新 innovation",
        "goals_zh": ["赋能 empowerment", "创新 innovation"],
        "ways_zh": ["转型 transformation", "产业升级 industrial upgrading", "优化产业结构 optimize the industrial structure",
                    "能源转型 energy transition"],
        "topics_zh": ["智能设备 intelligent / smart devices", "人工智能 artificial intelligence",
                      "新质生产力 new quality productive forces", "数字化转型 digital transformation",
                      "提升创造力与创新能力 enhance creativity and innovation",
                      "创新驱动发展 innovation-driven development", "科技创新 technological innovation"],
    },
]

# —— 三段结构与图表描述公式 ——
PARAGRAPH_FRAME = {
    "second_zh": "通用的第二段：过渡句 + 原因分析（三点原因）",
    "transition_candidates_en": [
        "Three key reasons, from my perspective, account for this phenomenon.",
        "From my perspective, the causes of {主题词} can be summarized as three main aspects.",
        "Several factors contribute to this phenomenon.",
        "A variety of reasons can be cited to account for this phenomenon.",
        "A combination of factors has contributed to the tendency reflected in this chart.",
    ],
    "transition_zh": "图画、图表、文字作文的本质都是议论文，第二段围绕「某事为什么重要 / 带来什么好处 / 为什么发生 / 意味着什么」展开。",
    "third_zh": "通用的第三段：总结全文 + 具体措施 + 畅想未来",
    "third_formulas_zh": [
        "方案一（从句）：It is not difficult to draw the conclusion that enough attention must be paid to {主题词} by ourselves and our universities.",
        "方案一（续）：We should bear in mind that {主题词} is of great importance to {某方面}.",
        "方案二（否定词倒装）：The importance of {主题词} cannot be overstated by {某人}.",
        "方案三：The discussion leads us to the realization that {主题词} is not an option, but a necessity.",
        "方案四：We are faced with the undeniable fact that {主题词} has become {…}.",
    ],
    "third_note_zh": "第三段四套方案任选其一；措施句的「某人」通常是政府、机构、个人或民众。",
    "chart_third_zh": "图表作文第三段可简化为：总结全文 + 趋势预测（应急使用，深度不及建议措施）。",
    "chart_third_formulas_zh": [
        "Based on the above reasons, we can predict that {…}, and this trend is likely to continue in the near future.",
        "Overall, as society keeps moving forward, {主题词} is likely to gain even greater significance in the days to come.",
        "In conclusion, the phenomenon reflected in the chart is bound to continue, and it will keep exerting a positive influence on {某方面}.",
    ],
}

# —— 图表作文第一段：总体描述 + 细节描述 ——
CHART_DESC = {
    "overall_zh": "总体描述＝一句话概括图表四要素：标题、图例、数据、时间。",
    "scenes_zh": [
        {"name_zh": "动态·单方向", "example_zh": "2023 英二 居民健康素养（8.8%→25.4%）",
         "candidates_en": [
             "The line chart above illustrates the changes in {主题词} from {年份} to {年份}, during which it rose steadily.",
             "The period from {年份} to {年份} witnessed a steady rise in {主题词}, as illustrated in the chart.",
             "According to the data given in the chart, the number of {主题词} climbed steadily from {年份} to {年份}.",
         ]},
        {"name_zh": "动态·多方向", "example_zh": "2019 英二 毕业生选择（就业降 / 深造升 / 创业微升）",
         "candidates_en": [
             "The bar chart above illustrates the changes in {主题词} from {年份} to {年份}, among which the rise in {单项} was the most striking.",
             "{主题词} experienced divergent trends from {年份} to {年份}, with {单项} rising most sharply.",
             "As reflected in the chart, {主题词} moved in opposite directions from {年份} to {年份}, with {单项} rising while {另一项} falling.",
         ]},
        {"name_zh": "静态图（占比 / 格局）", "example_zh": "2024 英二 劳动实践课收获（91.3% 等四项）",
         "candidates_en": [
             "The bar chart above presents the distribution of {主题词} in {年份}, with {单项} accounting for the largest share.",
             "The chart above highlights the dominance of {单项} in {主题词}, with it overshadowing all other components.",
             "The chart above reveals a striking disparity in {主题词}, with the proportions ranging from {最低值} to {最高值}.",
         ],
         "note_zh": "记忆 3D：distribution 分布 / dominance 主导 / disparity 差距。仅当第一项远高于其他项时才用 dominance。"},
        {"name_zh": "双图表", "example_zh": "2026 英一 养老机器人（饼图接受度 + 柱状图关注点）",
         "candidates_en": [
             "The chart on the left illustrates {左图主题}, while the chart on the right presents {右图主题}.",
             "The two charts present {总主题}: the pie chart shows {图1内容}, while the bar chart on the right lists {图2内容}.",
             "As for the chart on the right, it shows {右图主题}.",
         ]},
        {"name_zh": "万能场景", "example_zh": "看不懂 / 时间紧 / 没把握时使用",
         "candidates_en": [
             "The chart above shows the changes in {主题词} from {年份} to {年份}.",
             "Some remarkable changes in {主题词} have taken place in the past few years.",
             "The chart above presents {主题词}, offering a clear picture of the overall situation.",
         ]},
    ],
    "detail_zh": "细节描述＝具体到数据变化或占比；动态图与静态图各一套公式。",
    "detail_formulas_zh": [
        "动态图公式 1：{Sth1}. 增长或减少（快速或缓慢地）from {数量} to {数量}.",
        "动态图公式 2：{Sth1}. was {数量} in {年份}, compared with {数量} in {年份}, showing an increase of {数量}（记得带单位 / percentage points）.",
        "动态图公式 3：The number / proportion of {Sth1}. in {年份} was X times that in {年份}.",
        "静态图公式 1：The percentages / proportions of {主题词1}, {主题词2}, {主题词3} account for {X}%, {X}% and {X}% respectively.",
        "静态图公式 2：{主题词} tops the list, at {X}%, followed by {次多主题词} at {X}%.",
    ],
    "detail_note_zh": "静态图只写两项排名，否则篇幅过大、头重脚轻；主语是 percentages/proportions 时谓语用复数 account。",
    "data_lexicon_zh": [
        "缓慢地 slightly / gradually / steadily / modestly；迅速地 sharply / markedly / notably / remarkably / significantly / dramatically",
        "上升 increase / rise / climb / grow；下降 decrease / decline / diminish / shrink / drop / fall",
        "波动 vary / rise and fall / fluctuate；持平 remain flat / stay at / stand at / stabilize",
        "占比 proportion / percentage / share / ratio；对比 ratio（The ratio of A to B was roughly 1 to 2.）",
        "峰值 peak at / reach a peak of / hit a record high；谷值 bottom out at / hit a trough / fall to a low",
        "约数 approximately / roughly / nearly / just over / just under",
        "倍数 A doubled / tripled；A is X times as high as B；A outnumbered B by a large margin",
        "百分点 an increase of X percentage points（区别于 percent）",
    ],
}

# —— 图画作文第一段：图画描述 + 主题阐述 ——
PICTURE_DESC = {
    "method_zh": "分类、拆分、组合法：先拆出「环境 + 基本动作 + 主体 + 主要动作 + 细节」，再按公式组合。",
    "formula_zh": "环境 + 基本动作(do) + 主体，主要动作(doing)，with 细节。",
    "dialogue_zh": "对话型图画：A 说的话 + 关联词 + B 说的话；直接翻译显得低级，优先转述。",
    "caption_zh": "图中或下方出现的一句话 / 标题，大概率就是主题词。",
    "caption_formulas_en": [
        "A profound statement is placed below the picture: {翻译}.",
        "The caption beneath the drawing reads: {翻译}.",
        "Below the drawing, there is a caption which reads: {翻译}.",
    ],
    "center_thought_zh": "主题阐述法：中心思想用「五个字」高度概括（如「传统文化很重要」），再套引出句。",
    "center_thought_formulas_en": [
        "The drawing, undoubtedly, emphasizes the core idea that {主题词} deserves greater attention.",
        "The purpose of the drawing is to remind {某人} that {主题词} is so indispensable that the subject deserves the highest level of attention and consideration.",
        "Simple as the drawing is, it conveys a truth that {某人} should give the highest priority to {主题词}.",
        "It is {主题词} that deserves greater attention.",
        "At no times should we underestimate the significance of {主题词}.",
    ],
    "topic_aggregate_zh": "历年图画作文中心思想汇总：某事很重要。",
    "topics_zh": ["树立榜样很重要", "行动很重要", "孝顺（陪伴）很重要", "拒绝沉溺手机很重要",
                  "乐观（良好的心态）很重要", "选择很重要", "文化交流很重要", "保护环境很重要",
                  "坚持不懈很重要", "文化自信（坚持做自己）很重要"],
}

# —— 文字作文第一段：文字改写 + 表明态度 ——
ESSAY_DESC = {
    "note_zh": "大纲样题尚未考过；文字作文首段无字数限制，比图画/图表更简单。",
    "rewrite_zh": "题干要求两点：表明态度 + 论证观点。第一句改写原文现象，第二句表明作者观点。",
    "rewrite_opinion_en": [
        "The author holds that {作者观点}.",
        "The author believes that {作者观点}.",
        "Therefore, the author holds that {作者观点}.",
        "According to the author, {作者观点}.",
        "In the opinion of the author, {作者观点}.",
    ],
    "attitude_en": [
        "I fully agree with the author's viewpoint.",
        "I share the author's view to a large extent, but I also believe that ...",
        "I strongly disagree with the author's opinion.",
    ],
    "intro_en": [
        "It cannot be denied that {主题词} plays a key role in people's work and life.",
        "It is widely accepted that {主题词}, a strong and positive life attitude, is the key element for individuals to achieve success.",
        "Nowadays, it is well-known that the problem / phenomenon of {主题词} has caused wide concern.",
        "With the rapid advancement of society and technology, {主题词} has become a common phenomenon / problem in our daily lives.",
        "Currently, whether to {选项1} or {选项2} has become a hot topic among people, especially among the young, and heated discussions are on the way.",
    ],
    "note_zh_2": "若改写不出，用上面「引出主题」句式直接起头；题干明确要求同意与否，所以态度句必须有。",
}

# —— 学习安排（素材给出的使用节奏建议）——
STUDY_PLAN = [
    "用一到两周时间，对照视频学习消化例句并仿写。",
    "对照资料套用真题作文，3~5 篇即可发现偏好；建议按「单图画 → 双图画 → 图画+图表 → 静态图 → 动态图 → 双图表 → 文字作文大纲样题」的顺序练习。",
    "把偏好的单词、句型、方案抄写到一张纸上，形成自己独有的大作文模板。",
    "每周练习套用 1~2 次，考前 20 天每天套用一次；考场 20 分钟完成大小作文。",
    "只背模板却不练习等于没掌握；考场默写 10 句左右即可，不必全会拼写。",
]
