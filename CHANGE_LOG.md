# CHANGE_LOG

本文件记录项目每次「需求改动 + prompt 变更」的版本历史，遵循 §8 变更协议：递增版本、记录 expected_regressions、跑回归，失败回滚。

## v2.20.0 — 2026-11-30 · Planner 2.0 补齐（导航栈/提纲编辑/插入笔记/内容质量）

**改动范围（补齐五项需求缺口，不改 F3 批改评分/评审提示词）**：

- **导航来源栈**：`navStack` 支持多层连续返回（构思→我的作文→作文编辑→逐层返回）；我的作文/我的提纲/写作页返回按钮使用栈弹出，记录进入来源（构思/首页/我的作文）。
- **提纲编辑**：我的提纲管理页新增「编辑」（更新原记录）+「另存为新提纲」。
- **插入构思笔记**：写作参考中心新增「构思笔记」文本框，提纲可「插入笔记」（不覆盖正文）。
- **内容构思质量升级**：directions/framework prompt 升级到 IELTS 7.5 论证深度（分论点→原因机制→例证→与中心联系），44 题预生成数据后台重新生成中。
- 版本 app 2.19.0 → 2.20.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`self_test.py --no-llm` 78/78 + 27/27；JS 语法检查通过。

## v2.19.0 — 2026-11-30 · 写作构思与写作工作台体验闭环升级（Planner 2.0）

**改动范围（提纲库、参考中心、步骤修复，不改 F3 批改评分/评审提示词）**：

- **步骤跳步修复**：`openPlanner` 换题时重置到第一步，同一题再次进入才恢复离开前步骤，杜绝「从第一步自动跳第三步」。
- **独立提纲库**：新增 `essay_outlines` 表（year/essay_type/name/outline_content/source_question_id，幂等迁移）+ `/api/outlines` CRUD（年份范围 2005-2026、类型 A/B、名称/内容非空校验）；「我的提纲」管理页（搜索/年份/类型筛选/查看/复制/删除）+ 构思第三步「保存提纲」面板（年份+类型+名称三标签）。
- **写作参考中心**：写作工作台右栏新增「历年真题参考」（年份/大小作文/审题-构思切换，读本地预生成数据）+「我的提纲」列表。
- 版本 app 2.18.0 → 2.19.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`self_test.py --no-llm` 78/78 + 27/27；outlines CRUD smoke 通过（创建/更新/列表/筛选/无效年份 400）。

## v2.18.0 — 2026-11-30 · 使用指引模块全面重构

**改动范围（使用指引信息架构/内容/布局重构，不改业务模块/API/数据表）**：

- **8 页指引重写**：按「学习路线 → 真题库与审题 → 作文批改 → 范文对比 → 弱项归纳 → 模版库 → 写作练习 → 设置与数据管理」重新组织，每页统一结构（价值/解决什么问题/适合场景/操作步骤/结果理解/注意事项/练习任务）。
- **问题导向入口**：指引中心新增「你现在遇到了什么问题」区域，7 个真实问题直达对应指引页或功能入口。
- **左右分屏**：指引详情左章节导航 + 右内容块，窄屏单列；章节锚点、上一页/下一页、进入实际功能入口。
- **清除废弃说明**：移除模考复盘、独立表达自测、三段式框架等已删除/已迁移功能说明。
- 版本 app 2.17.0 → 2.18.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`self_test.py --no-llm` 78/78 + 27/27；JS 语法检查通过。

## v2.17.0 — 2026-11-30 · 首页重构 + 写作构思入口优化 + 作文保存机制统一

**改动范围（首页产品级重构、构思入口、作文保存统一，不改 F3 批改评分/评审提示词）**：

- **写作构思入口**：「进入写作」移到构思页标题区右上角（与「我的作文」同行，主操作样式），删除底部重复按钮。
- **首页全面重构**：从功能展示 Dashboard 转为「写作学习控制台」——① Hero（持续写作·稳步升档）② 今日行动（根据真实草稿/待批改动态）③ 学习数据概览（累计/未完成草稿/待批改/已批改）④ 继续写作（仅展示 `writing` 草稿，标题/日期/年份/类型/未完成标识，点击恢复）⑤ 写作能力与弱项 ⑥ 写作训练路径（四步流程）。
- **作文保存机制统一**：`/api/analyze` 无 `draft_id` 时自动统一保存为 `essay_draft`，直接批改入口与构思写作入口进入同一套作文管理；`/api/dashboard` 增加 `essay_*` 统计与 `recent_writing`。
- 版本 app 2.16.0 → 2.17.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；dashboard essay 统计 smoke 通过。

## v2.16.0 — 2026-11-30 · 写作工作台第二轮优化（导航/保存状态/批改流程彻底闭环）

**改动范围（修复返回逻辑、保存反馈、状态选择、去批改，不改 F3 批改评分/评审提示词）**：

- **返回逻辑修复**：`writingReturnTo` 记录进入来源（写作构思/我的作文），返回前先保存未保存修改，回到正确来源而非硬编码真题首页。
- **状态选择器**：新增「仅草稿未完成(writing)/已完成未批改(pending)」分段控件；`completed`（已批改）由系统判定，用户不可手动选择。
- **保存反馈**：保存按钮明确「正在保存 → 已保存 HH:mm:ss / 保存失败原因」，自动/手动/保存退出共用同一 Promise 队列，状态不被自动保存意外覆盖。
- **去批改修复**：使用当前真题选择器（非 plannerState 残留），先保存草稿再进入批改页回填，增加状态提示。
- **状态区分**：作文业务状态（writing/pending/completed）与操作执行状态（正在保存/正在批改）分离。
- 版本 app 2.15.0 → 2.16.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；状态机全流转 smoke 通过。

## v2.15.0 — 2026-11-30 · 写作工作台功能闭环优化

**改动范围（写作工作台状态机、作文信息关联、我的作文入口，不改 F3 批改评分/评审提示词）**：

- **作文状态机重构**：`draft/completed/reviewed` → `writing/pending/reviewing/completed`。新建/编辑=writing，提交批改=pending，批改 A/B/C 全成功=completed，HALT/失败回退 pending，修改已批改作文=writing。
- **保存竞态处理**：保存改用 Promise 队列串行化，较早保存不覆盖较新内容；自动/手动保存共用同一逻辑，状态明确反馈（保存中/已保存/失败）。
- **作文信息栏**：正式写作页编辑区上方新增年份/作文类型/真题选择（支持自由练习），从真题/构思进入自动传递，重新打开恢复原信息。
- **我的作文入口**：上移到写作构思页右上角（与审题定位/内容构思/提纲整理平级），删除提纲底部旧入口。
- 版本 app 2.14.0 → 2.15.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；状态机全流转 smoke 通过（writing→pending→completed→writing，submission_id 正确回写）。

## v2.14.0 — 2026-11-30 · 真题构思本地化 + 作文写作闭环（第二阶段）

**改动范围（写作构思本地化 + 完整作文练习闭环，不改 F3 批改评分/评审提示词）**：

- **构思本地化**：新增 `scripts/precompute_writing_planner.py` 批量预生成 44 道真题 F1/A/B/C 构思到 `data/writing_planner/`（断点续跑、单题重生成、结构校验、任务报告）；`GET /api/planner/precomputed` 与前端审题/方向/框架/逐句**本地优先读取**，缺失才回退实时生成。
- **作文写作工作台**：新增 `#page-writing`（左编辑区 + 右题目/构思参考，可折叠，词数统计、自动保存防抖、手动保存、保存并退出、提交批改回填）。
- **作文草稿持久化**：新增 `essay_drafts` 表（幂等迁移，`latest_submission_id`/`latest_reviewed_content_hash` 支持批改关联）；`GET/POST /api/essay-drafts` + `/api/essay-drafts/delete`，普通保存更新同一条记录。
- **我的作文管理**：新增 `#page-myessays`（列表/搜索/状态/节次筛选/继续编辑/删除，状态三色：草稿-琥珀/待批改-蓝/已批改-绿）。
- **批改闭环**：写作工作台「提交批改」携带 `draft_id`，完整批改成功后自动回写 `submission_id` + 状态「已完成批改」；正文修改后自动恢复「待批改」。
- 版本 app 2.13.0 → 2.14.0。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`tests/test_ui_contract.py` 5/5；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；批改关联闭环 smoke 通过（submission_id 正确回写）。

## v2.13.0 — 2026-11-30 · 写作构思工作台（Writing Planner）

**改动范围（新增写作构思工作台，不影响 F3 批改/范文对比/弱项归纳/评审提示词）**：

- 新增 `app/planner.py`：独立构思逻辑（审题/方向/框架/逐句/体检），`PLANNER_PROMPT_VER 1.0.0` 与评审 prompt 完全隔离；LLM 生成 + 本地规则回退。
- 新增 API：`GET /api/planner/topic`、`POST /api/planner/directions`、`POST /api/planner/framework`、`POST /api/planner/sentences`、`GET/POST /api/planner/draft`、`POST /api/planner/check`（均校验 question_id）。
- 新增 `planner_drafts` 表（schema 2→3），幂等迁移，不清理既有数据。
- F7 真题详情新增「写作构思 / Writing Planner」入口；工作台三步（审题定位→内容构思→提纲整理）。
- 大作文（图画/图表/文字观点）与小作文（书信/通知）分流；模式 A 自主构思 + 模式 B 框架参考；C 右侧抽屉逐句英文参考（按需生成+段落缓存+来源标记）；提纲编辑/体检/保存/复制。
- 版本 app 2.12.0 → 2.13.0；schema 2 → 3。

**expected_regressions**：
1. 作文批改/范文对比/弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. self_test 78/78 + regression 8/8 无退化。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`tests/test_ui_contract.py` 5/5；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过。Batch 1-6 独立 commit：`430dcda`/`cbeeefb`/`83da4b4`/`6e1aa1a`/`d7a1561`。

## v2.12.0 — 2026-11-28 · 核心页面布局重构（UI 深度升级）

**改动范围（纯前端 UI 布局/交互重构，不改后端业务/数据/接口/评审提示词）**：

- **作文批改结果**：长卡片堆叠 → 「总评条 + 分段 tab」（错误诊断 / 升档路径）。
- **首页**：今日目标 + 智能洞察 → 横向「行动工作台条」。
- **范文对比**：评分依据 + 差距洞察 → 顶部「分析条」（档次+差距+结构+可迁移，rubric 折叠）。
- **范文拆解**：从只列句子升级为「结构点评 + 亮点表达 + 段落功能 + 可迁移写法」有效分析。
- **弱项归纳**：核心结论 insight-card → 横向「结论条」。
- **模板构建器**：双栏 → 「组件库 + 编辑区 + 预览」三栏。
- **模版库**：常见高级表达三子模块（大作文/小作文/通用句型）→ 分类栏切换；新增标签搜索。
- **写作练习**：反馈「通过/改写」状态色。
- 版本 app 2.11.0 → 2.12.0；便携版重建对齐 2.12.0。

