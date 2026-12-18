/* Chart blocks drawn in the DOM, so every change is a transform or opacity
   transition the compositor can run while Streamlit is busy:
   bars, lines, scatter, heat grid, composition band, share bars, ranges. */
import { fmt, niceMax, niceTicks, digitsOf, head, tooltip, thinLabels, onWidth, select } from './kit.js';

const K = (v) => Math.max(0, Math.min(1, v));
const tipLines = (title, rows) => [h('b', { text: title }), ...rows.map((r) => h('span', { text: r }))];

/* ------------------------------------------------------------------ bars
   Vertical bars, one series, any number of switchable sets (tabs). Columns
   are keyed by their x value: when a set or a player changes, bars that stay
   grow or shrink in place (scaleY on a spring curve), new ones rise from the
   axis and missing ones sink away. A dashed reference line (a record, a
   median) moves with them. Hover or tap a column for its exact figure. */
export function bars(root) {
  let st;
  function mount(d) {
    st = { cols: new Map(), key: null, sets: [], tabsApi: null, width: 0 };
    st.tabsEl = h('div');
    st.hd = head(root, d, st.tabsEl);
    st.plot = h('div', { class: 'bc-plot', role: 'img' });
    st.grid = h('div', { class: 'bc-grid', 'aria-hidden': 'true' });
    st.ref = h('div', { class: 'bc-ref', 'aria-hidden': 'true' }, h('span', { class: 'bc-ref-label' }));
    st.colsEl = h('div', { class: 'bc-cols' });
    st.xEl = h('div', { class: 'bc-x', 'aria-hidden': 'true' });
    st.foot = h('p', { class: 'bc-foot' });
    st.plot.append(st.grid, st.colsEl, st.ref);
    root.append(h('div', { class: 'bc' }, st.plot, st.xEl), st.foot);
    st.tip = tooltip(root);
    const at = (e) => {
      const r = st.colsEl.getBoundingClientRect();
      const list = current().bars;
      const i = Math.floor(((e.clientX - r.left) / r.width) * list.length);
      return i >= 0 && i < list.length ? i : -1;
    };
    st.plot.addEventListener('pointermove', (e) => hover(at(e)));
    st.plot.addEventListener('pointerdown', (e) => hover(at(e)));
    st.plot.addEventListener('pointerleave', () => hover(-1));
    onWidth(st.plot, (w) => { st.width = w; render(true); });
  }
  const current = () => st.sets.find((s) => s.key === st.key) || st.sets[0];

  function hover(i) {
    const set = current();
    root.classList.toggle('is-hover', i >= 0);
    [...st.colsEl.children].forEach((c) => c.classList.toggle('is-on', c.__i === i && i >= 0));
    if (i < 0) { st.tip.hide(); return; }
    const b = set.bars[i];
    const f = fmt(set.digits || 0);
    const col = [...st.colsEl.children].find((c) => c.__i === i);
    const pr = st.plot.getBoundingClientRect(), rr = root.getBoundingClientRect();
    const x = pr.left - rr.left + (i + 0.5) * (pr.width / set.bars.length);
    const y = pr.top - rr.top + st.ph * (1 - (col?.__k || 0)) - 10;
    st.tip.show(tipLines(b.label ?? String(b.x), [b.tip || `${f(b.v)}${set.unit ? ` ${set.unit}` : ''}`]), x, y);
  }

  function render(resize = false) {
    const set = current();
    if (!set) return;
    const narrow = st.width && st.width < 560;
    st.ph = Math.round((st.height || 260) * (narrow ? 0.78 : 1));
    st.plot.style.height = `${st.ph}px`;
    const vals = set.bars.map((b) => b.v).filter((v) => v != null);
    const top = niceMax(Math.max(...vals, set.ref?.v ?? 0, 0) * 1.04);
    const f = fmt(set.digits || 0);
    const n = set.bars.length;
    root.dataset.n = String(n);
    // gridlines: three round values
    const { ticks, step } = niceTicks(0, top, 3);
    const tf = fmt(Math.max(digitsOf(step), 0));
    st.grid.replaceChildren(...ticks.map((t) => h('span', { class: 'bc-gl', style: `transform:translateY(${-(t / top) * st.ph}px)` },
      h('i', { text: tf(t) }))));
    // reference line
    if (set.ref && set.ref.v != null) {
      st.ref.hidden = false;
      st.ref.style.transform = `translateY(${-(set.ref.v / top) * st.ph}px)`;
      st.ref.firstChild.textContent = set.ref.label || '';
    } else st.ref.hidden = true;
    // columns keyed by x
    const keep = new Set();
    const showLabels = set.labels !== false && n <= 14 && (!narrow || n <= 8);
    set.bars.forEach((b, i) => {
      const id = String(b.x);
      keep.add(id);
      let c = st.cols.get(id);
      const fresh = !c;
      if (fresh) {
        const fill = h('span', { class: 'bc-bar' });
        const lab = h('span', { class: 'bc-val' });
        c = h('div', { class: 'bc-col' }, fill, lab);
        c.__fill = fill; c.__lab = lab; c.__k = 0;
        fill.style.transform = 'scaleY(0)';
        st.colsEl.append(c);
        st.cols.set(id, c);
      }
      c.classList.remove('is-gone');
      c.__i = i;
      const k = b.v == null ? 0 : K(b.v / top);
      c.__k = k;
      c.style.width = `${100 / n}%`;
      const place = () => {
        c.style.transform = `translateX(${i * 100}%)`;
        c.__fill.style.transform = `scaleY(${b.v == null ? 0 : Math.max(k, 0.006)})`;
        c.__lab.style.transform = `translateY(${-k * st.ph}px)`;
      };
      if (fresh || resize) { c.style.transition = 'none'; c.style.transform = `translateX(${i * 100}%)`; void c.offsetWidth; c.style.transition = ''; }
      if (fresh && !REDUCED()) requestAnimationFrame(() => requestAnimationFrame(place)); else place();
      c.classList.toggle('is-hl', !!b.hl);
      c.__lab.textContent = showLabels && b.v != null ? f(b.v) : '';
    });
    for (const [id, c] of st.cols) {
      if (keep.has(id)) continue;
      st.cols.delete(id);
      c.classList.add('is-gone');
      c.__fill.style.transform = 'scaleY(0)';
      setTimeout(() => c.remove(), REDUCED() ? 0 : 420);
    }
    // x labels
    const show = thinLabels(set.bars, st.width || 600, set.axis === 'year' ? 40 : 64);
    st.xEl.replaceChildren(...set.bars.map((b, i) => h('span', {
      class: 'bc-xl', style: `width:${100 / n}%;transform:translateX(${i * 100}%)`, text: show[i] || n <= 8 ? (b.label ?? String(b.x)) : '',
    })));
    st.plot.setAttribute('aria-label', `${set.label || ''}: ${set.bars.map((b) => `${b.label ?? b.x} ${b.v == null ? 'none' : f(b.v)}`).join(', ')}`);
    const key = set.ref && set.ref.v != null && set.ref.label ? h('span', { class: 'bc-key', text: set.ref.label }) : null;
    st.foot.replaceChildren(...(key ? [key] : []), set.foot || '');
    st.foot.hidden = !set.foot && !key;
  }

  return {
    update(d) {
      if (!st) mount(d); else st.hd.set(d.head);
      st.height = d.height || 260;
      const keys = d.sets.map((s) => s.key).join('|');
      const changed = keys !== st.sets.map((s) => s.key).join('|');
      st.sets = d.sets;
      if (!st.sets.some((s) => s.key === st.key)) st.key = d.set || d.sets[0].key;
      if (changed) {
        st.tabsEl.replaceChildren();
        st.tabsEl.hidden = d.sets.length < 2;
        if (d.sets.length > 1) {
          st.tabsApi = tabs(st.tabsEl, { options: d.sets.map((s) => ({ value: s.key, label: s.label })), value: st.key,
            label: d.head?.title?.[0] || 'Measure', onChange: (v) => { st.key = v; render(); hover(-1); } });
        }
      }
      render();
    },
  };
}

