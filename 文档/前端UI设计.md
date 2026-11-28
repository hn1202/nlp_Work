# 前端 UI 设计总结

> 适用对象：`app/index.html` + `app/static/style.css` + `app/static/motion.css` + `app/static/app.js` + `app/static/ui-motion.js`
> 对应规格 §16（工作台升级）、§17.2（分维度颜色约定）、§21（四季主题系统）与 §22（动效体系）
> 最近更新：2026-11-28 · v2.12.0（核心页面布局重构：批改分段 tab、首页行动条、范文分析条、弱项结论条、构建器三栏、模版库分类栏）

---

## 一、技术形态

**零依赖原生前端**，无框架、无构建、无 Node：

- 单页应用（SPA）：`navigate()` 切换 `.page` 区块，无路由库；
- 模板渲染：原生模板字符串 + `esc()` 转义，无虚拟 DOM；
- 状态：页面级局部变量 + `localStorage`（键：`wb_theme` / `wb_font` / `wb_season_mode` / `wb_season` / `wb_draft_essay` / `wb_today`）。
- **文件分工（v2.4.0 起）**：`style.css` 管颜色/布局/静态组件；`motion.css` 管所有 `@keyframes`、编排类与动效降级；`app.js` 管业务渲染；`ui-motion.js` 管交互反馈动画（DOM 观察 + 事件捕获，**app.js 零改动**）。

设计考量：file:// 便携版与本地服务共用同一套交互心智；任何人可用记事本维护；新增动画只动 `motion.css` + `ui-motion.js` 两个文件。

---

## 二、设计系统（Design Tokens）

全部收敛在 `:root` + 四季/深色/字号覆写块（`style.css`），是唯一改色入口。**禁止各页面重复硬编码主题色**。

### 2.1 令牌分层结构

```text
:root                        基础令牌（默认=秋季浅色）
[data-season="spring|summer|autumn|winter"]  四季色板（浅色）
[data-theme="dark"]                          深色中性底
[data-theme="dark"][data-season="…"]         深色下各季节主色相
:root[data-font="small|large"]               字号分级
```

### 2.2 令牌清单

| 类别 | 令牌 | 说明 |
| --- | --- | --- |
| 中性面 | `--bg` / `--card` / `--surface` / `--surface-2` / `--ink` / `--muted` / `--line` / `--line-soft` | 背景→卡片→次级面→文字→描边 |
| 主色 | `--primary` / `--primary-2` / `--primary-soft` / `--accent` / `--accent-soft` | 品牌色与强调色 |
| 语义色 | `--good` / `--bad` / `--warn` / `--info`（各配 `-bg`） | 成功/错误/警告/信息 |
| 批改维度 | `--lexis` / `--syntax` / `--cohesion` / `--content`（各配 `-bg`） | 词汇橙/句法紫/衔接蓝/内容青 |
| 渐变 | `--primary-grad` / `--brand-grad` / `--hero-grad` / `--stat-grad` / `--cta-grad` | 克制使用 |
| 阴影 | `--shadow` / `--shadow-sm` / `--ring` / `--hover-bg` | 两级投影 + 焦点环 |
| 尺寸 | `--r` / `--r-lg` / `--r-sm` / `--space-1…8` / `--sidebar-w` / `--content-max` | 圆角/间距/侧栏宽/内容上限 |
| 动效 | `--ease` / `--ease-spring` / `--dur-fast` / `--dur` / `--dur-slow` | 缓动与时长 |
| 字体 | `--font-sans` / `--font-mono` / `--fs-*` | 系统字体栈 + 八档字号 |
| 氛围 | `--season-glow-1/2` / `--season-amb-bg` | 季节装饰色（不参与可读性） |

### 2.3 字体与字号

```css
--font-sans: -apple-system, …, "PingFang SC", "Microsoft YaHei", sans-serif
--font-mono: ui-monospace, …, Consolas, monospace   /* 英文句式 code 用 */
```

`--fs-aux/body/sub/title/editor/h1/hero/stat/band` 八档，`--fs-editor`（17px）刻意偏大服务写作场景；`--fs-band`（36px）用于档次数字。

---

## 三、四季主题系统（v1.8.4 核心）

