# UI 升级契约（前端单一事实源）

> 用途：后续任何 UI 升级，AI 与维护者**先读这一份**，再按需查源码局部。
> 目标：把"读 3000 行代码再动手"变成"读契约 + 跑校验器 + 定点改"。
> 配套校验：`python scripts/ui_contract_check.py`（改前跑一次拿基线，改后跑一次验完整）。
> 最后更新：2026-11-27 · 对应 v2.4.0（P0–P3 动效体系落地）
> **新增文件**：`app/static/motion.css`（唯一动效层）、`app/static/ui-motion.js`（交互反馈控制器）。
> 下次动效相关改动**只改这两个文件**，不改 `style.css` 的动画规则、不改 `app.js` 的业务函数。

---

## 0. 给我（AI）的提问模板

你下次只需这样描述，我即可精准执行，无需你提供路径或背景：

```text
按 UI 契约升级：<一句话说要改什么效果>
约束：保留全部功能/ID/接口（默认，不必重复）
优先级：P0/P1/P2/P3（可省略，我按方案判断）
```

我会：读本契约 → 跑校验器拿基线 → 定点改文件 → 跑校验器 + 三件套测试 → 截图验收。

---

## 1. 技术栈与硬约束

| 项 | 值 | 不可更改 |
| --- | --- | --- |
| 架构 | Python 标准库 + SQLite + 原生 HTML/CSS/JS SPA | ✅ |
| 框架 | 无 React/Vue/构建工具 | ✅ |
| 字体 | 仅系统字体栈，禁止网络字体（`file://` 便携版约束） | ✅ |
| 主题 | 四季 `data-season` + 深浅 `data-theme` + 字号 `data-font`，由 `ThemeManager` 统一管理 | ✅ |
| 业务 | `/api/*`、数据表、`data-page`、元素 ID、批改 A→B→C 串行 | ✅ |

**改色唯一入口**：`style.css` 的 `:root` 与 `[data-season]`/`[data-theme]` 覆写块。组件规则里禁止硬编码主题色。

---

## 2. 令牌索引（改视觉先查这里）

| 用途 | 令牌 | 定义位置 `style.css` |
| --- | --- | --- |
| 页面底 / 卡片 / 次级面 | `--bg` `--card` `--surface-2` | `:root` ~10 行 |
| 文字 / 弱文字 / 描边 | `--ink` `--muted` `--line` `--line-soft` | `:root` ~10 行 |
| 主色 / 强调 | `--primary` `--primary-2` `--primary-soft` `--accent` | `:root` + 四季块 |
| 语义色 | `--good` `--bad` `--warn` `--info` | `:root` |
| 批改维度色 | `--lexis` `--syntax` `--cohesion` `--content` | `:root`（**语义固定，勿改含义**） |
| 圆角 / 阴影 / 焦点环 | `--r` `--r-lg` `--shadow` `--shadow-sm` `--ring` | `:root` |
| 间距 | `--space-1…8` | `:root` |
| 字号 | `--fs-aux/body/sub/title/editor/h1/hero/stat/band` | `:root` + `[data-font]` |
| 缓动 / 时长 | `--ease` `--ease-spring` `--dur-fast` `--dur` `--dur-slow` | `:root` |
| 氛围 | `--season-glow-1/2` `--season-amb-bg` | 四季块 |
| 动效（已落地 P0） | `--dur-1/2/3` `--ease-out/in-out` `--stagger-1…5` `--font-editorial` `--grid-unit/rule-color` `--z-rail/sidebar/modal/toast` | **`motion.css` 的 `:root`**（唯一动效令牌入口） |
| 静态组件 hover 去位移 | `.stat:hover{transform:none}` | `motion.css` 覆盖层 |

**动效分层约定（v2.4.0 起强制）**：
- `style.css` = 颜色/布局/静态组件；`motion.css` = 所有 `@keyframes` + 编排类 + reduced-motion 降级。
- 新增动画一律写进 `motion.css`，禁止在 `style.css` 或组件内联写 `@keyframes`。
- 交互反馈动画由 `ui-motion.js` 的 `UIMotion` 统一接线（DOM 观察 + 事件捕获，app.js 零改动），禁止在业务函数里手动加动画类。

