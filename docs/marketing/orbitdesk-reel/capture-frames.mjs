// Capture frames of orbitdesk-reel.html with headless Chrome over the DevTools protocol.
// Usage:
//   node capture-frames.mjs --out DIR [--fps 30] [--dur 20] [--workers 3] [--format jpeg|png]
//   node capture-frames.mjs --out DIR --times 0,1.5,6.5 --prefix probe --format png
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync, mkdtempSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, arr) => {
  if (v.startsWith('--')) a.push([v.slice(2), arr[i + 1]]);
  return a;
}, []));
const here = dirname(fileURLToPath(import.meta.url));
const html = resolve(args.html || join(here, 'orbitdesk-reel.html'));
const out = resolve(args.out || join(here, 'frames'));
const fps = Number(args.fps || 30), dur = Number(args.dur || 20);
const workers = Number(args.workers || 3);
const format = args.format || 'jpeg';
const prefix = args.prefix || 'frame';
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const port = 9400 + Math.floor(Math.random() * 400);
mkdirSync(out, { recursive: true });

let jobs;
if (args.times) jobs = args.times.split(',').map((t, i) => ({ name: `${prefix}_${String(t).replace('.', 'p')}`, t: Number(t) }));
else jobs = Array.from({ length: Math.round(fps * dur) }, (_, i) => ({ name: `${prefix}_${String(i).padStart(4, '0')}`, t: i / fps }));

const profile = mkdtempSync(join(tmpdir(), 'reel-chrome-'));
const chrome = spawn(CHROME, [
  '--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  '--hide-scrollbars', '--force-device-scale-factor=1', '--window-size=1080,1920',
  '--disable-gpu-vsync', '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function waitForChrome() {
  for (let i = 0; i < 80; i++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/json/version`); if (r.ok) return; } catch {}
    await sleep(150);
  }
  throw new Error('Chrome did not start');
}

class Client {
  constructor(ws) { this.ws = ws; this.id = 0; this.pending = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && this.pending.has(m.id)) { const { res, rej } = this.pending.get(m.id); this.pending.delete(m.id); m.error ? rej(new Error(m.error.message)) : res(m.result); } }; }
  send(method, params = {}) { const id = ++this.id; this.ws.send(JSON.stringify({ id, method, params })); return new Promise((res, rej) => this.pending.set(id, { res, rej })); }
}
async function open(url) {
  const r = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' });
  const target = await r.json();
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  const c = new Client(ws);
  await c.send('Page.enable');
  await c.send('Emulation.setDeviceMetricsOverride', { width: 1080, height: 1920, deviceScaleFactor: 1, mobile: false });
  await c.send('Page.navigate', { url });
  for (let i = 0; i < 200; i++) {
    const r = await c.send('Runtime.evaluate', { expression: 'window.__ready===true', returnByValue: true });
    if (r.result.value) break; await sleep(150);
  }
  const f = await c.send('Runtime.evaluate', { expression: "document.fonts.check('800 40px Inter') && document.fonts.check('500 40px Inter')", returnByValue: true });
  if (!f.result.value) console.error('WARNING: Inter did not load, text will use a fallback font');
  await sleep(400);
  return c;
}

await waitForChrome();
const url = 'file://' + html;
const t0 = Date.now();
let done = 0;
async function worker(k) {
  const c = await open(url);
  for (let i = k; i < jobs.length; i += workers) {
    const j = jobs[i];
    const file = join(out, `${j.name}.${format === 'jpeg' ? 'jpg' : 'png'}`);
    if (args.resume && existsSync(file)) { done++; continue; }
    let shot;
    for (let attempt = 0; attempt < 5; attempt++) {
      try {
        await c.send('Runtime.evaluate', { expression: `render(${j.t})` });
        shot = await c.send('Page.captureScreenshot', { format, ...(format === 'jpeg' ? { quality: 95 } : {}), fromSurface: true, clip: { x: 0, y: 0, width: 1080, height: 1920, scale: 1 } });
        break;
      } catch (e) { console.error(`retry ${j.name} (${e.message})`); await sleep(300 * (attempt + 1)); }
    }
    if (!shot) throw new Error(`could not capture ${j.name}`);
    writeFileSync(file, Buffer.from(shot.data, 'base64'));
    done++;
    if (done % 50 === 0) console.log(`${done}/${jobs.length} frames, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
}
try {
  await Promise.all(Array.from({ length: Math.min(workers, jobs.length) }, (_, k) => worker(k)));
  console.log(`done: ${jobs.length} frames in ${((Date.now() - t0) / 1000).toFixed(0)} s -> ${out}`);
} finally {
  chrome.kill('SIGKILL');
}
process.exit(0);