/* ----------------------------------------------------------------- lines
   Lines over seasons, one or more series, switchable sets. On first view the
   lines draw on; on a change the points glide to their new heights (an
   ease-out tween of the SVG path, 520 ms, interrupted from where it is). */
const ROLE = { a: 'var(--accent)', b: 'var(--ink)', c: 'var(--ink-3)', muted: '#55565c' };
export function linesChart(root) {
  let st;
  function mount(d) {
    st = { key: null, sets: [], w: 0, h: 300, paths: new Map(), anim: 0 };
    st.tabsEl = h('div');
    st.hd = head(root, d, st.tabsEl);
    st.legend = h('ul', { class: 'lc-legend' });
    st.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    st.svg.setAttribute('class', 'lc-svg');
    st.box = h('div', { class: 'lc', role: 'img' }, st.svg);
    st.foot = h('p', { class: 'bc-foot' });
    root.append(st.legend, st.box, st.foot);
    st.tip = tooltip(root);
    st.box.addEventListener('pointermove', (e) => hover(e));
    st.box.addEventListener('pointerdown', (e) => hover(e));
    st.box.addEventListener('pointerleave', () => { st.tip.hide(); st.cross?.setAttribute('opacity', '0'); });
    onWidth(st.box, (w) => { st.w = w; draw(true); });
    new IntersectionObserver(([e], o) => { if (e.isIntersecting) { o.disconnect(); st.seen = true; draw(); } }, { threshold: 0.25 }).observe(st.box);
  }
  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, a = {}) => { const x = document.createElementNS(NS, tag); for (const k in a) x.setAttribute(k, a[k]); return x; };
  const current = () => st.sets.find((s) => s.key === st.key) || st.sets[0];
  const PAD = { l: 44, r: 16, t: 16, b: 30 };

  function scales(set) {
    const xs = [...new Set(set.series.flatMap((s) => s.pts.map((p) => p[0])))].sort((a, b) => a - b);
    const ys = set.series.flatMap((s) => s.pts.map((p) => p[1])).filter((v) => v != null);
    let lo = Math.min(...ys), hi = Math.max(...ys);
    if (set.zero) lo = 0;
    const pad = (hi - lo || hi || 1) * 0.12;
    const floor = set.zero || lo >= 0 ? 0 : -Infinity;   // never a negative axis for values that cannot be negative
    const nt = niceTicks(Math.max(floor, lo - pad), hi + pad, 4);
    const step = nt.step;
    // the domain ends on whole steps outside the data, so no point is clipped
    const y0 = Math.max(floor, Math.floor((lo - pad) / step) * step), y1 = Math.ceil((hi + pad) / step) * step;
    const ticks = [];
    for (let t = y0; t <= y1 + 1e-9; t += step) ticks.push(+t.toFixed(10));
    const iw = st.w - PAD.l - PAD.r, ih = st.h - PAD.t - PAD.b;
    const x0 = xs[0], x1 = xs[xs.length - 1];
    const X = (x) => PAD.l + (x1 === x0 ? iw / 2 : ((x - x0) / (x1 - x0)) * iw);
    const Y = (y) => PAD.t + ih - ((y - y0) / (y1 - y0 || 1)) * ih;
    return { xs, ticks, step, X, Y, ih };
  }

  function draw(instant = false) {
    const set = current();
    if (!set || !st.w) return;
    st.h = st.w < 560 ? 240 : (st.height || 300);
    st.svg.setAttribute('viewBox', `0 0 ${st.w} ${st.h}`);
    st.svg.setAttribute('width', st.w); st.svg.setAttribute('height', st.h);
    const sc = scales(set);
    st.sc = sc;
    const f = fmt(digitsOf(sc.step));
    // axes (redrawn: cheap, a few nodes)
    let axes = st.svg.querySelector('.lc-axes');
    if (axes) axes.remove();
    axes = el('g', { class: 'lc-axes' });
    for (const t of sc.ticks) {
      const y = sc.Y(t);
      axes.append(el('line', { x1: PAD.l, x2: st.w - PAD.r, y1: y, y2: y, class: 'lc-grid' }));
      const tx = el('text', { x: PAD.l - 8, y: y + 4, class: 'lc-tick', 'text-anchor': 'end' }); tx.textContent = f(t); axes.append(tx);
    }
    const show = thinLabels(sc.xs, st.w - PAD.l - PAD.r, 44);
    sc.xs.forEach((x, i) => {
      if (!show[i]) return;
      const tx = el('text', { x: sc.X(x), y: st.h - 8, class: 'lc-tick', 'text-anchor': 'middle' }); tx.textContent = String(x); axes.append(tx);
    });
    st.svg.prepend(axes);
    if (!st.cross) { st.cross = el('line', { class: 'lc-cross', opacity: 0, y1: PAD.t, y2: st.h - PAD.b }); st.svg.append(st.cross); }
    st.cross.setAttribute('y2', st.h - PAD.b);
    // series
    const keep = new Set();
    const targets = [];
    for (const s of set.series) {
      keep.add(s.name);
      let g = st.paths.get(s.name);
      if (!g) {
        const path = el('path', { class: 'lc-line', fill: 'none' });
        const dots = el('g', { class: 'lc-dots' });
        const grp = el('g', { class: 'lc-series' }); grp.append(path, dots);
        st.svg.insertBefore(grp, st.cross);
        g = { grp, path, dots, pts: null };
        st.paths.set(s.name, g);
      }
      g.grp.style.setProperty('--c', ROLE[s.role] || s.color || 'var(--ink-2)');
      g.grp.classList.toggle('is-dash', !!s.dash);
      const to = s.pts.filter((p) => p[1] != null).map((p) => [sc.X(p[0]), sc.Y(p[1]), p[0], p[1]]);
      targets.push([g, to]);
    }
    for (const [name, g] of st.paths) if (!keep.has(name)) { g.grp.remove(); st.paths.delete(name); }
    st.legend.replaceChildren(...set.series.map((s) => h('li', { style: `--c:${ROLE[s.role] || s.color || 'var(--ink-2)'}`, class: s.dash ? 'is-dash' : '' },
      h('i', { 'aria-hidden': 'true' }), s.name)));
    st.box.setAttribute('aria-label', `${set.label || ''}. ${set.series.map((s) => `${s.name}: ${s.pts.map((p) => `${p[0]} ${p[1] == null ? 'none' : fmt(set.digits ?? 2)(p[1])}`).join(', ')}`).join('. ')}`);
    st.foot.textContent = set.foot || ''; st.foot.hidden = !set.foot;
    if (!st.seen && !instant) return;
    tween(targets, instant || REDUCED());
  }

  const toD = (pts) => pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join('');
  function paint(g, pts) {
    g.path.setAttribute('d', toD(pts));
    const dots = g.dots.children;
    while (dots.length > pts.length) dots[dots.length - 1].remove();
    pts.forEach((p, i) => {
      const c = dots[i] || g.dots.appendChild(el('circle', { r: 3.5, class: 'lc-dot' }));
      c.setAttribute('cx', p[0].toFixed(1)); c.setAttribute('cy', p[1].toFixed(1));
    });
  }
  function tween(targets, instant) {
    cancelAnimationFrame(st.anim);
    const from = targets.map(([g, to]) => (g.shown && g.shown.length === to.length ? g.shown.map((p) => [...p]) : null));
    const drawOn = targets.filter(([g], i) => !from[i]);
    for (const [g, to] of drawOn) {
      paint(g, to); g.shown = to.map((p) => [...p]);
      if (instant) continue;
      const len = g.path.getTotalLength();
      g.path.style.transition = 'none';
      g.path.style.strokeDasharray = `${len}`; g.path.style.strokeDashoffset = `${len}`;
      void g.path.getBoundingClientRect();
      g.path.style.transition = 'stroke-dashoffset 900ms cubic-bezier(.16,1,.3,1)';
      g.path.style.strokeDashoffset = '0';
      setTimeout(() => { g.path.style.strokeDasharray = ''; g.path.style.strokeDashoffset = ''; g.path.style.transition = ''; }, 950);
      g.dots.animate?.([{ opacity: 0 }, { opacity: 1 }], { duration: 400, delay: 500, fill: 'backwards' });
    }
    const moving = targets.filter((_, i) => from[i]).map(([g, to], j) => [g, from[targets.findIndex((t) => t[0] === g)], to]);
    if (!moving.length) return;
    if (instant) { for (const [g, , to] of moving) { paint(g, to); g.shown = to.map((p) => [...p]); } return; }
    const t0 = performance.now(), D = 520;
    const ease = (t) => 1 - (1 - t) ** 3;
    const step = (now) => {
      const k = ease(Math.min(1, (now - t0) / D));
      for (const [g, a, b] of moving) {
        const cur = b.map((p, i) => [a[i][0] + (p[0] - a[i][0]) * k, a[i][1] + (p[1] - a[i][1]) * k, p[2], p[3]]);
        paint(g, cur); g.shown = cur;
      }
      if (k < 1) st.anim = requestAnimationFrame(step);
    };
    st.anim = requestAnimationFrame(step);
  }

  function hover(e) {
    const set = current(); const sc = st.sc;
    if (!set || !sc) return;
    const r = st.box.getBoundingClientRect();
    const x = e.clientX - r.left;
    let best = sc.xs[0], d0 = Infinity;
    for (const v of sc.xs) { const dd = Math.abs(sc.X(v) - x); if (dd < d0) { d0 = dd; best = v; } }
    const px = sc.X(best);
    st.cross.setAttribute('x1', px); st.cross.setAttribute('x2', px); st.cross.setAttribute('opacity', '1');
    const f = fmt(set.digits ?? 2);
    const rows = set.series.map((s) => { const p = s.pts.find((q) => q[0] === best); return `${s.name}: ${p && p[1] != null ? f(p[1]) : '–'}${set.unit ? ` ${set.unit}` : ''}`; });
    const rr = root.getBoundingClientRect();
    st.tip.show(tipLines(String(best), rows), r.left - rr.left + px, r.top - rr.top + PAD.t);
  }

  return {
    update(d) {
      if (!st) mount(d); else st.hd.set(d.head);
      st.height = d.height || 300;
      const keys = d.sets.map((s) => s.key).join('|');
      const changed = keys !== st.sets.map((s) => s.key).join('|');
      st.sets = d.sets;
      if (!st.sets.some((s) => s.key === st.key)) st.key = d.set || d.sets[0].key;
      if (changed) {
        st.tabsEl.replaceChildren(); st.tabsEl.hidden = d.sets.length < 2;
        if (d.sets.length > 1) tabs(st.tabsEl, { options: d.sets.map((s) => ({ value: s.key, label: s.label })), value: st.key, label: 'Measure', onChange: (v) => { st.key = v; draw(); } });
      }
      draw();
    },
  };
}

