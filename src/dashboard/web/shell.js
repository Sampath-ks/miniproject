/* App chrome behaviour, mounted once per run (see ui.shell). Not style-isolated:
   it works on Streamlit's own top bar.

   - A selection pill slides between navigation links on a critically damped
     spring, starting from wherever it is on screen, so clicking through pages
     quickly never makes it jump or queue.
   - When the page changes (not on every rerun), the new page's content
     cross-fades in over 220 ms. Content is never hidden while waiting. */

function setupShell() {
  if (window.__ciShell) { window.__ciShell.sync(); return; }
  const state = { pill: null, host: null, active: null, path: location.pathname };
  // The pill moves with a CSS transition (spring curve, see chrome.css): it
  // plays while Streamlit loads the next page, so it must not depend on the
  // main thread. A click mid-flight retargets from where the pill is.
  function place(x, w, immediate) {
    const p = state.pill;
    if (immediate) p.style.transition = 'none';
    p.style.transform = `translateX(${x}px)`;
    p.style.width = `${w}px`;
    if (immediate) { void p.offsetWidth; p.style.transition = ''; }
  }

  function links() { return [...document.querySelectorAll('[data-testid="stTopNavLink"]')]; }

  function ensurePill() {
    const first = links()[0];
    if (!first) return false;
    // the row that holds every link: nearest ancestor containing all of them
    let host = first.parentElement;
    const all = links();
    while (host && !all.every((l) => host.contains(l))) host = host.parentElement;
    if (!host) return false;
    if (state.host !== host) {
      state.host = host;
      if (getComputedStyle(host).position === 'static') host.style.position = 'relative';
      state.pill = document.createElement('span');
      state.pill.className = 'ci-navpill';
      state.pill.setAttribute('aria-hidden', 'true');
      host.prepend(state.pill);
      state.active = null;
    }
    return true;
  }

  function sync() {
    if (!ensurePill()) return;
    const cur = links().find((l) => l.getAttribute('aria-current') === 'page');
    if (!cur) { state.pill.style.opacity = '0'; return; }
    const hr = state.host.getBoundingClientRect();
    const r = cur.getBoundingClientRect();
    const x = r.left - hr.left;
    const first = state.active === null;
    state.pill.style.opacity = '1';
    place(x, r.width, first);
    state.active = cur;
    if (location.pathname !== state.path) {
      state.path = location.pathname;
      pageIn();
    }
  }

  function pageIn() {
    if (REDUCED()) return;
    const main = document.querySelector('[data-testid="stMainBlockContainer"]');
    main?.animate([{ opacity: 0.001, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }],
      { duration: 240, easing: 'cubic-bezier(.23,1,.32,1)' });
  }

  // aria-current moves when the page changes; links re-render on resize/overflow
  // Watch the top bar only: observing the whole page would wake on every
  // counter frame of the content and force a layout read each time.
  let queued = false;
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; sync(); }); } };
  const bar = document.querySelector('[data-testid="stHeader"]') || document.body;
  new MutationObserver(later).observe(bar, {
    subtree: true, attributes: true, attributeFilter: ['aria-current'], childList: true,
  });
  addEventListener('resize', () => { state.active = null; sync(); });
  document.fonts?.ready.then(sync);
  window.__ciShell = { sync };
  sync();
}

export default function () { setupShell(); }
