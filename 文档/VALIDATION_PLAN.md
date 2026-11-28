# VALIDATION_PLAN · 学习效果验证方案（Phase 6）

> 版本：v2.11.0 基线 · 2026-11-28
> 目标：验证功能是否实际帮助学习，而非只验证代码运行。
> 原则：指标定义透明；样本不足时明确不下结论；不提前引入复杂 ML。

---

## 1. 验证指标（可解释、有数据来源）

| 指标 | 定义 | 数据来源 | 计算 |
|---|---|---|---|
| 复练完成率 | 已复练的弱项 / 全部弱项 | `skill_states` + `review_events` | `review_events` 中 `skill_id` 去重数 / `skill_states` 总数 |
| 同类错误复发率 | 复练后同一 `canonical_type` 再次出现的比例 | `error_instances`（按时间） | 某弱项复练后再次被批改标为同类错误的比例 |
| 迁移练习表现 | 新题/新语境中的正确率 | `review_events`（`source_id` 跨题目） | 跨 `question_id` 复练的 `result=ok` 比例 |
| 任务完成时间 | 完成一次复练/批改的耗时 | `writing_sessions`（started_at/completed_at） | 时间差 |

## 2. 数据基线（当前已具备）

- `error_instances`：批改错误（canonical_type + span + 时间）。
- `skill_states`：弱项状态（priority/evidence_count/status）。
- `review_events`：复练记录（skill_id + result + reviewed_at）。
- `writing_sessions`：写作会话（started_at/completed_at）。
- `practice_attempts`：练习记录（kind + feedback_json）。

> 均为 Phase 2/3 已接线的 schema 2 表，无需新增数据结构即可计算上述指标。

## 3. 评估方法（透明规则，不做黑盒 AI）

1. **样本门槛**：某 `skill_id` 的 `evidence_count < 3` → UI 显示「样本较少，暂不判断」，不计算掌握结论。
2. **复练完成率**：仅统计 `status != paused` 的 skill，避免被暂停项拉低。
3. **同类错误复发率**：需 ≥2 次复练证据才计算，避免单次偶然。
4. **迁移验证**：`review_events` 中跨 `question_id` 的 `ok` 才计入「迁移成功」。
5. **结论呈现**：所有指标附「样本量 N」，不给无样本的百分比。

## 4. 自适应推荐（数据充分后才评估）

- 前置条件：至少积累 10 次以上批改 + 30 次以上复练证据。
- 在数据充分前，推荐规则沿用现有**可解释规则**（优先级 = 频次 + 最近出现 + 待复练状态）。
- 数据充分后，可评估「按弱项优先级排序 + 间隔重复」的简单启发式，不引入机器学习。

## 5. 验收标准

1. 上述 4 个指标均有 SQL 可计算（无需新表）。
2. 样本不足时前端明确提示「样本较少」。
3. 不声称「已掌握」除非满足透明规则（≥2 次正确 + 新语境）。
4. 不因验证功能影响 A→B→C 批改不变量。

---

## 六、Phase 0–6 总览（本轮全部完成）

| Phase | 内容 | 状态 |
|---|---|---|
| 0 现状审计 | 3 份审计报告 + 基线测试 + 4 处文档冲突 | ✅ |
| 1 学习闭环设计 | `文档/PRODUCT_DESIGN.md` | ✅ |
| 2 最小闭环 MVP | 批改→弱项→复练→掌握（skill_states/review_events 接线） | ✅ v2.9.0 |
| 3 统一练习与弱项档案 | revision_tasks 修改任务闭环 | ✅ v2.10.0 |
| 4 范文迁移与学习中心 | 可迁移表达 + 一键复制 | ✅ v2.11.0 |
| 5 工作台与 UI 精修 | 首页待复练行动入口 | ✅ v2.11.0 |
| 6 学习效果验证 | 本验证方案（指标定义，不改代码） | ✅ 本文件 |
