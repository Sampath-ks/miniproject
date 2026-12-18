/* Type-led blocks: the page masthead, oversized figures, definitions,
   notes and the data pipeline. */
import { fmt, head, lines, setLines, reveal } from './kit.js';

/* ------------------------------------------------------------- masthead
   The page's opening: a condensed display title in masks. On arrival at a
   page the lines rise (lead), then the kicker, lede and facts follow
   (support), one gesture under 700 ms. When the title changes while the page
   is open (a new player), the words swap in their masks instead. */
export function masthead(root) {
  const kicker = h('p', { class: 'mh-kicker' });
  const title = h('h1', { class: 'mh-title' });
  const lede = h('p', { class: 'mh-lede' });
  const facts = h('dl', { class: 'mh-facts' });
  root.append(h('div', { class: 'mh' }, kicker, title, lede, facts));
  let first = true;
  return {
    update(d) {
      root.dataset.size = d.size || 'l';
      kicker.textContent = d.kicker || '';
      kicker.hidden = !d.kicker;
      if (first) title.replaceChildren(...lines(d.lines));
      else setLines(title, d.lines);
      lede.textContent = d.lede || '';
      lede.hidden = !d.lede;
      const fs = d.facts || [];
      const cells = [...facts.children];
      if (cells.length !== fs.length) facts.replaceChildren(...fs.map((f) => h('div', {}, h('dt', { text: f.k }), h('dd', { text: f.v }))));
      else fs.forEach((f, i) => { cells[i].firstChild.textContent = f.k; cells[i].lastChild.textContent = f.v; });
      facts.hidden = !fs.length;
      if (first) {
        first = false;
        if (!REDUCED()) {
          root.classList.add('is-intro');
          requestAnimationFrame(() => requestAnimationFrame(() => root.classList.add('is-in')));
          setTimeout(() => root.classList.remove('is-intro', 'is-in'), 1200);
        }
      }
    },
  };
}

/* -------------------------------------------------------------- figures
   A row of figures in the broadcast face. The first can lead (oversized).
   Values count on a spring from what is shown, so switching player or
   competition rolls the figures rather than replacing them. */
export function figures(root) {
  let hd, list, cells = [], sig = '';
  return {
    update(d) {
      if (!list) {
        hd = head(root, d);
        list = h('dl', { class: 'fg' });
        root.append(list);
      } else hd.set(d.head);
      root.dataset.lead = d.lead ? '1' : '0';
      const s = d.items.map((i) => i.label).join('|');
      if (s !== sig) {
        sig = s;
        cells = d.items.map((it) => {
          const val = h('span', { class: 'fg-val' });
          const unit = h('span', { class: 'fg-unit' });
          const note = h('span', { class: 'fg-note' });
          const label = h('dt', { class: 'fg-label', text: it.label });
          const box = h('div', { class: 'fg-item' }, label, h('dd', {}, h('span', { class: 'fg-fig' }, val, unit), note));
          const c = new Counter(val, fmt(it.digits || 0));
          return { box, label, val, unit, note, c, fresh: true };
        });
        list.replaceChildren(...cells.map((c) => c.box));
      }
      d.items.forEach((it, i) => {
        const c = cells[i];
        c.box.classList.toggle('is-accent', !!it.accent);
        c.label.textContent = it.label;
        c.unit.textContent = it.unit || '';
        c.note.textContent = it.note || '';
        c.note.hidden = !it.note;
        if (it.text != null) {          // a word or date, not a count
          Ticker.remove(c.c.spring);
          c.c.shown = it.text; c.val.textContent = it.text; c.c.first = true; c.textMode = true;
          return;
        }
        if (c.textMode) { c.textMode = false; c.c.first = true; c.c.shown = null; }
        c.c.format = fmt(it.digits || 0);
        c.c.to(it.value, { fromZero: c.fresh && !!d.count });
        c.fresh = false;
      });
    },
  };
}

/* ------------------------------------------------------------- glossary
   Definitions as a two-column list: the term in the broadcast face. */
export function glossary(root) {
  let hd, list;
  return {
    update(d) {
      if (!list) { hd = head(root, d); list = h('dl', { class: 'gl' }); root.append(list); } else hd.set(d.head);
      list.replaceChildren(...d.items.map((it) => h('div', { class: 'gl-row' }, h('dt', { text: it.term }), h('dd', { text: it.def }))));
    },
  };
}

/* ---------------------------------------------------------------- notes
   Plain-sentence notes: limitations, caveats, method. `lead` sets the first
   in a larger size. Items may carry a bold opening phrase (`b`). */
export function notes(root) {
  let hd, list;
  return {
    update(d) {
      if (!list) { hd = head(root, d); list = h('ul', { class: 'nt' }); root.append(list); } else hd.set(d.head);
      root.dataset.tone = d.tone || '';
      list.replaceChildren(...d.items.map((it) => h('li', {}, it.b ? h('b', { text: it.b + ' ' }) : null, it.text)));
    },
  };
}

/* ------------------------------------------------------------- pipeline
   How a delivery becomes a statistic: the stages in order (a real sequence,
   so they are numbered), joined by a line along which a pulse travels while
   the block is on screen. The pulse is a CSS animation on transform; it is
   paused offscreen and absent under reduced motion. */
export function pipeline(root) {
  let hd, list;
  return {
    update(d) {
      if (!list) {
        hd = head(root, d);
        list = h('ol', { class: 'pl' });
        root.append(list);
        new IntersectionObserver(([e]) => root.classList.toggle('is-live', e.isIntersecting)).observe(root);
      } else hd.set(d.head);
      list.replaceChildren(...d.steps.map((s, i) => h('li', { class: 'pl-step', style: `--i:${i}` },
        h('span', { class: 'pl-n', text: String(i + 1) }),
        h('span', { class: 'pl-wire', 'aria-hidden': 'true' }, h('span', { class: 'pl-pulse' })),
        h('h3', { class: 'pl-title', text: s.title }),
        s.fig ? h('p', { class: 'pl-fig', text: s.fig }) : null,
        h('p', { class: 'pl-text', text: s.text }))));
    },
  };
}

/* --------------------------------------------------------------- statement
   One large editorial sentence (a verdict, a finding). The figures inside it
   are passed as parts: {t} plain text, {b} emphasised. */
export function statement(root) {
  const p = h('p', { class: 'stm' });
  root.append(p);
  let first = true;
  return {
    update(d) {
      root.dataset.tone = d.tone || '';
      const parts = d.parts.map((x) => (x.b != null ? h('b', { text: x.b }) : x.t));
      if (first || REDUCED()) { p.replaceChildren(...parts); first = false; if (d.uid) reveal(p, d.uid); return; }
      if (p.textContent === d.parts.map((x) => x.b ?? x.t).join('')) return;
      p.getAnimations().forEach((a) => a.cancel());
      p.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 120, fill: 'forwards' }).onfinish = (e) => {
        p.replaceChildren(...parts);
        e.target.cancel();
        p.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }],
          { duration: 320, easing: 'cubic-bezier(.16,1,.3,1)' });
      };
    },
  };
}
