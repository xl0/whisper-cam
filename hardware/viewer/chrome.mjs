// SPDX-License-Identifier: MIT
// For shots.mjs and hands.mjs: serves this folder on 127.0.0.1, opens the page in headless Chrome and waits until a model is shown.
// open(width, height, dark) -> { send(method, params) of the DevTools protocol, run(code) in the page, pause(ms), close(), errors }
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export async function open(W, H, dark = false) {
  const port = 8200 + process.pid % 700, home = mkdtempSync(join(tmpdir(), 'viewer-')), errors = [];
  const server = spawn('python3', ['-m', 'http.server', String(port), '--bind', '127.0.0.1', '--directory', import.meta.dirname], { stdio: 'ignore' });
  const chrome = spawn('nice', ['google-chrome', '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${home}`, '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--hide-scrollbars', '--no-first-run', `--window-size=${W},${H}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const address = await new Promise(r => { let s = ''; chrome.stderr.on('data', d => { s += d; const m = s.match(/ws:\/\/127\.0\.0\.1:(\d+)/); if (m) r(m[1]); }); });
  const page = (await (await fetch(`http://127.0.0.1:${address}/json`)).json()).find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl), waiting = new Map();
  await new Promise(r => { ws.onopen = r; });
  let n = 0;
  const said = (...a) => { errors.push(a.join(' ')); console.log(...a); };
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id) { waiting.get(m.id)(m.result ?? m); waiting.delete(m.id); }
    else if (m.method === 'Runtime.exceptionThrown') said('EXCEPTION', m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    else if (m.method === 'Runtime.consoleAPICalled') said('console', m.params.type, ...m.params.args.map(a => a.value ?? a.description));
    else if (m.method === 'Log.entryAdded') said('log', m.params.entry.level, m.params.entry.text, m.params.entry.url ?? '');
  };
  const send = (method, params = {}) => new Promise(r => { waiting.set(++n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  const run = async code => {
    const r = await send('Runtime.evaluate', { expression: `(async () => { ${code} })()`, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) said('FAILED', code.slice(0, 80), r.exceptionDetails.exception?.description);
    return r.result?.value;
  };
  const close = async () => { await Promise.race([send('Browser.close'), pause(1500)]); server.kill(); await pause(700); rmSync(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); };
  await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: W < 700 });
  if (W < 700) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 2 });
  if (dark) await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
  await send('Page.navigate', { url: `http://127.0.0.1:${port}/` });
  for (let i = 0; i < 200 && !await run('return !!globalThis.viewer?.now'); i++) await pause(200);
  return { send, run, pause, close, errors };
}