**expected_regressions**：
1. A→B→C 批改、范文对比、弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 各页面 ID 引用完整（ui_contract_check 6/6）。
3. 便携版重建后数据与版本对齐。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过。归档 `version/v2.12.0-20261128-210008-ui-layout-redesign/`。

## v2.11.0 — 2026-11-28 · 范文迁移可应用 + 首页行动工作台（Phase 4+5）

**改动范围（纯前端增强，不改业务/数据/接口/评审提示词）**：

- **范文对比**：范文亮点升级为「可迁移表达」卡片（表达 + 策略 + 用法 + 一键复制），配合既有 `transfer_items`（局部仿写）强化「可应用性」。
- **首页工作台**：智能洞察卡新增「待复练 N 项」提示（从 `skill_states` 聚合 status≠mastered），一键「去复练」。
- 版本 app 2.10.0 → 2.11.0；便携版重建对齐 2.11.0。

**expected_regressions**：
1. 范文对比/首页洞察数据口径不变，仅展示增强。
2. 复制按钮仅调用 `navigator.clipboard`，无接口/数据改动。
3. 便携版重建后数据与版本对齐。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过。归档 `version/v2.11.0-20261128-174059-phase45-learning-ux/`。

## v2.10.0 — 2026-11-28 · 修改任务闭环（revision_tasks 接入）

**改动范围（服务端 revision_tasks 读写 + 前端弱项页待办展示，不改 A→B→C 批改不变量）**：

- **服务端**：`write_r1_learning_records` 批改双写时从错误自动生成 `revision_tasks`（pending 修改任务）；`/api/weakness` 返回待办 `revision_tasks`；新增 `POST /api/revision-tasks/complete` 标记完成。
- **前端弱项页**：新增「待办修改任务」列表（原句 + 建议 + 一键完成）。
- 版本 app 2.9.0 → 2.10.0；便携版重建对齐 2.10.0。

**expected_regressions**：
1. A→B→C 批改、范文对比、弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. revision_tasks 生成为「尽力而为」不阻断批改主流程。
3. 便携版重建后数据与版本对齐。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过。归档 `version/v2.10.0-20261128-173625-revision-tasks/`。

## v2.9.0 — 2026-11-28 · 学习闭环 MVP（批改→弱项→复练→掌握验证）

**改动范围（服务端学习数据链路 + 前端弱项展示，不改 A→B→C 批改不变量）**：

- **服务端**：新增 `sync_skill_states()`（从 error_instances 聚合 canonical_type → 更新 skill_states 的 priority/evidence_count）与 `record_review_event()`（复练写 review_events + 更新 skill_states 掌握状态）。
- **`/api/weakness`**：调用 sync_skill_states，返回 `skill_states`（待复练/掌握状态列表）。
- **`/api/drill/submit`**：复练提交后写 review_events + 更新 skill_states。
- **前端弱项页**：新增「掌握状态（按复练证据更新）」列表（状态徽章 + 证据次数 + 最近结果）。
- 版本 app 2.8.0 → 2.9.0；便携版由 `build_portable.py` 重建对齐 2.9.0。

**expected_regressions**：
1. A→B→C 批改、范文对比、弱项归纳三核心功能不变（test_file 三模块 5 篇）。
2. 新增 skill_states/review_events 写入为「尽力而为」不阻断主流程（try/except 隔离）。
3. 便携版重建后数据与版本对齐。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；`/api/weakness` 实测返回 skill_states（9 项）。归档 `version/v2.9.0-20261128-172524-learning-loop-mvp/`。

## v2.8.0 — 2026-11-28 · 侧栏折叠（sidebar-collapse）

**改动范围（纯前端 UI/交互，不改业务/数据/接口/评审提示词）**：

- 侧栏 `.sidebar` 增加折叠按钮（brand 区右上「«」）；折叠后 `.main` 全宽，释放横向空间。
- 折叠状态持久化到 `localStorage.wb_sidebar_collapsed`，刷新后恢复；折叠时 topbar 显示「☰ 展开侧栏」按钮。
- 移动端（≤900px）侧栏本为横向导航，不受折叠影响。
- 版本 app 2.7.2 → 2.8.0；便携版由 `build_portable.py` 重新生成对齐 2.8.0。

**expected_regressions**：
1. 侧栏展开态默认不变（首次无 localStorage 时折叠按钮不改变原有布局）。
2. 导航/四季主题/页面切换不受折叠影响。
3. 便携版重建后数据与版本对齐（44 题/88 范文/81 句型等）。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；便携版重建 2.8.0（1375KB，44 题/88 范文/134 关键描述/427 题库练习/81 句型）。归档 `version/v2.8.0-20261128-170913-sidebar-collapse/`。

## v2.7.2 — 2026-11-28 · 模版构建迁移为独立页面（信息架构与布局重构）

**改动范围（纯前端 SPA 页面重构，不改 data/server/数据库/评审提示词）**：

- **新增顶层 page-builder**：导航「训练」组新增 `data-page="builder"`「模版构建」；`TITLES.builder` + `navigate('builder')` 分支（沿用现有 navigate，无第二套路由）。
- **构建器 DOM 迁移**：`ktab-build` 从模版库迁入 `page-builder`，全部 `build-*` ID 保持不变且全项目唯一；模版库只保留「常见高级表达 / 模板逻辑」两个页签，原「模版构建」位置改为 `data-goto="builder"` 页面入口。
- **布局重设计**：顶部「返回模版库」+「我的模板」管理面板（build-name/save/new/versions/restore/reset 同面板）；横向结构控制条（build-section/build-variant/build-steps）；主区两列（builder-main 选择编辑 + builder-preview sticky 预览，build-copy 移入预览区）；左列候选「段落骨架 + 高级表达积累」并排（`.builder-candidates`）再编辑框。
- **状态兼容**：`buildInitialized` 幂等标志 + `loadBuildPage()`，离开返回只刷新模板列表并重渲染、不重置草稿；首次/载入/新建/重置仍走各自逻辑。
- **响应式**：≥1280px 双列；901–1279px 单列；≤900px 候选面板上下排列。沿用既有 tokens 适配四季/深浅/字号。
- **测试同步**：`test_template_builder.js` 新增 page-builder 唯一/入口/导航声明/两栏/响应式/幂等草稿/重置清空探针；`self_test.py` 的「模版库三子功能」「错题本迁入弱项」「模版构建器」断言同步新结构。

**expected_regressions**：

1. 构建器六类题型、每段候选筛选、骨架/表达选中态、题型草稿、格式预览、保存变量、历史版本均保留（`test_template_builder.js` 52 断言、`test_template_builder_api.py` 全绿）。
2. 模版库「常见高级表达 / 模板逻辑」两页签不受影响；句型库、模板逻辑分区保留。
3. 其他页面共用的 `.workbench`/`.wb-pane` 样式未改动（本轮仅新增 builder-* 布局）。

**验证**：`node --check`、`test_template_builder.js` PASS、`test_template_builder_api.py` PASS、`regression.py` 8/8、`ui_contract_check.py` 6/6、`tests/test_ui_contract.py` 5/5、`self_test.py --no-llm` 78/78 + 27/27、`test_with_test_file.py` 三模块 5 篇全通过；便携版重建对齐 v2.7.2。归档 `version/v2.7.2-20261128-161500-builder-page/`，改动前备份 `version/v2.7.2-pre-20261128-161437/`。

**补充修复（同 change_id，用户即时反馈）**：① 模版库「常见高级表达」分类导航/筛选栏不显示——根因是构建器迁独立页后先进入「模版构建」会提前加载 `sentenceBank`，使 `loadKnowledge` 跳过 `spRenderNav/renderSentencePatterns`；修复为每次进入模版库都渲染标签云 + 句型库分类导航 + 句型列表。② 实时预览窗口上下长度调大一倍（`.builder-preview .prompt-box` min-height 200→400px）。

## v2.7.1 — 2026-11-28 · 模版构建层级布局与双候选交互统一

**改动范围（builder-ui-clarity，纯 UI/交互优化，内容数据不变）**：

- **三板块层级**：模板结构 / 构建工作区 / 实时预览改为语义 section/aside + 真实流程编号与任务说明；宽屏三栏，≤1500px 结构轨上移且构建/预览双栏，≤1050px 顺序堆叠；预览保持独立校对稿与桌面可见性。
- **双候选统一**：骨架与高级表达共用 `.build-choice` 未选/悬停/focus-visible/is-selected 和 `.build-choice-panel` 原生 details 规范；两类按钮均有 aria-pressed，不再一个实心高亮、另一个只有 hover。
- **状态完整**：新增 expression_by_pos 按段落保存词条选中；选择骨架/手工编辑清理不精确状态；嵌套变量在题型草稿与个人模板中恢复。
- **复用与降耗**：只改 index/style/app 与既有探针；复用设计令牌、step-nav、details、buildState、self-test 和便携版构建器；未读取 PDF、未改内容 JSON、未新增 CSS/JS 文件或 Skill。
- **主报告**：`version/v2.7.1-20261128-154602-builder-ui-clarity/更新报告-v2.7.1-20261128-154602-builder-ui-clarity.md`。

**expected_regressions**：

1. 全部旧元素 ID、API、116 构建块、176 词条、六题型与个人模板保持不变。
2. 中屏/窄屏不再挤压三栏；拖动排序、骨架/表达选择、预览、体检、保存/载入/复制行为保留。
3. 四季×深浅主题仅使用现有令牌，键盘焦点和 aria-pressed 不只靠颜色表达状态。
4. 便携版由 APP_VERSION 重建为 2.7.1，无外部资源残留；本次无截图工具，未声称完成视觉截图验收。

**验证**：真实 JS 探针 45/45（布局/断点/共享状态/aria/草稿嵌套恢复）；`regression.py` 8/8；`ui_contract_check.py` 6/6 + 纯函数 5/5；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 五篇真实作文的批改/范文对比/弱项归纳全通过（实际 LLM）；便携版解析 app=2.7.1、构建块=116、内容版本 3.1。

## v2.7.0 — 2026-11-28 · 高级表达词条归纳接入模版构建

**改动范围（expression-builder-integration，保留 116 骨架与六题型矩阵）**：

- **词条稳定身份**：`expression_notes` schema 3.0→3.1，22 组 176 条表达逐项生成 `EX-<组ID>-<序号>`，原文、翻译、分组和现有标签页不变。
- **语义映射**：新增幂等脚本 `integrate_expression_builder.py`；按 variant+position+strategy 给 96 个现有骨架生成 `expression_refs`，176 词条全部至少映射一次；校验引用有效且禁止跨 A/B 节；Minutes 无专属组时保持为空。`sentence_bank` schema 3.0→3.1。
- **构建器使用**：选中骨架后按原词条分组显示「高级表达积累」折叠面板；点击词条将 []/【】/{} 统一为 ___ 并填入当前段，保存 last_expression_ref/group；旧个人模板无引用时保持原流程。
- **主报告**：`version/v2.7.0-20261128-151934-expression-builder-integration/更新报告-v2.7.0-20261128-151934-expression-builder-integration.md`。

