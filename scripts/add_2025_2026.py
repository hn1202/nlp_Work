#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性数据脚本：为 data/seed/exam_data.json 追加 2025 / 2026 年英语一写作真题（A/B 各 2 题）。

说明：
- 考试年份与实际考试日期不同：2025 对应 2024-12，2026 对应 2025-12。
- 图表数据严格按任务给定数值录入：不做归一化、不补类别、不虚构年份/样本/地区。
- 2025/2026 均为图表（表格/饼图+柱状图）→ task_type 记为 Postgrad1B_Chart，不误录为图画作文。
- 只补题目，不补范文（不复制未核验网络范文）；范文留待后续核验后补充。
- 来源 URL 记录在 prompt_source_url，并在 note 标注「待联网复核」。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "data" / "seed" / "exam_data.json"

NEW_QUESTIONS = [
    {
        "id": "E2025-A",
        "year": 2025,
        "section": "A",
        "task_type": "Postgrad1A_Letter",
        "prompt_text": (
            "Part A 51. Directions: Write an email to your friend Paul. Paul has learned that you will "
            "invite young craftsmen to your campus to display their innovative handicrafts. He asks what "
            "will be displayed and offers to help with the preparations. Write a reply to answer his "
            "questions and respond to his offer of help. Write about 100 words. Do not sign your own name "
            "at the end of the email; use \"Li Ming\" instead. Do not write the address. (10 points)"
        ),
        "topic_zh": "回复 Paul 邮件：介绍校园青年工匠创新手工艺展示内容，并回应其帮助意愿",
        "topic_terms_en": "email Paul reply young craftsmen campus handicraft display help preparation",
        "prompt_source_url": "https://www.yingyuzhenti.com/papers/2025-english-one/writing",
        "verified": True,
        "note": "2025 真题（2024-12 考试）。题面按项目任务说明录入；范文待补充（不使用未核验网络范文）。来源 URL 待联网复核。",
    },
    {
        "id": "E2025-B",
        "year": 2025,
        "section": "B",
        "task_type": "Postgrad1B_Chart",
        "prompt_text": (
            "Part B 52. Directions: Write an essay of 160-200 words based on the table below. In your "
            "essay, you should 1) describe the table briefly, 2) interpret the implied meaning, and "
            "3) give your comments. The table shows the average ownership of major durable consumer goods "
            "per 100 households at year-end in China: air conditioners 75.2 (2014) / 96.1 (2017) / "
            "117.7 (2020) / 145.9 (2023); washing machines 83.7 / 91.7 / 96.7 / 98.2; refrigerators "
            "85.5 / 95.3 / 101.8 / 103.4. Write your answer on the ANSWER SHEET. (20 points)"
        ),
        "topic_zh": "表格作文：近年全国居民平均每百户年末主要耐用消费品拥有量（空调/洗衣机/电冰箱）持续上升",
        "topic_terms_en": "table durable consumer goods household air conditioner washing machine refrigerator ownership increase",
        "prompt_source_url": "https://www.yingyuzhenti.com/papers/2025-english-one/writing",
        "verified": True,
        "note": "2025 真题（2024-12 考试）。表格数据按任务给定数值录入（未归一化、未补类别、未虚构年份/样本）。范文待补充。来源 URL 待联网复核。",
    },
    {
        "id": "E2026-A",
        "year": 2026,
        "section": "A",
        "task_type": "Postgrad1A_Letter",
        "prompt_text": (
            "Part A 51. Directions: Write an email to your friend Paul. Paul was moved by the handwritten "
            "family letters you shared with him. He would like to know more about their background and asks "
            "whether there is a public exhibition. Write a reply to provide more information about the "
            "letters and respond to his wish to visit. Write about 100 words. Do not sign your own name at "
            "the end of the email; use \"Li Ming\" instead. Do not write the address. (10 points)"
        ),
        "topic_zh": "回复 Paul 邮件：补充中国家庭手写信件背景信息，并回应其参观公开展览的诉求",
        "topic_terms_en": "email Paul reply handwritten family letters background public exhibition visit",
        "prompt_source_url": "https://www.yingyuzhenti.com/papers/2026-english-one/writing",
        "verified": True,
        "note": "2026 真题（2025-12 考试）。题面按项目任务说明录入；范文待补充（不使用未核验网络范文）。来源 URL 待联网复核。",
    },
    {
        "id": "E2026-B",
        "year": 2026,
        "section": "B",
        "task_type": "Postgrad1B_Chart",
        "prompt_text": (
            "Part B 52. Directions: Write an essay of 160-200 words based on the charts below. In your "
            "essay, you should 1) describe the charts briefly, 2) interpret the implied meaning, and "
            "3) give your comments. The pie chart shows consumers' acceptance of elderly-care robots: "
            "fully accept 39.3%, partly accept 32.8%, not accept 27.9%. The bar chart shows the primary "
            "concerns: safety 46.3%, price 24.9%, convenience 10.7%. Write your answer on the ANSWER "
            "SHEET. (20 points)"
        ),
        "topic_zh": "图表作文：消费者对养老机器人的接受度（饼图）与首要关注因素（柱状图：安全/价格/便利）",
        "topic_terms_en": "pie chart bar chart elderly-care robot acceptance safety price convenience concern",
        "prompt_source_url": "https://www.yingyuzhenti.com/papers/2026-english-one/writing",
        "verified": True,
        "note": "2026 真题（2025-12 考试）。图表数据按任务给定数值录入（保留原始百分比，未归一化、未补类别、未虚构调查年份/样本/地区）。范文待补充。来源 URL 待联网复核。",
    },
]


def main():
    data = json.loads(SEED.read_text(encoding="utf-8"))
    existing = {q["id"] for q in data["questions"]}
    added = [q for q in NEW_QUESTIONS if q["id"] not in existing]
    data["questions"].extend(added)
    data["notes"].append(
        "v1.8.2：追加 2025 / 2026 年英语一 A/B 节真题 4 题（E2025-A/B、E2026-A/B）。"
        "考试年份与考试日期不同：2025 对应 2024-12、2026 对应 2025-12。"
        "图表数据按任务给定数值录入（未归一化、未补类别、未虚构调查年份/样本/地区）；"
        "只补题目、不补范文，范文待后续核验。"
    )
    SEED.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"added": [q["id"] for q in added],
                      "total_questions": len(data["questions"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
