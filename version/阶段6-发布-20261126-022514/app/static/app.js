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
    let from = 0;
    while (true) {
      const idx = src.indexOf(span, from);
      if (idx < 0) break;
      for (let k = idx; k < idx + span.length; k++) if (!marks[k]) marks[k] = r.cls;
      from = idx + span.length;
    }
  }
  let out = '', buf = '', cur = null;
  for (let i = 0; i < src.length; i++) {
    const c = marks[i] || null;
    if (c !== cur) {
      if (buf) out += cur ? `<mark class="${cur}">${esc(buf)}</mark>` : esc(buf);
      buf = ''; cur = c;
    }
    buf += src[i];
  }
  if (buf) out += cur ? `<mark class="${cur}">${esc(buf)}</mark>` : esc(buf);
  return out;
}

const TITLES = {
  overview: ['总览', '一切从真题开始，所有记录留在本地'],
  guide: ['使用指引', '每个功能一页讲清 · 首次使用建议先读'],
  questions: ['真题题库', '2005—2024 · 大小作文各 20 题 · 每题 2 篇可溯源范文'],
  correction: ['作文批改', '合规校验 → 多维批改 → 档次与升档路径'],
  compare: ['范文对比', '评分原文与证据优先，左右并排标注好坏'],
  weakness: ['弱项归纳', '从历史批改中定位高频错误'],
  practice: ['写作练习', '模板句补全 · 100 个主题随机练习'],
  knowledge: ['模版库', '常见高级表达 · 模版构建 · 表达自测'],
  settings: ['设置', '接入 DeepSeek 或兼容 OpenAI 的模型 API'],
};
Object.keys(TITLES).filter(k => k !== 'guide').forEach(k => { TITLES['guide-' + k] = ['使用指引 · ' + TITLES[k][0], '分步操作说明与注意边界']; });

function navigate(page) {
  document.querySelectorAll('.page').forEach(p => p.classList.add('hidden'));
  const target = $('page-' + page);
  if (!target) return;
  target.classList.remove('hidden');
  document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
  const navKey = page.startsWith('guide-') ? 'guide' : page;
  const navBtn = document.querySelector(`.nav-item[data-page="${navKey}"]`);
  if (navBtn) navBtn.classList.add('active');
  const t = TITLES[page] || [page, ''];
  $('page-title').textContent = t[0];
  $('page-sub').textContent = t[1];
  window.scrollTo({top: 0, behavior: 'smooth'});
  if (page === 'guide') renderGuideHub();
  if (page.startsWith('guide-')) renderGuide(page.slice(6));
  if (page === 'overview') loadDashboard();
  if (page === 'questions') { loadQuestions(); loadTrends(); }
  if (page === 'correction') loadQuestionOptions();
  if (page === 'compare') loadSubmissionOptions();
  if (page === 'weakness') { loadWeakness(); loadErrorBook(); loadDrill(); }
  if (page === 'practice') { loadTemplate(); loadRandomTopic(); }
  if (page === 'knowledge') loadKnowledge();
  if (page === 'settings') loadSettings();
}