**expected_regressions**：

1. 原 116 构建块 ID、模板文本、六题型 18 单元格数量与旧个人模板保持不变，只新增 expression_refs。
2. 原 176 表达内容和 22 分组不变，只新增稳定 ID；词条映射不错误跨节，Minutes 不强行关联。
3. 点击表达替换当前段属于显式操作；槽位规范化为 ___，仍可编辑、保存、载入和导出。
4. 便携版由统一 APP_VERSION 重建，内嵌词条 ID、映射与新增前端逻辑，无外部资源残留。

**验证**：映射迁移重复运行哈希一致；内容审计 176/176 词条覆盖、96 骨架关联、18 单元格 PASS；JS 探针 37/37（含词条展示/点击/引用/槽位）；`regression.py` 8/8；`ui_contract_check.py` 6/6；`self_test.py --no-llm` 78/78 + 27/27；`test_with_test_file.py` 五篇真实作文的批改/范文对比/弱项归纳全通过（实际 LLM）；便携版解析 app=2.7.0、sentence_bank/expression_notes=3.1、构建块=116。

## v2.6.0 — 2026-11-28 · 模版构建六题型三段候选扩充与可靠构建

**改动范围（template-builder-expansion，保留三栏工作流与旧个人模板）**：

- **内容矩阵**：`sentence_bank` schema 2.1→3.0，`build_blocks` 22→116；Letter/Notice/Minutes/Cartoon/Chart/Text 六题型的 18 个「题型×开头/主体/结尾」单元格均 ≥6 候选，且每格专用候选 ≥4、共享候选 ≤2、策略 ≥4、content_key 唯一；旧 22 个 ID 全保留。
- **资料与来源**：使用 workbuddy-pdf 的 md/md-plain 精准提取四份资料并交叉核对；`1.27` 经 md/txt/md-plain/structure/png 均不可读后，沿用项目专用解码与 playbook，不伪称读取成功。新增幂等迁移 `upgrade_template_builder.py`；98 条 PDF 改编 + 18 条项目原创，全部带定位与 agent_reviewed 状态。
- **可靠构建**：真实 variants 筛选、选中项场景/填充/来源、题型独立草稿、候选 ID/variables 保存与历史版本、六类 format_profile；主体至少两个槽位，应用文格式不计入正文候选。旧个人模板无候选 ID 时按原文载入。
- **确定性验证**：`validate_content.py` 新增矩阵审计；`test_template_builder.js` 33 项真实函数探针；`test_template_builder_api.py` 覆盖 variables、历史版本与清理；self-test 纳入上述检查。
- **主报告**：`version/v2.6.0-20261128-131129-template-builder-expansion/更新报告-v2.6.0-20261128-131129-template-builder-expansion.md`。

**expected_regressions**：

1. 旧 22 个构建块 ID 与个人模板文本保留；旧模板无候选 ID 时按原文载入，不清空。
2. `/api/sentence-bank` 旧字段保留，新字段增量返回；数据库 schema=2、prompt=1.8.0 不变。
3. 题型切换恢复各自草稿，不混用图画/图表或书信/通知格式；候选说明跟随选中项。
4. 便携版由统一 APP_VERSION 重建，内嵌 116 构建块与 variables 运行时，无外部资源残留。

**验证**：内容审计 18 单元格 PASS；迁移重复运行哈希一致；JS 探针 33/33；变量接口 PASS（临时数据已清理）；`regression.py` 8/8；`ui_contract_check.py` 6/6 + 纯函数 5/5；`self_test.py --no-llm` 77/77 检查 + 27/27 需求项；`test_with_test_file.py` 五篇真实作文的批改/范文对比/弱项归纳全通过（实际 LLM）；便携版解析 app=2.6.0、content=3.0、build_blocks=116、format_profiles=6。

## v2.5.2 — 2026-11-28 · 模板库场景化检索与可靠构建（内容校验 + 元信息 + 变体筛选）

**改动范围（knowledge 工作包，保留四子功能与既有分类顺序）**：

- **确定性内容校验器**：新增 `scripts/validate_content.py`（ID 唯一、必填字段、来源完整、槽位合法、骨架关联有效、禁用内容为零），退出码 0=PASS。
- **元信息补齐**：新增 `scripts/upgrade_knowledge_meta.py`（幂等），给 81 句型 + 22 构建块 + 176 表达补 `content_key`（归一化 pattern 指纹，供同骨架关联）/`source_id`/`source_locator`/`status=approved`；构建块补 `variant`（Letter/Notice/Cartoon/Chart）；`sentence_bank` schema 2.0→2.1。
- **构建器变体筛选修复**：前端 `buildBlocks()` 改为按 section + variant 过滤，空结果保留明确空状态。
- 同骨架条目保留原 ID/示例/场景，不按相似文本删除；分类导航仍由既有顺序生成。

**expected_regressions**：

1. 元信息为增量字段（content_key/source_id/source_locator/status/variant），不改变既有字段与 ID。
2. 句型库/表达库展示、收藏、复制、检索逻辑不受影响。
3. 构建器变体筛选在未选 variant 时行为不变（不过滤）。

**验证**：`regression.py` 8/8；`self_test.py --no-llm` 73/73 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；`validate_content.py` PASS。归档 `version/v2.5.2-20261128-024600-knowledge-retrieval/`。

## v2.5.1 — 2026-11-28 · 范文对比内容差距诊断与写法迁移

**改动范围（compare 工作包，三视图保留，新增差距诊断）**：

- `/api/compare` 增加**跨题拒绝**：submission 与 essay 的 question_id 不一致返回 400 `cross_question`。
- 新增 `compare_gap_analysis()` 本地规则函数（不调模型，优先复用已有 review_json）：`content_points`（题目主题词要点覆盖，状态 covered/missing/unknown）、`paragraph_map`（范文段落功能映射，支持一对多/缺失）、`transfer_items`（从已有 review.highlights 提取，含槽位/场景/限制/局部仿写任务）、`priority_actions`（≤3 优先行动）。
- 前端 `renderCompare` 渲染优先行动、内容要点覆盖、可迁移写法（局部仿写）；旧字段全部保留。

**expected_regressions**：

1. `/api/compare` 旧字段（submission/model_essay/rubric_quote/band/evidence/errors/features/my_highlights/model_review/model_highlights）不变，新字段增量返回。
2. 三视图（整篇/段落/拆解）保留；跨题组合从「返回 404/空」升级为明确 400 拒绝。
3. 内容要点/迁移项由本地规则生成，不触发额外模型调用。

**验证**：`regression.py` 8/8；`self_test.py --no-llm` 73/73 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；冒烟：同题 compare 返回 content_points/transfer_items/priority_actions，跨题 400 拒绝。归档 `version/v2.5.1-20261128-024500-compare-transfer/`。

## v2.5.0 — 2026-11-28 · 弱项/错题本规范聚合与代表项筛选

**改动范围（weakness 工作包，不改数据库、不重设计页面）**：

- `app/server.py` 新增 `weakness_ranking(conn)` 确定性只读聚合：复用 `error_canonical()` + `data/error_types.json` 归一，每个规范类型只出现一次、`count`=全部实例数、`raw_types` 保留原始类型、`representative` 代表项（error 优先 → 证据完整 → 时间倒序）；未命中别名独立保留，不跨作文删同 span。
- `/api/weakness`、`/api/error-book`、`/api/dashboard` 弱项汇总统一改走 `weakness_ranking`；模型归纳 `llm_weakness` 返回后按规范键去重回填确定性 count。
- 前端 `loadWeakness` 用返回的 `zh`（规范类型中文）展示，兼容 `etypeZh` 兜底。
- 新增夹具 `scripts/test_weakness_canonical.py`：验证 parallelism/parallel_structure/comparison_parallelism 合并为 1 个「平行结构」词条、count 不变、代表项唯一、原始历史可查。
- `scripts/test_with_test_file.py` 弱项核验改为按 `raw_types` 覆盖比对（适配规范归一）。

**expected_regressions**：

1. 弱项/错题本聚合口径由 raw 改为 canonical，频次总数不变、仅合并展示；历史 raw 数据仍可查。
2. `frequency_ranking` 新增 `raw_types`/`zh`/`representative` 字段，旧字段 `error_type`/`count` 保留。
3. 三模块批改/对比/弱项链路不受影响。

**验证**：`regression.py` 8/8；`self_test.py --no-llm` 73/73 + 27/27；`test_with_test_file.py` 三模块 5 篇全通过；夹具 `test_weakness_canonical.py` PASS。归档 `version/v2.5.0-20261128-024100-weakness-canonical/`。

## R1（学习数据模型）— 2026-11-28 · 升级方案第二阶段：写作会话/版本/评审/错误实例规范化建表 + 双写

> 依据 `文档/考研英语一写作助手需求分析与升级版优化方案.md` 的 R1 阶段。R1 不递增 app 版本（v3.0 为 R6 发布时确定），但 `db.SCHEMA_VERSION` 1→2。

**交付**：

- **新增 7 张学习数据表**：`writing_sessions`、`essay_versions`、`assessments`（含 engine/model/prompt_version/rubric_version/stage_json 审计）、`error_instances`（canonical_type 用 `data/error_types.json` 规范枚举 + raw_type 审计）、`revision_tasks`/`skill_states`/`review_events`（R2/R3 前向兼容）+ 6 索引；`db.SCHEMA_VERSION` 1→2。
- **迁移脚本** `scripts/migrate_r1.py`：迁移前备份 → 幂等建表 → 回填历史 → 新旧错误数对比校验。
- **双写**：`app/server.py` 新增 `_etype_maps`/`error_canonical`/`write_r1_learning_records`，`POST /api/analyze` 同步写新表（失败不阻断主流程）；`db.rebuild_learning_records` 抽取共享回填逻辑，`self_test.cleanup` 清理后重建新表，消除孤儿数据。

**expected_regressions**：

1. 新增表与双写不改变 `/api/analyze` 返回结构、旧 `submissions` 写入、批改口径。
2. 弱项/错题本仍读旧 `submissions.stage_b`，不受影响；新表为增量，供 R2/R3 切换。
3. `self_test.cleanup` 清理后新旧错误数一致（无孤儿数据）。

**验证**：`regression.py` 8/8；`self_test.py --no-llm` 73/73 检查 + 27/27 需求；`test_with_test_file.py` 三模块 5 篇全通过；数据一致性「旧 stage_b 错误数 == error_instances 数」（39=39）。报告归档 `version/R1-20261128/`，迁移前备份 `version/R1-迁移前-20261128-014956/`。

## v2.4.4 — 2026-11-28 · 双工具更新报告门禁 + 便携版版本链路修复

**改动范围**：