---

## 3. 页面与容器落点（定点修改用）

| 页面 | `<section id>` | 主要渲染函数（`app.js`） | 关键 ID |
| --- | --- | --- | --- |
| 总览 | `page-overview` | `loadMeta` `loadDashboard` `renderGoalCard` `renderRecommend` `renderConsoleWeak` | `stats` `dashboard-body` `goal-card` `season-console` `console-recommend` `console-weak` |
| 使用指引 | `page-guide` + `page-guide-*` | `renderGuideHub` `renderGuide` | `guide-hub` `data-guide-hero` |
| 真题题库 | `page-questions` | `loadQuestions` `showQuestion` `loadTrends` | `q-list` `q-detail` `q-count` |
| 作文批改 | `page-correction` | `fillPrompt` `c-run`(事件) `renderCompare` | `c-essay` `c-prompt` `c-results` `correction-split` |
| 范文对比 | `page-compare` | `renderCompareView` `renderComparePara` `renderCompare` | `cmp-submission` `cmp-essay` `cmp-result` |
| 弱项归纳 | `page-weakness` | `loadWeakness` `loadErrorBook` `loadDrill` | `weak-ranking` `weak-summary` `errorbook-list` `drill-box` |
| 写作练习 | `page-practice` | `loadQuiz` `quizDraw` `loadKeyDesc` `renderFocus` | `quiz-*` `focus-timer` `focus-toggle` |
| 模版库 | `page-knowledge` | `loadKnowledge` `spRenderNav` `renderBuild` `loadPlaybook` | `sp-*` `build-*` `pb-*` |
| 设置 | `page-settings` | `loadSettings` | `set-*` `archive-*` |

**导航切换唯一入口**：`navigate(page)`（`app.js` ~125 行）。新增页面必须同时加 `TITLES`、`data-page` 按钮、`page-<id>` 区块、`navigate()` 分支。

---

## 4. 组件类白名单（复用优先，勿造新轮子）

| 组件 | 类名 | 何时用 |
| --- | --- | --- |
| 容器 | `.card` `.card-head` | 通用内容容器 |
| 按钮 | `.btn` + `.primary/.soft/.ghost/.small/.link/.cta` | 所有操作 |
| 徽章 | `.badge` + `.ok/.warn/.info/.mono` | 状态标注 |
| 页签 | `.tabs` `.tab` `.tabpane` | 多子功能切换 |
| 弹窗 | `.modal` `.modal-mask` `.modal-head` `.modal-body` + `openModal()` | 浮层 |
| 分屏 | `.split` `.split-pane` `.split-handle` + `initSplit()` | 左右两栏可拖拽 |
| 三栏 | `.workbench` `.wb-pane` `.wb-pane-head` | 模板构建等三栏工作台 |
| 步骤 | `.step-nav` `.step-item` | 真实序列的步骤定位 |
| 四季 | `.season-picker` `.season-dot` `.season-opt` | 主题选择 |
| 控制台 | `.goal-card` `.goal-track` `.goal-step` `.quick-grid` `.quick-card` | 首页 |
| 空态/加载 | `.empty-state` `.e-icon` `.skeleton` | 无数据/加载中 |
| 标注 | `mark.g-grammar/.g-lexis/.g-syntax/.g-cohesion/.g-content/.g-highlight` | 批改语义色 |
| 动效编排（已落地） | `.motion-enter` `.motion-stagger` `.motion-count` `.motion-rail` `.motion-nav-fwd/back` `.motion-toast` `.motion-spot` `.motion-ink` `.motion-diff` | `motion.css`，由 `UIMotion` 打类 |
| 稿件叙事 | `.writing-rail` `.rail-step(.done/.active)` `.manuscript-text` | `motion.css`，流程轨在批改页顶部 |
| 按钮状态 | `.btn.is-busy/.is-done/.is-error` `.ripple-dot` | `motion.css`，由 UIMotion 观察 `#c-status` 打类 |

