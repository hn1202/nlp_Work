const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({error: '返回不是合法 JSON'}));
  if (!res.ok || data.error) throw new Error(data.error || ('HTTP ' + res.status));
  return data;
}
const post = (path, body) => api(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});

let toastTimer = null;
function toast(msg) {
  const el = $('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
}

function openModal(title, html) {
  $('modal-title').textContent = title;
  $('modal-body').innerHTML = html;
  $('modal').classList.remove('hidden');
  document.body.style.overflow = 'hidden';
}
function setModal(html) { $('modal-body').innerHTML = html; }
function closeModal() {
  $('modal').classList.add('hidden');
  document.body.style.overflow = '';
}

/** 对所有匹配片段标注，避免只标首次出现；规则 [{span, cls}] */
function highlightAll(text, rules) {
  const src = String(text || '');
  const marks = new Array(src.length).fill(null);
  for (const r of (rules || [])) {
    const span = String(r.span || '');
    if (!span) continue;
    const tag = { cls: r.cls || '', eid: r.eid || null };
    let from = 0;
    while (true) {
      const idx = src.indexOf(span, from);
      if (idx < 0) break;
      for (let k = idx; k < idx + span.length; k++) if (!marks[k]) marks[k] = tag;
      from = idx + span.length;
    }
  }
  let out = '', buf = '', cur = null;
  const flush = () => {
    if (!buf) return;
    if (cur) out += '<mark class="' + cur.cls + '"' + (cur.eid ? ' data-eid="' + esc(cur.eid) + '"' : '') + '>' + esc(buf) + '</mark>';
    else out += esc(buf);
    buf = '';
  };
  for (let i = 0; i < src.length; i++) {
    const c = marks[i] || null;
    if (c !== cur) { flush(); cur = c; }
    buf += src[i];
  }
  flush();
  return out;
}

/* ---------- 标注颜色：与 prompts/review.txt §2 一致 ---------- */
const DIM_CLS = {grammar: 'g-grammar', lexis: 'g-lexis', syntax: 'g-syntax', cohesion: 'g-cohesion', content: 'g-content'};
const DIM_ZH = {grammar: '语法', lexis: '词汇', syntax: '句法', cohesion: '衔接', content: '内容'};
const DIM_ORDER = ['grammar', 'syntax', 'lexis', 'cohesion', 'content'];
// 错误类型 → 中文（覆盖本地规则 + 模型常见输出）
const ETYPE_ZH = {
  subject_verb_agreement: '主谓一致', spelling: '拼写', spelling_variant: '拼写变体', article: '冠词', tense: '时态',
  preposition: '介词', preposition_collocation: '介词搭配', verb_form: '动词形式', noun_number: '名词单复数',
  pronoun: '代词', punctuation: '标点', run_on: '连写句', fragment: '残缺句', structure_mix: '结构混杂',
  with_complex_structure: 'with 复合结构', as_clause_structure: 'as 从句结构', voice: '语态',
  relative_clause: '定语从句', relative_clause_ambiguity: '定语从句歧义', dangling_participle: '悬垂分词',
  concessive_clause: '让步从句', inverted_concession_clause: '倒装让步从句', existential_there_be: 'there be 句型',
  collocation: '搭配不当', basic_repetition: '表达重复', word_class: '词性/可数性', chinglish: '中式表达',
  register: '语体不当', register_spelling: '语体/拼写', connective_register: '连接词语体', word_choice: '用词不当',
  vague_word: '用词模糊', redundancy: '冗余表达',
  structure_monotony: '结构单调', sentence_pattern: '句式单一', parallel: '平行结构', parallelism: '平行结构',
  parallel_structure: '平行结构', comparison_parallelism: '比较平行结构',
  transition_missing: '衔接缺失', transition_misuse: '衔接误用', cohesion: '衔接问题',
  off_topic: '偏题/跑题', relevance: '相关性', logic: '逻辑问题', content_missing: '要点缺失',
  task_response: '任务回应', task_requirement_mismatch: '任务要求不符',
  suggestion: '改进建议',
};
function etypeZh(t) {
  const s = String(t || '');
  return ETYPE_ZH[s] || (s ? s.replace(/_/g, ' ') : '');
}
function errorCls(e) {
  if (!e) return 'bad';
  if (e.severity === 'suggestion') return 'warn';
  return DIM_CLS[e.dimension] || 'bad';
}
function dimTag(e) {
  const dim = e && e.dimension ? e.dimension : 'grammar';
  const cls = e && e.severity === 'suggestion' ? 'warn' : (DIM_CLS[dim] || 'bad');
  return `<span class="tag ${cls}">${esc(DIM_ZH[dim] || dim)}${e && e.severity === 'suggestion' ? '·建议' : ''}</span>`;
}
function legendHtml() {
  const items = [
    ['d-grammar', '语法错误·红'], ['d-lexis', '词汇问题·橙'], ['d-syntax', '句法问题·紫'],
    ['d-cohesion', '衔接问题·蓝'], ['d-content', '内容问题·青'],
    ['d-suggestion', '优化建议·黄'], ['d-highlight', '最高档亮点·绿'],
  ];
  return `<div class="legend">${items.map(([c, t]) => `<span class="legend-item"><i class="legend-dot ${c}"></i>${esc(t)}</span>`).join('')}</div>`;
}
function highlightRules(errors) {
  return (errors || []).map(e => ({span: e.span, cls: errorCls(e), eid: e.id || null}));
}
function highlightRulesGood(features) {
  return (features || []).map((f, i) => ({span: f.span, cls: 'g-highlight', eid: f.span || ('hi-' + i)}));
}

const TITLES = {
  overview: ['总览', '一切从真题开始，所有记录留在本地'],
  guide: ['使用指引', '每个功能一页讲清 · 首次使用建议先读'],
  questions: ['真题题库', '2005—2026 · 大小作文各 22 题 · 每题 2 篇可溯源范文'],
  correction: ['作文批改', '合规校验 → 多维批改 → 档次与升档路径'],
  compare: ['范文对比', '评分原文与证据优先，左右并排标注好坏'],
  weakness: ['弱项归纳', '从历史批改中定位高频错误'],
  practice: ['写作练习', '模版库出题 · 单句写作练习'],
  builder: ['模版构建', '题型 → 骨架 → 表达 → 成稿体检'],
  knowledge: ['模版库', '常见高级表达 · 模板逻辑'],
  settings: ['设置', '接入 DeepSeek 或兼容 OpenAI 的模型 API'],
  planner: ['写作构思', '从真题出发 · 审题定位 → 内容构思 → 提纲整理'],
  writing: ['作文写作', '从真题构思到完整写作'],
  myessays: ['我的作文', '统一管理草稿 / 待批改 / 已完成批改'],
  myoutlines: ['我的提纲', '独立保存的写作提纲库 · 年份 + 类型 + 名称'],
};
Object.keys(TITLES).filter(k => k !== 'guide').forEach(k => { TITLES['guide-' + k] = ['使用指引 · ' + TITLES[k][0], '分步操作说明与注意边界']; });

function navigate(page) {
  document.querySelectorAll('.page').forEach(p => p.classList.add('hidden'));
  const target = $('page-' + page);
  if (!target) return;
  target.classList.remove('hidden');
  document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
  const navKey = page.startsWith('guide-') ? 'guide' : (page === 'planner' ? 'questions' : page);
  const navBtn = document.querySelector(`.nav-item[data-page="${navKey}"]`);
  if (navBtn) navBtn.classList.add('active');
  const t = TITLES[page] || [page, ''];
  $('page-title').textContent = t[0];
  $('page-sub').textContent = t[1];
  window.scrollTo({top: 0, behavior: 'smooth'});
  if (page === 'guide') { renderGuideHub(); renderGuideProblems(); }
  if (page.startsWith('guide-')) renderGuide(page.slice(6));
  if (page === 'overview') loadDashboard();
  if (page === 'questions') { loadQuestions(); loadTrends(); }
  if (page === 'correction') loadQuestionOptions();
  if (page === 'compare') loadSubmissionOptions();
  if (page === 'weakness') { loadWeakness(); loadErrorBook(); loadDrill(); }
  if (page === 'practice') { loadQuiz(); }
  if (page === 'builder') loadBuildPage();
  if (page === 'knowledge') loadKnowledge();
  if (page === 'settings') loadSettings();
  if (page === 'planner') renderPlanner();
  if (page === 'writing') renderWriting();
  if (page === 'myessays') renderMyEssays();
  if (page === 'myoutlines') renderMyOutlines();
}

document.querySelectorAll('.nav-item').forEach(btn => btn.addEventListener('click', () => navigate(btn.dataset.page)));
$('hero-questions').onclick = () => navigate('questions');
$('hero-myessays').onclick = () => navTo('myessays', 'overview');
$('modal-close').onclick = closeModal;
$('modal-mask').onclick = closeModal;
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !$('modal').classList.contains('hidden')) closeModal(); });

// ---------- 使用指引 ----------
const GCOLORS = [
  ['#5757cf', '#eef0ff'], ['#0e9c96', '#e5f8f6'],
  ['#c26b2c', '#fff1e4'], ['#3b82c4', '#e8f3ff'], ['#a05bbd', '#f7ebff'],
  ['#b57a1c', '#fff7e5'], ['#19877a', '#e5f8f6'], ['#65718c', '#eef1f7'],
];
const GUIDES = {
  overview: {
    icon: '◈', title: '学习路线', tagline: '理解题目 → 积累构思 → 动手写作 → 对照提升',
    value: '一条从审题到升档的完整训练闭环。',
    problem: '不知道从哪开始、如何把零散练习串成系统提分路径。',
    when: '首次使用想建立学习路线；或练习一段时间后想明确下一步。',
    sections: ['路线', '闭环', '各模块关系'],
    steps: [
      {t: '理解题目', d: '在「真题题库」选题并审题：看图/图表/应用文 Directions，锁定核心主旨与必写要点。'},
      {t: '积累与构思', d: '在「写作构思」完成审题定位、内容构思与提纲整理；在「模版库」积累句型与高级表达。'},
      {t: '动手写作', d: '在「写作工作台」写正文、自动保存草稿；或直接到「作文批改」提交。'},
      {t: '对照与提升', d: '批改后用「范文对比」对照范文亮点，用「弱项归纳」定位高频错误并复练。'},
    ],
    result: '每个环节都留下本地记录，下一次从「我的作文」或「继续写作」无缝接着练。',
    pitfalls: ['不要跳过审题直接写作', '不要只看分数，要读证据句和升档路径', '范文是学习参考，不可整段照抄'],
    task: '打开「真题题库」选一道题，完成一次审题定位，作为第一篇作文的起点。',
    cta: {label: '从真题开始', page: 'questions'},
  },
  questions: {
    icon: '▤', title: '真题库与审题', tagline: '选题、审题、看范文与命题规律',
    value: '从 44 道真题出发，把「这道题到底要我写什么」弄清楚。',
    problem: '看不懂题目主旨，或不知道 Directions 有哪些必须写的点。',
    when: '拿到一道真题但不知如何下笔；想了解历年命题规律。',
    sections: ['筛选与详情', '审题要点', '命题规律', '范文'],
    steps: [
      {t: '筛选选题', d: '按年份、节次（A 小作文 / B 大作文）、关键词筛选；点题目查看详情。'},
      {t: '读审题结论', d: '右侧显示核心主旨、必写要点、偏题陷阱与 Directions 原文。'},
      {t: '看命题规律', d: '切到「命题规律」标签，看主题聚类与逐年主题。'},
      {t: '查参考范文', d: '点「查看并对比」读公开范文全文（只读对照，来源未标官方档次）。'},
      {t: '进入后续', d: '点「写作构思」进入构思工作台，或「用这道题批改我的作文」直接写作。'},
    ],
    result: '明确「看到了什么」和「这说明什么」，不再把画面表层描述当主旨。',
    pitfalls: ['图画题只描述不阐释', '图表题套用人物行为-道德品质逻辑', '小作文漏掉 Directions 明确要求的任务点'],
    task: '选一道大作文，写出你理解的核心主旨，再对照系统的审题结论核对。',
    cta: {label: '开始选题', page: 'questions'},
  },
  correction: {
    icon: '✎', title: '作文批改', tagline: '三阶段严格串行，分数可回溯',
    value: '把一篇作文拆成合规 → 逐句批改 → 档次判定三步，分数能回到原文证据。',
    problem: '不知道作文为什么得分不高，或想获得可执行的修改建议。',
    when: '写完一篇作文想系统评估；或想对比自己与目标档次的差距。',
    sections: ['提交', 'A 合规', 'B 逐句', 'C 档次'],
    steps: [
      {t: '选择或粘贴题目', d: '选真题自动填入，或直接粘贴 Directions 并选择题型。'},
      {t: '输入作文', d: '粘贴/上传 .txt/.docx，或从写作工作台带入；草稿自动保存。'},
      {t: '运行批改', d: '点「开始三阶段批改」，A→B→C 严格串行，A 不合规立即停止。'},
      {t: '读 B 逐句标注', d: '原文分色：语法红/词汇橙/句法紫/衔接蓝/内容青/建议黄/亮点绿。'},
      {t: '读 C 档次', d: '先看 rubric 原文与证据句，再看档次、评分区间与升档路径。'},
    ],
    result: '知道哪些是硬伤（必须改）、哪些是建议（可平替），以及下一步改哪里。',
    pitfalls: ['A 阶段词数不足或照搬题干会被拦截', 'C 只引用 B 的错误 ID，不新增错误', '配置模型时等待较长，未配置走本地规则'],
    task: '提交一篇作文，走完 A/B/C，记下 C 给出的升档路径第一条。',
    cta: {label: '提交一篇作文', page: 'correction'},
  },
  compare: {
    icon: '◫', title: '范文对比', tagline: '把问题句与范文亮点并排看',
    value: '先看评分依据，再左右对照「我的问题」与「范文亮点」，学到可迁移的写法。',
    problem: '知道有差距，但说不清范文好在哪、该怎么学。',
    when: '批改后想对照范文；或想知道高分表达长什么样。',
    sections: ['选择', '整篇/段落', '标注', '迁移'],
    steps: [
      {t: '选择记录与范文', d: '选一次批改记录，系统列出同题范文，点「生成对比」。'},
      {t: '核对评分依据', d: '先读 rubric 原文与证据句，确认分数可回溯。'},
      {t: '看整篇/段落', d: '整篇对比或按空行分段的段落对照，左右并排标注。'},
      {t: '读差异与迁移', d: '看范文结构点评与「可迁移表达」，把写法复制到自己的作文里。'},
    ],
    result: '每处问题都能对照范文的对应做法，形成「问题 → 范文做法 → 我的改写」闭环。',
    pitfalls: ['范文是学习参考，不是可整段照抄的模板', '没有批改记录时先提交一篇', '标注不等于官方阅卷意见'],
    task: '选一篇已批改作文，找出范文里一条你能用上的表达并改写到自己的句子。',
    cta: {label: '打开对比页', page: 'compare'},
  },
  weakness: {
    icon: 'weakness', title: '弱项归纳', tagline: '从历史批改定位高频问题',
    value: '把历次批改的错误聚合成频次，告诉你最该改什么、怎么练。',
    problem: '作文反复出现相同错误，或不知道长期该重点补哪块。',
    when: '批改过 1—2 篇以上，想看长期错误分布。',
    sections: ['频次', '错题本', 'AI 归纳', '复练'],
    steps: [
      {t: '读频次条形图', d: '按错误类型出现次数排序，点击定位错误名称。'},
      {t: '看错题本定位', d: '每条错误句 + 所在完整句 + 推荐改法，按类型分组。'},
      {t: '读 AI 归纳', d: '配置模型时给中文归纳与下周计划；否则本地规则摘要。'},
      {t: '做微练习', d: '从真实错误生成改错/连接词微练习，闭环掌握。'},
    ],
    result: '清楚自己的 Top 2 高频弱项，以及每个弱项对应的动手改写任务。',
    pitfalls: ['模型不可用时自动回退本地规则摘要', '频次来自真实批改，清空数据后需重新积累', '归纳只基于错误统计，不重新评价作文质量'],
    task: '查看你的频次排行，挑最高频的错误类型做一次对应的微练习。',
    cta: {label: '查看弱项', page: 'weakness'},
  },
  knowledge: {
    icon: '❖', title: '模版库', tagline: '高级表达 · 模版构建 · 模板逻辑',
    value: '把「能用、可改、不背范文」的写作骨架和表达积累成自己的武器库。',
    problem: '知道主旨但不知道主体段写什么、怎么组织结构、怎么用高级表达。',
    when: '需要段落框架、想积累地道表达、想系统掌握图画/图表/小作文套路。',
    sections: ['高级表达', '模版构建', '模板逻辑'],
    steps: [
      {t: '常见高级表达', d: '按大小作文标签查看 8 条 T4 表达，可「背诵卡」隐藏英文回忆，或用模型新增标签。'},
      {t: '模版构建：选择题型', d: '选小作文/大作文 + 具体题型（书信/通知/图画/图表）。'},
      {t: '选段落与骨架', d: '按开头/主体/结尾选句型骨架，点候选填入。'},
      {t: '填槽位与表达', d: '把 ___ 槽位换成话题内容，选对应高级表达，实时预览。'},
      {t: '检查与保存', d: '体检空段/未填槽位/缺衔接，保存成个人模板。'},
      {t: '读模板逻辑', d: '图画四类画面、图表趋势、小作文三分归元法、主题词库。'},
    ],
    result: '产出一套可改写、可复用的个人骨架，而不是死记硬背的范文。',
    pitfalls: ['骨架产出可改写句式，不是整段背诵答案', '新增表达来源 llm_generated，用前核对搭配', '不机械套模板，要按题目语境改写'],
    task: '用模版构建拼一个图画作文骨架，把三个 ___ 槽位填成你的话题。',
    cta: {label: '打开模版库', page: 'knowledge'},
  },
  practice: {
    icon: '◇', title: '写作练习', tagline: '模版库出题 · 单句主动输出',
    value: '用模板句/高级表达/真题关键描述做单句练习，练表达而非练分数。',
    problem: '想针对性练习某类表达，但不需要完整作文和档次评分。',
    when: '想碎片时间练句子、补弱项表达、或为写作热身。',
    sections: ['题型', '作答', '点评', '历史'],
    steps: [
      {t: '选择题型', d: '句子补全/段落骨架/高级表达/主题词填空/真题关键描述，按分类节次难度筛选。'},
      {t: '抽题作答', d: '点「换一题」，补全 ___ 槽位或按提示写一句英文。'},
      {t: '看点评', d: '查看问题、参考改法与本题参考表达。'},
      {t: '回看历史', d: '历次练习自动保存，可回看自己的输入。'},
    ],
    result: '每类表达都有即时反馈，但练习不打分、不生成整段。',
    pitfalls: ['练习≠批改：不进行考研档次评分', '只评单句、不生成整段', '输入仍会写入本地留痕'],
    task: '选「真题关键描述」题型，写一句并提交，看点评后改写一遍。',
    cta: {label: '去练习', page: 'practice'},
  },
  settings: {
    icon: '⚙', title: '设置与数据管理', tagline: '模型接入 · 主题 · 备份',
    value: '把模型、外观和本地数据管理清楚。',
    problem: '想接入自己的模型，或想备份/恢复本地学习数据。',
    when: '首次配置 API；或想切换四季/深色/字号、导出存档。',
    sections: ['API 配置', '外观', '数据备份'],
    steps: [
      {t: '配置模型 API', d: '填 Base URL、Key、模型名（DeepSeek 有预设）；留空走本地规则引擎。'},
      {t: '切换外观', d: '四季主题自动按日历季节，可手动固定；支持深浅色与字号。'},
      {t: '导出/导入存档', d: '把作文、练习、标签、设置导出为 JSON，换设备后导入继续。'},
    ],
    result: '模型就绪时右上角显示「模型已就绪」；密钥只存本机并脱敏显示。',
    pitfalls: ['Key 只存本机 SQLite，留痕写 ***redacted***', '导出档中的 Key 会被脱敏，需重新填', '不配置模型也能离线使用题库/规则批改/练习'],
    task: '检查右上角引擎徽章，若未配置就填入自己的 API（或确认离线可用）。',
    cta: {label: '前往设置', page: 'settings'},
  },
};
const GUIDE_KEYS = Object.keys(GUIDES);

const PROBLEMS = [
  {q: '看不懂题目主旨', go: 'guide-questions', d: '先做审题定位，区分「看到了什么」和「这说明什么」'},
  {q: '知道主旨但不知道主体段写什么', go: 'guide-knowledge', d: '用模板逻辑的七方案、六大方面展开主体段'},
  {q: '不知道如何组织作文结构', go: 'guide-knowledge', d: '用模版构建按开头/主体/结尾拼装骨架'},
  {q: '不知道如何使用高级表达', go: 'guide-knowledge', d: '常见高级表达标签 + 搭配说明 + 背诵卡'},
  {q: '不知道作文为什么得分不高', go: 'guide-correction', d: '三阶段批改给出可回溯的证据与升档路径'},
  {q: '作文反复出现相同错误', go: 'guide-weakness', d: '弱项归纳聚合高频错误 + 针对性微练习'},
  {q: '想针对性练习某类表达', go: 'guide-practice', d: '模版库出题的单句练习，不打分只练表达'},
];

function renderGuideHub() {
  $('guide-hub').innerHTML = GUIDE_KEYS.map((k, i) => {
    const g = GUIDES[k], c = GCOLORS[i % GCOLORS.length];
    return `<button class="guide-hub-card" data-guide="${k}"><span class="g-icon" style="background:${c[1]};color:${c[0]}">${g.icon}</span>
      <span class="guide-hub-num">${String(i + 1).padStart(2, '0')}</span>
      <h3>${esc(g.title)}</h3><p>${esc(g.tagline)}</p></button>`;
  }).join('');
  document.querySelectorAll('#guide-hub .guide-hub-card').forEach(el => el.onclick = () => navigate('guide-' + el.dataset.guide));
}
function renderGuideProblems() {
  const el = $('guide-problems'); if (!el) return;
  el.innerHTML = PROBLEMS.map(p => `<button class="problem-chip" data-go="${p.go}"><b>${esc(p.q)}</b><span>${esc(p.d)}</span></button>`).join('');
  el.querySelectorAll('[data-go]').forEach(b => b.onclick = () => navigate(b.dataset.go));
}
function renderGuide(key) {
  const g = GUIDES[key];
  if (!g) return;
  const sec = $('page-guide-' + key);
  const i = GUIDE_KEYS.indexOf(key), c = GCOLORS[i % GCOLORS.length];
  sec.querySelector('[data-guide-hero]').innerHTML = `<span class="hero-kicker">LEARNING GUIDE ${String(i + 1).padStart(2, '0')} / 08</span>
    <h2>${g.icon} ${esc(g.title)}</h2><p>${esc(g.value)}</p>`;
  sec.querySelector('[data-guide-hero]').style.background = `linear-gradient(120deg, ${c[0]}, ${c[0]}cc 65%, ${c[0]}99)`;
  const nav = GUIDE_KEYS.map((k, n) => `<button class="guide-nav-item${n === i ? ' active' : ''}" data-go="guide-${k}"><span class="g-icon" style="background:${GCOLORS[n % GCOLORS.length][1]};color:${GCOLORS[n % GCOLORS.length][0]}">${GUIDES[k].icon}</span>${esc(GUIDES[k].title)}</button>`).join('');
  sec.querySelector('[data-guide-nav]').innerHTML = nav;
  sec.querySelector('[data-guide-content]').innerHTML = `
    <div class="guide-block"><h4>解决什么问题</h4><p>${esc(g.problem)}</p></div>
    <div class="guide-block"><h4>适合什么时候用</h4><p>${esc(g.when)}</p></div>
    <div class="guide-block"><h4>操作步骤</h4><div class="guide-steps">${g.steps.map((s, n) => `<div class="guide-step"><div class="num">${n + 1}</div><div><h4>${esc(s.t)}</h4><p>${esc(s.d)}</p></div></div>`).join('')}</div></div>
    <div class="guide-block"><h4>关键结果如何理解</h4><p>${esc(g.result)}</p></div>
    <div class="guide-block"><h4>常见错误与注意</h4><ul>${g.pitfalls.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>
    <div class="guide-block guide-task"><h4>现在就练一下</h4><p>${esc(g.task)}</p><button class="btn primary" data-go="${g.cta.page}">${esc(g.cta.label)} →</button></div>`;
  const prev = GUIDE_KEYS[i - 1], next = GUIDE_KEYS[i + 1];
  sec.querySelector('[data-guide-foot]').innerHTML = `
    ${prev ? `<button class="btn ghost" data-go="guide-${prev}">← 上一功能：${esc(GUIDES[prev].title)}</button>` : ''}
    <button class="btn ghost" data-go="guide">返回指引目录</button>
    ${next ? `<button class="btn primary" data-go="guide-${next}">下一功能：${esc(GUIDES[next].title)} →</button>` : ''}`;
  sec.querySelectorAll('[data-go]').forEach(b => b.onclick = () => navigate(b.dataset.go));
}

