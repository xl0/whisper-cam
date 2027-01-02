// SPDX-License-Identifier: MIT
// Uses the page as a person does, with real mouse, touch, wheel and key events in headless Chrome: node hands.mjs [WIDTHxHEIGHT]
// Each line: what was done, ok or FAILED. Ends with 1 if anything failed or the console had an error.
import { open } from './chrome.mjs';

const [W, H] = (process.argv[2] ?? '1400x850').split('x').map(Number), touch = W < 700;
const { send, run, pause, close, errors } = await open(W, H);
let bad = 0;
const check = (what, ok, more = '') => { if (!ok) bad++; console.log(ok ? 'ok    ' : 'FAILED', what, more); };
const state = () => run('const o = viewer.view(); return { a: o.a, e: o.e, d: o.d, x: o.at.x, y: o.at.y, now: viewer.now.id, step: viewer.swap?.i ?? null }');
const still = async () => { for (let i = 0; i < 300 && await run('return viewer.busy'); i++) await pause(60); await pause(500); };
const centre = id => run(`const r = document.querySelector('${id}').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.left, r.width]`);
const mouse = (type, x, y, more = {}) => send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseMoved' ? 1 : 0, clickCount: 1, ...more });
async function press(id) {
  if (id.startsWith('#strip')) { await run(`document.querySelector('${id}').scrollIntoView({ inline: 'center', behavior: 'instant' })`); await pause(200); }
  const [x, y] = await centre(id);
  if (touch) { await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }); await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); }
  else { await mouse('mousePressed', x, y); await mouse('mouseReleased', x, y); }
  await pause(150);
}
async function drag(x0, y0, x1, y1, fingers = 1, more = {}) {
  const at = k => Array.from({ length: fingers }, (_, i) => ({ x: x0 + (x1 - x0) * k * (i ? -1 : 1) + i * 90, y: y0 + (y1 - y0) * k, id: i }));
  if (touch) { await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) }); for (let k = 1; k <= 8; k++) { await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(k / 8) }); await pause(30); } await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); }
  else { await mouse('mousePressed', x0, y0, { buttons: 1, ...more }); for (let k = 1; k <= 8; k++) { await mouse('mouseMoved', x0 + (x1 - x0) * k / 8, y0 + (y1 - y0) * k / 8, more); await pause(30); } await mouse('mouseReleased', x1, y1, more); }
  await pause(900);
}
const key = async (k, more = {}) => { await send('Input.dispatchKeyEvent', { type: 'keyDown', key: k, ...more }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, ...more }); await pause(900); };