document.querySelectorAll('.nav-item').forEach(btn => btn.addEventListener('click', () => navigate(btn.dataset.page)));
$('hero-guide').onclick = () => navigate('guide');
$('hero-questions').onclick = () => navigate('questions');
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
    icon: '◈', title: '总览', tagline: '看清项目全貌与数据规模',
    lead: '总览页展示题库、范文、主题与本地记录的实时数量，并提供所有功能的分步指引入口。',
    steps: [
      {t: '看统计卡片', d: '确认真题 40 题、范文 80 篇、主题 100 个等资产已加载；数字来自本地数据库。'},
      {t: '点功能导航', d: '下方八个卡片分别对应一个独立指引页，点开后按步骤操作即可。'},
      {t: '检查模型状态', d: '右上角显示「模型已就绪」或「本地规则」。未配置时仍可使用全部功能，只是分析较简单。'},
      {t: '注意数据边界', d: '所有提交原文只写入本机 SQLite；范文来源页未标官方档次，只能作对照参考。'},
    ],
    tips: ['第一次使用按顺序读：真题题库 → 作文批改 → 范文对比 → 模版库。', '顶栏标题下方的副标题会随页面变化，可随时确认所在模块。'],
    cta: {label: '进入真题题库', page: 'questions'},
  },
  questions: {
    icon: '▤', title: '真题题库', tagline: '选题、审题、看范文与命题规律',
    lead: '题库覆盖 2005—2024 年英语一大/小作文共 40 题，每题 2 篇有来源链接的公开范文；命题规律整合在本页第二个标签。',
    steps: [
      {t: '筛选并选题', d: '用节次、年份、关键词筛选；点左侧题目，右侧显示核心信息、必写要点、偏题陷阱与 Directions 原文。'},
      {t: '查看公开范文', d: '在「公开范文」列表中点「查看并对比」，弹出窗口显示全文、来源链接与「来源未标档次」说明。'},
      {t: '在弹窗里对比自己的作文', d: '切到「与我的作文对比」：选择该题的一次批改记录，先看评分档次原文与证据句，再并排查看——你的问题标红/标黄，范文亮点框选标绿。'},
      {t: '把题目带去批改', d: '点「用这道题批改我的作文」自动跳转到作文批改页并填入 Directions 与题型。'},
      {t: '看命题规律', d: '切到「命题规律」标签，查看二十年主题聚类、逐年主题表与既往对话中的趋势记录；2025 仅作趋势参考。'},
    ],
    tips: ['未批改过该题时，对比弹窗会提示先去提交作文。', '范文全文只在弹窗中只读展示，不作为可背诵答案。'],
    cta: {label: '开始选题', page: 'questions'},
  },
  correction: {
    icon: '✎', title: '作文批改', tagline: '三阶段严格串行，分数可回溯',
    lead: '提交题目与作文后，依次执行 STAGE A 合规校验、STAGE B 多维批改、STAGE C 档次判定；A 不合规立即停止。',
    steps: [
      {t: '选择或粘贴题目', d: '可先在真题题库选题自动填入，也可直接粘贴 Directions 原文并选择题型。'},
      {t: '粘贴作文并补充信息', d: '填写作文全文；可选填大作文用时与纠结环节，供模考决策与弱项归纳使用。'},
      {t: '运行批改', d: '点「开始三阶段批改」。配置模型时三阶段分别调用，需等待；未配置时使用本地规则引擎。'},
      {t: '读结果顺序', d: '先看 A 的词数/相关性/照搬片段，再看 B 按段落分组的错误与建议，最后看 C 的 rubric 原文、证据句、档次与升档路径。'},
      {t: '进入对比', d: '点结果末尾的「在弹窗中对比范文」或「去和范文对比」，把问题句与范文亮点并排核对。'},
    ],
    tips: ['C 阶段只能引用 B 阶段的错误 ID，校验器会拦截越权新错误。', '作文原文与批改结果都保存在本地，可在弱项归纳与错题本中复用。'],
    cta: {label: '提交一篇作文', page: 'correction'},
  },
  compare: {
    icon: '◫', title: '范文对比', tagline: '独立对比页，也集成在真题弹窗中',
    lead: '对比页按「评分依据 → 我的作文 → 公开范文」顺序展示：先引用档次原文与证据句，再左右并排标注。',
    steps: [
      {t: '选择记录与范文', d: '左侧选一次批改记录，右侧自动列出该题关联的公开范文；点「生成对比」。'},
      {t: '核对评分依据', d: '先读 rubric 原文与证据句，确认分数能回溯到原文与评分标准。'},
      {t: '看标注', d: '左栏：错误标红、建议标黄；右栏：范文中的高分句式与地道搭配框选标绿。'},
      {t: '回到题目', d: '也可在真题题库的题目详情弹窗里完成同样对比，无需离开题目页。'},
    ],
    tips: ['没有批改记录时先去作文批改页提交一篇。', '标注是按项目规则与模型反馈生成的阅读辅助，不等于官方阅卷意见。'],
    cta: {label: '打开对比页', page: 'compare'},
  },
  weakness: {
    icon: '◉', title: '弱项归纳', tagline: '从历史批改中找高频问题',
    lead: '弱项归纳读取所有已保存的 STAGE_B 错误，统计错误类型频次，并给出中文归纳与下周计划。',
    steps: [
      {t: '先积累记录', d: '至少批改 1—2 篇作文后，本页才有频次数据。'},
      {t: '读频次条形图', d: '左侧按出现次数排序，点击条目标题可定位错误类型名称。'},
      {t: '读归纳建议', d: '右侧显示高频弱项与下周计划；配置模型时为实时归纳，否则为本地规则摘要。'},
      {t: '看错题本', d: '本页下方「错题本定位」列出你被批改暴露的每条错误句、所在完整句与推荐改法。'},
    ],
    tips: ['频次来自真实批改记录，清空数据后需重新积累。', '模型归纳只基于错误统计，不重新评价作文质量。'],
    cta: {label: '查看弱项', page: 'weakness'},
  },
  practice: {
    icon: '◇', title: '写作练习', tagline: '模板补全与主题随机练习',
    lead: '两个练习：①给句式与话题，你补全一个完整句子并得到点评；②随机抽取 A/B 节主题写作，提交后查看内容切入角度与历史输入。',
    steps: [
      {t: '模板句补全', d: '点「换一句」抽取句式，阅读功能与话题提示，把 ___ 替换为你的内容后提交点评。'},
      {t: '主题随机练习', d: '选择 A 节或 B 节，点「换一个」抽题；直接写你的版本，提交后查看该主题内容建议。'},
      {t: '回看历史', d: '同一主题再次抽到时，提交后下方会列出你过往的输入，方便对比改进。'},
      {t: '理解不打分', d: '主题练习不批改打分，只给切入角度；避免把它当作模拟考评分。'},
    ],
    tips: ['模板句示例仅供理解结构，不要整句照抄。', '所有练习输入都会写入本地 content_store 留痕。'],
    cta: {label: '去练习', page: 'practice'},
  },
  knowledge: {
    icon: '❖', title: '模版库', tagline: '常见高级表达 · 模版构建 · 表达自测',
    lead: '三个子功能：① 常见高级表达按标签查看并可用模型新增标签；② 模版构建把大小作文按「开头/主体/结尾」点选拼装成骨架；③ 表达自测按最高档行文抽取关键描述练一句。',
    steps: [
      {t: '常见高级表达', d: '每个标签一张卡片，点开弹窗查看 3—6 条 T4 级表达与搭配说明；可「背诵卡」隐藏英文回忆，也可输入新标签让模型整理并新建。'},
      {t: '模版构建', d: '选择小作文或大作文，逐块点选开头/主体/结尾的句型骨架，把 ___ 槽位填成你的话题内容，拼成一篇完整骨架并可复制。'},
      {t: '表达自测', d: '系统按最高档行文从二十年真题抽取开头/主体/结尾关键描述，你写出一句英文提交，模型反馈并自动留痕。'},
    ],
    tips: ['新增标签来自模型整理，来源标注为 llm_generated，使用前请核对搭配。', '模版构建产出的是可改写骨架，不是整段背诵答案。'],
    cta: {label: '打开模版库', page: 'knowledge'},
  },
  settings: {
    icon: '⚙', title: '设置', tagline: '可选接入你自己的模型 API',
    lead: '填写 OpenAI 兼容的 Base URL、Key 与模型名，即可启用实时批改、归纳、标签生成与翻译自测；留空则使用本地规则引擎。',
    steps: [
      {t: '填入预设或自定义', d: '用 DeepSeek 预设自动填 Base 与 Model；其他服务按兼容格式填写。'},
      {t: '填写并保存 Key', d: 'Key 输入框留空表示不修改已保存的密钥；保存后右上角显示「模型已就绪」。'},
      {t: '确认脱敏', d: '前端只显示密钥尾号；写入 content_store 的留痕会把 api_key 替换为 ***redacted***。'},
      {t: '离线可用', d: '不配置 API 也能使用题库、规则批改、练习与错题本；只是分析较简单。'},
    ],
    tips: ['密钥只保存在本机 SQLite，项目不会上传数据。', '模型返回若违反项目不变量，系统会自动回退本地规则引擎。'],
    cta: {label: '前往设置', page: 'settings'},
  },
};
const GUIDE_KEYS = Object.keys(GUIDES);