// ---------- 总览 ----------
async function loadMeta() { /* 首页统计已并入 loadDashboard */ }
async function loadEngineBadge() {
  try {
    const d = await api('/api/settings');
    $('engine-badge').innerHTML = `<span class="badge ${d.settings.configured ? 'ok' : 'warn'}">${d.settings.configured ? '模型已就绪' : '本地规则引擎'}</span>`;
  } catch (e) { $('engine-badge').textContent = ''; }
}
async function loadDashboard() {
  const d = await api('/api/dashboard').catch(() => null);
  ThemeManager.renderWeather();
  ThemeManager.renderConsole();
  if (!d) return;
  const weak = await api('/api/weakness').catch(() => null);
  renderTodayAction(d);
  renderEssayStats(d);
  renderContinueWriting(d);
  renderHomeWeak(d, weak);
  renderHomePath();
  const ca = $('continue-all'); if (ca) ca.onclick = () => { $('me-status').value = 'writing'; navigate('myessays'); };
  const wg = $('home-weak-go'); if (wg) wg.onclick = () => navigate('weakness');
}

function renderTodayAction(d) {
  const el = $('today-action'); if (!el) return;
  const writing = d.recent_writing || [];
  const pending = d.essay_pending || 0;
  if (writing.length) {
    const top = writing[0];
    el.innerHTML = `<div class="card-head"><h3>今日行动</h3><span class="muted small">基于你的真实进度</span></div>
      <div class="action-strip">
        <div class="action-strip-item"><p class="muted small">上次写到</p><b>${esc(top.title || '未命名作文')}</b><p class="muted small" style="margin:4px 0 10px">${top.year || '自主练习'} · ${top.section === 'A' ? '小作文' : '大作文'} · ${(top.updated_at || '').slice(0, 16)}</p><button class="btn primary" data-continue="${top.id}">继续写作 →</button></div>
        <div class="action-strip-item"><p class="muted small">待批改</p><b>${pending} 篇</b><p class="muted small" style="margin:4px 0 10px">已完成、未批改的作文</p><button class="btn ghost" data-go="myessays">去处理 →</button></div>
      </div>`;
    const c = el.querySelector('[data-continue]'); if (c) c.onclick = () => openEssayDraft(top.id);
    const g = el.querySelector('[data-go]'); if (g) g.onclick = () => navigate('myessays');
  } else {
    el.innerHTML = `<div class="card-head"><h3>今日行动</h3></div>
      <div class="empty-state"><div class="e-icon">✍️</div><p style="margin:0 0 6px;font-weight:650">从一篇作文开始</p><p class="muted small" style="margin:0">还没有写作记录，从一道真题开始构思并写下第一篇。</p>
      <div class="toolbar" style="justify-content:center;margin-top:12px"><button class="btn primary" data-go="questions">进入真题题库</button><button class="btn ghost" data-go="correction">直接批改作文</button></div></div>`;
    el.querySelectorAll('[data-go]').forEach(b => b.onclick = () => navigate(b.dataset.go));
  }
}

function renderEssayStats(d) {
  const el = $('essay-stats'); if (!el) return;
  el.innerHTML = [
    ['累计作文', d.essay_total || 0, '全部入口'],
    ['未完成草稿', d.essay_writing || 0, '写作中'],
    ['待批改', d.essay_pending || 0, '已完成未批改'],
    ['已批改', d.essay_completed || 0, '完成 F3'],
  ].map(([k, v, s]) => `<div class="stat"><b>${v}</b><span>${k} · ${esc(s)}</span></div>`).join('');
}

function renderContinueWriting(d) {
  const el = $('continue-writing'); if (!el) return;
  const writing = d.recent_writing || [];
  if (!writing.length) {
    el.innerHTML = `<div class="empty-state"><div class="e-icon">🌱</div><p style="margin:0 0 6px;font-weight:650">暂时没有未完成的草稿</p><p class="muted small" style="margin:0">从一道真题开始，记录你的下一篇作文。</p><button class="btn ghost" data-go="questions" style="margin-top:10px">去真题题库</button></div>`;
    const b = el.querySelector('[data-go]'); if (b) b.onclick = () => navigate('questions');
    return;
  }
  el.innerHTML = writing.map(w => `<div class="list-item" data-continue="${w.id}" style="cursor:pointer">
    <div class="title">${esc(w.title || '未命名作文')} <span class="badge warn">未完成</span></div>
    <div class="meta">${w.year || '自主练习'} · ${w.section === 'A' ? '小作文' : '大作文'} · ${w.word_count} 词 · ${esc((w.updated_at || '').slice(0, 16))}</div>
  </div>`).join('');
  el.querySelectorAll('[data-continue]').forEach(b => b.onclick = () => openEssayDraft(b.dataset.continue));
}

function renderHomeWeak(d, weak) {
  const el = $('home-weak'); if (!el) return;
  const top = (d && d.top_errors && d.top_errors[0]) || null;
  const weakTop = (weak && weak.summary && weak.summary.top_weaknesses && weak.summary.top_weaknesses[0]) || null;
  if (!top && !weakTop) { el.innerHTML = '<div class="empty-state"><div class="e-icon">🌱</div>还没有批改记录，弱项会在批改后自动归纳。</div>'; return; }
  const items = (weak && weak.frequency_ranking || []).slice(0, 4).map(r => ({label: etypeZh(r.error_type), value: r.count}));
  el.innerHTML = (items.length ? hBars(items, {width: 260, labelW: 96, rowH: 28}) : '') +
    (weakTop ? `<p class="muted small" style="margin-top:8px"><b>最该改进</b>：${esc(etypeZh(weakTop.error_type))} — ${esc(weakTop.advice_zh || '')}</p>` : '');
}

function renderHomePath() {
  const el = $('home-path'); if (!el) return;
  const steps = [
    {n: 1, t: '真题选择与审题构思', s: '从 44 道真题开始，完成审题与构思', go: 'questions'},
    {n: 2, t: '独立写作与表达积累', s: '写作工作台 + 模板库 + 高级表达', go: 'writing'},
    {n: 3, t: '作文批改与范文对比', s: '三阶段批改，对照范文亮点', go: 'correction'},
    {n: 4, t: '弱项归纳与针对性提升', s: '高频错误复练，闭环掌握', go: 'weakness'},
  ];
  el.innerHTML = steps.map(s => `<div class="list-item" data-go="${s.go}" style="cursor:pointer">
    <div class="title"><span style="display:inline-grid;width:24px;height:24px;border-radius:50%;place-items:center;font-size:13px;background:var(--surface-2);margin-right:8px;font-weight:700">${s.n}</span>${esc(s.t)}</div>
    <div class="meta">${esc(s.s)}</div></div>`).join('');
  el.querySelectorAll('[data-go]').forEach(b => b.onclick = () => navigate(b.dataset.go));
}

// ---------- 真题 ----------
let currentQuestion = null;
document.querySelectorAll('#page-questions .page-tabs .tab').forEach(t => t.onclick = () => {
  document.querySelectorAll('#page-questions .page-tabs .tab').forEach(x => x.classList.remove('active'));
  t.classList.add('active');
  const bank = t.dataset.qtab === 'bank';
  $('qtab-bank').classList.toggle('hidden', !bank);
  $('qtab-trend').classList.toggle('hidden', bank);
  if (bank) loadQuestions(); else loadTrends();
});
async function loadQuestions() {
  const section = $('q-section').value, year = $('q-year').value, q = $('q-search').value.trim();
  const d = await api(`/api/questions?section=${section}&year=${year}&q=${encodeURIComponent(q)}`);
  $('q-count').textContent = d.questions.length + ' 题';
  $('q-list').innerHTML = d.questions.map(x => `
    <div class="list-item" data-id="${x.id}">
      <div class="title">${x.year} · ${x.section === 'A' ? '小作文' : '大作文'} · ${esc(x.topic_zh || '')}</div>
      <div class="meta">${esc(x.id)} · ${x.essay_count} 篇范文 · ${x.verified ? '来源已核实' : '来源待核'}</div>
    </div>`).join('') || '<p class="muted">没有匹配的题目。</p>';
  document.querySelectorAll('#q-list .list-item').forEach(el => el.addEventListener('click', () => showQuestion(el.dataset.id)));
}
async function showQuestion(id) {
  document.querySelectorAll('#q-list .list-item').forEach(e => e.classList.toggle('active', e.dataset.id === id));
  const d = await api('/api/questions/' + encodeURIComponent(id));
  currentQuestion = d;
  const q = d.question;
  $('q-detail').innerHTML = `
    <div class="tagrow"><span class="tag">${q.year}</span><span class="tag">${q.section === 'A' ? 'A节 小作文' : 'B节 大作文'}</span><span class="tag">${esc(q.task_type)}</span>${d.submissions.length ? `<span class="badge ok">你的 ${d.submissions.length} 篇作文</span>` : ''}</div>
    <div class="section-title">核心信息</div><div class="prose"><p>${esc(d.f1.core_message_zh)}</p></div>
    <div class="section-title">必写要点</div><ul>${d.f1.required_points.map(p => `<li>${esc(p)}</li>`).join('')}</ul>
    <div class="section-title">偏题陷阱</div><ul>${d.f1.deviation_traps.map(t => `<li><b>${esc(t.direction)}</b>：${esc(t.reason)}</li>`).join('')}</ul>
    <div class="section-title">Directions 原文</div><div class="prompt-box">${esc(q.prompt_text || '（来源未给出完整原文）')}</div>
    <p class="small"><a href="${esc(q.prompt_source_url || '#')}" target="_blank" rel="noreferrer">查看题目来源 ↗</a>${q.note ? ' · ' + esc(q.note) : ''}</p>
    <div class="section-title">公开范文（${d.essays.length} 篇）</div>
    ${d.essays.map(e => `<div class="list-item essay-item" data-essay="${e.id}" style="cursor:default">
      <div class="title">${esc(e.source_name)} <span class="badge">${esc(e.band_claim)}</span></div>
      <div class="meta">${esc(e.essay_text.slice(0, 110))}…</div>
      <div class="toolbar" style="margin:8px 0 0"><button class="btn small primary" data-essay-view="${e.id}">查看并对比</button>
      <a class="btn small ghost" href="${esc(e.source_url)}" target="_blank" rel="noreferrer">来源 ↗</a></div></div>`).join('')}
    <div class="toolbar"><button class="btn primary" id="q-to-planner">写作构思 / Writing Planner</button><button class="btn ghost" id="q-to-correct">用这道题批改我的作文</button></div>`;
  $('q-to-planner').onclick = () => openPlanner(id);
  $('q-to-correct').onclick = async () => {
    navigate('correction');
    await loadQuestionOptions();
    $('c-question').value = id;
    await fillPrompt();
  };
  document.querySelectorAll('[data-essay-view]').forEach(b => b.onclick = (ev) => { ev.stopPropagation(); openEssayModal(b.dataset.essayView); });
}
async function openEssayModalById(qid, essayId) {
  const d = await api('/api/questions/' + encodeURIComponent(qid));
  currentQuestion = d;
  openEssayModal(essayId || (d.essays[0] && d.essays[0].id));
}
function openEssayModal(essayId) {
  if (!currentQuestion) { toast('请先选择一道题目'); return; }
  const essay = currentQuestion.essays.find(e => e.id === essayId);
  if (!essay) { toast('未找到该范文'); return; }
  const subs = currentQuestion.submissions || [];
  const header = `<div class="tagrow"><span class="tag">${currentQuestion.question.year} 年</span><span class="tag">${esc(essay.source_name)}</span>
    <span class="badge warn">${esc(essay.band_claim)}</span>
    <a class="btn small ghost" href="${esc(essay.source_url)}" target="_blank" rel="noreferrer">来源 ↗</a></div>
    <div class="modal-tabs"><button class="tab active" data-mtab="full">范文全文</button><button class="tab" data-mtab="compare">与我的作文对比${subs.length ? `（${subs.length}）` : ''}</button></div>`;
  openModal('公开范文 · 阅读与对比', header + '<div id="modal-tab-body"></div>');
  const showFull = () => {
    setModal(header + `<div id="modal-tab-body"><div class="pane"><h4>范文全文（只读对照）</h4>
      <div class="body">${esc(essay.essay_text)}</div>
      <p class="muted small">该范文来自公开网页，来源未标注官方档次；仅用于对照，不作为可背诵答案。</p></div></div>`);
    bindModalTabs();
  };
  const showCompare = () => {
    if (!subs.length) {
      setModal(header + `<div id="modal-tab-body"><div class="notice">这道题还没有你的批改记录。先提交一篇作文，就能在这里并排对比。</div>
        <button class="btn primary" id="modal-go-correct">去提交我的作文</button></div>`);
      $('modal-go-correct').onclick = async () => {
        closeModal(); navigate('correction'); await loadQuestionOptions();
        $('c-question').value = currentQuestion.question.id; await fillPrompt();
      };
      bindModalTabs();
      return;
    }
    setModal(header + `<div id="modal-tab-body"><div class="toolbar">
      <select id="modal-sub-select">${subs.map(s => `<option value="${s.id}">${esc(s.label || ('#' + s.id))}${s.band ? ' · ' + s.band + '档' : ''}</option>`).join('')}</select>
      <button class="btn primary" id="modal-compare-run">生成对比</button></div><div id="modal-compare-result"><p class="muted">选择记录后点「生成对比」。</p></div></div>`);
    $('modal-compare-run').onclick = () => renderModalCompare($('modal-sub-select').value, essay.id, header);
    bindModalTabs();
  };
  function bindModalTabs() {
    document.querySelectorAll('#modal .modal-tabs .tab').forEach(t => t.onclick = () => {
      document.querySelectorAll('#modal .modal-tabs .tab').forEach(x => x.classList.remove('active'));
      t.classList.add('active');
      if (t.dataset.mtab === 'full') showFull(); else showCompare();
    });
  }
  showFull();
}
async function renderModalCompare(sid, eid, header) {
  $('modal-compare-result').innerHTML = '<p class="muted">对比生成中…</p>';
  try {
    const d = await api(`/api/compare?submission_id=${sid}&essay_id=${eid}`);
    setModal(header + `<div id="modal-tab-body">${renderCompare(d)}</div>`);
    document.querySelectorAll('#modal .modal-tabs .tab').forEach(t => t.onclick = () => {
      document.querySelectorAll('#modal .modal-tabs .tab').forEach(x => x.classList.remove('active'));
      t.classList.add('active');
      if (t.dataset.mtab === 'full') openEssayModal(eid); else renderModalCompare(sid, eid, header);
    });
  } catch (e) { $('modal-compare-result').innerHTML = '<div class="notice">对比失败：' + esc(e.message) + '</div>'; }
}

// ---------- 写作构思工作台（Writing Planner）----------
const PLANNER_STATE_KEY = 'wb_planner_state';
const PLANNER_STEP_META = {
  1: { b: '审题定位', span: '主旨 / 任务点' },
  2: { b: '内容构思', span: '方向 A / 框架 B' },
  3: { b: '提纲整理', span: '体检 / 保存' },
};
const PLANNER_TYPE_ZH = {
  Postgrad1A_Letter: 'A节 · 书信', Postgrad1A_Notice: 'A节 · 通知',
  Postgrad1B_Cartoon: 'B节 · 图画作文', Postgrad1B_Chart: 'B节 · 图表作文',
  Postgrad1B_TextPrompt: 'B节 · 文字观点',
};
let plannerQuestion = null;
let plannerTopic = null;
let plannerMode = 'reference';
let plannerFramework = null;

function plannerState() { try { return JSON.parse(localStorage.getItem(PLANNER_STATE_KEY) || '{}'); } catch (e) { return {}; } }
function plannerSaveState(s) { try { localStorage.setItem(PLANNER_STATE_KEY, JSON.stringify(s)); } catch (e) {} }

function openPlanner(questionId) {
  const st = plannerState();
  // 换题时重置到第一步；同一道题再次进入才恢复离开前的步骤
  const sameQ = st.questionId === questionId;
  plannerSaveState(Object.assign({}, st, { questionId, step: sameQ ? (st.step || 1) : 1 }));
  navigate('planner');
}

async function renderPlanner() {
  const st = plannerState();
  const qid = st.questionId;
  const step = st.step || 1;
  document.querySelectorAll('#planner-steps .step-item').forEach(s => s.classList.toggle('active', s.dataset.plannerStep === String(step)));
  if (!qid) {
    $('planner-question').innerHTML = '<p class="muted small">尚未载入题目，请从真题题库选择一道真题后进入。</p>';
    $('planner-body').innerHTML = '<div class="empty-state"><div class="e-icon">📝</div><p style="margin:0 0 6px;font-weight:650">写作构思工作台</p><p class="muted small" style="margin:0;max-width:460px;margin-inline:auto">从真题题库的题目详情点「写作构思」进入，这里按三步展开构思流程。</p></div>';
    return;
  }
  try {
    const d = await api('/api/questions/' + encodeURIComponent(qid));
    plannerQuestion = d;
    const q = d.question;
    $('planner-question').innerHTML = `
      <div class="tagrow"><span class="tag">${q.year}</span><span class="tag">${esc(PLANNER_TYPE_ZH[q.task_type] || q.task_type)}</span><span class="tag">${esc(q.id)}</span></div>
      <h3>${esc(q.topic_zh || '（无中文主题摘要）')}</h3>
      <p class="meta">已载入真实题目上下文 · ${d.essays.length} 篇范文 · 当前步骤 ${step} / 3</p>`;
    await renderPlannerStep(step, q, qid);
  } catch (e) {
    $('planner-body').innerHTML = '<div class="notice">载入题目失败：' + esc(e.message) + '</div>';
  }
}

async function renderPlannerStep(step, q, qid) {
  if (step === 1) {
    $('planner-body').innerHTML = '<div class="card"><div class="card-head"><h3>① 审题定位</h3><span class="muted small">审题分析中…</span></div><div class="skeleton" style="height:180px"></div></div>';
    try {
      const pc = await api('/api/planner/precomputed?question_id=' + encodeURIComponent(qid));
      const d = (pc.available && pc.data.f1_analysis)
        ? { topic: pc.data.f1_analysis, engine: 'precomputed', section: pc.data.section }
        : await api('/api/planner/topic?question_id=' + encodeURIComponent(qid));
      plannerTopic = d.topic || null;
      $('planner-body').innerHTML = renderTopicHtml(q, d);
      const re = $('planner-reanalyze'); if (re) re.onclick = () => renderPlannerStep(1, q, qid);
      const go = $('planner-to-conceive'); if (go) go.onclick = () => plannerSelectStep(2);
    } catch (e) {
      $('planner-body').innerHTML = '<div class="notice">审题分析失败：' + esc(e.message) + '</div>';
    }
    return;
  }
  if (step === 2) { await renderConceive(q, qid); return; }
  if (step === 3) { await renderOutline(q, qid); return; }
  const m = PLANNER_STEP_META[step] || { b: '待实现' };
  $('planner-body').innerHTML = `<div class="empty-state"><div class="e-icon">🔜</div><p style="margin:0 0 6px;font-weight:650">${step === 2 ? '②' : '③'} ${m.b}</p><p class="muted small" style="margin:0;max-width:460px;margin-inline:auto">该步骤（${m.b}）将在后续批次实现。</p></div>`;
}

async function renderConceive(q, qid) {
  const mode = plannerMode || 'reference';
  $('planner-body').innerHTML = `
    <div class="card">
      <div class="card-head"><h3>② 内容构思</h3><span class="muted small">框架参考 B（默认） / 自主构思 A</span></div>
      <div class="seg-nav" style="margin-bottom:14px" role="tablist">
        <button class="seg-btn ${mode === 'reference' ? 'active' : ''}" data-pmode="reference" role="tab" aria-selected="${mode === 'reference'}">框架参考 B</button>
        <button class="seg-btn ${mode === 'independent' ? 'active' : ''}" data-pmode="independent" role="tab" aria-selected="${mode === 'independent'}">自主构思 A</button>
      </div>
      <div id="planner-conceive-body"><div class="skeleton" style="height:180px"></div></div>
    </div>`;
  document.querySelectorAll('[data-pmode]').forEach(b => b.onclick = () => { plannerMode = b.dataset.pmode; renderConceive(q, qid); });
  try {
    const pc = await api('/api/planner/precomputed?question_id=' + encodeURIComponent(qid));
    const d = (pc.available && pc.data)
      ? (mode === 'independent' ? { data: pc.data.mode_a, engine: 'precomputed' } : { data: pc.data.mode_b, engine: 'precomputed' })
      : (mode === 'independent'
          ? await post('/api/planner/directions', { question_id: qid, topic: plannerTopic || {} })
          : await post('/api/planner/framework', { question_id: qid, topic: plannerTopic || {} }));
    if (mode === 'reference') plannerFramework = d;
    $('planner-conceive-body').innerHTML = (mode === 'independent' ? renderDirections(d, q) : renderFramework(d, q, qid));
  } catch (e) {
    $('planner-conceive-body').innerHTML = '<div class="notice">内容构思生成失败：' + esc(e.message) + '</div>';
  }
}

function renderDirections(d, q) {
  const t = d.data || {};
  const isB = q.section === 'B';
  const list = isB ? (t.directions || []) : (t.organizations || []);
  const badge = d.engine === 'llm' ? '<span class="badge ok">模型生成</span>' : '<span class="badge warn">本地规则</span>';
  if (!list.length) return '<div class="notice">未生成方向，请重试。</div>';
  const items = list.map(dd => {
    const chain = (dd.logic_chain || dd.content_plan || []).map((n, i) => `<li><b>${i + 1}. ${esc(n.content_zh || '')}</b>${n.detail_zh ? `<div class="muted small">${esc(n.detail_zh)}</div>` : ''}${(n.keywords_en || []).length ? `<div class="muted small">关键词：${n.keywords_en.map(k => esc(k)).join(' / ')}</div>` : ''}</li>`).join('');
    return `<div class="list-item" style="cursor:default">
      <div class="title">${esc(dd.title || '')} ${isB ? `<span class="tag">${esc(dd.logic_relation || '')}</span>` : ''}</div>
      <div class="meta">${isB ? (dd.core_idea_zh ? esc(dd.core_idea_zh) : '') : (dd.purpose_zh ? esc(dd.purpose_zh) : '')}</div>
      ${isB && dd.relevance_reason_zh ? `<div class="meta">关联：${esc(dd.relevance_reason_zh)}</div>` : ''}
      ${chain ? `<ol style="margin:6px 0">${chain}</ol>` : ''}
      ${dd.risk_note_zh ? `<div class="notice" style="margin:4px 0">${esc(dd.risk_note_zh)}</div>` : ''}
    </div>`;
  }).join('');
  return `<div class="section-title">${isB ? '差异化思考方向（3-5 个）' : '正文组织方案'} ${badge}</div>${items}`;
}

function renderFramework(d, q, qid) {
  const t = d.data || {};
  const paras = t.paragraphs || [];
  const badge = d.engine === 'llm' ? '<span class="badge ok">模型生成</span>' : '<span class="badge warn">本地规则</span>';
  if (!paras.length) return '<div class="notice">未生成框架，请重试。</div>';
  const cards = paras.map(p => {
    const nodes = (p.logic_nodes || []).map((n, i) => `<li><b>${i + 1}. ${esc(n.content_zh || '')}</b>${n.detail_zh ? `<div class="muted small">${esc(n.detail_zh)}</div>` : ''}${(n.keywords_en || []).length ? `<div class="muted small">关键词：${n.keywords_en.map(k => esc(k)).join(' / ')}</div>` : ''}${(n.task_refs || []).length ? `<div class="muted small">对应任务点：${n.task_refs.map(esc).join('、')}</div>` : ''}</li>`).join('');
    return `<div class="card" style="margin-top:12px">
      <div class="card-head"><h4>${esc(p.paragraph_name_zh || '')}</h4><span class="tag">${esc(p.paragraph_function || '')}</span></div>
      <p class="meta"><b>${esc(p.core_idea_zh || '')}</b></p>
      ${nodes ? `<ol>${nodes}</ol>` : ''}
      ${(p.writing_notes || []).length ? `<div class="muted small">提醒：${p.writing_notes.map(esc).join('；')}</div>` : ''}
      ${(p.required_coverage || []).length ? `<div class="notice">覆盖任务点：${p.required_coverage.map(esc).join('、')}</div>` : ''}
      <div class="toolbar" style="margin-top:8px"><button class="btn ghost small" data-viewc="${esc(p.paragraph_id)}">查看 C · 英文表达参考</button></div>
    </div>`;
  }).join('');
  setTimeout(() => {
    document.querySelectorAll('[data-viewc]').forEach(b => b.onclick = () => {
      const para = paras.find(x => x.paragraph_id === b.dataset.viewc);
      if (para) openSentenceDrawer(para, q, qid);
    });
  }, 0);
  return `<div class="section-title">段落级 B 框架 ${badge}</div>${cards}`;
}

