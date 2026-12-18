/* Overview page, built into ../overview.js by scripts/build_web.mjs.

   Two mounts of one Streamlit v2 component share this script:
     part "hero":  the floodlit ground, the headline, the records ticker, the
                   size of the record and the heading of the player search;
     part "board": the leaders, the trends, the latest season and the way on
                   to every analysis (board.js).
   Streamlit keeps each element across reruns and calls the default export
   again with new data, so nothing here is rebuilt or replayed on a rerun: the
   entrance plays once per browser session, values glide from what is shown.

   motion.js (REDUCED, Spring, Counter, h, segmented, tabs, fmtInt, fmtFixed)
   is prepended to the built file by ui.py and used here as globals. */

import { mountStadium } from './stadium.js';
import { renderBoard } from './board.js';
import { revealHeadings } from './reveal.js';

const INTRO = 'ov2:intro';
const seen = (k) => { try { return !!sessionStorage.getItem(k); } catch { return true; } };
const mark = (k) => { try { sessionStorage.setItem(k, '1'); } catch {} };

/* The page scrolls inside Streamlit's main pane, not the window. */
const scroller = () => document.querySelector('[data-testid="stMain"]') || document.scrollingElement;

/* ------------------------------------------------------------------ hero */
function buildHero(root, data, st) {
  const intro = !seen(INTRO) && !REDUCED();
  const stage = h('div', { class: 'stage', 'aria-hidden': 'true' });
  const lines = data.lines.map((t) => h('span', { class: 'ln' }, h('span', { class: 'ln-in', text: t })));
  st.find = h('button', { type: 'button', class: 'btn btn-primary mag', text: 'Find a player' });
  st.lead = h('button', { type: 'button', class: 'btn btn-quiet', text: 'See the leaders' });
  st.score = h('dl', { class: 'scoreline wrap' });
  const hero = h('section', { class: `hero${intro ? ' is-intro' : ''}`, 'aria-labelledby': 'ov-h1' },
    stage,
    h('div', { class: 'hero-shade', 'aria-hidden': 'true' }),
    h('div', { class: 'hero-copy wrap' },
      h('p', { class: 'kicker', text: data.kicker }),
      h('h1', { class: 'display', id: 'ov-h1', 'aria-label': data.lines.join(' ') }, lines),
      st.lede = h('p', { class: 'lede' }),
      h('div', { class: 'cta' }, st.find, st.lead)),
    st.score);
  st.cells = data.stats.map((s) => {
    const val = h('dd', { class: 'sl-val' });
    st.score.append(h('div', { class: 'sl-cell' }, h('dt', { class: 'sl-lbl', text: s.label }), val));
    return { val, counter: s.value != null ? new Counter(val, fmtInt, { response: 1.1 }) : null };
  });
  root.append(hero);
  st.hero = hero;
  st.exitEls = [hero.querySelector('.hero-copy'), st.score];

  // the ground: WebGL when the device allows; otherwise the CSS poster stays
  const mobile = matchMedia('(max-width: 699px), (pointer: coarse)').matches;
  st.stadium = mountStadium(stage, { reduced: REDUCED(), mobile, area: hero });
  const sc = scroller();
  let raf = 0;
  const onScroll = () => {
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      const r = hero.getBoundingClientRect();
      const p = -r.top / Math.max(1, r.height);
      st.stadium.setScroll(p);
      // the headline lifts away as the ground scrolls past (two style writes, transform and opacity)
      if (!REDUCED()) {
        const k = Math.min(1, Math.max(0, p));
        if (k !== st.exitK && (k < 1 || st.exitK < 1)) {
          st.exitK = k;
          const y = `translate3d(0, ${(-k * 12).toFixed(2)}vh, 0)`;
          const o = String(Math.max(0, 1 - k / 0.7).toFixed(3));
          for (const el of st.exitEls) { el.style.transform = y; el.style.opacity = o; }
        }
      }
      // the top bar is clear over the ground and turns solid once past it
      document.documentElement.classList.toggle('ci-past-hero', p > 0.82);
    });
  };
  sc.addEventListener('scroll', onScroll, { passive: true });
  // the scroller outlives this page: unhook on unmount (see the default export)
  st.unscroll = () => { sc.removeEventListener('scroll', onScroll); cancelAnimationFrame(raf); };
  onScroll();

  // magnetic primary action: follows the pointer a little, springs back on leave
  if (matchMedia('(hover: hover) and (pointer: fine)').matches && !REDUCED()) {
    const btn = st.find;
    btn.addEventListener('pointermove', (e) => {
      const r = btn.getBoundingClientRect();
      const x = (e.clientX - (r.left + r.width / 2)) * 0.22;
      const y = (e.clientY - (r.top + r.height / 2)) * 0.32;
      btn.style.setProperty('--mx', `${x.toFixed(1)}px`);
      btn.style.setProperty('--my', `${y.toFixed(1)}px`);
    });
    btn.addEventListener('pointerleave', () => { btn.style.setProperty('--mx', '0px'); btn.style.setProperty('--my', '0px'); });
  }
  st.find.addEventListener('click', () => {
    const box = document.querySelector('.st-key-ov_search');
    box?.scrollIntoView({ behavior: REDUCED() ? 'auto' : 'smooth', block: 'center' });
    // focus without a second scroll jump; the field is Streamlit's own combobox
    setTimeout(() => box?.querySelector('input')?.focus({ preventScroll: true }), REDUCED() ? 0 : 450);
  });
  st.lead.addEventListener('click', () => {
    document.querySelector('.st-key-ov_board')?.scrollIntoView({ behavior: REDUCED() ? 'auto' : 'smooth', block: 'start' });
  });

  if (intro) {
    // choreography (once per session): ground fades up from the poster, the
    // two headline lines rise out of their masks, then the support follows
    mark(INTRO);
    requestAnimationFrame(() => requestAnimationFrame(() => hero.classList.add('is-in')));
    setTimeout(() => hero.classList.remove('is-intro', 'is-in'), 1800);
  }
  st.counted = !intro;
}