function renderGuideHub() {
  $('guide-hub').innerHTML = GUIDE_KEYS.map((k, i) => {
    const g = GUIDES[k], c = GCOLORS[i % GCOLORS.length];
    return `<div class="guide-hub-card" data-guide="${k}"><div class="g-icon" style="background:${c[1]};color:${c[0]}">${g.icon}</div>
      <h3>${esc(g.title)}</h3><p>${esc(g.tagline)}</p></div>`;
  }).join('');
  document.querySelectorAll('#guide-hub .guide-hub-card').forEach(el => el.onclick = () => navigate('guide-' + el.dataset.guide));
}
function renderGuide(key) {
  const g = GUIDES[key];
  if (!g) return;
  const sec = $('page-guide-' + key);
  const i = GUIDE_KEYS.indexOf(key), c = GCOLORS[i % GCOLORS.length];
  sec.querySelector('[data-guide-hero]').innerHTML = `<span class="hero-kicker">FUNCTION GUIDE ${String(i + 1).padStart(2, '0')} / 08</span>
    <h2>${g.icon} ${esc(g.title)}</h2><p>${esc(g.lead)}</p>`;
  sec.querySelector('[data-guide-hero]').style.background = `linear-gradient(120deg, ${c[0]}, ${c[0]}cc 65%, ${c[0]}99)`;
  sec.querySelector('[data-guide-content]').innerHTML = `
    <div class="guide-steps">${g.steps.map((s, n) => `<div class="guide-step"><div class="num">${n + 1}</div>
      <div><h4>${esc(s.t)}</h4><p>${esc(s.d)}</p></div></div>`).join('')}</div>
    <div class="guide-side">
      <div class="guide-tip"><h4>边界与提醒</h4><ul>${g.tips.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>
      <div class="guide-cta"><p>按上面的步骤操作即可。需要现在就试一下吗？</p>
        <button class="btn soft" data-go="${g.cta.page}">${esc(g.cta.label)} →</button></div>
    </div>`;
  const prev = GUIDE_KEYS[i - 1], next = GUIDE_KEYS[i + 1];
  sec.querySelector('[data-guide-foot]').innerHTML = `
    ${prev ? `<button class="btn ghost" data-go="guide-${prev}">← 上一功能：${esc(GUIDES[prev].title)}</button>` : ''}
    <button class="btn ghost" data-go="guide">返回指引目录</button>
    ${next ? `<button class="btn primary" data-go="guide-${next}">下一功能：${esc(GUIDES[next].title)} →</button>` : ''}`;
  sec.querySelectorAll('[data-go]').forEach(b => b.onclick = () => navigate(b.dataset.go));
}