function openDrawer(title, html) {
  $('drawer-title').textContent = title;
  $('drawer-body').innerHTML = html;
  $('planner-drawer').classList.add('open');
  $('drawer-mask').classList.add('open');
}
function closeDrawer() {
  $('planner-drawer').classList.remove('open');
  $('drawer-mask').classList.remove('open');
}
$('drawer-close').onclick = closeDrawer;
$('drawer-mask').onclick = closeDrawer;
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('planner-drawer').classList.contains('open')) closeDrawer(); });

const plannerSentenceCache = {};
function sentenceCacheKey(para) {
  return para.paragraph_id + ':' + ((para.logic_nodes || []).map(n => n.content_zh).join('|'));
}
async function openSentenceDrawer(para, q, qid) {
  const key = sentenceCacheKey(para);
  openDrawer('英文表达参考 · ' + (para.paragraph_name_zh || para.paragraph_id), '<div class="skeleton" style="height:160px"></div>');
  if (plannerSentenceCache[key]) { $('drawer-body').innerHTML = renderSentences(plannerSentenceCache[key]); return; }
  try {
    const pc = await api('/api/planner/precomputed?question_id=' + encodeURIComponent(qid));
    const d = (pc.available && pc.data.mode_c && pc.data.mode_c[para.paragraph_id])
      ? { data: pc.data.mode_c[para.paragraph_id], engine: 'precomputed' }
      : await post('/api/planner/sentences', { question_id: qid, topic: plannerTopic || {}, paragraph: para });
    plannerSentenceCache[key] = d;
    $('drawer-body').innerHTML = renderSentences(d);
  } catch (e) {
    $('drawer-body').innerHTML = '<div class="notice">生成失败：' + esc(e.message) + '</div><button class="btn ghost" id="drawer-retry">重试</button>';
    const r = $('drawer-retry'); if (r) r.onclick = () => { delete plannerSentenceCache[key]; openSentenceDrawer(para, q, qid); };
  }
}
function renderSentences(d) {
  const sents = (d.data && d.data.sentences) || [];
  const srcZh = { library_matched: '库匹配', library_adapted: '库改写', ai_generated: 'AI 生成' };
  const relZh = { none: '首句', explanation: '解释', example: '举例', cause: '原因', result: '结果', contrast: '对比', addition: '递进', conclusion: '总结' };
  const badge = d.engine === 'llm' ? '<span class="badge ok">模型生成</span>' : '<span class="badge warn">本地规则</span>';
  if (!sents.length) return '<div class="notice">该段暂无功能句。</div>';
  return badge + sents.map(s => `
    <div class="drawer-sentence">
      <div class="tagrow" style="margin-bottom:6px"><span class="tag">${esc(s.sentence_id)}</span><span class="tag">${esc(s.function_label_zh || '')}</span><span class="tag">${esc(relZh[s.relation_to_previous] || '')}</span><span class="badge">${esc(srcZh[s.source_type] || '')}</span></div>
      <div class="en">${esc(s.english)}</div>
      ${s.meaning_zh ? `<div class="muted small">${esc(s.meaning_zh)}</div>` : ''}
      ${s.logic_explanation_zh ? `<div class="muted small">逻辑：${esc(s.logic_explanation_zh)}</div>` : ''}
      ${(s.maps_to_node_ids || []).length ? `<div class="muted small">映射节点：${s.maps_to_node_ids.map(esc).join('、')}</div>` : ''}
    </div>`).join('');
}

function renderTopicHtml(q, d) {
  const t = d.topic || {};
  const engineBadge = d.engine === 'llm' ? '<span class="badge ok">模型审题</span>' : (d.engine === 'precomputed' ? '<span class="badge ok">本地预生成</span>' : '<span class="badge warn">本地规则（建议配置模型）</span>');
  const confBadge = { high: '<span class="badge ok">置信度 高</span>', medium: '<span class="badge warn">置信度 中</span>', low: '<span class="badge warn">置信度 低</span>' }[t.confidence] || '';
  const proceed = '<button class="btn primary" id="planner-to-conceive">确认审题，进入构思 →</button>';
  const reanalyze = '<button class="btn ghost small" id="planner-reanalyze">重新分析</button>';
  let body = '';
  if (d.section === 'B') {
    body = `
      <div class="card">
        <div class="card-head"><h3>① 审题定位 · 大作文</h3><span>${engineBadge} ${confBadge}</span></div>
        <div class="tagrow" style="margin-bottom:10px"><span class="tag">${esc(t.type_zh || '')}</span></div>
        <div class="section-title">画面 / 数据关键信息</div>
        <div class="prose"><p>${esc(t.visual_info_zh || '（无）')}</p></div>
        <div class="section-title">推荐核心主旨</div>
        <div class="prose"><p><b>${esc(t.core_message_zh || '（无）')}</b></p></div>
        <div class="section-title">主旨解释</div>
        <div class="prose"><p>${esc(t.message_reason_zh || '（无）')}</p></div>
        ${(t.alternative_angles_zh || []).length ? `<div class="section-title">其他合理立意</div><ul>${t.alternative_angles_zh.map(a => `<li>${esc(a)}</li>`).join('')}</ul>` : ''}
        <div class="section-title">题目要求</div><ul>${(t.requirements_zh || []).map(r => `<li>${esc(r)}</li>`).join('') || '<li class="muted">（无）</li>'}</ul>
        <div class="section-title">偏题风险</div><ul>${(t.deviation_traps || []).map(x => `<li><b>${esc(x.direction)}</b>：${esc(x.reason)}</li>`).join('') || '<li class="muted">（无）</li>'}</ul>
        ${t.uncertainty_note_zh ? `<div class="notice">${esc(t.uncertainty_note_zh)}</div>` : ''}
        <div class="toolbar" style="margin-top:14px">${proceed} ${reanalyze}</div>
      </div>`;
  } else {
    const points = (t.task_points || []).map(p => {
      const lvl = { required: '<span class="badge warn">必写</span>', recommended: '<span class="badge info">建议</span>', optional: '<span class="badge">可选</span>' }[p.requirement_level] || '';
      return `<li>${lvl} <b>${esc(p.content_goal_zh)}</b>${p.source_text ? `<div class="muted small">依据：${esc(p.source_text)}</div>` : ''}</li>`;
    }).join('');
    body = `
      <div class="card">
        <div class="card-head"><h3>① 审题定位 · 小作文</h3><span>${engineBadge}</span></div>
        <div class="tagrow" style="margin-bottom:10px"><span class="tag">${esc(t.type_zh || '')}</span><span class="tag">${esc(t.letter_type_zh || '')}</span></div>
        <div class="section-title">写作对象</div><div class="prose"><p>${esc(t.recipient_zh || '（无）')}</p></div>
        <div class="section-title">交际目的</div><div class="prose"><p>${esc(t.purpose_zh || '（无）')}</p></div>
        <div class="section-title">语气 / 正式程度</div><div class="prose"><p>${esc(t.tone_zh || '（无）')}</p></div>
        <div class="section-title">任务点拆解（必写 / 建议 / 可选）</div><ul>${points || '<li class="muted">（无任务点）</li>'}</ul>
        <div class="section-title">格式风险</div><ul>${(t.format_risks || []).map(r => `<li>${esc(r)}</li>`).join('') || '<li class="muted">（无）</li>'}</ul>
        <div class="section-title">遗漏风险</div><ul>${(t.omission_risks || []).map(r => `<li>${esc(r)}</li>`).join('') || '<li class="muted">（无）</li>'}</ul>
        <div class="toolbar" style="margin-top:14px">${proceed} ${reanalyze}</div>
      </div>`;
  }
  body += `<div class="card" style="margin-top:14px"><div class="card-head"><h3>Directions 原文</h3></div><div class="prompt-box">${esc(q.prompt_text || '（来源未给出完整原文）')}</div></div>`;
  return body;
}

async function renderOutline(q, qid) {
  if (!plannerFramework) {
    try { plannerFramework = await post('/api/planner/framework', { question_id: qid, topic: plannerTopic || {} }); }
    catch (e) { $('planner-body').innerHTML = '<div class="notice">请先在步骤 2 生成框架。</div>'; return; }
  }
  const paras = (plannerFramework.data && plannerFramework.data.paragraphs) || [];
  const topicCore = (plannerTopic && plannerTopic.core_message_zh) || '';
  $('planner-body').innerHTML = `
    <div class="card">
      <div class="card-head"><h3>③ 提纲整理</h3><span class="muted small">编辑 / 保存 / 体检 / 复制</span></div>
      <label class="label">核心主旨</label>
      <input id="outline-topic" value="${esc(topicCore)}" style="width:100%">
      <div id="outline-paras"></div>
      <div class="toolbar" style="margin-top:14px">
        <button class="btn ghost" id="outline-save">保存构思</button>
        <button class="btn ghost" id="outline-save-lib">保存提纲</button>
        <button class="btn ghost" id="outline-check">体检</button>
        <button class="btn ghost" id="outline-copy">复制提纲</button>
        <button class="btn ghost small" id="outline-back">← 返回构思</button>
        <span id="outline-status" class="muted small"></span>
      </div>
      <div id="outline-check-result"></div>
    </div>`;
  $('outline-paras').innerHTML = paras.map(p => {
    const nodes = (p.logic_nodes || []).map(n => `<div style="margin:4px 0"><input class="outline-node" data-pid="${esc(p.paragraph_id)}" data-nid="${esc(n.node_id)}" value="${esc(n.content_zh)}" style="width:100%"></div>`).join('');
    return `<div class="card" style="margin-top:10px">
      <div class="card-head"><h4>${esc(p.paragraph_name_zh || '')}</h4><span class="tag">${esc(p.paragraph_function || '')}</span></div>
      <label class="label">核心观点</label>
      <textarea class="outline-idea" data-pid="${esc(p.paragraph_id)}" rows="2">${esc(p.core_idea_zh || '')}</textarea>
      <label class="label">论证节点</label>${nodes}
    </div>`;
  }).join('');
  $('outline-save').onclick = () => saveOutline(q, qid);
  $('outline-save-lib').onclick = () => saveOutlineToLibrary();
  $('outline-check').onclick = () => runOutlineCheck(q, qid);
  $('outline-copy').onclick = () => copyOutline();
  $('outline-back').onclick = () => plannerSelectStep(2);
  try {
    const dd = await api('/api/planner/draft?question_id=' + encodeURIComponent(qid));
    if (dd.draft && dd.draft.outline) { $('outline-status').textContent = '已加载历史草稿（' + (dd.draft.updated_at || '').slice(0, 16) + '）'; }
  } catch (e) {}
}

function collectOutline() {
  const paras = (plannerFramework.data && plannerFramework.data.paragraphs) || [];
  const paragraphs = paras.map(p => {
    const ideaEl = document.querySelector(`.outline-idea[data-pid="${p.paragraph_id}"]`);
    const nodes = (p.logic_nodes || []).map(n => {
      const el = document.querySelector(`.outline-node[data-pid="${p.paragraph_id}"][data-nid="${n.node_id}"]`);
      return Object.assign({}, n, { content_zh: el ? el.value : n.content_zh });
    });
    return { paragraph_id: p.paragraph_id, paragraph_name_zh: p.paragraph_name_zh, paragraph_function: p.paragraph_function,
             core_idea_zh: ideaEl ? ideaEl.value : (p.core_idea_zh || ''), logic_nodes: nodes,
             writing_notes: p.writing_notes || [], required_coverage: p.required_coverage || [], relation_zh: p.relation_zh || '' };
  });
  return { topic_core: ($('outline-topic') ? $('outline-topic').value : ''), paragraphs };
}

async function saveOutline(q, qid) {
  const outline = collectOutline();
  try {
    await post('/api/planner/draft', { question_id: qid, planner_mode: plannerMode, topic: plannerTopic || {}, framework: plannerFramework ? plannerFramework.data : {}, outline });
    $('outline-status').textContent = '已保存 ' + new Date().toLocaleTimeString();
  } catch (e) { $('outline-status').textContent = '保存失败：' + e.message; }
}

async function runOutlineCheck(q, qid) {
  const outline = collectOutline();
  $('outline-check-result').innerHTML = '<p class="muted small">体检中…</p>';
  try {
    const d = await post('/api/planner/check', { question_id: qid, topic: plannerTopic || {}, outline });
    const st = { ok: '<span class="badge ok">通过</span>', warn: '<span class="badge warn">注意</span>', fail: '<span class="badge" style="background:var(--bad-bg)">问题</span>' };
    $('outline-check-result').innerHTML = `<div class="notice" style="margin-top:10px">${esc(d.summary_zh || '')}</div>` + (d.checks || []).map(c =>
      `<div class="list-item" style="cursor:default"><div class="title">${st[c.status] || ''} ${esc(c.item)}</div><div class="meta">${esc(c.detail || '')}</div></div>`).join('');
  } catch (e) { $('outline-check-result').innerHTML = '<div class="notice">体检失败：' + esc(e.message) + '</div>'; }
}

function copyOutline() {
  const o = collectOutline();
  let text = '【核心主旨】' + (o.topic_core || '') + '\n';
  o.paragraphs.forEach(p => {
    text += '\n【' + (p.paragraph_name_zh || '') + '】' + (p.paragraph_function ? '（' + p.paragraph_function + '）' : '') + '\n';
    text += '观点：' + (p.core_idea_zh || '') + '\n';
    (p.logic_nodes || []).forEach((n, i) => { text += '  ' + (i + 1) + '. ' + (n.content_zh || '') + '\n'; });
  });
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(() => toast('提纲已复制'));
  else { $('outline-status').textContent = '复制失败'; }
}

async function renderMyOutlines() {
  const kw = $('mo-search').value.trim(), year = $('mo-year').value, etype = $('mo-type').value;
  let p = '/api/outlines?';
  if (kw) p += 'q=' + encodeURIComponent(kw) + '&';
  if (year) p += 'year=' + year + '&';
  if (etype) p += 'essay_type=' + etype;
  const d = await api(p);
  const rows = d.outlines || [];
  $('mo-list').innerHTML = rows.length ? rows.map(o => `<div class="list-item" data-mo="${o.id}">
    <div class="title">${esc(o.name || '未命名提纲')} <span class="tag">${o.year || '—'}</span> <span class="tag">${o.essay_type === 'A' ? '小作文' : '大作文'}</span></div>
    <div class="meta">${esc((o.updated_at || '').slice(0, 16))}</div>
    <div class="toolbar" style="margin:6px 0 0"><button class="btn small primary" data-mo-open="${o.id}">查看</button><button class="btn small ghost" data-mo-edit="${o.id}">编辑</button><button class="btn small ghost" data-mo-copy="${o.id}">复制</button><button class="btn small ghost" data-mo-del="${o.id}">删除</button></div></div>`).join('')
    : '<div class="empty-state"><div class="e-icon">📋</div><p style="margin:0 0 6px;font-weight:650">还没有保存过提纲</p><p class="muted small" style="margin:0">在写作构思第三步整理并保存第一份提纲。</p></div>';
  document.querySelectorAll('[data-mo-open]').forEach(b => b.onclick = () => openOutlineModal(b.dataset.moOpen));
  document.querySelectorAll('[data-mo-edit]').forEach(b => b.onclick = () => editOutline(b.dataset.moEdit));
  document.querySelectorAll('[data-mo-copy]').forEach(b => b.onclick = () => copyOutlineById(b.dataset.moCopy));
  document.querySelectorAll('[data-mo-del]').forEach(b => b.onclick = () => deleteOutlineById(b.dataset.moDel));
}
async function openOutlineModal(id) {
  const d = await api('/api/outlines/' + id); const o = d.outline; if (!o) return;
  openModal('提纲 · ' + esc(o.name || ''), `<div class="tagrow" style="margin-bottom:10px"><span class="tag">${o.year || '—'}</span><span class="tag">${o.essay_type === 'A' ? '小作文' : '大作文'}</span></div><div class="prompt-box">${esc(o.outline_content || '')}</div>`);
}
async function editOutline(id) {
  const d = await api('/api/outlines/' + id); const o = d.outline; if (!o) return;
  openModal('编辑提纲', `
    <label class="label">年份 <select id="oe-year">${[...Array(22)].map((_, i) => `<option value="${2005 + i}"${o.year === 2005 + i ? ' selected' : ''}>${2005 + i}</option>`).join('')}</select></label>
    <label class="label">作文类型 <select id="oe-type"><option value="B"${o.essay_type === 'B' ? ' selected' : ''}>大作文</option><option value="A"${o.essay_type === 'A' ? ' selected' : ''}>小作文</option></select></label>
    <label class="label">提纲名称 <input id="oe-name" value="${esc(o.name || '')}"></label>
    <label class="label">提纲内容 <textarea id="oe-content" rows="8">${esc(o.outline_content || '')}</textarea></label>
    <p class="muted small" id="oe-status"></p>
    <div class="toolbar"><button class="btn primary" id="oe-save">保存更新</button><button class="btn ghost" id="oe-save-as">另存为新提纲</button></div>`);
  $('oe-save').onclick = async () => {
    const name = $('oe-name').value.trim(); if (!name) { $('oe-status').textContent = '请输入名称'; return; }
    try { await post('/api/outlines', { id, year: parseInt($('oe-year').value), essay_type: $('oe-type').value, name, outline_content: $('oe-content').value }); $('oe-status').textContent = '已更新'; closeModal(); renderMyOutlines(); }
    catch (e) { $('oe-status').textContent = '失败：' + e.message; }
  };
  $('oe-save-as').onclick = async () => {
    const name = $('oe-name').value.trim(); if (!name) { $('oe-status').textContent = '请输入名称'; return; }
    try { await post('/api/outlines', { year: parseInt($('oe-year').value), essay_type: $('oe-type').value, name, outline_content: $('oe-content').value }); $('oe-status').textContent = '已另存为新提纲'; closeModal(); renderMyOutlines(); }
    catch (e) { $('oe-status').textContent = '失败：' + e.message; }
  };
}
async function copyOutlineById(id) {
  const d = await api('/api/outlines/' + id); const o = d.outline;
  if (o && navigator.clipboard) navigator.clipboard.writeText(o.outline_content || '').then(() => toast('提纲已复制'));
}
async function deleteOutlineById(id) {
  if (!confirm('确认删除这份提纲？此操作不可恢复。')) return;
  await post('/api/outlines/delete', { id }); renderMyOutlines();
}
function saveOutlineToLibrary() {
  const outline = collectOutline();
  const text = '【核心主旨】' + (outline.topic_core || '') + '\n' + outline.paragraphs.map(p =>
    '【' + (p.paragraph_name_zh || '') + '】' + (p.core_idea_zh || '') + '\n' +
    (p.logic_nodes || []).map((n, i) => (i + 1) + '. ' + (n.content_zh || '')).join('\n')).join('\n');
  openModal('保存提纲到我的提纲库', `
    <label class="label">年份 <select id="ol-year">${[...Array(22)].map((_, i) => `<option value="${2005 + i}">${2005 + i}</option>`).join('')}</select></label>
    <label class="label">作文类型 <select id="ol-type"><option value="B">大作文</option><option value="A">小作文</option></select></label>
    <label class="label">提纲名称 <input id="ol-name" placeholder="例如：2021 图画作文·坚持"></label>
    <p class="muted small" id="ol-status"></p>
    <button class="btn primary" id="ol-confirm">确认保存</button>`);
  $('ol-confirm').onclick = async () => {
    const year = parseInt($('ol-year').value), etype = $('ol-type').value, name = $('ol-name').value.trim();
    if (!name) { $('ol-status').textContent = '请输入提纲名称'; return; }
    try {
      await post('/api/outlines', { year, essay_type: etype, name, outline_content: text, source_question_id: plannerState().questionId || null });
      $('ol-status').textContent = '已保存'; closeModal(); toast('提纲已保存到「我的提纲」');
    } catch (e) { $('ol-status').textContent = '保存失败：' + e.message; }
  };
}
$('mo-back').onclick = () => navBack('questions');
$('mo-search').addEventListener('input', renderMyOutlines);
$('mo-year').addEventListener('change', renderMyOutlines);
$('mo-type').addEventListener('change', renderMyOutlines);

function plannerSelectStep(step) {
  const st = plannerState();
  plannerSaveState(Object.assign({}, st, { step }));
  renderPlanner();
}

function plannerBack() {
  const qid = plannerState().questionId;
  navigate('questions');
  if (qid) { loadQuestions().then(() => showQuestion(qid)); }
}

document.querySelectorAll('#planner-steps .step-item').forEach(b => b.addEventListener('click', () => plannerSelectStep(Number(b.dataset.plannerStep))));
$('planner-back').onclick = plannerBack;
$('planner-myessays').onclick = () => navTo('myessays', 'planner');
$('planner-myoutlines').onclick = () => navTo('myoutlines', 'planner');
$('planner-write').onclick = () => openWriting();

// ---------- 作文写作工作台 + 我的作文（阶段2）----------
let writingDraftId = null;
let writingReturnTo = 'questions';
let writingStatus = 'writing';
let writingTimer = null;
let writingQuestion = null;

// 导航来源栈：从哪里进入就能返回哪里（支持多层连续返回）
const navStack = [];
function navTo(page, from) { if (from && navStack[navStack.length - 1] !== from) navStack.push(from); navigate(page); }
function navBack(fb) { navigate(navStack.pop() || fb || 'questions'); }
function writingContext() { return plannerState(); }

async function renderWriting() {
  const st = writingContext();
  const qid = st.questionId;
  await populateWritingInfo(qid);
  if (qid) {
    try {
      const d = await api('/api/questions/' + encodeURIComponent(qid));
      writingQuestion = d.question;
      $('writing-question').innerHTML = `<div class="tagrow"><span class="tag">${d.question.year}</span><span class="tag">${d.question.section === 'A' ? 'A 小作文' : 'B 大作文'}</span><span class="tag">${esc(d.question.id)}</span></div><h3>${esc(d.question.topic_zh || '')}</h3>`;
      const pc = await api('/api/planner/precomputed?question_id=' + encodeURIComponent(qid));
      const topic = pc.available ? (pc.data.f1_analysis || {}) : (plannerTopic || {});
      $('writing-ref-body').innerHTML = `<div class="section-title">Directions</div><div class="prompt-box">${esc(d.question.prompt_text || '')}</div>${topic.core_message_zh ? `<div class="section-title">核心主旨</div><div class="prose"><p>${esc(topic.core_message_zh)}</p></div>` : ''}${(topic.task_points || []).length ? `<div class="section-title">任务点</div><ul>${topic.task_points.map(p => `<li>${esc(p.content_goal_zh)}</li>`).join('')}</ul>` : ''}`;
      await renderRefCenter(qid);
    } catch (e) { $('writing-question').innerHTML = '<div class="notice">载入题目失败：' + esc(e.message) + '</div>'; }
  } else {
    $('writing-question').innerHTML = '<p class="muted small">自由练习作文（未关联真题）</p>';
    $('writing-ref-body').innerHTML = '';
  }
  // 加载草稿
  if (writingDraftId) {
    try {
      const dd = await api('/api/essay-drafts/' + writingDraftId);
      const dr = dd.draft;
      if (dr) { $('writing-title').value = dr.title || ''; $('writing-content').value = dr.content || ''; setWritingStatusUI(dr.status); $('writing-status').textContent = '已加载草稿'; }
    } catch (e) { writingDraftId = null; }
  } else if (qid) {
    try {
      const drafts = await api('/api/essay-drafts');
      const mine = (drafts.drafts || []).filter(x => x.question_id === qid)[0];
      if (mine) { writingDraftId = mine.id; $('writing-title').value = mine.title || ''; $('writing-content').value = mine.content || ''; setWritingStatusUI(mine.status); $('writing-status').textContent = '已加载草稿'; }
      else { $('writing-title').value = (writingQuestion ? writingQuestion.topic_zh : '') + '作文'; }
    } catch (e) {}
  }
  updateWritingCount();
}

