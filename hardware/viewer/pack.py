# SPDX-License-Identifier: MIT
"""Last step of build.py: .local/viewer/*.npz and *.log -> data/models.json, data/NAME.json, data/screen.jpg

Frame of the page: x as in the model (to the user's left; seen from the front: to the right), y up, z towards whom the camera looks at.

models.json
  mics      [x, y] of the 208 microphones from the array's middle
  holes     [x, y, radius] in the front, a list for each pattern
  meshes    [file, vertices, triangles]
  files     {file: bytes}
  versions  {name: {size [w, h, d], bare depth without guards, weight g, light (from, to) g if the screen is lighter, core and its tripod block g, thick mm, holes which pattern, parts}}
  parts     {n name, m mesh or null (microphones, sound holes: drawn by the page), c colour, f how far it goes when pulled apart, at middle, b half size}
The other files: { number of the mesh: base64 }, a line each, of positions (int16, .01 mm, from the part's middle), corners (uint16), normals
(int8 / 127). A mesh that several versions have is stored once: in common.json if three or more have it. JSON, as it is served to everybody
as it is; binary files are not."""
import base64
import glob
import hashlib
import json
import os
import re

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
WORK, DATA = f'{REPO}/.local/viewer', f'{HERE}/data'
turn = lambda v: np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)      # the model's frame to the page's
ASUNDER = ('guards', 'corners', 'shoes', 'side_bars', 'screws', 'finger_rests', 'corner_pads', 'rubber_corners', 'battery_sheet')      # one part in the model, two sides: each goes its own way
AWAY = dict(guards=(34, 0, 0), corners=(34, 0, 0), shoes=(34, 0, 0), side_bars=(60, 0, 0), port_cover=(0, 0, -30), tripod_insert=(0, 0, -55), finger_rests=(20, -25, 0))      # has no way in the model, or one through other parts


def split(name, far, p, n, t):
    """Yields name, way, points, normals, triangles."""
    far = np.array(far)
    middle = p[t].mean(1)
    if name == 'batteries':                          # pistol grip: one above the other
        cut, ends = middle[:, 2] > (p[:, 2].min() + p[:, 2].max()) / 2, ('battery_upper', 'battery_lower')
    elif name in ASUNDER:
        cut, ends = middle[:, 0] > 0, (f'{name}_left', f'{name}_right')
    else:
        yield name, np.array(AWAY.get(name, far)), p, n, t
        return
    for end, mine, sign in zip(ends, (cut, ~cut), (1, -1)):
        if mine.any():
            f = np.array(AWAY[name]) * (sign, 1, 1) if name in AWAY else far
            used, back = np.unique(t[mine], return_inverse=True)
            yield end, f, p[used], n[used], back.reshape(-1, 3)


