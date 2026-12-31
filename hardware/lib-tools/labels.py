# SPDX-License-Identifier: MIT
"""Places the names of parts on the silkscreen, all of them together. In the board's directory: `kc py ../lib-tools/labels.py`.

A name lies on no pad, part, hole, edge or other name, and nearer to its own part than to any other. Where that fails for some,
it moves others and tries again. What finds no place beside its part goes to the nearest free space with a thin line to the
part; what finds none there either goes off the silkscreen (it stays on the Fab drawing) and is listed. BOARDS says per board: which names are left out, which parts are called by their value (test points), and the words
at the connectors, which come first and keep their place: (text, x, y, angle, size); `noted`: parts whose name is a text of its own, as
their footprint's was never given the size here (writing a whole footprint back to change it can lose things)."""
import math
import os
import random
import re

from kipy.board_types import BoardLayer, BoardSegment
from kipy.geometry import Vector2

BOARDS = {'array': dict(
    hide=r'C([1-9]|[1-9]\d|1\d\d|20[0-8])|C3(0[1-9]|1[0-3])|R([1-9]|[1-9]\d|1[0-4]\d|15[0-2])|H\d+|FID\d',   # a microphone's own: same number
    value=r'TP\d+', named={'J1', 'TP3'}, noted=r'R78[01]',
    words=[('TO CARRIER', 196, 171.5, 0, 1.3), ('1', 180.3, 162.4, 0, .8), ('40', 204, 162.4, 0, .8),
           ('FFC 40 x 0.5', 196.5, 174, 0, .8), ('contacts on the SAME side', 196.5, 175.7, 0, .8), ('1V8_A', 100.2, 172.87, 0, .7),
           ('whisper-cam', 153, 208.3, 0, 2), ('microphone array, rev A', 153, 210.6, 0, 1), ('Program', 129.3, 208.6, 0, 1.2), ('JTAG, UART, 5 V 1.5 A', 132.2, 210.6, 0, .8),
           ('Network', 205.4, 207, 0, 1.1), ('or cable to', 205.4, 208.7, 0, .8), ('the carrier', 205.4, 210, 0, .8)]),
    'tile': dict(
    hide=r'C([1-9]|[12]\d|3[0-2])|H\d+|FID\d', value=r'TP\d+', named=set(), noted=r'$^',
    edge=lambda x, y: (math.dist((x, y), (150, 100)) < 46.4 or (110.6 < x < 189.4 and 124 < y < 221.4)) and math.dist((x, y), (150, 100)) > 10.6,
    words=[('whisper-cam', 178, 144.5, 0, 2), ('32 microphones, rev A', 178, 147.2, 0, 1), ('Program', 140.8, 217.4, 0, 1.3), ('JTAG, UART, 5 V', 141.2, 219.3, 0, .8),
           ('Data', 114.5, 172.1, 0, 1.2), ('Network', 184.9, 190.1, 0, 1.2), ('To carrier', 177, 220.9, 0, 1), ('1', 166.1, 212.6, 0, .8), ('40', 188.3, 213, 0, .8),
           ('Network or', 168.4, 205.4, 0, .9), ('to carrier:', 168.4, 206.9, 0, .9), ('use one of', 168.4, 208.4, 0, .9), ('the two', 168.4, 209.9, 0, .9),
           ('+ 5 V', 185.3, 180.9, 0, 1.1), ('- GND', 185.3, 167.4, 0, 1.1), ('laboratory supply', 183.6, 165.6, 0, .9),
           ('3V3', 111.55, 189.65, 0, .7), ('TCK', 111.55, 192.19, 0, .7), ('TDI', 111.55, 194.73, 0, .7), ('TX', 111.55, 197.27, 0, .7), ('D0', 111.55, 199.81, 0, .7), ('GND', 111.55, 202.35, 0, .7),
           ('GND', 121.65, 189.65, 0, .7), ('TMS', 121.65, 192.19, 0, .7), ('TDO', 121.65, 194.73, 0, .7), ('RX', 121.65, 197.27, 0, .7), ('D1', 121.65, 199.81, 0, .7), ('GND', 121.65, 202.35, 0, .7)])}