async function renderRefCenter(qid) {
  const body = $('writing-ref-body'); if (!body) return;
  const section = writingQuestion ? writingQuestion.section : 'B';
  const years = [...Array(22)].map((_, i) => 2005 + i);
  body.insertAdjacentHTML('beforeend', `
    <details class="ref-collapse" open>
      <summary>历年真题参考</summary>
      <div class="rc-body">
        <div class="toolbar" style="margin-bottom:6px">
          <select id="ref-year">${years.map(y => `<option value="${y}"${y === 2021 ? ' selected' : ''}>${y}</option>`).join('')}</select>
          <select id="ref-section"><option value="B"${section === 'B' ? ' selected' : ''}>大作文</option><option value="A"${section === 'A' ? ' selected' : ''}>小作文</option></select>
          <select id="ref-kind"><option value="topic">审题定位</option><option value="conceive">内容构思</option></select>
        </div>
        <div id="ref-archive-result"><p class="muted small">选择年份与类型查看参考</p></div>
      </div>
    </details>
    <details class="ref-collapse" open>
      <summary>我的提纲</summary>
      <div class="rc-body">
        <input id="ref-ol-search" type="search" placeholder="搜索提纲名称…" style="width:100%;margin-bottom:8px">
        <div id="ref-outlines"><p class="muted small">加载中…</p></div>
      </div>
    </details>
    <details class="ref-collapse">
      <summary>构思笔记</summary>
      <div class="rc-body"><textarea id="ref-notes" rows="6" placeholder="参考资料点「插入」后到这里，可整理成自己的笔记…"></textarea></div>
    </details>`);
  const loadArchive = async () => {
    const y = $('ref-year').value, s = $('ref-section').value, k = $('ref-kind').value;
    const d = await api('/api/questions?year=' + y + '&section=' + s);
    const q = (d.questions || [])[0];
    if (!q) { $('ref-archive-result').innerHTML = '<div class="empty-state"><div class="e-icon">📭</div>该年份无对应真题</div>'; return; }
    const pc = await api('/api/planner/precomputed?question_id=' + q.id);
    if (!pc.available) { $('ref-archive-result').innerHTML = '<div class="empty-state"><div class="e-icon">📭</div>暂无本地预生成数据</div>'; return; }
    if (k === 'topic') {
      const t = pc.data.f1_analysis || {};
      $('ref-archive-result').innerHTML = `<div class="tagrow" style="margin-bottom:6px"><span class="tag">${q.year}</span><span class="tag">${q.section === 'A' ? '小作文' : '大作文'}</span></div>${t.core_message_zh ? `<div class="prose"><p><b>${esc(t.core_message_zh)}</b></p><p class="muted small">${esc(t.message_reason_zh || '')}</p></div>` : ''}${(t.deviation_traps || []).length ? `<ul>${t.deviation_traps.map(x => `<li class="muted small">${esc(x.direction)}</li>`).join('')}</ul>` : ''}`;
    } else {
      const fw = pc.data.mode_b || {}; const paras = fw.paragraphs || [];
      $('ref-archive-result').innerHTML = paras.map(p => `<div class="prose"><p><b>${esc(p.paragraph_name_zh || '')}</b> · ${esc(p.paragraph_function || '')}</p><p class="muted small">${esc(p.core_idea_zh || '')}</p></div>`).join('') || '<p class="muted small">无内容构思数据</p>';
    }
  };
  $('ref-year').onchange = loadArchive; $('ref-section').onchange = loadArchive; $('ref-kind').onchange = loadArchive;
  loadArchive();
  const ol = await api('/api/outlines');
  const allRows = ol.outlines || [];
  const renderRefOutlines = (kw) => {
    const rows = (kw ? allRows.filter(o => (o.name || '').includes(kw)) : allRows).slice(0, 8);
    $('ref-outlines').innerHTML = rows.length ? rows.map(o => `<div class="list-item" data-refol="${o.id}"><div class="title">${esc(o.name)}</div><div class="meta">${o.year || '—'} · ${o.essay_type === 'A' ? '小作文' : '大作文'}</div><div class="toolbar" style="margin:4px 0 0"><button class="btn small ghost" data-refol-view="${o.id}">查看</button><button class="btn small primary" data-refol-insert="${o.id}">插入笔记</button></div></div>`).join('') : `<div class="empty-state"><div class="e-icon">📋</div>${kw ? '没有匹配的提纲' : '还没有提纲，可在写作构思第三步保存'}</div>`;
    document.querySelectorAll('[data-refol-view]').forEach(b => b.onclick = () => openOutlineModal(b.dataset.refolView));
    document.querySelectorAll('[data-refol-insert]').forEach(b => b.onclick = async () => {
      const d = await api('/api/outlines/' + b.dataset.refolInsert);
      const o = d.outline;
      if (o && $('ref-notes')) { $('ref-notes').value = ($('ref-notes').value ? $('ref-notes').value + '\n\n' : '') + o.outline_content; toast('已插入构思笔记'); }
    });
  };
  $('ref-ol-search').addEventListener('input', () => renderRefOutlines($('ref-ol-search').value.trim()));
  renderRefOutlines('');
}

function updateWritingCount() {
  const wc = ($('writing-content').value || '').split(/\s+/).filter(Boolean).length;
  $('writing-wordcount').textContent = wc + ' 词';
}

let saveQueue = Promise.resolve();
function saveWriting(status) {
  const targetStatus = status || writingStatus || 'writing';
  saveQueue = saveQueue.then(async () => {
    $('writing-status').textContent = '正在保存…';
    const title = $('writing-title').value || '未命名作文';
    const content = $('writing-content').value || '';
    const qid = ($('writing-qid') && $('writing-qid').value) || null;
    const section = ($('writing-section') && $('writing-section').value) || '';
    const year = ($('writing-year') && $('writing-year').value) ? parseInt($('writing-year').value) : null;
    try {
      const body = { title, content, status: targetStatus, question_id: qid, section, year };
      if (writingDraftId) body.id = writingDraftId;
      const r = await post('/api/essay-drafts', body);
      if (!writingDraftId) writingDraftId = r.draft_id;
      $('writing-status').textContent = '已保存 ' + new Date().toLocaleTimeString();
      return r;
    } catch (e) { $('writing-status').textContent = '保存失败：' + e.message; }
  });
  return saveQueue;
}

async function populateWritingInfo(preferQid) {
  const qs = await api('/api/questions');
  const years = [...new Set(qs.questions.map(q => q.year))].sort((a, b) => b - a);
  $('writing-year').innerHTML = '<option value="">—</option>' + years.map(y => `<option value="${y}">${y}</option>`).join('');
  $('writing-qid').innerHTML = '<option value="">自由练习</option>' + qs.questions.map(q => `<option value="${q.id}" data-year="${q.year}" data-section="${q.section}">${q.year} · ${q.section === 'A' ? '小' : '大'} · ${esc(q.topic_zh || q.id)}</option>`).join('');
  if (preferQid) { $('writing-qid').value = preferQid; syncWritingInfo(); }
}
function syncWritingInfo() {
  const opt = $('writing-qid').selectedOptions && $('writing-qid').selectedOptions[0];
  if (opt && opt.value) { $('writing-year').value = opt.dataset.year || ''; $('writing-section').value = opt.dataset.section || ''; }
}
$('writing-qid').addEventListener('change', syncWritingInfo);
function setWritingStatusUI(status) {
  writingStatus = (status === 'pending') ? 'pending' : 'writing';
  document.querySelectorAll('#writing-status-select .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.wstatus === writingStatus));
}

async function submitWriting() {
  const content = $('writing-content').value || '';
  if (!content.trim()) { toast('正文为空，请先写作'); return; }
  $('writing-status').textContent = '正在保存作文…';
  await saveWriting('pending');
  const qid = ($('writing-qid') && $('writing-qid').value) || null;
  navigate('correction');
  await loadQuestionOptions();
  if (qid) { $('c-question').value = qid; await fillPrompt(); }
  $('c-essay').value = content;
  $('c-status').textContent = '已从写作工作台带入，请点「开始三阶段批改」';
}

function openWriting() { writingStatus = 'writing'; navTo('writing', 'planner'); }

async function renderMyEssays() {
  const kw = $('me-search').value.trim();
  const status = $('me-status').value;
  const section = $('me-section').value;
  const d = await api('/api/essay-drafts');
  let rows = d.drafts || [];
  if (kw) rows = rows.filter(r => (r.title || '').includes(kw));
  if (status) rows = rows.filter(r => r.status === status);
  if (section) rows = rows.filter(r => r.section === section);
  const stZh = { writing: '<span class="badge warn">写作中</span>', pending: '<span class="badge info">待批改</span>', reviewing: '<span class="badge info">批改中</span>', completed: '<span class="badge ok">已完成批改</span>' };
  $('me-list').innerHTML = rows.length ? rows.map(r => `<div class="list-item" data-me="${r.id}"><div class="title">${esc(r.title || '未命名')} ${stZh[r.status] || ''}</div><div class="meta">${r.year || '—'} · ${r.section === 'A' ? '小作文' : '大作文'} · ${r.word_count} 词 · ${(r.updated_at || '').slice(0, 16)}${r.has_review ? ' · 已批改' : ''}</div><div class="toolbar" style="margin:6px 0 0"><button class="btn small primary" data-me-open="${r.id}">继续编辑</button><button class="btn small ghost" data-me-del="${r.id}">删除</button></div></div>`).join('') : '<p class="muted">暂无作文记录。</p>';
  document.querySelectorAll('[data-me-open]').forEach(b => b.onclick = () => openEssayDraft(b.dataset.meOpen));
  document.querySelectorAll('[data-me-del]').forEach(b => b.onclick = () => deleteEssayDraft(b.dataset.meDel));
}

async function openEssayDraft(id) {
  const d = await api('/api/essay-drafts/' + id);
  const dr = d.draft;
  if (!dr) return;
  writingDraftId = dr.id;
  writingStatus = (dr.status === 'pending') ? 'pending' : 'writing';
  if (dr.question_id) plannerSaveState(Object.assign({}, plannerState(), { questionId: dr.question_id }));
  navTo('writing', 'myessays');
}

async function deleteEssayDraft(id) {
  if (!confirm('确认删除这篇作文？关联批改记录不受影响。')) return;
  await post('/api/essay-drafts/delete', { id });
  renderMyEssays();
}

$('writing-back').onclick = async () => { await saveWriting(writingStatus); navBack('questions'); };
$('writing-save').onclick = () => saveWriting(writingStatus);
$('writing-save-exit').onclick = async () => { await saveWriting(writingStatus); navTo('myessays', 'writing'); };
$('writing-submit').onclick = submitWriting;
$('writing-content').addEventListener('input', () => { updateWritingCount(); clearTimeout(writingTimer); writingTimer = setTimeout(() => saveWriting(writingStatus), 1500); });
document.querySelectorAll('#writing-status-select .seg-btn').forEach(b => b.onclick = () => {
  document.querySelectorAll('#writing-status-select .seg-btn').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  writingStatus = b.dataset.wstatus;
});
$('writing-ref-toggle').onclick = () => { $('writing-ref-body').classList.toggle('hidden'); };
$('me-search').addEventListener('input', renderMyEssays);
$('me-status').addEventListener('change', renderMyEssays);
$('me-section').addEventListener('change', renderMyEssays);
$('me-back').onclick = () => navBack('questions');

async function loadTrends() {
  const d = await api('/api/trends');
  const max = Math.max(1, ...d.clusters.map(c => c.count));
  $('trend-box').innerHTML = `
    <div class="section-title">高频主题聚类（基于 40 道已核真题）</div>
    ${d.clusters.map(c => `<div class="list-item" style="cursor:default"><div class="title">${esc(c.name)} · ${c.count} 次</div>
      <div class="bar"><i style="width:${c.count / max * 100}%"></i></div><div class="meta">年份：${c.years.join('、')}</div></div>`).join('')}
    <div class="section-title">逐年主题</div><div class="list" style="max-height:320px">${d.bank_by_year.map(y => `<div class="list-item" style="cursor:default"><div class="title">${y.year}</div>
      <div class="meta">A：${esc(y.A || '-')} ｜ B：${esc(y.B || '-')}</div></div>`).join('')}</div>
    <div class="section-title">既往对话中的趋势记录</div><div class="list" style="max-height:260px">${d.dialogue_trend.map(t => `<div class="list-item" style="cursor:default"><div class="title">${t.year} · ${esc(t.topic_zh)}</div>
      <div class="meta">${esc(t.source_name)} · ${t.in_verified_bank ? '题库已覆盖' : '仅趋势参考'}</div></div>`).join('')}</div>
    <div class="notice">${esc(d.note_zh)}</div>`;
}

// ---------- 批改 ----------
async function loadQuestionOptions() {
  const d = await api('/api/questions');
  $('c-question').innerHTML = '<option value="">选择真题（可自动填入题目）</option>' + d.questions.map(q =>
    `<option value="${q.id}">${q.year} · ${q.section === 'A' ? '小' : '大'} · ${esc(q.topic_zh || q.id)}</option>`).join('');
  $('c-question').onchange = fillPrompt;
}
async function fillPrompt() {
  const id = $('c-question').value;
  if (!id) return;
  const d = await api('/api/questions/' + encodeURIComponent(id));
  $('c-prompt').value = d.question.prompt_text || '';
  $('c-type').value = d.question.task_type;
}
$('c-fill').onclick = fillPrompt;
$('c-upload').onclick = () => $('c-file').click();
$('c-file').onchange = async () => {
  const f = $('c-file').files[0];
  if (!f) return;
  const name = f.name.toLowerCase();
  if (!/\.(txt|docx|doc)$/.test(name)) { toast('仅支持 .txt 或 .docx'); $('c-file').value = ''; return; }
  $('c-status').textContent = '正在读取文件…';
  try {
    const buf = await f.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let binary = '';
    const CHUNK = 0x8000;
    for (let i = 0; i < bytes.length; i += CHUNK) {
      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
    }
    const d = await post('/api/import-text', {filename: f.name, base64: btoa(binary)});
    $('c-essay').value = d.text;
    cEssaySaveState();
    $('c-status').textContent = '已导入：' + f.name;
    toast('已导入作文文本');
  } catch (e) {
    $('c-status').textContent = '';
    toast('导入失败：' + e.message);
  } finally {
    $('c-file').value = '';
  }
};
$('c-clear').onclick = () => { ['c-prompt','c-essay'].forEach(i => $(i).value = ''); $('c-status').textContent = ''; $('c-results').innerHTML = '<div class="empty-state"><div class="e-icon">✍️</div><p style="margin:0 0 6px;font-weight:650">还没有批改结果</p><p class="muted small" style="margin:0">提交作文后，这里依次显示 STAGE A 合规校验 → STAGE B 多维批改 → STAGE C 档次与升档路径。</p></div>'; localStorage.removeItem('wb_draft_essay'); const wcEl = $('c-wordcount'); if (wcEl) wcEl.textContent = ''; };
let lastCorrection = null;
let correctionTab = 'diagnosis';
function renderCorrectionResult() {
  if (!lastCorrection) return;
  const {essay, s, r, d, qid} = lastCorrection;
  const errs = s.B.error_list || [], hi = s.B.highlights || [];
  const DIMS = ['grammar', 'lexis', 'syntax', 'cohesion', 'content'];
  const DIM_ZH = {grammar: '语法', lexis: '词汇', syntax: '句法', cohesion: '衔接', content: '内容'};
  const dimCount = {grammar: 0, lexis: 0, syntax: 0, cohesion: 0, content: 0};
  errs.forEach(e => { if (dimCount[e.dimension] !== undefined) dimCount[e.dimension]++; });
  const sortedDims = DIMS.map(x => ({d: x, n: dimCount[x]})).sort((a, b) => b.n - a.n);
  const insight = sortedDims[0].n > 0
    ? `主要问题集中在「${DIM_ZH[sortedDims[0].d]}」${sortedDims[1].n > 0 ? `，其次「${DIM_ZH[sortedDims[1].d]}」` : ''}。`
    : '本次未发现明显问题，整体较稳定。';

  let html = `<div class="card"><div class="card-head"><h3>批改结果</h3><span class="badge">${esc(r.engine)} · 记录 ${esc(d.label || ('#' + d.submission_id))}</span></div>`;
  html += `<div class="stage ${s.A.compliant ? '' : 'halt'}"><h4>STAGE A · 合规校验 ${s.A.compliant ? '✓ 通过' : '✕ 未通过'}</h4>
    <p>${esc(s.A.reason_zh)}</p><p class="muted small">词数 ${s.A.word_count} · 相关性 ${esc(s.A.relevance)} · 照搬片段 ${s.A.copied_spans.length} 处</p>
    ${s.A.issues.length ? '<ul>' + s.A.issues.map(i => `<li>${esc(i)}</li>`).join('') + '</ul>' : ''}</div>`;
  if (r.halted) { html += '</div>'; $('c-results').innerHTML = html; return; }

  // 总评条（横向紧凑）
  html += `<div class="verdict-strip">
    <div class="verdict-band">${s.C.band}<span class="verdict-unit">档</span></div>
    <div class="verdict-strip-body">
      <div class="muted small">${esc(s.C.score_range)} · ${esc(s.C.within_band)}</div>
      <p class="verdict-insight">${esc(insight)}</p>
    </div>
    <div class="verdict-radar">${radar(DIMS.map(x => DIM_ZH[x]), DIMS.map(x => dimCount[x]), {size: 150})}</div>
  </div>`;
  // 分段 tab
  html += `<div class="seg-nav" style="margin:14px 0" id="corr-tabs">
    <button class="seg-btn ${correctionTab === 'diagnosis' ? 'active' : ''}" data-ctab="diagnosis">错误诊断（${errs.length}）</button>
    <button class="seg-btn ${correctionTab === 'upgrade' ? 'active' : ''}" data-ctab="upgrade">升档路径</button>
  </div>`;
  if (correctionTab === 'diagnosis') {
    html += `<div class="section-title">原文标注（按问题类型分色）</div>${legendHtml()}
      <div class="compare-grid">
        <div class="pane"><h4>我的作文</h4><div class="body" id="c-annotated">${highlightAll(essay, [...highlightRules(errs), ...highlightRulesGood(hi)])}</div></div>
        <div class="pane"><h4>错题本式建议（点击可定位原文）</h4>
          ${errs.map(e => `<div class="err" data-locate="${esc(e.span)}" role="button" tabindex="0" title="点击定位到原文"><span class="span">${esc(e.span)}</span> ${dimTag(e)} <span class="tag">${esc(etypeZh(e.error_type))}</span><div>建议：${esc(e.correction)}</div><div class="reason">${esc(e.reason_zh)}</div></div>`).join('') || '<p class="muted small">本次未发现需要修改的错误。</p>'}
        </div>
      </div>
      ${hi.length ? `<div class="section-title">本篇亮点</div>${hi.map(h => `<div class="err"><span class="span" style="background:var(--good-bg);color:var(--good)">${esc(h.span)}</span> <span class="tag">${esc(h.label)}</span><div class="reason">${esc(h.reason_zh)}</div></div>`).join('')}` : ''}`;
  } else {
    html += `<div class="section-title">评分档次原文（先引用）</div><div class="rubric">${esc(s.C.rubric_quote)}</div>
      <div class="section-title">作文证据句（可回溯）</div><ul>${s.C.evidence.map(e => `<li>${esc(e.span)} <span class="tag">${esc(e.supports)}</span></li>`).join('')}</ul>
      <div class="section-title">升档路径</div><ul>${s.C.upgrade_paths.map(u => `<li>${esc(u.action_zh)} → ${esc(u.expected_effect)}</li>`).join('')}</ul>
      <p class="muted small">错误仅来自 STAGE B：${s.C.cross_check.errors_used_only_from_stage_b ? '是' : '否'}${r.fallback_reason ? ' · 回退原因：' + esc(r.fallback_reason) : ''}</p>`;
  }
  html += `<div class="toolbar" style="margin-top:14px"><button class="btn ghost" id="to-compare">去独立对比页</button>
    <button class="btn ghost" onclick="window.print()">打印/导出标注页</button>
    ${qid ? '<button class="btn primary" id="modal-compare">在弹窗中对比范文</button>' : ''}</div></div>`;
  $('c-results').innerHTML = html;

  document.querySelectorAll('#c-results [data-locate]').forEach(el => {
    const go = () => locateSpan(el.dataset.locate);
    el.onclick = go;
    el.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); go(); } };
  });
  document.querySelectorAll('#corr-tabs .seg-btn').forEach(b => b.onclick = () => {
    correctionTab = b.dataset.ctab;
    renderCorrectionResult();
  });
  const btn = $('to-compare');
  if (btn) btn.onclick = () => { navigate('compare'); loadSubmissionOptions(d.submission_id); };
  const mb = $('modal-compare');
  if (mb) mb.onclick = () => { navigate('questions'); showQuestion(qid).then(() => {
    const first = currentQuestion.essays[0]; if (first) openEssayModal(first.id); else toast('该题暂无范文');
  }); };
}

$('c-run').onclick = async () => {
  const essay = $('c-essay').value.trim(), prompt = $('c-prompt').value.trim();
  if (!essay || !prompt) { $('c-status').textContent = '请先填入题目与作文。'; return; }
  $('c-status').textContent = '批改中…（配置 API 时三阶段分别调用，稍候）';
  $('c-results').innerHTML = '';
  try {
    const qid = $('c-question').value || null;
    const d = await post('/api/analyze', {
      essay_text: essay, prompt_text: prompt, task_type: $('c-type').value, question_id: qid,
      draft_id: writingDraftId || null,
    });
    lastCorrection = {essay, s: d.result.stages, r: d.result, d, qid};
    correctionTab = 'diagnosis';
    renderCorrectionResult();
    $('c-status').textContent = '完成';
    bumpToday('corrections');
  } catch (e) { $('c-status').textContent = '失败：' + e.message; }
};

// ---------- 独立对比页 ----------
async function loadSubmissionOptions(prefer) {
  const d = await api('/api/submissions');
  $('cmp-submission').innerHTML = '<option value="">选择一次批改记录</option>' + d.submissions.map(s =>
    `<option value="${s.id}" ${String(s.id) === String(prefer) ? 'selected' : ''}>${esc(s.label || ('#' + s.id))} · ${s.word_count}词 · ${esc(s.status)}</option>`).join('');
  $('cmp-submission').onchange = () => loadEssayOptions();
  if (prefer) await loadEssayOptions();
}
async function loadEssayOptions() {
  const sid = $('cmp-submission').value;
  if (!sid) { $('cmp-essay').innerHTML = '<option value="">选择范文</option>'; return; }
  const d = await api('/api/submissions/' + sid);
  const qid = d.submission.question_id;
  if (!qid) { $('cmp-essay').innerHTML = '<option value="">该记录未关联真题</option>'; return; }
  const q = await api('/api/questions/' + qid);
  $('cmp-essay').innerHTML = q.essays.map(e => `<option value="${e.id}">${esc(e.source_name)} · ${esc(e.band_claim)}</option>`).join('');
}
$('cmp-run').onclick = async () => {
  const sid = $('cmp-submission').value, eid = $('cmp-essay').value;
  if (!sid || !eid) { $('cmp-result').innerHTML = '<div class="card muted">请选择批改记录与范文。</div>'; return; }
  const d = await api(`/api/compare?submission_id=${sid}&essay_id=${eid}`);
  renderCompareView(d);
};
let lastCompare = null, compareMode = 'full';
let lastDeconstruct = null;

function wireCompareLocate() {
  document.querySelectorAll('#cmp-result [data-eid]').forEach(el => {
    el.onclick = () => locateEvidence(el.dataset.eid, el.dataset.target);
    el.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); el.click(); } };
  });
  document.querySelectorAll('#cmp-result [data-copy]').forEach(b => b.onclick = () => {
    navigator.clipboard.writeText(b.dataset.copy).then(() => toast('已复制表达')).catch(() => toast('复制失败'));
  });
}

function renderCompareView(d) {
  lastCompare = d;
  if (compareMode === 'para') { $('cmp-result').innerHTML = renderComparePara(d); wireCompareLocate(); return; }
  $('cmp-result').innerHTML = renderCompare(d);
  wireCompareLocate();
}

