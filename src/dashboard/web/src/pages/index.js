/* The analysis pages' component: one mount renders one block. Streamlit keeps
   a components-v2 element across reruns and calls this again with new data,
   so a block is built once and then updated in place: figures roll, bars
   re-scale, rows re-sort, names swap in their masks. Nothing is rebuilt on a
   rerun, so nothing replays an entrance. Strings are set with textContent. */
import { masthead, figures, glossary, notes, pipeline, statement } from './type.js';
import { bars, linesChart, scatter, heat, band, share, range } from './charts.js';
import { rank, versus, order, timeline } from './boards.js';
import { head, forget } from './kit.js';

/* A section heading on its own, for a section whose controls are Streamlit widgets. */
function heading(root) {
  let hd;
  return { update(d) { if (!hd) hd = head(root, d); else hd.set(d.head); } };
}

const BLOCKS = { heading, masthead, figures, glossary, notes, pipeline, statement, bars, lines: linesChart, scatter, heat, band, share, range, rank, versus, order, timeline };

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  // parentElement is the component's ShadowRoot, where ':scope' matches nothing,
  // so look through its direct children (a missed lookup appended a second block
  // under the first on every rerun with new data: two players on one page)
  let root = [...parentElement.children].find((el) => el.classList.contains('pg')) || null;
  for (const extra of [...parentElement.children].filter((el) => el.classList.contains('pg') && el !== root)) extra.remove();
  if (root && root.dataset.kind !== data.kind) { root.remove(); root = null; }
  if (!root) {
    root = h('div', { class: `pg pg-${data.kind}`, 'data-kind': data.kind });
    parentElement.append(root);
  }
  root.dataset.space = data.space || '';
  root.__fire = (v) => setTriggerValue('action', { ...v, t: Date.now() });
  if (!root.__block) {
    const make = BLOCKS[data.kind];
    if (!make) { root.textContent = `Unknown block: ${data.kind}`; return; }
    root.__block = make(root, (v) => root.__fire(v));
  }
  root.__block.update(data);
  // on unmount (and only once the root has really gone) let the page be collected
  return () => setTimeout(() => { if (!root.isConnected) forget(root); }, 0);
}
