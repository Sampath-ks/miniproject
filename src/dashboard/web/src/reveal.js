/* Section headings rise out of their masks the first time they scroll into
   view, once per browser session. Triggered by an IntersectionObserver and
   played as a compositor transition (transform only), so nothing runs per
   scroll frame; normal scrolling is never held or slowed. Under reduced
   motion the headings are simply there. */
const KEY = 'ov2:rv';
const done = () => { try { return new Set(JSON.parse(sessionStorage.getItem(KEY)) || []); } catch { return new Set(); } };

export function revealHeadings(root) {
  if (REDUCED()) return;
  const shown = done();
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      e.target.classList.add('is-in');
      shown.add(e.target.id);
      try { sessionStorage.setItem(KEY, JSON.stringify([...shown])); } catch {}
    }
  }, { rootMargin: '0px 0px -12% 0px' });
  for (const el of root.querySelectorAll('.rv')) {
    if (shown.has(el.id)) continue;
    el.classList.add('is-pending');
    io.observe(el);
  }
}
