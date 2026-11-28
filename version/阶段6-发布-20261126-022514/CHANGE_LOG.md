# CHANGE_LOG

本文件记录项目每次「需求改动 + prompt 变更」的版本历史，遵循 §8 变更协议：递增版本、记录 expected_regressions、跑回归，失败回滚。

## v1.7.0 — 2026-11-26 · 工作台渐进式升级（阶段 1–6）

**改动范围（非 prompt 正文变更）**：全局 UI 设计系统、左右分屏工作流、模板构建器重构、错误→复练闭环、范文拆解与学习仪表盘、文档与发布。

- 阶段 1 全局 UI 设计系统：design tokens + 字号分级（小/标准/大）+ 浅/深主题 + 低饱和绿色主色；正文 16px、编辑器 17px、辅助 ≥13px；偏好持久化到 localStorage。
- 阶段 2 左右分屏：`split` 布局组件（可拖拽分隔线，移动端自动叠放）；作文批改左表单右反馈、模板构建左槽位右预览；作文草稿自动保存（localStorage）+ 词数实时统计；错误列表点击定位原文。
- 阶段 3 模板构建器：`template_custom` 表 + `/api/templates/custom` CRUD + `/api/templates/adapt`；槽位含 purpose/paragraph/instruction/applicability/shared_scope/current_text/variables/candidate；题型变体下共用位同步、专属位隔离；候选分层、体检（error/warning/suggestion）、保存/版本/载入。
- 阶段 4 复练闭环：`/api/drill` 从真实错误生成改错/连接词微练习，`/api/drill/submit` 记录掌握状态，`/api/drill/history` 复练历史。
- 阶段 5 范文拆解与仪表盘：`/api/essays/<id>/deconstruct` 按段落/句子功能/衔接词拆解（只读）；`/api/dashboard` 训练篇数/完成率/常见错误/待复习/最近活动。
- 阶段 6 文档与发布：本文件、README、权威规格、项目总览更新；数据库备份回滚步骤见 `version/`。

**expected_regressions（本版本回归关注点）**：
1. F3 A→B→C 串行与 HALT 不变量未被 UI/分屏改动破坏（`scripts/regression.py`）。
2. 范文全文只读、band_claim「参考范文（来源未标档次）」不被拆解功能破坏。
3. 题库 40/范文 80/主题 100/模板 40 计数不变；旧数据（submissions/practice_attempts/expression_tags）可读、可导出/导入。
4. api_key 留痕脱敏、POST 原文留痕不变。

**验证**：`regression.py` 8/8、`self_test.py` 58/58、需求 18/18、`py_compile` + `node --check` + JSON 校验全通过。

## v1.6.0 — 2026-11-26 · 模版库升级与句型库迁移

- 表达框架 → 模版库（常见高级表达 / 模版构建 / 表达自测）；错题本迁入弱项归纳。
- 新增 `data/sentence_bank.json`（84 句型 + 22 构建块，来源 DeepSeek 对话 + `作文/` 模板 PDF）；`/api/sentence-bank`。
- 验证：regression 8/8、self_test 50/50、需求 12/12。

## v1.5.0 — 2026-11-26 · 审批修复、标注复盘、关键描述自测、便携版

- STAGE_A 相关性改按 `topic_terms_en` 判定（修复 2019 切题作文误判偏题）；标注式复盘；`key_descriptions` 关键描述自测；单文件便携 HTML。
- 验证：regression 8/8、self_test 50/50、需求 12/12（当轮）。

## v1.4.0 — 2026-11-25 · 体验优化与自检闭环

- 全前端美化、8 个独立指引页、题目范文弹窗对比、表达标签库/错题本/翻译自测、self-test skill。
- 验证：regression 8/8、self_test 35/35。

## v1.3.0 — 2026-11-25 · 接入 DeepSeek

- 三阶段批改/弱项/点评/标签/自测接入 DeepSeek；repair_stage_a/b/c 归一器。

## v1.2.0 — 2026-11-23 · 本地网页 + SQLite

- 交付形态转为「对话式 Agent 规格 + 本地网页应用 + SQLite」。

## v1.0.0 / v1.1.0 — 2026-11-23 · 初版规格

- PG1-WRITING-TOOL-SPEC 初版与修订。