function updateHero(data, st) {
  st.lede.textContent = data.lede;
  data.stats.forEach((s, i) => {
    const c = st.cells[i];
    if (!c) return;
    if (c.counter) {
      if (!st.counted) setTimeout(() => c.counter.to(s.value, { fromZero: true }), 520);
      else c.counter.to(s.value);
    } else c.val.textContent = s.text;
  });
  st.counted = true;
}

/* ------------------------------------------------------------------ ticker */
const SEAM = () => {
  // a cricket ball's seam, the separator between records (inline SVG, decorative)
  const ns = 'http://www.w3.org/2000/svg';
  const s = document.createElementNS(ns, 'svg');
  s.setAttribute('viewBox', '0 0 16 16'); s.setAttribute('class', 'seam'); s.setAttribute('aria-hidden', 'true');
  s.innerHTML = '<circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.4"/>'
    + '<path d="M5.2 2.4c1.7 3.4 1.7 7.8 0 11.2M10.8 2.4c-1.7 3.4-1.7 7.8 0 11.2" fill="none" stroke="currentColor" stroke-width="1" stroke-dasharray="1.2 1.2"/>';
  return s;
};

function tickerItem(it, live) {
  const parts = [h('span', { class: 'tk-k', text: it.k }), h('span', { class: 'tk-who', text: it.who }),
    h('span', { class: 'tk-v', text: it.v }), it.unit ? h('span', { class: 'tk-u', text: it.unit }) : null];
  // the visible copy is the accessible one; its clone is aria-hidden and not focusable
  const body = it.id != null && live
    ? h('button', { type: 'button', class: 'tk-item', 'data-id': it.id,
      'aria-label': `${it.k}: ${it.who}, ${it.v}${it.unit ? ` ${it.unit}` : ''}. Open player profile` }, parts)
    : h('span', { class: 'tk-item', 'data-id': it.id ?? '' }, parts);
  return h('li', {}, body, SEAM());
}

