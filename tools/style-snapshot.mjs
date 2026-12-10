// Usage: node tools/style-snapshot.mjs <baseUrl> <outDir> [--shots]
// Captures computed styles of every visible element on every page (light/dark, 1280/390)
// so a CSS refactor can be verified property-by-property. Requires Google Chrome.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const [base, out, flag] = process.argv.slice(2);
if (!base || !out) { console.error('usage: node tools/style-snapshot.mjs http://127.0.0.1:8001 <outDir> [--shots]'); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const pages = fs.readdirSync(new URL('../web/', import.meta.url)).filter(f => f.endsWith('.html')).map(f => f.slice(0, -5));
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const port = 19000 + Math.floor(Math.random() * 900);
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'snap-'));
const proc = spawn(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws;
for (let i = 0; i < 60 && !ws; i++) { try { const t = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); const p = t.find(x => x.type === 'page'); if (p) ws = new WebSocket(p.webSocketDebuggerUrl); } catch {} await sleep(250); }
if (ws.readyState !== 1) await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map(); const errors = [];
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails?.exception?.description || m.params.exceptionDetails?.text); };
const cmd = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => { const r = await Promise.race([cmd('Runtime.evaluate', { expression: expr, returnByValue: true }), sleep(8000).then(() => null)]); return r?.result?.result?.value; };
await cmd('Page.enable'); await cmd('Runtime.enable');

const PROPS = ['display','position','top','left','width','height','margin-top','margin-bottom','margin-left','margin-right','padding-top','padding-bottom','padding-left','padding-right','color','background-color','background-image','border-top-width','border-top-color','border-left-color','border-left-width','border-radius','box-shadow','font-family','font-size','font-weight','line-height','letter-spacing','text-transform','text-decoration-line','grid-template-columns','gap','flex-wrap','justify-content','align-items','opacity','z-index','overflow-x','white-space','backdrop-filter','transform','outline-style'];
const collect = `(() => { const P=${JSON.stringify(PROPS)}; const out=[]; const path=e=>{const a=[];while(e&&e.nodeType===1&&a.length<12){let s=e.tagName.toLowerCase();if(e.id)s+='#'+e.id;else{const p=e.parentElement;if(p)s+=':'+[...p.children].indexOf(e);}a.unshift(s);e=e.parentElement;}return a.join('>');};
  for (const el of document.querySelectorAll('body *')) { if (['SCRIPT','STYLE','svg','path','circle','line','rect','text','g','polyline','polygon'].includes(el.tagName)) continue; const cs=getComputedStyle(el); if (cs.display==='none') continue; const o={}; for (const p of P) o[p]=cs.getPropertyValue(p); out.push([path(el), o]); for (const ps of ['::before','::after']) { const c=getComputedStyle(el,ps); if (c.content && c.content!=='none' && c.content!=='normal') { const q={content:c.content}; for (const p of P) q[p]=c.getPropertyValue(p); out.push([path(el)+ps,q]); } } } return out; })()`;

const jobs = [];
for (const p of pages) for (const theme of ['light', 'dark']) for (const w of [1280, 390]) jobs.push([p, theme, w]);
const result = {};
for (const [p, theme, w] of jobs) {
  const mobile = w < 600;
  await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile });
  await cmd('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await cmd('Page.navigate', { url: `${base}/${p}.html` }); await sleep(500);
  await ev(`['traffic-tour-dismissed','traffic-tour-done','traffic-guest-choice'].forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('traffic-usage-lab-theme','${theme}');localStorage.setItem('traffic-language','vi')`);
  errors.length = 0;
  await cmd('Page.navigate', { url: `${base}/${p}.html` }); await sleep(1800);
  await ev(`document.querySelectorAll('dialog[open]').forEach(d=>d.close());document.querySelectorAll('details[open]').forEach(d=>d.open=false)`);
  await sleep(150);
  const key = `${p}|${theme}|${w}`;
  result[key] = { styles: await ev(collect), errors: [...errors] };
  if (flag === '--shots') {
    const h = Math.min(await ev('document.documentElement.scrollHeight'), 3000);
    await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile }); await sleep(250);
    const s = await cmd('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(path.join(out, `${p}-${theme}-${w}.png`), Buffer.from(s.result.data, 'base64'));
  }
  process.stdout.write('.');
}
fs.writeFileSync(path.join(out, 'styles.json'), JSON.stringify(result));
console.log(`\n${Object.keys(result).length} snapshots -> ${out}`);
ws.close(); proc.kill(); fs.rmSync(prof, { recursive: true, force: true });