function setCompareMode(m) {
  compareMode = m;
  $('cmp-mode-full').classList.toggle('active', m === 'full');
  $('cmp-mode-para').classList.toggle('active', m === 'para');
  $('cmp-mode-deconstruct').classList.toggle('active', m === 'deconstruct');
  if (m === 'deconstruct') { renderDeconstruct(); return; }
  if (lastCompare) renderCompareView(lastCompare);
  else $('cmp-result').innerHTML = '<div class="empty-state"><div class="e-icon">◫</div><p style="margin:0 0 6px;font-weight:650">请先生成对比</p><p class="muted small" style="margin:0">选择批改记录与范文后点「生成对比」。</p></div>';
}

async function renderDeconstruct() {
  const eid = $('cmp-essay').value;
  if (!eid) { toast('请先选择一篇范文'); return; }
  if (lastDeconstruct && lastDeconstruct.essay_id === eid) { $('cmp-result').innerHTML = renderDeconstructHtml(lastDeconstruct); return; }
  const d = await api(`/api/essays/${encodeURIComponent(eid)}/deconstruct`);
  lastDeconstruct = d;
  $('cmp-result').innerHTML = renderDeconstructHtml(d);
}

function renderDeconstructHtml(d) {
  const roleZh = {opening: '开头', body: '主体', closing: '结尾'};
  const review = d.review || {};
  const highlights = review.highlights || [];
  return `<div class="card"><div class="card-head"><h3>范文拆解</h3><span class="badge">${esc(d.essay_id)} · ${esc(review.engine || 'local-rule')}</span></div>
    ${review.structure_zh ? `<div class="analyze-strip" style="margin-bottom:14px"><div class="analyze-body">
      <div class="insight-title">结构点评</div><div class="muted small">${esc(review.structure_zh)}</div></div></div>` : ''}
    ${highlights.length ? `<div class="section-title">亮点表达（可迁移）</div>${highlights.map(h => `<div class="err"><span class="span" style="background:var(--good-bg);color:var(--good)">${esc(h.span)}</span> <span class="tag">${esc(h.label || '')}</span><div class="reason">${esc(h.reason_zh || '')}</div></div>`).join('')}` : ''}
    <div class="section-title">段落结构（功能 · 衔接）</div>
    ${d.paragraphs.map(p => `<div class="section-title">第 ${p.index} 段 · ${roleZh[p.role] || p.role}${p.sentences.length ? ` · ${p.sentences.length} 句` : ''}</div>
      ${p.sentences.map(s => `<div class="err"><div>${esc(s.text)}</div>
        <div class="reason">${s.features.length ? '功能：' + s.features.map(esc).join(' · ') : ''}${s.cohesive.length ? ' ｜ 衔接：' + s.cohesive.map(esc).join(' · ') : ''}</div>
      </div>`).join('')}`).join('')}
    ${review.learnable_zh ? `<div class="section-title">可迁移写法</div><div class="insight-plan">${esc(review.learnable_zh)}</div>` : ''}
    ${review.note_zh ? `<p class="muted small">${esc(review.note_zh)}</p>` : ''}
    <div class="notice">范文仅供拆解学习，不可整篇套用。</div></div>`;
}
function renderComparePara(d) {
  const myHi = d.my_highlights || [];
  const modelHi = d.model_highlights || [];
  const myParas = (d.submission.essay_text || '').split(/\n\s*\n/).filter(s => s.trim());
  const mdParas = (d.model_essay.essay_text || '').split(/\n\s*\n/).filter(s => s.trim());
  const n = Math.max(myParas.length, mdParas.length);
  const review = d.model_review || {};
  return `
    <p class="muted small">按空行分段对齐，逐段比对；错误标红、范文亮点标绿。</p>
    ${legendHtml()}
    ${Array.from({length: n}, (_, i) => `
      <div class="para-row">
        <div><div class="para-label">我的 · 第 ${i + 1} 段</div><div class="para-cell">${myParas[i] ? highlightAll(myParas[i], [...highlightRules(d.errors), ...highlightRulesGood(myHi)]) : '<span class="muted small">—</span>'}</div></div>
        <div><div class="para-label">范文 · 第 ${i + 1} 段</div><div class="para-cell">${mdParas[i] ? highlightAll(mdParas[i], highlightRulesGood(modelHi)) : '<span class="muted small">—</span>'}</div></div>
      </div>`).join('')}
    ${review.structure_zh ? `<div class="section-title">范文结构点评</div><p class="muted small">${esc(review.structure_zh)}</p>` : ''}
    ${review.learnable_zh ? `<div class="section-title">可迁移写法</div><p class="muted small">${esc(review.learnable_zh)}</p>` : ''}`;
}
function renderCompare(d) {
  const myHi = d.my_highlights || [];
  const modelHi = d.model_highlights || [];
  const review = d.model_review || {};
  const _dim = {grammar: 0, lexis: 0, syntax: 0, cohesion: 0, content: 0};
  (d.errors || []).forEach(e => { if (_dim[e.dimension] !== undefined) _dim[e.dimension]++; });
  const _dimZh = {grammar: '语法', lexis: '词汇', syntax: '句法', cohesion: '衔接', content: '内容'};
  const _sorted = Object.entries(_dim).sort((a, b) => b[1] - a[1]);
  const _gapDim = _sorted[0][1] > 0 ? _dimZh[_sorted[0][0]] : null;
  const _bestExpr = modelHi[0] || null;
  const _myParas = (d.submission.essay_text || '').split(/\n\s*\n/).filter(s => s.trim()).length;
  const _mdParas = (d.model_essay.essay_text || '').split(/\n\s*\n/).filter(s => s.trim()).length;
  const _myWords = (d.submission.essay_text || '').split(/\s+/).filter(Boolean).length;
  const _mdWords = (d.model_essay.essay_text || '').split(/\s+/).filter(Boolean).length;
  return `
    <div class="analyze-strip">
      <div class="analyze-band">${d.band ?? '-'}<span class="verdict-unit">档</span></div>
      <div class="analyze-body">
        <div class="muted small">${esc(d.score_range || '')} · ${esc(d.within_band || '')}</div>
        <div class="analyze-insight">${_gapDim ? `主要差距在「${_gapDim}」维度（${_sorted[0][1]} 处问题）` : '未发现明显维度差距'} · 你 ${_myParas} 段/${_myWords} 词，范文 ${_mdParas} 段/${_mdWords} 词</div>
        ${_bestExpr ? `<div class="insight-plan">最值得迁移：${esc(_bestExpr.span)}</div>` : ''}
      </div>
      <details class="analyze-rubric"><summary>评分依据 · rubric 原文</summary>
        <div class="rubric">${esc(d.rubric_quote || '（该记录未通过合规校验，暂无档次判定）')}</div>
        ${d.evidence.length ? '<div class="section-title">证据句</div><ul>' + d.evidence.map(e => `<li>${esc(e.span)} <span class="tag">${esc(e.supports)}</span></li>`).join('') + '</ul>' : ''}
      </details>
    </div>
    ${(d.submission && d.submission.fallback_reason) ? `<div class="notice">该记录由本地规则引擎生成（模型结果未通过校验）：${esc(d.submission.fallback_reason)}</div>` : ''}
    ${(d.priority_actions || []).length ? `<div class="analyze-actions">${d.priority_actions.map(a => `<span class="tag">${esc(a.action_zh)}</span>`).join('')}</div>` : ''}
    ${legendHtml()}
    <div class="compare-grid">
      <div class="pane"><h4>我的作文 <span class="badge warn">按问题类型分色</span></h4>
        <div class="body" id="cmp-my-body">${highlightAll(d.submission.essay_text, [...highlightRules(d.errors), ...highlightRulesGood(myHi)])}</div>
        <div class="section-title">问题清单</div>${(d.errors || []).map(e => `<div class="err" data-eid="${esc(e.id || '')}" data-target="cmp-my-body" role="button" tabindex="0" title="点击定位到原文"><span class="span">${esc(e.span)}</span> ${dimTag(e)}
          <div>建议：${esc(e.correction)}</div><div class="reason">${esc(e.reason_zh)}</div></div>`).join('') || '<p class="muted small">未发现需要修改的问题。</p>'}
        ${myHi.length ? `<div class="section-title">我的亮点</div>${myHi.map(h => `<div class="err"><span class="span" style="background:var(--good-bg);color:var(--good)">${esc(h.span)}</span>
          <span class="tag">${esc(h.label)}</span><div class="reason">${esc(h.reason_zh)}</div></div>`).join('')}` : ''}
      </div>
      <div class="pane"><h4>公开范文 <span class="badge ok">亮点框选标绿</span></h4>
        <p class="muted small">${esc(d.model_essay.source_name)} · ${esc(d.model_essay.band_claim)} · <a href="${esc(d.model_essay.source_url)}" target="_blank" rel="noreferrer">来源 ↗</a></p>
        <div class="body" id="cmp-model-body">${highlightAll(d.model_essay.essay_text, highlightRulesGood(modelHi))}</div>
        <div class="section-title">可迁移表达（范文亮点 · 点击定位 · 可复制）</div>${modelHi.map(f => `<div class="err" style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px">
          <div style="min-width:0;cursor:pointer" data-eid="${esc(f.span || '')}" data-target="cmp-model-body" role="button" tabindex="0" title="点击定位到原文">
            <span class="span" style="background:var(--good-bg);color:var(--good)">${esc(f.span)}</span>
            <div class="reason"><b>${esc(f.label)}</b>：${esc(f.reason_zh)}</div>
          </div>
          <button class="btn ghost small" data-copy="${esc(f.span)}">复制</button>
        </div>`).join('') || '<p class="muted small">该范文尚未预评测，当前显示本地规则匹配到的亮点。</p>'}
        ${review.structure_zh ? `<div class="section-title">范文结构点评</div><p class="muted small">${esc(review.structure_zh)}</p>` : ''}
        ${review.learnable_zh ? `<div class="section-title">可迁移写法</div><p class="muted small">${esc(review.learnable_zh)}</p>` : ''}
        ${review.note_zh ? `<p class="muted small">${esc(review.note_zh)}</p>` : ''}
        ${(d.content_points || []).length ? `<div class="section-title">内容要点覆盖（对照题目主题词）</div>
          ${d.content_points.map(cp => `<div class="err"><span class="tag ${cp.status === 'covered' ? '' : cp.status === 'missing' ? 'warn' : ''}">${cp.status === 'covered' ? '已覆盖' : cp.status === 'missing' ? '我方缺失' : '未判断'}</span> <b>${esc(cp.term)}</b>
            ${cp.mine_evidence ? `<div class="reason">我方：${esc(cp.mine_evidence)}</div>` : ''}
            ${cp.status === 'missing' && cp.model_evidence ? `<div class="reason">范文：${esc(cp.model_evidence)}</div>` : ''}</div>`).join('')}` : ''}
        ${(d.transfer_items || []).length ? `<div class="section-title">可迁移写法（局部仿写，勿整段照搬）</div>
          ${d.transfer_items.map(ti => `<div class="err"><span class="span" style="background:var(--good-bg);color:var(--good)">${esc(ti.span)}</span> ${esc(ti.label || '')}
            <div>槽位：<code>${esc(ti.slot)}</code></div><div class="reason">${esc(ti.task_zh)}</div></div>`).join('')}` : ''}
      </div>
    </div>`;
}
// 「拆解所选范文」已并入分析视图切换（cmp-mode-deconstruct → renderDeconstruct）

// ---------- 弱项 ----------
async function loadWeakness() {
  const d = await api('/api/weakness');
  $('weak-engine').textContent = d.summary.engine === 'llm' ? '外部模型' : '本地规则';
  const ranking = d.frequency_ranking || [];
  const zhMap = {};
  ranking.forEach(r => { zhMap[r.error_type] = r.zh || r.error_type; });
  const zh = (t) => zhMap[t] || etypeZh(t);
  const top = (d.summary.top_weaknesses || [])[0];
  // 核心结论（固定可见）
  $('weak-verdict').innerHTML = top
    ? `<div class="weak-verdict-strip">
        <div class="weak-verdict-icon">${icon('target', 26)}</div>
        <div class="weak-verdict-body">
          <div class="weak-verdict-title">最该改进：<b>${esc(zh(top.error_type))}</b></div>
          <div class="muted small">${esc(top.advice_zh)}</div>
        </div>
        ${(d.summary.top_weaknesses || []).length ? `<div class="weak-verdict-tags">${d.summary.top_weaknesses.slice(0, 3).map(w => `<span class="badge">${esc(zh(w.error_type))}</span>`).join('')}</div>` : ''}
      </div>${d.summary.summary_zh ? `<p class="muted small" style="margin:10px 0 0">${esc(d.summary.summary_zh)}</p>` : ''}`
    : '<div class="empty-state"><div class="e-icon">🌱</div>还没有批改记录，弱项会在批改后自动归纳。</div>';
  // 错误频次视图（每个规范类型一条，含原始类型）
  $('weak-ranking').innerHTML = ranking.length
    ? hBars(ranking.slice(0, 6).map(r => ({label: zh(r.error_type), value: r.count})), {width: 340, labelW: 104})
      + renderRevisionTasks(d.revision_tasks, zh)
      + renderSkillStates(d.skill_states, zh)
    : '<p class="muted">暂无批改记录，先去作文批改提交一篇。</p>';
  document.querySelectorAll('#weak-view-freq [data-rt]').forEach(b => b.onclick = async () => {
    await post('/api/revision-tasks/complete', {task_id: Number(b.dataset.rt)});
    loadWeakness();
  });
  // 归纳建议（由核心结论展开）
  $('weak-summary').innerHTML = `
    <div class="section-title">高频弱项</div><ul>${(d.summary.top_weaknesses || []).map(w => `<li><b>${esc(zh(w.error_type))}</b>：${esc(w.advice_zh)}</li>`).join('')}</ul>
    <div class="section-title">下周计划</div><ul>${(d.summary.next_week_plan_zh || []).map(p => `<li>${esc(p)}</li>`).join('')}</ul>
    ${d.llm_configured ? '' : '<div class="notice">未配置外部 API，当前为本地规则摘要。可在设置页接入自己的模型。</div>'}`;
}

function renderRevisionTasks(tasks, zh) {
  if (!tasks || !tasks.length) return '';
  return `<div class="section-title">待办修改任务（${tasks.length}）</div>` +
    tasks.slice(0, 10).map(t => `<div class="err" style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px">
      <div style="min-width:0">
        <div class="span">${esc(t.span || '')}</div>
        <div class="reason">${esc(t.action_zh || (t.correction ? '建议：' + t.correction : ''))}</div>
        ${t.canonical_type ? `<span class="tag">${esc(zh(t.canonical_type))}</span>` : ''}
      </div>
      <button class="btn ghost small" data-rt="${t.id}">完成</button>
    </div>`).join('');
}

function renderSkillStates(states, zh) {
  if (!states || !states.length) return '';
  const STATUS_ZH = {learning: '学习中', reviewing: '复练中', mastered: '已掌握', paused: '已暂停'};
  return `<div class="section-title">掌握状态（按复练证据更新）</div>` +
    states.slice(0, 8).map(s => `<div class="err" style="display:flex;align-items:center;justify-content:space-between;gap:10px">
      <div><b>${esc(zh(s.skill_id))}</b> <span class="muted small">证据 ${s.evidence_count} 次${s.last_result ? ' · 最近' + (s.last_result === 'ok' ? '正确' : '待改进') : ''}</span></div>
      <span class="badge ${s.status === 'mastered' ? 'ok' : (s.status === 'reviewing' ? 'warn' : 'info')}">${STATUS_ZH[s.status] || s.status}</span>
    </div>`).join('');
}
document.querySelectorAll('#weak-segnav .seg-btn').forEach(b => b.onclick = () => {
  document.querySelectorAll('#weak-segnav .seg-btn').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  const v = b.dataset.wview;
  $('weak-view-freq').classList.toggle('hidden', v !== 'freq');
  $('weak-view-book').classList.toggle('hidden', v !== 'book');
  $('weak-view-drill').classList.toggle('hidden', v !== 'drill');
});

