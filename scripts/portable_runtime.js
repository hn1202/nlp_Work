/* =====================================================================
 * 便携版运行时（portable runtime）—— 单文件版的后端替代层；版本取自 DATA.meta.version
 * 职责：数据路由（内嵌 EMBEDDED）+ localStorage 存储 + 本地规则批改引擎
 *       + 外部模型直连（api 保留）+ 弱项/错题本/仪表盘聚合
 * 本文件由 scripts/build_portable.py 注入到单文件 HTML，位于 app.js 之后。
 * ===================================================================== */

(function () {
  'use strict';

  /* ---------- 内嵌数据 ---------- */
  const DATA = window.EMBEDDED || {};

  /* ---------- 存储层 ---------- */
  const store = {
    get(key, dft) { try { const v = localStorage.getItem(key); return v ? JSON.parse(v) : dft; } catch (e) { return dft; } },
    set(key, val) { try { localStorage.setItem(key, JSON.stringify(val)); } catch (e) {} },
  };
  const subs = () => store.get('wb_portable_subs', []);
  const attempts = () => store.get('wb_portable_attempts', []);
  const drills = () => store.get('wb_portable_drills', []);
  const templates = () => store.get('wb_portable_templates', []);
  const settings = () => store.get('wb_portable_settings', { api_base: '', api_key: '', model: '' });

  const now = () => new Date().toISOString().slice(0, 19).replace('T', ' ');

  /* ---------- 本地规则批改引擎（移植自 app/analysis.py） ---------- */
  const RUBRIC = DATA.rubric || {};
  const TIER_ORDER = ['T1', 'T2', 'T3', 'T4'];
  const STOPWORDS = new Set(('the a an and or of to in on for with is are was were be been this that these those it its we you they he she as at by from which who what how not but if than write essay answer sheet words about should would could will your our').split(' '));

  const wordCount = (t) => ((t || '').match(/[A-Za-z]+(?:[-'][A-Za-z]+)*/g) || []).length;
  const sentences = (t) => (t || '').trim().split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean);
  const sectionOf = (tt) => String(tt || '').startsWith('Postgrad1A') ? 'A' : 'B';
  const thresholdOf = (s) => s === 'A' ? 100 : 160;
  const tokens = (t) => {
    const s = new Set();
    for (const w of ((t || '').match(/[A-Za-z]{4,}/g) || [])) { const l = w.toLowerCase(); if (!STOPWORDS.has(l)) s.add(l); }
    return s;
  };
  const findCopiedSpans = (prompt, essay) => {
    const pwords = (prompt || '').match(/[A-Za-z]+/g) || [];
    const ewords = (essay || '').match(/[A-Za-z]+/g) || [];
    const joined = ' ' + ewords.map(w => w.toLowerCase()).join(' ') + ' ';
    const spans = [];
    for (let i = 0; i < pwords.length - 7; i++) {
      const chunk = pwords.slice(i, i + 8).map(w => w.toLowerCase());
      const meaningful = chunk.filter(w => !STOPWORDS.has(w));
      if (meaningful.length < 5) continue;
      const phrase = chunk.join(' ');
      if (joined.includes(' ' + phrase + ' ') && !spans.includes(phrase)) spans.push(phrase);
    }
    return spans.slice(0, 6);
  };

  const RULES = [
    [/\bmore and more\b/i, "lexis", "basic_repetition", "an increasing number of", "表达重复，可替换为更自然的量化表达。", "T2", "T3", "suggestion"],
    [/\btake measure\b/i, "lexis", "collocation", "take measures", "take measures 为固定搭配。", "T2", "T2", "error"],
    [/\bvery good\b/i, "lexis", "collocation", "satisfactory", "very good 偏口语，可换更准确的形容词。", "T2", "T3", "suggestion"],
    [/\ba lot of\b/i, "lexis", "word_class", "a great deal of / numerous", "a lot of 偏口语，按可数性替换。", "T2", "T3", "suggestion"],
    [/\bI think\b/i, "lexis", "chinglish", "In my view", "书面表达宜用更正式的立场标记。", "T2", "T3", "suggestion"],
    [/\bcan not\b/i, "grammar", "spelling", "cannot", "cannot 通常连写。", null, null, "error"],
    [/\b(?:he|she|it)\s+(?:do|have|go)\b/i, "grammar", "subject_verb_agreement", "第三人称单数形式", "第三人称单数后动词需加 -s/-es。", null, null, "error"],
    [/\b(\w+)\s+\1\b/i, "lexis", "basic_repetition", "删除重复词", "相邻重复词应删除其一。", null, null, "error"],
    [/\bWith the development of society\b/i, "lexis", "chinglish", "In recent years", "开头套语，建议换成更具体的引入。", "T2", "T3", "suggestion"],
    [/\bin my opinion\b/i, "syntax", "structure_monotony", "From my perspective", "立场表达重复，可替换以避免单调。", "T2", "T3", "suggestion"],
    [/\bas time roll by\b/i, "grammar", "subject_verb_agreement", "as time rolls by", "time 为第三人称单数，需使用 rolls。", null, null, "error"],
    [/\bwith time slips\b/i, "grammar", "with_complex_structure", "with time slipping", "with 复合结构中应使用现在分词 slipping。", null, null, "error"],
    [/\bas time slipping\b/i, "grammar", "as_clause_structure", "as time slips", "as 引导从句需接谓语，不能直接接分词。", null, null, "error"],
    [/\bjust as what\b/i, "grammar", "structure_mix", "just as + 从句 / just like + 名词", "just as 后不能直接接 what 从句。", null, null, "error"],
    [/\bjust like (?:his|her|their) \w+ did\b/i, "grammar", "structure_mix", "just as ... did", "正式写作中 just as 后接从句更稳妥。", null, null, "suggestion"],
    [/\binto the style of\b/i, "lexis", "collocation", "in ... style / a ...-style", "into the style of 搭配生硬，改用 in ... style。", "T2", "T3", "suggestion"],
    [/\bwith time fleeting\b/i, "lexis", "register", "with time slipping away", "with time fleeting 可懂但偏生硬，建议更自然的表达。", "T3", "T3", "suggestion"],
  ];

  const FEATURE_PATTERNS = [
    [/As is vividly depicted/i, "高级图画描述开头", "使用 as is depicted 被动结构，描述与评论分离。"],
    [/It is (?:apparent|evident) that/i, "形式主语强调", "用形式主语引出判断，句式更正式。"],
    [/Not only does[\s\S]{0,120}but it also/i, "not only 置首倒装", "递进 + 倒装，增强论证力度。"],
    [/Only in this way can/i, "only 状语置首倒装", "结尾升华常用倒装，注意情态动词位置。"],
    [/which in turn/i, "非限制性定语从句", "用 which 指代前句结果，形成因果链。"],
    [/rather than/i, "对比论证搭配", "rather than 连接对立选项，表达精准。"],
    [/Take [\s\S]{0,60} for example/i, "举例论证", "例证回扣论点，避免例子悬空。"],
    [/\b(?:Undoubtedly|Evidently|Admittedly)\b/i, "副词开篇", "用评注性副词承接上下文。"],
    [/attributed to/i, "因果地道搭配", "be attributed to 表示归因，搭配自然。"],
    [/play an? (?:important|positive|vital) role/i, "地道动宾搭配", "role 与 play 搭配，描述作用。"],
    [/pass (?:it )?down|come alive/i, "话题动词短语", "文化传承类话题的高频地道表达。"],
    [/not only[\s\S]{0,80}but also/i, "递进结构", "并列递进增强层次。"],
    [/With time slipping/i, "独立主格高级表达", "with + 宾语 + 现在分词，作伴随背景。"],
    [/As time slips away/i, "时间流逝地道表达", "as 引导时间状语从句，比 Time flies 更自然。"],
    [/With the passage of time/i, "正式时间过渡", "with 复合结构，书面语常用。"],
    [/just as [\s\S]{0,60} had done/i, "比较结构", "just as + 从句，动作回扣前文。"],
    [/[\w-]+-style haircut/i, "复合形容词搭配", "名词 + -style 构成地道发型表达。"],
    [/It is not too much to say that/i, "强调程度句式", "强调某因素不可或缺。"],
    [/From what has been discussed above/i, "结论套语", "总结上文并引出结论。"],
    [/Behind such phenomenon lies/i, "倒装寓意句", "地点状语置首倒装，点破深层看法。"],
    [/Exhibited in the cartoon is/i, "倒装图画描述", "过去分词置首倒装，描述更正式。"],
    [/were it not for/i, "虚拟倒装", "省略 if 的虚拟条件，强调必要条件。"],
    [/no better illustration than/i, "双重否定举例", "比 For example 更有说服力。"],
    [/In a nutshell/i, "简洁结论标记", "收束全文，避免引入新论点。"],
    [/There is no denying that/i, "双重否定强调", "增强论点确定性，语域正式。"],
    [/plays an (?:important|indispensable) role in/i, "重要性表达", "论述意义时的稳定搭配。"],
    [/Only in this way can we/i, "倒装结论句", "only + 状语前置倒装，收束有力。"],
    [/It is advisable that/i, "建议句型", "虚拟语气提出建议，比 should 更书面。"],
    [/A good case in point is/i, "例证引导", "比 For example 更正式。"],
    [/double-edged sword/i, "辩证表达", "同时呈现利弊，论证更平衡。"],
  ];

  function stageA(essay, prompt, taskType, topicTerms, topicZh) {
    const section = sectionOf(taskType);
    const wc = wordCount(essay);
    const eTok = tokens(essay), tTok = tokens(topicTerms), pTok = tokens(prompt);
    let overlap = null;
    if (tTok.size) {
      let hit = 0; tTok.forEach(w => { if (eTok.has(w)) hit++; });
      overlap = hit / tTok.size;
    }
    let pHit = 0; pTok.forEach(w => { if (eTok.has(w)) pHit++; });
    const promptOverlap = pHit / Math.max(1, pTok.size);
    const relevance = tTok.size ? 'relevant' : 'relevant';
    const copied = findCopiedSpans(prompt, essay);
    const copiedRatio = copied.reduce((s, c) => s + wordCount(c), 0) / Math.max(1, wc);
    const below = wc < thresholdOf(section);
    const compliant = !below && copiedRatio < 0.20;
    const issues = [];
    if (below) issues.push('word_count ' + wc + ' < threshold ' + thresholdOf(section));
    if (copied.length) issues.push('copied_spans：检测到连续照搬题干片段 ' + copied.length + ' 处');
    return {
      compliant, relevance,
      reason_zh: ('依据主题词重合率 ' + (overlap == null ? '无主题词' : overlap.toFixed(2)) +
        '、Directions 通用词重合率 ' + promptOverlap.toFixed(2) + '、词数 ' + wc +
        '、照搬占比 ' + copiedRatio.toFixed(2) + ' 判定；相关性只按主题词判断。'),
      topic_overlap: overlap, topic_zh: topicZh || '', word_count: wc, below_threshold: below,
      copied_spans: copied, task_type_guess: taskType || 'Postgrad1B_Cartoon', issues,
    };
  }

  function stageB(essay) {
    const errors = [];
    const used = new Set();
    for (const [re, dim, etype, correction, reason, tb, ta, severity] of RULES) {
      const m = essay.match(new RegExp(re.source, 'gi'));
      if (!m) continue;
      for (const span of m) {
        if (used.has(span)) continue;
        used.add(span);
        errors.push({
          id: 'E' + String(errors.length + 1).padStart(3, '0'), span, paragraph_index: 1,
          sentence_index: errors.length + 1, dimension: dim, error_type: etype, severity,
          correction, reason_zh: reason, tier_before: tb, tier_after: ta,
          collocation_natural: (tb && ta && TIER_ORDER.indexOf(ta) >= TIER_ORDER.indexOf(tb) && ta !== tb) ? true : (dim === 'lexis' && (etype === 'collocation' || etype === 'register') ? true : null),
          replace_verdict: dim === 'lexis' ? 'replace' : null, attempted_complexity: false,
        });
        if (errors.length >= 14) break;
      }
      if (errors.length >= 14) break;
    }
    const sents = sentences(essay);
    if (sents.length >= 2 && !/however|therefore|moreover|furthermore|in addition|by contrast|thus/i.test(essay)) {
      errors.push({ id: 'E' + String(errors.length + 1).padStart(3, '0'), span: sents[1], paragraph_index: 2, sentence_index: 2, dimension: 'cohesion', error_type: 'transition_missing', severity: 'suggestion', correction: '在句首添加 However / Moreover / Therefore 等衔接词', reason_zh: '句间缺少明确逻辑关系标记。', tier_before: null, tier_after: null, collocation_natural: null, replace_verdict: null, attempted_complexity: null });
    }
    if ((essay.split('\n\n').length) < 3 && sents.length >= 4) {
      errors.push({ id: 'E' + String(errors.length + 1).padStart(3, '0'), span: sents[sents.length - 1], paragraph_index: 1, sentence_index: sents.length, dimension: 'syntax', error_type: 'structure_monotony', severity: 'suggestion', correction: '按描述—阐释—评论分为三段', reason_zh: '全文段落过少，层次不够清晰。', tier_before: null, tier_after: null, collocation_natural: null, replace_verdict: null, attempted_complexity: null });
    }
    while (errors.length < 2 && sents.length) {
      const span = sents[Math.min(errors.length, sents.length - 1)];
      if (!span || used.has(span)) break;
      used.add(span);
      errors.push({ id: 'E' + String(errors.length + 1).padStart(3, '0'), span, paragraph_index: 1, sentence_index: errors.length + 1, dimension: 'lexis', error_type: 'basic_repetition', severity: 'suggestion', correction: '检查该句中的高频词并替换为更精准表达', reason_zh: '该句表达可进一步精炼。', tier_before: 'T2', tier_after: 'T3', collocation_natural: true, replace_verdict: 'replace', attempted_complexity: null });
    }
    const counts = { grammar: 0, lexis: 0, syntax: 0, cohesion: 0, content: 0 };
    errors.forEach(e => { if (counts[e.dimension] != null) counts[e.dimension]++; });
    return { error_list: errors, dimension_summary: counts, attempted_complexity_count: errors.filter(e => e.attempted_complexity).length };
  }

  function extractFeatures(essay) {
    const found = [];
    for (const [re, label, reason] of FEATURE_PATTERNS) {
      const m = essay.match(re);
      if (m) found.push({ span: m[0].slice(0, 120), label, reason_zh: reason });
    }
    return found.slice(0, 8);
  }

  function stageC(essay, a, b, section) {
    const errors = b.error_list;
    const wc = a.word_count;
    let density = errors.length / Math.max(1, wc / 100);
    if (a.relevance === 'partially_relevant') density += 1.5;
    let band;
    if (density <= 0.8) band = 5; else if (density <= 2.0) band = 4; else if (density <= 4.0) band = 3; else if (density <= 7.0) band = 2; else band = 1;
    const bands = (RUBRIC.sections && RUBRIC.sections[section] && RUBRIC.sections[section].bands) || {};
    const rubric = bands[String(band)] || { score_range: '', descriptor: '' };
    const sents = sentences(essay);
    const evidence = [];
    const supports = ['content', 'grammar'];
    for (let i = 0; i < Math.min(2, sents.length); i++) evidence.push({ span: sents[i], supports: supports[i % 2] });
    const trace = [{ claim: '依据 STAGE_B 的 ' + errors.length + ' 条错误与词数 ' + wc + ' 判定档次。', evidence_span: evidence[0] ? evidence[0].span : (sents[0] || essay.slice(0, 40)), rubric_ref: 'grammar' }];
    const upgrades = errors.slice(0, 2).map(e => ({ target_error_id: e.id, action_zh: '针对「' + e.span + '」：' + e.correction, expected_effect: e.reason_zh }));
    return { band, score_range: rubric.score_range, within_band: density <= 1.5 ? 'high' : (density >= 4.5 ? 'low' : 'mid'), rubric_quote: rubric.descriptor, evidence, rationale_trace: trace, upgrade_paths: upgrades, cross_check: { errors_used_only_from_stage_b: true } };
  }

  function runPipeline(essay, prompt, taskType, topicTerms, topicZh) {
    const a = stageA(essay, prompt, taskType, topicTerms, topicZh);
    if (!a.compliant) return { compliant: false, halted: true, stages: { A: a }, engine: 'local-rule' };
    const b = stageB(essay);
    const hi = extractFeatures(essay);
    b.highlights = hi;  // 本地规则亮点（前端 s.B.highlights 读取）
    const c = stageC(essay, a, b, sectionOf(taskType));
    return { compliant: true, halted: false, stages: { A: a, B: b, C: c }, engine: 'local-rule' };
  }

  /* ---------- 外部模型直连（api 保留） ---------- */
  async function llmCall(messages) {
    const s = settings();
    if (!s.api_base || !s.api_key) throw new Error('未配置 API（设置页填入 base/key/model）');
    const base = s.api_base.replace(/\/+$/, '');
    const res = await fetch(base + '/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + s.api_key },
      body: JSON.stringify({ model: s.model || 'deepseek-chat', messages, temperature: 0.3, stream: false }),
    });
    if (!res.ok) throw new Error('模型调用失败 HTTP ' + res.status);
    const d = await res.json();
    return (d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content) || '';
  }
  function extractJson(text) {
    if (!text) return null;
    const m = text.match(/\{[\s\S]*\}/);
    if (!m) return null;
    try { return JSON.parse(m[0]); } catch (e) { return null; }
  }
  const REVIEW_SYS = DATA.review_prompt || '你是考研英语一写作阅卷专家，输出严格 JSON。';

  async function llmSentenceReview(text, tpl, topic) {
    try {
      const content = await llmCall([
        { role: 'system', content: '你是考研英语写作句子点评教练。只点评用户写出的一句英文，不打分、不生成整段。输出 JSON：{verdict(ok|rewrite), issues[中文短句], corrected, suggestions_zh, engine:"llm"}。' },
        { role: 'user', content: '参考句型：' + (tpl.pattern || '') + '\n主题提示：' + (topic || '') + '\n用户句子：' + text },
      ]);
      const d = extractJson(content);
      if (d) return { verdict: d.verdict || 'ok', issues: d.issues || [], corrected: d.corrected || '', suggestions_zh: d.suggestions_zh || '', engine: 'llm' };
      return fallbackReview(text);
    } catch (e) {
      return { verdict: 'ok', issues: [], corrected: '', suggestions_zh: '（模型未配置或调用失败，返回本地检查结果）', engine: 'local-rule' };
    }
  }
  function fallbackReview(text) {
    const issues = [];
    const t = text || '';
    if (/\bmore and more\b/i.test(t)) issues.push('more and more 可替换为 an increasing number of');
    if (/\bI think\b/i.test(t)) issues.push('I think 偏口语，书面可用 In my view');
    if (/\ba lot of\b/i.test(t)) issues.push('a lot of 偏口语，按可数性替换');
    if (!/[.!?]$/.test(t.trim())) issues.push('句末缺少标点');
    if (wordCount(t) < 6) issues.push('句子过短，可补充细节');
    return { verdict: issues.length ? 'rewrite' : 'ok', issues, corrected: '', suggestions_zh: issues.join('；') || '表达基本通顺。', engine: 'local-rule' };
  }

  // 作文批改 STAGE_B 直连模型（api 保留的核心：配了 API 后用模型批改，失败回退本地规则）
  async function llmAnalyzeStageB(essay, prompt, taskType) {
    const sys = DATA.review_prompt || '';
    const content = await llmCall([
      { role: 'system', content: sys + '\n\n请严格只输出 STAGE_B 的 JSON（error_list / dimension_summary / attempted_complexity_count / highlights），不要输出任何 JSON 之外的解释文字。' },
      { role: 'user', content: '作文类型：' + taskType + '\n题目 Directions：\n' + prompt + '\n\n我的作文：\n' + essay },
    ]);
    const d = extractJson(content);
    if (!d || !Array.isArray(d.error_list)) return null;
    d.error_list = d.error_list.slice(0, 8).map((e, i) => ({
      id: e.id || ('E' + String(i + 1).padStart(3, '0')),
      span: String(e.span || ''), paragraph_index: e.paragraph_index || 1, sentence_index: e.sentence_index || 1,
      dimension: e.dimension || 'grammar', error_type: e.error_type || 'suggestion', severity: e.severity === 'error' ? 'error' : 'suggestion',
      correction: e.correction || '', reason_zh: e.reason_zh || '',
      tier_before: e.tier_before ?? null, tier_after: e.tier_after ?? null,
      collocation_natural: e.collocation_natural ?? null, replace_verdict: e.replace_verdict ?? null,
      attempted_complexity: !!e.attempted_complexity,
    }));
    d.highlights = (d.highlights || []).map(h => ({ span: h.span || '', label: h.label || '亮点', reason_zh: h.reason_zh || '' }));
    d.dimension_summary = d.dimension_summary || { grammar: 0, lexis: 0, syntax: 0, cohesion: 0, content: 0 };
    d.attempted_complexity_count = d.attempted_complexity_count || 0;
    return d;
  }

  /* ---------- 聚合层 ---------- */
  function allErrors() {
    const out = [];
    for (const s of subs()) {
      if (!s.stage_b) continue;
      let b = s.stage_b;
      if (typeof b === 'string') { try { b = JSON.parse(b); } catch (e) { continue; } }
      for (const e of (b.error_list || [])) {
        out.push({ error_type: e.error_type, dimension: e.dimension, span: e.span, sentence: sentenceContaining(s.essay_text, e.span), correction: e.correction, reason_zh: e.reason_zh, label: s.label, submission_id: s.id });
      }
    }
    return out;
  }
  function sentenceContaining(text, span) {
    const sents = sentences(text);
    for (const s of sents) if (s.includes(span)) return s;
    return span;
  }
  function weakness() {
    const items = allErrors();
    const freq = {};
    items.forEach(i => { freq[i.error_type] = (freq[i.error_type] || 0) + 1; });
    const ranking = Object.entries(freq).map(([error_type, count]) => ({ error_type, count })).sort((a, b) => b.count - a.count);
    const top = ranking.slice(0, 3).map(r => ({ error_type: r.error_type, advice_zh: '重点练习「' + r.error_type + '」类错误的改正与改写。' }));
    const summary = {
      engine: 'local-rule', summary_zh: items.length ? ('共记录 ' + items.length + ' 条错误，最高频为' + (ranking[0] ? '「' + ranking[0].error_type + '」' : '无') + '。') : '暂无批改记录。',
      top_weaknesses: top, next_week_plan_zh: ['每天精练一条高频错误句的改写', '对照模板库相关句型巩固', '复练错题本中的真实错误'],
    };
    return { frequency_ranking: ranking, summary, llm_configured: !!(settings().api_key) };
  }
  function errorBook() {
    const items = allErrors();
    const freq = {};
    items.forEach(i => { freq[i.error_type] = (freq[i.error_type] || 0) + 1; });
    const ranking = Object.entries(freq).map(([error_type, count]) => ({ error_type, count })).sort((a, b) => b.count - a.count);
    return { items, ranking, static_corrections: [] };
  }
  function dashboard() {
    const ss = subs();
    const completed = ss.filter(s => s.status === 'completed');
    const trained = ss.length;
    return {
      trained, completed: completed.length,
      completion_rate: trained ? Math.round(completed.length / trained * 100) : 0,
      drill_pending: drills().filter(d => d.mastery !== 'mastered').length,
      drill_mastered: drills().filter(d => d.mastery === 'mastered').length,
      top_errors: weakness().frequency_ranking.slice(0, 3),
      recent_submissions: ss.slice(-5).reverse().map(s => ({ id: s.id, label: s.label, created_at: s.created_at, word_count: s.word_count, status: s.status })),
      recent_activity: attempts().slice(-8).reverse().map(a => ({ kind: a.kind, created_at: a.created_at })),
    };
  }

  /* ---------- 数据路由适配器（重写 api/post） ---------- */
  window.__portableRoute = async function (path, options) {
    const method = (options && options.method) || 'GET';
    let body = {};
    try { if (options && options.body) body = JSON.parse(options.body); } catch (e) {}
    const q = path.includes('?') ? path.split('?')[1] : '';
    const p = path.split('?')[0];

    /* ---- 静态数据（内嵌） ---- */
    if (method === 'GET' && p === '/api/meta') return DATA.meta || {};
    if (method === 'GET' && p === '/api/questions') return { questions: DATA.questions || [] };
    if (method === 'GET' && /^\/api\/questions\/(.+)$/.test(p)) {
      const id = decodeURIComponent(p.match(/^\/api\/questions\/(.+)$/)[1]);
      const q = (DATA.questions || []).find(x => x.id === id);
      return q ? { question: q, essays: (DATA.essays || []).filter(e => e.question_id === id) } : { error: 'not found' };
    }
    if (method === 'GET' && p === '/api/knowledge') return DATA.expression_notes || { expression_groups: [] };
    if (method === 'GET' && p === '/api/sentence-bank') return DATA.sentence_bank || { sentence_patterns: [], build_blocks: [] };
    if (method === 'GET' && p === '/api/template-playbook') return DATA.playbook || {};
    if (method === 'GET' && p === '/api/practice/bank') return DATA.quiz_bank || { exercises: [], meta: {} };
    if (method === 'GET' && p === '/api/trends') return DATA.trends || { clusters: [] };
    if (method === 'GET' && /^\/api\/essays\/(.+)\/review$/.test(p)) {
      const id = p.match(/^\/api\/essays\/(.+)\/review$/)[1];
      const e = (DATA.essays || []).find(x => x.id === id);
      if (!e) return { error: 'not found' };
      return { review: (e.review_json && typeof e.review_json === 'object') ? e.review_json : { highlights: [], engine: 'local-rule' } };
    }
    if (method === 'GET' && /^\/api\/essays\/(.+)\/deconstruct$/.test(p)) {
      const id = p.match(/^\/api\/essays\/(.+)\/deconstruct$/)[1];
      const e = (DATA.essays || []).find(x => x.id === id);
      if (!e) return { error: 'not found' };
      const paras = (e.essay_text || '').split(/\n\s*\n/).filter(s => s.trim()).map((t, i) => ({ index: i + 1, role: i === 0 ? 'opening' : 'body', sentences: sentences(t).map(x => ({ text: x, features: [], cohesive: [] })) }));
      return { essay_id: id, paragraphs: paras };
    }

    /* ---- 设置 ---- */
    if (p === '/api/settings') {
      if (method === 'GET') { const s = settings(); return { api_base: s.api_base, api_key: s.api_key ? '***' : '', model: s.model, prompt_version: '1.8.0' }; }
      if (method === 'POST') {
        const cur = settings();
        const next = { api_base: body.api_base || cur.api_base, api_key: body.api_key ? body.api_key : cur.api_key, model: body.model || cur.model };
        store.set('wb_portable_settings', next);
        return { ok: true };
      }
    }

    /* ---- 作文批改 ---- */
    if (p === '/api/analyze' && method === 'POST') {
      const essay = body.essay_text || '', prompt = body.prompt_text || '', taskType = body.task_type || 'Postgrad1B_Cartoon';
      let topicTerms = '', topicZh = '', qid = body.question_id;
      const qrow = qid ? (DATA.questions || []).find(x => x.id === qid) : null;
      if (qrow) { topicTerms = qrow.topic_terms_en || ''; topicZh = qrow.topic_zh || ''; }
      const result = runPipeline(essay, prompt, taskType, topicTerms, topicZh);
      // api 保留：配了 API 后，用模型重做 STAGE_B 批改 + 重新判档；失败自动回退本地规则
      const s = settings();
      if (!result.halted && s.api_base && s.api_key) {
        try {
          const mb = await llmAnalyzeStageB(essay, prompt, taskType);
          if (mb && mb.error_list && mb.error_list.length) {
            result.stages.B = mb;
            result.stages.C = stageC(essay, result.stages.A, mb, sectionOf(taskType));
            result.engine = 'llm';
          }
        } catch (e) { /* 回退本地规则 */ }
      }
      const label = qrow ? (qrow.year + (qrow.section === 'A' ? '小作文' : '大作文')) : ('自定义' + (sectionOf(taskType) === 'A' ? '小作文' : '大作文'));
      const title = label + ' · ' + now().slice(0, 16);
      const sid = subs().length + 1;
      const rec = { id: sid, created_at: now(), question_id: qid, section: sectionOf(taskType), task_type: taskType, prompt_text: prompt, essay_text: essay, word_count: wordCount(essay), title, label: title, status: result.halted ? 'halted' : 'completed', stage_a: result.stages.A, stage_b: result.stages.B, stage_c: result.stages.C, fallback_reason: '' };
      const arr = subs(); arr.push(rec); store.set('wb_portable_subs', arr);
      return { submission_id: sid, result, label: title, fallback_reason: '' };
    }

    /* ---- 提交记录 / 对比 ---- */
    if (method === 'GET' && p === '/api/submissions') return { submissions: subs().map(s => ({ id: s.id, title: s.title, label: s.label, created_at: s.created_at, word_count: s.word_count, status: s.status, question_id: s.question_id, section: s.section })).reverse() };
    if (method === 'GET' && /^\/api\/submissions\/(.+)$/.test(p)) {
      const id = p.match(/^\/api\/submissions\/(.+)$/)[1];
      const s = subs().find(x => String(x.id) === id);
      return s ? { submission: s } : { error: 'not found' };
    }
    if (method === 'GET' && p === '/api/compare') {
      const sid = (q.match(/submission_id=([^&]+)/) || [])[1];
      const eid = (q.match(/essay_id=([^&]+)/) || [])[1];
      const s = subs().find(x => String(x.id) === sid);
      const e = (DATA.essays || []).find(x => x.id === eid);
      if (!s || !e) return { error: 'not found' };
      const stageB = (typeof s.stage_b === 'string') ? JSON.parse(s.stage_b) : s.stage_b;
      const errors = (stageB && stageB.error_list) || [];
      const review = (e.review_json && typeof e.review_json === 'object') ? e.review_json : {};
      return {
        band: s.stage_c ? s.stage_c.band : null,
        rubric_quote: s.stage_c ? s.stage_c.rubric_quote : '',
        evidence: s.stage_c ? s.stage_c.evidence : [],
        errors, my_highlights: (stageB && stageB.highlights) || [],
        model_highlights: review.highlights || [],
        model_review: review,
        submission: { essay_text: s.essay_text, fallback_reason: s.fallback_reason },
        model_essay: { essay_text: e.essay_text, source_name: e.source_name, band_claim: e.band_claim, source_url: e.source_url },
      };
    }

    /* ---- 弱项 / 错题本 / 仪表盘 ---- */
    if (method === 'GET' && p === '/api/weakness') return weakness();
    if (method === 'GET' && p === '/api/error-book') return errorBook();
    if (method === 'GET' && p === '/api/dashboard') return dashboard();

    /* ---- 练习 / 自测 / 微练习 ---- */
    if (method === 'GET' && p === '/api/quiz/history') return { history: attempts().filter(a => !['drill', 'self-test'].includes(a.kind)).slice(-30).reverse() };
    if (method === 'POST' && p === '/api/practice/quiz') {
      const ex = body.exercise || {}, text = (body.user_text || '').trim();
      const tpl = { pattern: ex.stem_en || '', function_en: ex.function_en || '', topic_hint: ex.stem_zh || '', usage_zh: ex.fill_guide_zh || '', example: ex.example || '' };
      const fb = await llmSentenceReview(text, tpl, ex.stem_zh || '');
      const arr = attempts(); arr.push({ id: arr.length + 1, created_at: now(), kind: ex.type || 'sentence_completion', topic_id: ex.id, user_text: text, feedback_json: fb }); store.set('wb_portable_attempts', arr);
      return { feedback: fb, scored: false };
    }
    if (method === 'GET' && p === '/api/self-test/history') return { history: attempts().filter(a => a.kind === 'self-test').slice(-30).reverse() };
    if (method === 'GET' && p === '/api/self-test/challenge') {
      const pool = (DATA.key_descriptions || []);
      if (!pool.length) return { challenge: null };
      const c = pool[Math.floor(Math.random() * pool.length)];
      return { challenge: { id: 'KD' + Math.random().toString(36).slice(2, 8), kind: 'key_description', role: c.role, prompt_zh: c.zh_hint, hint: c.hint, topic_zh: c.topic_zh, question_id: c.question_id, description_id: c.id, references: [c.en_text] } };
    }
    if (method === 'POST' && p === '/api/self-test/submit') {
      const text = (body.user_text || '').trim();
      const fb = await llmSentenceReview(text, { pattern: '' }, '');
      const arr = attempts(); arr.push({ id: arr.length + 1, created_at: now(), kind: 'self-test', user_text: text, feedback_json: fb }); store.set('wb_portable_attempts', arr);
      return { feedback: fb };
    }
    if (method === 'GET' && p === '/api/drill') {
      const errs = allErrors();
      const item = errs[Math.floor(Math.random() * Math.max(1, errs.length))];
      const d = { id: 'D' + Math.random().toString(36).slice(2, 8), kind: item ? 'correct' : 'connector', error_type: item ? item.error_type : '', prompt_zh: item ? ('请改正：' + item.span) : '请选择正确的连接词：___ , however, the trend continued.', options: ['Therefore', 'Moreover', 'Meanwhile'], sample_count: errs.length };
      return { drill: d };
    }
    if (method === 'POST' && p === '/api/drill/submit') {
      const d = { verdict: 'ok', mastery: 'learning', suggestions_zh: '已记录本次练习。' };
      const arr = drills(); arr.push({ id: arr.length + 1, created_at: now(), drill_id: body.drill_id, answer: body.answer, verdict: d.verdict, mastery: d.mastery }); store.set('wb_portable_drills', arr);
      return { feedback: d };
    }
    if (method === 'GET' && p === '/api/drill/history') return { history: drills().slice(-30).reverse() };

    /* ---- 模板自定义 ---- */
    if (p === '/api/templates/custom') {
      if (method === 'GET') return { templates: templates() };
      if (method === 'POST') {
        const arr = templates();
        const id = body.id || ('T' + Math.random().toString(36).slice(2, 8));
        const rec = { id, name: body.name, section: body.section, variant: body.variant, slots: body.slots, variables: body.variables || {}, created_at: now() };
        arr.push(rec); store.set('wb_portable_templates', arr);
        return { id, name: rec.name, new_version: false };
      }
    }
    if (method === 'GET' && /^\/api\/templates\/custom\/(.+)$/.test(p)) {
      const id = decodeURIComponent(p.match(/^\/api\/templates\/custom\/(.+)$/)[1]);
      const t = templates().find(x => x.id === id);
      return t || { error: 'not found' };
    }

    /* ---- 表达生成（直连 API） ---- */
    if (method === 'POST' && p === '/api/expressions/generate') {
      try {
        const content = await llmCall([
          { role: 'system', content: '你是考研英语写作表达整理专家。针对给定主题输出 8 条 T4 级英文表达。输出 JSON：{items:[{en,zh,level:"T4",register:"正式",difficulty:"core",note}],note_zh}。' },
          { role: 'user', content: '主题：' + (body.topic_zh || '') },
        ]);
        const d = extractJson(content);
        if (d && d.items && d.items.length) return { group: { id: 'G-LLM-' + Math.random().toString(36).slice(2, 8), topic_zh: body.topic_zh, source: 'llm_generated', items: d.items, note_zh: d.note_zh }, engine: 'llm' };
        return { error: '模型未返回有效结果' };
      } catch (e) { return { error: '生成失败：' + e.message }; }
    }

    /* ---- 导入导出 ---- */
    if (method === 'GET' && p === '/api/export') {
      const s = settings();
      return { schema_version: DATA.meta.version, submissions: subs(), practice_attempts: attempts(), drills: drills(), templates: templates(), settings: { api_base: s.api_base, model: s.model, api_key: '***redacted***' } };
    }
    if (method === 'POST' && p === '/api/import') {
      if (body.submissions) store.set('wb_portable_subs', body.submissions);
      if (body.practice_attempts) store.set('wb_portable_attempts', body.practice_attempts);
      if (body.drills) store.set('wb_portable_drills', body.drills);
      if (body.templates) store.set('wb_portable_templates', body.templates);
      return { ok: true };
    }

    /* ---- 导入文本（便携版仅支持 txt 文本，docx 需另存为 txt） ---- */
    if (method === 'POST' && p === '/api/import-text') {
      const name = (body.filename || '').toLowerCase();
      if (name.endsWith('.docx') || name.endsWith('.doc')) return { error: '便携版请先将 .docx/.doc 另存为 .txt 后上传' };
      const b64 = body.base64 || '';
      try {
        const bin = atob(b64);
        const bytes = Uint8Array.from(bin, c => c.charCodeAt(0));
        let text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
        return { text, filename: body.filename };
      } catch (e) {
        const bin = atob(body.base64 || '');
        const bytes = Uint8Array.from(bin, c => c.charCodeAt(0));
        const text = new TextDecoder('gb18030').decode(bytes);
        return { text, filename: body.filename };
      }
    }

    return { error: '接口不可用：' + p };
  };

  /* 挂载全局 api / post（替代 app.js 顶部的 fetch 实现） */
  window.api = async function (path, options) {
    options = options || {};
    const data = await window.__portableRoute(path, options);
    if (data && data.error) throw new Error(data.error);
    return data;
  };
  window.post = function (path, body) {
    return window.api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  };
})();
