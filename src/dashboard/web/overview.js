/* Overview page: the masthead scoreboard and the leaders board.

   Mounted as a Streamlit v2 component. Streamlit keeps this element across
   reruns and calls the default export again with new data, so every update
   (a filter change in Python, a scope change here) animates from what is on
   screen now. Scope and measure switches happen entirely in the browser: the
   data for every scope is sent once, so they never wait for a rerun. */

const STORE = 'ov:view';

function readView() {
  try { return JSON.parse(sessionStorage.getItem(STORE)) || {}; } catch { return {}; }
}
function saveView(v) { try { sessionStorage.setItem(STORE, JSON.stringify(v)); } catch {} }

/* ------------------------------------------------------------------ hero */
function renderHero(root, data, st) {
  if (!st.built) {
    st.built = true;
    st.el = h('section', { class: 'hero', 'aria-label': 'Dataset' },
      h('h1', { class: 'hero-title', text: data.title }),
      h('p', { class: 'hero-sub', text: data.sub }),
      st.board = h('dl', { class: 'score' }));
    st.cells = data.stats.map((s) => {
      const val = h('dd', { class: 'score-val' });
      const cell = h('div', { class: 'score-cell' }, h('dt', { class: 'score-lbl', text: s.label }), val,
        h('dd', { class: 'score-note', text: s.note || '' }));
      st.board.append(cell);
      if (s.value == null) val.classList.add('is-text');
      return { val, counter: s.value != null ? new Counter(val, fmtInt, { response: 0.9 }) : null, cell };
    });
    root.append(st.el);
  }
  st.el.querySelector('.hero-title').textContent = data.title;
  st.el.querySelector('.hero-sub').textContent = data.sub;
  data.stats.forEach((s, i) => {
    const c = st.cells[i];
    if (!c) return;
    c.cell.querySelector('.score-note').textContent = s.note || '';
    // the count-up is the page's one load moment: once per session, not on every return
    if (c.counter) c.counter.to(s.value, { fromZero: !st.counted && !sessionStorage.getItem('ov:counted') });
    else c.val.textContent = s.text;
  });
  st.counted = true;
  try { sessionStorage.setItem('ov:counted', '1'); } catch {}
}

/* ------------------------------------------------------------------ board */
function buildBoard(root, st) {
  const head = h('div', { class: 'bd-head' },
    h('div', { class: 'bd-titles' },
      h('h2', { class: 'bd-title', text: 'Leaders' }),
      st.qual = h('p', { class: 'bd-qual' })),
    st.segEl = h('div'));
  st.tabsEl = h('div');

  st.spot = h('div', { class: 'spot', 'aria-live': 'polite' },
    h('div', { class: 'spot-rank', text: 'No. 1' }),
    st.spotName = h('button', { type: 'button', class: 'spot-name' }),
    h('div', { class: 'spot-figure' },
      st.spotVal = h('span', { class: 'spot-val' }),
      st.spotUnit = h('span', { class: 'spot-unit' })),
    st.spotFacts = h('dl', { class: 'spot-facts' }));
  st.spotName.addEventListener('click', () => {
    if (st.spotId != null) st.fire({ type: 'player', id: st.spotId });
  });
  st.spotCounter = new Counter(st.spotVal, fmtInt);
  st.spotFactCells = [0, 1].map(() => {
    const dd = h('dd');
    st.spotFacts.append(h('div', {}, h('dt'), dd));
    return dd;
  });

  st.list = h('ol', { class: 'lb', 'aria-label': 'Ranking, places 2 to 8' });
  st.rows = new Map();

  st.chartVal = h('span', { class: 'cv-val' });
  st.chartCounter = new Counter(st.chartVal, fmtInt);
  st.bars = h('div', { class: 'bars', role: 'img' });
  st.axis = h('div', { class: 'bars-axis', 'aria-hidden': 'true' });
  st.tip = h('div', { class: 'tip', 'aria-hidden': 'true' });
  st.scopeName = h('p', { class: 'cv-scope' });
  st.scopeSpan = h('p', { class: 'cv-span' });

  const chart = h('section', { class: 'cv', 'aria-label': 'Matches by season' },
    h('h3', { class: 'cv-title', text: 'Matches in the data' }),
    h('div', { class: 'cv-figure' }, st.chartVal),
    st.scopeName,
    h('div', { class: 'bars-wrap' }, st.bars, st.tip),
    st.axis,
    st.scopeSpan);

  st.seasonTitle = h('h2', { class: 'ss-title' });
  st.seasonGrid = h('div', { class: 'ss-grid' });
  const season = h('section', { class: 'ss', 'aria-label': 'Latest season' },
    h('div', { class: 'ss-head' }, st.seasonTitle, st.seasonNote = h('p', { class: 'ss-note' })),
    st.seasonGrid);

  st.pagesEl = h('nav', { class: 'ix', 'aria-label': 'Analyses' });
  const pages = h('section', { class: 'ix-wrap' },
    h('h2', { class: 'ix-title', text: 'Go deeper' }), st.pagesEl);

  st.noteEl = h('p', { class: 'limits' });

  root.append(
    h('section', { class: 'bd' }, head, st.tabsEl,
      h('div', { class: 'bd-grid' },
        h('div', { class: 'bd-main' }, st.spot, st.list),
        chart)),
    season, pages, st.noteEl);

  st.bars.addEventListener('pointermove', (e) => tipAt(st, e));
  st.bars.addEventListener('pointerleave', () => hideTip(st));
}