/* --------------------------------------------------------------- scatter
   Every player on two measures. Dots are positioned by transform; choosing a
   new measure makes every dot glide to its new place (spring curve), so the
   eye can follow a player across axes. Search lights the matches and offers
   them as links into the player's profile; hover or tap any dot for its
   figures, click to open the profile. */
export function scatter(root, fire) {
  let st;
  const PAD = { l: 52, r: 18, t: 18, b: 40 };
  function mount(d) {
    st = { dots: new Map(), w: 0, hh: 520, q: '' };
    st.xPick = h('div'); st.yPick = h('div');
    st.search = h('input', { type: 'search', class: 'sc-search', placeholder: 'Find a player on the chart', 'aria-label': 'Find a player on the chart', autocomplete: 'off' });
    st.found = h('ul', { class: 'sc-found', 'aria-label': 'Matching players' });
    st.hd = head(root, d, st.xPick, st.yPick);
    st.plot = h('div', { class: 'sp-plot' });
    st.grid = h('div', { class: 'sp-grid', 'aria-hidden': 'true' });
    st.layer = h('div', { class: 'sp-layer' });
    st.labels = h('div', { class: 'sp-labels', 'aria-hidden': 'true' });
    st.medX = h('span', { class: 'sp-med sp-med-x', 'aria-hidden': 'true' });
    st.medY = h('span', { class: 'sp-med sp-med-y', 'aria-hidden': 'true' });
    st.xTitle = h('span', { class: 'sp-axis sp-axis-x' });
    st.yTitle = h('span', { class: 'sp-axis sp-axis-y' });
    st.plot.append(st.grid, st.medX, st.medY, st.layer, st.labels, st.xTitle, st.yTitle);
    if (d.search !== false) root.append(h('div', { class: 'sp-find' }, st.search, st.found));
    root.append(st.plot);
    st.foot = h('p', { class: 'bc-foot' });
    root.append(st.foot);
    st.tip = tooltip(root);
    st.search.addEventListener('input', () => { st.q = st.search.value.trim().toLowerCase(); light(); });
    st.search.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { const m = matches()[0]; if (m && st.open) fire({ type: 'player', id: m.id }); }
    });
    const near = (e) => {
      const r = st.plot.getBoundingClientRect();
      const x = e.clientX - r.left, y = e.clientY - r.top;
      let best = null, bd = 400;
      for (const p of st.pts) {
        if (p.px == null) continue;
        const dd = (p.px - x) ** 2 + (p.py - y) ** 2;
        if (dd < bd) { bd = dd; best = p; }
      }
      return best;
    };
    st.plot.addEventListener('pointermove', (e) => hover(near(e)));
    st.plot.addEventListener('pointerleave', () => hover(null));
    st.plot.addEventListener('click', (e) => { const p = near(e); if (p && st.open) fire({ type: 'player', id: p.id }); else hover(p); });
    onWidth(st.plot, (w) => { st.w = w; layout(true); });
  }
  const axis = (k) => st.axes.find((a) => a.key === k) || st.axes[0];
  const matches = () => (st.q.length < 2 ? [] : st.pts.filter((p) => p.name.toLowerCase().includes(st.q)).slice(0, 6));

  function light() {
    const m = new Set(matches().map((p) => p.id));
    root.classList.toggle('is-searching', st.q.length >= 2);
    for (const p of st.pts) p.el.classList.toggle('is-match', m.has(p.id));
    st.found.replaceChildren(...matches().map((p) => h('li', {}, h('button', { type: 'button', class: 'sc-hit', text: p.name,
      onclick: () => st.open && fire({ type: 'player', id: p.id }), onmouseenter: () => hover(p), onfocus: () => hover(p) }))));
  }

  function hover(p) {
    for (const q of st.pts) q.el.classList.toggle('is-on', q === p);
    if (!p) { st.tip.hide(); return; }
    const ax = axis(st.x), ay = axis(st.y);
    const pr = st.plot.getBoundingClientRect(), rr = root.getBoundingClientRect();
    st.tip.show(tipLines(p.name, [`${ax.label} ${fmt(ax.digits ?? 1)(p.v[ax.key])}`, `${ay.label} ${fmt(ay.digits ?? 1)(p.v[ay.key])}`,
      ...(p.sub ? [p.sub] : []), ...(st.open ? ['Click to open the profile'] : [])]), pr.left - rr.left + p.px, pr.top - rr.top + p.py - 10);
  }

  function layout(resize = false) {
    if (!st.w || !st.pts) return;
    const narrow = st.w < 560;
    st.hh = narrow ? 380 : st.height;
    st.plot.style.height = `${st.hh}px`;
    const ax = axis(st.x), ay = axis(st.y);
    const xs = st.pts.map((p) => p.v[ax.key]).filter((v) => v != null);
    const ys = st.pts.map((p) => p.v[ay.key]).filter((v) => v != null);
    const range = (vs) => { const lo = Math.min(...vs), hi = Math.max(...vs); const pad = (hi - lo || 1) * 0.05; return niceTicks(lo - pad, hi + pad, narrow ? 3 : 5); };
    const tx = range(xs), ty = range(ys);
    const x0 = Math.min(tx.ticks[0], Math.min(...xs)), x1 = Math.max(tx.ticks.at(-1), Math.max(...xs));
    const y0 = Math.min(ty.ticks[0], Math.min(...ys)), y1 = Math.max(ty.ticks.at(-1), Math.max(...ys));
    const iw = st.w - PAD.l - PAD.r, ih = st.hh - PAD.t - PAD.b;
    const X = (v) => PAD.l + ((v - x0) / (x1 - x0 || 1)) * iw;
    const Y = (v) => PAD.t + ih - ((v - y0) / (y1 - y0 || 1)) * ih;
    const fx = fmt(digitsOf(tx.step)), fy = fmt(digitsOf(ty.step));
    st.grid.replaceChildren(
      ...ty.ticks.filter((t) => t >= y0 && t <= y1).map((t) => h('span', { class: 'sp-gy', style: `transform:translateY(${Y(t)}px)` }, h('i', { text: fy(t) }))),
      ...tx.ticks.filter((t) => t >= x0 && t <= x1).map((t) => h('span', { class: 'sp-gx', style: `transform:translateX(${X(t)}px)` }, h('i', { text: fx(t) }))));
    const med = (vs) => { const s = [...vs].sort((a, b) => a - b); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
    st.medX.style.transform = `translateX(${X(med(xs))}px)`;
    st.medY.style.transform = `translateY(${Y(med(ys))}px)`;
    st.medX.hidden = st.medY.hidden = !st.medians;
    st.xTitle.textContent = ax.label + (ax.lower ? ' (lower is better)' : '');
    st.yTitle.textContent = ay.label + (ay.lower ? ' (lower is better)' : '');
    const lab = [];
    for (const p of st.pts) {
      const vx = p.v[ax.key], vy = p.v[ay.key];
      p.el.hidden = vx == null || vy == null;
      if (p.el.hidden) { p.px = null; continue; }
      p.px = X(vx); p.py = Y(vy);
      if (resize) { p.el.style.transition = 'none'; }
      p.el.style.transform = `translate3d(${p.px}px, ${p.py}px, 0)`;
      if (resize) { void p.el.offsetWidth; p.el.style.transition = ''; }
      if (st.hl.has(p.id)) lab.push(h('span', { class: 'sp-label', style: `transform:translate3d(${p.px}px, ${p.py}px, 0)`, text: p.name }));
    }
    st.labels.replaceChildren(...lab);
    st.plot.setAttribute('aria-label', `${st.pts.length} players. ${ay.label} against ${ax.label}. Highlighted: ${st.pts.filter((p) => st.hl.has(p.id)).map((p) => `${p.name} ${fmt(ax.digits ?? 1)(p.v[ax.key])}, ${fmt(ay.digits ?? 1)(p.v[ay.key])}`).join('; ')}`);
  }

  return {
    update(d) {
      if (!st) mount(d); else st.hd.set(d.head);
      st.height = d.height || 520; st.open = !!d.open; st.medians = d.medians !== false;
      st.axes = d.axes; st.hl = new Set(d.hl || []);
      const axesSig = d.axes.map((a) => a.key).join('|');
      if (axesSig !== st.axesSig) {
        st.axesSig = axesSig;
        if (!d.axes.some((a) => a.key === st.x)) st.x = d.x;
        if (!d.axes.some((a) => a.key === st.y)) st.y = d.y;
        const opts = d.axes.map((a) => ({ value: a.key, label: a.label }));
        st.xPick.replaceChildren(select('Across', opts, st.x, (v) => { st.x = v; layout(); }));
        st.yPick.replaceChildren(select('Up', opts, st.y, (v) => { st.y = v; layout(); }));
      }
      if (d.pick === false) { st.x = d.x; st.y = d.y; }
      st.xPick.hidden = st.yPick.hidden = d.pick === false;
      const keep = new Set();
      st.pts = d.points.map((p) => {
        keep.add(p.id);
        let el = st.dots.get(p.id);
        if (!el) { el = h('span', { class: 'sd' }); st.layer.append(el); st.dots.set(p.id, el); el.style.opacity = '0'; requestAnimationFrame(() => { el.style.opacity = ''; }); }
        el.classList.toggle('is-hl', st.hl.has(p.id));
        return { ...p, el };
      });
      // players who no longer qualify fade where they stand, then leave
      for (const [id, el] of st.dots) if (!keep.has(id)) { st.dots.delete(id); el.style.opacity = '0'; setTimeout(() => el.remove(), REDUCED() ? 0 : 320); }
      st.foot.textContent = d.foot || ''; st.foot.hidden = !d.foot;
      layout();
      light();
    },
  };
}

