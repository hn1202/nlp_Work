/* ============================================================
   UIMotion · 交互反馈控制器（v2.4.0 P1）
   职责：只负责"响应动作的动画"——导航方向转场、提交状态、
         toast 弹性、统计数字滚动。不碰任何业务函数/数据/接口。
   接线方式：全部通过 DOM 观察 + 事件捕获，app.js 零改动。
   降级：prefers-reduced-motion 下所有方法直接 return，内容照常可用。
   ============================================================ */
(function () {
  'use strict';

  const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (id) => document.getElementById(id);
  const PAGE_ORDER = ['overview', 'guide', 'questions', 'correction', 'compare', 'weakness', 'practice', 'knowledge', 'settings'];

  // ---------- 1) 导航方向转场 ----------
  // 捕获阶段记录"从哪一页到哪一页"，在 navigate() 之后给 body 打方向类，动画结束清理。
  let currentPage = 'overview';
  document.addEventListener('click', (ev) => {
    if (reduce) return;
    const nav = ev.target.closest && ev.target.closest('[data-page], .quick-card, .guide-mini, [data-nav]');
    if (!nav) return;
    let to = nav.dataset.page || nav.dataset.nav || '';
    if (!to || !PAGE_ORDER.includes(to)) return;
    const from = PAGE_ORDER.indexOf(currentPage), idx = PAGE_ORDER.indexOf(to);
    const dir = idx >= from ? 'fwd' : 'back';
    currentPage = to;
    setTimeout(() => {
      const body = document.body;
      body.classList.remove('motion-nav-fwd', 'motion-nav-back');
      body.classList.add(dir === 'fwd' ? 'motion-nav-fwd' : 'motion-nav-back');
      setTimeout(() => body.classList.remove('motion-nav-fwd', 'motion-nav-back'), 560);
    }, 30);
  }, true);

  // ---------- 2) 提交按钮状态（批改中 → 完成/失败） ----------
  // 观察 #c-status 文本，给 #c-run 打状态类；纯 CSS 呈现 loading 点/完成勾。
  function watchSubmit() {
    const status = $('c-status'), btn = $('c-run');
    if (!status || !btn) return;
    let last = '';
    const apply = () => {
      const t = status.textContent.trim();
      if (t === last) return;
      last = t;
      btn.classList.remove('is-busy', 'is-done', 'is-error');
      if (t.startsWith('批改中')) btn.classList.add('is-busy');
      else if (t === '完成') btn.classList.add('is-done');
      else if (t.startsWith('失败')) btn.classList.add('is-error');
    };
    new MutationObserver(apply).observe(status, { childList: true, subtree: true, characterData: true });
    apply();
  }

  // ---------- 3) toast 弹性入场 ----------
  // 包装既有 toast()：原逻辑不动，仅在其后加一次动画类（动画结束即移除，可重复触发）。
  function wrapToast() {
    if (typeof window.toast !== 'function' || window.__toastWrapped) return;
    const original = window.toast;
    window.toast = function (msg) {
      original(msg);
      if (reduce) return;
      const el = $('toast');
      if (!el) return;
      el.classList.remove('motion-toast');
      void el.offsetWidth; // 强制重排，保证连续 toast 每次都重新播放
      el.classList.add('motion-toast');
    };
    window.__toastWrapped = true;
  }

  // ---------- 4) 统计数字 count-up ----------
  // 观察 #stats 的 <b> 数值，首次出现时从 0 滚到目标；只播一次，不干扰后续更新。
  function countUp(el, target) {
    if (reduce || !Number.isFinite(target)) { el.textContent = String(target); return; }
    const dur = 620, t0 = performance.now();
    el.classList.add('motion-count');
    const step = (now) => {
      const p = Math.min(1, (now - t0) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = String(Math.round(target * eased));
      if (p < 1) requestAnimationFrame(step);
      else { el.textContent = String(target); el.classList.add('tick'); setTimeout(() => el.classList.remove('tick'), 340); }
    };
    requestAnimationFrame(step);
  }
  function watchStats() {
    const box = $('stats');
    if (!box) return;
    const done = new WeakSet();
    const scan = () => {
      box.querySelectorAll('b').forEach(b => {
        if (done.has(b)) return;
        const n = parseInt(b.textContent, 10);
        if (!Number.isFinite(n)) return;
        done.add(b);
        countUp(b, n);
      });
    };
    new MutationObserver(scan).observe(box, { childList: true, subtree: true, characterData: true });
    scan();
  }

  // ---------- 5) 按钮 ripple（所有 .btn 点击） ----------
  // 事件捕获阶段在按钮内注入一个扩散圆点，动画结束自动移除。
  document.addEventListener('click', (ev) => {
    if (reduce) return;
    const btn = ev.target.closest && ev.target.closest('.btn');
    if (!btn) return;
    const dot = document.createElement('span');
    dot.className = 'ripple-dot';
    const r = btn.getBoundingClientRect();
    dot.style.left = ((ev.clientX || r.left + r.width / 2) - r.left - 6) + 'px';
    dot.style.top = ((ev.clientY || r.top + r.height / 2) - r.top - 6) + 'px';
    btn.classList.add('motion-ripple');
    btn.appendChild(dot);
    setTimeout(() => { dot.remove(); }, 560);
  }, true);

  // ---------- 6) 稿纸叙事：给长文容器自动加行宽约束类 ----------
  // 观察 #c-results 与 #cmp-result 的子树变化，为正文 div 加 manuscript-text（app.js 零改动）。
  function watchManuscript() {
    const boxes = [$('c-results'), $('cmp-result')].filter(Boolean);
    if (!boxes.length) return;
    const apply = (root) => root.querySelectorAll('.body, .para-cell').forEach(el => el.classList.add('manuscript-text'));
    const mo = new MutationObserver(() => boxes.forEach(apply));
    boxes.forEach(b => { mo.observe(b, { childList: true, subtree: true }); apply(b); });
  }

  // ---------- 启动（等 DOM 就绪） ----------
  function init() { watchSubmit(); wrapToast(); watchStats(); watchManuscript(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  window.UIMotion = { countUp, reduce };
})();