function current(st) { return st.data.byScope[st.view.scope] || st.data.byScope[st.data.scopes[0].value]; }
function metric(st) { return st.data.metrics.find((m) => m.value === st.view.metric) || st.data.metrics[0]; }
function fmtFor(m) { return m.digits ? fmtFixed(m.digits) : fmtInt; }

function updateLeaders(st) {
  const sc = current(st);
  const m = metric(st);
  const rows = (sc.leaders[m.value] || []);
  st.qual.textContent = `${sc.name}, ${st.data.span}. ${m.qual}.`;
  const lead = rows[0];
  const f = fmtFor(m);

  // spotlight: the name crossfades only when the leader changes
  if (!lead) {
    st.spotName.textContent = 'No qualifying player';
    st.spotId = null; st.spotCounter.to(null); st.spotUnit.textContent = '';
    st.spotFactCells.forEach((dd) => { dd.textContent = ''; dd.previousSibling.textContent = ''; });
  } else {
    if (st.spotId !== lead.id) {
      const named = st.spotId != null;
      st.spotId = lead.id;
      st.spotName.textContent = lead.name;
      st.spotName.setAttribute('aria-label', `${lead.name}: open player profile`);
      if (named && !REDUCED()) {
        st.spotName.animate([{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }],
          { duration: 260, easing: 'cubic-bezier(.23,1,.32,1)' });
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

  // ranked list: rows keyed by player, each glides to its new place
  const rest = rows.slice(1, 8);
  const max = Math.max(...rows.map((r) => r.v), 1);
  const min = m.lowerBetter ? Math.min(...rows.map((r) => r.v)) : 0;
  const seen = new Set();
  rest.forEach((r, i) => {
    seen.add(r.id);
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
    row.rank.textContent = String(i + 2);
    row.name.textContent = r.name;
    row.btn.setAttribute('aria-label', `${i + 2}. ${r.name}, ${f(r.v)} ${m.unit}: open player profile`);
    row.counter.format = f;
    row.counter.to(r.v);
    row.sub.textContent = `${r.a[1]} ${r.a[0].toLowerCase()}`;
    // a lower economy is better: the bar shows how close to the best, not raw size
    const t = m.lowerBetter ? (min / r.v) : (r.v / max);
    row.fill.style.transform = `scaleX(${Math.max(0.02, t).toFixed(4)})`;
  });
  for (const [id, row] of st.rows) {
    if (seen.has(id) || row.leaving) continue;
    row.leave(() => st.rows.delete(id));
  }
  // DOM order follows rank (Tab order, screen readers). Moving a node cancels
  // its running transition, so the reorder waits until the glide has settled.
  clearTimeout(st.reorder);
  st.reorder = setTimeout(() => {
    rest.forEach((r) => { const row = st.rows.get(r.id); if (row && !row.leaving) st.list.append(row.el); });
  }, 700);
}

/* Rows, fills and bars move with CSS transitions on transform/opacity, timed
   by a critically damped spring curve (--spring in the CSS). They run on the
   compositor, so a busy main thread cannot stall them, and a new target set
   mid-flight starts from the current on-screen position. */
function makeRow(st, r) {
  const rank = h('span', { class: 'lb-rank' });
  const name = h('span', { class: 'lb-name' });
  const fill = h('span', { class: 'lb-fill' });
  const val = h('span', { class: 'lb-val' });
  const sub = h('span', { class: 'lb-sub' });
  const btn = h('button', { type: 'button', class: 'lb-btn' }, rank,
    h('span', { class: 'lb-who' }, name, h('span', { class: 'lb-track' }, fill)), val, sub);
  const el = h('li', { class: 'lb-row' }, btn);
  const row = { el, btn, rank, name, val, sub, fill, id: r.id };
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

function updateChart(st) {
  const sc = current(st);
  st.chartCounter.to(sc.matches);
  st.scopeName.textContent = `${sc.name}, ${st.data.span}`;
  st.scopeSpan.textContent = sc.first && sc.last ? `First match ${sc.first}. Latest ${sc.last}.` : '';
  const years = st.data.years;
  const byYear = new Map(sc.seasons);
  const max = Math.max(1, ...years.map((y) => byYear.get(y) || 0));
  if (!st.barEls || st.barEls.length !== years.length) {
    st.bars.replaceChildren();
    st.axis.replaceChildren();
    st.barEls = years.map((y, i) => {
      const b = h('span', { class: 'bar' });
      st.bars.append(b);
      const last = years.length - 1;
      // first, last and every fifth year, never two labels side by side
      const show = i === 0 || i === last || (y % 5 === 0 && last - i > 2 && i > 2);
      st.axis.append(h('span', { text: show ? String(y) : '' }));
      return { b, y };
    });
  }
  const apply = () => st.barEls.forEach((e) => {
    e.b.style.transform = `scaleY(${(e.n / max).toFixed(4)})`;
  });
  st.barEls.forEach((e) => {
    e.n = byYear.get(e.y) || 0;
    e.b.classList.toggle('now', e.y === st.data.year);
    e.b.classList.toggle('none', e.n === 0);
  });
  // first render grows the bars from the baseline once; later changes retarget
  if (!st.barsShown) { st.barsShown = true; requestAnimationFrame(() => requestAnimationFrame(apply)); } else apply();
  const peak = st.barEls.reduce((a, b) => (b.n > a.n ? b : a), st.barEls[0]);
  st.bars.setAttribute('aria-label',
    `Matches per season for ${sc.name}, ${years[0]} to ${years[years.length - 1]}: ` +
    `most in ${peak.y} with ${peak.n}; ${st.data.year} has ${byYear.get(st.data.year) || 0}.`);
}

function tipAt(st, e) {
  if (!st.barEls) return;
  const r = st.bars.getBoundingClientRect();
  const i = Math.min(st.barEls.length - 1, Math.max(0, Math.floor((e.clientX - r.left) / r.width * st.barEls.length)));
  const bar = st.barEls[i];
  st.barEls.forEach((x, j) => x.b.classList.toggle('hot', j === i));
  st.tip.textContent = `${bar.y}: ${fmtInt(bar.n)} ${bar.n === 1 ? 'match' : 'matches'}`;
  const x = (i + 0.5) / st.barEls.length * r.width;
  const w = st.tip.offsetWidth;
  st.tip.style.transform = `translateX(${Math.min(Math.max(x - w / 2, 0), r.width - w)}px)`;
  st.tip.classList.add('on');
}
function hideTip(st) {
  st.tip.classList.remove('on');
  st.barEls?.forEach((x) => x.b.classList.remove('hot'));
}

function updateSeason(st) {
  const sc = current(st);
  st.seasonTitle.textContent = `${st.data.year} season`;
  st.seasonNote.textContent = sc.season.length ? `${sc.name}. ${st.data.seasonQual}.` : `${sc.name}: no matches in ${st.data.year}.`;
  if (!st.seasonCells) {
    st.seasonCells = [0, 1, 2, 3].map(() => {
      const lbl = h('span', { class: 'ss-lbl' });
      const who = h('span', { class: 'ss-who' });
      const val = h('span', { class: 'ss-val' });
      const unit = h('span', { class: 'ss-unit' });
      const btn = h('button', { type: 'button', class: 'ss-item' }, lbl, who, h('span', { class: 'ss-fig' }, val, unit));
      btn.addEventListener('click', () => { if (btn._id != null) st.fire({ type: 'player', id: btn._id }); });
      st.seasonGrid.append(btn);
      return { btn, lbl, who, val, unit, counter: new Counter(val, fmtInt, { instant: true }) };
    });
  }
  st.seasonCells.forEach((c, i) => {
    const it = sc.season[i];
    c.btn.hidden = !it;
    if (!it) return;
    c.btn._id = it.id;
    c.lbl.textContent = it.label;
    if (c.who.textContent !== it.name) {
      c.who.textContent = it.name;
      if (st.seasonShown && !REDUCED()) {
        c.who.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, easing: 'ease-out' });
      }
    }
    c.counter.format = it.digits ? fmtFixed(it.digits) : fmtInt;
    c.counter.to(it.v);
    c.unit.textContent = it.unit;
    c.btn.setAttribute('aria-label', `${it.label}, ${st.data.year}: ${it.name}, ${c.counter.format(it.v)} ${it.unit}. Open player profile`);
  });
  st.seasonShown = true;
}

function renderPages(st) {
  if (st.pagesBuilt) return;
  st.pagesBuilt = true;
  st.data.pages.forEach((p) => {
    const b = h('button', { type: 'button', class: 'ix-item' },
      h('span', { class: 'ix-name', text: p.label }),
      h('span', { class: 'ix-desc', text: p.desc }),
      h('span', { class: 'ix-chev', 'aria-hidden': 'true' }));
    b.addEventListener('click', () => st.fire({ type: 'page', page: p.page }));
    st.pagesEl.append(b);
  });
}

function renderBoard(root, data, st) {
  st.data = data;
  if (!st.built) {
    st.built = true;
    const saved = readView();
    st.view = { scope: saved.scope || 'ALL', metric: saved.metric || 'runs' };
    buildBoard(root, st);
    st.tabs = tabs(st.tabsEl, {
      options: data.metrics.map((m) => ({ value: m.value, label: m.label })),
      value: st.view.metric, label: 'Measure',
      onChange: (v) => { st.view.metric = v; saveView(st.view); updateLeaders(st); },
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
  renderPages(st);
  updateAll(st);
}

function updateAll(st) {
  updateLeaders(st);
  updateChart(st);
  updateSeason(st);
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector('.ov') || (() => {
    const r = h('div', { class: 'ov' });
    parentElement.append(r);
    return r;
  })();
  const st = root.__st || (root.__st = {});
  st.fire = (v) => setTriggerValue('action', { ...v, t: Date.now() });
  if (data.part === 'hero') renderHero(root, data, st);
  else renderBoard(root, data, st);
}
