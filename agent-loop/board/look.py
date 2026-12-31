#!/usr/bin/env python3
"""Pictures of a KiCad board to look at: areas faint, tracks strong, any mix of layers, in tiles with mm along the edges.

  look.py BOARD.kicad_pcb OUT                       whole board, all layers over each other and each alone
  look.py BOARD.kicad_pcb OUT --tile 25             the same in tiles of 25 mm (1 mm overlap)
  look.py BOARD.kicad_pcb OUT --area 90,160,128,186 --sets F B F+B F+In2 all
  --zone 0.18 --track 0.7: how solid areas and tracks are   --net 'MDI*' ...: the others go grey   --names: net names on tracks
  a ground pad joined by its area only?  --zone 0.5 --net GND --sets F

Reads the saved file only. Drawing needs python3-cairo; `Board` alone nothing.
"""
import argparse, fnmatch, math, os, re, sys

RGB = {'F.Cu': (.85, .1, .1), 'In1.Cu': (.1, .6, .2), 'In2.Cu': (.9, .5, 0), 'B.Cu': (.1, .3, .9)}
TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')


def parse(text):
    """S-expression to nested lists of strings."""
    stack = [[]]
    for m in TOKEN.finditer(text):
        if m[2] == '(':
            stack.append([])
        elif m[2] == ')':
            done = stack.pop(); stack[-1].append(done)
        else:
            stack[-1].append(m[1] if m[1] is not None else m[3])
    return stack[0][0]


def get(x, key):
    return next((c for c in x if isinstance(c, list) and c and c[0] == key), None)


def every(x, key):
    return [c for c in x if isinstance(c, list) and c and c[0] == key]


def nums(x):
    return [float(v) for v in x[1:] if not isinstance(v, list) and re.fullmatch(r'-?[\d.]+(e-?\d+)?', v)]


def net(x):
    n = get(x, 'net')
    return n[-1] if n else ''


class Board:
    """tracks (points, width, layer, net), vias (x, y, size, drill, net), zones (points, layer, net),
    pads (x, y, w, h, angle, shape, layers, drill, net, name), solid: polygons of custom pads as zones, edge [points], refs (x, y, text, side)"""

    def __init__(self, path):
        b = parse(open(path).read())
        self.tracks, self.vias, self.zones, self.pads, self.edge, self.refs, self.solid = [], [], [], [], [], [], []
        for kind in ('segment', 'arc'):
            for s in every(b, kind):
                p = [nums(get(s, k)) for k in ('start', 'mid', 'end') if get(s, k)]
                self.tracks.append((arc(*p) if len(p) == 3 else p, nums(get(s, 'width'))[0], get(s, 'layer')[1], net(s)))
        for v in every(b, 'via'):
            self.vias.append((*nums(get(v, 'at'))[:2], nums(get(v, 'size'))[0], nums(get(v, 'drill'))[0], net(v)))
        for z in every(b, 'zone'):
            for f in every(z, 'filled_polygon'):
                self.zones.append(([nums(q) for q in every(get(f, 'pts'), 'xy')], get(f, 'layer')[1], net(z)))
        for f in every(b, 'footprint'):
            self.footprint(f)
        self.drawings(b, lambda x, y: (x, y))
        xy = [p for e in self.edge for p in e]
        self.box = (min(p[0] for p in xy), min(p[1] for p in xy), max(p[0] for p in xy), max(p[1] for p in xy))

    def footprint(self, f):
        t = get(f, 'transform')
        if t:
            (x0, y0), a = nums(get(t, 'translate')), nums(get(t, 'rotate') or ['', '0'])[0]
        else:
            x0, y0, a = (nums(get(f, 'at')) + [0])[:3]
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        put = lambda x, y: (x0 + x * c + y * s, y0 - x * s + y * c)
        ref = next((p[2] for p in every(f, 'property') if p[1] == 'Reference'), '?')
        self.refs.append((x0, y0, ref, get(f, 'layer')[1][0]))
        for p in every(f, 'pad'):
            x, y, *r = nums(get(p, 'at'))
            w, h = nums(get(p, 'size'))[:2]
            d = get(p, 'drill')
            layers, turn = get(p, 'layers')[1:] if get(p, 'layers') else [], r[0] if r else 0
            self.pads.append((*put(x, y), w, h, turn, p[3], layers, nums(d) if d else [], net(p), f'{ref}.{p[1]}'))
            c1, s1, (X, Y) = math.cos(math.radians(turn)), math.sin(math.radians(turn)), put(x, y)
            own = lambda u, v: (X + u * c1 + v * s1, Y - u * s1 + v * c1)
            for g in get(p, 'primitives') or []:
                if isinstance(g, list):
                    self.primitive(g, own, [l for l in layers if l.endswith('.Cu')], net(p))
        self.drawings(f, put, 'fp_')

    def primitive(self, g, put, layers, n):
        """A custom pad's shapes: outlines as tracks, polygons as areas drawn solid."""
        w, k = (nums(get(g, 'width')) or [0])[0] if get(g, 'width') else 0, g[0]
        if k == 'gr_poly':
            q = [nums(p) for p in every(get(g, 'pts'), 'xy')]
            if q:
                self.solid += [([put(*p) for p in q], l, n) for l in layers]
            return
        if k == 'gr_circle':
            (cx, cy), e = nums(get(g, 'center')), nums(get(g, 'end')); r = math.hypot(e[0] - cx, e[1] - cy)
            q = [(cx + r * math.cos(i / 24 * math.pi), cy + r * math.sin(i / 24 * math.pi)) for i in range(49)]
        else:
            q = [nums(get(g, i)) for i in ('start', 'mid', 'end') if get(g, i)]
            q = arc(*q) if len(q) == 3 else q
        if w and len(q) > 1:
            self.tracks += [([put(*p) for p in q], w, l, n) for l in layers]

    def drawings(self, x, put, prefix='gr_'):
        for g in x:
            if not (isinstance(g, list) and g and str(g[0]).startswith(prefix) and get(g, 'layer') and get(g, 'layer')[1] == 'Edge.Cuts'):
                continue
            k = g[0][len(prefix):]
            if k == 'circle':
                (cx, cy), e = nums(get(g, 'center')), nums(get(g, 'end'))
                r = math.hypot(e[0] - cx, e[1] - cy)
                self.edge.append([put(cx + r * math.cos(i / 36 * math.pi), cy + r * math.sin(i / 36 * math.pi)) for i in range(73)])
            elif k == 'rect':
                (a, b), (c, d) = nums(get(g, 'start')), nums(get(g, 'end'))
                self.edge.append([put(*q) for q in ((a, b), (c, b), (c, d), (a, d), (a, b))])
            elif k == 'poly':
                q = [nums(p) for p in every(get(g, 'pts'), 'xy')]; self.edge.append([put(*p) for p in q + q[:1]])
            else:
                p = [nums(get(g, n)) for n in ('start', 'mid', 'end') if get(g, n)]
                self.edge.append([put(*q) for q in (arc(*p) if len(p) == 3 else p)])