**UIMotion 提供的行为**（`app/static/ui-motion.js`）：导航方向转场 / 提交按钮 loading→完成 / toast 弹性 / 统计 count-up / 按钮 ripple / 批改 A→B→C stagger / 定位聚光 / 对比双栏滑入 / 模板墨水高亮 / 计时器运行态。全部在 `prefers-reduced-motion` 下自动禁用且内容照常可见。

---

## 5. 改动 SOP（按顺序，别跳步）

1. **读契约** → 确认落点与令牌。
2. **跑基线**：`python scripts/ui_contract_check.py`，记录当前状态。
3. **定点改**：只改契约指出的文件/函数；新增 UI 逻辑放独立模块，不塞进 `app.js`。
4. **验完整**：再跑 `ui_contract_check.py`，确认 ID 引用、降级覆盖、令牌无绕过。
5. **跑测试**（涉公共样式/组件必跑）：`python scripts/regression.py`、`python scripts/self_test.py --no-llm`、`python scripts/test_with_test_file.py`。
6. **截图**：四季 + 深浅组合逐页看，重点看文字对比与溢出。
7. **归档**：报告落 `version/v<版本>/`，不堆在 `报告/`。

---

## 6. 验收清单（交付前逐项打勾）

- [ ] 全部功能可用，无新增报错（`node --check` + 浏览器零 console error）
- [ ] 四季 × 深浅 8 组合文字可读，批改维度色语义未变
- [ ] `prefers-reduced-motion` 下所有动画冻结
- [ ] 无网络字体、无框架、无构建步骤
- [ ] 元素 ID / `data-page` / API 未改动
- [ ] `ui_contract_check.py` 全绿；回归 8/8；三模块 test_file 通过

---

## 7. 禁忌清单（改之前先看）

1. 不在组件规则里硬编码主题色（如 `color:#333`），一律用令牌。
2. 不改 `--lexis/--syntax/--cohesion/--content` 的语义对应（红/橙/紫/蓝/青是批改语言）。
3. 不给纯展示卡加常驻 hover 位移；不给非序列内容加 01/02/03。
4. 不让动画延迟关键操作（批改、提交、保存必须即时响应）。
5. 不把 UI 逻辑堆进已 1849 行的 `app.js`；新逻辑独立成模块。
6. 不引入网络字体、图标字体、CDN、框架。
7. 不删 `data-page`/元素 ID；新增页面要补齐 `TITLES` 与 `navigate()` 分支。
8. 便携版 `便携版/考研写作工具-便携版.html` 若需同步主题，单独立项，不混进主应用改动。

---

## 8. 校验器能查什么、不能查什么

`scripts/ui_contract_check.py` 检查（确定性、无模型推断；**v2.4.0 起同时读取 `style.css` + `motion.css`、`app.js` + `ui-motion.js`**）：
- `$('id')` / `getElementById('id')` 引用是否都能在 `index.html` 找到对应 `id`（含 ui-motion.js）
- 组件规则块是否绕过了令牌（硬编码主题色）
- `@keyframes` 是否在 reduced-motion 媒体查询中被完整冻结（跨两份 CSS）
- 动效令牌、层级令牌是否齐全
- 是否有网络字体 / 框架引用

配套：`tests/test_ui_contract.py` 5 个纯函数单测（含反证注入）。
**同步提醒**：新增 CSS/JS 文件时，必须同步更新 `scripts/ui_contract_check.py` 的 `CSS_FILES`/`JS_FILES` 与 `scripts/self_test.py` 的 `required` 列表和 `css` 拼接——否则会出现"校验盲点"（v2.4.0 P0 已踩过：self_test 只读 style.css 导致「视觉美化要素」误报 FAIL）。

**不能**替代：视觉对比度人工核验、动画观感截图、业务功能测试——这三件事按 SOP 第 5、6 步执行。
