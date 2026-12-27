#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What lies under the microphones' data lines? The data lines run on B.Cu and return their current in In2, 0.1 mm away.

    python3 check_return.py [array.kicad_pcb]      # the saved board, in hardware/array

Prints the length of track in In2 (slots in the plane), and for the data lines (PDM*) how many of them cross a gap in In2:
a slot (a track of another net in In2) or an edge between the areas of two nets. Zones as last filled and saved."""
import math
import os
import sys

from same_netlist import kids, parse

STEP = 0.05                                          # mm between the samples along a line


def xy(node):
    return float(node[1]), float(node[2])


def one(node, name):
    return kids(node, name)[0]


def rows(ring):
    """The edges of a polygon by the 1 mm rows they pass through, so that a point looks at few of them."""
    out = {}
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        for row in range(math.floor(min(y1, y2)), math.floor(max(y1, y2)) + 1):
            out.setdefault(row, []).append((x1, y1, x2, y2))
    return out


def inside(p, edges):
    x, y = p
    c = False
    for x1, y1, x2, y2 in edges.get(math.floor(y), ()):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def crosses(a, b, c, d):
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def chains(segments):
    """The segments of a net as paths from end to end: lists of points."""
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    at = {}
    for i, (a, b) in enumerate(segments):
        at.setdefault(key(a), []).append(i)
        at.setdefault(key(b), []).append(i)
    left = set(range(len(segments)))
    while left:
        start = next((i for i in left if any(len(at[key(p)]) != 2 for p in segments[i])), next(iter(left)))
        a, b = segments[start]
        if len(at[key(a)]) == 2:
            a, b = b, a
        left.remove(start)
        path = [a, b]
        while nxt := [i for i in at[key(path[-1])] if i in left]:
            a, b = segments[nxt[0]]
            left.remove(nxt[0])
            path.append(b if key(a) == key(path[-1]) else a)
        yield path


def main():
    board = parse(sys.argv[1] if len(sys.argv) > 1 else os.path.join("array.kicad_pcb"))
    net = lambda node: one(node, "net")[-1]
    tracks = [(net(t), one(t, "layer")[1], xy(one(t, "start")), xy(one(t, "end"))) for t in kids(board, "segment") + kids(board, "arc")]
    slots = [(n, a, b) for n, layer, a, b in tracks if layer == "In2.Cu"]
    areas = []                                       # (net, box, edges)
    for z in kids(board, "zone"):
        for f in kids(z, "filled_polygon"):
            if one(f, "layer")[1] != "In2.Cu":
                continue
            pts = [xy(p) for p in kids(one(f, "pts"), "xy")]
            xs, ys = zip(*pts)
            areas.append((net(z), (min(xs), min(ys), max(xs), max(ys)), rows(pts)))
    assert areas, "no filled zones in In2: fill them and save"

    def under(p):
        for n, (x1, y1, x2, y2), edges in areas:
            if x1 <= p[0] <= x2 and y1 <= p[1] <= y2 and inside(p, edges):
                return n

    data = {}
    for n, layer, a, b in tracks:
        if layer == "B.Cu" and n.lstrip("/").startswith("PDM"):
            data.setdefault(n, []).append((a, b))
    slot_lines, edge_lines, slot_count, edge_count, edges = set(), set(), 0, 0, {}
    for n, segments in sorted(data.items()):
        for a, b in segments:
            hit = sum(crosses(a, b, c, d) for m, c, d in slots if m != n)
            if hit:
                slot_lines.add(n)
                slot_count += hit
        for path in chains(segments):
            last = None
            for a, b in zip(path, path[1:]):
                k = max(1, int(math.dist(a, b) / STEP))
                for i in range(k + 1):
                    here = under((a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k))
                    if here is None:                 # a gap or a via's hole: what matters is what lies beyond
                        continue
                    if last is not None and here != last:
                        edge_lines.add(n)
                        edge_count += 1
                        pair = " - ".join(sorted((here, last)))
                        edges[pair] = edges.get(pair, 0) + 1
                    last = here
    signal = [math.dist(a, b) for n, a, b in slots]
    print(f"track in In2: {sum(signal):.0f} mm in {len(signal)} pieces, {len({n for n, a, b in slots})} nets")
    print(f"data lines on B.Cu: {len(data)}; cross a gap in In2: {len(slot_lines | edge_lines)}")
    print(f"  a slot (track in In2): {len(slot_lines)} lines, {slot_count} crossings")
    print(f"  an edge between areas: {len(edge_lines)} lines, {edge_count} crossings: "
          + ", ".join(f"{k} {v}" for k, v in sorted(edges.items(), key=lambda e: -e[1])))


if __name__ == "__main__":
    main()