**四季不是换颜色，而是四套完整视觉氛围**：共享同一套布局与组件结构，不改变任何业务逻辑与功能位置。

| 季节 | 主色 | 氛围关键词 | 氛围背景 `--season-amb-bg` |
| --- | --- | --- | --- |
| 春「花间清晨」 | 嫩绿 `#4f9e5f` + 柔粉 `#d98aa0` | 清新、轻盈、成长 | 顶部柔粉 + 左侧嫩绿径向光晕 |
| 夏「海岸日光」 | 海蓝 `#0e8fae` + 青绿 `#1fa89a` | 明亮、活力、清爽 | 顶部海蓝光晕 + 底部青绿渐变 |
| 秋「暖金书页」 | 琥珀 `#c07a2e` + 焦糖 `#b0592a` | 沉静、温暖、专注 | 暖金径向光晕（纸张质感） |
| 冬「雪境静谧」 | 冰蓝 `#4a6fa5` + 银灰 `#6b7fa3` | 纯净、冷静、精致 | 冰蓝 + 雾蓝光晕 |

### 3.1 ThemeManager（唯一主题状态源）

`app.js` 中 `ThemeManager` 集中管理，**不允许各页面自行判断主题**：

- 模式：`auto`（默认，按北半球日历季节：春 3–5 月 / 夏 6–8 月 / 秋 9–11 月 / 冬 12–2 月）与 `manual`（手动）。
- 持久化：`wb_season_mode`（auto/manual）、`wb_season`（手动季节），刷新后恢复。
- 手动优先级最高，日期不可覆盖；可随时切回自动。
- `apply()` 统一写入 `<html data-season data-theme data-font>`，切换平滑过渡（CSS `transition` 于 `body` 与各面），**不重置正在编辑的作文/表单**。
- 入口：侧栏「四季主题」五格选择器 + 首页「四季主题」大卡片选择器（`renderConsole()`）。

### 3.2 装饰动效纪律

- 氛围层 `.ambience` 为 `position:fixed; pointer-events:none` 的纯 CSS 径向渐变，超低频漂移（16s），**不影响输入/编辑/滚动**。
- `prefers-reduced-motion: reduce` 下全部动效冻结、`.ambience::after` 停摆、`.reveal` 强制显示。

---

## 四、布局骨架

```text
┌──────────┬────────────────────────────────────┐
│ sidebar  │ topbar（页题 + 主说明 + 深浅/字号切换）│
│ 品牌区    ├────────────────────────────────────┤
│ 分组导航  │  .page 内容区（同一时刻只显示一个）    │
│ 四季选择  │                                    │
│ 底部状态  │                                    │
└──────────┴────────────────────────────────────┘
```

- **sidebar**：256px 固定左侧，`.nav-item`（图标 + 文案），激活态左侧 3px 主色条 + 渐变图标；底部内嵌四季选择器。
- **导航分组**：工作台（总览/使用指引）· 学习（题库/批改/对比）· 复盘（弱项/复盘）· 训练（练习/模版库）· 系统（设置）。
- **topbar**：页题 + 副标题，右侧深浅切换 + 字号分级 + 引擎徽章。
- **内容区**：卡片流 + `grid-2`/`grid-3` 多列（1100px 断点折单列）；桌面端充分利用横向空间。

---

## 五、组件清单

| 组件 | 类名 | 说明 |
| --- | --- | --- |
| 卡片 | `.card` + `.card-head` | 内容容器，头区「标题 + 右侧辅助说明」 |
| 按钮 | `.btn`（`primary`/`soft`/`ghost`/`small`/`link`/`cta`） | 主操作实底、次操作浅底、CTA 渐变 |
| 徽章 | `.badge`（`ok`/`warn`/`info`/`mono`） | 状态标注（引擎/版本/节次） |
| 页签 | `.tabs` / `.tab` / `.tabpane` | 题库/练习/模版库共用 |
| 弹窗 | `.modal` / `.modal-mask` / `.modal-head` / `.modal-body` | 唯一全局弹窗容器，毛玻璃遮罩 |
| 分屏 | `.split` / `.split-pane` / `.split-handle` | 批改页左右分栏，中缝拖拽调宽 |
| 三栏工作台 | `.workbench` / `.wb-pane` / `.wb-pane-head` | 模板构建工作区 |
| 步骤导航 | `.step-nav` / `.step-item` | 模板构建左栏步骤定位 |
| 四季选择 | `.season-picker` / `.season-dot` / `.season-opt` | 侧栏五格 + 首页大卡 |
| 学习控制台 | `.goal-card` / `.goal-track` / `.goal-step` | 首页今日目标（CTA 渐变卡） |
| 快捷卡 | `.quick-grid` / `.quick-card` | 首页功能/季节入口 |
| 空态/加载 | `.empty-state` / `.e-icon` / `.skeleton` | 统一空态与骨架屏 |
| Hero | `.hero-card` / `.hero-art` / `.chip-float` | 总览大卡 + 季节问候 |
| 标注 | `mark.g-*` | 见下节 |
| 句式清单 | `ul.en-list` + `code` | playbook 英文待选句 |