function buildTicker(root, data, st) {
  const T = data.ticker;
  st.tkList = h('ul', { class: 'tk-set', 'aria-label': T.label }, T.items.map((it) => tickerItem(it, true)));
  st.tkClone = h('ul', { class: 'tk-set', 'aria-hidden': 'true' }, T.items.map((it) => tickerItem(it, false)));
  st.tkTrack = h('div', { class: 'tk-track' }, st.tkList, st.tkClone);
  st.tkPause = h('button', { type: 'button', class: 'tk-pause', 'aria-pressed': 'false', 'aria-label': 'Pause the records ticker' },
    h('span', { class: 'tk-icon', 'aria-hidden': 'true' }));
  st.tk = h('section', { class: 'tk', 'aria-label': 'Records' },
    h('p', { class: 'tk-label' }, h('span', { text: T.label })),
    h('div', { class: 'tk-view' }, st.tkTrack),
    st.tkPause);
  root.append(st.tk);
  st.tkTrack.addEventListener('click', (e) => {
    const el = e.target.closest('[data-id]');
    if (el && el.dataset.id !== '') st.fire({ type: 'player', id: Number(el.dataset.id) });
  });
  st.tkPause.addEventListener('click', () => {
    const on = st.tk.classList.toggle('is-paused');
    st.tkPause.setAttribute('aria-pressed', String(on));
    st.tkPause.setAttribute('aria-label', on ? 'Play the records ticker' : 'Pause the records ticker');
  });
  // off screen it stops: no animation runs where nobody can see it
  new IntersectionObserver(([e]) => st.tk.classList.toggle('is-off', !e.isIntersecting)).observe(st.tk);
  // speed is constant (px per second), whatever the length of the records
  const size = () => {
    const w = st.tkList.scrollWidth;
    if (w) st.tk.style.setProperty('--tk-dur', `${(w / 64).toFixed(1)}s`);
  };
  new ResizeObserver(size).observe(st.tkList);
  document.fonts?.ready.then(size);
}

function updateTicker(data, st) {
  const key = JSON.stringify(data.ticker.items);
  if (key === st.tkKey) return;
  const first = st.tkKey === undefined;
  st.tkKey = key;
  if (first) return;
  st.tkList.replaceChildren(...data.ticker.items.map((it) => tickerItem(it, true)));
  st.tkClone.replaceChildren(...data.ticker.items.map((it) => tickerItem(it, false)));
  st.tkList.setAttribute('aria-label', data.ticker.label);
  st.tk.querySelector('.tk-label span').textContent = data.ticker.label;
}

/* ------------------------------------------------------------------ the size of the record */
function buildScale(root, data, st) {
  const S = data.scale;
  st.big = h('span', { class: 'sc-big' });
  st.bigCounter = new Counter(st.big, fmtInt, { response: 1.4 });
  st.comps = h('ol', { class: 'sc-comps' });
  st.yearsAxis = h('div', { class: 'sc-axis', 'aria-hidden': 'true' });
  st.scale = h('section', { class: 'sc wrap', 'aria-labelledby': 'ov-sc' },
    h('h2', { class: 'sec-title rv', id: 'ov-sc' }, S.title.map((t) => h('span', { class: 'ln' }, h('span', { class: 'ln-in', text: t })))),
    h('div', { class: 'sc-grid' },
      h('div', { class: 'sc-figure' }, st.big, st.bigNote = h('p', { class: 'sc-note' })),
      h('div', { class: 'sc-cov' }, st.comps, st.yearsAxis)));
  root.append(st.scale);
  // the record counts up and the seasons draw in once, when the section is reached
  st.scaleSeen = seen('ov2:scale') || REDUCED();
  const io = new IntersectionObserver(([e]) => {
    if (!e.isIntersecting) return;
    io.disconnect();
    mark('ov2:scale');
    st.scaleSeen = true;
    updateScale(st.data, st);
  }, { threshold: 0.35 });
  io.observe(st.scale);
}

