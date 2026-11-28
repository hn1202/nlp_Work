# 新增 HTML 交叉对比与优化报告（v1.5.0 / 2026-11-26）

## 一、新增文件功能组成

分析对象：`英语作文十二合一.html`（2.9 MB，单文件、无外部依赖）。

它的功能可归为 12 类：

1. **题库/系列练习**：`series-ds`、`examChips`、`typeChips`、年份与题型筛选。
2. **模板句库**：`tplLibBody`、`myTplBtn`、`btnTplSave`，支持自定义模板入库（`custToLib`）。
3. **写作编辑器**：`editor`、`preview`、`pvMode`，边写边预览。
4. **抽题/骰子**：`diceBtn`，随机抽题。
5. **背诵/记忆卡**：`btnRecite`、`btnColorExp`，隐藏/显示英文与分色表达。
6. **自定义题目**：`custTitle`、`custEn`、`custZh`、`custPrompt`、`custSave`。
7. **打印与导出**：`printArea`、`btnCopy`，整页打印与复制。
8. **主题切换**：`themeBtn`、`data-theme`，明/暗色。
9. **新内容提示**：`updBanner`、`updOk`、`foldLog`。
10. **词汇/表达信息**：`wordInfo`、`sceneHint`、`fillInfo`。
11. **论证/趋势支架**：`swArg`、`swTrend` 及对应开关。
12. **本地持久化**：大量 `localStorage` 键，模板、题目、配色、进度均存浏览器。

它本质是一个**离线、单文件、以模板库为核心的写作工作台**，强在「随手打开、本地存档、模板拼装、背诵卡、专注写作」。

## 二、与本项目交叉对比

| 维度 | 新增 HTML | 本项目 | 结论 |
|---|---|---|---|
| 打开方式 | 单文件 file:// 即用 | Python 服务 + SQLite，另有双击启停 bat | 便携性本项目弱，已补单文件便携版 |
| 题库 | 内置系列题与自定题 | 2005—2024 共 40 题，来源 URL 可溯 | 本项目强在可溯源 |
| 范文 | 以模板/素材为主 | 每题 2 篇，共 80 篇公开范文 | 本项目强 |
| 批改 | 偏模板拼装与预览 | 三阶段 A→B→C + rubric + 证据句 + 校验器 | 本项目强 |
| 模型 | 无外部 API | DeepSeek 三阶段/弱项/点评/标签/自测 | 本项目强 |
| 模板与背诵 | 模板库、自定义、背诵卡、分色 | 40 模板句、8 标签表达，无背诵卡 | 借鉴背诵卡 |
| 写作体验 | 专注编辑、预览、打印、计时感 | 输入框 + 结果页 | 借鉴专注计时与分色打印 |
| 存档 | localStorage，导入导出友好 | SQLite，无导出 | 便携版借鉴 localStorage + JSON 存档 |

## 三、已采纳的优化升级

1. **背诵卡**：表达标签弹窗新增「背诵卡：隐藏英文」按钮，英文模糊化、中文提示保留，再点恢复；落点 `app/static/app.js: openExprModal`、`app/static/style.css: .expr-en.recite-hidden`。
2. **专注计时**：写作练习页新增 00:00 计时器，可开始/暂停/归零，提交练习不自动清零；落点 `app/index.html: focus-timer`、`app/static/app.js: focusSeconds/focusTimer`。
3. **分色打印/导出**：作文批改结果页新增「打印/导出标注页」按钮，`@media print` 保留红/黄/绿标注；落点 `app/static/app.js: window.print()`、`app/static/style.css: @media print`。
4. **单文件便携版**：把 40 题/80 范文/100 主题/40 模板/8 标签全部内嵌，改用 localStorage，并提供 JSON 存档导出/导入；落点 `考研写作工具-便携版.html`。
5. **不采纳项**：模板「拼装台」会把句子从原文语境剥离，容易诱导整段背诵，与项目「不输出可背诵完整段落」的不变量冲突，故只吸收背诵卡与本地存档机制，不引入拼装台。

## 四、本轮其他重要修复

- **STAGE A 误判根因**：旧逻辑把作文与 Directions 通用词（describe / picture / interpret）做重合率比对，用户 2019 大作文主题词重合率 0.88，但指令词重合率仅 0.07，被判 `off_topic` 并 HALT。现已改为只按 `topic_terms_en` 判相关性，并加入模型语义复核与防误判闸门。
- **标注式复盘**：模型指出的每个 `span` 在原文中红/黄高亮，右侧逐条给出改法与原因，等价于「作文错题本」，并可打印留存。
- **表达自测**：由「随机标签/模糊真题描述翻译」升级为「按最高档行文抽取开头/主体/结尾关键描述 → 写自己的句子 → 模型反馈 → 自动留痕可回看」。
