// SPDX-License-Identifier: MIT
// Opens the page in headless Chrome and looks at it: node shots.mjs OUTDIR [WIDTHxHEIGHT] [versions,... or all] [what,... of: closed back apart cut swap compare ghost skins core]
// DARK=1: the dark theme
//   node shots.mjs --thumbs      draws data/NAME.png, the small pictures of the strip: run it once after build.py
// Prints whatever the page writes to its console.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { open } from './chrome.mjs';

const HERE = import.meta.dirname, thumbs = process.argv[2] === '--thumbs';
const [, , out = '.', size = '1400x850', which = 'all', what = 'closed,back,apart,cut,swap,compare'] = process.argv, [W, H] = (thumbs ? '1400x850' : size).split('x').map(Number);
const { send, run, pause, close } = await open(W, H, !!process.env.DARK);
const shot = async name => { await pause(120); const r = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(out, `${name}.png`), Buffer.from(r.data, 'base64')); console.log(name); };
const all = await run('return [...viewer.ALL.keys()]'), list = which === 'all' ? all : which.split(',');
if (thumbs) {
  for (const id of all) { await run(`await viewer.show('${id}'); viewer.finish()`); const url = await run('return viewer.thumbnail(204, 150)'); writeFileSync(join(HERE, 'data', `${id}.png`), Buffer.from(url.split(',')[1], 'base64')); }
  console.log(`${all.length} thumbnails`);
} else {
  mkdirSync(out, { recursive: true });
  for (const id of list) {
    await run(`viewer.setApart(0); viewer.setCut(0); await viewer.show('${id}'); viewer.fly(viewer.DIRS.start, viewer.around()); viewer.finish()`);
    if (what.includes('closed')) await shot(`${id}-closed`);
    if (what.includes('back')) { await run('viewer.fly([212, 16], viewer.around()); viewer.finish()'); await shot(`${id}-back`); await run('viewer.fly(viewer.DIRS.start, viewer.around()); viewer.finish()'); }
    if (what.includes('apart')) { for (const t of [.35, 1]) { await run(`for (let t = 0; t <= ${t}; t += .05) viewer.setApart(t); viewer.setApart(${t}); viewer.finish()`); await shot(`${id}-apart-${t * 100}`); } await run('viewer.setApart(0); viewer.finish()'); }
    if (what.includes('ghost')) {
      await run('viewer.ghostCase(); viewer.finish()'); await shot(`${id}-ghost`);
      await run('viewer.openParts(true); viewer.finish()'); await shot(`${id}-ghost-panel`);
      await run('viewer.openParts(false); viewer.fly([212, 16], viewer.around()); viewer.finish()'); await shot(`${id}-ghost-back`);
      await run('for (let t = 0; t <= 1; t += .05) viewer.setApart(t); viewer.setApart(1); viewer.finish()'); await shot(`${id}-ghost-apart`);
      await run('viewer.setApart(0); viewer.allSolid(); viewer.fly(viewer.DIRS.start, viewer.around()); viewer.finish()');
    }
    if (what.includes('skins')) {
      await run('viewer.ghostSkins(); viewer.finish()'); await shot(`${id}-skins`);
      await run('viewer.fly([212, 16], viewer.around()); viewer.finish()'); await shot(`${id}-skins-back`);
      await run('viewer.allSolid(); viewer.fly(viewer.DIRS.start, viewer.around()); viewer.finish()');
    }
    if (what.includes('core') && await run('return !document.querySelector("#core").hidden')) {
      await run('viewer.showCore(); viewer.finish()'); await shot(`${id}-core`);
      await run('await viewer.openCompare(); viewer.finish()'); await shot(`${id}-core-compare`);
      await run('viewer.closeCompare(); viewer.showCore(); viewer.finish()');
    }
    if (what.includes('cut')) { await run('viewer.fly([55, 12], viewer.around()); viewer.finish(); viewer.setCut(.45); viewer.finish()'); await shot(`${id}-cut`); await run('viewer.setCut(0); viewer.fly(viewer.DIRS.start, viewer.around()); viewer.finish()'); }
    if (what.includes('swap')) {
      const steps = await run('viewer.openSwap(); viewer.finish(); return viewer.swap?.steps.map(s => s.keys.length)');
      for (let i = 0; i < steps?.length; i++) { await run(`viewer.go(${i}); viewer.finish()`); await shot(`${id}-swap-${i + 1}`); }
      await run('viewer.closeSwap(); viewer.finish()');
    }
    if (what.includes('compare')) { await run('await viewer.openCompare(); viewer.finish()'); await shot(`${id}-compare`); await run('viewer.setApart(.8); viewer.finish()'); await shot(`${id}-compare-apart`); await run('viewer.setApart(0); viewer.closeCompare(); viewer.finish()'); }
  }
}
await close(); process.exit(0);
