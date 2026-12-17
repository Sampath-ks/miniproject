/* The lower half of the Overview: the leaders (broadcast style), how the game
   changed season by season, the latest season, and the way on to every
   analysis. Data for every competition scope arrives at once, so switching
   scope or measure happens here without a Streamlit rerun.

   Rows, fills and bars move with CSS transitions on transform/opacity timed
   by a critically damped spring curve (--spring in overview.css). They run on
   the compositor, so a busy main thread cannot stall them, and a new target
   set mid-flight continues from the current on-screen position. */

import { revealHeadings } from './reveal.js';

const STORE = 'ov:view';
const readView = () => { try { return JSON.parse(sessionStorage.getItem(STORE)) || {}; } catch { return {}; } };
const saveView = (v) => { try { sessionStorage.setItem(STORE, JSON.stringify(v)); } catch {} };

const current = (st) => st.data.byScope[st.view.scope] || st.data.byScope[st.data.scopes[0].value];
const metric = (st) => st.data.metrics.find((m) => m.value === st.view.metric) || st.data.metrics[0];
const fmtFor = (m) => (m.digits ? fmtFixed(m.digits) : fmtInt);
const title = (...lines) => lines.map((t) => h('span', { class: 'ln' }, h('span', { class: 'ln-in', text: t })));

/* ------------------------------------------------------------------ leaders */
function buildLeaders(root, st) {
  st.qual = h('p', { class: 'lb-qual' });
  st.segEl = h('div');
  st.tabsEl = h('div');
  st.spotRankN = h('span', { class: 'sp-n', text: '1', 'aria-hidden': 'true' });
  st.spotName = h('button', { type: 'button', class: 'sp-name' });
  st.spotVal = h('span', { class: 'sp-val' });
  st.spotUnit = h('span', { class: 'sp-unit' });
  st.spotFacts = h('dl', { class: 'sp-facts' });
  st.spot = h('div', { class: 'sp', 'aria-live': 'polite' },
    st.spotRankN,
    h('div', { class: 'sp-body' },
      h('p', { class: 'sp-tag', text: 'Leads' }),
      st.spotName,
      h('p', { class: 'sp-fig' }, st.spotVal, st.spotUnit),
      st.spotFacts));
  st.spotName.addEventListener('click', () => { if (st.spotId != null) st.fire({ type: 'player', id: st.spotId }); });
  st.spotCounter = new Counter(st.spotVal, fmtInt);
  st.spotFactCells = [0, 1].map(() => {
    const dd = h('dd');
    st.spotFacts.append(h('div', {}, h('dt'), dd));
    return dd;
  });
  st.list = h('ol', { class: 'lb', 'aria-label': 'Ranking, places 2 to 8' });
  // places stay put, as on a broadcast board: the names glide between them
  st.places = [2, 3, 4, 5, 6, 7, 8].map((n) => h('li', { text: String(n) }));
  st.board = h('div', { class: 'lb-wrap' }, h('ol', { class: 'lb-ranks', 'aria-hidden': 'true' }, st.places), st.list);
  st.rows = new Map();

  root.append(h('section', { class: 'ld wrap', id: 'ov-leaders', 'aria-labelledby': 'ov-ld' },
    h('div', { class: 'ld-head' },
      h('h2', { class: 'sec-title rv', id: 'ov-ld' }, title('The leaders.')),
      h('div', { class: 'ld-ctrl' }, st.segEl, st.tabsEl)),
    st.qual,
    h('div', { class: 'ld-grid' }, st.spot, st.board)));
}