/* ------------------------------------------------------------------ heat
   A grid of cells. Sequential: one hue (the accent) whose strength carries
   the value. Diverging: accent above the centre, slate below. Cell strength
   changes as an opacity transition. */
export function heat(root) {
  let st;
  return {
    update(d) {
      if (!st) {
        st = {};
        st.hd = head(root, d);
        st.grid = h('div', { class: 'hm', role: 'table' });
        st.foot = h('p', { class: 'bc-foot' });
        root.append(h('div', { class: 'hm-scroll' }, st.grid), st.foot);
        st.tip = tooltip(root);
      } else st.hd.set(d.head);
      const sig = `${d.cols.join('|')}#${d.rows.map((r) => r.label).join('|')}`;
      st.grid.style.setProperty('--cols', d.cols.length);
      if (sig !== st.sig) {
        st.sig = sig;
        st.cells = [];
        const headRow = h('div', { class: 'hm-row hm-headrow', role: 'row' }, h('span', { class: 'hm-corner', role: 'columnheader' }),
          ...d.cols.map((c) => h('span', { class: 'hm-col', role: 'columnheader', text: c })));
        const rows = d.rows.map((r, ri) => h('div', { class: 'hm-row', role: 'row' }, h('span', { class: 'hm-rowhead', role: 'rowheader', text: r.label }),
          ...d.cols.map((_, ci) => {
            const fill = h('span', { class: 'hm-fill' });
            const txt = h('span', { class: 'hm-txt' });
            const cell = h('span', { class: 'hm-cell', role: 'cell', tabindex: '-1' }, fill, txt);
            cell.addEventListener('pointerenter', () => tip(ri, ci, cell));
            cell.addEventListener('pointerleave', () => st.tip.hide());
            cell.addEventListener('pointerdown', () => tip(ri, ci, cell));
            st.cells.push({ ri, ci, cell, fill, txt });
            return cell;
          })));
        st.grid.replaceChildren(headRow, ...rows);
      }
      st.d = d;
      for (const c of st.cells) {
        const v = d.rows[c.ri].cells[c.ci];
        c.cell.classList.toggle('is-empty', !v);
        if (!v) { c.fill.style.opacity = '0'; c.txt.textContent = ''; c.cell.setAttribute('aria-label', 'no data'); continue; }
        const k = Math.min(1, Math.abs(v.v));
        c.fill.classList.toggle('is-neg', v.v < 0);
        c.fill.style.opacity = String(0.12 + 0.88 * k);
        c.cell.classList.toggle('is-strong', v.v > 0.55);
        c.txt.textContent = v.text;
        c.cell.setAttribute('aria-label', v.tip || v.text);
      }
      st.foot.textContent = d.foot || ''; st.foot.hidden = !d.foot;
      function tip(ri, ci, cell) {
        const v = st.d.rows[ri].cells[ci];
        if (!v) { st.tip.hide(); return; }
        const cr = cell.getBoundingClientRect(), rr = root.getBoundingClientRect();
        st.tip.show(tipLines(`${st.d.rows[ri].label}, ${st.d.cols[ci]}`, [v.tip || v.text]), cr.left - rr.left + cr.width / 2, cr.top - rr.top - 6);
      }
    },
  };
}

