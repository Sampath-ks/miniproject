/* Board blocks: the broadcast ranking, the versus split, the batting order
   sheet and the phase timeline. */
import { fmt, head, setLines, lines, thinLabels } from './kit.js';

/* ------------------------------------------------------------------ rank
   A ranking that re-sorts in place. Places stay fixed on the left, as on a
   broadcast board; rows glide between them (translateY on the spring curve)
   when the measure changes, so a player can be followed up or down the
   table. Figures roll to the new measure. Names open the player's profile. */
export function rank(root, fire) {
  let st;
  function mount(d) {
    st = { rows: new Map(), sort: d.sort || d.sorts[0].key, all: false };
    st.tabsEl = h('div');
    st.hd = head(root, d, st.tabsEl);
    st.places = h('ol', { class: 'rk-places', 'aria-hidden': 'true' });
    st.list = h('ol', { class: 'rk' });
    st.more = h('button', { type: 'button', class: 'rk-more' });
    st.more.addEventListener('click', () => { st.all = !st.all; render(); });
    st.qual = h('p', { class: 'bc-foot' });
    root.append(h('div', { class: 'rk-wrap' }, st.places, st.list), st.more, st.qual);
  }
  const sortOf = () => st.d.sorts.find((s) => s.key === st.sort) || st.d.sorts[0];

  function render() {
    const d = st.d, s = sortOf();
    const vals = d.rows.filter((r) => r.m[s.key] != null);
    vals.sort((a, b) => (s.asc ? a.m[s.key] - b.m[s.key] : b.m[s.key] - a.m[s.key]) || a.name.localeCompare(b.name));
    const show = st.all ? vals.length : Math.min(d.show || 10, vals.length);
    const best = vals.length ? vals[0].m[s.key] : 1;
    const worst = vals.length ? vals[vals.length - 1].m[s.key] : 0;
    const f = fmt(s.digits || 0);
    st.list.style.setProperty('--n', show);
    st.places.replaceChildren(...vals.slice(0, show).map((_, i) => h('li', { text: String(i + 1) })));
    st.list.setAttribute('aria-label', `${s.label}, ${s.asc ? 'lowest' : 'highest'} first`);
    const order = new Map(vals.map((r, i) => [r.id, i]));
    // Only the rows on the board are in the DOM: a row is built when it first
    // enters the shown places and leaves (fading at the foot) when it drops out,
    // so a sort over hundreds of players touches a dozen elements, not all.
    for (const [id, row] of st.rows) {
      const i = order.get(id);
      if (i != null && i < show) continue;
      st.rows.delete(id);
      row.el.classList.add('is-off');
      row.el.setAttribute('aria-hidden', 'true');
      row.el.inert = true;
      row.el.style.zIndex = '0';
      row.el.style.opacity = '0';   // leaves where it stands
      setTimeout(() => row.el.remove(), REDUCED() ? 0 : 520);
    }
    const fresh = [], moves = [];
    const keyChanged = st.lastKey !== undefined && st.lastKey !== s.key;
    st.lastKey = s.key;
    vals.slice(0, show).forEach((r, i) => {
      let row = st.rows.get(r.id);
      if (!row) {
        const name = d.open ? h('button', { type: 'button', class: 'rk-name', text: r.name, onclick: () => fire({ type: 'player', id: r.id }) })
          : h('span', { class: 'rk-name', text: r.name });
        const val = h('span', { class: 'rk-val' });
        const fill = h('span', { class: 'rk-fill' });
        const sub = h('span', { class: 'rk-sub' });
        const el = h('li', { class: 'rk-row' }, h('div', { class: 'rk-who' }, name, sub), h('span', { class: 'rk-track', 'aria-hidden': 'true' }, fill), val);
        el.style.transform = `translateY(calc(${i} * var(--row)))`;   // enters in its place, fading in
        el.style.opacity = '0';
        st.list.append(el);
        row = { el, val, fill, sub, name, c: new Counter(val, f) };
        st.rows.set(r.id, row);
        fresh.push(row);
      }
      row.el.classList.remove('is-off');
      row.el.inert = false;
      row.el.removeAttribute('aria-hidden');
      row.el.style.zIndex = String(100 - i);
      moves.push([row.el, `translateY(calc(${i} * var(--row)))`]);
      row.el.classList.toggle('is-first', i === 0);
      row.c.format = f;
      // a new measure is a different number, not a change of the same one:
      // swap it rather than roll from runs down to an average
      if (keyChanged) row.c.first = true;
      row.c.to(r.m[s.key]);
      // bar: the leader fills the track; for lower-is-better the scale runs
      // from the worst shown to the best, so it never reads as "more"
      const span = s.asc ? (worst - best) || 1 : best || 1;
      const k = s.asc ? 0.08 + 0.92 * ((worst - r.m[s.key]) / span) : r.m[s.key] / span;
      row.fill.style.transform = `scaleX(${Math.max(0.01, Math.min(1, k))})`;
      row.sub.textContent = (d.facts || []).filter((x) => x.key !== s.key && r.m[x.key] != null)
        .slice(0, 2).map((x) => `${fmt(x.digits || 0)(r.m[x.key])} ${x.label}`).join('  ');
      row.el.setAttribute('aria-label', `${i + 1}. ${r.name}, ${f(r.m[s.key])} ${s.unit || s.label}`);
    });
    // one style flush commits every new row's start place, then all rows move
    // together (no read-write interleaving per row)
    if (fresh.length) void st.list.offsetWidth;
    for (const [el, tr] of moves) { el.style.transform = tr; el.style.opacity = ''; }
    st.seen = true;
    // DOM order follows rank (for reading order), once the rows have moved
    clearTimeout(st.reorder);
    st.reorder = setTimeout(() => {
      [...st.rows.entries()].sort((a, b) => (order.get(a[0]) ?? 1e9) - (order.get(b[0]) ?? 1e9)).forEach(([, r]) => st.list.append(r.el));
    }, 700);
    st.more.hidden = vals.length <= (d.show || 10);
    st.more.textContent = st.all ? `Show the top ${d.show || 10}` : `Show all ${vals.length}`;
    st.qual.textContent = [s.asc ? 'Lower is better.' : '', d.foot || ''].filter(Boolean).join(' ');
    st.qual.hidden = !st.qual.textContent;
  }

  return {
    update(d) {
      if (!st) mount(d); else st.hd.set(d.head);
      st.d = d;
      const sig = d.sorts.map((s) => s.key).join('|');
      if (sig !== st.sig) {
        st.sig = sig;
        if (!d.sorts.some((s) => s.key === st.sort)) st.sort = d.sort || d.sorts[0].key;
        st.tabsEl.replaceChildren();
        if (d.sorts.length > 1) tabs(st.tabsEl, { options: d.sorts.map((s) => ({ value: s.key, label: s.label })), value: st.sort, label: 'Rank by', onChange: (v) => { st.sort = v; render(); } });
      }
      render();
    },
  };
}

