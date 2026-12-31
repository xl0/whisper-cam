"""Reads the clock lines of a board out of its KiCad file: which way each takes, and how long every piece is.

    lines(BOARD.kicad_pcb, 'MCLK')   {net: {"stub": mm from the buffer to the resistor, "edges": [(a, b, mm, points)],
                                      "source": node, "mics": {"MK1": node}}}

Each net comes back as a tree of straight-through pieces between the points where it branches or ends.
Copper that leads nowhere (less than 0.2 mm left over at a pad) is dropped.
"""
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agent-loop/board"))
from look import Board  # noqa: E402

NEAR = 0.06   # mm: two track ends this close are one point


def tree(b, net, pads):
    """Graph of one net: {node: {node: (mm, points)}}, nodes are indices of joined points; and the node of each pad."""
    pts, parent = [], []

    def node(x, y, layer):
        for i, (px, py, pl) in enumerate(pts):
            if math.hypot(px - x, py - y) < NEAR and (pl & layer):
                pts[i] = (px, py, pl | layer)
                return i
        pts.append((x, y, layer)); parent.append(len(pts) - 1)
        return len(pts) - 1

    layers = {"F.Cu": 1, "In1.Cu": 2, "In2.Cu": 4, "B.Cu": 8}
    for x, y, *_, n in b.vias:
        if n == net:
            node(x, y, 15)
    where = {name: node(x, y, 15 if d else sum(layers.get(q, 0) for q in ls)) for name, (x, y, ls, d) in pads.items()}
    tracks = [(p, layers[l]) for p, w, l, n in b.tracks if n == net]
    for p, l in tracks:
        node(*p[0], l); node(*p[-1], l)
    # a track may end inside a pad, not in its middle
    size = {name: next(q for q in b.pads if q[9] == name) for name in pads}
    graph = {i: {} for i in range(len(pts))}

    def join(i, j, mm, path):
        if i != j and mm < graph[i].get(j, (1e9,))[0]:
            graph[i][j] = (mm, path); graph[j][i] = (mm, path[::-1])

    for name, i in where.items():
        x, y, w, h, *_ = size[name]
        for j, (px, py, pl) in enumerate(pts):
            if j != i and pl & pts[i][2] and math.hypot(px - x, py - y) < max(w, h) / 2:
                join(i, j, math.hypot(px - x, py - y), [(x, y), (px, py)])
    for p, l in tracks:
        # other points that lie on this track split it
        run, on = 0.0, []
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            d = math.hypot(bx - ax, by - ay)
            for i, (x, y, pl) in enumerate(pts):
                if d and pl & l:
                    t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / d / d))
                    if math.hypot(ax + t * (bx - ax) - x, ay + t * (by - ay) - y) < NEAR:
                        on.append((run + t * d, i))
            run += d
        on.sort()
        for (s, i), (t, j) in zip(on, on[1:]):
            join(i, j, t - s, [pts[i][:2], pts[j][:2]] if len(p) == 2 else
                 [pts[i][:2], *p[1:-1], pts[j][:2]])
    return graph, where, pts


def simplify(graph, keep):
    """Cuts loops (the longer way goes), dead ends, and merges points that only pass the line on."""
    seen, order, edges = {next(iter(keep))}, [next(iter(keep))], []
    dist = {order[0]: 0.0}
    todo = set(graph)
    best = {order[0]: (0.0, None, None)}
    done = set()
    while True:                                                 # shortest ways from the source: a tree
        near = min((i for i in best if i not in done), key=lambda i: best[i][0], default=None)
        if near is None:
            break
        done.add(near)
        for j, (mm, path) in graph[near].items():
            if j not in done and best[near][0] + mm < best.get(j, (1e9,))[0]:
                best[j] = (best[near][0] + mm, near, path)
    missing = [k for k in keep if k not in done]
    if missing:
        raise SystemExit(f"not joined to the source: {missing}")
    child = {i: {} for i in done}
    for i, (d, up, path) in best.items():
        if up is not None:
            child[up][i] = (d - best[up][0], path)
    change = True
    while change:
        change = False
        for up in list(child):
            for i in list(child.get(up, {})):
                if i in keep or i not in child:
                    continue
                if not child[i]:
                    del child[up][i], child[i]; change = True
                elif len(child[i]) == 1:
                    (j, (mm, path)), = child[i].items()
                    d, before = child[up].pop(i)
                    child[up][j] = (d + mm, before + path[1:]); del child[i]; change = True
    return [(a, c, mm, path) for a in child for c, (mm, path) in child[a].items()]


def lines(path, word):
    b = Board(path)
    pad = {p[9]: p for p in b.pads}
    out = {}
    for net in sorted({p[8] for p in b.pads if word in p[8]}, key=lambda n: [int(x) for x in re.findall(r"\d+", n)]):
        on = {n: (p[0], p[1], p[6], p[7]) for n, p in pad.items() if p[8] == net and not n.startswith("TP")}
        first = next(n for n in on if n.startswith("R"))
        graph, where, pts = tree(b, net, on)
        edges = simplify(graph, [where[first]] + [where[n] for n in on if n != first])
        # the few mm between the buffer and the 0 ohm resistor
        other = pad[first.split(".")[0] + (".1" if first.endswith(".2") else ".2")][8]
        stub = sum(math.dist(p, q) for t in b.tracks if t[3] == other for p, q in zip(t[0], t[0][1:]))
        out[net.lstrip("/")] = dict(stub=stub, edges=edges, source=where[first],
                                    mics={n.split(".")[0]: where[n] for n in on if n != first})
    return out


if __name__ == "__main__":
    for name in ("tile/tile", "array/array"):
        for net, t in lines(ROOT / f"hardware/{name}.kicad_pcb", "MCLK").items():
            up = {b: (a, mm) for a, b, mm, _ in t["edges"]}

            def way(i):
                return 0 if i == t["source"] else up[i][1] + way(up[i][0])
            print(name.split("/")[0], net, f"stub {t['stub']:.1f}, copper {sum(e[2] for e in t['edges']):.1f} mm, to mics",
                  " ".join(f"{way(i):.0f}" for i in t["mics"].values()), "| pieces", len(t["edges"]))