function updateLeaders(st) {
  const sc = current(st);
  const m = metric(st);
  const rows = sc.leaders[m.value] || [];
  st.qual.textContent = `${sc.name}, ${st.data.span}. ${m.qual}.`;
  const lead = rows[0];
  const f = fmtFor(m);

  if (!lead) {
    st.spotName.textContent = 'No qualifying player';
    st.spotId = null; st.spotCounter.to(null); st.spotUnit.textContent = '';
    st.spotFactCells.forEach((dd) => { dd.textContent = ''; dd.previousSibling.textContent = ''; });
  } else {
    if (st.spotId !== lead.id) {
      const named = st.spotId != null;
      st.spotId = lead.id;
      st.spotName.textContent = lead.name;
      st.spotName.setAttribute('aria-label', `${lead.name}, first: open player profile`);
      // a new leader rises out of the name's mask, the way the headline did
      if (named && !REDUCED()) {
        st.spotName.animate([{ transform: 'translateY(40%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
          { duration: 420, easing: 'cubic-bezier(.23,1,.32,1)' });
      }
    }
    st.spotCounter.format = f;
    st.spotCounter.to(lead.v);
    st.spotUnit.textContent = m.unit;
    [lead.a, lead.b].forEach((pair, i) => {
      const dd = st.spotFactCells[i];
      dd.previousSibling.textContent = pair[0];
      dd.textContent = pair[1];
    });
  }

  const rest = rows.slice(1, 8);
  const max = Math.max(...rows.map((r) => r.v), 1);
  const min = m.lowerBetter ? Math.min(...rows.map((r) => r.v)) : 0;
  const seenIds = new Set();
  rest.forEach((r, i) => {
    seenIds.add(r.id);
    let row = st.rows.get(r.id);
    const isNew = !row;
    if (isNew) {
      row = makeRow(st, r);
      st.rows.set(r.id, row);
      st.list.append(row.el);
    }
    row.leaving = false;
    row.el.style.pointerEvents = '';
    row.place(i, isNew);
    row.name.textContent = r.name;
    row.btn.setAttribute('aria-label', `${i + 2}. ${r.name}, ${f(r.v)} ${m.unit}: open player profile`);
    row.counter.format = f;
    row.counter.to(r.v);
    row.sub.textContent = `${r.a[1]} ${r.a[0].toLowerCase()}`;
    // a lower economy is better: the bar shows how close to the best, not raw size
    const t = m.lowerBetter ? (min / r.v) : (r.v / max);
    row.fill.style.transform = `scaleX(${Math.max(0.02, t).toFixed(4)})`;
  });
  st.places.forEach((li, i) => { li.hidden = i >= rest.length; });
  for (const [id, row] of st.rows) {
    if (seenIds.has(id) || row.leaving) continue;
    row.leave(() => st.rows.delete(id));
  }
  // DOM order follows rank (Tab order, screen readers). Moving a node cancels
  // its running transition, so the reorder waits until the glide has settled.
  clearTimeout(st.reorder);
  st.reorder = setTimeout(() => {
    rest.forEach((r) => { const row = st.rows.get(r.id); if (row && !row.leaving) st.list.append(row.el); });
  }, 720);
}

function makeRow(st, r) {
  const name = h('span', { class: 'lb-name' });
  const fill = h('span', { class: 'lb-fill' });
  const val = h('span', { class: 'lb-val' });
  const sub = h('span', { class: 'lb-sub' });
  const btn = h('button', { type: 'button', class: 'lb-btn' },
    h('span', { class: 'lb-who' }, name, h('span', { class: 'lb-track' }, fill)), val, sub);
  const el = h('li', { class: 'lb-row' }, btn);
  const row = { el, btn, name, val, sub, fill, id: r.id };
  btn.addEventListener('click', () => st.fire({ type: 'player', id: row.id }));
  row.place = (i, enter) => {
    const y = `translateY(calc(${i} * var(--row)))`;
    if (enter) {               // appear in place: no slide in from nowhere
      el.style.transition = 'none';
      el.style.transform = y;
      el.style.opacity = '0';
      void el.offsetWidth;     // commit the start state (only for rows that enter)
      el.style.transition = '';
    }
    el.style.transform = y;
    el.style.opacity = '1';
  };
  row.leave = (gone) => {
    row.leaving = true;
    el.style.pointerEvents = 'none';
    el.style.opacity = '0';
    setTimeout(() => { if (row.leaving) { el.remove(); gone(); } }, REDUCED() ? 0 : 260);
  };
  row.counter = new Counter(val, fmtInt, { instant: true });
  return row;
}

/* ------------------------------------------------------------------ trends */
function buildTrends(root, st) {
  st.trTabsEl = h('div');
  st.trScope = h('p', { class: 'tr-scope' });
  st.trBars = h('div', { class: 'tr-bars', role: 'img' });
  st.trAxis = h('div', { class: 'tr-axis', 'aria-hidden': 'true' });
  st.trTip = h('div', { class: 'tip', 'aria-hidden': 'true' });
  st.trNow = h('span', { class: 'tr-now-v' });
  st.trNowCounter = new Counter(st.trNow, fmtInt);
  st.trPeak = h('span', { class: 'tr-peak-v' });
  st.trFirst = h('span', { class: 'tr-first-v' });
  st.trNowL = h('span', { class: 'tr-k' });
  st.trPeakL = h('span', { class: 'tr-k' });
  st.trFirstL = h('span', { class: 'tr-k' });
  st.trDesc = h('p', { class: 'tr-desc' });

  st.ssTitle = h('h3', { class: 'ss-title' });
  st.ssNote = h('p', { class: 'ss-note' });
  st.ssGrid = h('div', { class: 'ss-grid' });

  root.append(h('section', { class: 'tr wrap', 'aria-labelledby': 'ov-tr' },
    h('div', { class: 'ld-head' },
      h('h2', { class: 'sec-title rv', id: 'ov-tr' }, title('How the game', 'changed.')),
      h('div', { class: 'ld-ctrl' }, st.trTabsEl)),
    st.trScope,
    h('div', { class: 'tr-grid' },
      h('div', { class: 'tr-chart' }, h('div', { class: 'tr-wrap' }, st.trBars, st.trTip), st.trAxis),
      h('dl', { class: 'tr-facts' },
        h('div', { class: 'tr-fact is-now' }, h('dt', {}, st.trNowL), h('dd', {}, st.trNow)),
        h('div', { class: 'tr-fact' }, h('dt', {}, st.trPeakL), h('dd', {}, st.trPeak)),
        h('div', { class: 'tr-fact' }, h('dt', {}, st.trFirstL), h('dd', {}, st.trFirst)),
        st.trDesc)),
    h('div', { class: 'ss' }, h('div', { class: 'ss-head' }, st.ssTitle, st.ssNote), st.ssGrid)));

  st.trBars.addEventListener('pointermove', (e) => tipAt(st, e));
  st.trBars.addEventListener('pointerleave', () => hideTip(st));
}

function updateTrends(st) {
  const sc = current(st);
  const tm = st.data.trendMetrics.find((t) => t.value === st.view.trend) || st.data.trendMetrics[0];
  const f = tm.digits ? fmtFixed(tm.digits) : fmtInt;
  const years = st.data.years;
  const series = new Map((sc.trend || []).map((r) => [r.y, r[tm.value]]));
  st.trScope.textContent = `${sc.name}, ${st.data.span}. ${tm.qual}`;
  st.trDesc.textContent = tm.desc;
  if (!st.trEls || st.trEls.length !== years.length) {
    st.trBars.replaceChildren();
    st.trAxis.replaceChildren();
    st.trEls = years.map((y, i) => {
      const b = h('span', { class: 'tr-bar' });
      st.trBars.append(b);
      const last = years.length - 1;
      const show = i === 0 || i === last || (y % 5 === 0 && last - i > 2 && i > 2);
      st.trAxis.append(h('span', { text: show ? String(y) : '' }));
      return { b, y };
    });
  }
  const vals = years.map((y) => series.get(y)).filter((v) => v != null);
  const max = Math.max(1e-9, ...vals);
  st.trEls.forEach((e) => {
    e.n = series.get(e.y);
    e.b.classList.toggle('none', e.n == null);
    e.b.classList.toggle('now', e.y === st.data.year);
  });
  const apply = () => st.trEls.forEach((e) => {
    e.b.style.transform = `scaleY(${e.n == null ? 0 : Math.max(0.01, e.n / max).toFixed(4)})`;
  });
  // bars grow from the baseline the first time they come into view; later changes retarget
  if (!st.trShown) {
    if (!st.trIO) {
      st.trIO = new IntersectionObserver(([e]) => {
        if (!e.isIntersecting) return;
        st.trIO.disconnect(); st.trShown = true;
        requestAnimationFrame(() => requestAnimationFrame(apply));
      }, { threshold: 0.3 });
      st.trIO.observe(st.trBars);
    }
  } else apply();

  const withV = st.trEls.filter((e) => e.n != null);
  const peak = withV.reduce((a, b) => (b.n > a.n ? b : a), withV[0]);
  const first = withV[0];
  const now = st.trEls.find((e) => e.y === st.data.year && e.n != null) || withV[withV.length - 1];
  st.trNowL.textContent = now ? `${now.y}` : '';
  st.trNowCounter.format = f;
  st.trNowCounter.to(now ? now.n : null);
  st.trPeakL.textContent = peak ? `Highest, ${peak.y}` : '';
  st.trPeak.textContent = peak ? f(peak.n) : '–';
  st.trFirstL.textContent = first ? `First season, ${first.y}` : '';
  st.trFirst.textContent = first ? f(first.n) : '–';
  st.trBars.setAttribute('aria-label', withV.length
    ? `${tm.label} by season for ${sc.name}: ${f(first.n)} in ${first.y}, highest ${f(peak.n)} in ${peak.y}, ${f(now.n)} in ${now.y}.`
    : `No seasons for ${sc.name}.`);
  st.trFmt = f;
  st.trUnit = tm.unit;
}

function tipAt(st, e) {
  if (!st.trEls) return;
  const r = st.trBars.getBoundingClientRect();
  const i = Math.min(st.trEls.length - 1, Math.max(0, Math.floor((e.clientX - r.left) / r.width * st.trEls.length)));
  const bar = st.trEls[i];
  st.trEls.forEach((x, j) => x.b.classList.toggle('hot', j === i));
  st.trTip.textContent = bar.n == null ? `${bar.y}: no matches` : `${bar.y}: ${st.trFmt(bar.n)} ${st.trUnit}`;
  const x = (i + 0.5) / st.trEls.length * r.width;
  const w = st.trTip.offsetWidth;
  st.trTip.style.transform = `translateX(${Math.min(Math.max(x - w / 2, 0), r.width - w)}px)`;
  st.trTip.classList.add('on');
}
function hideTip(st) {
  st.trTip.classList.remove('on');
  st.trEls?.forEach((x) => x.b.classList.remove('hot'));
}

function updateSeason(st) {
  const sc = current(st);
  st.ssTitle.textContent = `The ${st.data.year} season`;
  st.ssNote.textContent = sc.season.length ? `${sc.name}. ${st.data.seasonQual}.` : `${sc.name}: no matches in ${st.data.year}.`;
  if (!st.ssCells) {
    st.ssCells = [0, 1, 2, 3].map(() => {
      const lbl = h('span', { class: 'ss-lbl' });
      const who = h('span', { class: 'ss-who' });
      const val = h('span', { class: 'ss-val' });
      const unit = h('span', { class: 'ss-unit' });
      const btn = h('button', { type: 'button', class: 'ss-item' }, lbl, who, h('span', { class: 'ss-fig' }, val, unit));
      btn.addEventListener('click', () => { if (btn._id != null) st.fire({ type: 'player', id: btn._id }); });
      st.ssGrid.append(btn);
      return { btn, lbl, who, val, unit, counter: new Counter(val, fmtInt, { instant: true }) };
    });
  }
  st.ssCells.forEach((c, i) => {
    const it = sc.season[i];
    c.btn.hidden = !it;
    if (!it) return;
    c.btn._id = it.id;
    c.lbl.textContent = it.label;
    if (c.who.textContent !== it.name) {
      c.who.textContent = it.name;
      if (st.ssShown && !REDUCED()) c.who.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, easing: 'ease-out' });
    }
    c.counter.format = it.digits ? fmtFixed(it.digits) : fmtInt;
    c.counter.to(it.v);
    c.unit.textContent = it.unit;
    c.btn.setAttribute('aria-label', `${it.label}, ${st.data.year}: ${it.name}, ${c.counter.format(it.v)} ${it.unit}. Open player profile`);
  });
  st.ssShown = true;
}