/* ------------------------------------------------------------------ band
   One bar split into parts (how a set of balls went): each part is a full
   width layer moved and scaled by transform, so a change re-proportions it
   without layout. The legend gives count and share. */
export function band(root) {
  let st;
  return {
    update(d) {
      if (!st) {
        st = {};
        st.hd = head(root, d);
        st.bar = h('div', { class: 'bd', role: 'img' });
        st.legend = h('dl', { class: 'bd-legend' });
        root.append(st.bar, st.legend);
      } else st.hd.set(d.head);
      const total = d.segs.reduce((a, s) => a + (s.v || 0), 0) || 1;
      if (!st.segs || st.segs.length !== d.segs.length) {
        st.segs = d.segs.map((s) => { const e = h('span', { class: 'bd-seg' }); e.style.transform = 'translateX(0) scaleX(0)'; return e; });
        st.bar.replaceChildren(...st.segs);
      }
      let off = 0;
      const f = fmt(0), p = fmt(1);
      d.segs.forEach((s, i) => {
        const w = (s.v || 0) / total;
        const e = st.segs[i];
        e.dataset.tone = s.tone || 'muted';
        const tr = `translateX(${off * 100}%) scaleX(${w})`;
        if (!st.seen && !REDUCED()) requestAnimationFrame(() => requestAnimationFrame(() => { e.style.transform = tr; }));
        else e.style.transform = tr;
        off += w;
      });
      st.seen = true;
      st.legend.replaceChildren(...d.segs.map((s) => h('div', { 'data-tone': s.tone || 'muted' },
        h('dt', {}, h('i', { 'aria-hidden': 'true' }), s.label),
        h('dd', {}, h('b', { text: f(s.v || 0) }), ` ${d.unit || ''}`, h('span', { text: `${p((100 * (s.v || 0)) / total)}%` })))));
      st.bar.setAttribute('aria-label', d.segs.map((s) => `${s.label} ${f(s.v || 0)}`).join(', '));
    },
  };
}