// ---------- 总览 ----------
async function loadMeta() {
  const d = await api('/api/meta');
  $('stats').innerHTML = [
    ['真题', d.questions, '2005—2024 每年 A/B 各一题'],
    ['公开范文', d.essays, '每题 2 篇 · 附来源链接'],
    ['练习主题', d.topics, 'A/B 节各 50 个'],
    ['模板句', d.templates, '含对话导入句式'],
    ['表达标签', d.expression_tags, '每标签 3—6 条 T4 级'],
    ['错题本来源', d.submissions, '已批改作文数'],
    ['上传存档', d.uploads, '所有提交原文留痕'],
  ].map(([k, v, s]) => `<div class="stat"><b>${v}</b><span>${k} · ${esc(s)}</span></div>`).join('');
  $('guide-cards').innerHTML = GUIDE_KEYS.map((k, i) => {
    const g = GUIDES[k], c = GCOLORS[i % GCOLORS.length];
    return `<button class="guide-mini" data-guide="${k}"><span class="g-icon" style="background:${c[1]};color:${c[0]}">${g.icon}</span><b>${esc(g.title)}</b></button>`;
  }).join('');
  document.querySelectorAll('#guide-cards .guide-mini').forEach(el => el.onclick = () => navigate('guide-' + el.dataset.guide));
}
async function loadEngineBadge() {
  try {
    const d = await api('/api/settings');
    $('engine-badge').innerHTML = `<span class="badge ${d.settings.configured ? 'ok' : 'warn'}">${d.settings.configured ? '模型已就绪' : '本地规则引擎'}</span>`;
  } catch (e) { $('engine-badge').textContent = ''; }
}
async function loadDashboard() {
  const d = await api('/api/dashboard');
  const topErrs = (d.top_errors || []).map(e => `${esc(e.error_type)} ×${e.count}`).join(' · ') || '暂无';
  const recent = (d.recent_submissions || []).map(s => `<span class="tag" style="cursor:pointer" data-nav="correction">#${s.id} ${esc(s.question_id || '')} ${s.word_count}词</span>`).join('')
    + (d.recent_activity || []).map(a => `<span class="tag" style="cursor:pointer" data-nav="weakness">${esc(a.kind)}</span>`).join('');
  $('dashboard-body').innerHTML = `
    <div class="stats" style="margin:0">
      <div class="stat"><b>${d.trained}</b><span>训练篇数</span></div>
      <div class="stat"><b>${d.completion_rate}%</b><span>完成率（${d.completed}/${d.trained}）</span></div>
      <div class="stat"><b>${d.drill_pending}</b><span>待复习练习</span></div>
      <div class="stat"><b>${d.drill_mastered}</b><span>已掌握练习</span></div>
    </div>
    <div class="section-title">常见错误</div><p class="muted small">${topErrs}</p>
    <div class="section-title">最近活动（点击跳转）</div><div class="tagrow">${recent || '<span class="muted small">暂无</span>'}</div>`;
  document.querySelectorAll('#dashboard-body [data-nav]').forEach(el => el.onclick = () => navigate(el.dataset.nav));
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
    <div class="toolbar"><button class="btn ghost" id="q-to-correct">用这道题批改我的作文</button></div>`;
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
      <select id="modal-sub-select">${subs.map(s => `<option value="${s.id}">#${s.id} · ${s.created_at.slice(0,16)} · ${s.word_count}词${s.band ? ' · ' + s.band + '档' : ''}</option>`).join('')}</select>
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
    const warn = new Set(d.errors.filter(e => e.severity === 'suggestion').map(e => e.span));
    const myRules = d.errors.map(e => ({span: e.span, cls: warn.has(e.span) ? 'warn' : 'bad'}));
    const goodRules = d.features.map(f => ({span: f.span, cls: 'good'}));
    setModal(header + `<div id="modal-tab-body"><div class="card" style="box-shadow:none">
      <div class="card-head"><h3>评分依据（先于对比展示）</h3><span class="badge">${d.band ?? '-'} 档</span></div>
      <div class="rubric">${esc(d.rubric_quote || '（该记录未通过合规校验，暂无档次判定）')}</div>
      ${d.evidence.length ? '<div class="section-title">证据句</div><ul>' + d.evidence.map(e => `<li>${esc(e.span)} <span class="tag">${esc(e.supports)}</span></li>`).join('') + '</ul>' : ''}
      </div><div class="compare-grid">
      <div class="pane"><h4>我的作文 <span class="badge warn">问题标红 / 建议标黄</span></h4>
        <div class="body">${highlightAll(d.submission.essay_text, myRules)}</div>
        <div class="section-title">问题清单</div>${d.errors.map(e => `<div class="err"><span class="span">${esc(e.span)}</span> ${esc(e.reason_zh)}</div>`).join('') || '<p class="muted small">无错误记录。</p>'}</div>
      <div class="pane"><h4>公开范文 <span class="badge ok">亮点框选标绿</span></h4>
        <p class="muted small">${esc(d.model_essay.source_name)} · ${esc(d.model_essay.band_claim)}</p>
        <div class="body">${highlightAll(d.model_essay.essay_text, goodRules)}</div>
        <div class="section-title">亮点清单</div>${d.features.map(f => `<div class="err"><span class="span" style="background:var(--good-bg);color:var(--good)">${esc(f.span)}</span> ${esc(f.label)}：${esc(f.reason_zh)}</div>`).join('') || '<p class="muted small">未匹配到预设亮点模式。</p>'}</div>
      </div></div>`);
    document.querySelectorAll('#modal .modal-tabs .tab').forEach(t => t.onclick = () => {
      document.querySelectorAll('#modal .modal-tabs .tab').forEach(x => x.classList.remove('active'));
      t.classList.add('active');
      if (t.dataset.mtab === 'full') openEssayModal(eid); else renderModalCompare(sid, eid, header);
    });
  } catch (e) { $('modal-compare-result').innerHTML = '<div class="notice">对比失败：' + esc(e.message) + '</div>'; }
}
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
$('c-clear').onclick = () => { ['c-prompt','c-essay','c-time-b','c-struggle'].forEach(i => $(i).value = ''); $('c-status').textContent = ''; $('c-results').innerHTML = ''; localStorage.removeItem('wb_draft_essay'); const wcEl = $('c-wordcount'); if (wcEl) wcEl.textContent = ''; };
$('c-run').onclick = async () => {
  const essay = $('c-essay').value.trim(), prompt = $('c-prompt').value.trim();
  if (!essay || !prompt) { $('c-status').textContent = '请先填入题目与作文。'; return; }
  $('c-status').textContent = '批改中…（配置 API 时三阶段分别调用，稍候）';
  $('c-results').innerHTML = '';
  try {
    const qid = $('c-question').value || null;
    const d = await post('/api/analyze', {
      essay_text: essay, prompt_text: prompt, task_type: $('c-type').value, question_id: qid,
      meta: {time_large_essay_min: Number($('c-time-b').value) || null, struggle_point_zh: $('c-struggle').value || null},
    });
    const r = d.result, s = r.stages;
    let html = `<div class="card"><div class="card-head"><h3>批改结果</h3><span class="badge">${esc(r.engine)} · 记录 #${d.submission_id}</span></div>`;
    html += `<div class="stage ${s.A.compliant ? '' : 'halt'}"><h4>STAGE A · 合规校验 ${s.A.compliant ? '✓ 通过' : '✕ 未通过'}</h4>
      <p>${esc(s.A.reason_zh)}</p><p class="muted small">词数 ${s.A.word_count} · 相关性 ${esc(s.A.relevance)} · 照搬片段 ${s.A.copied_spans.length} 处</p>
      ${s.A.issues.length ? '<ul>' + s.A.issues.map(i => `<li>${esc(i)}</li>`).join('') + '</ul>' : ''}</div>`;
    if (!r.halted) {
      const errs = s.B.error_list, grouped = {};
      errs.forEach(e => { const k = e.paragraph_index || 1; (grouped[k] = grouped[k] || []).push(e); });
      html += `<div class="stage"><h4>STAGE B · 多维批改（${errs.length} 条）</h4>
        <div class="section-title">原文标注（红=错误 · 黄=建议）</div>
        <div class="compare-grid">
          <div class="pane"><h4>我的作文 · 模型评价处已着色</h4>
            <div class="body" id="c-annotated">${highlightAll(essay, errs.map(e => ({span: e.span, cls: e.severity === 'suggestion' ? 'warn' : 'bad'})))}</div></div>
          <div class="pane"><h4>错题本式建议（点击可定位原文）</h4>
            ${errs.map(e => `<div class="err" data-locate="${esc(e.span)}" role="button" tabindex="0" title="点击定位到原文">
              <span class="span">${esc(e.span)}</span>
              <span class="tag">${esc(e.error_type)}</span>
              <div>建议：${esc(e.correction)}</div><div class="reason">${esc(e.reason_zh)}</div></div>`).join('') || '<p class="muted small">本次未发现问题。</p>'}
          </div>
        </div>
        <div class="section-title">按段落分组</div>`;
      for (const [p, list] of Object.entries(grouped)) {
        html += `<div class="section-title">第 ${p} 段</div>` + list.map(e => `
          <div class="err"><span class="span">${esc(e.span)}</span> <span class="tag">${esc(e.error_type)}</span>
          <div>建议：${esc(e.correction)}</div><div class="reason">${esc(e.reason_zh)}</div></div>`).join('');
      }
      html += `</div><div class="stage"><h4>STAGE C · 档次判定</h4>
        <div class="section-title">评分档次原文（先引用）</div><div class="rubric">${esc(s.C.rubric_quote)}</div>
        <div class="section-title">作文证据句（可回溯）</div><ul>${s.C.evidence.map(e => `<li>${esc(e.span)} <span class="tag">${esc(e.supports)}</span></li>`).join('')}</ul>
        <div class="band">${s.C.band} 档 <span class="muted small">${esc(s.C.score_range)} · ${esc(s.C.within_band)}</span></div>
        <div class="section-title">升档路径</div><ul>${s.C.upgrade_paths.map(u => `<li>${esc(u.action_zh)} → ${esc(u.expected_effect)}</li>`).join('')}</ul>
        <p class="muted small">错误仅来自 STAGE B：${s.C.cross_check.errors_used_only_from_stage_b ? '是' : '否'}${r.fallback_reason ? ' · 回退原因：' + esc(r.fallback_reason) : ''}</p>
        <div class="toolbar"><button class="btn ghost" id="to-compare">去独立对比页</button>
        <button class="btn ghost" onclick="window.print()">打印/导出标注页</button>
        ${qid ? '<button class="btn primary" id="modal-compare">在弹窗中对比范文</button>' : ''}</div></div>`;
    }
    html += '</div>';
    $('c-results').innerHTML = html;
    $('c-status').textContent = '完成';
    document.querySelectorAll('#c-results [data-locate]').forEach(el => {
      const go = () => locateSpan(el.dataset.locate);
      el.onclick = go;
      el.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); go(); } };
    });
    const btn = $('to-compare');
    if (btn) btn.onclick = () => { navigate('compare'); loadSubmissionOptions(d.submission_id); };
    const mb = $('modal-compare');
    if (mb) mb.onclick = () => { navigate('questions'); showQuestion(qid).then(() => {
      const first = currentQuestion.essays[0]; if (first) openEssayModal(first.id); else toast('该题暂无范文');
    }); };
  } catch (e) { $('c-status').textContent = '失败：' + e.message; }
};