---

## 六、分维度颜色标注体系（核心特色，语义不变）

批改结果与范文对比中，**每个问题按维度着色、亮点统一绿色**，原文与反馈双向联动：

```css
mark.g-grammar   语法 → 红（--bad 系）
mark.g-lexis     词汇 → 橙（--lexis 系）
mark.g-syntax    句法 → 紫（--syntax 系）
mark.g-cohesion  衔接 → 蓝（--cohesion 系）
mark.g-content   内容 → 青（--content 系）
mark.g-highlight 亮点 → 绿（--good 系）
```

实现要点：前端 `DIM_CLS` / `DIM_ZH` / `errorCls()` / `dimTag()` 做维度→类名映射，`legendHtml()` 生成图例；`highlightAll()` 对匹配片段全量标注；`locateSpan()` 逐字回溯定位。**颜色有且只有维度含义**，图例常驻。

---

## 七、交互模式

| 模式 | 位置 | 行为 |
| --- | --- | --- |
| 双向定位 | 批改/对比 | 点错误条目→原文 span 高亮滚动；点原文→定位反馈 |
| 分屏拖拽 | 批改页 | 左「提交作文」右「批改结果」，中缝拖拽调宽 |
| 段落对照 | 对比页 | `整篇对照 / 段落对照` 切换，按空行分段左我右范对齐 |
| 模板构建 | 模版库② | 三栏工作台：步骤导航 + 槽位卡 + 候选 chip（点击填入/拖拽排序）+ 实时预览 + 体检 |
| 草稿自动保存 | 批改页 | 输入防抖写 `localStorage`，刷新恢复 |
| 专注计时 | 写作练习 | `focusSeconds`，提交不自动清零 |
| 四季切换 | 全局 | 选择后立即应用、平滑过渡、不丢编辑内容 |
| 今日目标 | 首页 | `wb_today` 本地追踪批改/微练习完成数 |

---

## 八、页面结构速览

| 页面 | 结构要点 |
| --- | --- |
| **总览** | hero（季节问候）→ 今日训练目标 CTA 卡 → 统计带 → 仪表盘 + 四季主题 → 推荐训练 + 当前弱项 → 功能导航九宫格 → 规格状态 |
| **使用指引** | 指引中心 hub + 8 个独立指引页（三段式） |
| **真题题库** | 年份/节筛选 + 题目列表 → 详情（审题/范文只读/弹窗对比） |
| **作文批改** | 左右分屏：左提交表单，右三阶段结果（空态提示完整） |
| **范文对比** | 对照选择 + 整篇/段落对照切换 + 评分依据 + 双栏标注 + 范文拆解 |
| **弱项归纳** | 频次条形图 + 归纳建议 + 错题本 + 微练习闭环 |
| **写作练习** | 专注计时 + 三页签（模板句/主题/功能句） |
| **模版库** | 四页签；②模版构建为三栏工作台 |
| **设置** | DeepSeek 配置（api_key 脱敏）+ 存档导出/导入 |

---

## 九、响应式与可访问性

- **断点**：1100px（多列折单）、1180px（workbench 折单）、900px（侧栏转横向、四季选择隐藏）。
- **弹窗**：`role="dialog"` + `aria-modal`，ESC/遮罩/关闭钮三路可关。
- **分屏手柄**：`role="separator"` + `aria-label`。
- **数字**：计时器 `font-variant-numeric: tabular-nums` 防跳动。
- **动效降级**：`prefers-reduced-motion` 全冻结。