/* ----------------------------------------------------------------- share
   Part of a whole as ranked horizontal bars of percentages. */
export function share(root) {
  let st;
  return {
    update(d) {
      if (!st) { st = {}; st.hd = head(root, d); st.list = h('ol', { class: 'sh' }); st.foot = h('p', { class: 'bc-foot' }); root.append(st.list, st.foot); st.rows = new Map(); }
      else st.hd.set(d.head);
      const total = d.rows.reduce((a, r) => a + r.v, 0) || 1;
      const top = Math.max(...d.rows.map((r) => r.v), 1);
      const p = fmt(0), f = fmt(0);
      const keep = new Set();
      d.rows.forEach((r, i) => {
        keep.add(r.label);
        let row = st.rows.get(r.label);
        if (!row) {
          const fill = h('span', { class: 'sh-fill' }); fill.style.transform = 'scaleX(0)';
          row = h('li', { class: 'sh-row' }, h('span', { class: 'sh-label', text: r.label }), h('span', { class: 'sh-track' }, fill), h('span', { class: 'sh-val' }));
          row.__fill = fill;
          st.rows.set(r.label, row);
        }
        st.list.append(row);   // keeps the ranked order
        row.classList.toggle('is-lead', i === 0);
        const k = r.v / top;
        requestAnimationFrame(() => { row.__fill.style.transform = `scaleX(${k})`; });
        row.lastChild.replaceChildren(h('b', { text: `${p((100 * r.v) / total)}%` }), h('span', { text: f(r.v) }));
      });
      for (const [k, row] of st.rows) if (!keep.has(k)) { row.remove(); st.rows.delete(k); }
      st.foot.textContent = d.foot || ''; st.foot.hidden = !d.foot;
    },
  };
}