// ---------- 独立对比页 ----------
async function loadSubmissionOptions(prefer) {
  const d = await api('/api/submissions');
  $('cmp-submission').innerHTML = '<option value="">选择一次批改记录</option>' + d.submissions.map(s =>
    `<option value="${s.id}" ${String(s.id) === String(prefer) ? 'selected' : ''}>#${s.id} · ${s.created_at.slice(0,16)} · ${s.word_count}词 · ${esc(s.status)}</option>`).join('');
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
  const warn = new Set(d.errors.filter(e => e.severity === 'suggestion').map(e => e.span));
  $('cmp-result').innerHTML = `
    <div class="card"><div class="card-head"><h3>评分依据（先于对比展示）</h3><span class="badge">${d.band ?? '-'} 档</span></div>
      <div class="rubric">${esc(d.rubric_quote || '（该记录未通过合规校验，暂无档次判定）')}</div>
      ${d.evidence.length ? '<div class="section-title">证据句</div><ul>' + d.evidence.map(e => `<li>${esc(e.span)} <span class="tag">${esc(e.supports)}</span></li>`).join('') + '</ul>' : ''}
    </div>
    <div class="compare-grid">
      <div class="pane"><h4>我的作文 <span class="badge warn">问题标红 / 建议标黄</span></h4>
        <div class="body">${highlightAll(d.submission.essay_text, d.errors.map(e => ({span: e.span, cls: warn.has(e.span) ? 'warn' : 'bad'})))}</div>
        <div class="section-title">问题清单</div>${d.errors.map(e => `<div class="err"><span class="span">${esc(e.span)}</span> ${esc(e.reason_zh)}</div>`).join('') || '<p class="muted small">无错误记录。</p>'}
      </div>
      <div class="pane"><h4>公开范文 <span class="badge ok">亮点框选标绿</span></h4>
        <p class="muted small">${esc(d.model_essay.source_name)} · ${esc(d.model_essay.band_claim)} · <a href="${esc(d.model_essay.source_url)}" target="_blank" rel="noreferrer">来源 ↗</a></p>
        <div class="body">${highlightAll(d.model_essay.essay_text, d.features.map(f => ({span: f.span, cls: 'good'})))}</div>
        <div class="section-title">亮点清单</div>${d.features.map(f => `<div class="err"><span class="span" style="background:var(--good-bg);color:var(--good)">${esc(f.span)}</span> ${esc(f.label)}：${esc(f.reason_zh)}</div>`).join('') || '<p class="muted small">未匹配到预设亮点模式。</p>'}
      </div>
    </div>`;
};
$('cmp-deconstruct').onclick = async () => {
  const eid = $('cmp-essay').value;
  if (!eid) { toast('请先选择一篇范文'); return; }
  const d = await api(`/api/essays/${encodeURIComponent(eid)}/deconstruct`);
  const roleZh = {opening: '开头', body: '主体', closing: '结尾'};
  openModal('范文拆解 · ' + esc(d.essay_id), d.paragraphs.map(p => `
    <div class="section-title">第 ${p.index} 段 · ${roleZh[p.role] || p.role}</div>
    ${p.sentences.map(s => `<div class="err">
      <div>${esc(s.text)}</div>
      <div class="reason">${s.features.length ? '功能：' + s.features.map(esc).join(' · ') : ''}${s.cohesive.length ? ' ｜ 衔接：' + s.cohesive.map(esc).join(' · ') : ''}</div>
    </div>`).join('')}`).join('') + '<div class="notice">范文仅供拆解学习，不可整篇套用。</div>');
};

// ---------- 弱项 ----------
async function loadWeakness() {
  const d = await api('/api/weakness');
  $('weak-engine').textContent = d.summary.engine === 'llm' ? '外部模型' : '本地规则';
  const max = Math.max(1, ...d.frequency_ranking.map(r => r.count));
  $('weak-ranking').innerHTML = d.frequency_ranking.map(r => `
    <div class="list-item" style="cursor:default"><div class="title">${esc(r.error_type)} · ${r.count}</div><div class="bar"><i style="width:${r.count / max * 100}%"></i></div></div>`).join('') || '<p class="muted">暂无批改记录，先去作文批改提交一篇。</p>';
  $('weak-summary').innerHTML = `<p>${esc(d.summary.summary_zh)}</p>
    <div class="section-title">高频弱项</div><ul>${(d.summary.top_weaknesses || []).map(w => `<li><b>${esc(w.error_type)}</b>：${esc(w.advice_zh)}</li>`).join('')}</ul>
    <div class="section-title">下周计划</div><ul>${(d.summary.next_week_plan_zh || []).map(p => `<li>${esc(p)}</li>`).join('')}</ul>
    ${d.llm_configured ? '' : '<div class="notice">未配置外部 API，当前为本地规则摘要。可在设置页接入自己的模型。</div>'}`;
}

// ---------- 练习 ----------
let currentTemplate = null, currentTopic = null;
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
  $('tab-template').classList.toggle('hidden', t.dataset.tab !== 'template');
  $('tab-topic').classList.toggle('hidden', t.dataset.tab !== 'topic');
});
async function loadTemplate() {
  const d = await api('/api/templates');
  currentTemplate = d.templates[Math.floor(Math.random() * d.templates.length)];
  $('tpl-box').innerHTML = `<div class="pattern">${esc(currentTemplate.pattern)}</div>
    <p class="muted small">功能：${esc(currentTemplate.function_en)} · 话题：${esc(currentTemplate.topic_hint)} · 层级：${esc(currentTemplate.tier)}${currentTemplate.source ? ' · 来源：' + esc(currentTemplate.source) : ''}</p>
    <p>${esc(currentTemplate.usage_zh)}</p><p class="muted small">示例（仅参考，不要照抄）：${esc(currentTemplate.example)}</p>`;
}
$('tpl-next').onclick = loadTemplate;
$('tpl-submit').onclick = async () => {
  const text = $('tpl-input').value.trim();
  if (!text) { toast('请先补全句子'); return; }
  const d = await post('/api/practice/template', {template: currentTemplate, user_text: text, topic_zh: currentTemplate.topic_hint});
  $('tpl-feedback').innerHTML = `<div class="result-box"><b>${d.feedback.verdict === 'ok' ? '通过' : '需要改写'}</b> <span class="badge">${esc(d.feedback.engine)}</span>
    <p>${esc(d.feedback.suggestions_zh)}</p>${d.feedback.improved_en ? `<p class="muted small">参考改写：${esc(d.feedback.improved_en)}</p>` : ''}</div>`;
};
async function loadRandomTopic() {
  const d = await api('/api/topics/random?section=' + $('topic-section').value);
  currentTopic = d.topic;
  $('topic-box').innerHTML = `<div class="pattern">${esc(currentTopic.title_zh)}</div>
    <p class="muted small">来源：${esc(currentTopic.source)} · ${esc((currentTopic.keywords_en || []).join(' / '))}</p>`;
  $('topic-result').innerHTML = '';
}
$('topic-next').onclick = loadRandomTopic;
$('topic-section').onchange = loadRandomTopic;
$('topic-submit').onclick = async () => {
  const text = $('topic-input').value.trim();
  if (!text) { toast('请先写你的练习'); return; }
  const d = await post('/api/practice/topic', {topic_id: currentTopic.id, user_text: text});
  $('topic-result').innerHTML = `<div class="result-box"><b>该主题内容建议</b> <span class="badge">${esc(d.engine || 'local-rule')} · 不打分</span>
    <p>${esc(d.content_zh)}</p>
    ${(d.bullets || []).length ? '<div class="section-title">内容切入角度</div><ul>' + d.bullets.map(b => `<li>${esc(b)}</li>`).join('') + '</ul>' : ''}
    ${d.note_zh ? `<p class="muted small">${esc(d.note_zh)}</p>` : ''}
    <p class="muted small">本练习不批改打分。${d.history.length} 条历史输入已保存。</p>
    <div class="section-title">你过往的输入</div>${d.history.map(h => `<div class="list-item" style="cursor:default"><div class="meta">${esc(h.created_at.slice(0,16))}</div><div>${esc(h.user_text.slice(0, 200))}</div></div>`).join('')}</div>`;
};

