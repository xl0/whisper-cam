#!/usr/bin/env python3
"""A board's copper as a picture to show: art.py BOARD.kicad_pcb OUT.png [--pixels 2600] [--hue 'PDM*'] [--centre X,Y]
Dark ground, areas as a glimmer, pads gold. Nets matching --hue take their colour from the angle at which they start, seen from
--centre (default: the middle of the board's outline); others by layer. Needs python3-cairo. For work, look.py is the tool."""
import argparse, colorsys, fnmatch, math
import cairo
from look import Board

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('board'); a.add_argument('out'); a.add_argument('--pixels', type=int, default=2600)
a.add_argument('--hue', nargs='*', default=[]); a.add_argument('--centre'); a.add_argument('--margin', type=float, default=6)
o = a.parse_args()
b = Board(o.board)
x0, y0, x1, y1 = b.box[0] - o.margin, b.box[1] - o.margin, b.box[2] + o.margin, b.box[3] + o.margin
k = o.pixels / max(x1 - x0, y1 - y0)
img = cairo.ImageSurface(cairo.FORMAT_RGB24, int((x1 - x0) * k), int((y1 - y0) * k)); c = cairo.Context(img)
c.set_source_rgb(.027, .035, .055); c.paint(); c.scale(k, k); c.translate(-x0, -y0)
c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
cx, cy = map(float, o.centre.split(',')) if o.centre else ((b.box[0] + b.box[2]) / 2, (b.box[1] + b.box[3]) / 2)
hued = lambda n: any(fnmatch.fnmatch(n.split('/')[-1], h) for h in o.hue)
far = {}
for x, y, *_, n, name in b.pads:                        # a net's angle: that of its pad farthest from the last big chip, near the centre's disc
    if hued(n) and name.startswith('MK'):
        far.setdefault(n, []).append((x, y))


def colour(n, layer):
    if n in far:
        p = far[n]; x, y = sum(q[0] for q in p) / len(p) - cx, sum(q[1] for q in p) / len(p) - cy
        return colorsys.hsv_to_rgb((math.atan2(y, x) / (2 * math.pi)) % 1, .72, 1)
    return {'F.Cu': (.95, .42, .30), 'B.Cu': (.25, .55, .95)}.get(layer, (.95, .75, .3))


def path(p):
    c.move_to(*p[0])
    for q in p[1:]:
        c.line_to(*q)


outline = lambda: [path(e) for e in b.edge]
for layer, rgb in (('B.Cu', (.10, .22, .42)), ('F.Cu', (.42, .16, .12))):       # areas, a glimmer
    c.push_group(); c.set_source_rgb(*rgb)
    for p, l, n in b.zones:
        if l == layer and p:
            path(p); c.close_path(); c.fill()
    c.pop_group_to_source(); c.paint_with_alpha(.30)
for layer, dim in (('In2.Cu', .35), ('B.Cu', .8), ('F.Cu', 1)):
    for glow, alpha in ((.45, .10), (0, 1)):            # a soft halo first, the line on it
        c.push_group()
        for p, w, l, n in b.tracks:
            if l == layer and n != 'GND':
                c.set_source_rgb(*colour(n, l)); c.set_line_width(w + glow); path(p); c.stroke()
        c.pop_group_to_source(); c.paint_with_alpha(alpha * dim)
for x, y, w, h, t, shape, layers, drill, n, name in b.pads:
    if any(l in ('F.Cu', 'B.Cu', '*.Cu', 'F&B.Cu') for l in layers):
        c.save(); c.translate(x, y); c.rotate(-math.radians(t)); c.set_source_rgba(.93, .76, .42, .9 if 'B.Cu' not in layers else .45)
        if shape in ('circle', 'oval'):
            d = min(w, h); c.set_line_width(d); c.move_to(-(w - d) / 2, -(h - d) / 2); c.line_to((w - d) / 2 + 1e-6, (h - d) / 2); c.stroke()
        elif shape != 'custom':
            c.rectangle(-w / 2, -h / 2, w, h); c.fill()
        c.restore()
for p, w, l, n in b.tracks:                             # rings of custom pads come as closed tracks
    if len(p) == 49:
        c.set_source_rgb(.93, .76, .42); c.set_line_width(w); path(p); c.stroke()
for x, y, s, d, n in b.vias:
    c.set_source_rgba(.85, .88, .95, .55); c.set_line_width((s - d) / 2); c.arc(x, y, (s + d) / 4, 0, 7); c.stroke()
for x, y, w, h, t, shape, layers, drill, n, name in b.pads:
    if drill:
        c.set_source_rgb(.027, .035, .055); c.arc(x, y, drill[0] / 2, 0, 7); c.fill()
c.set_source_rgb(.55, .62, .75); c.set_line_width(.25); outline(); c.stroke()
img.write_to_png(o.out); print(o.out)
