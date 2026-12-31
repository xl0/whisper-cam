#!/usr/bin/env python3
"""How far is each ground pad from its ground via, along the copper of its own side? Worst first.

  grounds.py BOARD.kicad_pcb [--net GND] [--over 1.5] [--refs 'C*' 'U1'] [--reach 8]

Way: from the pad's edge to the via's middle, through tracks, pads and filled areas of the net on the pad's side, on a grid of
0.05 mm. 'island': no via at all on that piece of copper. Plated pads of the net count as vias. Reads the saved file only:
fill the areas first. Needs python3-cairo.
"""
import argparse, fnmatch, heapq, math
import cairo
from look import Board

STEP = .05

o = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
o.add_argument('board'); o.add_argument('--net', default='GND'); o.add_argument('--over', type=float, default=1.5)
o.add_argument('--refs', nargs='+', default=['*']); o.add_argument('--reach', type=float, default=8)
o = o.parse_args()
b = Board(o.board)
x0, y0, x1, y1 = b.box[0] - 1, b.box[1] - 1, b.box[2] + 1, b.box[3] + 1
W, H = int((x1 - x0) / STEP) + 1, int((y1 - y0) / STEP) + 1
on = lambda pad, l: l in pad[6] or '*.Cu' in pad[6] or 'F&B.Cu' in pad[6]
sinks = [v[:2] for v in b.vias if v[4] == o.net] + [p[:2] for p in b.pads if p[8] == o.net and p[7] and '*.Cu' in p[6]]


def shape(c, p):
    x, y, w, h, a, kind = p[:6]
    c.save(); c.translate(x, y); c.rotate(-math.radians(a))
    if kind in ('circle', 'oval'):
        d = min(w, h); c.set_line_width(d); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(-(w - d) / 2, -(h - d) / 2); c.line_to((w - d) / 2 + 1e-6, (h - d) / 2); c.stroke()
    else:
        c.rectangle(-w / 2, -h / 2, w, h); c.fill()
    c.restore()


def copper(layer):
    img = cairo.ImageSurface(cairo.FORMAT_A8, W, H); c = cairo.Context(img)
    c.scale(1 / STEP, 1 / STEP); c.translate(-x0, -y0); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for pts, l, n in b.zones + b.solid:
        if l == layer and n == o.net and pts:
            c.move_to(*pts[0]); [c.line_to(*q) for q in pts[1:]]; c.close_path(); c.fill()
    for pts, w, l, n in b.tracks:
        if l == layer and n == o.net:
            c.set_line_width(w); c.move_to(*pts[0]); [c.line_to(*q) for q in pts[1:]]; c.stroke()
    for p in b.pads:
        if p[8] == o.net and on(p, layer):
            shape(c, p)
    for x, y in sinks:
        c.arc(x, y, .15, 0, 7); c.fill()
    img.flush()
    return bytes(img.get_data()), img.get_stride()


def way(p, data, stride, ends):
    """Length to the nearest via, or None (none on this copper), or inf (farther than --reach)."""
    x, y, w, h, a = p[:5]; ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    r = math.hypot(w, h) / 2; heap, best = [], {}
    for j in range(int((y - r - y0) / STEP), int((y + r - y0) / STEP) + 2):
        for i in range(int((x - r - x0) / STEP), int((x + r - x0) / STEP) + 2):
            dx, dy = i * STEP + x0 - x, j * STEP + y0 - y
            if abs(dx * ca - dy * sa) <= w / 2 and abs(dx * sa + dy * ca) <= h / 2 and 0 <= i < W and 0 <= j < H:
                best[i, j] = 0; heap.append((0, i, j))
    heapq.heapify(heap); far = False
    while heap:
        d, i, j = heapq.heappop(heap)
        if d > best[i, j]:
            continue
        if (i, j) in ends:
            return d * STEP
        if d * STEP > o.reach:
            far = True; continue
        for di, dj, s in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
            q = i + di, j + dj
            if 0 <= q[0] < W and 0 <= q[1] < H and data[q[1] * stride + q[0]] > 127 and d + s < best.get(q, 1e9):
                best[q] = d + s; heapq.heappush(heap, (d + s, *q))
    return math.inf if far else None


ends = {(round((x - x0) / STEP), round((y - y0) / STEP)) for x, y in sinks}
found, count = [], 0
for layer in ('F.Cu', 'B.Cu'):
    pads = [p for p in b.pads if p[8] == o.net and on(p, layer) and not (p[7] and '*.Cu' in p[6])
            and any(fnmatch.fnmatch(p[9], r) or fnmatch.fnmatch(p[9].rsplit('.', 1)[0], r) for r in o.refs)]
    if pads:
        data, stride = copper(layer)
        for p in pads:
            d = way(p, data, stride, ends); count += 1
            if d is None or d > o.over:
                near = min(math.dist(p[:2], s) for s in sinks)
                found.append((math.inf if d is None else d, d is None, p[9], p[0], p[1], layer, near))
for d, island, name, x, y, layer, near in sorted(found, key=lambda f: (-f[1], -f[0], f[2])):
    print(f"{'island' if island else f'>{o.reach:g}' if d == math.inf else f'{d:.1f} mm':>8}  {name:10} at {x:.2f}, {y:.2f} {layer}   nearest via in a straight line {near:.1f}")
print(f'{len(found)} of {count} pads of {o.net} over {o.over:g} mm')