---

## 十、设计原则（本项目 UI 纪律）

1. **令牌优先**：改视觉只动 `:root`/季节覆写块，不动组件规则；
2. **低饱和大留白**：浅底深字、柔和圆角、两级轻投影，无大面积色块；
3. **单主色贯穿 + 四季换肤**：每季一个主色相贯穿主按钮/激活态/强调，语义色只用于反馈；
4. **标注不喧宾**：分色标注是「批改语义」而非装饰，图例常驻；
5. **信息密度分级**：`muted small` 辅助 → 正文 → 卡片标题 → 页题，四级字阶；
6. **工作台优先**：批改/对比/构建/复盘采用分屏或三栏，减少纵向堆叠与低价值卡片；
7. **同口径复用**：同一渲染函数服务多个入口，口径永不漂移；
8. **写作场景优先**：编辑区 17px、草稿自动保存、专注计时——为长时间写作优化；
9. **动效服务任务**：页面切换淡入、卡片 hover 反馈、弹窗自然进出、季节氛围低频；禁止过度弹跳/无意义粒子/影响阅读的持续动画；
10. **空态完整**：每个工作区都有图标 + 标题 + 说明的空态，避免「功能缺失感」；
11. **动效集中一处**：所有 `@keyframes` 只在 `motion.css`，`style.css` 不再写动画关键帧；交互反馈统一由 `UIMotion` 接线，不在业务函数里手动加类。

---

## 十一、动效体系（v2.4.0 新增）

### 11.1 文件分层

| 文件 | 职责 | 改动纪律 |
|---|---|---|
| `app/static/style.css` | 颜色令牌 / 四季主题 / 布局 / 静态组件 | 不再含任何 `@keyframes` |
| `app/static/motion.css` | 动效令牌 + 全部关键帧 + 编排类 + reduced-motion 降级 | 新增动画只改这里；唯一动效入口 |
| `app/static/ui-motion.js` | UIMotion 交互反馈控制器 | 只做响应动作动画；app.js 零改动 |

### 11.2 动效令牌（`motion.css` 的 `:root`）

`--dur-1/2/3`（120/240/520ms 三档时长）、`--ease-out/in-out`、`--stagger-1…5`（0–240ms 编排延迟）、`--font-editorial`（英文/数字衬线，中文仍 sans）、`--grid-unit`/`--rule-color`（稿纸对齐基线）、`--z-rail/sidebar/modal/toast`（统一层级）。

### 11.3 编排类与任务节点

| 动画 | 触发 | 实现类 |
|---|---|---|
| A→B→C 顺序揭示 | 批改完成（与串行业务同构，为动画高潮） | `.motion-stagger` + 错项 `.motion-enter` |
| 导航方向转场 | 点击导航（前进/后退方向感） | `.motion-nav-fwd/back` |
| 提交状态 | 批改中→完成/失败 | `.btn.is-busy/.is-done/.is-error` |
| toast 弹性 / 按钮 ripple | 提示、点击 | `.motion-toast` / `.ripple-dot` |
| 数字滚动 | 统计首次载入（只播一次） | `.motion-count` |
| 定位聚光 / 墨水落下 / 双栏滑入 | 点错定位、模板填入、对比切换 | `.motion-spot` / `.motion-ink` / `.motion-diff` |
| 氛围粒子 | 常驻低频 | `.amb-*`（≤10 粒子，仅 transform/opacity） |

### 11.4 降级与纪律

- `prefers-reduced-motion: reduce` 下所有关键帧由全局 `animation-duration:.001ms !important` + 编排类 `animation:none` 双重冻结，内容照常可见；
- 动画只作用于 `transform`/`opacity`（个别 box-shadow），不改文字颜色对比度；
- 四季 × 深浅 8 组合下批改维度色语义不变；
- 校验：`scripts/ui_contract_check.py`（6 项全绿）+ `tests/test_ui_contract.py`（5 单测含反证）；
- 详细契约见 `文档/UI升级契约.md`，方案见 `文档/前端UI体验升级方案.md`。