// ---------- 练习 ----------
let focusSeconds = 0, focusTimer = null;
function renderFocus() {
  const m = String(Math.floor(focusSeconds / 60)).padStart(2, '0');
  const s = String(focusSeconds % 60).padStart(2, '0');
  $('focus-timer').textContent = m + ':' + s;
}
$('focus-toggle').onclick = () => {
  if (focusTimer) { clearInterval(focusTimer); focusTimer = null; $('focus-toggle').textContent = '继续'; }
  else { focusTimer = setInterval(() => { focusSeconds++; renderFocus(); }, 1000); $('focus-toggle').textContent = '暂停'; }
};
$('focus-reset').onclick = () => { clearInterval(focusTimer); focusTimer = null; focusSeconds = 0; renderFocus(); $('focus-toggle').textContent = '开始'; };
document.querySelectorAll('#practice-tabs .tab').forEach(t => t.onclick = () => {
  document.querySelectorAll('#practice-tabs .tab').forEach(x => x.classList.remove('active'));
  t.classList.add('active');
  $('tab-quiz').classList.toggle('hidden', t.dataset.tab !== 'quiz');
});
// ---------- 模版库出题（写作练习 · 题库来自模版库） ----------
let quizBank = [], quizCurrent = null;
const QUIZ_FAV_KEY = 'wb_fav_quiz';
const QUIZ_TYPE_ZH = {
  sentence_completion: '句子补全', paragraph_skeleton: '段落骨架',
  expression_practice: '高级表达', theme_word_fill: '主题词填空',
  key_description: '真题关键描述',
};
const QUIZ_TYPE_DESC = {
  sentence_completion: '模板句库 + 句型库：补全 ___ 槽位写出一句',
  paragraph_skeleton: '构建块 + 三档骨架：按位置写出骨架句',
  expression_practice: '高级表达：按中文释义写出英文表达',
  theme_word_fill: '主题词库：写出该主题相关的英文名词短语',
  key_description: '真题关键描述：按最高档行文关键句写出一句（不打分）',
};
let quizState = { type: '', category: '', section: '', difficulty: '', favOnly: false, collapsed: {} };
let keyChallenge = null;
function quizFavs() { try { return new Set(JSON.parse(localStorage.getItem(QUIZ_FAV_KEY) || '[]')); } catch (e) { return new Set(); } }
function quizSaveFavs(s) { try { localStorage.setItem(QUIZ_FAV_KEY, JSON.stringify([...s])); } catch (e) { toast('收藏保存失败'); } }
function quizCategories(type) {
  const seen = [];
  for (const e of quizBank) {
    if (e.type !== type || !e.category || seen.includes(e.category)) continue;
    seen.push(e.category);
  }
  return seen;
}
function quizPool() {
  let list = quizBank;
  if (quizState.type) list = list.filter(e => e.type === quizState.type);
  if (quizState.category) list = list.filter(e => e.category === quizState.category);
  if (quizState.section) list = list.filter(e => e.section === quizState.section);
  if (quizState.difficulty) list = list.filter(e => e.difficulty === quizState.difficulty);
  if (quizState.favOnly) { const f = quizFavs(); list = list.filter(e => f.has(e.id)); }
  return list;
}
function quizRenderNav() {
  const nav = $('quiz-nav');
  const tnav = $('quiz-type-nav');
  if (tnav) {
    const allTypes = ['', 'sentence_completion', 'paragraph_skeleton', 'expression_practice', 'theme_word_fill', 'key_description'];
    const cntByType = {};
    for (const e of quizBank) cntByType[e.type] = (cntByType[e.type] || 0) + 1;
    tnav.innerHTML = allTypes.map(t => {
      const label = t ? QUIZ_TYPE_ZH[t] : '全部';
      const cnt = t ? (cntByType[t] || 0) : quizBank.length;
      return `<button class="seg-btn${quizState.type === t ? ' active' : ''}" data-qtype="${t}">${label} ${cnt}</button>`;
    }).join('');
    tnav.querySelectorAll('.seg-btn').forEach(b => b.onclick = () => {
      quizState.type = b.dataset.qtype; quizState.category = '';
      quizRenderNav(); quizDraw();
    });
  }
  const byType = {};
  for (const e of quizBank) byType[e.type] = (byType[e.type] || 0) + 1;
  const types = ['sentence_completion', 'paragraph_skeleton', 'expression_practice', 'theme_word_fill'];
  const groups = types.map(t => {
    const cats = quizCategories(t);
    const active = quizState.type === t;
    const collapsed = quizState.collapsed[t];
    return `<div class="sp-cat-group">
      <button class="sp-cat-h${active ? ' on' : ''}" data-qtype="${t}" aria-expanded="${collapsed ? 'false' : 'true'}"><span class="tri">${collapsed ? '▸' : '▾'}</span>${QUIZ_TYPE_ZH[t]} <span class="cnt">${byType[t] || 0}</span></button>
      <div class="sp-cat-list${collapsed ? ' hidden' : ''}" data-qlist="${t}">
        ${cats.map(c => `<button class="sp-cat sub${active && quizState.category === c ? ' active' : ''}" data-qtype="${t}" data-qcat="${esc(c)}">${esc(c)}</button>`).join('')}
      </div>
    </div>`;
  }).join('');
  nav.innerHTML = `<button class="sp-cat${!quizState.type ? ' active' : ''}" data-qtype="">全部题型 <span class="cnt">${quizBank.length}</span></button>` +
    groups +
    `<button class="sp-cat${quizState.type === 'key_description' ? ' active' : ''}" data-qtype="key_description">${QUIZ_TYPE_ZH.key_description} <span class="cnt">44</span></button>`;
  nav.querySelectorAll('.sp-cat-h').forEach(h => h.onclick = () => {
    const t = h.dataset.qtype;
    quizState.collapsed[t] = !quizState.collapsed[t];
    if (!quizState.collapsed[t]) { quizState.type = t; quizState.category = ''; }
    quizRenderNav(); quizDraw();
  });
  nav.querySelectorAll('.sp-cat.sub').forEach(b => b.onclick = () => {
    quizState.type = b.dataset.qtype; quizState.category = b.dataset.qcat;
    quizRenderNav(); quizDraw();
  });
  const allBtn = nav.querySelector('.sp-cat[data-qtype=""]');
  if (allBtn) allBtn.onclick = () => { quizState.type = ''; quizState.category = ''; quizRenderNav(); quizDraw(); };
  const keyBtn = nav.querySelector('.sp-cat[data-qtype="key_description"]');
  if (keyBtn) keyBtn.onclick = () => { quizState.type = 'key_description'; quizState.category = ''; quizRenderNav(); quizDraw(); };
}
function quizDraw() {
  const t = quizState.type;
  if (t === 'key_description') { loadKeyDesc(); return; }
  const pool = quizPool();
  $('quiz-count').textContent = pool.length + ' 题';
  $('quiz-title').textContent = quizState.category ? (QUIZ_TYPE_ZH[t] + ' · ' + quizState.category) : (t ? QUIZ_TYPE_ZH[t] : '模版库出题');
  $('quiz-desc').textContent = t ? QUIZ_TYPE_DESC[t] : '从模板句库 / 句型库 / 构建块 / 高级表达 / 主题词库 / 真题关键描述出题';
  if (!pool.length) {
    quizCurrent = null;
    $('quiz-card').innerHTML = `<div class="sp-empty"><b>没有匹配的题目</b><p class="muted small" style="margin:4px 0 10px">换个题型/分类，或清空筛选。</p><button class="btn ghost small" id="quiz-reset-empty">清空筛选并返回全部</button></div>`;
    const rb = $('quiz-reset-empty'); if (rb) rb.onclick = quizClearFilters;
    return;
  }
  quizCurrent = pool[Math.floor(Math.random() * pool.length)];
  renderQuizCard(quizCurrent);
}
async function loadKeyDesc() {
  $('quiz-count').textContent = '44 题';
  $('quiz-title').textContent = '真题关键描述';
  $('quiz-desc').textContent = QUIZ_TYPE_DESC.key_description;
  $('quiz-card').innerHTML = '<p class="muted">抽取真题关键描述…（首次可能调用模型，约需十几秒）</p>';
  try {
    const d = await api('/api/self-test/challenge');
    keyChallenge = d.challenge;
    quizCurrent = null;
    renderKeyDescCard(keyChallenge);
  } catch (e) { $('quiz-card').innerHTML = '<div class="notice">抽题失败：' + esc(e.message) + '</div>'; }
}
function renderKeyDescCard(c) {
  const roleZh = {opening: '开头点题', body: '主体描述', closing: '结尾升华'}[c.role] || '关键描述';
  $('quiz-card').innerHTML = `<div class="tagrow">
      <span class="badge">真题关键描述</span><span class="tag">${esc(roleZh)}</span><span class="tag">${esc(c.hint || '')}</span>
    </div>
    <h3 style="margin:10px 0 4px">${esc(c.prompt_zh)}</h3>
    <p class="muted small">题目编号 ${esc(c.id)} · 参考句只用于对照，写出你自己的一句即可</p>`;
  $('quiz-input').value = '';
  $('quiz-result').innerHTML = '';
}
function renderQuizCard(e) {
  const fav = quizFavs().has(e.id);
  const secZh = e.section === 'A' ? '小作文' : (e.section === 'B' ? '大作文' : '通用');
  $('quiz-card').innerHTML = `<div class="tagrow">
      <span class="badge">${esc(QUIZ_TYPE_ZH[e.type] || e.type)}</span><span class="tag">${esc(secZh)}</span>
      <span class="tag">${esc(e.category || '')}</span><span class="tag">${esc(spDiffZh(e.difficulty))}</span>
      ${e.source ? `<span class="muted small">来源：${esc(e.source)}</span>` : ''}
    </div>
    ${e.stem_en ? `<div class="pattern">${esc(e.stem_en)}</div>` : ''}
    ${e.stem_zh ? `<p class="muted small">提示：${esc(e.stem_zh)}</p>` : ''}
    ${e.fill_guide_zh ? `<p class="muted small">填充：${esc(e.fill_guide_zh)}</p>` : ''}
    ${e.scene_zh ? `<p class="muted small">场景：${esc(e.scene_zh)}</p>` : ''}
    ${e.example ? `<p class="muted small">参考：${esc(e.example)}</p>` : ''}
    <div class="sp-actions">
      ${e.stem_en ? `<button class="btn ghost small" data-qcopy="${esc(e.stem_en)}">复制题干</button>` : ''}
      ${e.reference_en ? `<button class="btn ghost small" data-qcopy="${esc(e.reference_en)}">复制参考表达</button>` : ''}
      <button class="btn ghost small quiz-fav" data-qfav="${esc(e.id)}">${fav ? '★ 已收藏' : '☆ 收藏'}</button>
    </div>`;
  $('quiz-input').value = '';
  $('quiz-result').innerHTML = '';
  const cp = $('quiz-card').querySelector('button[data-qcopy]');
  if (cp) cp.onclick = () => navigator.clipboard.writeText(cp.dataset.qcopy).then(() => toast('已复制')).catch(() => toast('复制失败'));
  const fv = $('quiz-card').querySelector('.quiz-fav');
  if (fv) fv.onclick = () => {
    const id = fv.dataset.qfav; const s = quizFavs();
    if (s.has(id)) { s.delete(id); toast('已取消收藏'); } else { s.add(id); toast('已收藏题目'); }
    quizSaveFavs(s); renderQuizCard(quizCurrent);
  };
}
function quizClearFilters() {
  $('quiz-section').value = ''; $('quiz-diff').value = ''; $('quiz-fav-only').checked = false;
  quizState.type = ''; quizState.category = ''; quizState.section = ''; quizState.difficulty = ''; quizState.favOnly = false;
  quizRenderNav(); quizDraw();
}
async function loadQuiz() {
  if (!quizBank.length) {
    const d = await api('/api/practice/bank');
    quizBank = d.exercises || [];
  }
  quizRenderNav();
  quizDraw();
  loadQuizHistory().catch(() => {});
}
async function loadQuizHistory() {
  const [q, st] = await Promise.all([
    api('/api/quiz/history').catch(() => ({history: []})),
    api('/api/self-test/history').catch(() => ({history: []})),
  ]);
  const items = [
    ...(q.history || []).map(h => ({...h, typeLabel: QUIZ_TYPE_ZH[h.kind] || h.kind, prompt_zh: ''})),
    ...(st.history || []).map(h => ({...h, typeLabel: '真题关键描述'})),
  ].sort((a, b) => (a.id < b.id ? 1 : -1)).slice(0, 30);
  $('quiz-history').innerHTML = items.length ? items.map(h => `
    <div class="list-item" style="cursor:default"><div class="meta">${esc(h.created_at.slice(0,16))} · ${esc(h.typeLabel)}</div>
      ${h.prompt_zh ? `<div class="title">${esc(h.prompt_zh)}</div>` : ''}
      <div>作答：${esc(h.user_text)}</div>
      <div class="reason">${h.feedback && h.feedback.suggestions_zh ? esc(h.feedback.suggestions_zh) : ''}${h.feedback && h.feedback.improved_en ? ' ｜ 建议：' + esc(h.feedback.improved_en) : ''}</div></div>`).join('')
    : '<p class="muted small">暂无记录。提交一次后会出现在这里。</p>';
}
$('quiz-next').onclick = quizDraw;
$('quiz-section').onchange = () => { quizState.section = $('quiz-section').value; quizDraw(); };
$('quiz-diff').onchange = () => { quizState.difficulty = $('quiz-diff').value; quizDraw(); };
$('quiz-fav-only').onchange = () => { quizState.favOnly = $('quiz-fav-only').checked; quizDraw(); };
$('quiz-clear').onclick = quizClearFilters;
$('quiz-submit').onclick = async () => {
  const text = $('quiz-input').value.trim();
  if (!text) { toast('请先作答'); return; }
  const isKey = quizState.type === 'key_description';
  if (isKey && !keyChallenge) { toast('请先「换一题」抽取题目'); return; }
  if (!isKey && !quizCurrent) { toast('请先「换一题」抽取题目'); return; }
  $('quiz-result').innerHTML = '<p class="muted">点评中…</p>';
  try {
    let f;
    if (isKey) {
      const d = await post('/api/self-test/submit', {challenge_id: keyChallenge.id, user_text: text});
      f = d.feedback;
    } else {
      const d = await post('/api/practice/quiz', {exercise: quizCurrent, user_text: text});
      f = d.feedback;
    }
    const refs = (f.references && f.references.length) ? f.references : (quizCurrent && quizCurrent.reference_en ? [quizCurrent.reference_en] : []);
    const verdictOk = f.verdict === 'ok';
    $('quiz-result').innerHTML = `<div class="result-box" style="border-left-color:${verdictOk ? 'var(--good)' : 'var(--warn)'}"><b style="color:${verdictOk ? 'var(--good)' : 'var(--warn)'}">${verdictOk ? '通过' : '需要改写'}</b> <span class="badge">${esc(f.engine || 'local-rule')} · 不打分</span>
      ${(f.issues || []).length ? '<div class="section-title">发现的问题</div><ul>' + f.issues.map(i => `<li>${esc(i)}</li>`).join('') + '</ul>' : ''}
      <p>${esc(f.suggestions_zh || '')}</p>
      ${f.improved_en ? `<div class="section-title">参考改法</div><div class="prompt-box">${esc(f.improved_en)}</div>` : ''}
      ${refs.length ? `<div class="section-title">本题参考表达</div><ul>${refs.map(r => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}
      ${(f.notes || []).length ? `<p class="muted small">说明：${f.notes.map(esc).join('；')}</p>` : ''}
      ${f.fallback_reason ? `<p class="muted small">回退原因：${esc(f.fallback_reason)}</p>` : ''}</div>`;
    bumpToday('quiz');
    await loadQuizHistory();
  } catch (e) { $('quiz-result').innerHTML = '<div class="notice">提交失败：' + esc(e.message) + '</div>'; }
};

// ---------- 表达框架 ----------
let knowledge = null;
const TAG_COLORS = [
  ['var(--primary)', 'var(--primary-soft)'], ['var(--accent)', 'var(--accent-soft)'],
  ['#c26b2c', '#fff1e4'], ['#3b82c4', '#e8f3ff'], ['#a05bbd', '#f7ebff'],
  ['#19877a', '#e5f8f6'], ['#b57a1c', '#fff7e5'], ['#65718c', '#eef1f7'],
];
async function loadKnowledge() {
  if (!knowledge) {
    knowledge = await api('/api/knowledge');
    $('knowledge-source').textContent = `${knowledge.source.title} · 导入于 ${knowledge.imported_at} · ${knowledge.source.url}`;
    $('knowledge-official').textContent = knowledge.official_note_zh || '';
  }
  renderTags();
  if (!sentenceBank) sentenceBank = await api('/api/sentence-bank');
  spRenderNav();
  renderSentencePatterns();
}
/* ===== 通用句型库（v2.3.0 分类树版：group 大类 → category/小类） ===== */
const SP_FAV_KEY = 'wb_fav_sp';
const SP_GROUP_ORDER = ['书信功能', '大作文功能', '高级句式', '建议与请求'];
const SP_GROUP_DESC = {
  '书信功能': '小作文各类信函：开头目的、结尾期待、推荐通知、邀请活动、感谢道歉',
  '大作文功能': '大作文：描述图画图表、引入寓意、论证展开、分析原因、总结展望',
  '高级句式': '跨场景句式升级：倒装、强调、名词化',
  '建议与请求': '建议与请求（委婉 / 明确 / 条件 / 请求四小类），大小作文通用',
};
let spState = { group: '', cat: '', collapsed: {} };
function spFavs() { try { return new Set(JSON.parse(localStorage.getItem(SP_FAV_KEY) || '[]')); } catch (e) { return new Set(); } }
function spSaveFavs(s) { try { localStorage.setItem(SP_FAV_KEY, JSON.stringify([...s])); } catch (e) { toast('收藏保存失败'); } }
function spDiffZh(d) { return d === 'ielts' ? '雅思可借鉴' : (d === 'advanced' ? '进阶表达' : '考研核心'); }
// 建议大类下用 sub 作为小类，其余用 category
function spCatKey(p) { return p.group === '建议与请求' ? (p.sub || p.category) : p.category; }
function spCategories(group) {
  const pats = (sentenceBank && sentenceBank.sentence_patterns) || [];
  const seen = [];
  for (const p of pats) {
    const c = spCatKey(p);
    if (p.group !== group || !c || seen.includes(c)) continue;
    seen.push(c);
  }
  return seen;
}
function spCounts() {
  const pats = (sentenceBank && sentenceBank.sentence_patterns) || [];
  const byGroup = {}, byCat = {};
  for (const p of pats) {
    byGroup[p.group] = (byGroup[p.group] || 0) + 1;
    const c = spCatKey(p);
    if (c) byCat[p.group + '|' + c] = (byCat[p.group + '|' + c] || 0) + 1;
  }
  return { byGroup, byCat, total: pats.length };
}
function spRenderNav() {
  const { byGroup, byCat, total } = spCounts();
  const nav = $('sp-nav');
  nav.innerHTML = `<button class="sp-cat${!spState.group ? ' active' : ''}" data-spgroup="" data-spcat="">全部句型 <span class="cnt">${total}</span></button>` +
    SP_GROUP_ORDER.map(g => {
      const cats = spCategories(g);
      const active = spState.group === g;
      const collapsed = spState.collapsed[g];
      return `<div class="sp-cat-group">
        <button class="sp-cat-h${active ? ' on' : ''}" data-grouph="${g}" aria-expanded="${collapsed ? 'false' : 'true'}"><span class="tri">${collapsed ? '▸' : '▾'}</span>${esc(g)} <span class="cnt">${byGroup[g] || 0}</span></button>
        <div class="sp-cat-list${collapsed ? ' hidden' : ''}" data-list="${esc(g)}">
          ${cats.map(c => `<button class="sp-cat sub${active && spState.cat === c ? ' active' : ''}" data-spgroup="${esc(g)}" data-spcat="${esc(c)}">${esc(c)} <span class="cnt">${byCat[g + '|' + c] || 0}</span></button>`).join('')}
        </div>
      </div>`;
    }).join('');
  nav.querySelectorAll('.sp-cat-h').forEach(h => h.onclick = () => {
    const g = h.dataset.grouph;
    spState.collapsed[g] = !spState.collapsed[g];
    if (!spState.collapsed[g]) { spState.group = g; spState.cat = ''; }
    spRenderNav(); renderSentencePatterns();
  });
  nav.querySelectorAll('.sp-cat').forEach(b => {
    b.onclick = () => {
      spState.group = b.dataset.spgroup || '';
      spState.cat = b.dataset.spcat || '';
      spRenderNav(); renderSentencePatterns();
    };
  });
}
function renderSentencePatterns() {
  const pats = (sentenceBank && sentenceBank.sentence_patterns) || [];
  const kw = ($('sp-search').value || '').trim().toLowerCase();
  const diff = $('sp-diff').value;
  const favOnly = $('sp-fav-only').checked;
  const favs = spFavs();
  let list = pats;
  if (spState.group) list = list.filter(p => p.group === spState.group);
  if (spState.cat) list = list.filter(p => spCatKey(p) === spState.cat);
  if (diff) list = list.filter(p => p.difficulty === diff);
  if (favOnly) list = list.filter(p => favs.has(p.id));
  if (kw) list = list.filter(p => [p.pattern, p.function_zh, p.scene_zh, p.fill_guide_zh, p.example, p.group, spCatKey(p)].some(v => (v || '').toLowerCase().includes(kw)));
  const title = spState.cat ? (spState.group + ' · ' + spState.cat) : (spState.group ? spState.group : '全部句型');
  $('sp-title').textContent = title;
  $('sp-desc').textContent = (spState.group ? (SP_GROUP_DESC[spState.group] || '') : '按左侧大类 → 小类浏览，点句型直接复制');
  $('sp-count').textContent = list.length + ' 条';
  // 树结构分组折叠展示（禁止卡片平铺堆叠）
  const grouped = {};
  for (const p of list) {
    const key = spState.group ? spCatKey(p) : (p.group + ' · ' + spCatKey(p));
    (grouped[key] = grouped[key] || []).push(p);
  }
  const row = (p) => {
    const fav = favs.has(p.id);
    return `<div class="sp-row${fav ? ' faved' : ''}">
      <div class="sp-row-main">
        <div class="sp-pattern" data-pat="${esc(p.pattern)}" title="点击复制句型">${esc(p.pattern)}</div>
        ${p.example ? `<div class="muted small">例：${esc(p.example)}</div>` : ''}
        <div class="meta">${esc(p.function_zh || '')}${p.scene_zh ? ' · ' + esc(p.scene_zh) : ''}${p.fill_guide_zh ? ' · ' + esc(p.fill_guide_zh) : ''} · ${esc(spDiffZh(p.difficulty))}</div>
      </div>
      <div class="sp-row-actions">
        <button class="btn ghost small" data-copy="${esc(p.pattern)}">复制</button>
        <button class="btn ghost small sp-fav" data-fav="${esc(p.id)}">${fav ? '★' : '☆'}</button>
      </div>
    </div>`;
  };
  const LIMIT = 30;
  let html = '';
  for (const [key, items] of Object.entries(grouped)) {
    const shown = items.slice(0, LIMIT);
    html += `<details class="sp-block" open><summary><b>${esc(key)}</b><span class="cnt">${items.length}</span></summary>
      ${shown.map(row).join('')}
      ${items.length > LIMIT ? `<button class="btn ghost small sp-more" data-key="${esc(key)}" style="margin-top:6px">展开全部 ${items.length} 条</button>` : ''}
    </details>`;
  }
  $('sentence-patterns').innerHTML = html || '<div class="sp-empty"><b>没有匹配的句型</b><p class="muted small" style="margin:4px 0 10px">换个关键词，或清空筛选后从左侧分类进入。</p><button class="btn ghost small" id="sp-reset-empty">清空筛选并返回全部</button></div>';
  document.querySelectorAll('.sp-more').forEach(m => m.onclick = () => {
    const items = grouped[m.dataset.key] || [];
    m.outerHTML = items.map(row).join('');
    bindSpPattern();
  });
  const resetBtn = $('sp-reset-empty');
  if (resetBtn) resetBtn.onclick = spClearFilters;
  bindSpPattern();
}
function bindSpPattern() {
  document.querySelectorAll('.sp-pattern').forEach(el => el.onclick = () => {
    navigator.clipboard.writeText(el.dataset.pat).then(() => toast('已复制句型')).catch(() => toast('复制失败'));
  });
  document.querySelectorAll('button[data-copy]').forEach(el => el.onclick = () => {
    navigator.clipboard.writeText(el.dataset.copy).then(() => toast('已复制句型')).catch(() => toast('复制失败'));
  });
  document.querySelectorAll('.sp-fav').forEach(el => el.onclick = () => {
    const id = el.dataset.fav; const s = spFavs();
    if (s.has(id)) { s.delete(id); toast('已取消收藏'); } else { s.add(id); toast('已收藏句型'); }
    spSaveFavs(s); spRenderNav(); renderSentencePatterns();
  });
}
function spClearFilters() {
  $('sp-search').value = ''; $('sp-diff').value = ''; $('sp-fav-only').checked = false;
  spState.group = ''; spState.cat = '';
  spRenderNav(); renderSentencePatterns();
}
$('sp-search').oninput = renderSentencePatterns;
$('sp-diff').onchange = renderSentencePatterns;
$('sp-fav-only').onchange = renderSentencePatterns;
$('sp-clear').onclick = spClearFilters;
function renderTags() {
  const allGroups = knowledge.expression_groups || [];
  const q = ($('expr-search') && $('expr-search').value || '').trim().toLowerCase();
  const filtered = q ? allGroups.filter(g => (g.topic_zh || '').toLowerCase().includes(q)) : allGroups;
  const indexOf = (g) => allGroups.indexOf(g);
  const renderBlock = (list) => list.length ? `<div class="tag-cloud">${list.map(g => {
    const i = indexOf(g);
    const c = TAG_COLORS[i % TAG_COLORS.length];
    return `<button class="expr-tag" data-group="${i}" style="--tag-color:${c[0]};--tag-soft:${c[1]}">
      <b>${esc(g.topic_zh)}</b><small>${g.llm_generated ? '模型整理' : (g.source && g.source.indexOf('项目补充') === 0 ? '项目整理' : '对话沉淀')}</small><br>
      <span class="expr-count">${(g.items || []).length} 条 · T4</span></button>`;
  }).join('')}</div>` : '<p class="muted">暂无标签，可点「添加标签」由模型整理。</p>';
  const elBig = $('expr-tags-big'); if (elBig) elBig.innerHTML = renderBlock(filtered.filter(g => g.scope === 'B'));
  const elSmall = $('expr-tags-small'); if (elSmall) elSmall.innerHTML = renderBlock(filtered.filter(g => g.scope === 'A'));
  document.querySelectorAll('#expr-big .expr-tag, #expr-small .expr-tag').forEach(el => el.onclick = () => openExprModal(allGroups[Number(el.dataset.group)]));
}
document.querySelectorAll('#expr-segnav .seg-btn').forEach(b => b.onclick = () => {
  document.querySelectorAll('#expr-segnav .seg-btn').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  const v = b.dataset.esub;
  $('expr-big').classList.toggle('hidden', v !== 'big');
  $('expr-small').classList.toggle('hidden', v !== 'small');
  $('expr-sentences').classList.toggle('hidden', v !== 'sentences');
  if (v === 'sentences') { spRenderNav(); renderSentencePatterns(); }
});
function openExprModal(g) {
  if (!g) return;
  openModal('高级表达 · ' + g.topic_zh, `<div class="tagrow"><span class="tag">${(g.items || []).length} 条</span><span class="tag">${esc(g.source || (g.llm_generated ? 'llm_generated' : '项目标签库'))}</span><button class="btn ghost small" id="expr-recite-toggle">背诵卡：隐藏英文</button></div>
    ${g.note_zh ? `<div class="notice">${esc(g.note_zh)}</div>` : ''}
    ${(g.items || []).map(x => `<div class="expr-row"><div class="expr-en">${esc(x.en)}</div>
      <div class="expr-meta"><span class="tag">${esc(x.level || 'T4')}</span><span class="tag">${esc(x.register || '书面')}</span>${x.difficulty ? `<span class="tag">${esc(spDiffZh(x.difficulty))}</span>` : ''}${x.recommended ? '<span class="badge ok">推荐</span>' : ''}</div>
      <div class="muted small">${esc(x.zh)} · ${esc(x.note)}</div></div>`).join('')}
    <div class="notice">仅作表达参考，不要整段背诵；搭配自然度须结合具体语境判断。</div>`);
  const btn = $('expr-recite-toggle');
  let hidden = false;
  if (btn) btn.onclick = () => {
    hidden = !hidden;
    document.querySelectorAll('#modal-body .expr-en').forEach(el => el.classList.toggle('recite-hidden', hidden));
    btn.textContent = hidden ? '背诵卡：显示英文' : '背诵卡：隐藏英文';
  };
}
$('expr-search').oninput = renderTags;
$('expr-add-toggle').onclick = () => { $('expr-add-form').classList.toggle('hidden'); if (!$('expr-add-form').classList.contains('hidden')) $('expr-topic-input').focus(); };
$('expr-add-cancel').onclick = () => { $('expr-add-form').classList.add('hidden'); $('expr-add-status').textContent = '由外部模型实时整理，结果标注来源；不会覆盖已有标签。'; };
$('expr-add-confirm').onclick = async () => {
  const topic = $('expr-topic-input').value.trim();
  if (!topic) { $('expr-add-status').textContent = '请先输入标签名。'; return; }
  $('expr-add-status').textContent = '正在调用模型整理…';
  try {
    const d = await post('/api/expressions/generate', {topic_zh: topic});
    knowledge = null;
    await loadKnowledge();
    $('expr-add-form').classList.add('hidden');
    $('expr-topic-input').value = '';
    toast('已添加标签：' + d.group.topic_zh);
    openExprModal(d.group);
  } catch (e) { $('expr-add-status').textContent = '添加失败：' + e.message; }
};
async function loadErrorBook() {
  const d = await api('/api/error-book');
  $('static-corr-list').innerHTML = (d.static_corrections || []).map(c => `
    <div class="list-item" style="cursor:default"><div class="title">${esc(c.original)} <span class="badge warn">${esc(c.verdict)}</span></div>
    <ul>${(c.issues || []).map(i => `<li>${esc(i)}</li>`).join('')}</ul>
    <div class="muted small">推荐：${(c.corrected || []).map(esc).join(' ｜ ')}</div>
    <div class="muted small">${esc(c.note_zh)}</div></div>`).join('');
  const max = Math.max(1, ...d.ranking.map(r => r.count));
  $('errorbook-summary').innerHTML = `<div class="section-title">我的错误类型分布（${d.items.length} 条）</div>
    ${d.ranking.map(r => `<div class="list-item" style="cursor:default"><div class="title">${esc(etypeZh(r.error_type))} · ${r.count}</div><div class="bar"><i style="width:${r.count / max * 100}%"></i></div></div>`).join('') || '<div class="notice">还没有批改记录，先去作文批改提交一篇。</div>'}`;
  const grouped = {};
  d.items.forEach(i => { (grouped[i.error_type] = grouped[i.error_type] || []).push(i); });
  $('errorbook-list').innerHTML = Object.entries(grouped).map(([type, items]) => `
    <details class="guide-tip" open><summary><b>${esc(etypeZh(type))}</b> · ${items.length} 条</summary>
      ${items.slice(0, 12).map(i => `<div class="err"><div class="muted small">${esc(i.label || ('记录 #' + i.submission_id))}</div>
        <div>${highlightAll(i.sentence || i.span, [{span: i.span, cls: 'bad'}])}</div>
        <div class="reason">建议：${esc(i.correction)} ｜ ${esc(i.reason_zh)}</div></div>`).join('')}
      ${items.length > 12 ? `<p class="muted small">仅展示最近 12 条。</p>` : ''}
    </details>`).join('');
}
let currentDrill = null;
async function loadDrill() {
  const d = await api('/api/drill');
  currentDrill = d.drill;
  $('drill-input').value = '';
  $('drill-result').innerHTML = '';
  $('drill-box').innerHTML = `<div class="tagrow"><span class="badge">${currentDrill.kind === 'connector' ? '连接词选择' : '改错'}</span><span class="tag">${esc(etypeZh(currentDrill.error_type))}</span></div>
    <p style="white-space:pre-wrap;margin:8px 0 4px">${esc(currentDrill.prompt_zh)}</p>
    ${currentDrill.options ? '<div class="tagrow">' + currentDrill.options.map(o => `<span class="tag">${esc(o)}</span>`).join('') + '</div>' : ''}
    <p class="muted small">真实错误样本 ${currentDrill.sample_count || 0} 条；不足时以连接词题兜底，不虚构能力分。</p>`;
  await loadDrillHistory();
}
async function loadDrillHistory() {
  const d = await api('/api/drill/history');
  $('drill-history').innerHTML = d.history.length ? d.history.map(h => `
    <div class="list-item" style="cursor:default"><div class="meta">${esc(h.created_at.slice(0,16))} · ${esc(h.topic_id || '')}</div>
      <div>作答：${esc(h.user_text)}</div>
      <div class="reason">${esc(h.feedback.suggestions_zh || '')} ｜ <span class="badge ${h.feedback.mastery === '掌握' ? 'ok' : 'warn'}">${esc(h.feedback.mastery)}</span></div></div>`).join('')
    : '<p class="muted small">暂无记录。提交一次后会出现在这里。</p>';
}
$('drill-next').onclick = () => loadDrill().catch(e => toast('抽题失败：' + e.message));
$('drill-submit').onclick = async () => {
  const answer = $('drill-input').value.trim();
  if (!answer) { toast('请先作答'); return; }
  if (!currentDrill) { toast('请先点「换一题」'); return; }
  $('drill-result').innerHTML = '<p class="muted">批改中…</p>';
  try {
    const d = await post('/api/drill/submit', {drill_id: currentDrill.id, answer});
    const f = d.feedback;
    $('drill-result').innerHTML = `<div class="result-box"><b>${f.verdict === 'ok' ? '回答正确' : '需要复习'}</b> <span class="badge ${f.mastery === '掌握' ? 'ok' : 'warn'}">${esc(f.mastery)}</span>
      ${f.improved_en ? `<div class="section-title">参考答案</div><div class="prompt-box">${esc(f.improved_en)}</div>` : ''}
      <p>${esc(f.suggestions_zh)}</p></div>`;
    bumpToday('drills');
    await loadDrillHistory();
  } catch (e) { $('drill-result').innerHTML = '<div class="notice">提交失败：' + esc(e.message) + '</div>'; }
};

let sentenceBank = null, expressionNotes = null, buildCurrentId = null, buildLoadedName = '';
const BUILD_POS = {opening: '开头', body: '主体', closing: '结尾'};
const BUILD_VARIANTS = {
  A: [['', '全部小作文'], ['Letter', '书信'], ['Notice', '通知/告示'], ['Minutes', '会议纪要']],
  B: [['', '全部大作文'], ['Cartoon', '图画作文'], ['Chart', '图表作文'], ['Text', '文字/材料评论']]
};
let buildState = {
  currentStep: 'opening', slots: {opening: '', body: '', closing: ''},
  selected: {opening: '', body: '', closing: ''}, variables: {}, drafts: {}, contextKey: ''
};
function buildVariantOptions() {
  const section = $('build-section').value;
  $('build-variant').innerHTML = (BUILD_VARIANTS[section] || []).map(v => `<option value="${v[0]}">${v[1]}</option>`).join('');
}
let buildInitialized = false;
async function loadBuildPage() {
  // 幂等：首次进入才加载数据并初始化；再次进入只刷新模板列表并重渲染，不重置草稿
  if (!buildInitialized) {
    buildInitialized = true;
    await loadBuild();
  } else {
    await loadBuildList();
    renderBuild();
  }
  updateBuildSaveLabel();
}
async function loadBuild() {
  if (!sentenceBank) sentenceBank = await api('/api/sentence-bank');
  if (!expressionNotes) expressionNotes = await api('/api/knowledge');
  buildVariantOptions();
  await loadBuildList();
  initBuildSlots();
  renderBuild();
}
async function loadBuildList() {
  const d = await api('/api/templates/custom');
  $('build-versions').innerHTML = '<option value="">我的模板…</option>' + d.templates.map(t =>
    `<option value="${t.id}">${esc(t.name)} · ${esc(t.section)}${t.variant ? '/' + esc(t.variant) : ''}</option>`).join('');
}
function buildContextKey() { return $('build-section').value + ':' + $('build-variant').value; }
function blockVariants(b) { return b.variants || (b.variant ? [b.variant] : []); }
function buildBlocks() {
  const section = $('build-section').value;
  const variant = $('build-variant').value;
  return (sentenceBank.build_blocks || []).filter(b => b.section === section && (!variant || blockVariants(b).includes(variant)));
}
function findBuildBlock(id) { return (sentenceBank.build_blocks || []).find(b => b.id === id) || null; }
function cloneBuildVariables(variables) {
  return {...(variables || {}), expression_by_pos: {...(variables?.expression_by_pos || {})}};
}
function cacheBuildDraft() {
  if (!buildState.contextKey) return;
  buildState.drafts[buildState.contextKey] = {
    slots: {...buildState.slots}, selected: {...buildState.selected}, variables: cloneBuildVariables(buildState.variables)
  };
}
function initBuildSlots(useDraft = true) {
  const key = buildContextKey();
  const draft = useDraft ? buildState.drafts[key] : null;
  if (draft) {
    buildState.slots = {...draft.slots};
    buildState.selected = {...draft.selected};
    buildState.variables = cloneBuildVariables(draft.variables);
  } else {
    const blocks = buildBlocks();
    buildState.slots = {opening: '', body: '', closing: ''};
    buildState.selected = {opening: '', body: '', closing: ''};
    buildState.variables = {};
    Object.keys(BUILD_POS).forEach(pos => {
      const first = blocks.find(b => b.position === pos);
      if (first) { buildState.slots[pos] = first.template; buildState.selected[pos] = first.id; }
    });
  }
  buildState.contextKey = key;
  buildState.currentStep = 'opening';
}
function normalizeExpressionText(text) {
  return String(text || '').replace(/\[[^\]]*\]|【[^】]*】|\{[^}]*\}/g, '___').replace(/[ \t]+/g, ' ').trim();
}
function expressionItemsById() {
  const out = {};
  (expressionNotes?.expression_groups || []).forEach(g => (g.items || []).forEach(item => {
    if (item.id) out[item.id] = {...item, group_id: g.id, group_topic: g.topic_zh};
  }));
  return out;
}
function buildExpressionHtml(block, pos) {
  const refs = block?.expression_refs || [];
  if (!refs.length) return '';
  const lookup = expressionItemsById();
  const groups = {};
  refs.forEach(ref => {
    const item = lookup[ref];
    if (item) (groups[item.group_id] ||= {topic: item.group_topic, items: []}).items.push(item);
  });
  const selectedRef = buildState.variables.expression_by_pos?.[pos] || '';
  const content = Object.entries(groups).map(([gid, g]) => `<section class="expression-group"><div class="expression-group-title">${esc(g.topic)} <span class="muted small">${gid}</span></div>${g.items.map(item => `<button type="button" class="expression-choice build-choice${selectedRef === item.id ? ' is-selected' : ''}" data-pos="${pos}" data-expr-id="${esc(item.id)}" aria-pressed="${selectedRef === item.id}" title="用此表达替换当前段，可继续改写"><span class="expression-en">${esc(normalizeExpressionText(item.en))}</span><span class="expression-zh">${esc(item.zh || '')}</span></button>`).join('')}</section>`).join('');
  return `<details class="build-expressions build-choice-panel" open><summary><span><b>高级表达积累</b><small>在骨架基础上选择表达，点击后仍可改写</small></span><span class="badge info">${refs.length} 条</span></summary><div class="expression-list">${content}</div></details>`;
}
function applyBuildExpression(pos, ref) {
  const item = expressionItemsById()[ref];
  if (!item || !BUILD_POS[pos]) return;
  buildState.slots[pos] = normalizeExpressionText(item.en);
  buildState.variables.expression_by_pos = {...(buildState.variables.expression_by_pos || {}), [pos]: ref};
  buildState.variables.last_expression_ref = ref;
  buildState.variables.last_expression_group = item.group_id;
  renderBuildStep(buildBlocks());
  refreshBuildPreview();
}
function bindExpressionChoices() {
  document.querySelectorAll('.expression-choice').forEach(btn => {
    btn.onclick = () => applyBuildExpression(btn.dataset.pos, btn.dataset.exprId);
  });
}
function renderBuildStep(blocks) {
  const pos = buildState.currentStep;
  const group = blocks.filter(b => b.position === pos);
  const posMeta = {opening: '点题 · 表明立场', body: '论证 · 展开细节', closing: '总结 · 升华'};
  if (!group.length) {
    $('build-slots').innerHTML = `<div class="empty-state"><div class="e-icon">◌</div><p style="margin:0 0 6px;font-weight:650">${BUILD_POS[pos]}段暂无候选句</p><p class="muted small" style="margin:0">切换题型或段落再试。</p></div>`;
    $('build-library').innerHTML = '';
    return;
  }
  const selectedId = buildState.selected[pos] || '';
  const current = group.find(b => b.id === selectedId) || group.find(b => b.template === buildState.slots[pos]) || null;
  if (current && !selectedId) buildState.selected[pos] = current.id;
  const cands = group.map((b, i) => `<button class="cand-chip build-choice${b.id === buildState.selected[pos] ? ' is-selected' : ''}" draggable="true" data-pos="${pos}" data-idx="${i}" data-id="${esc(b.id)}" aria-pressed="${b.id === buildState.selected[pos]}" title="${esc(b.strategy || '功能候选')} · 点击填入 · 拖动排序"><span>${esc(b.function_zh)}</span></button>`).join('');
  const meta = current ? `${posMeta[pos]} · 适用：${esc(current.scene_zh)}` : `${posMeta[pos]} · 当前为自定义改写文本`;
  const guide = current ? `填充：${esc(current.fill_guide_zh)}` : '填充：保留当前自定义文本，或重新选择候选。';
  const detail = current ? `<div class="build-meta"><span class="tag">${esc(current.difficulty || 'core')}</span><span class="tag">${esc(current.strategy || '功能候选')}</span><span class="tag">${(current.template.match(/___/g) || []).length} 个槽位</span><span class="build-source">来源：${esc(current.source_locator || current.source || '未标注')}</span></div>` : '';
  const expressions = current ? buildExpressionHtml(current, pos) : '';
  $('build-slots').innerHTML = `<div class="build-slot" data-pos="${pos}" id="slot-${pos}">
    <div class="card-head" style="margin-bottom:8px"><h4><span class="slot-drag" title="段落步骤">⠿</span>${BUILD_POS[pos]}</h4><span class="badge info">${group.length} 种候选</span></div>
    <p class="muted small" style="margin:0 0 4px">${meta}</p><p class="muted small" style="margin:0 0 8px">${guide}</p>${detail}
    <textarea class="build-fill" data-pos="${pos}" rows="12" placeholder="点击左侧候选句填入，或直接改写">${esc(buildState.slots[pos] || '')}</textarea>
  </div>`;
  $('build-library').innerHTML = `<div class="build-library-head"><b>${BUILD_POS[pos]}组件</b><span class="muted small">${group.length} 种骨架</span></div>
    <details class="build-library build-choice-panel" open><summary><span><b>选择${BUILD_POS[pos]}骨架</b><small>点击填入 · 拖动排序</small></span><span class="badge info">${group.length} 种</span></summary><div class="tagrow" data-chipgroup="${pos}">${cands}</div></details>
    ${expressions}`;
  bindBuildChips();
  bindExpressionChoices();
  const ta = $('build-slots').querySelector('.build-fill');
  ta.oninput = () => {
    buildState.slots[pos] = ta.value;
    buildState.selected[pos] = '';
    if (buildState.variables.expression_by_pos) delete buildState.variables.expression_by_pos[pos];
    refreshBuildPreview();
  };
}
function renderBuild() {
  const blocks = buildBlocks();
  if (!blocks.length) { $('build-slots').innerHTML = '<div class="notice">句型库尚未就绪，请稍后重试。</div>'; return; }
  // 高亮当前步骤 + 只渲染该步骤（避免三段槽位堆叠）
  document.querySelectorAll('#build-steps .step-item').forEach(st => st.classList.toggle('active', st.dataset.step === buildState.currentStep));
  renderBuildStep(blocks);
  refreshBuildPreview();
  document.querySelectorAll('#build-steps .step-item').forEach(st => st.onclick = () => {
    buildState.currentStep = st.dataset.step;
    document.querySelectorAll('#build-steps .step-item').forEach(x => x.classList.toggle('active', x.dataset.step === buildState.currentStep));
    renderBuildStep(buildBlocks());
  });
}
function bindBuildChips() {
  document.querySelectorAll('.cand-chip').forEach(ch => {
    ch.onclick = () => {
      const pos = ch.dataset.pos;
      const block = findBuildBlock(ch.dataset.id);
      if (!block) return;
      buildState.slots[pos] = block.template;
      buildState.selected[pos] = block.id;
      if (buildState.variables.expression_by_pos) delete buildState.variables.expression_by_pos[pos];
      renderBuildStep(buildBlocks());
      refreshBuildPreview();
    };
    ch.addEventListener('dragstart', e => { e.dataTransfer.effectAllowed = 'move'; ch.classList.add('dragging'); });
    ch.addEventListener('dragend', () => ch.classList.remove('dragging'));
    ch.addEventListener('dragover', e => { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; });
    ch.addEventListener('drop', e => {
      e.preventDefault();
      const src = document.querySelector('.cand-chip.dragging');
      const group = ch.parentElement;
      if (!src || src === ch || src.dataset.pos !== ch.dataset.pos) return;
      const rect = ch.getBoundingClientRect();
      group.insertBefore(src, (e.clientX > rect.left + rect.width / 2) ? ch.nextSibling : ch);
      [...group.children].forEach((c, i) => c.dataset.idx = i);
    });
  });
}
function buildSlotsText() {
  const out = {};
  Object.keys(BUILD_POS).forEach(pos => { out[pos] = (buildState.slots[pos] || '').trim(); });
  return out;
}
function currentFormatProfile() {
  const variant = $('build-variant').value;
  return variant ? ((sentenceBank.format_profiles || {})[variant] || {prefix: '', suffix: '', note_zh: ''}) : {prefix: '', suffix: '', note_zh: '选择具体题型后显示应用文格式。'};
}
function buildVariables() {
  return {...buildState.variables, selected_block_ids: {...buildState.selected}, format_variant: $('build-variant').value};
}
function refreshBuildPreview() {
  const slots = buildSlotsText();
  const bodyText = ['opening', 'body', 'closing'].map(pos => slots[pos]).filter(Boolean).join('\n\n');
  const format = currentFormatProfile();
  const text = [format.prefix, bodyText, format.suffix].filter(Boolean).join('\n\n');
  $('build-preview').textContent = text || '（先选择并填充各段句型）';
  if ($('build-format')) $('build-format').textContent = format.note_zh || '';
  const wc = bodyText ? bodyText.split(/\s+/).filter(Boolean).length : 0;
  const checks = [];
  ['opening', 'body', 'closing'].forEach(pos => { if (!slots[pos]) checks.push({level: 'error', msg: BUILD_POS[pos] + '段为空'}); });
  if (text && text.includes('___')) checks.push({level: 'warning', msg: '仍存在未填充槽位 ___（含格式信息）'});
  if (slots.body && !/(Moreover|Furthermore|Besides|However|Therefore|In addition|What'?s more|Meanwhile|First|Second|For instance|Compared|At the individual level)/i.test(slots.body)) {
    checks.push({level: 'suggestion', msg: '主体段建议加入衔接/递进表达'});
  }
  $('build-check').innerHTML = `<div class="muted small">正文词数 ${wc}</div>` + (checks.length ? checks.map(c =>
    `<div class="notice" style="margin:6px 0;border-left-color:${c.level === 'error' ? 'var(--bad)' : c.level === 'warning' ? 'var(--warn)' : 'var(--accent)'}">${c.level === 'error' ? '错误' : c.level === 'warning' ? '提醒' : '建议'}：${esc(c.msg)}</div>`).join('')
    : '<div class="muted small">体检通过：无空槽、无未填充占位符。</div>');
}
function resetExclusiveSlots() { initBuildSlots(false); renderBuild(); }
async function saveBuildTemplate() {
  const name = $('build-name').value.trim();
  if (!name) { toast('请先填写模板名'); return; }
  // 正在编辑已有模板且名称被修改 → 明确区分「更新原模板」还是「另存为新模板」
  if (buildCurrentId && buildLoadedName && name !== buildLoadedName) {
    openModal('模板名已改变', `
      <p class="muted">当前正在编辑「${esc(buildLoadedName)}」，但模板名已改为「${esc(name)}」。</p>
      <p class="muted small">请选择保存方式，避免误覆盖：</p>
      <div class="toolbar" style="margin-top:10px">
        <button class="btn primary" id="bt-update">更新「${esc(buildLoadedName)}」</button>
        <button class="btn ghost" id="bt-saveas">另存为新模板「${esc(name)}」</button>
        <button class="btn ghost small" id="bt-cancel">取消</button>
      </div>`);
    $('bt-update').onclick = () => { closeModal(); doSaveBuildTemplate(buildCurrentId, name); };
    $('bt-saveas').onclick = () => { closeModal(); doSaveBuildTemplate(null, name); };
    $('bt-cancel').onclick = closeModal;
    return;
  }
  await doSaveBuildTemplate(buildCurrentId, name);
}

async function doSaveBuildTemplate(id, name) {
  const d = await post('/api/templates/custom', {
    id, name, section: $('build-section').value, variant: $('build-variant').value,
    slots: buildSlotsText(), variables: buildVariables(),
  });
  buildCurrentId = d.id;
  buildLoadedName = d.name;
  updateBuildSaveLabel();
  toast((id ? '已更新模板 ' : '已保存新模板 ') + d.name + (d.new_version ? '（生成新版本）' : ''));
  await loadBuildList();
  $('build-versions').value = d.id;
}

function updateBuildSaveLabel() {
  const btn = $('build-save');
  if (btn) btn.textContent = buildCurrentId ? ('更新「' + (buildLoadedName || '当前模板') + '」') : '保存为新模板';
}
async function loadBuildTemplate() {
  const id = $('build-versions').value;
  if (!id) { toast('请先选择一个模板'); return; }
  if (!sentenceBank) sentenceBank = await api('/api/sentence-bank');
  const t = await api('/api/templates/custom/' + encodeURIComponent(id));
  buildCurrentId = t.id;
  buildLoadedName = t.name || '';
  updateBuildSaveLabel();
  $('build-name').value = t.name || '';
  $('build-section').value = t.section || 'B';
  buildVariantOptions();
  $('build-variant').value = t.variant || '';
  const slots = t.slots || {};
  const variables = t.variables || {};
  buildState.slots = {opening: slots.opening || '', body: slots.body || '', closing: slots.closing || ''};
  buildState.selected = {opening: '', body: '', closing: '', ...(variables.selected_block_ids || {})};
  buildState.variables = cloneBuildVariables(variables);
  delete buildState.variables.selected_block_ids;
  buildState.contextKey = buildContextKey();
  buildState.currentStep = 'opening';
  renderBuild();
  if (t.versions && t.versions.length) toast('该模板有 ' + t.versions.length + ' 个历史版本，当前载入最新');
}
$('build-section').onchange = () => { cacheBuildDraft(); buildVariantOptions(); if (sentenceBank) { initBuildSlots(); renderBuild(); loadBuildList(); } };
$('build-variant').onchange = () => { if (sentenceBank) { cacheBuildDraft(); initBuildSlots(); renderBuild(); } };
$('build-reset').onclick = () => { if (sentenceBank) { resetExclusiveSlots(); } };
$('build-save').onclick = saveBuildTemplate;
$('build-restore').onclick = loadBuildTemplate;
$('build-new').onclick = () => { buildCurrentId = null; buildLoadedName = ''; $('build-name').value = ''; updateBuildSaveLabel(); if (sentenceBank) { initBuildSlots(false); renderBuild(); } };
$('build-copy').onclick = () => {
  const text = $('build-preview').textContent;
  if (!text || text.startsWith('（')) { toast('请先拼装出内容'); return; }
  navigator.clipboard.writeText(text).then(() => toast('已复制拼装结果')).catch(() => toast('复制失败，请手动选择复制'));
};
document.querySelectorAll('#k-tabs .side-nav-item').forEach(t => t.onclick = () => {
  document.querySelectorAll('#k-tabs .side-nav-item').forEach(x => x.classList.remove('active'));
  t.classList.add('active');
  document.querySelectorAll('.ktabpane').forEach(p => p.classList.add('hidden'));
  $('ktab-' + t.dataset.ktab).classList.remove('hidden');
  if (t.dataset.ktab === 'playbook') loadPlaybook().catch(e => toast(e.message));
});
// 模版库 → 模版构建 页面入口
document.querySelectorAll('[data-goto="builder"]').forEach(btn => btn.onclick = () => navigate('builder'));
$('build-back').onclick = () => navigate('knowledge');

// ---------- 模板逻辑库（来自「作文/」目录的模板素材整理） ----------
let playbook = null;
const PB_GROUPS = [
  { key: 'big', label: '大作文', desc: '图画 · 图表 · 三档骨架 · 七方案 · 六大方面 · 三段公式 · 描述' },
  { key: 'small', label: '小作文', desc: '三分归元法 · 称呼 · 首段 · 主体段 · 尾段 · 审题六问' },
  { key: 'theme', label: '主题词库', desc: '七类核心价值观英文名词短语' },
];
let pbState = { section: 'big', blockId: '', collapsed: {} };
async function loadPlaybook() {
  if (!playbook) {
    playbook = await api('/api/template-playbook');
    $('pb-source').textContent = (playbook.source && playbook.source.title) || '';
  }
  renderPlaybook();
}
function pbList(items, cls) {
  return `<ul class="${cls || ''}">${(items || []).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
}
function pbEnList(arr) {
  return `<ul class="en-list">${(arr || []).map(x => `<li><code>${esc(x)}</code></li>`).join('')}</ul>`;
}
// 第二段原因分析七方案 / 六大方面 / 三段公式 / 图表描述 / 文字作文（来自 1.27 大作文模板素材）
// 返回分区数组 [{id, label, html}]，由 renderPlaybook 统一渲染为可折叠区块。
function renderBig27(big) {
  const plans = (big.sentence_plans && big.sentence_plans.plans) || [];
  const aspects = (big.six_aspects && big.six_aspects.aspects) || [];
  const pf = big.paragraph_frame || {};
  const cd = big.chart_desc || {};
  const pd = big.picture_desc || {};
  const ed = big.essay_desc || {};
  const blocks = [];
  if (plans.length) {
    blocks.push({ id: 'pb-plans', label: '七方案', html: `
      <p class="muted small">${esc((big.sentence_plans && big.sentence_plans.note_zh) || '')}</p>
      ${plans.map(p => `<details class="guide-tip"><summary><b>${esc(p.name_zh)}</b></summary>
        ${p.formula_zh ? `<p class="muted small">公式：${esc(p.formula_zh)}</p>` : ''}
        ${p.pattern_en ? `<p class="muted small"><code>${esc(p.pattern_en)}</code></p>` : ''}
        ${(p.steps_zh || []).length ? `<p class="muted small">组装步骤</p>${pbList(p.steps_zh)}` : ''}
        ${(p.connectors_en || []).length ? `<p class="muted small">连接词组</p>${pbEnList(p.connectors_en)}` : ''}
        ${(p.candidates_en || []).length ? `<p class="muted small">待选句</p>${pbEnList(p.candidates_en)}` : ''}
        ${(p.variants_en || []).length ? `<p class="muted small">变体</p>${pbEnList(p.variants_en)}` : ''}
        ${(p.variants_zh || []).length ? `<p class="muted small">变体</p>${pbList(p.variants_zh)}` : ''}
        ${(p.substitutions_zh || []).length ? `<p class="muted small">可替换词</p>${pbList(p.substitutions_zh)}` : ''}
        ${(p.phrase_bank_zh || []).length ? `<p class="muted small">搭配库</p>${pbList(p.phrase_bank_zh)}` : ''}
        ${p.relation_zh ? `<p class="muted small">${esc(p.relation_zh)}</p>` : ''}
        ${p.example_en ? `<p class="muted small">例：<code>${esc(p.example_en)}</code></p>` : ''}
        ${p.note_zh ? `<p class="muted small">${esc(p.note_zh)}</p>` : ''}
      </details>`).join('')}` });
  }
  if (aspects.length) {
    blocks.push({ id: 'pb-aspects', label: '六大方面', html: `
      <p class="muted small">${esc((big.six_aspects && big.six_aspects.note_zh) || '')}</p>
      ${aspects.map(a => `<details class="guide-tip"><summary><b>${esc(a.name_zh)}</b> <span class="muted small">核心：${esc(a.core_zh || '')}</span></summary>
        <p class="muted small">目标</p>${pbList(a.goals_zh)}
        <p class="muted small">方式</p>${pbList(a.ways_zh)}
        <p class="muted small">主题词</p>${pbList(a.topics_zh)}
      </details>`).join('')}` });
  }
  blocks.push({ id: 'pb-formula', label: '三段公式', html: `
    <p class="muted small">${esc(pf.second_zh || '')}</p>
    <p class="muted small">过渡句待选</p>${pbEnList(pf.transition_candidates_en)}
    <p class="muted small">${esc(pf.third_zh || '')}</p>${pbList(pf.third_formulas_zh)}
    <p class="muted small">${esc(pf.chart_third_zh || '')}</p>${pbList(pf.chart_third_formulas_zh)}
    ${pf.third_note_zh ? `<p class="muted small">${esc(pf.third_note_zh)}</p>` : ''}` });
  blocks.push({ id: 'pb-chartdesc', label: '图表描述', html: `
    <p class="muted small">${esc(cd.overall_zh || '')}</p>
    ${(cd.scenes_zh || []).map(s => `<details class="guide-tip"><summary><b>${esc(s.name_zh)}</b> <span class="muted small">${esc(s.example_zh || '')}</span></summary>
      ${pbEnList(s.candidates_en)}${s.note_zh ? `<p class="muted small">${esc(s.note_zh)}</p>` : ''}</details>`).join('')}
    <p class="muted small">${esc(cd.detail_zh || '')}</p>${pbList(cd.detail_formulas_zh)}
    ${cd.detail_note_zh ? `<p class="muted small">${esc(cd.detail_note_zh)}</p>` : ''}
    <p class="muted small">数据动词/副词口径</p>${pbList(cd.data_lexicon_zh)}` });
  blocks.push({ id: 'pb-picturedesc', label: '图画描述', html: `
    <p class="muted small">${esc(pd.method_zh || '')}</p>
    <p class="muted small">${esc(pd.formula_zh || '')}</p>
    <p class="muted small">${esc(pd.dialogue_zh || '')}</p>${pbList(pd.caption_formulas_en)}
    <p class="muted small">${esc(pd.center_thought_zh || '')}</p>${pbList(pd.center_thought_formulas_en)}
    <p class="muted small">历年中心思想汇总</p>${pbList(pd.topics_zh)}` });
  blocks.push({ id: 'pb-essaydesc', label: '文字作文', html: `
    <p class="muted small">${esc(ed.rewrite_zh || '')}</p>${pbList(ed.rewrite_opinion_en)}${pbList(ed.attitude_en)}
    <p class="muted small">引出主题待选</p>${pbList(ed.intro_en)}
    ${ed.note_zh_2 ? `<p class="muted small">${esc(ed.note_zh_2)}</p>` : ''}` });
  if ((playbook.study_plan || []).length) {
    blocks.push({ id: 'pb-study', label: '练习节奏', html: pbList(playbook.study_plan) });
  }
  return blocks;
}
// 把三大分区（大作文 / 小作文 / 主题词库）统一成 [{id,label,html}]，供左栏导航 + 右栏单块渲染。
function pbBlocks(kind) {
  if (kind === 'big') {
    const big = playbook.big_essay || {};
    const pic = big.picture || {}, chart = big.chart || {}, sk = big.skeleton || {};
    const blocks = [
      { id: 'pb-picture', label: '图画作文', html: `
        ${pbList((pic.categories || []).map(c => `${c.name_zh}：${c.examples_zh}`))}
        <div class="section-title">影响对象与主旨口径</div>${pbList([...(pic.impact_zh || []), ...(pic.logic_zh || [])])}
        <div class="section-title">英文框架（开头 / 主体 / 结尾）</div>
        <div class="prose">${Object.entries(pic.framework_en || {}).map(([k, v]) =>
          `<p><b>${esc({opening: '开头', body: '主体', closing: '结尾'}[k] || k)}</b></p>${pbList(v)}`).join('')}</div>
        <div class="section-title">审题四步（主题词怎么定）</div>${pbList(pic.theme_steps_zh)}` },
      { id: 'pb-chart', label: '图表作文', html: `
        ${pbList((chart.types || []).map(t => `${t.name_zh}（${t.logic_zh}）：${t.examples_zh}`))}${pbList(chart.logic_zh || [])}
        <div class="section-title">图表英文框架</div>
        <div class="prose">${Object.entries(chart.framework_en || {}).map(([k, v]) =>
          `<p><b>${esc({opening: '开头', body: '主体', closing: '结尾'}[k] || k)}</b></p>${pbList(v)}`).join('')}</div>
        <div class="section-title">图表数据表述口径</div>${pbList(chart.data_wording_zh)}` },
      { id: 'pb-skeleton', label: '三档骨架', html: `
        ${(sk.levels || []).map(l => `<div class="card" style="box-shadow:none;margin-bottom:10px"><div class="card-head"><h4>${esc(l.name_zh)}</h4></div>
          <p class="muted small">${esc(l.desc_zh || '')}</p>
          ${l.opening_en ? `<p class="muted small">开头：${esc(l.opening_en)}</p>` : ''}
          ${l.body_en ? `<p class="muted small">主体：${esc(l.body_en)}</p>` : ''}
          ${l.closing_en ? `<p class="muted small">结尾：${esc(l.closing_en)}</p>` : ''}
          ${(l.steps_en || []).length ? pbList(l.steps_en) : ''}</div>`).join('')}
        <div class="section-title">槽位说明（骨架里的 ______ 该填什么）</div>${pbList((sk.slots_zh || []).map(s => `${s.key}：${s.desc_zh}`))}` },
    ];
    blocks.push(...renderBig27(big));
    return blocks;
  }
  if (kind === 'small') {
    const s = playbook.small_essay || {};
    return [
      { id: 'pb-3parts', label: '三分归元法', html: pbList(s.logic_zh) },
      { id: 'pb-salutation', label: '称呼', html: pbList((s.salutation || []).map(x => `${x.case_zh} → ${x.en}`)) },
      { id: 'pb-opening', label: '首段', html: `${pbList(s.opening && s.opening.minor_purpose_en || [])}${pbList(s.opening && s.opening.main_purpose_en || [])}${pbList(s.opening && s.opening.active_vs_passive_zh || [])}${pbList(s.opening && s.opening.self_intro_en || [])}` },
      { id: 'pb-body', label: '主体段', html: `${pbList(s.body && s.body.transition_en || [])}${pbList((s.body && s.body.triad_zh || []).map(t => `${t.name_zh}：${t.en}`))}${pbList(s.body && s.body.detail_sentences_en || [])}` },
      { id: 'pb-ending', label: '尾段', html: pbList((s.ending || []).map(e => `${e.case_zh} → ${e.en}`)) },
      { id: 'pb-6q', label: '审题六问', html: pbList(s.review_questions_zh) },
    ];
  }
  const tw = playbook.theme_words || {};
  const overview = { id: 'pb-tw-overview', label: '主题词库总览', html: `
    <div class="section-title">${esc(tw.name_zh || '主题词库')}</div>
    <p class="muted small">${esc(tw.note_zh || '')}</p>
    <p class="muted small">槽位顺序：${esc((tw.slots_zh || []).join(' → '))}</p>` };
  const values = (tw.values || []).map((v, i) => ({ id: 'pb-tw-' + i, label: v.name_zh, html: `
    <div class="section-title">${esc(v.name_zh)} <span class="muted small">${esc(v.name_en || '')} · ${(v.phrases || []).length} 条</span></div>
    <p class="muted small">${esc(v.note_zh || '')}</p>
    ${(v.phrases || []).map(p => `<div class="err"><div class="span" style="background:var(--primary-soft);color:var(--primary)">${esc(p.en)}</div>
      <div class="reason">${esc(p.zh)}</div></div>`).join('')}` }));
  return [overview, ...values];
}
function pbRenderNav() {
  const nav = $('pb-nav');
  nav.innerHTML = PB_GROUPS.map(g => {
    const blocks = pbBlocks(g.key);
    const active = pbState.section === g.key;
    const collapsed = pbState.collapsed[g.key];
    return `<div class="sp-cat-group">
      <button class="sp-cat-h${active ? ' on' : ''}" data-pbsection="${g.key}" aria-expanded="${collapsed ? 'false' : 'true'}"><span class="tri">${collapsed ? '▸' : '▾'}</span>${esc(g.label)} <span class="cnt">${blocks.length}</span></button>
      <div class="sp-cat-list${collapsed ? ' hidden' : ''}" data-pblist="${g.key}">
        ${blocks.map(b => `<button class="sp-cat sub${active && pbState.blockId === b.id ? ' active' : ''}" data-pbsection="${g.key}" data-pbblock="${esc(b.id)}">${esc(b.label)}</button>`).join('')}
      </div>
    </div>`;
  }).join('');
  nav.querySelectorAll('.sp-cat-h').forEach(h => h.onclick = () => {
    const g = h.dataset.pbsection;
    pbState.collapsed[g] = !pbState.collapsed[g];
    if (!pbState.collapsed[g]) { pbState.section = g; pbState.blockId = ''; }
    pbRenderNav(); pbRenderContent();
  });
  nav.querySelectorAll('.sp-cat.sub').forEach(b => b.onclick = () => {
    pbState.section = b.dataset.pbsection;
    pbState.blockId = b.dataset.pbblock;
    pbRenderNav(); pbRenderContent();
  });
}
function pbRenderContent() {
  const group = PB_GROUPS.find(g => g.key === pbState.section) || PB_GROUPS[0];
  const blocks = pbBlocks(group.key);
  const block = blocks.find(b => b.id === pbState.blockId) || blocks[0];
  $('pb-title').textContent = group.label + (block ? ' · ' + block.label : '');
  $('pb-desc').textContent = group.desc;
  $('pb-count').textContent = blocks.length + ' 个分区';
  $('pb-content').innerHTML = block
    ? block.html + (group.key !== 'theme' && (playbook.usage_zh || []).length ? `<div class="notice">${esc((playbook.usage_zh || []).join('　'))}</div>` : '')
    : '<p class="muted">暂无内容。</p>';
}
function renderPlaybook() {
  if (!playbook) { $('pb-content').innerHTML = '<p class="muted">加载中…</p>'; return; }
  pbRenderNav();
  pbRenderContent();
}
$('pb-float').onclick = () => {
  if (!playbook) return;
  const group = PB_GROUPS.find(g => g.key === pbState.section) || PB_GROUPS[0];
  const blocks = pbBlocks(group.key);
  const block = blocks.find(b => b.id === pbState.blockId) || blocks[0];
  if (!block) return;
  openModal(group.label + ' · ' + block.label, block.html + `<div class="notice" style="margin-top:12px">${esc((playbook.usage_zh || []).join('　'))}</div>`);
};

// ---------- 设置 ----------
async function loadSettings() {
  const d = await api('/api/settings');
  $('set-base').value = d.settings.api_base || '';
  $('set-key').value = '';
  $('set-key').placeholder = d.settings.api_key ? '已保存：' + d.settings.api_key + '（留空不修改）' : '输入 API Key';
  $('set-model').value = d.settings.model || '';
  $('set-configured').textContent = d.settings.configured ? '模型已就绪' : '未配置（本地规则）';
  loadEngineBadge();
}
$('preset-deepseek').onclick = () => {
  $('set-base').value = 'https://api.deepseek.com';
  $('set-model').value = 'deepseek-chat';
  $('set-status').textContent = '已填入 DeepSeek 预设，填写 Key 后保存即可。';
};
$('preset-generic').onclick = () => {
  $('set-base').value = '';
  $('set-model').value = '';
  $('set-status').textContent = '已清空，按你的兼容服务填写。';
};
$('set-save').onclick = async () => {
  const body = {api_base: $('set-base').value.trim(), model: $('set-model').value.trim()};
  if ($('set-key').value.trim()) body.api_key = $('set-key').value.trim();
  await post('/api/settings', body);
  $('set-status').textContent = '已保存（仅本机）';
  loadSettings();
};

$('archive-export').onclick = async () => {
  try {
    const d = await api('/api/export');
    const blob = new Blob([JSON.stringify(d, null, 2)], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = '考研写作工具-存档-' + new Date().toISOString().slice(0,10) + '.json';
    a.click();
    URL.revokeObjectURL(a.href);
    $('archive-status').textContent = '已导出（API Key 已脱敏）';
  } catch (e) { $('archive-status').textContent = '导出失败：' + e.message; }
};
$('archive-file').onchange = async (ev) => {
  const file = ev.target.files[0];
  if (!file) return;
  $('archive-status').textContent = '正在导入…';
  try {
    const data = JSON.parse(await file.text());
    const d = await post('/api/import', {data});
    $('archive-status').textContent = '导入完成：' + JSON.stringify(d.imported);
    loadSettings();
  } catch (e) { $('archive-status').textContent = '导入失败：' + e.message; }
  ev.target.value = '';
};

// ---------- 主题管理器（ThemeManager）：深浅 + 字号 + 四季主题（auto/manual，持久化） ----------
const SEASONS = {
  spring: {zh: '春 · 花间清晨', desc: '清新轻盈，嫩绿与柔粉'},
  summer: {zh: '夏 · 海岸日光', desc: '明亮清爽，海蓝与青绿'},
  autumn: {zh: '秋 · 暖金书页', desc: '沉静温暖，琥珀与米色'},
  winter: {zh: '冬 · 雪境静谧', desc: '纯净安静，冰蓝与银灰'},
};
function currentSeasonByDate(d = new Date()) {
  const m = d.getMonth() + 1; // 1—12
  if (m >= 3 && m <= 5) return 'spring';
  if (m >= 6 && m <= 8) return 'summer';
  if (m >= 9 && m <= 11) return 'autumn';
  return 'winter'; // 12 / 1 / 2
}
const ThemeManager = {
  mode: () => localStorage.getItem('wb_season_mode') || 'auto',
  manual: () => localStorage.getItem('wb_season'),
  resolved() {
    const q = new URLSearchParams(location.search).get('season'); // 会话级预览 ?season=spring
    if (q && SEASONS[q]) return q;
    return (this.mode() === 'manual' && this.manual()) ? this.manual() : currentSeasonByDate();
  },
  apply() {
    const root = document.documentElement;
    let theme = localStorage.getItem('wb_theme');
    if (!theme) theme = (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
    root.dataset.theme = theme;
    const font = localStorage.getItem('wb_font') || 'medium';
    root.dataset.font = font;
    root.dataset.season = this.resolved();
    document.querySelectorAll('[data-font]').forEach(b => b.classList.toggle('active', b.dataset.font === font));
    $('theme-toggle').textContent = theme === 'dark' ? '☀️' : '🌙';
    this.refreshPicker();
    this.renderAmbience();
  },
  renderAmbience() {
    const amb = document.querySelector('.ambience');
    if (!amb) return;
    amb.querySelectorAll('.amb-p').forEach(el => el.remove());
    const season = this.resolved();
    const cls = {spring: 'amb-spring', summer: 'amb-summer', autumn: 'amb-autumn', winter: 'amb-winter'}[season];
    if (!cls) return;
    const n = season === 'summer' ? 9 : 10;
    const frag = document.createDocumentFragment();
    for (let i = 0; i < n; i++) {
      const p = document.createElement('i');
      p.className = 'amb-p ' + cls;
      const size = 6 + Math.random() * 8;
      p.style.width = p.style.height = size + 'px';
      p.style.left = (Math.random() * 100) + '%';
      p.style.animationDelay = (-Math.random() * 14) + 's';
      if (season === 'summer') {
        p.style.top = (Math.random() * 92) + '%';
        p.style.animationDuration = (4 + Math.random() * 5) + 's';
      } else {
        p.style.setProperty('--sway', (Math.random() * 120 - 60) + 'px');
        p.style.animationDuration = (9 + Math.random() * 7) + 's';
      }
      frag.appendChild(p);
    }
    amb.appendChild(frag);
  },
  setMode(mode) { localStorage.setItem('wb_season_mode', mode); this.apply(); this.renderConsole(); this.renderWeather(); },
  setSeason(season) { localStorage.setItem('wb_season_mode', 'manual'); localStorage.setItem('wb_season', season); this.apply(); this.renderConsole(); this.renderWeather(); },
  refreshPicker() {
    const active = this.mode() === 'manual' ? (this.manual() || 'auto') : 'auto';
    document.querySelectorAll('#season-picker .season-dot').forEach(b => b.classList.toggle('active', b.dataset.season === active));
    const badge = $('season-mode-badge');
    if (badge) badge.textContent = this.mode() === 'manual' ? ('手动 · ' + (SEASONS[this.manual()] || {}).zh) : ('自动 · ' + SEASONS[this.resolved()].zh);
  },
  renderConsole() {
    const el = $('season-console'); if (!el) return;
    const dots = {auto: '#8a8f98,#c3c7cf', spring: '#79bd7f,#d98aa0', summer: '#3fb6cf,#1fa89a', autumn: '#d99a4e,#b0592a', winter: '#7a9cc9,#4a6fa5'};
    const opts = [{key: 'auto', zh: '自动跟随', desc: '按北半球日历季节自动切换'}, ...Object.entries(SEASONS).map(([k, v]) => ({key: k, zh: v.zh, desc: v.desc}))];
    const cur = this.resolved();
    const activeKey = this.mode() === 'manual' ? (this.manual() || 'auto') : 'auto';
    el.innerHTML = `<div class="quick-grid">` + opts.map(o => {
      const [c1, c2] = dots[o.key].split(',');
      const autoMark = (o.key === cur && this.mode() === 'auto' && o.key !== 'auto') ? ' · 当前' : '';
      return `<button class="quick-card season-opt" data-season="${o.key}" style="${o.key === activeKey ? 'border-color:var(--primary);box-shadow:0 0 0 3px var(--ring)' : ''}">
        <span class="g-icon" style="background:radial-gradient(circle at 35% 30%, ${c1}, ${c2})"></span>
        <span><b>${esc(o.zh)}${autoMark}</b><span>${esc(o.desc)}</span></span></button>`;
    }).join('') + `</div>`;
    el.querySelectorAll('.season-opt').forEach(b => b.onclick = () => { if (b.dataset.season === 'auto') this.setMode('auto'); else this.setSeason(b.dataset.season); });
  },
  renderWeather() {
    const el = $('hero-weather'); if (!el) return;
    const cur = this.resolved();
    const icons = {spring: '🌸', summer: '☀️', autumn: '🍂', winter: '❄️'};
    const words = {spring: '适合轻盈起步', summer: '保持专注节奏', autumn: '沉下心慢慢写', winter: '安静写一篇'};
    el.innerHTML = `<span class="sw">${icons[cur]}</span>今日 · ${esc(SEASONS[cur].zh)} · ${esc(words[cur])}（${this.mode() === 'auto' ? '自动' : '手动'}）`;
  },
};
document.querySelectorAll('#season-picker .season-dot').forEach(b => b.onclick = () => { if (b.dataset.season === 'auto') ThemeManager.setMode('auto'); else ThemeManager.setSeason(b.dataset.season); });
$('theme-toggle').onclick = () => {
  const root = document.documentElement;
  const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
  root.dataset.theme = next; localStorage.setItem('wb_theme', next);
  $('theme-toggle').textContent = next === 'dark' ? '☀️' : '🌙';
};
document.querySelectorAll('[data-font]').forEach(b => b.onclick = () => {
  document.documentElement.dataset.font = b.dataset.font; localStorage.setItem('wb_font', b.dataset.font);
  document.querySelectorAll('[data-font]').forEach(x => x.classList.toggle('active', x === b));
});

// ---------- 今日进度追踪（localStorage，供首页「今日训练目标」） ----------
function todayStamp() { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
function bumpToday(key) {
  const s = todayStamp();
  let d = {};
  try { d = JSON.parse(localStorage.getItem('wb_today') || '{}'); } catch (e) {}
  if (d.date !== s) d = {date: s, corrections: 0, drills: 0};
  d[key] = (d[key] || 0) + 1;
  localStorage.setItem('wb_today', JSON.stringify(d));
}
function todayCount(key) {
  const s = todayStamp();
  let d = {};
  try { d = JSON.parse(localStorage.getItem('wb_today') || '{}'); } catch (e) {}
  return d.date === s ? (d[key] || 0) : 0;
}

// ---------- 左右分屏与草稿自动保存（阶段2） ----------
function initSplit(id) {
  const el = document.getElementById(id); if (!el) return;
  const handle = el.querySelector('.split-handle'); if (!handle) return;
  let dragging = false;
  handle.addEventListener('mousedown', e => { dragging = true; handle.classList.add('dragging'); e.preventDefault(); });
  window.addEventListener('mousemove', e => {
    if (!dragging) return;
    const rect = el.getBoundingClientRect();
    let pct = ((e.clientX - rect.left) / rect.width) * 100;
    pct = Math.max(20, Math.min(65, pct));
    el.style.setProperty('--split-left', pct + '%');
  });
  window.addEventListener('mouseup', () => { dragging = false; handle.classList.remove('dragging'); });
  handle.addEventListener('touchstart', e => { dragging = true; }, {passive: false});
  handle.addEventListener('touchmove', e => {
    if (!dragging) return;
    const rect = el.getBoundingClientRect();
    let pct = ((e.touches[0].clientX - rect.left) / rect.width) * 100;
    pct = Math.max(20, Math.min(65, pct));
    el.style.setProperty('--split-left', pct + '%');
  }, {passive: false});
  handle.addEventListener('touchend', () => { dragging = false; });
}
function locateEvidence(evidenceId, containerId) {
  const box = document.getElementById(containerId || 'c-annotated');
  if (!box || !evidenceId) return false;
  let target = null;
  try { target = box.querySelector('[data-eid="' + CSS.escape(evidenceId) + '"]'); } catch (e) { target = null; }
  if (!target) {
    for (const m of box.querySelectorAll('mark')) { if (m.textContent && m.textContent.includes(evidenceId)) { target = m; break; } }
  }
  if (!target) target = box;
  target.scrollIntoView({behavior: 'smooth', block: 'center'});
  target.style.outline = '2px solid var(--primary)';
  target.classList.add('motion-spot');
  setTimeout(() => { target.style.outline = ''; target.classList.remove('motion-spot'); }, 1600);
  return true;
}
function locateSpan(span) {
  return locateEvidence(span, 'c-annotated');
}
let cEssayDraftTimer = null;
function cEssaySaveState() {
  const essay = $('c-essay').value.trim();
  const wc = essay ? essay.split(/\s+/).filter(Boolean).length : 0;
  const wcEl = $('c-wordcount'); if (wcEl) wcEl.textContent = wc ? wc + ' 词' : '';
  clearTimeout(cEssayDraftTimer);
  cEssayDraftTimer = setTimeout(() => {
    localStorage.setItem('wb_draft_essay', essay);
    $('c-status').textContent = '草稿已自动保存';
  }, 650);
}
function cEssayRestore() {
  const draft = localStorage.getItem('wb_draft_essay');
  if (draft) { $('c-essay').value = draft; cEssaySaveState(); }
}

// ---------- 滚动显现（Apple 式克制动效：进入视口轻量渐入） ----------
function initScrollReveal() {
  const targets = document.querySelectorAll('.card, .stat, .guide-hub-card, .hero-card, .guide-hero, .goal-card, .wb-pane, .season-picker');
  if (!('IntersectionObserver' in window)) return; // 不支持则保持可见，不隐藏任何内容
  const io = new IntersectionObserver((entries) => {
    entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { threshold: 0.08, rootMargin: '0px 0px -6% 0px' });
  targets.forEach(el => { el.classList.add('reveal'); io.observe(el); });
}

// ---------- 初始化 ----------
ThemeManager.apply();
(function initYears() {
  const sel = $('q-year');
  for (let y = 2026; y >= 2005; y--) sel.insertAdjacentHTML('beforeend', `<option value="${y}">${y} 年</option>`);
})();
$('q-search-btn').onclick = loadQuestions;
$('q-section').onchange = loadQuestions;
$('q-year').onchange = loadQuestions;
initSplit('correction-split');
initSplit('build-split');
$('c-essay').oninput = cEssaySaveState;
cEssayRestore();
$('cmp-mode-full').onclick = () => setCompareMode('full');
$('cmp-mode-para').onclick = () => setCompareMode('para');
$('cmp-mode-deconstruct').onclick = () => setCompareMode('deconstruct');
// 侧栏折叠
function applySidebarCollapsed(collapsed) {
  document.body.classList.toggle('sidebar-collapsed', collapsed);
  const expand = $('sidebar-expand');
  if (expand) expand.classList.toggle('hidden', !collapsed);
}
$('sidebar-toggle').onclick = () => {
  const collapsed = !document.body.classList.contains('sidebar-collapsed');
  applySidebarCollapsed(collapsed);
  localStorage.setItem('wb_sidebar_collapsed', collapsed ? '1' : '0');
};
$('sidebar-expand').onclick = () => {
  applySidebarCollapsed(false);
  localStorage.setItem('wb_sidebar_collapsed', '0');
};
applySidebarCollapsed(localStorage.getItem('wb_sidebar_collapsed') === '1');
renderGuideHub();
loadMeta().catch(e => console.error(e));
initScrollReveal();
loadEngineBadge().catch(e => console.error(e));
loadDashboard().catch(e => console.error(e));
