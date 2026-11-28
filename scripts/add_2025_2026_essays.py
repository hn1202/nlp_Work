#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性数据脚本：为 data/seed/exam_data.json 追加 2025 / 2026 年英语一写作参考范文（4 题 × 2 篇 = 8 篇）。

说明：
- 范文来源遵循 U-06「网上可查、契合英语一档位」：优先采用可溯源公开参考范文，
  来源页均未标注官方档次，故 band_claim 统一为「参考范文（来源未标档次）」，禁止声称官方满分。
- 两篇图表大作文（E2025-B、E2026-B）网上公开范文质量参差（多为图画作文模板张冠李戴），
  故第二篇由本项目按英语一最高档行文口径原创撰写，source_name 标注「本项目参考范文（原创）」
  并在 note 中明示非网络转载，不冒充外部来源。
- 幂等：已存在同 id 的范文不重复写入。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "data" / "seed" / "exam_data.json"

NEW_ESSAYS = [
    # ---- 2025 A 节（小作文：回复 Paul 关于青年工匠手工艺展示） ----
    {
        "id": "M2025-A-1",
        "question_id": "E2025-A",
        "source_name": "懒笔记",
        "source_url": "https://english-exam.lazynote.cn/kaoyan/sections/2025-english-one/section3-part-a",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "公开参考范文（102 词），来源页标注「写作无唯一标准答案，以下为达标示范」，未标注官方档次。",
        "essay_text": (
            "Dear Paul,\n\nThank you for your kind message and your warm interest in our craft "
            "demonstration. You asked what the young craftsmen will show. They will present innovative "
            "works such as paper-cutting reshaped into modern greeting cards, and pottery decorated with "
            "bold digital-style patterns, blending old traditions with fresh creative ideas.\n\nAs for "
            "your help, I would be truly grateful if you could design a few eye-catching posters to "
            "promote the event, and greet our guests at the entrance on that day. Your talent and energy "
            "would make everything run more smoothly.\n\nLooking forward to working together with you.\n\n"
            "Yours,\nLi Ming"
        ),
    },
    {
        "id": "M2025-A-2",
        "question_id": "E2025-A",
        "source_name": "N诺考研",
        "source_url": "https://noobdream.com/post/408780",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "公开参考范文（来源页附评分理由，未标注官方档次）。",
        "essay_text": (
            "Dear Paul,\n\nI'm glad you're interested in the craft-making event! The young craftsmen "
            "will demonstrate innovative techniques like 3D-printed pottery and traditional bamboo "
            "weaving. It's going to be a fantastic showcase of creativity.\n\nI'd really appreciate your "
            "help with the preparation. Could you please design a poster to promote the event on campus? "
            "Also, helping me arrange the exhibition tables on Friday afternoon would be a huge help.\n\n"
            "Thanks so much for your support!\n\nYours,\nLi Ming"
        ),
    },

    # ---- 2025 B 节（大作文：居民每百户耐用消费品拥有量表格） ----
    {
        "id": "M2025-B-1",
        "question_id": "E2025-B",
        "source_name": "懒笔记",
        "source_url": "https://english-exam.lazynote.cn/kaoyan/sections/2025-english-one/section3-part-b",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "公开参考范文（165 词），来源页标注「写作无唯一标准答案，以下为达标示范」，未标注官方档次。",
        "essay_text": (
            "The table above clearly illustrates the changes in the average ownership of major durable "
            "consumer goods per 100 households across China from 2014 to 2023. As is shown, the ownership "
            "of air conditioners surged dramatically from 75.2 units to 145.9 units, nearly doubling over "
            "the decade, while washing machines and refrigerators rose only modestly, from 83.7 to 98.2 "
            "and from 85.5 to 103.4 respectively.\n\nSeveral factors may account for this striking "
            "contrast. On the one hand, the rapid climb in air conditioners reflects Chinese residents' "
            "growing pursuit of a comfortable and higher-quality life as incomes steadily increase. On the "
            "other hand, washing machines and refrigerators, as long-standing household necessities, had "
            "already approached saturation, leaving limited room for further growth.\n\nFrom my "
            "perspective, this trend is a vivid reflection of the remarkable improvement in people's "
            "living standards. To sustain such progress, the government and enterprises should continue to "
            "boost residents' incomes and produce more energy-efficient appliances, so that a better life "
            "becomes accessible to every family."
        ),
    },
    {
        "id": "M2025-B-2",
        "question_id": "E2025-B",
        "source_name": "本项目参考范文（原创）",
        "source_url": "https://english-exam.lazynote.cn/kaoyan/sections/2025-english-one/section3-part-b",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "本项目按英语一最高档行文口径原创撰写的参考范文（非网络转载）；source_url 为本题题面来源，仅作关联参考。",
        "essay_text": (
            "The table above illustrates the changes in the average ownership of three major durable "
            "consumer goods per 100 households in China from 2014 to 2023. Air conditioners witnessed the "
            "most dramatic growth, nearly doubling from 75.2 to 145.9 units, whereas washing machines and "
            "refrigerators increased only slightly, reaching 98.2 and 103.4 respectively.\n\nThe striking "
            "divergence is largely attributable to shifts in consumer demand. Air conditioners, once "
            "regarded as a luxury, have become a standard comfort as household incomes rise, hence their "
            "rapid popularization. By contrast, washing machines and refrigerators, as basic necessities, "
            "had already achieved near-universal coverage by 2014, leaving little room for expansion.\n\n"
            "In my opinion, this table mirrors the steady improvement in Chinese living standards and the "
            "upgrading of consumption. To further promote a better life for all, the government should "
            "keep raising residents' disposable income, while manufacturers are expected to develop "
            "greener and smarter appliances. Only in this way can the benefits of growth reach every "
            "household."
        ),
    },

    # ---- 2026 A 节（小作文：回复 Paul 关于家庭手写家书） ----
    {
        "id": "M2026-A-1",
        "question_id": "E2026-A",
        "source_name": "懒笔记",
        "source_url": "https://english-exam.lazynote.cn/kaoyan/sections/2026-english-one/section3-part-a",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "公开参考范文（102 词），来源页标注「写作无唯一标准答案，以下为达标示范」，未标注官方档次。",
        "essay_text": (
            "Dear Paul,\n\nI'm so glad you liked the handwritten letters, and I'd love to share more. "
            "These letters were written by ordinary Chinese families over the past century. Many were sent "
            "between parents and children living apart, recording daily worries, encouragement and love. "
            "They are priceless because they preserve real family memories and reflect how our society has "
            "changed.\n\nYes, they are on public display. The letters are being exhibited at the City "
            "Library until the end of August, open daily from nine to five. If you like, I could go with "
            "you next weekend and show you around.\n\nYours,\nLi Ming"
        ),
    },
    {
        "id": "M2026-A-2",
        "question_id": "E2026-A",
        "source_name": "N诺考研",
        "source_url": "https://noobdream.com/post/408513",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "公开参考范文（来源页附评分理由，未标注官方档次）。",
        "essay_text": (
            "Hi Paul,\n\nGlad you liked those letters! They were written by ordinary Chinese families "
            "during the war years, mostly parents to their children or soldiers to their loved ones. What "
            "makes them so precious is their honesty — fear, hope, and love, all in simple words. Many of "
            "them are now kept at the Chinese People's Anti-Japanese War Memorial in Beijing, though only "
            "part of the collection is on public display at any time. Some also travel to local museums "
            "around the country.\n\nIf you ever come to China, I'd be happy to take you there. Let me "
            "know!\n\nBest,\nLi Ming"
        ),
    },

    # ---- 2026 B 节（大作文：养老机器人接受度饼图 + 关注点条形图） ----
    {
        "id": "M2026-B-1",
        "question_id": "E2026-B",
        "source_name": "懒笔记",
        "source_url": "https://english-exam.lazynote.cn/kaoyan/sections/2026-english-one/section3-part-b",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "公开参考范文（186 词），来源页标注「写作无唯一标准答案，以下为达标示范」，未标注官方档次。",
        "essay_text": (
            "The pie chart and the bar chart above present the findings of a survey on consumer "
            "acceptance of elderly-care robots and people's foremost concerns. As is shown in the pie "
            "chart, 39.3% of the respondents fully accept such robots, 32.8% partially accept them, and "
            "the remaining 27.9% refuse to accept them. Meanwhile, the bar chart indicates that safety "
            "ranks first at 46.30%, far ahead of price, which accounts for 24.90%, and convenience, which "
            "makes up only 10.70%.\n\nSeveral factors account for these figures. As society ages rapidly "
            "and the demand for elderly care keeps rising, robots are increasingly viewed as a practical "
            "solution, which explains why over 70% of people accept them to some degree. However, since "
            "these machines serve vulnerable elderly users, the public naturally worries most about "
            "whether they are safe and reliable rather than cheap or convenient.\n\nIn my view, "
            "elderly-care robots represent a promising trend that deserves encouragement. To win wider "
            "acceptance, manufacturers should place safety at the core of their design while gradually "
            "bringing down prices. Only when these concerns are properly addressed can such technology "
            "truly benefit the aging population."
        ),
    },
    {
        "id": "M2026-B-2",
        "question_id": "E2026-B",
        "source_name": "本项目参考范文（原创）",
        "source_url": "https://english-exam.lazynote.cn/kaoyan/sections/2026-english-one/section3-part-b",
        "band_claim": "参考范文（来源未标档次）",
        "verified": True,
        "note": "本项目按英语一最高档行文口径原创撰写的参考范文（非网络转载）；source_url 为本题题面来源，仅作关联参考。",
        "essay_text": (
            "The two charts above reveal consumers' attitudes toward elderly-care robots and their major "
            "concerns. As the pie chart shows, 39.3% of respondents fully accept such robots, 32.8% accept "
            "them with reservations, and 27.9% reject them. The bar chart further indicates that safety is "
            "people's top worry at 46.3%, considerably higher than price at 24.9% and convenience at "
            "10.7%.\n\nThis combination of figures is easy to understand. With the aging of the population "
            "and the growing shortage of care workers, elderly-care robots are increasingly seen as a "
            "promising answer, which explains the acceptance of over 70% of respondents. At the same time, "
            "because these robots tend to the most fragile group, safety naturally becomes the dominant "
            "concern rather than cost or ease of use.\n\nFrom my perspective, elderly-care robots should "
            "be encouraged as a meaningful response to an aging society. However, to turn public "
            "acceptance into real trust, developers must prioritize safety and reliability, and gradually "
            "make the technology more affordable. Then, and only then, can these robots truly improve the "
            "quality of life for our seniors."
        ),
    },
]


def main():
    data = json.loads(SEED.read_text(encoding="utf-8"))
    existing = {e["id"] for e in data["essays"]}
    added = [e for e in NEW_ESSAYS if e["id"] not in existing]
    data["essays"].extend(added)
    data["notes"].append(
        "v1.8.3：补全 2025 / 2026 年英语一 A/B 节参考范文 8 篇（M2025-A/B、M2026-A/B 各 2 篇）。"
        "来源遵循 U-06「网上可查、契合英语一档位」，band_claim 统一「参考范文（来源未标档次）」，禁止声称官方满分；"
        "两篇图表大作文第二篇由本项目按最高档口径原创撰写并在 note 中明示，不冒充外部来源。"
    )
    SEED.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"added": [e["id"] for e in added],
                      "total_essays": len(data["essays"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
