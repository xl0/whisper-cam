// SPDX-License-Identifier: MIT
// The phone page. It draws what wcam-web sends: nothing here knows where a direction is in the
// picture, what colour a level has, or what a message means.
'use strict';

const $ = id => document.getElementById(id);
const picture = $('picture'), ink = picture.getContext('2d');
const sleep = ms => new Promise(done => setTimeout(done, ms));
const element = (tag, text, attributes) => {
    const e = document.createElement(tag);
    if (text) e.textContent = text;
    for (const [name, value] of Object.entries(attributes || {})) e.setAttribute(name, value);
    return e;
};
// Rebuild only what changed: a scrolled list and a screen reader stay where they are.
const fill = (node, key, make) => {
    if (node.dataset.key === key) return;
    node.dataset.key = key;
    node.replaceChildren(...make());
};

// --- the live view ---

// The last view received: what is drawn, and what the tests read.
let shown = null, heard = 0, served = false;

async function bitmap(bytes, type) {
    if (!bytes.length) return null;
    try {
        return await createImageBitmap(new Blob([bytes], {type}));
    } catch (e) {                       // a camera's broken JPEG: no picture, the rest goes on
        return null;
    }
}

function ring(mark, k) {
    const r = 13 * k;
    for (const [colour, width] of [['#000', 7], [mark.echo ? '#a9b6c3' : '#f2f6fa', 3]]) {
        ink.strokeStyle = colour;
        ink.lineWidth = width * k;
        ink.beginPath();
        if (mark.in) ink.arc(mark.x, mark.y, r, 0, 2 * Math.PI);
        else ink.rect(mark.x - r, mark.y - r, 2 * r, 2 * r);       // outside the picture: at its edge
        ink.stroke();
    }
    // the number beside the ring, off the hot spot
    ink.font = `bold ${15 * k}px system-ui, sans-serif`;
    const w = ink.measureText(mark.id).width + 8 * k, h = 19 * k;
    const x = Math.max(mark.x - r - w, 0), y = Math.max(mark.y - r - h / 2, 0);
    ink.fillStyle = 'rgba(0,0,0,0.77)';
    ink.fillRect(x, y, w, h);
    ink.fillStyle = mark.echo ? '#a9b6c3' : '#f2f6fa';
    ink.textBaseline = 'middle';
    ink.fillText(mark.id, x + 4 * k, y + h / 2);
}

function draw(view, camera, map) {
    picture.width = view.w;
    picture.height = view.h;
    if (camera) ink.drawImage(camera, 0, 0, view.w, view.h);
    if (map) ink.drawImage(map, 0, 0, view.w, view.h);
    // picture units to a CSS pixel: the marks keep their size on any phone
    const k = view.w / Math.max(Math.min(picture.clientWidth, picture.clientHeight * view.w / view.h), 1);
    for (const mark of view.markers) ring(mark, k);
}

function words(view) {
    const texts = (node, list, tag) =>
        fill(node, JSON.stringify(list), () => list.map(t => element(tag, t.text, {class: 'l' + t.level})));
    texts($('status'), view.status, 'span');
    texts($('alerts'), view.alerts, 'p');
    fill($('sources'), JSON.stringify(view.markers.map(m => [m.id, m.text, m.echo])), () => view.markers.map(m => {
        const line = element('li', '', m.echo ? {class: 'echo'} : {});
        line.append(element('b', m.id), element('span', m.text));
        return line;
    }));
    $('unit').hidden = !view.markers.length;
    $('blank').textContent = view.blank;
}

async function show(buffer) {
    const length = new DataView(buffer).getUint32(0, true);
    const view = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, length)));
    const camera = await bitmap(new Uint8Array(buffer, 4 + length, view.jpeg), 'image/jpeg');
    const map = await bitmap(new Uint8Array(buffer, 4 + length + view.jpeg, view.map), 'image/png');
    served = view.served;
    enable();
    words(view);                       // first: the words change the room the picture has
    draw(view, camera, map);
    shown = {view, camera, map};
}

// Nothing from the camera: say so, and take away what would read as live.
function lost(is) {
    $('lost').hidden = !is;
    if (!is) return;
    served = false;
    enable();
    shown = null;
    ink.clearRect(0, 0, picture.width, picture.height);
    for (const id of ['status', 'alerts', 'sources']) fill($(id), '', () => []);
    $('unit').hidden = true;
    $('blank').textContent = 'NO PICTURE';
}

