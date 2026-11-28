# PRODUCT_DESIGN · 统一学习闭环产品设计（Phase 1）

> 版本：v2.8.0 基线 · 设计日期 2026-11-28
> 依据：三份架构文件 + Phase 0 审计结论 + 现有 schema 2 学习数据表
> 原则：复用现有数据表与业务逻辑，不新建重复实体；不改变 A→B→C 批改不变量。

---

## 1. 用户任务地图（需求 → 系统结果）

| 层级 | 用户需求 | 系统应提供 | 现有落点 |
|---|---|---|---|
| 认知 | 写什么、评分看什么 | 真题任务、审题、评分依据 | 题库/审题/批改 |
| 诊断 | 哪里有问题 | 原文定位、错误维度、证据 | 批改结果（总评+雷达+定位）|
| 理解 | 为什么错、正确写法 | 中文解释、局部修改、语域说明 | 批改 error 详情 |
| 学习 | 怎样避免再犯 | 可迁移方法、知识关联、微练习 | 弱项建议、句型库 |
| 训练 | 如何针对性练 | 错误类型/句子/段落/整题练习 | 微练习 drill、出题 quiz |
| 迁移 | 换题还会不会 | 新题复练、跨主题、掌握验证 | 缺（需打通）|
| 复盘 | 是否进步、下一步 | 证据型能力画像、趋势、待复练 | 弱项频次（待升级）|
| 备考 | 考场稳定完成 | 模考流程、时间分配 | 模考已移除（不再纳入）|

---

## 2. 统一学习闭环（核心流程）

```
作文/练习证据 → 问题归类 → 学习目标 → 讲解/示例 → 针对性练习 → 新题迁移 → 掌握验证 → 更新学习记录
```

**闭环每步的现有数据表映射**（schema 2 已具备，无需新建表）：

| 闭环步骤 | 数据实体 | 状态 |
|---|---|---|
| 证据 | `writing_sessions` + `essay_versions` + `assessments` | ✅ 已有 |
| 问题归类 | `error_instances`（canonical_type / skill） | ✅ 已有 |
| 学习目标 | `skill_states`（skill_id + status + priority + due_at） | ✅ 已有 |
| 针对性练习 | `practice_attempts`（现有）+ `revision_tasks` | ✅ 已有 |
| 复练/迁移验证 | `review_events`（skill_id + result） | ✅ 已有 |
| 掌握更新 | `skill_states`（status + evidence_count 更新） | ✅ 已有 |

> **关键缺口**：这些表已落地，但**服务端读写链路 + 前端入口尚未完整打通**（审计确认 API 清单无 `/api/skill-states`、`/api/learning-tasks` 等）。Phase 2 的核心是把闭环真正串起来。

---

## 3. 学习任务模型（复用现有表，补 1 个轻量视图）

不新建 `learning_tasks` 表——`skill_states` + `revision_tasks` + `review_events` 已能表达"任务 + 状态 + 证据 + 复练"。

**统一任务语义**（由现有表组合派生）：

| 概念 | 表达方式 |
|---|---|
| 任务唯一 ID | `skill_id`（复用 `error_instances.canonical_type` 作为技能字典键）|
| 来源 | `error_instances.submission_id` / `assessment_id` |
| 训练目标 | `error_instances.canonical_type` + `skill` |
| 学习目标描述 | 由 `canonical_type` → 中文弱项名（复用 `etypeZh`）|
| 练习类型 | 复用 `practice_attempts.kind`（drill/quiz/self_test/…）|
| 状态 | `skill_states.status`（learning / reviewing / mastered / paused）|
| 证据 | `error_instances` + `review_events` |
| 下一步 | `revision_tasks.status`（pending → resolved）|

---

## 4. 练习类型分层（复用现有，不强行统一题型）

| 练习类型 | 现有落点 | 认知操作 |
|---|---|---|
| 识别 | 微练习 connector（判断）| 判断自然度/语域 |
| 提取 | 表达自测（回忆）| 回忆表达/句型 |
| 局部改写 | 微练习 correct（改错）| 修复原句问题 |
| 句子构建 | 出题 sentence_completion / paragraph_skeleton | 独立完成句子 |
| 段落组织 | 出题 paragraph_skeleton | 组织 2–4 句 |
| 整题应用 | 作文批改（新题）| 新真题应用 |
| 考场模拟 | （模考已移除，不纳入）| — |

> 原则：统一的是**记录、反馈、复练、查询接口**，不是把所有练习变成同一种题型。主题写作不打分、表达自测不打分等既有约束保留。

---

## 5. 掌握度策略（透明规则，不做复杂 AI）

- 单次完成仅记 `review_events.result`，不代表掌握。
- 同一 `skill_id` 在不同时间 ≥2 次正确，且至少 1 次在新题/新语境 → `skill_states.status = mastered`。
- 复练失败 → `status = reviewing`，降低 `priority`。
- `evidence_count` 记录证据数；UI 显示依据（完成次数、最近结果）。
- 样本不足（evidence_count 低）→ UI 显示「样本较少，暂不判断」。

---

## 6. 页面信息架构（现有 10 页 → 8 个一级入口映射）

MD 文档建议 8 个一级导航，但**现有 10 页已对应**，不新增页面，优先通过入口/层级整合：

| 建议一级入口 | 现有页面 |
|---|---|
| 学习工作台 | `overview`（已有洞察卡 + 今日目标，强化待复练）|
| 真题与任务 | `questions` |
| 写作工作台 | `correction` |
| 批改与对比 | `compare` |
| 学习中心 | `knowledge` |
| 训练中心 | `practice` + `weakness`（微练习）|
| 成长档案 | `weakness`（升级为证据型）|
| 设置与数据 | `settings` |

---

## 7. 验收标准（Phase 2 MVP 的原子验收点）

1. 批改完成后，`error_instances` 已写入（canonical_type 归类正确）。
2. 从弱项页可创建/查看对应 `skill_states`（状态 + 优先级 + 待复练）。
3. 复练提交后写 `review_events`，并更新 `skill_states`（evidence_count + status）。
4. 一次复练成功/失败可追溯（source_id → 作文/练习证据）。
5. A→B→C 批改不变量在 `regression.py` 仍 8/8。

---

## 8. 后续 Phase 衔接

- **Phase 2**：打通「批改发现弱项 → 创建复练 → 完成练习 → 记录证据」端到端（服务端读写 `skill_states`/`review_events`/`revision_tasks` + 前端弱项/复练入口）。
- **Phase 3**：统一练习记录 + 弱项证据型档案。
- **Phase 4**：范文迁移 + 学习中心检索。
- **Phase 5**：首页行动工作台 + UI 精修。
- **Phase 6**：学习效果验证（复练完成率、同类错误复发率）。