def pack_mesh(p, n, t):
    """Bytes, vertices, triangles, middle, half size. Equal vertices only once."""
    middle = np.round((p.min(0) + p.max(0)) / 2, 2)
    q = np.round((p - middle) * 100).astype('i2')
    m = np.round(n * 127).astype('i1')
    both, first, back = np.unique(np.concatenate([q, m.astype('i2')], 1), axis=0, return_index=True, return_inverse=True)
    t = back.reshape(-1)[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    assert len(both) < 65536
    data = both[:, :3].astype('<i2').tobytes() + t.astype('<u2').tobytes() + both[:, 3:].astype('i1').tobytes()
    return data, len(both), len(t), middle, (p.max(0) - p.min(0)) / 2


def facts(name, log):
    """What the model's script prints about itself."""
    num = lambda pattern: (lambda m: [float(v) for v in m.groups()] if m else None)(re.search(pattern, log))
    size = num(r'overall ([\d.]+) x ([\d.]+) x ([\d.]+) mm without') or (lambda v: v and [v[0], v[2], v[1]])(num(r'overall ([\d.]+) x ([\d.]+) x ([\d.]+) mm'))
    core = num(r'(?m)^core: (\d+) g')
    return dict(size=size, light=num(r'by its parts it would weigh .*then (\d+) to (\d+) g'), core=core and core[0], block=(num(r'(?m)^tripod block: (\d+) g') or [0])[0], bare=(num(r'whole depth ([\d.]+)') or [43 if name.endswith('43') else None])[0], weight=num(r'weight (\d+) g')[0] + (60 if 'without cables' in log else 0))      # the others count 60 g for cables and screws


def thickness_at(d, x, z):
    """From front to back at this place, where the fingers lie: mm. Straps and keys don't count."""
    hits = []
    for k in d.files:
        if k.endswith('/p') and not k.startswith(('strap', 'key')):
            a, b, c = (d[k][d[k[:-1] + 't'][:, i]].astype('f8') for i in range(3))
            side = lambda p, q: (q[:, 0] - p[:, 0]) * (z - p[:, 2]) - (q[:, 2] - p[:, 2]) * (x - p[:, 0])
            u, v, w = side(b, c), side(c, a), side(a, b)
            on = ((u > 0) & (v > 0) & (w > 0)) | ((u < 0) & (v < 0) & (w < 0))
            hits += ((u * a[:, 1] + v * b[:, 1] + w * c[:, 1])[on] / (u + v + w)[on]).tolist()
    return max(hits) - min(hits)


rows = [[float(v) for v in l.split(',')] for l in open(f'{REPO}/docs/array-208.csv') if l[0] not in '#x']
mics = np.array([(-r[0], r[1]) for r in rows])
found, versions, holes = {}, {}, []
for path in sorted(glob.glob(f'{WORK}/*.npz')):
    name = os.path.basename(path)[:-4]
    d = np.load(path)
    parts = []
    thin = 'well_left/p' in d                        # the camera head behind the core: more room there when pulled apart, or nobody sees it
    for part in json.loads(str(d['parts'])):
        k = part['name']
        if k.startswith('door_wedge'):
            part['far'] = [120 if k.endswith('left') else -120, 0, 0]
        if thin and part['far'][1] > 0 and not k.startswith(('well', 'battery', 'flat')):
            part['far'][1] += 70
        if f'{k}/p' in d and 'plate/p' not in d and 'core/p' in d:      # shield: its front is one piece; the rubber lies on it, the mesh behind it
            part['far'] = [0, -228, 0] if k.startswith('grip_') and 'iron' not in k else [0, -188, 0] if k == 'mesh' else part['far']
        if k + '/p' not in d:
            b = turn(np.array(part['box']).reshape(2, 3))
            parts.append(dict(n=k, m=None, c=part['paint'], f=turn(np.array(part['far'])).tolist(), at=((b[0] + b[1]) / 2).round(2).tolist(), b=(abs(b[1] - b[0]) / 2).round(2).tolist()))
            continue
        for n, far, p, m, t in split(k, part['far'], d[k + '/p'].astype('f8'), d[k + '/n'].astype('f8'), d[k + '/t']):
            data, nv, nt, at, half = pack_mesh(turn(p), turn(m), t)
            key = f'{n} {len(t)}' if n.startswith(('carrier', 'computer')) else hashlib.sha1(data).hexdigest()      # the real board: the same one, elsewhere
            found.setdefault(key, [data, nv, nt, set()])[3].add(name)
            parts.append(dict(n=n, m=key, c=part['paint'], f=turn(far).tolist(), at=at.tolist(), b=half.round(2).tolist()))
    mine = [[round(x, 1), round(y, 1), r] for x, y, r in json.loads(str(d['holes']))]
    if mine not in holes:
        holes.append(mine)
    versions[name] = dict(facts(name, open(f'{WORK}/{name}.log').read()), thick=None if name == 'pistol' else round(max(thickness_at(d, 117 if name == 'body' else 105.013, z + .017) for z in range(94, 110, 3))), holes=holes.index(mine), parts=parts)

os.makedirs(DATA, exist_ok=True)
for old in glob.glob(f'{DATA}/*.json') + glob.glob(f'{DATA}/*.bin'):
    os.remove(old)
files, meshes, number = {}, [], {}
for key, (data, nv, nt, users) in found.items():
    for file in ['common'] if len(users) > 2 else sorted(users):
        number[key, file] = len(meshes)
        files.setdefault(f'{file}.json', []).append(f'"{len(meshes)}":"{base64.b64encode(data).decode()}"')
        meshes.append([f'{file}.json', nv, nt])
for name, v in versions.items():
    for p in v['parts']:
        if p['m']:
            p['m'] = number.get((p['m'], 'common'), number.get((p['m'], name)))
files = {f: '{\n' + ',\n'.join(lines) + '\n}\n' for f, lines in files.items()}
for file, text in files.items():
    open(f'{DATA}/{file}', 'w').write(text)
json.dump(dict(mics=mics.tolist(), holes=holes, meshes=meshes, files={f: len(d) for f, d in files.items()}, versions=versions), open(f'{DATA}/models.json', 'w'), separators=(',', ':'))
Image.open(f'{REPO}/app/screen.png').convert('RGB').crop((160, 40, 1440, 840)).resize((1024, 640), Image.LANCZOS).save(f'{DATA}/screen.jpg', quality=82)
for name, v in versions.items():
    print(f"{name:8} {len(files.get(name + '.json', '')) / 1e3:6.0f} kB, {sum(meshes[p['m']][2] for p in v['parts'] if p['m'] is not None):6} triangles, {v['size']} mm, {v['weight']:.0f} g, {v['thick']} mm under the fingers")
print(f"common {len(files['common.json']) / 1e3:.0f} kB; in all {sum(map(len, files.values())) / 1e6:.1f} MB, models.json {os.path.getsize(f'{DATA}/models.json') / 1e3:.0f} kB")
