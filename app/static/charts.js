/* 内联 SVG 数据可视化（零依赖、file:// 兼容）
   所有函数返回内联 <svg> 字符串；颜色用 CSS 变量（style 属性），令牌优先。 */

/* 水平柱状图：items=[{label,value,color?}] */
function hBars(items, opts) {
  opts = opts || {};
  const w = opts.width || 320;
  const rowH = opts.rowH || 30;
  const labelW = opts.labelW || 92;
  const h = items.length * rowH + 4;
  const max = Math.max(1, ...items.map(i => i.value));
  const body = items.map((it, i) => {
    const bw = Math.max(8, Math.round((it.value / max) * (w - labelW - 44)));
    const y = i * rowH + 4;
    const c = it.color || 'var(--primary)';
    return '<text x="0" y="' + (y + 14) + '" style="font-size:12.5px;fill:var(--muted)">' + it.label + '</text>' +
      '<rect x="' + labelW + '" y="' + y + '" width="' + bw + '" height="18" rx="9" style="fill:' + c + '"/>' +
      '<text x="' + (labelW + bw + 8) + '" y="' + (y + 14) + '" style="font-size:12.5px;font-weight:600;fill:var(--ink)">' + it.value + '</text>';
  }).join('');
  return '<svg width="100%" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="频次条形图">' + body + '</svg>';
}

/* 环形图：segments=[{value,color?}] */
function donut(segments, opts) {
  opts = opts || {};
  const size = opts.size || 120;
  const stroke = opts.stroke || 18;
  const r = (size - stroke) / 2, c = size / 2;
  const total = Math.max(1, segments.reduce((s, x) => s + x.value, 0));
  const C = 2 * Math.PI * r;
  let offset = 0, body = '';
  segments.forEach(seg => {
    const frac = seg.value / total;
    const dash = Math.max(0, frac * C);
    const color = seg.color || 'var(--primary)';
    body += '<circle cx="' + c + '" cy="' + c + '" r="' + r + '" fill="none" stroke-width="' + stroke + '" ' +
      'stroke-dasharray="' + dash + ' ' + (C - dash) + '" stroke-dashoffset="' + (-offset) + '" style="stroke:' + color + '"/>';
    offset += dash;
  });
  return '<svg width="' + size + '" height="' + size + '" viewBox="0 0 ' + size + ' ' + size + '" role="img" aria-label="环形占比图">' + body + '</svg>';
}

/* 迷你趋势折线：values=[number,...] */
function sparkline(values, opts) {
  opts = opts || {};
  const w = opts.width || 120, h = opts.height || 36;
  const max = Math.max(1, ...values), min = Math.min(0, ...values);
  const span = max - min || 1;
  const step = values.length > 1 ? w / (values.length - 1) : w;
  const pts = values.map((v, i) => {
    const x = i * step;
    const y = h - 4 - ((v - min) / span) * (h - 8);
    return x.toFixed(1) + ',' + y.toFixed(1);
  }).join(' ');
  const color = opts.color || 'var(--primary)';
  return '<svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="趋势线">' +
    '<polyline points="' + pts + '" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="stroke:' + color + '"/>' +
    '<circle cx="' + ((values.length - 1) * step).toFixed(1) + '" cy="' + pts.split(' ').pop().split(',')[1] + '" r="2.6" style="fill:' + color + '"/>' +
    '</svg>';
}

/* 维度雷达图：axes=[标签], values=[数值]（0-1 或任意，内部归一化） */
function radar(axes, values, opts) {
  opts = opts || {};
  const size = opts.size || 200;
  const cx = size / 2, cy = size / 2;
  const r = size / 2 - 26;
  const max = Math.max(1, ...values);
  const n = axes.length;
  const ang = (i) => -Math.PI / 2 + i * (2 * Math.PI / n);
  const pt = (i, frac) => [cx + Math.cos(ang(i)) * r * frac, cy + Math.sin(ang(i)) * r * frac];
  let grid = '';
  for (let lv = 1; lv <= 3; lv++) {
    const pts = axes.map((_, i) => pt(i, lv / 3).map(v => v.toFixed(1)).join(',')).join(' ');
    grid += '<polygon points="' + pts + '" fill="none" stroke-width="1" style="stroke:var(--line)"/>';
  }
  let axesLines = '';
  axes.forEach((_, i) => {
    const p = pt(i, 1);
    axesLines += '<line x1="' + cx + '" y1="' + cy + '" x2="' + p[0].toFixed(1) + '" y2="' + p[1].toFixed(1) + '" stroke-width="1" style="stroke:var(--line)"/>';
  });
  const dataPts = values.map((v, i) => pt(i, v / max).map(x => x.toFixed(1)).join(',')).join(' ');
  const dataPoly = '<polygon points="' + dataPts + '" fill="none" stroke-width="2" stroke-linejoin="round" style="stroke:var(--primary);fill:var(--primary-soft)"/>';
  let labels = '';
  axes.forEach((a, i) => {
    const p = pt(i, 1.16);
    labels += '<text x="' + p[0].toFixed(1) + '" y="' + p[1].toFixed(1) + '" text-anchor="middle" dominant-baseline="middle" style="font-size:12px;fill:var(--muted)">' + a + '</text>';
  });
  return '<svg width="' + size + '" height="' + size + '" viewBox="0 0 ' + size + ' ' + size + '" role="img" aria-label="维度雷达图">' + grid + axesLines + dataPoly + labels + '</svg>';
}
