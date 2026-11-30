#!/usr/bin/env node
/* 模版构建器真实函数探针：在 Node VM 中执行 app.js 的构建器段，覆盖筛选/选中说明/草稿/格式/变量。 */
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const root = path.resolve(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'app/static/app.js'), 'utf8');
const indexHtml = fs.readFileSync(path.join(root, 'app/index.html'), 'utf8');
const css = fs.readFileSync(path.join(root, 'app/static/style.css'), 'utf8');
const bank = JSON.parse(fs.readFileSync(path.join(root, 'data/sentence_bank.json'), 'utf8'));
const expressions = JSON.parse(fs.readFileSync(path.join(root, 'data/expression_notes.json'), 'utf8'));
const start = app.indexOf('let sentenceBank = null, expressionNotes = null, buildCurrentId = null;');
const end = app.indexOf('// ---------- 模板逻辑库', start);
if (start < 0 || end < 0) throw new Error('找不到构建器代码段');

const elements = {};
function el(id) {
  if (!elements[id]) elements[id] = {
    id, value: '', innerHTML: '', textContent: '', classList: {toggle() {}, add() {}, remove() {}},
    querySelector() { return el(id + '-textarea'); },
  };
  return elements[id];
}
el('build-section').value = 'A';
el('build-variant').value = 'Letter';
const document = {querySelectorAll() { return []; }};
const context = {
  console, document, navigator: {clipboard: {writeText() { return Promise.resolve(); }}},
  $: el, esc: s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'),
  api: async () => ({}), post: async () => ({}), toast() {}, setTimeout, clearTimeout,
};
vm.createContext(context);
vm.runInContext(app.slice(start, end), context);
vm.runInContext('sentenceBank = ' + JSON.stringify(bank), context);
vm.runInContext('expressionNotes = ' + JSON.stringify(expressions), context);

let assertions = 0;
function ok(condition, message) {
  assertions += 1;
  if (!condition) throw new Error(message);
}
function setVariant(section, variant) {
  el('build-section').value = section;
  el('build-variant').value = variant;
  vm.runInContext('buildVariantOptions()', context);
  el('build-variant').value = variant;
  vm.runInContext('initBuildSlots(false); renderBuild()', context);
}
function count(position) { return vm.runInContext(`buildBlocks().filter(b => b.position === '${position}').length`, context); }

ok(indexHtml.includes('data-page="builder"') && indexHtml.includes('id="page-builder"'), 'page-builder 页面声明缺失');
ok((indexHtml.match(/id="page-builder"/g) || []).length === 1 && (indexHtml.match(/id="build-slots"/g) || []).length === 1, '构建器 DOM 不唯一（存在多份）');
ok(indexHtml.includes('data-goto="builder"'), '模版库→构建器入口缺失');
ok(indexHtml.includes('builder-topbar') && indexHtml.includes('builder-controls') && indexHtml.includes('builder-grid') && indexHtml.includes('builder-main') && indexHtml.includes('builder-preview'), '两栏布局语义类缺失');
ok(indexHtml.indexOf('builder-main') < indexHtml.indexOf('builder-preview'), '主区/预览顺序错误');
ok(css.includes('@media (max-width: 1279px)') && css.includes('@media (max-width: 900px)'), '中屏/窄屏布局降级缺失');
ok(css.includes('.builder-candidates'), '并排候选面板样式缺失');
ok(app.includes("page === 'builder'") && app.includes('loadBuildPage'), 'navigate builder 分支缺失');
ok(app.includes('buildInitialized'), '构建器幂等初始化标志缺失');

for (const [section, variants] of Object.entries({A: ['Letter', 'Notice', 'Minutes'], B: ['Cartoon', 'Chart', 'Text']})) {
  for (const variant of variants) {
    setVariant(section, variant);
    for (const position of ['opening', 'body', 'closing']) ok(count(position) >= 6, `${variant}/${position} 少于 6`);
    const html = el('build-slots').innerHTML;
    ok(html.includes('种候选'), `${variant} 未显示候选数量`);
  }
}