/* ------------------------------------------------------------------ the way on */
function buildPages(root, st) {
  st.pagesEl = h('ol', { class: 'gx-list' });
  st.noteEl = h('p', { class: 'limits' });
  root.append(h('section', { class: 'gx wrap', 'aria-labelledby': 'ov-gx' },
    h('div', { class: 'gx-head' },
      h('h2', { class: 'sec-title rv', id: 'ov-gx' }, title('Go deeper.')),
      h('p', { class: 'gx-sub', text: 'Ten analyses, each a page of its own.' })),
    h('nav', { 'aria-label': 'Analyses' }, st.pagesEl),
    st.noteEl));
  st.data.pages.forEach((p) => {
    const b = h('button', { type: 'button', class: 'gx-item' },
      h('span', { class: 'gx-name', text: p.label }),
      h('span', { class: 'gx-desc', text: p.desc }),
      h('span', { class: 'gx-arrow', 'aria-hidden': 'true' }));
    b.addEventListener('click', () => st.fire({ type: 'page', page: p.page }));
    st.pagesEl.append(h('li', {}, b));
  });
}

/* ------------------------------------------------------------------ mount */
export function renderBoard(root, data, st) {
  st.data = data;
  if (!st.built) {
    st.built = true;
    const saved = readView();
    st.view = { scope: saved.scope || 'ALL', metric: saved.metric || 'runs', trend: saved.trend || data.trendMetrics[0].value };
    buildLeaders(root, st);
    buildTrends(root, st);
    buildPages(root, st);
    revealHeadings(root);
    st.tabs = tabs(st.tabsEl, {
      options: data.metrics.map((m) => ({ value: m.value, label: m.label })),
      value: st.view.metric, label: 'Measure',
      onChange: (v) => { st.view.metric = v; saveView(st.view); updateLeaders(st); },
    });
    st.trTabs = tabs(st.trTabsEl, {
      options: data.trendMetrics.map((m) => ({ value: m.value, label: m.label })),
      value: st.view.trend, label: 'Trend',
      onChange: (v) => { st.view.trend = v; saveView(st.view); updateTrends(st); },
    });
  }
  // scopes depend on the global competition filter: rebuild the control if they changed
  const key = data.scopes.map((s) => s.value).join();
  if (!data.byScope[st.view.scope]) st.view.scope = data.scopes[0].value;
  if (st.scopeKey !== key) {
    st.scopeKey = key;
    st.seg = segmented(st.segEl, {
      options: data.scopes, value: st.view.scope, label: 'Competition',
      onChange: (v) => { st.view.scope = v; saveView(st.view); updateAll(st); },
    });
  } else {
    st.seg.select(st.view.scope);
  }
  st.noteEl.textContent = data.note;
  updateAll(st);
}

function updateAll(st) {
  updateLeaders(st);
  updateTrends(st);
  updateSeason(st);
}