// ---------- 表达框架 ----------
let knowledge = null, currentChallenge = null;
const TAG_COLORS = [
  ['var(--primary)', 'var(--primary-soft)'], ['var(--accent)', 'var(--accent-soft)'],
  ['#c26b2c', '#fff1e4'], ['#3b82c4', '#e8f3ff'], ['#a05bbd', '#f7ebff'],
  ['#19877a', '#e5f8f6'], ['#b57a1c', '#fff7e5'], ['#65718c', '#eef1f7'],
];
async function loadKnowledge() {
  if (!knowledge) {
    knowledge = await api('/api/knowledge');
    renderTags();
    $('knowledge-source').textContent = `${knowledge.source.title} · 导入于 ${knowledge.imported_at} · ${knowledge.source.url}`;
    $('knowledge-official').textContent = knowledge.official_note_zh || '';
  }
  if (!sentenceBank) { sentenceBank = await api('/api/sentence-bank'); renderSentencePatterns(); }
}
function renderSentencePatterns() {
  const patterns = (sentenceBank && sentenceBank.sentence_patterns) || [];
  const filter = $('sp-filter').value;
  const list = filter ? patterns.filter(p => p.section === filter) : patterns;
  $('sentence-patterns').innerHTML = list.length ? list.map(p => `
    <div class="list-item" style="cursor:pointer" title="点击复制句型">
      <div class="meta">${esc(p.section)} · ${esc(p.function_zh)} · ${esc(p.source || '')}</div>
      <div class="title sp-pattern" data-pat="${esc(p.pattern)}">${esc(p.pattern)}</div>
      ${p.example ? `<div class="muted small">例：${esc(p.example)}</div>` : ''}
      ${p.fill_guide_zh ? `<div class="muted small">填充：${esc(p.fill_guide_zh)}</div>` : ''}
      ${p.scene_zh ? `<div class="muted small">场景：${esc(p.scene_zh)}</div>` : ''}
    </div>`).join('') : '<p class="muted">句型库尚未就绪。</p>';
  document.querySelectorAll('.sp-pattern').forEach(el => el.onclick = () => {
    const txt = el.dataset.pat;
    navigator.clipboard.writeText(txt).then(() => toast('已复制句型')).catch(() => toast('复制失败'));
  });
}
$('sp-filter').onchange = renderSentencePatterns;
function renderTags() {
  const groups = knowledge.expression_groups || [];
  $('expr-tags').innerHTML = groups.map((g, i) => {
    const c = TAG_COLORS[i % TAG_COLORS.length];
    return `<button class="expr-tag" data-group="${i}" style="--tag-color:${c[0]};--tag-soft:${c[1]}">
      <b>${esc(g.topic_zh)}</b><small>${g.llm_generated ? '模型整理' : '对话沉淀'}</small><br>
      <span class="expr-count">${(g.items || []).length} 条 · T4</span></button>`;
  }).join('') || '<p class="muted">暂无标签，可点「添加标签」由模型整理。</p>';
  document.querySelectorAll('#expr-tags .expr-tag').forEach(el => el.onclick = () => openExprModal(groups[Number(el.dataset.group)]));
}
function openExprModal(g) {
  if (!g) return;
  openModal('高级表达 · ' + g.topic_zh, `<div class="tagrow"><span class="tag">${(g.items || []).length} 条</span><span class="tag">${esc(g.source || (g.llm_generated ? 'llm_generated' : '项目标签库'))}</span><button class="btn ghost small" id="expr-recite-toggle">背诵卡：隐藏英文</button></div>
    ${g.note_zh ? `<div class="notice">${esc(g.note_zh)}</div>` : ''}
    ${(g.items || []).map(x => `<div class="expr-row"><div class="expr-en">${esc(x.en)}</div>
      <div class="expr-meta"><span class="tag">${esc(x.level || 'T4')}</span><span class="tag">${esc(x.register || '书面')}</span>${x.recommended ? '<span class="badge ok">推荐</span>' : ''}</div>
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
    ${d.ranking.map(r => `<div class="list-item" style="cursor:default"><div class="title">${esc(r.error_type)} · ${r.count}</div><div class="bar"><i style="width:${r.count / max * 100}%"></i></div></div>`).join('') || '<div class="notice">还没有批改记录，先去作文批改提交一篇。</div>'}`;
  const grouped = {};
  d.items.forEach(i => { (grouped[i.error_type] = grouped[i.error_type] || []).push(i); });
  $('errorbook-list').innerHTML = Object.entries(grouped).map(([type, items]) => `
    <details class="guide-tip" open><summary><b>${esc(type)}</b> · ${items.length} 条</summary>
      ${items.slice(0, 12).map(i => `<div class="err"><div class="muted small">记录 #${i.submission_id} · ${esc(i.created_at.slice(0,16))}${i.question_id ? ' · ' + esc(i.question_id) : ''}</div>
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
  $('drill-box').innerHTML = `<div class="tagrow"><span class="badge">${currentDrill.kind === 'connector' ? '连接词选择' : '改错'}</span><span class="tag">${esc(currentDrill.error_type || '')}</span></div>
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
    await loadDrillHistory();
  } catch (e) { $('drill-result').innerHTML = '<div class="notice">提交失败：' + esc(e.message) + '</div>'; }
};

let sentenceBank = null, buildCurrentId = null;
const BUILD_POS = {opening: '开头', body: '主体', closing: '结尾'};
const BUILD_VARIANTS = {
  A: [['', '通用书信'], ['Letter', '书信'], ['Notice', '通知/告示']],
  B: [['', '通用'], ['Cartoon', '图画作文'], ['Chart', '图表作文']]
};
function buildVariantOptions() {
  const section = $('build-section').value;
  $('build-variant').innerHTML = (BUILD_VARIANTS[section] || []).map(v => `<option value="${v[0]}">${v[1]}</option>`).join('');
}
async function loadBuild() {
  if (!sentenceBank) sentenceBank = await api('/api/sentence-bank');
  buildVariantOptions();
  await loadBuildList();
  renderBuild();
}
async function loadBuildList() {
  const d = await api('/api/templates/custom');
  $('build-versions').innerHTML = '<option value="">我的模板…</option>' + d.templates.map(t =>
    `<option value="${t.id}">${esc(t.name)} · ${esc(t.section)}${t.variant ? '/' + esc(t.variant) : ''}</option>`).join('');
}
function buildBlocks() {
  const section = $('build-section').value;
  return (sentenceBank.build_blocks || []).filter(b => b.section === section);
}
function renderBuild() {
  const blocks = buildBlocks();
  if (!blocks.length) { $('build-slots').innerHTML = '<div class="notice">句型库尚未就绪，请稍后重试。</div>'; return; }
  $('build-slots').innerHTML = Object.keys(BUILD_POS).map(pos => {
    const group = blocks.filter(b => b.position === pos);
    if (!group.length) return '';
    const shared = pos !== 'body';
    const first = group[0];
    const cands = group.map(b => `<button class="cand-chip" data-pos="${pos}" data-tpl="${esc(b.template)}" title="${esc(b.scene_zh)}">${esc(b.function_zh)}</button>`).join('');
    return `<div class="card build-slot" data-pos="${pos}" style="margin-bottom:12px">
      <div class="card-head"><h4>${BUILD_POS[pos]} · ${esc(first.function_zh)}</h4><span class="badge ${shared ? 'info' : 'warn'}">${shared ? '共用位' : '专属位'}</span></div>
      <p class="muted small">段落目的：${esc(first.function_zh)} · 适用：${esc(first.scene_zh)}</p>
      <p class="muted small">填充：${esc(first.fill_guide_zh)}</p>
      <div class="tagrow" style="margin-bottom:8px">${cands}</div>
      <textarea class="build-fill" data-pos="${pos}" rows="3">${esc(first.template)}</textarea>
    </div>`;
  }).join('');
  document.querySelectorAll('.cand-chip').forEach(ch => ch.onclick = () => {
    const ta = $('build-slots').querySelector(`.build-fill[data-pos="${ch.dataset.pos}"]`);
    if (ta) { ta.value = ch.dataset.tpl; refreshBuildPreview(); }
  });
  document.querySelectorAll('.build-fill').forEach(ta => ta.oninput = refreshBuildPreview);
  refreshBuildPreview();
}
function buildSlotsText() {
  const out = {};
  Object.keys(BUILD_POS).forEach(pos => {
    const ta = $('build-slots').querySelector(`.build-fill[data-pos="${pos}"]`);
    out[pos] = ta ? ta.value.trim() : '';
  });
  return out;
}
function refreshBuildPreview() {
  const slots = buildSlotsText();
  const text = ['opening', 'body', 'closing'].map(pos => slots[pos]).filter(Boolean).join('\n\n');
  $('build-preview').textContent = text || '（先选择并填充各段句型）';
  const wc = text ? text.split(/\s+/).filter(Boolean).length : 0;
  const checks = [];
  ['opening', 'body', 'closing'].forEach(pos => { if (!slots[pos]) checks.push({level: 'error', msg: BUILD_POS[pos] + '段为空'}); });
  if (text && text.includes('___')) checks.push({level: 'warning', msg: '仍存在未填充槽位 ___'});
  if (slots.body && !/(Moreover|Furthermore|Besides|However|Therefore|In addition|What'?s more|Meanwhile)/i.test(slots.body)) {
    checks.push({level: 'suggestion', msg: '主体段建议加入衔接/递进表达'});
  }
  $('build-check').innerHTML = `<div class="muted small">词数 ${wc}</div>` + (checks.length ? checks.map(c =>
    `<div class="notice" style="margin:6px 0;border-left-color:${c.level === 'error' ? 'var(--bad)' : c.level === 'warning' ? 'var(--warn)' : 'var(--accent)'}">${c.level === 'error' ? '错误' : c.level === 'warning' ? '提醒' : '建议'}：${esc(c.msg)}</div>`).join('')
    : '<div class="muted small">体检通过：无空槽、无未填充占位符。</div>');
}
function resetExclusiveSlots() {
  const group = buildBlocks().filter(b => b.position === 'body');
  if (group.length) {
    const ta = $('build-slots').querySelector('.build-fill[data-pos="body"]');
    if (ta) ta.value = group[0].template;
  }
  refreshBuildPreview();
}
async function saveBuildTemplate() {
  const name = $('build-name').value.trim();
  if (!name) { toast('请先填写模板名'); return; }
  const d = await post('/api/templates/custom', {
    id: buildCurrentId, name, section: $('build-section').value, variant: $('build-variant').value, slots: buildSlotsText(),
  });
  buildCurrentId = d.id;
  toast('已保存模板 ' + d.name + (d.new_version ? '（生成新版本）' : ''));
  await loadBuildList();
  $('build-versions').value = d.id;
}
async function loadBuildTemplate() {
  const id = $('build-versions').value;
  if (!id) { toast('请先选择一个模板'); return; }
  if (!sentenceBank) sentenceBank = await api('/api/sentence-bank');
  const t = await api('/api/templates/custom/' + encodeURIComponent(id));
  buildCurrentId = t.id;
  $('build-name').value = t.name || '';
  $('build-section').value = t.section || 'B';
  buildVariantOptions();
  $('build-variant').value = t.variant || '';
  renderBuild();
  const slots = t.slots || {};
  Object.keys(BUILD_POS).forEach(pos => {
    const ta = $('build-slots').querySelector(`.build-fill[data-pos="${pos}"]`);
    if (ta && slots[pos]) ta.value = slots[pos];
  });
  refreshBuildPreview();
  if (t.versions && t.versions.length) toast('该模板有 ' + t.versions.length + ' 个历史版本，当前载入最新');
}
$('build-section').onchange = () => { buildVariantOptions(); if (sentenceBank) { renderBuild(); loadBuildList(); } };
$('build-variant').onchange = () => { if (sentenceBank) resetExclusiveSlots(); };
$('build-reset').onclick = () => { if (sentenceBank) renderBuild(); };
$('build-save').onclick = saveBuildTemplate;
$('build-restore').onclick = loadBuildTemplate;
$('build-new').onclick = () => { buildCurrentId = null; $('build-name').value = ''; if (sentenceBank) renderBuild(); };
$('build-copy').onclick = () => {
  const text = $('build-preview').textContent;
  if (!text || text.startsWith('（')) { toast('请先拼装出内容'); return; }
  navigator.clipboard.writeText(text).then(() => toast('已复制拼装结果')).catch(() => toast('复制失败，请手动选择复制'));
};
async function loadSelfTestChallenge() {
  const d = await api('/api/self-test/challenge');
  currentChallenge = d.challenge;
  $('st-input').value = '';
  $('st-result').innerHTML = '';
  const roleZh = {opening: '开头点题', body: '主体描述', closing: '结尾升华'}[currentChallenge.role] || '关键描述';
  $('st-challenge').innerHTML = `<div class="tagrow"><span class="badge">最高档行文关键描述</span><span class="tag">${esc(roleZh)}</span><span class="tag">${esc(currentChallenge.hint)}</span></div>
    <h3 style="margin:10px 0 4px">${esc(currentChallenge.prompt_zh)}</h3>
    <p class="muted small">题目编号 ${esc(currentChallenge.id)} · 参考句只用于对照，写出你自己的一句即可</p>`;
  await loadSelfTestHistory();
}
async function loadSelfTestHistory() {
  const d = await api('/api/self-test/history');
  $('st-history').innerHTML = d.history.length ? d.history.map(h => `
    <div class="list-item"><div class="meta">${esc(h.created_at.slice(0,16))} · ${esc(h.description_id || '')}</div>
      <div class="title">${esc(h.prompt_zh || '关键描述练习')}</div>
      <div>我的句子：${esc(h.user_text)}</div>
      <div class="reason">${h.feedback && h.feedback.improved_en ? '建议：' + esc(h.feedback.improved_en) : esc((h.feedback && h.feedback.suggestions_zh) || '')}</div>
    </div>`).join('') : '<p class="muted small">暂无记录。提交一次检测后会自动出现在这里。</p>';
}
$('st-next').onclick = async () => { try { await loadSelfTestChallenge(); } catch (e) { toast('抽题失败：' + e.message); } };
$('st-submit').onclick = async () => {
  const text = $('st-input').value.trim();
  if (!text) { toast('请先写出你的翻译'); return; }
  if (!currentChallenge) { toast('请先点「换一题」抽取题目'); return; }
  $('st-result').innerHTML = '<p class="muted">检测中…</p>';
  try {
    const d = await post('/api/self-test/submit', {challenge_id: currentChallenge.id, user_text: text});
    const f = d.feedback;
    $('st-result').innerHTML = `<div class="result-box"><b>${f.verdict === 'ok' ? '表达通过' : '需要改写'}</b> <span class="badge">${esc(f.engine || 'local-rule')} · 不打分</span>
      ${(f.issues || []).length ? '<div class="section-title">发现的问题</div><ul>' + f.issues.map(i => `<li>${esc(i)}</li>`).join('') + '</ul>' : ''}
      ${f.improved_en ? `<div class="section-title">参考改法</div><div class="prompt-box">${esc(f.improved_en)}</div>` : ''}
      <p>${esc(f.suggestions_zh)}</p>
      ${(f.notes || []).length ? `<p class="muted small">说明：${f.notes.map(esc).join('；')}</p>` : ''}
      ${(f.references || []).length ? `<div class="section-title">本题参考表达</div><ul>${f.references.map(r => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}
      ${f.fallback_reason ? `<p class="muted small">回退原因：${esc(f.fallback_reason)}</p>` : ''}</div>`;
    await loadSelfTestHistory();
  } catch (e) { $('st-result').innerHTML = '<div class="notice">检测失败：' + esc(e.message) + '</div>'; }
};
document.querySelectorAll('#k-tabs .tab').forEach(t => t.onclick = () => {
  document.querySelectorAll('#k-tabs .tab').forEach(x => x.classList.remove('active'));
  t.classList.add('active');
  document.querySelectorAll('.ktabpane').forEach(p => p.classList.add('hidden'));
  $('ktab-' + t.dataset.ktab).classList.remove('hidden');
  if (t.dataset.ktab === 'build') loadBuild().catch(e => toast(e.message));
  if (t.dataset.ktab === 'selftest') (currentChallenge ? loadSelfTestHistory() : loadSelfTestChallenge()).catch(e => toast(e.message));
});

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

// ---------- 显示偏好（主题/字号，持久化到 localStorage） ----------
function initPrefs() {
  const root = document.documentElement;
  let theme = localStorage.getItem('wb_theme');
  if (!theme) theme = (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  root.dataset.theme = theme;
  const font = localStorage.getItem('wb_font') || 'medium';
  root.dataset.font = font;
  document.querySelectorAll('[data-font]').forEach(b => b.classList.toggle('active', b.dataset.font === font));
  $('theme-toggle').textContent = theme === 'dark' ? '☀️' : '🌙';
}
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
function locateSpan(span) {
  const body = document.getElementById('c-annotated'); if (!body || !span) return;
  let target = null;
  for (const m of body.querySelectorAll('mark')) { if (m.textContent && m.textContent.includes(span)) { target = m; break; } }
  if (!target) target = body;
  target.scrollIntoView({behavior: 'smooth', block: 'center'});
  target.style.outline = '2px solid var(--primary)';
  setTimeout(() => { target.style.outline = ''; }, 1600);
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

// ---------- 初始化 ----------
initPrefs();
(function initYears() {
  const sel = $('q-year');
  for (let y = 2024; y >= 2005; y--) sel.insertAdjacentHTML('beforeend', `<option value="${y}">${y} 年</option>`);
})();
$('q-search-btn').onclick = loadQuestions;
$('q-section').onchange = loadQuestions;
$('q-year').onchange = loadQuestions;
initSplit('correction-split');
initSplit('build-split');
$('c-essay').oninput = cEssaySaveState;
cEssayRestore();
renderGuideHub();
loadMeta().catch(e => console.error(e));
loadEngineBadge().catch(e => console.error(e));
loadDashboard().catch(e => console.error(e));