def arc(a, m, b, steps=180):
    d = 2 * (a[0] * (m[1] - b[1]) + m[0] * (b[1] - a[1]) + b[0] * (a[1] - m[1]))
    if abs(d) < 1e-9:
        return [a, b]
    q = [p[0] ** 2 + p[1] ** 2 for p in (a, m, b)]
    cx = (q[0] * (m[1] - b[1]) + q[1] * (b[1] - a[1]) + q[2] * (a[1] - m[1])) / d
    cy = (q[0] * (b[0] - m[0]) + q[1] * (a[0] - b[0]) + q[2] * (m[0] - a[0])) / d
    r, (A, M, B) = math.hypot(a[0] - cx, a[1] - cy), [math.atan2(p[1] - cy, p[0] - cx) for p in (a, m, b)]
    span = (B - A) % (2 * math.pi)
    if (M - A) % (2 * math.pi) > span:
        span -= 2 * math.pi
    return [(cx + r * math.cos(A + span * i / steps), cy + r * math.sin(A + span * i / steps)) for i in range(steps + 1)]


def draw(b, area, layers, out, o):
    import cairo
    x0, y0, x1, y1 = area
    k, m = min(o.pixels / (x1 - x0), o.pixels / (y1 - y0)), 34
    W, H = int((x1 - x0) * k) + 2 * m, int((y1 - y0) * k) + 2 * m
    img = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(img)
    c.set_source_rgb(1, 1, 1); c.paint()
    c.save(); c.rectangle(m, m, W - 2 * m, H - 2 * m); c.clip()
    c.translate(m - x0 * k, m - y0 * k); c.scale(k, k)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    seen = lambda pts, r=0: (max(p[0] for p in pts) + r >= x0 and min(p[0] for p in pts) - r <= x1
                             and max(p[1] for p in pts) + r >= y0 and min(p[1] for p in pts) - r <= y1)
    wanted = lambda n: not o.net or any(fnmatch.fnmatch(n.split('/')[-1], w) or fnmatch.fnmatch(n, w) for w in o.net)
    colour = lambda l, n: c.set_source_rgb(*(RGB.get(l, (.5, 0, .5)) if wanted(n) else (.75, .75, .75)))

    def line(p):
        c.move_to(*p[0])
        for q in p[1:]:
            c.line_to(*q)
    for l in reversed(layers):                          # the front last, so on top
        c.push_group()                                  # each group solid in itself, then faint as a whole: overlaps do not add up
        for p, zl, n in b.zones:
            if zl == l and p and seen(p):
                f = 1 if n == 'GND' else .55            # supplies darker than ground
                r = RGB.get(l, (.5, 0, .5)) if wanted(n) else (.75, .75, .75)
                c.set_source_rgb(*(v * f for v in r)); line(p); c.close_path(); c.fill()
        c.pop_group_to_source(); c.paint_with_alpha(o.zone)
        c.push_group()
        for p, w, tl, n in b.tracks:
            if tl == l and seen(p, w):
                colour(l, n); c.set_line_width(w); line(p); c.stroke()
        for p, sl, n in b.solid:
            if sl == l and seen(p):
                colour(l, n); line(p); c.close_path(); c.fill()
        for x, y, w, h, a, shape, pl, drill, n, name in b.pads:
            if (l in pl or '*.Cu' in pl or ('F&B.Cu' in pl and l in ('F.Cu', 'B.Cu'))) and seen([(x, y)], max(w, h)):
                c.save(); c.translate(x, y); c.rotate(-math.radians(a)); colour(l, n)
                if shape in ('circle', 'oval'):
                    d = min(w, h); c.set_line_width(d)
                    c.move_to(-(w - d) / 2, -(h - d) / 2); c.line_to((w - d) / 2 + 1e-6, (h - d) / 2); c.stroke()
                else:
                    c.rectangle(-w / 2, -h / 2, w, h); c.fill()
                c.restore()
        c.pop_group_to_source(); c.paint_with_alpha(o.track)
    for x, y, s, d, n in b.vias:
        if seen([(x, y)], s):
            c.set_source_rgba(.35, .35, .35, .8); c.set_line_width((s - d) / 2)
            c.arc(x, y, (s + d) / 4, 0, 7); c.stroke()
            c.set_source_rgb(1, 1, 1); c.arc(x, y, d / 2, 0, 7); c.fill()
    for x, y, w, h, a, shape, pl, drill, n, name in b.pads:
        if drill and seen([(x, y)], w):
            c.set_source_rgb(0, 0, 0); c.arc(x, y, drill[0] / 2, 0, 7); c.fill()
    c.set_source_rgb(0, 0, 0); c.set_line_width(.1)
    for e in b.edge:
        line(e); c.stroke()

    def text(x, y, s, size, a=0):
        c.save(); c.translate(x, y); c.rotate(a); c.set_font_size(size); t = c.text_extents(s)
        c.move_to(-t.width / 2, t.height / 2); c.text_path(s)
        c.set_source_rgba(1, 1, 1, .85); c.set_line_width(size / 5); c.stroke_preserve()
        c.set_source_rgb(0, 0, 0); c.fill(); c.restore()
    if k > 18:
        for x, y, s, side in b.refs:
            if seen([(x, y)]) and any(l[0] == side for l in layers):
                text(x, y, s, 13 / k)
    if o.names and k > 18:
        for p, w, l, n in b.tracks:
            L = math.dist(p[0], p[-1]); mid = [(p[0][i] + p[-1][i]) / 2 for i in (0, 1)]
            if l in layers and L > 5 and seen([mid]):
                a = math.atan2(p[-1][1] - p[0][1], p[-1][0] - p[0][0])
                text(*mid, n.split('/')[-1], 10 / k, a if abs(a) <= math.pi / 2 else a + math.pi)
    c.restore()
    c.set_source_rgb(0, 0, 0); c.set_font_size(11); c.set_line_width(1)
    step = next(s for s in (1, 2, 5, 10, 20, 50) if s * k > 45)
    for v in range(math.ceil(x0 / step) * step, int(x1) + 1, step):
        X = m + (v - x0) * k; c.move_to(X, m - 6); c.line_to(X, m); c.stroke(); c.move_to(X - 9, m - 10); c.show_text(str(v))
    for v in range(math.ceil(y0 / step) * step, int(y1) + 1, step):
        Y = m + (v - y0) * k; c.move_to(m - 6, Y); c.line_to(m, Y); c.stroke(); c.move_to(3, Y + 4); c.show_text(str(v))
    c.move_to(m, H - 10); c.show_text(f'{"+".join(l[:-3] for l in layers)}   x {x0:g}..{x1:g}  y {y0:g}..{y1:g} mm')
    img.write_to_png(out); print(out)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('board'); a.add_argument('out')
    a.add_argument('--area'); a.add_argument('--tile', type=float); a.add_argument('--pixels', type=int, default=1400)
    a.add_argument('--sets', nargs='+', default=['all', 'F', 'In1', 'In2', 'B'])
    a.add_argument('--net', nargs='+'); a.add_argument('--names', action='store_true')
    a.add_argument('--zone', type=float, default=.18); a.add_argument('--track', type=float, default=.7)
    o = a.parse_args()
    b = Board(o.board); os.makedirs(o.out, exist_ok=True)
    x0, y0, x1, y1 = map(float, o.area.split(',')) if o.area else (b.box[0] - 1, b.box[1] - 1, b.box[2] + 1, b.box[3] + 1)
    nx, ny = (max(1, math.ceil((x1 - x0) / o.tile)), max(1, math.ceil((y1 - y0) / o.tile))) if o.tile else (1, 1)
    for j in range(ny):
        for i in range(nx):
            w, h = (x1 - x0) / nx, (y1 - y0) / ny
            t = (x0 + i * w - (i > 0), y0 + j * h - (j > 0), x0 + (i + 1) * w, y0 + (j + 1) * h)
            for s in o.sets:
                layers = ['F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu'] if s == 'all' else [l + '.Cu' for l in s.split('+')]
                draw(b, t, layers, os.path.join(o.out, (f'{"abcdefghijkl"[j]}{i + 1}-' if o.tile else '') + s + (o.area and '-' + o.area.replace(',', '_') or '') + '.png'), o)


if __name__ == '__main__':
    main()