SIZE, NARROW, LINE, GAP = .8, .7, .12, .13           # height, width of a letter, stroke, clearance; mm
FAR, REACH = 1.6, 10                                 # dearer places are not beside the part; how far a line may lead
F, SILK, CRTYD = (BoardLayer.Value(n) for n in ('BL_F_Cu', 'BL_F_SilkS', 'BL_F_CrtYd'))
minor = lambda ref: ref[0] in 'RC'                    # gives way to chips, microphones, test points, plugs
name = os.path.basename(str(session.project)).split('.')[0]
cfg = BOARDS[name]
mm = lambda v: (v.x / 1e6, v.y / 1e6)


def rect(cx, cy, w, h, deg):
    """Corners of a rectangle turned by deg, anticlockwise as KiCad counts (y down)."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(cx + x * c + y * s, cy - x * s + y * c) for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def apart(p, q, gap=0):
    """Do two convex polygons keep the gap?"""
    for poly in (p, q):
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i - 1], poly[i]
            nx, ny = y2 - y1, x1 - x2
            n = math.hypot(nx, ny) or 1
            a, b = [(x * nx + y * ny) / n for x, y in p], [(x * nx + y * ny) / n for x, y in q]
            if max(a) + gap <= min(b) or max(b) + gap <= min(a):
                return True
    return False


def points(shape):
    """Corner points of a footprint's line, rectangle, circle, arc or polygon, in the footprint's frame."""
    g = shape.proto.shape
    k = g.WhichOneof('geometry')
    v = lambda p: (p.x_nm / 1e6, p.y_nm / 1e6)
    if k == 'segment':
        return [v(g.segment.start), v(g.segment.end)]
    if k == 'rectangle':
        return [v(g.rectangle.top_left), v(g.rectangle.bottom_right)]
    if k == 'circle':
        (x, y), q = v(g.circle.center), v(g.circle.radius_point)
        r = math.dist((x, y), q)
        return [(x - r, y - r), (x + r, y + r)]
    if k == 'arc':
        return [v(g.arc.start), v(g.arc.mid), v(g.arc.end)]
    return [v(n.point) for poly in g.polygon.polygons for n in poly.outline.nodes]


parts, solid, pads = {}, [], []                      # ref: (centre, angle, half sizes, polygon); polygons no name may touch; pads: no line
for fp in pcb.api.get_footprints():
    ref, d, (X, Y), A = fp.reference_field.text.value, fp.definition, mm(fp.position), fp.orientation.degrees
    if fp.layer != F:
        continue
    P = [q for s in d.shapes if s.layer in (SILK, CRTYD) for q in points(s)]
    for q in d.pads:
        (x, y), s = mm(q.position), max((max(mm(c.size)) for c in q.padstack.copper_layers), default=0)
        w, h = mm(q.padstack.copper_layers[0].size) if q.padstack.copper_layers else (0, 0)
        if round(q.padstack.angle.degrees) % 180 == 90:            # the pad's angle counts from the footprint's
            w, h = h, w
        hole = q.padstack.drill.diameter.x / 1e6
        w, h = max(w, hole), max(h, hole)
        P += [(x - w / 2, y - h / 2), (x + w / 2, y + h / 2)]
        c, s = math.cos(math.radians(A)), math.sin(math.radians(A))
        pads.append((ref, rect(X + x * c + y * s, Y - x * s + y * c, w, h, A)))
    if ref[0] == 'H' and ref[1:].isdigit():
        P += [(-2.75, -2.75), (2.75, 2.75)]          # the washer
    x1, y1, x2, y2 = min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
    c = rect(X, Y, 2, 2, A)                          # a frame to turn the middle with
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    ux, uy = (c[1][0] - c[0][0]) / 2, (c[1][1] - c[0][1]) / 2
    vx, vy = (c[3][0] - c[0][0]) / 2, (c[3][1] - c[0][1]) / 2
    M = (X + mx * ux + my * vx, Y + mx * uy + my * vy)
    parts[ref] = (M, A, ((x2 - x1) / 2, (y2 - y1) / 2), rect(*M, x2 - x1, y2 - y1, A))
    solid.append((ref, parts[ref][3]))

words = [(t, x, y, a, s, rect(x, y, .98 * len(t) * s, s * 1.15, a)) for t, x, y, a, s in cfg['words']]
for t, x, y, a, s, poly in words:
    hit = [r for r, q in solid if not apart(poly, q)]
    if hit:
        print(f'! "{t}" lies on {" ".join(hit)}')
fixed = [w[5] for w in words]

edge_ok = cfg.get('edge') or (lambda x, y: (math.dist((x, y), (150, 100)) < 71.9 or (90.6 < x < 209.4 and 138 < y < 211.4)) and math.dist((x, y), (150, 100)) > 8.6)

todo = {}
for fp in pcb.api.get_footprints():
    ref = fp.reference_field.text.value
    if ref in parts and not re.fullmatch(cfg['hide'], ref) and ref not in cfg['named']:
        todo[ref] = fp.value_field.text.value if re.fullmatch(cfg['value'], ref) else ref

grid = {}                                            # polygons by cells of 4 mm
def cells(poly):
    return {(i, j) for i in range(int(min(p[0] for p in poly) // 4), int(max(p[0] for p in poly) // 4) + 1)
            for j in range(int(min(p[1] for p in poly) // 4), int(max(p[1] for p in poly) // 4) + 1)}
for r, q in solid + [('', w) for w in fixed]:
    for c in cells(q):
        grid.setdefault(c, []).append((r, q))


pgrid = {}
for r, q in pads + [('', w) for w in fixed]:
    for c in cells(q):
        pgrid.setdefault(c, []).append((r, q))


def dist(p, poly):
    """From a point to a polygon; 0 inside."""
    best, inside = 1e9, True
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i - 1], poly[i]
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((p[0] - x1) * dx + (p[1] - y1) * dy) / (dx * dx + dy * dy or 1)))
        best = min(best, math.dist(p, (x1 + t * dx, y1 + t * dy)))
    return best


def places(ref, text):
    """Free places for one name, best first: (cost, x, y, angle, polygon)."""
    (X, Y), A, (hw, hh), own = parts[ref]
    big = 1.15 if re.fullmatch(cfg['value'], ref) else 1
    W, H = .94 * len(text) * NARROW * big, SIZE * big + LINE
    out = []
    for turn in (0, 90):
        deg = ((A + turn + 89.9) % 180) - 89.9       # readable from below or from the right
        w, h = (W, H) if turn == 0 else (H, W)       # along the part's own axes
        for away in (GAP, .35, .7, 1.1, 1.6, 2.2, 3):
            for sx, sy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
                for slide in ((0,) if sx and sy else (0, -.4, .4, -.9, .9, -1.5, 1.5)):
                    lx = sx * (hw + w / 2 + away) if sx else slide
                    ly = sy * (hh + h / 2 + away) if sy else slide
                    c, s = math.cos(math.radians(A)), math.sin(math.radians(A))
                    x, y = X + lx * c + ly * s, Y - lx * s + ly * c
                    poly = rect(x, y, W, H, deg)
                    if not all(edge_ok(*p) for p in poly):
                        continue
                    near = {id(q): (r, q) for cell in cells(poly) for r, q in grid.get(cell, ())}.values()
                    if any(not apart(poly, q, GAP if r != ref else .1) for r, q in near):
                        continue
                    mine = min(dist((x, y), own), min(dist(p, own) for p in poly))
                    other = min((min(dist(p, q) for p in [*poly, (x, y)]) for r, q in near if r and r != ref), default=9)
                    cost = away + .15 * abs(slide) + (.6 if sx and sy else 0) + (.15 if turn else 0) + max(0, mine + .1 - other) * 3
                    if cost < FAR * (1 if minor(ref) else 2):
                        out.append((round(cost, 3), x, y, deg, poly))
    return sorted(out, key=lambda o: o[0])[:70]


options = {r: places(r, t) for r, t in todo.items()}
random.seed(1)
best, state, where = None, {}, {}
clash = lambda poly, but: {r for cell in cells(poly) for r in where.get(cell, ()) if r != but and not apart(poly, state[r][4], GAP)}
def put(r, o):
    state[r] = o
    for c in cells(o[4]):
        where.setdefault(c, set()).add(r)
def lift(r):
    for c in cells(state.pop(r)[4]):
        where[c].discard(r)
queue = sorted((r for r in todo if options[r]), key=lambda r: len(options[r]))
tries = {}
for step in range(60000):
    if not queue:
        break
    r = queue.pop(0)
    tries[r] = tries.get(r, 0) + 1
    if tries[r] > (60 if minor(r) else 300):
        continue
    # the place that costs least, counting whom it drives out and how often they were driven already
    o = min(options[r], key=lambda o: o[0] + sum((2 if minor(q) else 9 if minor(r) else 3) + .12 * tries.get(q, 0) for q in clash(o[4], r)) + random.random() * .3)
    for q in clash(o[4], r):
        lift(q)
        queue.append(q)
    put(r, o)
for _ in range(3):                                    # then nearer, where that is free by now
    for r in sorted(state, key=lambda r: -state[r][0]):
        lift(r)
        put(r, next(o for o in options[r] if not clash(o[4], r)))

leads, lines = {}, []                                # names away from their part: ref -> (from, to)
def lead(ref, text, pick):
    """A free place within REACH and a line to it: (length, place, line)."""
    (X, Y), A, (hw, hh), own = parts[ref]
    big = 1.15 if re.fullmatch(cfg['value'], ref) else 1
    W, H = .94 * len(text) * NARROW * big, SIZE * big + LINE
    found = []
    for i in range(-int(REACH / .5), int(REACH / .5) + 1):
        for j in range(-int(REACH / .5), int(REACH / .5) + 1):
            x, y = X + i * .5, Y + j * .5
            if math.hypot(i * .5, j * .5) < REACH:
                found.append((math.hypot(i * .5, j * .5 * 1.1), x, y))
    good = []
    for d0, x, y, up in sorted((d + (.8 if u else 0), x, y, u) for d, x, y in found for u in ((0, 90) if not minor(ref) else (0,))):
        poly = rect(x, y, W, H, up)
        w, h = (H, W) if up else (W, H)
        if not all(edge_ok(*p) for p in poly):
            continue
        if any(not (minor(q) and not minor(ref)) for q in clash(poly, ref)):
            continue
        near = {id(q): (r, q) for cell in cells(poly) for r, q in grid.get(cell, ())}.values()
        if any(not apart(poly, q, .25) for r, q in near) or any(not apart(poly, l, .2) for l in lines):
            continue
        ends = [(x - w / 2 - .1, y), (x + w / 2 + .1, y), (x, y - h / 2 - .1), (x, y + h / 2 + .1)]
        starts = [(own[k][0] * f + own[k - 1][0] * (1 - f), own[k][1] * f + own[k - 1][1] * (1 - f)) for k in range(4) for f in (.5, .2, .8)]
        for a, b in sorted(((a, b) for a in starts for b in ends), key=lambda ab: math.dist(*ab)):
            L = math.dist(a, b)
            if L < .3:
                continue
            line = rect((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, L, .12, -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
            near = {id(q): (r, q) for cell in cells(line) for r, q in pgrid.get(cell, ())}.values()
            if any(not apart(line, q, .12) for r, q in near) or any(not (minor(q) and not minor(ref)) for q in clash(line, ref)) or any(not apart(line, l, .15) for l in lines) or not apart(line, poly, .02):
                continue
            good.append((L, (L, x, y, up, poly), (a, b), line))
            break
        if len(good) > pick or good and d0 > good[0][0] + 3:
            break
    return min(good, key=lambda g: g[0]) if good else None


lost = sorted(set(todo) - set(state))
must = {}
for ref in [r for r in lost if not minor(r)]:        # these get one, and what is small makes room
    g = lead(ref, todo[ref], 12)
    if g:
        for q in clash(g[1][4], ref) | clash(g[3], ref):
            lift(q)
        put(ref, g[1])
        must[ref] = g
        lines.append(g[3])
for r in sorted((r for r in todo if r not in state and minor(r)), key=lambda r: len(options[r])):
    o = next((o for o in options[r] if not clash(o[4], r) and all(apart(o[4], l, .12) for l in lines)), None)
    if o:
        put(r, o)
kept = list(lines)
lost = sorted(set(todo) - set(state))
best = None
for attempt in range(cfg.get('attempts', 3)):        # the order decides who gets the near places: try some
    leads, lines, order = {}, list(kept), sorted(lost, key=lambda r: (minor(r), random.random() if attempt else parts[r][0][1]))
    before = set(state)
    for ref in order:
        g = lead(ref, todo[ref], 6)
        if g:
            put(ref, g[1])
            leads[ref] = g[2]
            lines.append(g[3])
    score = (len(lost) - len(leads), sum(math.dist(*l) for l in leads.values()))
    if best is None or score < best[0]:
        best = score, {r: (state[r], leads[r]) for r in leads}
    for ref in set(state) - before:
        lift(ref)
leads = {r: v[1] for r, v in best[1].items()} | {r: g[2] for r, g in must.items()}
for r, v in best[1].items():
    put(r, v[0])
lost = sorted(set(todo) - set(state))

fps = {fp.reference_field.text.value: fp for fp in pcb.api.get_footprints()}
noted = lambda ref: re.fullmatch(cfg['value'], ref) or re.fullmatch(cfg['noted'], ref)
with pcb.edit('Names on the silkscreen: which are seen') as e:
    e.remove([x for x in (*pcb.api.get_text(), *pcb.api.get_shapes()) if x.layer == SILK])
    for ref, fp in fps.items():
        seen = ref in state and not noted(ref)
        if fp.reference_field.visible != seen:
            e.text(ref, visible=seen)
        if fp.value_field.visible:
            e.text(ref, field='value', visible=False)
with pcb.edit('Names at their parts, words at the connectors') as e:
    for ref, (_, x, y, deg, _p) in state.items():
        if noted(ref):
            e.note(todo[ref], (x, y), layer='F.SilkS', size=SIZE * (1.1 if re.fullmatch(cfg['value'], ref) else 1), angle=deg)
        else:
            e.text(ref, to=(x, y), angle=(deg - parts[ref][1]) % 360)      # the angle counts from the part's
    for a, b in leads.values():
        s = BoardSegment()
        s.layer, s.start, s.end = SILK, Vector2.from_xy(*(int(v * 1e6) for v in a)), Vector2.from_xy(*(int(v * 1e6) for v in b))
        s.attributes.stroke.width = 100000
        e.create(s)
    for text, x, y, a, s, _p in words:
        e.note(text, (x, y), layer='F.SilkS', size=s, angle=a)
print(len(todo), 'names,', len(state), 'placed; farthest', [(r, round(state[r][0], 1)) for r in sorted(state, key=lambda r: -state[r][0])[:6]])
print(len(leads), 'with a line,', round(sum(math.dist(*l) for l in leads.values())), 'mm:', ' '.join(sorted(leads)))
print('no place:', ' '.join(lost) or 'none')