const cx = W / 2 + (touch ? 0 : 100), cy = touch ? H * .42 : H * .4;
await still();
let a = await state(), b;
check('starts with shield', a.now === 'shield');
await drag(cx, cy, cx - 90, cy + 20); b = await state();
check('dragging turns', Math.abs(b.a - a.a) > .1, `${a.a.toFixed(2)} -> ${b.a.toFixed(2)}`);
a = b;
if (touch) { await drag(cx - 20, cy, cx - 70, cy, 2); b = await state(); check('two fingers zoom', Math.abs(Math.log(b.d / a.d)) > .05, `${a.d.toFixed(0)} -> ${b.d.toFixed(0)}`); }
else {
  await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: cx, y: cy, deltaX: 0, deltaY: -240 }); await pause(900); b = await state();
  check('the wheel zooms', b.d < a.d * .98, `${a.d.toFixed(0)} -> ${b.d.toFixed(0)}`); a = b;
  await drag(cx, cy, cx + 60, cy, 1, { button: 'right', buttons: 2 }); b = await state();
  check('the right button moves', Math.abs(b.x - a.x) > 2);
  a = b; await key('ArrowLeft'); b = await state(); check('arrow key turns', Math.abs(b.a - a.a) > .05);
  a = b; await key('+'); b = await state(); check('plus zooms', b.d < a.d * .95);
  a = b; await key('ArrowUp', { modifiers: 8 }); b = await state(); check('shift and arrow move', Math.abs(b.y - a.y) > 1);
  await key('0'); await still(); b = await state(); check('0 resets', Math.abs(b.a - .593) < .02, b.a.toFixed(3));
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cx, y: cy, buttons: 0 }); await pause(300);
}
if (touch) { await press('#v-reset'); await still(); await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: cx, y: cy }] }); await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await pause(300); }
const named = touch ? ['#pick', '#p-name'] : ['#tip', '#tip'];
check('a part is named', await run(`return !document.querySelector('${named[0]}').hidden`), await run(`return document.querySelector('${named[1]}').textContent`));
await press('#v-back'); await still(); b = await state(); check('Back', Math.abs(Math.abs(b.a) - Math.PI) < .02);
a = b; await press('#strip button[data-id=bevel37b]'); await still(); b = await state();
check('another version, the same view', b.now === 'bevel37b' && Math.abs(Math.abs(b.a) - Math.abs(a.a)) < .01 && Math.abs(b.d / a.d - 1) < .01);
await press('#v-reset'); await still();
for (const s of ['apart', 'cut']) {
  const [, y, left, width] = await centre(`#${s}`), from = await state();
  await drag(left + 9, y, left + width * .7, y);
  const v = await run(`return +document.querySelector('#${s}').value`); check(`slider: ${s}`, v > 50 && v < 90, v);
  await drag(left + width * .7, y, left + 2, y); await still();
  const to = await state(); check(`${s} back to 0: the view of before`, await run(`return +document.querySelector('#${s}').value`) === 0 && Math.abs(to.a - from.a) < .01 && Math.abs(to.d / from.d - 1) < .01, `${from.d.toFixed(0)} -> ${to.d.toFixed(0)}`);
}
// solid, ghost, hidden
const spot = [touch ? cx + 40 : cx, cy], look = n => run(`const p = viewer.now.parts.get('${n}'); return p && viewer.lookOf(p)`), open2 = () => run('return !document.querySelector("#pick").hidden');
const tap = async (x, y) => { if (touch) { await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }); await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); } else { await mouse('mouseMoved', x, y, { buttons: 0 }); await mouse('mousePressed', x, y, { buttons: 1 }); await mouse('mouseReleased', x, y); } await still(); };
await run('viewer.fly(viewer.DIRS.front, viewer.around())'); await still();
await tap(...spot); check('a tap opens the buttons of a part', await open2(), await run('return document.querySelector("#p-name").textContent'));
await press('#p-one'); await pause(300); check('Ghost', await look('plate') === 'ghost' && !await open2());
await tap(...spot); const behind = await run('return document.querySelector("#p-name").textContent'); check('a tap goes through the ghost', behind !== 'front plate', behind);
await press('#p-hide'); check('Hide', await run('return [...viewer.now.parts.values()].some(p => viewer.lookOf(p) === "hidden")'));
await tap(...spot); await press('#p-only'); check('Only this', await run('const s = new Set([...viewer.now.parts.values()].filter(p => viewer.lookOf(p) === "solid").map(p => p.unit)); return s.size') === 1);
await run('viewer.allSolid()'); await tap(...spot); await tap(touch ? 380 : 345, touch ? 560 : 640); check('a tap beside closes them', !await open2(), await run('return document.querySelector("#p-name").textContent'));
await tap(...spot); await drag(cx, cy, cx - 60, cy); check('dragging is no tap', !await open2());
await press('#v-parts'); await pause(300); await press('#p-case'); await pause(300);
check('Ghost the case', await look('core') === 'ghost' && await look('front_piece') === 'ghost' && await look('carrier_board') === 'solid' && await look('screen') === 'solid');
await press('#p-skins'); await pause(300); check('Ghost front and back', await look('front_piece') === 'ghost' && await look('back_piece') === 'ghost' && await look('screen') === 'ghost' && await look('core') === 'solid' && await look('door_left') === 'solid');
await press('#p-case'); await pause(300);
await press('#layers li[data-id=foam] button[data-look=hidden]'); check('a layer hidden in the list', await look('foam') === 'hidden');
await press('#p-close'); await press('#strip button[data-id=exo37b]'); await still(); check('another version keeps it', await look('foam') === 'hidden' && await look('core') === 'ghost');
await press('#strip button[data-id=bevel37b]'); await still();
await press('#battery'); await still(); check('the battery mode has its own', await run('const p = viewer.now.parts; return p.get("battery_left").seenAs === 1 && p.get("foam").seenAs < .01 && p.get("core").seenAs > .1 && p.get("well_left").seenAs > .2'));
await press('#s-close'); await still(); check('and gives back what was', await run('const p = viewer.now.parts; return p.get("core").seenAs < .2 && p.get("foam").seenAs === 0 && p.get("carrier_board").seenAs === 1'));
if (!touch) {
  await key('a'); check('key A', await look('core') === 'solid');
  await run('viewer.fly(viewer.DIRS.front, viewer.around())'); await still(); await mouse('mouseMoved', ...spot, { buttons: 0 }); await pause(300);
  await key('g'); check('key G', await look('plate') === 'ghost'); await key('a'); await key('h'); check('key H', await look('plate') === 'hidden'); await key('a');
}
await run('viewer.allSolid(); viewer.setLayer("foam", "ghost")'); await press('#core'); await still(); b = await state();
check('Show the core', await look('core') === 'solid' && await look('back_piece') === 'hidden' && Math.abs(b.a) > 2);
await press('#strip button[data-id=exo37b]'); await still(); check('the core view stays with another version', await look('back_piece') === 'hidden' && await run('return document.querySelector("#core").getAttribute("aria-pressed")') === 'true');
await press('#core'); await still(); check('and gives back what was', await look('back_piece') === 'solid' && await look('foam') === 'ghost', `${await look('back_piece')} ${await look('foam')}`);
await press('#core'); await still(); await run('location.hash = "#pistol"'); await pause(500); await still(); check('a version without such a core: all as it was', (await state()).now === 'pistol' && await look('front_shell') === 'solid' && await look('foam') !== 'hidden');
await run('location.hash = "#bevel"'); await pause(500); await still(); check('a plain name opens the newest of its shape', (await state()).now === 'bevel37b');
await press('#core'); await still(); a = await state(); await press('#compare'); await still(); b = await state(); check('compare keeps the view of the core from behind', Math.abs(Math.abs(a.a) - Math.abs(b.a)) < .02 && Math.abs(b.a) > 2); await press('#compare'); await still(); await press('#core'); await still();
await run('location.hash = "#mono"'); await pause(500); await still(); check('a link opens its group', (await state()).now === 'mono' && await run('const s = document.querySelector("#strip button[data-id=mono]").closest("section"); return !s.classList.contains("shut") && document.querySelectorAll("#strip section")[3].classList.contains("shut")'));
await run('document.querySelector("#strip button[data-id=mono]").closest("section").querySelector("h3 button").click()'); check('a group folds up', await run('return document.querySelector("#strip button[data-id=mono]").offsetParent === null'));
await press('#strip button[data-id=bevel37b]'); await still();
await run('viewer.allSolid()'); await press('#v-reset'); await still();
await press('#battery'); await still(); check('battery: step 1', (await state()).step === 0);
await press('#s-next'); await still(); await press('#s-next'); await still(); check('Next twice', (await state()).step === 2);
await press('#s-back'); await still(); check('Back', (await state()).step === 1);
await press('#s-next'); await press('#s-next'); await press('#s-next'); await still(); check('Next quickly three times', (await state()).step === 4);
check('the new battery is in, the old one gone', await run('const p = viewer.now.parts; return p.get("fresh_battery_left").alpha === 1 && p.get("fresh_battery_left").move.length() < .01 && p.get("battery_left").alpha === 0'));
await press('#s-play');
let end = false;
for (let i = 0; i < 400 && !end; i++) { await pause(200); end = await run('return viewer.swap.i === viewer.swap.steps.length - 1 && !viewer.swap.playing'); }
check('Play goes to the end and stops', end);
await press('#s-close'); await still(); check('Close: all in its place', await run('return [...viewer.now.parts.values()].every(p => p.move.length() < .01 && p.alpha === (p.fresh ? 0 : 1))'));
await press('#compare'); await still(); check('compare: the same shape in the other depth', await run('return !document.querySelector("#half").hidden && document.querySelector("#second").textContent') === 'Bevel, first core');
await press('#strip button[data-id=exo37b]'); await still(); check('the strip changes the second one', await run('return document.querySelector("#second").textContent') === 'Exo, second core');
await press('#compare'); await still(); check('compare closed', await run('return document.querySelector("#half").hidden && viewer.now.id') === 'bevel37b');
await press('#lime'); check('signal colour', await run('return viewer.now.parts.get("latch_left").mats[0].color.g') > .6);
await press('#v-turn'); a = await state(); await pause(4000); b = await state(); check('Turn', Math.abs(a.a - b.a) > .02, 'slow without a graphics card'); await press('#v-turn');
check('nothing wider than the screen', await run('return document.documentElement.scrollWidth <= innerWidth'));
check('console', errors.length === 0, errors.join('; '));
await close(); process.exit(bad ? 1 : 0);