/* ----------------------------------------------------------------- range
   Forecasts with their 80% range: a band from low to high and a mark at the
   forecast, on one shared scale so two players read against each other. */
export function range(root) {
  let st;
  return {
    update(d) {
      if (!st) { st = {}; st.hd = head(root, d); st.list = h('div', { class: 'rg' }); st.foot = h('p', { class: 'bc-foot' }); root.append(st.list, st.foot); }
      else st.hd.set(d.head);
      const top = niceMax(Math.max(...d.rows.map((r) => r.hi ?? r.v ?? 0)) * 1.05);
      const f = fmt(d.digits || 0);
      if (!st.rows || st.rows.length !== d.rows.length) {
        st.rows = d.rows.map(() => {
          const bandEl = h('span', { class: 'rg-band' }); bandEl.style.transform = 'translateX(0) scaleX(0)';
          const mark = h('span', { class: 'rg-mark' });
          const name = h('span', { class: 'rg-name' });
          const val = h('span', { class: 'rg-val' });
          const lo = h('span', { class: 'rg-lo' }, h('i')), hi = h('span', { class: 'rg-hi' }, h('i'));
          const row = h('div', { class: 'rg-row' }, h('div', { class: 'rg-words' }, name, val), h('div', { class: 'rg-track' }, bandEl, mark, lo, hi));
          return { row, bandEl, mark, name, val, lo, hi, c: new Counter(val, f) };
        });
        st.list.replaceChildren(...st.rows.map((r) => r.row));
      }
      d.rows.forEach((r, i) => {
        const e = st.rows[i];
        e.row.dataset.role = r.role || 'a';
        e.name.textContent = r.name;
        e.c.format = f; e.c.to(r.v);
        const a = (r.lo ?? r.v) / top, b = (r.hi ?? r.v) / top;
        requestAnimationFrame(() => {
          e.bandEl.style.transform = `translateX(${a * 100}%) scaleX(${Math.max(0.002, b - a)})`;
          e.mark.style.transform = `translateX(${(r.v / top) * 100}%)`;
          e.lo.style.transform = `translateX(${a * 100}%)`; e.hi.style.transform = `translateX(${b * 100}%)`;
        });
        e.lo.firstChild.textContent = r.lo != null ? f(r.lo) : ''; e.hi.firstChild.textContent = r.hi != null ? f(r.hi) : '';
        e.row.setAttribute('aria-label', `${r.name}: forecast ${f(r.v)} ${d.unit || ''}${r.lo != null ? `, 80% range ${f(r.lo)} to ${f(r.hi)}` : ''}`);
      });
      st.foot.textContent = d.foot || ''; st.foot.hidden = !d.foot;
    },
  };
}
