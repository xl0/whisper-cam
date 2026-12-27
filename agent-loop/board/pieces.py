#!/usr/bin/env python3
"""Is a supply's copper one piece? Finds areas that a track has cut, or that hang on a thin track or one via.

  pieces.py BOARD.kicad_pcb VM=3@U201 5V=2.5@U202 'Net-(U501-PH)=1'      net = amperes @ part that feeds it (without: the largest piece)
  --all: also what is joined well enough, and resistors and test points

A net's copper on every layer is taken apart wherever it is narrower than the current wants (MM_PER_A); a via carries A_PER_MM of drill.
For the parts on the net it prints how many amperes can come to them from the source through that, `!` if less than the net's current,
and the last pieces the full current reaches. A part that draws little is no fault: judge. In1 is left out (ground).
No physics (a voltage-drop solver gives the volts). Reads the saved file only. Needs python3-cairo, numpy, scipy.
"""
import argparse, collections, fnmatch, math, os, sys
import cairo, numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from look import Board

MM_PER_A, A_PER_MM, PX = 0.33, 4, 20                      # width per ampere, amperes per mm of drill (cautious for 20 K); pixels per mm
LAYERS = ('F.Cu', 'In2.Cu', 'B.Cu')


class Net:
    """One net's copper. pieces: (layer, number) -> [mm2, x, y]; links: {node: {node: amperes}}; a node is a piece, a via or a pad."""

    def __init__(self, b, name, amps):
        self.links = collections.defaultdict(dict)
        self.pieces, self.pads = {}, collections.defaultdict(list)
        own = [p for p in b.pads if p[8] == name]
        vias = [v for v in b.vias if v[4] == name]
        at = [q for z in b.zones + b.solid if z[2] == name for q in z[0]] + [q for t in b.tracks if t[3] == name for q in t[0]] + own
        self.x0, self.y0 = (min(q[i] for q in at) - 3 for i in (0, 1))
        self.size = [int((max(q[i] for q in at) + 3 - o) * PX) for i, o in ((0, self.x0), (1, self.y0))]
        for l in LAYERS:
            m, spots = self.raster(b, name, l, own, vias)
            if not m.any():
                continue
            r = MM_PER_A * amps / 2
            depth = ndimage.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] / PX
            wide, n = ndimage.label((depth >= r - 0.5 / PX) | spots, np.ones((3, 3)))
            # every pad and via is in a piece too, if only its own; then what a disc of the wanted width can reach, by piece
            far, (iy, ix) = ndimage.distance_transform_edt(wide == 0, return_indices=True)
            label = np.where((far / PX <= r) & m, wide[iy, ix], 0)
            some = range(1, n + 1)
            for i, area, (y, x) in zip(some, ndimage.sum(m, label, some), ndimage.center_of_mass(m, label, some)):
                self.pieces[l, i] = [area / PX ** 2, x / PX + self.x0, y / PX + self.y0]
            self.thin(l, depth, label, n, r)
            for k, v in enumerate(vias):
                self.touch(('via', k), v[3] * A_PER_MM, l, label, v[0], v[1], v[2] / 2, v[2] / 2, 0)
            for p in own:
                if l in p[6] or '*.Cu' in p[6]:
                    self.touch(self.pad(p), 1e3, l, label, p[0], p[1], p[2] / 2, p[3] / 2, p[4])
        for p in own:
            self.pads[p[9].split('.')[0]].append(self.pad(p))

    def pad(self, p):
        return 'pad', p[9], round(p[0], 2), round(p[1], 2)

    def raster(self, b, name, l, own, vias):
        """All copper of the net on the layer, and its pads and vias alone."""
        s = cairo.ImageSurface(cairo.FORMAT_A8, *self.size); c = cairo.Context(s)
        c.set_antialias(cairo.ANTIALIAS_NONE); c.scale(PX, PX); c.translate(-self.x0, -self.y0)
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        for q, ll, n in b.zones + b.solid:
            if ll == l and n == name:
                c.move_to(*q[0]); [c.line_to(*p) for p in q[1:]]; c.close_path(); c.fill()
        for q, w, ll, n in b.tracks:
            if ll == l and n == name:
                c.set_line_width(w); c.move_to(*q[0]); [c.line_to(*p) for p in q[1:]]; c.stroke()
        grab = lambda: (s.flush(), (np.frombuffer(s.get_data(), np.uint8).reshape(self.size[1], -1)[:, :self.size[0]] > 0).copy())[1]
        lines = grab()
        c.set_operator(cairo.OPERATOR_CLEAR); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
        for v in vias:
            c.arc(v[0], v[1], v[2] / 2, 0, 7); c.fill()
        for p in own:
            if l in p[6] or '*.Cu' in p[6]:
                c.save(); c.translate(p[0], p[1]); c.rotate(-math.radians(p[4])); c.rectangle(-p[2] / 2, -p[3] / 2, p[2], p[3]); c.fill(); c.restore()
        spots = grab()
        return lines | spots, spots

    def link(self, a, b, amps):
        for x, y in ((a, b), (b, a)):
            self.links[x][y] = max(self.links[x].get(y, 0), amps)

    def thin(self, l, depth, label, n, r):
        """Pieces of one layer joined by narrower copper: for each the widest way."""
        group = list(range(n + 1))
        find = lambda i: i if group[i] == i else find(group[i])
        for d in (9, *np.arange(r, .04, -.05)):
            if len({find(i) for i in range(1, n + 1)}) < 2:
                break
            part = ndimage.label((depth >= d) | (label > 0), np.ones((3, 3)))[0]
            here = collections.defaultdict(set)
            for v in np.unique(part[label > 0].astype(np.int64) * 100000 + label[label > 0]):
                here[v // 100000].add(int(v % 100000))
            for js in map(sorted, here.values()):
                for j in js[1:]:
                    if find(j) != find(js[0]):
                        group[find(j)] = find(js[0])
                        self.link((l, js[0]), (l, j), 2 * d / MM_PER_A)

    def touch(self, node, amps, l, label, x, y, w, h, turn):
        """Joins a via or pad to the pieces it lies on."""
        if round(turn) % 180 == 90:
            w, h = h, w
        i0, i1 = (max(0, int((v - self.y0) * PX)) for v in (y - h, y + h)); j0, j1 = (max(0, int((v - self.x0) * PX)) for v in (x - w, x + w))
        for i in np.unique(label[i0:i1 + 1, j0:j1 + 1]):
            if i:
                self.link(node, (l, int(i)), amps)

    def flow(self, sources, sinks, enough):
        """Most amperes from sources to sinks (Edmonds-Karp), and the nodes on the source's side of the narrowest place."""
        left = {a: dict(n) for a, n in self.links.items()}
        left['from'] = {s: 1e6 for s in sources}
        for s in sinks:
            left.setdefault(s, {})['to'] = 1e6
        total = 0
        while True:
            came, todo = {'from': None}, collections.deque(['from'])
            while todo and 'to' not in came:
                a = todo.popleft()
                for n, c in left.get(a, {}).items():
                    if c > 1e-6 and n not in came:
                        came[n] = a; todo.append(n)
            if 'to' not in came or total >= enough:
                return total, came
            way, n = [], 'to'
            while came[n] is not None:
                way.append((came[n], n)); n = came[n]
            f = min(left[a][n] for a, n in way)
            for a, n in way:
                left[a][n] -= f; back = left.setdefault(n, {}); back[a] = back.get(a, 0) + f
            total += f


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('board'); a.add_argument('nets', nargs='+'); a.add_argument('--all', action='store_true')
    o = a.parse_args()
    b = Board(o.board)
    names = sorted({p[8] for p in b.pads} - {''})
    for word in o.nets:
        word, _, feeder = word.partition('@'); pattern, _, amps = word.rpartition('='); amps = float(amps)
        for name in [n for n in names if n == pattern] or fnmatch.filter(names, pattern) or sys.exit(f'no net {pattern}'):
            n = Net(b, name, amps)
            if feeder and feeder not in n.pads:
                sys.exit(f'{feeder} is not on {name}')
            src = n.pads[feeder] if feeder else [max(n.pieces, key=lambda k: n.pieces[k][0])]
            print(f'{name}, {amps:g} A from {feeder or "the largest piece"}: {len(n.pieces)} pieces')
            say = lambda k: f'{k[0][:-3]} {n.pieces[k][0]:.1f} mm2 at {n.pieces[k][1]:.1f},{n.pieces[k][2]:.1f}'
            low = collections.defaultdict(list)
            for part, pads in sorted(n.pads.items()):
                if part != feeder and (o.all or not part.startswith(('R', 'TP'))):
                    f, side = n.flow(src, pads, amps)
                    if f < amps - .05:
                        low[round(f, 1), tuple(sorted(k for k in side if k in n.pieces and any(y not in side for y in n.links[k])))].append(part)
                    elif o.all:
                        low[amps, ()].append(part)
            for (f, cut), parts in sorted(low.items()):
                print(f'  {"!" if f < amps else " "} {f:4.1f} A  {" ".join(parts)}' + (f'   after {"; ".join(map(say, cut[:3]))}' if cut else ''))


if __name__ == '__main__':
    main()
