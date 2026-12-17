/* Motion core shared by every component (prepended to each component's JS).

   One requestAnimationFrame ticker drives every spring on the page, so a busy
   frame costs one callback, not one per value. A spring is retargeted from its
   live value and velocity, never restarted, so an animation interrupted halfway
   (a second click, a filter change mid-flight) bends towards the new target
   instead of jumping. Springs use Apple's two designer parameters:
   response (seconds, how fast it gets there) and damping ratio (1 = no bounce).
   Values are written straight to element.style (transform / opacity only);
   nothing here causes a layout. */

const REDUCED = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

const Ticker = (() => {
  const live = new Set();
  let raf = 0;
  let last = 0;
  function frame(now) {
    const dt = Math.min((now - (last || now)) / 1000, 1 / 30); // clamp: a stalled tab never jumps
    last = now;
    for (const s of live) if (s.step(dt)) live.delete(s);
    raf = live.size ? requestAnimationFrame(frame) : 0;
    if (!raf) last = 0;
  }
  return {
    add(s) { live.add(s); if (!raf) raf = requestAnimationFrame(frame); },
    remove(s) { live.delete(s); },
  };
})();

class Spring {
  constructor(value, onUpdate, { response = 0.4, damping = 1 } = {}) {
    this.value = value; this.target = value; this.velocity = 0;
    this.onUpdate = onUpdate;
    this.configure({ response, damping });
  }
  configure({ response, damping }) {
    this.k = (2 * Math.PI / response) ** 2;          // stiffness, mass 1
    this.c = 4 * Math.PI * damping / response;       // damping coefficient
  }
  set(target, { immediate = false, velocity } = {}) {
    this.target = target;
    if (velocity !== undefined) this.velocity = velocity;
    if (immediate || REDUCED()) {
      this.value = target; this.velocity = 0; Ticker.remove(this); this.onUpdate(target);
      return;
    }
    Ticker.add(this);
  }
  jump(value) { this.value = value; this.velocity = 0; this.onUpdate(value); }
  step(dt) {
    // semi-implicit Euler in 4 substeps: stable for stiff, short springs
    const h = dt / 4;
    for (let i = 0; i < 4; i++) {
      const a = -this.k * (this.value - this.target) - this.c * this.velocity;
      this.velocity += a * h;
      this.value += this.velocity * h;
    }
    const settled = Math.abs(this.velocity) < 0.01 * (this.scale || 1)
      && Math.abs(this.value - this.target) < 0.001 * (this.scale || 1);
    if (settled) { this.value = this.target; this.velocity = 0; }
    this.onUpdate(this.value);
    return settled;
  }
}

/* A number that counts to its new value on a spring, formatted with tabular
   numerals. Interrupting it mid-count continues from the shown figure. */
class Counter {
  constructor(el, format, opts = {}) {
    this.el = el; this.format = format;
    this.instant = !!opts.instant;   // supporting figures: no count, just the new value
    delete opts.instant;
    // write only when the shown text changes (a settling spring repeats the
    // same figure), and into the existing text node rather than replacing it
    this.spring = new Spring(0, (v) => this.show(this.format(v)), { response: 0.55, ...opts });
    this.first = true;
  }
  show(t) {
    if (t === this.shown) return;
    this.shown = t;
    const n = this.el.firstChild;
    if (n && n.nodeType === 3 && !n.nextSibling) n.data = t;
    else this.el.textContent = t;
  }
  to(v, { fromZero = false } = {}) {
    if (v === null || v === undefined || Number.isNaN(v)) { this.show('–'); this.first = true; return; }
    this.spring.scale = Math.max(1, Math.abs(v)) ;
    if (this.first) {
      this.first = false;
      if (!fromZero) { this.spring.jump(v); this.spring.target = v; return; }
      this.spring.jump(0);
    }
    this.spring.set(v, { immediate: this.instant });
  }
}