// One request at a time: the camera answers with the newest view, so a slow link gets fewer of them.
async function follow() {
    let seq = 0;
    for (;;) {
        if (document.hidden) {
            await new Promise(back => document.addEventListener('visibilitychange', back, {once: true}));
            heard = performance.now();
            continue;
        }
        const give_up = new AbortController(), timer = setTimeout(() => give_up.abort(), 10000);
        try {
            const answer = await fetch('api/live?after=' + seq, {signal: give_up.signal, cache: 'no-store'});
            if (!answer.ok) throw new Error(answer.status);
            seq = answer.headers.get('X-Seq');
            await show(await answer.arrayBuffer());
            heard = performance.now();
            lost(false);
        } catch (e) {
            seq = 0;
            await sleep(500);
        }
        clearTimeout(timer);
    }
}
let asked = false;
function enable() {
    if (!asked) $('capture').disabled = !served;
}
setInterval(() => {
    if (!document.hidden && performance.now() - heard > 3000) lost(true);
    else enable();
}, 250);

$('capture').addEventListener('click', async () => {
    const key = $('capture');
    asked = true;
    key.disabled = true;
    key.classList.add('asked');
    try {
        await fetch('api/capture', {method: 'POST'});      // "SAVED" or why not comes with the live view
    } catch (e) { /* the live view says that the camera is gone */ }
    await sleep(1100);
    key.classList.remove('asked');
    asked = false;
});

// --- the captures ---

const NAMES = {
    'report.jpg': 'REPORT PICTURE', 'picture.jpg': 'CAMERA PICTURE', 'video.mjpeg': 'CAMERA VIDEO (MJPEG)',
    'audio.pcm': 'SOUND HEARD (PCM 48 kHz)', 'raw.wcr': 'RAW AUDIO OF THE ARRAY', 'map.bin': 'MAP (numbers)',
    'maps.bin': 'MAPS (numbers)', 'log': 'LOG', 'meta': 'SETTINGS AND SOURCES',
};
let items = [];

const size = bytes => bytes < 1e6 ? Math.ceil(bytes / 1e3) + ' kB' : (bytes / 1e6).toFixed(1) + ' MB';
const file = (item, name) => `file/${item.id}/${name}`;
const still = item => ['report.jpg', 'picture.jpg'].find(name => name in item.files);
const what = item => item.kind === 'clip' ? `clip ${item.seconds ? Math.round(item.seconds) + ' s' : ''}` : 'picture';

function card(item) {
    const a = element('a', '', {href: '#c/' + item.id}), words = element('span', `${item.id}  ${what(item)}`);
    a.append(still(item) ? element('img', '', {src: file(item, still(item)), alt: '', loading: 'lazy'})
                         : element('div', item.kind === 'clip' ? 'CLIP' : 'NO PICTURE', {class: 'clip'}));
    words.append(element('small', item.when));
    if (item.note) words.append(element('em', item.note));
    a.append(words);
    const li = element('li');
    li.append(a);
    return li;
}

function detail(id) {
    const item = items.find(i => i.id === id);
    if (!item) return [element('p', `Capture ${id} is not there.`)];
    const parts = [element('h1', `${item.id}  ${what(item)}`), element('small', item.when)];
    if (item.note) parts.push(element('em', item.note));
    if (still(item)) parts.push(element('img', '', {src: file(item, still(item)), alt: 'capture ' + item.id}));
    if (item.kind === 'picture' && !('report.jpg' in item.files))
        parts.push(element('p', 'The camera has not drawn its report picture yet.'));
    if (item.kind === 'clip')
        parts.push(element('p', 'These are the raw files. An ordinary video is made by EXPORT to a USB stick.'));
    for (const name of Object.keys(NAMES).filter(name => name in item.files)) {
        const a = element('a', NAMES[name], {href: file(item, name), download: `wcam-${item.id}-${name}`,
                                              class: parts.some(p => p.className.startsWith('get')) ? 'get' : 'get first'});
        a.append(element('small', 'download ' + size(item.files[name])));
        parts.push(a);
    }
    return parts;
}

async function list() {
    try {
        const answer = await fetch('api/items', {cache: 'no-store'});
        if (!answer.ok) throw new Error(answer.status);
        items = await answer.json();
    } catch (e) {
        return;                         // the live view says why
    }
    const id = location.hash.startsWith('#c/') ? location.hash.slice(3) : null;
    $('none').hidden = items.length > 0;
    $('none').textContent = 'NOTHING CAPTURED';
    fill($('list'), JSON.stringify(items), () => items.map(card));
    if (id) fill($('one'), id + JSON.stringify(items.find(i => i.id === id) || 0), () => detail(id));
}

function page() {
    const one = location.hash.startsWith('#c/'), captures = location.hash === '#captures';
    $('live').hidden = one || captures;
    $('captures').hidden = !captures;
    $('one').hidden = !one;
    $('to-live').className = one || captures ? '' : 'here';
    $('to-captures').className = one || captures ? 'here' : '';
    if (one) fill($('one'), '', () => []);
    if (one || captures) list();
}
addEventListener('hashchange', page);
setInterval(() => { if (location.hash && !document.hidden) list(); }, 3000);

heard = performance.now();
page();
follow();