/* ---------------------------------------------------------------- versus
   Two players facing each other. Names sit in masks and swap when a player
   changes. Each row is a tug: A's bar grows left from the centre, B's right,
   on one scale; the leader is lit (accent for A, ink for B) unless the two
   are within 2%, where neither is. */
export function versus(root, fire) {
  let st;
  const lead = (a, b, lower) => {
    if (a == null || b == null || Number.isNaN(a) || Number.isNaN(b)) return '';
    const m = Math.max(Math.abs(a), Math.abs(b));
    if (!m || Math.abs(a - b) / m < 0.02) return '';
    return (lower ? a < b : a > b) ? 'a' : 'b';
  };
  function mount(d) {
    st = { rows: [] };
    st.hd = head(root, d);
    st.key = h('p', { class: 'vs-key', 'aria-hidden': 'true' });
    root.append(st.key);
    const side = (k) => {
      const nm = h('h2', { class: 'vs-name' });
      const note = h('p', { class: 'vs-note' });
      const btn = h('button', { type: 'button', class: 'vs-open', text: 'Open profile' });
      btn.addEventListener('click', () => st.d[k].id != null && fire({ type: 'player', id: st.d[k].id }));
      const el = h('div', { class: `vs-side vs-${k}` }, h('p', { class: 'vs-role' }), nm, note, btn);
      return { el, nm, note, btn, role: el.firstChild };
    };
    st.A = side('a'); st.B = side('b');
    st.mid = h('span', { class: 'vs-mid', 'aria-hidden': 'true' });
    st.top = h('div', { class: 'vs-top' }, st.A.el, st.mid, st.B.el);
    st.list = h('div', { class: 'vs-rows' });
    st.foot = h('p', { class: 'bc-foot' });
    root.append(st.top, st.list, st.foot);
  }
  function setSide(s, p, first) {
    s.role.textContent = p.role || ''; s.role.hidden = !p.role;
    const words = Array.isArray(p.name) ? p.name : [p.name];
    if (first || !s.nm.children.length) s.nm.replaceChildren(...lines(words)); else setLines(s.nm, words);
    s.note.textContent = p.note || ''; s.note.hidden = !p.note;
    s.btn.hidden = p.id == null || !st.d.open;
  }
  return {
    update(d) {
      const first = !st;
      if (first) mount(d);
      else st.hd.set(d.head);
      st.d = d;
      root.dataset.mode = d.mode || 'compare';
      st.top.hidden = !!d.bare;
      st.key.hidden = !d.bare;
      const nm = (p) => (Array.isArray(p.name) ? p.name.join(' ') : p.name);
      st.key.replaceChildren(h('span', { class: 'vs-key-a', text: nm(d.a) }), h('span', { class: 'vs-key-b', text: nm(d.b) }));
      st.mid.textContent = d.mode === 'clash' ? 'VS' : '';
      setSide(st.A, d.a, first); setSide(st.B, d.b, first);
      if (first && !d.bare && !REDUCED()) {
        root.classList.add('is-intro');
        requestAnimationFrame(() => requestAnimationFrame(() => root.classList.add('is-in')));
        setTimeout(() => root.classList.remove('is-intro', 'is-in'), 1400);
      }
      const rows = d.rows || [];
      if (st.rows.length !== rows.length || rows.some((r, i) => st.rows[i].label !== r.label)) {
        st.rows = rows.map((r) => {
          const va = h('span', { class: 'vs-va' }), vb = h('span', { class: 'vs-vb' });
          const fa = h('span', { class: 'vs-fa' }), fb = h('span', { class: 'vs-fb' });
          fa.style.transform = fb.style.transform = 'scaleX(0)';
          const el = h('div', { class: 'vs-row' }, va, h('span', { class: 'vs-ta' }, fa), h('span', { class: 'vs-label', text: r.label }),
            h('span', { class: 'vs-tb' }, fb), vb);
          return { label: r.label, el, va, vb, fa, fb, ca: new Counter(va, fmt(r.digits || 0)), cb: new Counter(vb, fmt(r.digits || 0)) };
        });
        st.list.replaceChildren(...st.rows.map((r) => r.el));
      }
      rows.forEach((r, i) => {
        const e = st.rows[i];
        e.ca.format = e.cb.format = fmt(r.digits || 0);
        e.ca.to(r.a); e.cb.to(r.b);
        const m = Math.max(Math.abs(r.a || 0), Math.abs(r.b || 0)) || 1;
        const w = r.neutral ? '' : lead(r.a, r.b, r.lower);
        e.el.dataset.lead = w;
        e.el.classList.toggle('is-neutral', !!r.neutral);
        const go = () => { e.fa.style.transform = `scaleX(${(r.a || 0) / m})`; e.fb.style.transform = `scaleX(${(r.b || 0) / m})`; };
        if (first && !REDUCED()) setTimeout(go, 380 + i * 40); else go();
        e.el.setAttribute('aria-label', `${r.label}: ${d.a.name} ${fmt(r.digits || 0)(r.a)}, ${d.b.name} ${fmt(r.digits || 0)(r.b)}${w ? `, ${w === 'a' ? d.a.name : d.b.name} leads` : ''}`);
      });
      st.list.hidden = !rows.length;
      st.foot.textContent = d.foot || ''; st.foot.hidden = !d.foot;
    },
  };
}