function updateScale(data, st) {
  const S = data.scale;
  st.bigNote.textContent = S.note;
  if (st.scaleSeen) st.bigCounter.to(S.deliveries, { fromZero: !st.bigShown && !seen('ov2:scale-n') });
  if (st.scaleSeen && !st.bigShown) { st.bigShown = true; mark('ov2:scale-n'); }
  if (!st.scaleSeen && !st.big.textContent) st.big.textContent = fmtInt(0);
  const key = `${S.years[0]}-${S.years[S.years.length - 1]}-${S.comps.map((c) => c.code).join()}`;
  if (st.scKey !== key) {
    st.scKey = key;
    st.comps.replaceChildren();
    st.compRows = S.comps.map((c) => {
      const cells = S.years.map(() => h('span', { class: 'sc-cell' }));
      const row = h('li', { class: 'sc-row' },
        h('div', { class: 'sc-name' }, h('span', { class: 'sc-code', text: c.short }), h('span', { class: 'sc-full', text: c.name })),
        h('div', { class: 'sc-strip', role: 'img' }, cells),
        h('div', { class: 'sc-fig' }, h('span', { class: 'sc-m' }), h('span', { class: 'sc-span' })));
      st.comps.append(row);
      return { row, cells };
    });
    // first, last and every fifth year, never two labels side by side
    const last = S.years.length - 1;
    st.yearsAxis.replaceChildren(...S.years.map((y, i) => h('span', {
      text: i === 0 || i === last || (y % 5 === 0 && last - i > 2 && i > 2) ? String(y) : '' })));
  }
  const max = Math.max(1, ...S.comps.flatMap((c) => c.perYear.map((p) => p[1])));
  S.comps.forEach((c, i) => {
    const r = st.compRows[i];
    const by = new Map(c.perYear);
    r.row.querySelector('.sc-m').textContent = `${fmtInt(c.matches)} matches`;
    r.row.querySelector('.sc-span').textContent = c.span;
    r.row.querySelector('.sc-strip').setAttribute('aria-label',
      `${c.name}: ${fmtInt(c.matches)} matches, ${c.span}`);
    r.cells.forEach((cell, j) => {
      const n = by.get(S.years[j]) || 0;
      cell.classList.toggle('none', !n);
      cell.style.setProperty('--d', `${j * 18}ms`);
      cell.style.transform = `scaleY(${st.scaleSeen ? Math.max(n ? 0.08 : 0.03, n / max).toFixed(3) : 0.03})`;
    });
  });
}

/* ------------------------------------------------------------------ search heading */
function buildFind(root, data, st) {
  st.findHead = h('section', { class: 'fd wrap', 'aria-labelledby': 'ov-fd' },
    h('h2', { class: 'sec-title rv', id: 'ov-fd' }, h('span', { class: 'ln' }, st.findTitle = h('span', { class: 'ln-in' }))),
    st.findSub = h('p', { class: 'fd-sub' }));
  root.append(st.findHead);
}

/* ------------------------------------------------------------------ mount */
function renderTop(root, data, st) {
  st.data = data;
  if (!st.built) {
    st.built = true;
    buildHero(root, data, st);
    buildTicker(root, data, st);
    buildScale(root, data, st);
    buildFind(root, data, st);
    revealHeadings(root);
  }
  updateHero(data, st);
  updateTicker(data, st);
  updateScale(data, st);
  st.findTitle.textContent = data.find.title;
  st.findSub.textContent = data.find.sub;
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector('.ov') || (() => {
    const r = h('div', { class: `ov ov-${data.part}` });
    parentElement.append(r);
    return r;
  })();
  const st = root.__st || (root.__st = {});
  st.fire = (v) => setTriggerValue('action', { ...v, t: Date.now() });
  if (data.part === 'hero') renderTop(root, data, st);
  else renderBoard(root, data, st);
  // Streamlit calls this when the element goes. Release only once the root
  // has really left the page, so a cleanup run around a rerun keeps the scene.
  return () => setTimeout(() => {
    if (root.isConnected) return;
    st.unscroll?.(); st.unscroll = null;
    st.stadium?.destroy(); st.stadium = null;
  }, 0);
}