const NUMBER_FORMAT = new Intl.NumberFormat('en-GB');
const fmtInt = (v) => NUMBER_FORMAT.format(Math.round(v));
const fmtFixed = (d) => (v) => v.toFixed(d);

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v === null || v === undefined) continue;
    if (k === 'class') el.className = v;
    else if (k === 'text') el.textContent = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) if (c != null) el.append(c.nodeType ? c : document.createTextNode(c));
  return el;
}

/* Segmented control with a sliding selection pill. Segments share one width
   (grid 1fr) so the pill only ever translates: composite-only, interruptible. */
function segmented(container, { options, value, label, onChange }) {
  container.classList.add('seg');
  container.setAttribute('role', 'radiogroup');
  container.setAttribute('aria-label', label);
  container.style.setProperty('--n', options.length);
  const pill = h('span', { class: 'seg-pill', 'aria-hidden': 'true' });
  container.replaceChildren(pill);
  const buttons = options.map((o, i) => {
    const b = h('button', { type: 'button', role: 'radio', class: 'seg-opt', 'data-v': o.value, text: o.label });
    b.addEventListener('click', () => api.select(o.value, true));
    b.addEventListener('keydown', (e) => {
      const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const next = options[(i + d + options.length) % options.length];
      api.select(next.value, true);
      buttons[options.indexOf(next)].focus();
    });
    container.append(b);
    return b;
  });
  // CSS transition on transform (spring curve): runs on the compositor and
  // retargets from the pill's current position when clicked mid-flight
  const move = (i, immediate) => {
    if (immediate) { pill.style.transition = 'none'; }
    pill.style.transform = `translateX(${i * 100}%)`;
    if (immediate) { void pill.offsetWidth; pill.style.transition = ''; }
  };
  const api = {
    value,
    select(v, user = false) {
      const i = Math.max(0, options.findIndex((o) => o.value === v));
      api.value = options[i].value;
      buttons.forEach((b, j) => {
        b.setAttribute('aria-checked', String(i === j));
        b.tabIndex = i === j ? 0 : -1;
      });
      move(i, !user && !api.ready);
      if (user && onChange) onChange(api.value);
    },
    setOptions() {},
  };
  const i0 = Math.max(0, options.findIndex((o) => o.value === value));
  api.select(options[i0].value);
  api.ready = true;
  return api;
}

/* Text tabs with an underline that slides and stretches to the chosen tab.
   transform-origin left + scaleX of a 1px line: no layout, no repaint of text. */
function tabs(container, { options, value, label, onChange }) {
  container.classList.add('tabs');
  container.setAttribute('role', 'tablist');
  container.setAttribute('aria-label', label);
  const line = h('span', { class: 'tabs-line', 'aria-hidden': 'true' });
  container.replaceChildren(line);
  const buttons = options.map((o, i) => {
    const b = h('button', { type: 'button', role: 'tab', class: 'tab', text: o.label });
    b.addEventListener('click', () => api.select(o.value, true));
    b.addEventListener('keydown', (e) => {
      const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const next = options[(i + d + options.length) % options.length];
      api.select(next.value, true);
      buttons[options.indexOf(next)].focus();
    });
    container.append(b);
    return b;
  });
  function measure(i, immediate) {
    const b = buttons[i];
    if (!b || !b.offsetWidth) return;
    if (immediate) line.style.transition = 'none';
    line.style.transform = `translateX(${b.offsetLeft}px) scaleX(${b.offsetWidth})`;
    if (immediate) { void line.offsetWidth; line.style.transition = ''; }
  }
  const api = {
    value,
    select(v, user = false, immediate = false) {
      const i = Math.max(0, options.findIndex((o) => o.value === v));
      api.value = options[i].value;
      buttons.forEach((b, j) => { b.setAttribute('aria-selected', String(i === j)); b.tabIndex = i === j ? 0 : -1; });
      measure(i, immediate);
      if (user && onChange) onChange(api.value);
    },
  };
  api.select(value, false, true);
  // fonts and container width settle after mount: re-measure without animating
  new ResizeObserver(() => measure(options.findIndex((o) => o.value === api.value), true)).observe(container);
  document.fonts?.ready.then(() => measure(options.findIndex((o) => o.value === api.value), true));
  return api;
}
