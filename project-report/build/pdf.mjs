// node pdf.mjs <in.html> <out.pdf> <header.html|none> <footer.html|none>
// Prints an HTML file to A4 PDF with headless Chrome (CDP Page.printToPDF).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [inp, out, hdr, ftr] = process.argv.slice(2);
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const port = 9800 + Math.floor(Math.random() * 150);
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'rpt-'));
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`,
  '--no-first-run', '--no-default-browser-check'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, id = 0; const pending = new Map(); const events = [];
for (let i = 0; i < 60 && !ws; i++) {
  try {
    const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const page = list.find((t) => t.type === 'page');
    if (page) ws = new WebSocket(page.webSocketDebuggerUrl);
  } catch {}
  if (!ws) await sleep(200);
}
await new Promise((r) => ws.addEventListener('open', r));
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } else events.push(m);
});
const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
try {
  await send('Page.enable');
  await send('Page.navigate', { url: pathToFileURL(path.resolve(inp)).href });
  for (let i = 0; i < 100 && !events.some((e) => e.method === 'Page.loadEventFired'); i++) await sleep(100);
  await sleep(600);
  const tpl = (f) => (f && f !== 'none' ? fs.readFileSync(f, 'utf8') : '<span></span>');
  const show = (hdr && hdr !== 'none') || (ftr && ftr !== 'none');
  const r = await send('Page.printToPDF', {
    paperWidth: 8.27, paperHeight: 11.69, marginTop: 1, marginBottom: 1, marginLeft: 1.25, marginRight: 1,
    printBackground: true, displayHeaderFooter: !!show, headerTemplate: tpl(hdr), footerTemplate: tpl(ftr),
    preferCSSPageSize: false,
  });
  if (!r.result) throw new Error(JSON.stringify(r.error));
  fs.writeFileSync(out, Buffer.from(r.result.data, 'base64'));
  console.log('pdf', out);
} finally {
  chrome.kill();
}
process.exit(0);