setVariant('A', 'Letter');
const second = bank.build_blocks.filter(b => b.section === 'A' && b.position === 'opening' && (b.variants || [b.variant]).includes('Letter'))[1];
vm.runInContext(`buildState.selected.opening = ${JSON.stringify(second.id)}; buildState.slots.opening = ${JSON.stringify(second.template)}; renderBuildStep(buildBlocks())`, context);
ok(el('build-slots').innerHTML.includes(second.scene_zh), '选中项适用场景未跟随候选');
ok(el('build-slots').innerHTML.includes(second.source_locator), '选中项来源定位未展示');
ok(el('build-library').innerHTML.includes('高级表达积累'), '选中骨架未显示对应高级表达');
const expressionRef = second.expression_refs && second.expression_refs[0];
ok(Boolean(expressionRef), '选中骨架缺有效表达引用');
vm.runInContext(`applyBuildExpression('opening', ${JSON.stringify(expressionRef)})`, context);
ok(vm.runInContext("buildState.variables.last_expression_ref", context) === expressionRef, '点击表达后未保存词条引用');
ok(vm.runInContext("buildState.slots.opening.includes('___')", context), '填入表达后未保留可填写槽位');
ok(el('build-library').innerHTML.includes('expression-choice build-choice is-selected'), '选中表达未使用共享选中态');
ok(el('build-library').innerHTML.includes('aria-pressed="true"'), '选中表达缺 aria-pressed');
ok(el('build-library').innerHTML.indexOf('build-library') < el('build-library').innerHTML.indexOf('build-expressions'), '骨架与高级表达面板顺序错误');

vm.runInContext("buildState.slots.opening = 'CUSTOM_DRAFT'; buildState.contextKey = 'A:Letter'", context);
el('build-variant').value = 'Notice';
vm.runInContext('cacheBuildDraft(); initBuildSlots(); renderBuild()', context);
ok(vm.runInContext("buildState.slots.opening.includes('CUSTOM_DRAFT')", context) === false, '切换题型后残留旧自定义文本');
el('build-variant').value = 'Letter';
vm.runInContext('cacheBuildDraft(); initBuildSlots(); renderBuild()', context);
ok(vm.runInContext("buildState.slots.opening === 'CUSTOM_DRAFT'", context), '返回题型后未恢复独立草稿');
ok(vm.runInContext('buildState.variables.expression_by_pos.opening', context) === expressionRef, '题型草稿未恢复表达选中状态');

setVariant('A', 'Notice');
vm.runInContext('refreshBuildPreview()', context);
ok(el('build-preview').textContent.startsWith('Notice'), 'Notice 格式未进入预览');
ok(el('build-format').textContent.includes('独立'), '格式说明未展示');
const vars = vm.runInContext('buildVariables()', context);
ok(vars.selected_block_ids && typeof vars.selected_block_ids === 'object', '保存变量缺候选 ID');
ok(vars.format_variant === 'Notice', '保存变量缺题型');

setVariant('B', 'Text');
vm.runInContext('refreshBuildPreview()', context);
ok(!el('build-preview').textContent.startsWith('Notice'), '文字评论错误继承 Notice 格式');

// 离开返回不重置草稿（幂等）：buildInitialized=true 时不 initBuildSlots，仅重渲染
vm.runInContext("buildState.slots.opening = 'CUSTOM_DRAFT'; buildState.contextKey = 'A:Letter'; buildInitialized = true", context);
vm.runInContext('renderBuild()', context);
ok(vm.runInContext("buildState.slots.opening", context) === 'CUSTOM_DRAFT', '离开返回后草稿被重置');
// 重置仍可清空
vm.runInContext('resetExclusiveSlots()', context);
ok(vm.runInContext("buildState.slots.opening", context) !== 'CUSTOM_DRAFT', '重置后草稿未清空');

console.log(JSON.stringify({status: 'PASS', assertions, variants: 6, build_blocks: bank.build_blocks.length}));
