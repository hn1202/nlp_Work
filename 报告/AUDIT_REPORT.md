# AUDIT_REPORT · 现状审计报告（Phase 0）

> 审计时间：2026-11-28 · 基线：app **v2.7.2** / schema **2**
> 方法：以当前工作区真实代码、数据、测试为准，逐项核对文档描述与代码事实；不凭记忆、不擅自填补冲突。

---

## 一、项目事实概览

| 维度 | 事实 |
|---|---|
| 技术栈 | Python 标准库 HTTP 服务（`app/server.py`）+ SQLite（`app/db.py`）+ 原生 HTML/CSS/JS（`app/index.html` + `app/static/*`），绑定 127.0.0.1:8765，零第三方依赖 |
| 交付形态 | 主应用（服务端）+ 便携版单文件 HTML（`便携版/考研写作工具-便携版.html`） |
| app 版本 | `app/server.py::APP_VERSION = "2.7.2"`（`meta.version` / `export.schema_version` 均正确引用） |
| schema 版本 | `app/db.py::SCHEMA_VERSION = 2` |
| prompt 版本 | `prompts/review.txt` 头部 = **1.8.0**；`db.py` settings 默认 = **1.8.3**（⚠️ 冲突，见 §五） |

---

## 二、导航页面（10 页，SPA `navigate()`）

`overview`(总览) · `guide`(使用指引) · `questions`(真题题库) · `correction`(作文批改) · `compare`(范文对比) · `weakness`(弱项归纳) · `practice`(写作练习) · `knowledge`(模版库) · `builder`(模版构建，v2.7.2 独立页) · `settings`(设置)

> ⚠️ **模考复盘（mock-review）不在导航中**，功能已移除（见 §六）。

---

## 三、后端 API 清单（21 个端点）

`analyze` / `compare` / `dashboard` / `drill` / `error-book` / `essays` / `export` / `health` / `import` / `import-text` / `knowledge` / `meta` / `questions` / `sentence-bank` / `settings` / `submissions` / `template-playbook` / `templates` / `trends` / `uploads` / `weakness`

> 已无 `/api/mock-review`。新增 `import-text`。

---

## 四、数据库（19 张表）

`assessments` · `content_store` · `error_instances` · `essay_versions` · `essays` · `expression_tags` · `key_descriptions` · `practice_attempts` · `questions` · `review_events` · `revision_tasks` · `settings` · `skill_states` · `submissions` · `template_custom` · `template_sentences` · `topics` · `writing_sessions`

> schema 2 相比早期版本新增学习数据表：`assessments`/`error_instances`/`essay_versions`/`review_events`/`revision_tasks`/`skill_states`/`writing_sessions`（R1 阶段落地）。`submissions` 保留 `f6_json` 列（模考复盘遗留，仅兼容历史数据）。

---

## 五、数据资产（实测数量）

| 资产 | 文件 | 数量 | schema_version |
|---|---|---|---|
| 真题 | `data/seed/exam_data.json` | **44**（2005–2026，A/B 各 22） | — |
| 范文 | 同文件 | **88**（44×2） | — |
| 练习主题 | `data/topics.json` | 100 | 1.0 |
| 模板句库 | `data/templates.json` | 40 | 1.0 |
| 句型库 | `data/sentence_bank.json` | sentence_patterns **81** / build_blocks **116** | 3.1 |
| 高级表达 | `data/expression_notes.json` | expression_groups **22**（176 条）/ corrections 5 / trend 11 | 3.1 |
| 评分标准 | `data/rubric.json` | A/B 五档 | — |
| 词汇分级 | `data/lexical_tier.json` | T1–T4 | — |
| 模板逻辑库 | `data/template_playbook.json` | 大作文/小作文/主题词库等 | — |

---

## 六、模考复盘真实状态（重点核实项）

- **结论：功能已移除。**
- 证据：导航无 `mock-review` 页面；`app/server.py` 无 `/api/mock-review` 端点；`app/analysis.py`/`app/llm.py`/`app.js` 无 `f6_decision`/`renderMockReview`。
- `app/db.py` 第 260 行注释明确：「v1.8.2 遗留：模考复盘结果缓存（F6，模块已移除；列保留以兼容历史数据）」。
- 矛盾：CLAUDE.md 仍写「核心功能：…模考复盘」、快速路由有 F6、回归要求「模考复盘四模块」。**需用户决策：轻量重建，或从文档移除 F6 描述。**

---

## 七、测试工具

`scripts/validate.py`（单响应 INV/schema 校验）· `regression.py`（结构回归 8/8）· `self_test.py`（全量自检，--no-llm）· `test_with_test_file.py`（test_file 三模块）· `ui_contract_check.py`（UI 契约 6/6）· `tests/test_ui_contract.py`（纯函数单测）· `control.py`（启停）

---

## 八、文档冲突清单（不静默改写，列出待决策）

| # | 冲突项 | 事实 A | 事实 B | 建议 |
|---|---|---|---|---|
| 1 | prompt 版本 | `review.txt` 头部 = 1.8.0 | `db.py` settings = 1.8.3；`validate.py` 支持到 1.8.3 | 以 review.txt 实际内容为准，统一其一 |
| 2 | 模考复盘 | CLAUDE.md 仍列为核心功能 + F6 | 代码/导航/API 已移除 | 用户决策 |
| 3 | 报告/ 目录 | R0「归档后清空」 | `self_test.py` 仍要求目录存在 → 基线 FAIL | 同步 self_test 断言 |
| 4 | test_file 范围 | CLAUDE.md 写「四模块」 | 实际覆盖「批改/对比/弱项」三模块 | 与 #2 联动统一 |

---

## 九、未知项 / 待确认

1. `prompt_version` 1.8.3 的来源与 review.txt 头部 1.8.0 的差异，需确认哪一个是权威。
2. `sentence_patterns` 81（早期为 84）是否因去重/治理而减少，需确认是否有意。
3. 便携版功能对等范围（是否含 builder 独立页）需核对。
4. 学习数据表（schema 2）的写入链路与「掌握度/复练」前端入口的实际联通程度，需进一步代码追踪。

---

## 十、结论

项目已演进为「**学习数据表 + 独立构建页 + 总评优先批改 + 证据定位 + 版本治理**」的较完整状态，**不建议全面推倒重建**。当前首要工作：
1. 修复 §八 的 4 处文档/测试不一致；
2. 打通「批改→弱项→复练→迁移验证」闭环（R1 数据表已具备基础）；
3. 按用户决策处理模考复盘去留。

详见 `MODULE_DECISION_MATRIX.md` 与 `TEST_BASELINE.md`。