- **逐任务更新报告**：`AGENTS.md` / `CLAUDE.md` 同步增加 WorkBuddy / Claude Code 通用的首次修改前建档、一任务一 `change_id`、实际文件清单、五维版本核对、测试证据、唯一归档与交付门禁；最终聊天摘要和单独测试报告不能替代主更新报告。
- **统一应用版本源**：`app/server.py` 新增 `APP_VERSION`，`/api/meta` 与 `/api/export` 共同引用；`scripts/build_portable.py` 从该常量取得便携版版本，`scripts/portable_runtime.js` 导出档引用 `DATA.meta.version`，消除生成链路中的 2.3.0 硬编码。
- **便携版完整重建**：修复实际产物 v2.3.0 与文档声明不一致；同时把主应用已有的 `motion.css`、`icons.js`、`charts.js`、`ui-motion.js` 纳入单文件内嵌，构建器新增外部资源残留断言。
- **确定性防回归**：`scripts/self_test.py` 新增「便携版版本与主应用一致」检查，并把外部 CSS/JS 残留纳入「便携单文件版」检查；版本号按 `文档/版本管理规范.md` 全链同步到 v2.4.4。
- **主报告**：`version/v2.4.4-20261128-013526-agent-report-gate/更新报告-v2.4.4-20261128-013526-agent-report-gate.md`。

**expected_regressions**：

1. 应用 meta/export 改引用 `APP_VERSION` 后，健康检查与存档导出版本仍须一致，由 self_test 两项接口断言验证。
2. 便携版脚本内嵌顺序或资源遗漏可能影响 file:// 运行，由构建断言、全部 JS 语法检查、内嵌数据解析和 self_test 单文件检查验证。
3. 本次不改批改、范文对比、弱项归纳业务口径，由结构回归和五篇真实作文三模块链路验证。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；Python 与 5 个 JavaScript 文件语法检查全通过；便携版解析 meta=2.4.4、动态导出=true、外部资源=false；`self_test.py --no-llm` 73/73 检查 + 27/27 需求；`test_with_test_file.py` 五篇作文的批改/对比/弱项归纳全通过（实际 LLM）。详细证据见主报告 §5 及同目录测试附件。

## R0（基线冻结）— 2026-11-28 · 升级方案第一阶段：版本口径统一 + 错误枚举 + 评测集方案 + 基线备份

> 依据 `文档/考研英语一写作助手需求分析与升级版优化方案.md` 的 R0 阶段。R0 不递增版本号（v3.0 为 R6 发布时确定），只做基线冻结。

**交付**：

