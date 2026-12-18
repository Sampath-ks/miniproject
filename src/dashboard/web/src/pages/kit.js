/* Shared pieces for the analysis-page blocks: number formats, nice scales,
   masked display lines, the once-per-session heading reveal, a tooltip and a
   swap for text that changes (a player's name).

   Motion rules used everywhere (see docs/frontend-rebuild/PHASE2_REVIEW.md):
   - transform and opacity only; transitions use the spring curve --spring so a
     new target set mid-flight continues from what is on screen;
   - user-triggered changes animate, scrolling only ever reveals a heading once;
   - under prefers-reduced-motion nothing moves, values simply change. */

const FORMATS = new Map();
export function fmt(digits = 0) {
  if (!FORMATS.has(digits)) {
    const nf = new Intl.NumberFormat('en-GB', { minimumFractionDigits: digits, maximumFractionDigits: digits });
    FORMATS.set(digits, (v) => (v === null || v === undefined || Number.isNaN(v) ? '–' : nf.format(v)));
  }
  return FORMATS.get(digits);
}

/* a round top for an axis: 1, 2, 2.5 or 5 times a power of ten */
export function niceMax(v) {
  if (!(v > 0)) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  for (const m of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p;
  return 10 * p;
}
export function niceTicks(lo, hi, n = 4) {
  const span = hi - lo || 1;
  const raw = span / n;
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw) || raw;
  const out = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) out.push(+t.toFixed(10));
  return { ticks: out, step };
}
export const digitsOf = (step) => (step >= 1 ? 0 : Math.min(3, Math.ceil(-Math.log10(step))));

/* display lines in masks: <span.ln><span.ln-in>text</span></span> */
export function lines(texts) {
  return texts.map((t) => h('span', { class: 'ln' }, h('span', { class: 'ln-in', text: t })));
}

/* Change the text of a masked line: the old words leave upward, the new ones
   rise from below (240 ms in, 160 ms out). A second change mid-flight cancels
   the first, so a fast run of player switches never queues. */
export function swapText(inner, text) {
  if (inner.textContent === text) return;
  inner.getAnimations().forEach((a) => a.cancel());
  if (REDUCED() || !inner.isConnected) { inner.textContent = text; return; }
  const out = inner.animate([{ transform: 'none' }, { transform: 'translateY(-105%)' }],
    { duration: 160, easing: 'cubic-bezier(.4,0,1,1)', fill: 'forwards' });
  out.onfinish = () => {
    inner.textContent = text;
    out.cancel();
    inner.animate([{ transform: 'translateY(105%)' }, { transform: 'none' }],
      { duration: 340, easing: 'cubic-bezier(.16,1,.3,1)' });
  };
}

/* Set a block's masked heading lines, swapping when the words change. */
export function setLines(container, texts) {
  const cur = [...container.querySelectorAll(':scope > .ln')];
  if (cur.length !== texts.length) { container.replaceChildren(...lines(texts)); return; }
  cur.forEach((ln, i) => swapText(ln.firstChild, texts[i]));
}

/* Headings rise out of their masks the first time they scroll into view,
   once per browser session (ids are stable per page). Nothing runs per scroll
   frame: an IntersectionObserver adds a class, the compositor plays it. */
const RV = 'pg:rv';
const seen = () => { try { return new Set(JSON.parse(sessionStorage.getItem(RV)) || []); } catch { return new Set(); } };
let io = null;
export function reveal(el, id) {
  if (REDUCED() || !id) return;
  const s = seen();
  if (s.has(id)) return;
  el.classList.add('rv', 'is-pending');
  el.dataset.rv = id;
  io ||= new IntersectionObserver((entries) => {
    const now = seen();
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      e.target.classList.add('is-in');
      now.add(e.target.dataset.rv);
    }
    try { sessionStorage.setItem(RV, JSON.stringify([...now])); } catch {}
  }, { rootMargin: '0px 0px -10% 0px' });
  io.observe(el);
}

/* Stop watching a block's headings once the block has left the page: the
   observer is shared and lives on, so it would otherwise keep the old page. */
export function forget(root) {
  if (io) for (const el of root.querySelectorAll('[data-rv]')) io.unobserve(el);
}

/* A block heading: condensed display lines plus one plain sentence. */
export function head(root, data, ...controls) {
  const t = h('h2', { class: 'sec-title' });
  const note = h('p', { class: 'sec-note' });
  const ctrl = h('div', { class: 'sec-ctrl' }, ...controls);
  const el = h('header', { class: 'sec-head' }, h('div', { class: 'sec-words' }, t, note), ctrl);
  root.append(el);
  const api = {
    el, ctrl,
    set(hd) {
      el.hidden = !hd;
      if (!hd) return;
      setLines(t, Array.isArray(hd.title) ? hd.title : [hd.title]);
      note.textContent = hd.note || '';
      note.hidden = !hd.note;
    },
  };
  api.set(data.head);
  if (data.head && data.uid) reveal(t, data.uid);
  return api;
}

/* One tooltip per block, moved with transform only. */
export function tooltip(root) {
  const el = h('div', { class: 'tip', role: 'status', 'aria-live': 'polite' });
  root.append(el);
  return {
    show(html, x, y) {
      el.replaceChildren(...html);
      el.classList.add('is-on');
      const w = el.offsetWidth, rw = root.clientWidth;
      const left = Math.max(0, Math.min(rw - w, x - w / 2));
      el.style.transform = `translate3d(${left}px, ${y}px, 0) translateY(-100%)`;
    },
    hide() { el.classList.remove('is-on'); },
  };
}

/* Year labels that never touch: keep first and last, thin the rest. */
export function thinLabels(labels, width, min = 44) {
  const n = labels.length;
  if (!n) return [];
  const every = Math.max(1, Math.ceil((n * min) / Math.max(1, width)));
  return labels.map((_, i) => i === 0 || i === n - 1 || (i % every === 0 && i < n - every / 2 && i > every / 2 - 1));
}

/* call fn whenever the element's width changes (fonts, rotation, resize) */
export function onWidth(el, fn) {
  let w = 0;
  new ResizeObserver(([e]) => {
    const nw = Math.round(e.contentRect.width);
    if (nw && nw !== w) { w = nw; fn(nw); }
  }).observe(el);
}

export function select(label, options, value, onChange) {
  const s = h('select', { class: 'pick', 'aria-label': label });
  for (const o of options) s.append(h('option', { value: o.value, text: o.label }));
  s.value = value;
  s.addEventListener('change', () => onChange(s.value));
  return h('label', { class: 'pick-wrap' }, h('span', { class: 'pick-label', text: label }), s);
}