/* ----------------------------------------------------------------- order
   The batting order as a team sheet, 1 to 11. Each place shows how often the
   batter went in there (a bar) and the impact there. Choosing a place (click,
   tap or arrow keys) slides the selection to it and rolls the figures on the
   right; a new player selects their best place. */
export function order(root) {
  let st;
  const FIG = [['impact', 'Impact', 2], ['avg', 'Average', 2], ['sr', 'Strike rate', 2], ['inns', 'Innings', 0], ['runs', 'Runs', 0], ['hs', 'Highest', 0]];
  function mount() {
    st = {};
    st.list = h('ol', { class: 'bo', role: 'listbox', 'aria-label': 'Batting positions' });
    st.slab = h('span', { class: 'bo-slab', 'aria-hidden': 'true' });
    st.num = h('span', { class: 'bo-num' });
    st.tag = h('p', { class: 'bo-tag' });
    st.figs = h('dl', { class: 'bo-figs' });
    st.cells = FIG.map(([k, label, dg]) => {
      const v = h('span');
      st.figs.append(h('div', {}, h('dt', { text: label }), h('dd', {}, v)));
      return { k, c: new Counter(v, fmt(dg)) };
    });
    st.panel = h('div', { class: 'bo-panel', 'aria-live': 'polite' }, h('p', { class: 'bo-at', text: 'At number' }), st.num, st.tag, st.figs);
    root.append(h('div', { class: 'bo-grid' }, h('div', { class: 'bo-sheet' }, st.slab, st.list), st.panel));
    st.list.addEventListener('keydown', (e) => {
      const d = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const i = st.d.slots.findIndex((s) => s.pos === st.sel);
      const n = st.d.slots[Math.max(0, Math.min(st.d.slots.length - 1, i + d))];
      choose(n.pos, true);
    });
  }
  function choose(pos, focus) {
    st.sel = pos;
    const slots = st.d.slots;
    const i = slots.findIndex((s) => s.pos === pos);
    const s = slots[i];
    [...st.list.children].forEach((li, j) => { li.setAttribute('aria-selected', String(j === i)); li.tabIndex = j === i ? 0 : -1; });
    if (focus) st.list.children[i]?.focus();
    st.slab.style.transform = `translateY(calc(${i} * var(--slot)))`;
    if (st.num.textContent !== String(pos)) {
      st.num.getAnimations().forEach((a) => a.cancel());
      st.num.textContent = String(pos);
      if (!REDUCED()) st.num.animate([{ transform: 'translateY(18%)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 360, easing: 'cubic-bezier(.16,1,.3,1)' });
    }
    const tags = [];
    if (pos === st.d.best) tags.push('Highest impact');
    if (pos === st.d.most) tags.push('Most innings');
    if (!s.ranked) tags.push(`Not ranked: fewer than ${st.d.min} innings or never out`);
    st.tag.textContent = tags.join('. ');
    st.cells.forEach((c) => c.c.to(s[c.k]));
  }
  return {
    update(d) {
      if (!st) mount();
      const newPlayer = st.d?.who !== d.who;
      st.d = d;
      const top = Math.max(...d.slots.map((s) => s.inns), 1);
      st.list.style.setProperty('--n', d.slots.length);
      st.list.replaceChildren(...d.slots.map((s) => {
        const li = h('li', { role: 'option', class: `bo-slot${s.pos === d.best ? ' is-best' : ''}${s.ranked ? '' : ' is-thin'}`, tabindex: '-1' },
          h('span', { class: 'bo-pos', text: String(s.pos) }),
          h('span', { class: 'bo-bar' }, h('span', { class: 'bo-fill', style: `transform:scaleX(${s.inns / top})` })),
          h('span', { class: 'bo-inns', text: `${s.inns} inns` }),
          h('span', { class: 'bo-imp', text: s.impact == null ? '–' : fmt(1)(s.impact) }));
        li.addEventListener('click', () => choose(s.pos));
        li.setAttribute('aria-label', `Number ${s.pos}: ${s.inns} innings, impact ${s.impact == null ? 'none' : fmt(2)(s.impact)}`);
        return li;
      }));
      const keep = d.slots.some((s) => s.pos === st.sel) && !newPlayer;
      choose(keep ? st.sel : (d.best ?? d.most ?? d.slots[0].pos));
    },
  };
}

/* -------------------------------------------------------------- timeline
   An innings as twenty overs: powerplay, middle, death. The over track stays
   pinned (CSS sticky) while the three phase chapters scroll past beneath it;
   the phase in view lights on the track and its slab slides there. Nothing
   is driven by the scroll position itself: an IntersectionObserver names the
   phase in view, the slab moves on a compositor transition. Clicking a
   phase on the track scrolls its chapter into view. */
export function timeline(root) {
  let st;
  function mount(d) {
    st = {};
    st.hd = head(root, d);
    st.slab = h('span', { class: 'tl-slab', 'aria-hidden': 'true' });
    st.overs = h('div', { class: 'tl-overs', 'aria-hidden': 'true' });
    st.zones = h('div', { class: 'tl-zones' });
    st.track = h('nav', { class: 'tl-track', 'aria-label': 'Phases of an innings' }, h('div', { class: 'tl-rail' }, st.slab, st.overs), st.zones);
    st.chapters = h('div', { class: 'tl-chapters' });
    root.append(st.track, st.chapters);
    for (let o = 1; o <= 20; o++) st.overs.append(h('span', { text: String(o) }));
    st.io = new IntersectionObserver((es) => {
      for (const e of es) if (e.isIntersecting) light(e.target.dataset.key);
    }, { rootMargin: '-40% 0px -55% 0px' });
  }
  function light(key) {
    const p = st.d.phases.find((x) => x.key === key);
    if (!p) return;
    st.key = key;
    const [a, b] = p.overs;
    st.slab.style.transform = `translateX(${((a - 1) / 20) * 100}%) scaleX(${(b - a + 1) / 20})`;
    [...st.zones.children].forEach((z) => z.setAttribute('aria-current', String(z.dataset.key === key)));
    [...st.overs.children].forEach((s, i) => s.classList.toggle('is-on', i + 1 >= a && i + 1 <= b));
    [...st.chapters.children].forEach((c) => c.classList.toggle('is-on', c.dataset.key === key));
  }
  return {
    update(d) {
      if (!st) mount(d); else st.hd.set(d.head);
      st.d = d;
      const sig = d.phases.map((p) => p.key).join('|');
      if (sig !== st.sig) {
        st.sig = sig;
        st.zones.replaceChildren(...d.phases.map((p) => {
          const b = h('button', { type: 'button', class: 'tl-zone', 'data-key': p.key, style: `flex:${p.overs[1] - p.overs[0] + 1}` },
            h('b', { text: p.label }), h('span', { text: `Overs ${p.overs[0]}–${p.overs[1]}` }));
          b.addEventListener('click', () => {
            const c = st.chapters.querySelector(`[data-key="${p.key}"]`);
            c?.scrollIntoView({ behavior: REDUCED() ? 'auto' : 'smooth', block: 'center' });
            light(p.key);
          });
          return b;
        }));
        st.io.disconnect();
        st.chap = d.phases.map((p) => {
          const figs = h('dl', { class: 'tl-figs' });
          const cmp = h('div', { class: 'tl-cmp' });
          const text = h('p', { class: 'tl-text' });
          const c = h('section', { class: 'tl-chapter', 'data-key': p.key, 'aria-label': p.label },
            h('p', { class: 'tl-kicker', text: `Overs ${p.overs[0]}–${p.overs[1]}` }),
            h('h3', { class: 'tl-name', text: p.label }), figs, text, cmp);
          st.io.observe(c);
          return { key: p.key, c, figs, cmp, text, counters: [] };
        });
        st.chapters.replaceChildren(...st.chap.map((x) => x.c));
      }
      d.phases.forEach((p, i) => {
        const ch = st.chap[i];
        if (ch.counters.length !== p.figures.length) {
          ch.figs.replaceChildren();
          ch.counters = p.figures.map((fg) => {
            const v = h('span', { class: 'tl-val' }); const u = h('span', { class: 'tl-unit' });
            ch.figs.append(h('div', {}, h('dt', { text: fg.label }), h('dd', {}, v, u)));
            return { c: new Counter(v, fmt(fg.digits || 0)), u, dt: ch.figs.lastChild.firstChild };
          });
        }
        p.figures.forEach((fg, j) => { const x = ch.counters[j]; x.dt.textContent = fg.label; x.u.textContent = fg.unit || ''; x.c.format = fmt(fg.digits || 0); x.c.to(fg.value); });
        ch.text.textContent = p.text || ''; ch.text.hidden = !p.text;
        // the same measure in all three phases, this one lit
        if (d.compare) {
          const vals = d.phases.map((q) => d.compare.values[q.key]).filter((v) => v != null);
          const top = Math.max(...vals, 1);
          const f = fmt(d.compare.digits || 0);
          if (!ch.cmpRows) {
            ch.cmpRows = d.phases.map((q) => {
              const fill = h('span', { class: 'tl-fill' }); fill.style.transform = 'scaleX(0)';
              const val = h('span', { class: 'tl-cv' });
              const row = h('div', { class: `tl-crow${q.key === p.key ? ' is-self' : ''}` }, h('span', { class: 'tl-cl', text: q.label }), h('span', { class: 'tl-ct' }, fill), val);
              return { fill, val, row, key: q.key };
            });
            ch.cmpHead = h('p', { class: 'tl-ch' });
            ch.cmp.replaceChildren(ch.cmpHead, ...ch.cmpRows.map((r) => r.row));
          }
          ch.cmpHead.textContent = d.compare.label;
          ch.cmpRows.forEach((r) => {
            const v = d.compare.values[r.key];
            r.val.textContent = v == null ? '–' : f(v);
            requestAnimationFrame(() => { r.fill.style.transform = `scaleX(${v == null ? 0 : v / top})`; });
          });
        }
      });
      light(st.key && d.phases.some((p) => p.key === st.key) ? st.key : d.phases[0].key);
    },
  };
}