- **版本口径统一**：新增 `文档/版本管理规范.md`（app / schema / prompt / content / portable 五维版本 + 递增规则）；把历史不一致对齐到 **v2.4.3**（`server.py` meta/schema、`index.html`、`self_test.py` 断言、`test_with_test_file.py`、`CLAUDE.md`、`README.md`、`详细设计文档`、`项目总览`、`前端UI设计` 由 2.3.0/2.4.0 统一为 2.4.3）；`app/db.py` 新增 `SCHEMA_VERSION = 1` 常量。
- **error_type 规范枚举**：新增 `data/error_types.json`（schema 1.0）——32 个规范类型（canonical）+ 6 个一级能力（skill）+ 58 条别名映射（alias_map），覆盖本地规则 12 类 + 模型实际输出 18 类的全部 28 种 raw 值；保留 `raw_error_type` 审计的映射基础。
- **人工标注评测集方案**：新增 `文档/人工标注评测集方案.md`（金/银/模型三级标注、评测集 JSON 格式、30 篇起步分层抽样、验收指标：span 匹配 100%、STAGE_C 非法 ID 为 0、档次差值 ≤1 档、误报率下降）。
- **基线备份**：`version/R0-基线-20261128-012909/`（data/*.json + app.db，已验证 DB 可恢复，11 业务表齐全）。

**expected_regressions**：

1. 版本对齐为纯版本号改动，不影响任何接口/数据/批改逻辑。
2. `data/error_types.json` 为新增数据文件，暂无消费方，不影响现有功能。
3. `db.py` 仅新增常量，不改建表逻辑。

**验证**：`regression.py` 8/8；`self_test.py --no-llm` 72/72 检查 + 27/27 需求；`test_with_test_file.py` 三模块（批改/对比/弱项）5 篇全通过（报告归档于 R0 基线目录）。

## v2.4.3 — 2026-11-27 · 四模块「导航体系 + 证据定位」升级（采纳设计复审）

**改动范围（纯前端展示/交互重构，业务逻辑/数据/接口零改动）**：

- **导航体系（统一规则、按任务选形态）**：新增 `.seg-nav`（紧凑 segmented）与 `.side-nav`（左侧分类）组件；四模块不再统一横向大卡片，而是按任务采用不同形态。
- **范文对比**：对象选择与分析视图分离（整篇分析 / 段落对照 / 范文拆解 三视图 segmented，浮窗改内联）；问题清单/亮点清单点击定位到对应原文。
- **弱项归纳**：核心结论固定可见 + 三视图切换（错误频次 / 错题本定位 / 针对性微练习）。
- **写作练习**：题型分类从侧栏改顶部紧凑 seg-nav（全部/句子补全/段落骨架/高级表达/主题词填空/真题关键描述）。
- **模版库**：文字 tab 改左侧分类 + 右侧内容布局。
- **证据定位**：`highlightAll` 支持稳定 `data-eid`；`locateEvidence(evidenceId, containerId)`（稳定 ID 优先、文本匹配兜底）；`locateSpan` 向后兼容。

**expected_regressions**：
1. 前端 ID 引用/动效契约不变（`ui_contract_check.py` 6/6）。
2. 批改/对比/弱项数据口径不变，仅导航与定位重构。
3. `highlightAll` 输出新增 `data-eid`，不影响既有标注类名与维度语义。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`test_with_test_file.py` 三模块（批改/对比/弱项）5 篇全通过；`self_test.py --no-llm` 72/72 检查、27/27 需求。

## v2.4.2 — 2026-11-27 · 前端「体验层」重构（洞察优先 + 智能交互）

**改动范围（纯前端展示/交互重构，业务逻辑/数据/接口零改动）**：

- **缓存修复**：`app/server.py::send_file` 增加 `Cache-Control: no-cache`，前端改动即时生效，不再依赖手动硬刷新。
- **批改结果·总评优先**：新增「总评卡」（档次衬线大数字 + 一句话洞察 + 5 维雷达图 `radar()`），把 STAGE C 档次提前到顶部，先结论后细节；STAGE B 改为「逐条错误与建议」。
- **总览页·任务看板**：新增「智能洞察卡」（聚合 top_errors + 弱项摘要，输出「你最该改进 X + 为什么 + 本周行动」+ 去复练动作）；Hero 标题动态化为「今天，攻克「X」」。
- **范文对比·差异洞察**：新增「差距洞察卡」（自动汇总主要差距维度 + 最值得迁移的表达）。
- **弱项页·核心结论卡**：`weak-summary` 前置「最该改进」高亮卡。
- **新增图表函数**：`app/static/charts.js` 增加 `radar()`（5 维雷达图）。

**expected_regressions**：
1. 前端 ID 引用/动效契约不变（`ui_contract_check.py` 6/6）。
2. 批改结果新增总评卡/雷达，不改变任何错误 ID/档次/rubric 引用口径。
3. 总览/弱项/对比新增洞察卡，数据均复用现有 `api()` 返回。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`test_with_test_file.py` 三模块（批改/对比/弱项）5 篇全通过；`self_test.py --no-llm` 72/72 检查、27/27 需求。

## v2.4.1 — 2026-11-27 · 前端展示层 Apple 级质感升级（editorial 排版 + SVG 图标 + SVG 数据可视化）

**改动范围（纯前端展示升级，业务逻辑/数据/接口零改动）**：

- **Editorial 衬线数字**：`app/static/style.css` 激活 `--font-editorial`（Georgia serif）到统计卡数字 `.stat b` 与档次数字 `.band`，字重 600 + `font-variant-numeric: tabular-nums`，对齐 apple.com 的数字质感。
- **SVG 图标系统**：新增 `app/static/icons.js`（统一 stroke 风格 24px 图标集 + `icon()` 函数），自动替换导航 9 个 unicode 图标；`renderRecommend` 推荐卡图标同步替换。
- **SVG 数据可视化**：新增 `app/static/charts.js`（`hBars`/`donut`/`sparkline` 内联 SVG 纯函数）；弱项频次（总览 `renderConsoleWeak` + 弱项页 `loadWeakness`）由 CSS 进度条升级为水平柱状图；仪表盘完成率升级为环形图。
- **零依赖/零业务变更**：`icons.js`/`charts.js` 均为内联 SVG，无外部依赖、无 fetch；不改任何 API/数据/业务函数；`file://` 便携版兼容。

**expected_regressions**：
1. 前端 ID 引用与动效契约不变（`ui_contract_check.py` C1/C5 仍须全绿）。
2. 弱项/统计/完成率渲染数据口径不变，仅展示层更换（`hBars`/`donut` 复用现有 `api()` 返回）。
3. 四季×深浅 8 组合下批改维度标注色语义不变。

**验证**：`regression.py` 8/8；`ui_contract_check.py` 6/6；`test_with_test_file.py` 三模块（批改/对比/弱项）5 篇全通过；`self_test.py --no-llm` 72/72 检查、27/27 需求。

## v2.4.0 — 2026-11-27 · 前端动效体系与交互反馈控制器（P0–P3 分层增强式重构）

**目标**：按《前端UI体验升级方案》逐阶段落地全局动效体系，视觉产生代际提升；不改任何业务/接口/数据/ID。

**改动**（每阶段独立备份于 `version/v2.4.0-p0…p3-*/`）：
- **P0 动效底座**：新增 `app/static/motion.css`（动效令牌 + 14 个迁入关键帧 + 编排类 + reduced-motion 冻结）；`style.css` 清空所有 `@keyframes`；`index.html` 引入；校验器扩展为多文件读取。
- **P1 转场反馈**：新增 `app/static/ui-motion.js` 的 `UIMotion`（导航方向、提交状态、toast 弹性、count-up、按钮 ripple），DOM 观察 + 事件捕获，**app.js 零改动**。
- **P2 稿件叙事**：批改页流程轨（审题→写作→批改→升档）、72ch 稿纸正文、英文衬线字阶、展示卡去 hover 位移。
- **P3 分页面效果**：批改 A→B→C 揭示 + 错项 stagger、定位聚光、对比双栏滑入 + 差异下划线、模板墨水高亮、计时运行态。
- 版本全链 2.3.0 → 2.4.0（server meta/schema、self_test 断言、index 展示）；PROMPT_VER 仍 1.8.0。
- 文档：`UI升级契约.md`（动效分层约定 + 新文件索引）、`前端UI设计.md`（§11 动效体系）、规格 §23。

**expected_regressions（预期回归点，均已验证无回归）**：
1. `self_test`「视觉美化要素」曾因只读 `style.css` 而误报 FAIL → 已改为拼接 style.css + motion.css，恢复 72/72。
2. `@keyframes` 从 `style.css` 迁出后，依赖 "style.css 含 fadeUp" 的静态断言 → 校验器/自检同步改多文件读取。
3. 新增 CSS/JS 文件未列入 `required` 会形成校验盲点 → 已加入两份脚本的必检清单。
4. `UIMotion` 包装全局 `toast`/`locateSpan`/`renderFocus` 可能改变原行为 → 均先调原函数再叠加动画，探针实测无副作用。
5. 动画可能延迟关键操作 → 所有反馈动画 ≤560ms 且 pointer-events 不受影响，提交/保存即时响应。
6. reduced-motion 下编排类用 `both` 填充可能隐藏内容 → 降级规则显式 `animation:none + opacity:1`，13 场景截图验证可见。

**验证**：ui_contract_check 6/6、单测 5/5（含反证）、结构回归 8/8、self_test --no-llm 72/72 + 27/27、test_file 五篇全通过；P1/P3 交互探针 17 项行为全绿；四季×深浅 13 场景截图零 console error。

## v2.3.0 — 2026-11-27 · 模板库与写作练习内容体系优化（分类树化 + 去重 + 质量升级）

**改动范围（基于审计报告执行）**：

- **句型库分类树化**：`scripts/upgrade_sentence_bank_tree.py`（幂等迁移）——`data/sentence_bank.json` schema 1.0→2.0，84 条 `sentence_patterns` 补 `group` 字段归入 4 大类（书信功能 28 / 大作文功能 32 / 高级句式 8 / 建议与请求 13）；合并「建议与请求 / 建议与表达观点 / 提出建议」三个碎片 category 为「建议与请求」一大类、以 `sub` 分四小类（委婉建议 3 / 明确建议 6 / 条件建议 2 / 请求与需求 2）；删除 3 条字面/功能重复（SP-B-004、SP-B-016、SP-B-017）→ 81 条。
- **前端 UI 树化**：`spRenderNav`/`renderSentencePatterns` 改为「大类 → 小类」两级树导航（建议大类下再分四小类），右侧改为 `.sp-block`/`.sp-row` 分组折叠区块，**废弃卡片式平铺堆叠**；`sp-nav` 由 JS 动态渲染（index.html 写死结构删除）。
- **质量修正**：`scripts/upgrade_content_quality.py`（幂等）——`templates` TPL025「virtually drips with」→「is replete with」；`expression_notes` G-B-PIC 的 ielts 条「virtually drips with inspiration」→「mirrors a real-life phenomenon」（去浮夸、换图画→现实桥接的高迁移价值方向）。
- **主题词 7→8**：`template_playbook.theme_words` 新增第 8 类「公正」（Justice），主题词填空练习 7→8 题。
- **topics 决策（第三点一并决定）**：`topics.json`（100 主题，A50/B50）**保留为数据资产**——`topics` 表与 `/api/meta` 主题计数沿用，定位为「真题/热点主题词与切入角度资产，供未来主题练习或内容推荐复用」，当前无前端消费页，暂不删除。
- **备份**：改动前已备份 `data/*.json` + `app/data/app.db` 到 `version/v2.3.0-pre/`。
- **版本**：`meta.version`/`export.schema_version` 2.2.1→**2.3.0**，`self_test.py` 断言、`index.html` 品牌/规格徽标、`README/CLAUDE/详细设计/项目总览/前端UI` 同步。

**补充（便携版单文件 + API 直连）**：

- 新增 `scripts/build_portable.py`（打包脚本）+ `scripts/portable_runtime.js`（便携版运行时：数据路由 + localStorage 存储 + 本地规则批改引擎 JS 版 + 外部模型直连）。
- 便携版 `便携版/考研写作工具-便携版.html` 由 v1.5.0 升级到 **v2.3.0**（~1.1 MB 单文件，双击即用）：内嵌 44 题 + 88 范文（含预评测亮点）+ 134 关键描述 + 333 题库练习 + 81 句型 + 模板库/表达/主题词/playbook/rubric 全部数据；存储改 localStorage；**api 保留**——设置页配置 API 后，作文批改 STAGE_B 直连外部模型（STAGE_C 本地判档）、练习点评/表达生成/自测点评直连模型，未配 API 时本地规则引擎完整兜底（三阶段 A→B→C）。
- `self_test.py` 同步两处断言：「便携单文件版」改为验证 `window.EMBEDDED` + `__portableRoute` + 不再 fetch 本地 `/api`；「便携版记录可读命名」改为验证 `label: title` 命名。

**expected_regressions（本版本回归关注点）**：

1. **句型库数量与分类**：81 条（≥30 达标），所有 `category` 非空非「待整理」、`group` 四类齐全、id 唯一；`/api/sentence-bank`、`/api/practice/bank`（333 题）正常。
2. **主题词填空 7→8 题**：`self_test.py` 断言同步为 `>= 8`。
3. **作文批改/范文对比/弱项三模块不受影响**：test_file 5 篇全通过。
4. **前端树导航**：`spRenderNav` 动态渲染 `sp-nav`，收藏/复制/搜索/难度筛选交互保留。

**验证**：`regression.py` 8/8；`self_test.py` 84/84 + 24/24 需求；`test_with_test_file.py` 5 篇三模块全通过（见 `version/v2.3.0/`）。

## v2.2.1 — 2026-11-27 · 弱项错误类别中文化

**改动范围（前端显示优化）**：

- 弱项归纳模块及各处的错误类别（`error_type`）由英文标识（如 `collocation`、`subject_verb_agreement`）改为中文显示。`app/static/app.js` 新增 `ETYPE_ZH` 映射 + `etypeZh()` 辅助函数（覆盖本地规则 11 类 + 模型常见输出，未知类型回退为下划线转空格）。
- 应用位置：弱项「错误类型频次」「高频弱项」、错题本「错误类型分布 / 定位」、微练习题卡、作文批改与范文对比的错误标签、首页仪表盘「top_errors」与学习控制台弱项推荐。
- **版本**：`meta.version` / `export.schema_version` 2.2.0→**2.2.1**，`self_test.py` 断言、`index.html` 品牌/规格徽标、`README/CLAUDE/详细设计/项目总览/前端UI` 同步。

**expected_regressions**：

1. 纯显示层改动，不改 `error_type` 存储值、不改批改/弱项/错题本聚合逻辑（分组 key 仍用英文 `error_type`）。
2. 未知 `error_type` 回退为「下划线转空格」的英文，不丢信息、不报错。

**验证**：`regression.py`、`self_test.py`、`test_with_test_file.py` 见本轮执行记录。

## v2.2.0 — 2026-11-27 · 作文批改文件上传 + 弱项频次对齐错题本 + 段落对照浮窗化

**改动范围（三处功能优化）**：

- **作文批改上传本地文件（txt/docx）**：`app/server.py` 新增 `POST /api/import-text`（接收 `{filename, base64}`；`extract_docx_text` 用 zipfile+ElementTree 抽取 `word/document.xml` 的 `<w:t>` 文本按段换行，`extract_txt_text` 按 utf-8→gbk→latin-1 解码；旧 `.doc` 提示另存为 .docx）。前端批改页加「上传 .txt/.docx」按钮 + 隐藏 file input，读 ArrayBuffer→base64→POST→回填 `c-essay` 并触发草稿保存/词数统计。
- **弱项「错误类型频次」对齐「错题本定位」显示**：`loadWeakness` 同时取 `/api/weakness` 与 `/api/error-book`，把 `weak-ranking` 从裸条形图改为按错误类型分组、可折叠、逐条展示高亮错误句 + 建议 + 原因。
- **范文对比「段落对照」浮窗化**：`renderCompareView` 固定渲染整篇对照；点击「段落对照」改 `openModal` 浮窗展示（`renderComparePara` 只返回段落对照内容，去评分依据卡片），不再内联渲染成长图。
- **版本**：`meta.version`/`export.schema_version` 2.1.0→**2.2.0**，`self_test.py` 断言、`index.html` 品牌/规格徽标、`README/CLAUDE/详细设计/项目总览/前端UI` 同步。

**expected_regressions（本版本回归关注点）**：

1. **上传不影响手工粘贴批改**：`/api/analyze` 三阶段链路不变，txt/docx 导入只回填文本框、不改变批改逻辑。
2. **弱项归纳仍可统计频次**：`/api/weakness` 频次统计与 summary 结构不变，仅前端展示升级。
3. **范文对比整篇/段落均可用**：整篇对照内联、段落对照浮窗，`/api/compare` 数据不变。

**验证**：`regression.py`、`self_test.py`、`test_with_test_file.py`（批改 → 对比 → 弱项归纳三模块）见本轮执行记录。

## v2.1.0 — 2026-11-27 · 写作练习精简 + 表达自测并入出题库 + 悬浮视口/浮层 + 四季动态粒子

**改动范围（模块精简 + 功能合并 + 前端体验）**：

- **删除主题随机练习 + 功能句构建**：`index.html` 删除 practice 页 `tab-topic`/`tab-f2`（只留「模版库出题」）；`app.js` 删除 `loadRandomTopic`/`topic-*`/`f2-submit` 等；`server.py` 删除 `/api/f2`、`/api/practice/topic`、`/api/topics`、`/api/topics/random`、`/api/topics/<id>`；`llm.py` 删除 `SYS_F2`/`llm_f2_build`/`SYS_TOPIC`/`llm_topic_content`；`analysis.py` 删除 `PARA_FUNC_SIGNALS`/`DIRECTION_TEMPLATES`/`_func_match`/`f2_build`；`validate.py` 删除 `validate_f2`。**保留** `data/topics.json`、`topics` 表与 `/api/meta` 主题计数。
- **表达自测并入模版库出题**：模版库删除「表达自测」页签（只剩 常见高级表达/模版构建/模板逻辑 三子功能）；写作练习「模版库出题」新增第 5 种题型「真题关键描述」（复用 `/api/self-test/challenge|submit|history`，前端 `loadKeyDesc`/`renderKeyDescCard`，历史与 quiz 历史合并）。
- **悬浮视口/浮层**：`.sp-main`、`.wb-pane` 改 sticky 固定视口 + 内部滚动（响应式降级）；模板逻辑单块加「浮层展开」按钮复用全局 `openModal()`。
- **四季动态粒子**：`.ambience` 按 `data-season` 渲染粒子（春花瓣/夏光斑/秋落叶/冬雪花，纯 CSS keyframes + ThemeManager.renderAmbience 轻量 JS 生成 ≤10 个粒子，仅 transform/opacity，pointer-events:none，prefers-reduced-motion 自动禁用）。
- **版本**：`meta.version` / `export.schema_version` 2.0.1→**2.1.0**，`self_test.py` 断言、`index.html` 品牌/规格徽标、`README/CLAUDE/详细设计/项目总览/前端UI` 同步。

**expected_regressions（本版本回归关注点）**：

1. **主题练习/功能句构建彻底移除**：`/api/f2`、`/api/practice/topic`、`/api/topics*` 均不再存在；practice 页只有「模版库出题」；其余模块不受影响。
2. **真题关键描述并入出题库仍可抽题/提交/留痕**：`/api/self-test/challenge|submit|history` 正常，quiz 第 5 题型可抽题、提交、历史合并展示。
3. **模版库三子功能可用**：常见高级表达/模版构建/模板逻辑三个页签正常，模板逻辑浮层展开可用。
4. **批改主链路不受影响**：F3 三阶段、范文对比、弱项归纳行为不变（test_file 三模块回归）。

**验证**：`regression.py`、`self_test.py`、`test_with_test_file.py`（批改 → 对比 → 弱项归纳三模块）见本轮执行记录。

## v2.0.1 — 2026-11-26 · 移除模考复盘 + 模版库后三子功能分屏化 + 写作练习模版库出题

**改动范围（模块删除 + 前端重构 + 后端新增出题库）**：

- **移除模考复盘模块（F6）**：删除 `app/index.html` 导航按钮 / `page-mock-review` 段 / `page-guide-mock-review` 段（总览「9 个功能」→「8」）；删除 `app.js` 的 `TITLES['mock-review']` / `GUIDES['mock-review']` / `navigate` 分支 / `loadMockReview` / `analyzeMock`；删除 `app/server.py` 的 `GET/POST /api/mock-review`、`app/llm.py` 的 `SYS_F6`/`llm_f6_decision`、`app/analysis.py` 的 `f6_decision`；删除 `scripts/validate.py` 的 `validate_f6`、`scripts/self_test.py` 的 F6 断言、`scripts/test_with_test_file.py` 的模考复盘步骤（四模块链路→三模块）。**作文批改页「小作文用时/大作文用时/纠结环节」输入与 meta 写入一并删除**（决策点①）。`submissions.f6_json` 与 `meta_json` 列保留以兼容历史数据。文档（项目总览/详细设计/前端UI）同步。
- **模版库后三子功能分屏化 + 顺序调整**：tab 顺序改为「① 常见高级表达 ② 模版构建 ③ 模板逻辑 ④ 表达自测」；「模板逻辑」由 `select + 子导航 + 折叠块堆叠` 重建为**左右分屏**（左栏大作文/小作文/主题词库三级分类导航 + 计数 + 高亮，右栏单块渲染）；「模版构建」改为**步骤式单步展示**（左栏步骤导航为主控，中栏只渲染当前步骤槽位，模板管理收进折叠区，右栏实时预览整篇）；「表达自测」改左右两栏（左题目+输入，右反馈+历史）。`TITLES/GUIDES.knowledge` 文案同步。
- **写作练习以模版库为出题库**：`app/server.py` 新增 `quiz_bank()`（把模板句库 40 + 句型库 84 + 构建块 22 + 高级表达 176 + 主题词 7 + 三档骨架若干 规范化为统一练习题，共 335 题）与 `GET /api/practice/bank`、`GET /api/quiz/history`、`POST /api/practice/quiz`（句子类走 `llm_sentence_review`，主题类走 `llm_topic_content`）。前端「模板句补全」页签升级为「① 模版库出题」左右分屏（题型/分类/节次/难度/收藏筛选 + 抽题 + 复制/收藏 + 点评 + 历史），保留「② 主题随机练习」「③ 功能句构建」。
- **版本**：`meta.version` / `export.schema_version` 1.9.0→**2.0.1**，`self_test.py` 版本断言、`index.html` 品牌/规格徽标、`README/CLAUDE/详细设计/项目总览/前端UI` 同步。

**expected_regressions（本版本回归关注点）**：

1. **模考复盘彻底移除**：`/api/mock-review` 前后端均 404/不再存在，导航无「模考复盘」，作文批改页无用时分输入；其余 8 个模块不受影响。
2. **模版库四子功能可正常切换与使用**：四个页签顺序正确，模板逻辑左右分屏、模版构建步骤式、表达自测两栏均可交互（切换/折叠/复制/收藏/抽题）。
3. **写作练习出题库完整**：`/api/practice/bank` 返回 335 题且分类/节次/难度齐全，抽题、提交点评、历史留痕正常；主题练习与功能句构建不受影响。
4. **批改主链路不受影响**：F3 三阶段、范文对比、弱项归纳行为不变（test_file 三模块回归）。

**验证**：`regression.py`、`self_test.py`、`test_with_test_file.py`（批改 → 对比 → 弱项归纳三模块）见本轮执行记录。

## v1.9.0 — 2026-11-26 · 高级表达模块内容体系与交互逻辑重建（prompt 变更）

**改动范围（数据资产扩充 + 前端交互重建 + prompt 变更）**：

- **表达标签体系（schema 3.0）**：`data/expression_notes.json` 由 8 组 40 条扩为 **22 组 176 条**——大作文 12 组（scope=B）+ 小作文 10 组（scope=A），**每标签统一 8 条**；每条新增 `difficulty`（core 103 / advanced 62 / ielts 11），原 register 的「雅思 7+」等分数字样全部移入难度字段；v1.4.0 原始 40 条全部保留映射（部分占位符化），corrections / 命题规律 / official_note 原样保留。备份 `version/v1.9.0-pre/`。
- **LLM 生成口径同步（prompt 变更，§8 协议）**：`SYS_EXPR_GENERATE` 与 `llm_generate_expressions` 由「3—6 条」改为**恰好 8 条**，不足 8 条拒绝写入；输出新增 difficulty（非法值归一 core）；register 含分数字样时归一「书面」。
- **通用句型库重建**：`scripts/upgrade_sentence_bank.py`（幂等）给 84 条句型逐条补 `category`（15 个二级写作功能分类，零待整理）与 `difficulty`；前端（index.html + app.js + style.css）由「下拉筛选 + 平铺列表」重建为**左右分屏**——左侧可折叠分类导航（计数 + 高亮），右侧标题 + 搜索 + 难度筛选 + 收藏筛选 + 句型卡片（复制 / 收藏按钮）；空状态一键恢复；收藏存 localStorage（`wb_fav_sp`）；旧 `sp-filter` 下拉移除。
- **前端标签三区**：`renderTags()` 按 scope 分「大作文表达 / 小作文表达 / 我的标签」；弹窗显示难度标签（`spDiffZh`）。
- **自检增项**：静态 +3、API 检查 +5、需求核对 26 → 28；既有「标签数 3—6 条」→「每标签统一 8 条」、「模型新增标签」按 8 条断言；dynamic 白名单补 `sp-reset-empty`。

**expected_regressions（本版本回归关注点）**：

1. **原有 40 条表达不得丢失**：新库必须包含全部原始条目（允许占位符化改写），`corrections` 等附属数据原样保留。
2. **84 条句型全部归类**：`category` 非空且非「待整理」，原有字段（function_zh/pattern/example/fill_guide_zh/scene_zh/source）一个不删。
3. **LLM 新标签必须 8 条**：生成不足 8 条合法表达时拒绝写库，不得出现 3—6 条的新标签。
4. **分屏交互不破坏模版库其他子功能**：模版构建 / 表达自测 / 模板逻辑三个页签不受影响；`renderSentencePatterns` 函数名保留。
5. **批改主链路不受影响**：F3 三阶段、范文对比、弱项归纳、模考复盘行为不变（test_file 四模块回归）。
6. **便携版不受影响**：便携版无 /api 依赖，本轮未触碰。

**验证**：`regression.py` 8/8 PASS；`self_test.py` **87/87 检查 + 28/28 需求核对**（status=PASS，LLM 链路启用，「模型新增标签」实测 8 条）；`test_with_test_file.py` 三篇走通「批改 → 对比 → 模考复盘 → 弱项归纳」四模块，结论见 `报告/测试文件批改核验报告.md`。

## v1.8.4 — 2026-11-26 · 专业写作工作台 + 四季主题系统

**改动范围（前端体验系统重构，无评审口径/prompt/数据变更）**：

- **四季主题系统（ThemeManager）**：`style.css` 从单一 Apple 蓝重写为「基础令牌 + 四季色板 + 深色 + 字号」四层令牌结构。四季各为一套完整视觉氛围（非换色）：春「花间清晨」嫩绿柔粉、夏「海岸日光」海蓝青绿、秋「暖金书页」琥珀焦糖、冬「雪境静谧」冰蓝银灰，各自带专属氛围背景 `--season-amb-bg` + `.ambience` 固定氛围层（纯 CSS、pointer-events:none、16s 低频漂移）。`app.js` 新增 `ThemeManager`（`auto`/`manual`、`wb_season_mode`/`wb_season` 持久化、按北半球日历季节计算、手动优先不可被日期覆盖、切换平滑过渡不重置编辑内容）；侧栏五格选择器 + 首页大卡选择器双入口。深浅主题 `wb_theme`、字号 `wb_font` 逻辑保留。
- **首页学习控制台化**：`总览`由「hero + 统计 + 仪表盘 + 功能导航」卡片堆，重构为「hero（季节问候）→ 今日训练目标 CTA 卡（`wb_today` 本地追踪批改/微练习完成数）→ 统计带（7→6 项去孤行）→ 仪表盘 + 四季主题 → 推荐训练 + 当前弱项（动态按 `/api/dashboard`+`/api/weakness` 生成）→ 功能导航 → 规格状态」。
- **模板构建工作台化**：模版库②由「输入框 + 按钮」升级为三栏 `.workbench`（左：题型/变体/步骤导航/保存版本；中：槽位卡 + 候选 chip 点击填入 + HTML5 拖拽排序；右：实时预览 + 体检 + 使用建议）。保留全部 `build-*` ID 与 `/api/templates/custom` 逻辑。
- **作文批改分屏强化**：右栏结果区补完整空态（三阶段说明）；统计卡布局微调。
- **范文对比升级**：新增 `整篇对照 / 段落对照` 切换（`renderComparePara` 按空行分段左我右范对齐），保留 `renderCompare` 与弹窗双入口同口径。
- **模考复盘工作台化**：由「列表 + 结果卡」改为三栏工作台（历史记录 / 成绩与错误分析 / 弱项与下一步），`analyzeMock` 同步填充右栏下一步建议与快捷入口。
- **组件体系补全**：`.empty-state`/`.skeleton`、`.workbench`/`.wb-pane`、`.step-nav`、`.goal-card`、`.quick-grid`/`.quick-card`、`.season-picker`、`.ambience` 等公共组件统一落地；导航由 10 项平铺改为五组分组导航。
- **版本号**：`app/server.py` `meta.version` 与 `export.schema_version` 1.8.3→**1.8.4**，`scripts/self_test.py` 版本断言同步。PROMPT_VER 仍为 1.8.0（本轮无 prompt 变更）。

**expected_regressions（本版本回归关注点）**：

1. 前端 ID 全量保留（`loadMeta`/`loadDashboard`/`renderBuild`/`renderCompare`/`analyzeMock` 等所引 ID 与事件绑定不变），新增元素（`season-picker`/`season-console`/`goal-card`/`console-recommend`/`console-weak`/`build-steps`/`mock-next`/`mock-engine`/`cmp-mode-*`）不得与既有 ID 冲突；`前端 ID 引用完整` 仍绿。
2. `navigate()` 页面加载逻辑不变，新增首页文案/结构不得破坏 `loadMeta`/`loadDashboard` 的 `#stats`/`#guide-cards`/`#dashboard-body` 三容器填充。
3. 四季主题只改 CSS tokens 与装饰层，不改组件尺寸/批改维度标注语义；浅/深/四季下文字对比度须可读（CTA 渐变端点已选深色以保白字对比）。
4. `renderBuild` 由「`card build-slot`」改为独立 `.build-slot` + 拖拽 chip，`buildSlotsText()`/`refreshBuildPreview()`/`saveBuildTemplate`/`loadBuildTemplate` 的 `data-pos` 查询链路须不受影响。
5. `renderCompare` 保留为整篇视图，新增 `renderComparePara` 只服务对比页切换，弹窗对比仍走 `renderCompare` 不变。
6. 版本断言 `meta.version`/`schema_version` 与 `self_test.py` 三处同步 1.8.4，不得残留 1.8.3 造成 FAIL。

**验证**：`regression.py` 8/8 PASS；`self_test.py --no-llm` **68/68 检查、26/26 需求核对**（status=PASS）；`test_with_test_file.py` 三篇走通「批改+对比+复盘」；首页/批改/对比/构建/复盘经 Chrome 无头截图逐页视觉验收（四季 + 深色，零 JS 报错）。详见 `文档/前端UI设计.md`。

## v1.8.3 — 2026-11-26 · Apple 高级感 UI、2025/2026 范文补全、模版库分区化

**改动范围（视觉升级 + 数据扩充 + 交互优化，无评审口径/prompt 变更）**：

- **2025/2026 参考范文补全**：`data/seed/exam_data.json` 80→**88 篇**（E2025-A/B、E2026-A/B 各 2 篇）。六篇来自可溯源公开参考范文（懒笔记、N诺考研），两篇图表大作文（`E2025-B-2`、`E2026-B-2`）因网上公开范文多为图画作文模板张冠李戴，由本项目按英语一最高档口径**原创撰写**并在 `note` 明示非网络转载；`band_claim` 全部统一「参考范文（来源未标档次）」，禁止声称官方满分。落点 `scripts/add_2025_2026_essays.py` + `app/db.py` 幂等迁移。
- **Apple 高级感 UI 设计系统**：`app/static/style.css` 全量重写为 Apple-inspired Premium（中性色 `#f5f5f7`/`#1d1d1f`/`#6e6e73` + 单一克制蓝 `#0a66c2`，深色主题对齐 Apple Dark）；移除风雪/雪花/极光装饰，改为编辑感排版（大标题紧字距、克制字重、充足留白）；滚动显现（`.reveal` + IntersectionObserver）+ 轻量 hover；`prefers-reduced-motion` 全冻结。批改维度色语义不变。
- **模版库分区化**：「④ 模板逻辑」由整页长文改为「sticky 分区子导航 + 可折叠区块」（大作文 10 分区 / 小作文 6 分区）；「① 句型库」84 条改为「默认 10 条 + 展开全部 + 搜索 + 节次筛选」，解决「一直往下翻」。

**expected_regressions（本版本回归关注点）**：

1. 题库 44 题不变、范文 80→88；`self_test.py` 的「题库与范文数量」「服务健康版本」等计数与版本断言同步更新为 1.8.3。
2. 主题/引导文案由「40 题/80 篇/2005—2024/二十年」改为「44 题/88 篇/2005—2026」，不得残留旧计数误导。
3. UI 重写只改 CSS tokens 与装饰动效，不改 ID/组件/维度标注语义；`前端 ID 引用完整`（新增动态 `sp-more` 纳入白名单）与 `分色标注前端落地` 仍绿。
4. `renderPlaybook`/`renderBig27` 由「字符串拼接」重构为「分区数组 + 折叠区块」，须保证七方案/六大方面/三段公式/图表描述/图画描述/文字作文/练习节奏内容无缺失（`七方案 / 六大方面前端渲染` 仍绿）。
5. `renderSentencePatterns` 新增搜索/展开，`sp-filter` 与复制句型交互不得回归。
6. 新增范文 `review_json` 未预评测时回退本地规则亮点并明示来源，不得导致范文亮点缺失或接口 500。

**验证**：`regression.py` 8/8 PASS；`self_test.py --no-llm` **68/68 检查、26/26 需求核对**（status=PASS）；`test_with_test_file.py` 三篇模板文走通「作文批改 → 范文对比 → 模考复盘」全部核验通过；弱项归纳（`/api/weakness`、`/api/error-book`）读取三篇测试记录，频率排序正常，DeepSeek 实时归纳 engine=llm。详见 `报告/v1.8.3-Apple高级感UI与2025-2026范文补全报告.md`。

## v1.8.2 — 2026-11-26 · 接口健壮性（脏 JSON 降级）与并发读安全

**改动范围（服务端健壮性，无评审口径变更）**：

- **库内 JSON 字段容错（读侧）**：新增 `safe_json(raw, default)`。`app/server.py` 中 12 处对库内 JSON 列（`stage_a`/`stage_b`/`stage_c`/`meta_json`/`feedback_json`/`features_json`/`review_json`/`items_json`/`slots_json`/`versions_json`/`variables_json`）的解析，原有 **10 处为裸 `json.loads` 无保护**——字段被外部导入数据污染或历史写入残留时，`JSONDecodeError` 直接冒泡导致整页 500（日志中已实际出现于 `/api/questions/{id}`、`/api/dashboard`、`/api/essays/{id}/deconstruct`）。现全部经 `safe_json` 降级为默认值，接口稳定返回 200。
- **导入规范化（写侧）**：新增 `norm_json_field(raw, empty)`。`/api/import` 原将外部数据的 JSON 字段**原样入库**（dict 型会直接绑定失败，截断字符串会污染库表）。现 dict/list 序列化为 JSON 串、非法串丢弃为 NULL，脏数据不入库。
- **并发读安全**：`app/db.py` 的 `connect()` 补齐 `journal_mode=WAL`、`busy_timeout=30000`、`timeout=30.0`、`synchronous=NORMAL`；保留 Python 默认事务托管以维持 `conn.commit()` 的原子提交语义。`do_GET`/`do_POST` 的 `conn` 改为入口即初始化为 `None`，避免异常发生在 `db.connect()` 之前时 `finally` 中 `conn.close()` 抛 `NameError` 掩盖真实异常。
- **5xx 可观测性**：新增 `Handler.log_exception()`，把异常类型、消息与 traceback 落到 `app/data/server.log`（格式 `[app][ERROR] GET /path -> Type: msg`）。此前 5xx 只在响应体带 trace，日志里只有状态码，排障无迹可寻。
- **附带修复**：自检的脏数据清理逻辑曾把 `M2019-B-1` 的 `features_json`/`review_json` 一并置空，导致范文亮点缺失；改为备份-原样还原，并补跑该篇预评测，恢复 `essays.review_json` **80/80** 全量落库。
- **自检增项**：`scripts/self_test.py` 静态检查 +3、需求核对 23 → 24 项。其中「脏 JSON 字段不致接口 500」为**行为级验证**（注入非法 JSON 后请求 6 个相关接口，全部须 200）。

**expected_regressions（本版本回归关注点）**：

1. **`safe_json` 不得掩盖真实数据问题**：字段非法时降级为空值而非抛错，但**不得**把「合法 JSON 解析出错误的结构」当作正常；`essay_review_of` 仍保留 `review_json` 的存在性判断。
2. **`norm_json_field` 不得改变正常导入语义**：合法 JSON 字符串必须原样保留（含中文与转义），仅 dict/list 与非法串走转换分支；`/api/export` → `/api/import` 往返后数据须完全一致。
3. **WAL 不得影响事务原子性**：同一连接内多条语句仍由 `conn.commit()` 一次性提交，`/api/templates/custom` 的「INSERT 后取 lastrowid 再 UPDATE」路径须保持正确。
4. **自检的脏数据注入必须完整还原**：`M2019-B-1` 的 `features_json`/`review_json` 属范文预评测资产，注入前须备份、结束后原样还原，不得置空；注入数据须带唯一标记，清理时按标记精确删除，不得误删其他行。
5. **`conn = None` 初始化不得改变异常语义**：仅避免 `finally` 中的 `NameError`，异常本身仍须原样冒泡并被 `log_exception` 记录。
6. **既有评审口径与前端行为不变**：STAGE_A/B/C 结构、档次判定、范文亮点展示、记录命名均不得受本轮影响。

**验证**：`regression.py` 8/8 PASS；`self_test.py` **75/75 检查通过、24/24 需求核对通过**（status=PASS）；并发压力验证 18 线程 × 3 轮（DELETE + LLM 长写 + 5 读接口并发）**18317 次请求零 5xx**；`test_file/` 三篇模板文走通批改 + 范文对比链路，结论见 `报告/测试文件批改核验报告.md`。

## v1.8.2 补强 — 2026-11-26 · 风雪主题 UI、2025/2026 真题补全、核心模块优化

**改动范围（数据扩充 + 视觉升级 + 模块优化，无评审口径/prompt 变更）**：

- **2025/2026 真题补全**：`data/seed/exam_data.json` 40→**44 题**（E2025-A/B、E2026-A/B）。2025/2026 B 节均为图表作文，记为 `Postgrad1B_Chart`（不误录图画作文）；图表数据按任务给定数值录入（未归一化、未补类别、未虚构调查年份/样本/地区）；只补题目不补范文，`note` 标注「范文待补充、来源 URL 待联网复核」。数据库 `INSERT OR IGNORE` 幂等迁移。
- **风雪主题 UI（Snowbound Writing Studio）**：`app/static/style.css` tokens 由苹果绿改为雪境配色（极夜深蓝 `#071426`/雪原白 `#eaf3fb`/雾凇蓝 `#6d8ebb`/极光青 `#6fd6d0`）；雪粒微动效 + 极光渐变 + 玻璃卡片；字号升级；`prefers-reduced-motion` 冻结动效；**批改维度色语义不变**（语法红/词汇橙/句法紫/衔接蓝/内容青）。便携版同步同一组 token。
- **核心模块优化**：批改表单补「小作文用时」输入；模考复盘 `f6_decision` 增加 `total_time_min`（支持仅大/仅小/均未填），无用时/纠结数据时明确提示「未提供…数据」不编造。
- **三模块测试**：`scripts/test_with_test_file.py` 由「批改+对比」扩展为「批改+对比+模考复盘」三模块，含无 meta 数据缺失提示校验。

**expected_regressions**：
1. 题库 40→44、范文 80 不变；`self_test.py` 计数与主题词覆盖同步更新。
2. 模考复盘 schema 新增 `total_time_min`，不影响既有 `time_allocation` 字段契约。
3. 风雪主题只改 CSS tokens 与装饰动效，不改 ID/组件/维度标注语义；`前端 ID 引用完整` 与 `分色标注前端落地` 仍绿。

**验证**：`regression.py` 8/8；`self_test.py --no-llm` 68/68 检查、26/26 需求；`test_with_test_file.py` 三模块全通过。

## v1.8.2 — 2026-11-26 · 需求-设计-差距-约束全量梳理、苹果风格 UI、F2/F6 落地、P1 结构验证

**改动范围（文档 + 功能新增 + 视觉升级）**：

- **三份文档沉淀**：新增 `文档/核心需求与功能详细设计.md`（需求五维度 → F1–F15 映射，补全 F2/F6 详细设计）、`文档/约束文档.md`（功能/数据边界、INV-01~10、输出纪律、评审口径、隐私、目录、变更协议、质量门槛唯一入口）、`报告/需求-实现交叉匹配与差距分析报告.md`（绿/缺口/可优化三栏）。
- **F2 功能句构建**：`app/analysis.py::f2_build` + `PARA_FUNC_SIGNALS` + `DIRECTION_TEMPLATES`；`app/llm.py::llm_f2_build + SYS_F2`；`POST /api/f2`；写作练习页新增「③ 功能句构建」（topic_core + 功能句 + 段落功能 → match + detail_directions）。
- **F6 模考复盘**：`app/analysis.py::f6_decision` + 用时基准；`app/llm.py::llm_f6_decision + SYS_F6`；`GET|POST /api/mock-review`；`submissions.f6_json` 列；新增第 10 导航页「模考复盘」+ 第 9 个指引页。
- **苹果风格 UI 升级**：`app/static/style.css` 重写光/暗 token 为 Apple 中性灰白 + 品牌绿（`#f5f5f7` 底、`#1d1d1f` 墨、`#1d7a4d` 主色）；侧边栏磨砂玻璃（backdrop-filter）；胶囊按钮/分段控件；卡片 18px 圆角 + hover 上浮；苹果缓动；便携版同步同一组 token。
- **P1 结构验证**：新增 `scripts/p1_semantic_validation.py`，5 篇真实作文 + 2 对抗样本，验证 INV-02（C 只用 B 错误 ID，5/5）与 A 拦截（HALT 不产出 B/C，2/2）；`/api/meta.pipeline_verified_pending` 置 false；报告落 `报告/P1语义验证报告.md`。
- **版本对齐**：prompt_version / meta.version / export schema_version / 前端版本 统一 1.8.2；validate.py 支持 1.8.2；self_test 需求核对增至 23 项、检查 68 项。

**expected_regressions（本版本回归关注点）**：

1. **F3 三阶段不变量**：F2/F6 新增不得破坏 INV-02/INV-06；`regression.py` 仍须 8/8。
2. **评审口径不变**：F2/F6 的 LLM 提示词必须经 `with_review()` 注入 `prompts/review.txt`，不新增独立评分逻辑；本版不触碰 review.txt 与 STAGE_B/C 评审。
3. **前端 ID 与指引页**：新增 tab-f2 / page-mock-review / page-guide-mock-review 后，指引页数 8→9，「前端 ID 引用完整」与「指引页 9 个独立 section」须仍绿。

**验证**：`regression.py` 8/8 PASS；`self_test.py --no-llm` 68/68 检查、26/26 需求全绿；`scripts/p1_semantic_validation.py` p1_pass=true（5/5 INV-02、2/2 A 拦截）。

## v1.8.1 — 2026-11-26 · 第五份素材消化（1.27 大作文模板）、模板逻辑库扩展

**改动范围（数据资产扩充 + 前端展示增强，无评审口径变更）**：

- **零依赖 PDF 解码器**：新增 `scripts/pdf_text_extract.py`。`作文/1.27考研英语大作文模板（英一英二通用）.pdf` 的文本层为 Identity-H + 每字体独立 ToUnicode CMap，`workbuddy-pdf` CLI 报 `cannot read the input PDF`（md/txt/structure/png/decrypt 均失败）。本脚本自行完成 xref 解析 → 页序遍历 → 字体资源→CMap 映射 → CID 还原 → 按用户空间坐标（TD 位移乘 Tm 线性变换）重建文本，产出 88 页约 10.8 万字符。
- **模板逻辑库扩展**：新增 `scripts/playbook_big27.py`，把上述素材归纳进 `data/template_playbook.json` 的 `big_essay`：
  - `sentence_plans`：**第二段原因分析七方案**（举例论证 / 宾语从句+定语从句 / 主宾同位从句 / not only 倒装 / 虚拟语气恐吓 / 对比论证 / 比喻句），每方案含公式、组装步骤、待选句、可替换词、搭配库与适用边界；
  - `six_aspects`：**六大方面主题词库**（社会 / 文化 / 自然 / 个人 / 交流 / 科技），各含核心、目标、方式、主题词；
  - `paragraph_frame` / `chart_desc` / `picture_desc` / `essay_desc`：三段公式、图表第一段五类场景待选句（动态单方向 / 动态多方向 / 静态图 3D / 双图表 / 万能场景）、图画描述与主题阐述、文字作文改写与态度；
  - `study_plan`：练习节奏建议。
  - `source.files` 由 4 增至 5，**「作文/」目录素材全部消化完毕**。
- **前端呈现**：`app/static/app.js` 新增 `renderBig27()`，模版库「大作文」分区增加七方案、六大方面、三段公式、图表/图画/文字作文描述与练习建议区块；`app/static/style.css` 新增 `ul.en-list` 英文句式样式；`app/index.html` 更新模版库说明文案。
- **便携版记录命名同步修复**：自检核对时发现便携版仍是旧口径（对比页下拉、对比弹窗下拉、批改结果徽章、错题本条目四处显示 `#ID · 时间戳`），当场修复——新增 `questionLabel`/`submissionTitle`/`recordLabel` 三函数（与主应用同规则），mock 层 `/api/submissions` 回传 `title`/`label`/`name`、`/api/analyze` 回传 `label`，时间统一 `.replace("T"," ")`。
- **自检增项**：`scripts/self_test.py` 静态检查 +3（「1.27 大作文模板素材已解码并归纳」「七方案 / 六大方面前端渲染」「便携版记录可读命名（对象+时间）」），需求核对 21 → 23 项。

**expected_regressions（本版本回归关注点）**：

1. **评审口径不变**：v1.8.0 确立的 `review.txt` 唯一提示词、`with_review()` 注入点、分维度颜色约定均不得改动；本版**不触碰** `prompts/review.txt` 与 `app/llm.py` 的评审逻辑。
2. **prompt_version 不变**：仍为 1.8.0（本次仅扩充素材资产，不构成评审口径变更，故不改版本号，避免触发 §8 的 prompt 递增协议）。
3. **playbook 数据结构向后兼容**：新增键全部挂在 `big_essay` 子对象与顶层 `study_plan`，原有 `picture` / `chart` / `skeleton` / `small_essay` / `theme_words` 的键名与结构不变，`/api/template-playbook` 契约不变。
4. **不复制整段范文**：新增内容只保留可迁移的逻辑与句式骨架，单条英文不超过一句，且必须服务于「写自己的句子」；不得出现整段背诵素材。
5. **前端不破坏既有渲染**：`renderPlaybook()` 的三个分支（大作文 / 小作文 / 主题词库）原有输出必须保持，新增区块仅在大作文分支追加；`en-list` 样式不得影响其他列表。
6. **便携版命名与主应用一致**：便携版四处记录显示（对比页下拉 / 对比弹窗下拉 / 批改结果徽章 / 错题本条目）必须统一为「批改对象 + 时间」，不得残留 `#ID · 时间戳`；便携版仍走本地规则引擎，不得因此引入任何 fetch 或模型调用。
7. **目录归类不变**：新增脚本归 `scripts/`，新增数据归 `data/`，本报告归 `报告/`；根目录不新增散落文件。

**验证**：`regression.py` 8/8 PASS；`self_test.py` **71/71 检查通过、23/23 需求核对通过**（status=PASS）；`test_file/` 三篇模板文走通批改 + 范文对比链路，结论见 `报告/测试文件批改核验报告.md` 与 `报告/v1.8.1-第五份素材消化与模板逻辑库扩展报告.md`。

## v1.8.0 — 2026-11-26 · 评审口径统一（review.txt）、记录命名、范文预评测、模板逻辑库、目录归类

**改动范围（prompt 口径变更 + 功能新增）**：

- **review.txt 统一评审口径**：新增 `prompts/review.txt`（唯一权威提示词），`app/llm.py` 以 `with_review()` 注入 STAGE_B、STAGE_C、句子点评、表达纠错、表达自测、范文预评测。核心口径：唯一标尺为最高档；不为挑错而挑错；客观错误（语法/搭配/句法/逻辑/跑题/格式）必改；可平替给建议并给替换句；亮点必标；span 逐字可回溯；不出查重率与官方档次。
- **分维度颜色标注**：语法红、词汇橙、句法紫、衔接蓝、内容青、建议黄、亮点绿；前端 `mark.g-*` 与图例；同一处按 grammar > syntax > lexis > cohesion > content 取色。
- **批改记录可读命名**：`submissions.title`（如 `19大作文`），列表/弹窗/仪表盘/错题本统一显示 `名称 · 时间`；启动时按题号回填历史记录。
- **范文预评测本地化**：`essays.review_json` + `scripts/precompute_essay_reviews.py`（可断点续跑）；`/api/compare` 返回 `model_review`/`model_highlights`，`/api/essays/<id>/deconstruct` 返回 `review`，新增 `POST /api/essays/<id>/review`。
- **模板逻辑库**：新增 `data/template_playbook.json` 与模版库第四子功能「④ 模板逻辑」，归纳 `作文/` 目录 4 份素材（大作文图画/图表分类与框架、满分/简化/速通三档骨架、小作文三分归元法、七类核心价值观主题词库）。
- **目录归类**：根目录只留入口类文件与代码目录；新增 `文档/`（权威规格与说明）、`报告/`（阶段与验收报告）、`便携版/`（单文件 HTML）、`prompts/`；后续新增报告一律写入 `报告/`。
- 提示词版本 1.7.0 → 1.8.0（settings.prompt_version 同步）。

**expected_regressions（本版本回归关注点）**：
1. STAGE_B/C 的 schema 与校验器关系不变：`error_list` 字段、`dimension_summary` 计数、rubric 逐字、upgrade_paths 指向真实错误 ID 均须继续 PASS（`scripts/regression.py` 8/8）。
2. STAGE_B 新增 `highlights` 字段不得触发 INV-06（可背诵整段）误判——correction/highlight 一律截断为单句。
3. 范文全文仍只读；`band_claim` 仍为「参考范文（来源未标档次）」；不得出现官方档次声明。
4. 题库 40/范文 80/主题 100/模板 40 计数不变；历史 submissions 可读、可导出/导入；api_key 留痕仍脱敏。
5. 目录调整后所有路径引用（README、CLAUDE、skills、self_test）同步更新，必要文件检查仍全绿。

**验证**：`regression.py` 8/8；`self_test.py` 含新增 6 项静态检查与 3 项接口检查；test_file 三篇模板文走通批改 + 对比链路。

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
