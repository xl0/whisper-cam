# SPDX-License-Identifier: MIT
"""What a program can see of a figure's layout: texts over texts, texts outside their block, lines through texts and blocks.

fig.py calls it on every save. Texts are measured by inkscape, everything else is known from the drawing."""
import itertools
import subprocess


def measure_texts(path):
    """{text number: (left, top, right, bottom)} of a saved figure."""
    query = subprocess.run(["inkscape", "--query-all", path], capture_output=True, text=True, timeout=120).stdout
    areas = {}
    for row in query.splitlines():
        name, *numbers = row.split(",")
        if name[:1] == "t" and name[1:].isdigit():
            x, y, w, h = map(float, numbers)
            areas[int(name[1:])] = (x, y, x + w, y + h)
    return areas


def clip(p, q, area):
    """Does the straight line p-q touch the rectangle (left, top, right, bottom)?"""
    t0, t1 = 0, 1
    for a, b, low, high in ((p[0], q[0], area[0], area[2]), (p[1], q[1], area[1], area[3])):
        if abs(b - a) < 1e-9:
            if a < low or a > high:
                return False
        else:
            u, v = sorted(((low - a) / (b - a), (high - a) / (b - a)))
            t0, t1 = max(t0, u), min(t1, v)
    return t0 < t1


def crossings(fig):
    """Places where two lines of the figure cross; not an error, but fewer are better."""
    side = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return sum(side(a, b, c) * side(a, b, d) < -1 and side(c, d, a) * side(c, d, b) < -1
               for (a, b, *_), (c, d, *_) in itertools.combinations(fig.lines, 2))


def layout_warnings(fig):
    found, words, areas = [], fig.contents, fig.areas
    for (i, a), (j, b) in itertools.combinations(areas.items(), 2):
        if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 3 and b[1] < a[3] - 3:   # letters may touch: 1 px sideways, 3 px up and down
            found.append(f"texts overlap: {words[i]!r} / {words[j]!r}")
    for i, a in areas.items():
        if a[0] < 6 or a[1] < 4 or a[2] > fig.W - 6 or a[3] > fig.H - 4:
            found.append(f"off the canvas: {words[i]!r}")
        for p, q, width, *_ in [] if i in fig.on_lines else fig.lines + fig.edges:
            m = width / 2
            if clip(p, q, (a[0] - m, a[1] + 1 - m, a[2] + m, a[3] - 1 + m)):
                found.append(f"line {p} {q} through the text {words[i]!r}")
    for x, y, w, h, first, last in fig.boxes:
        for i in range(first, last + 1):
            a = areas.get(i)
            if a and (a[0] < x + 4 or a[2] > x + w - 4 or a[1] < y + 2 or a[3] > y + h - 2):
                found.append(f"text leaves its block: {words[i]!r}")
        for p, q, width, on_blocks in fig.lines:
            if not on_blocks and clip(p, q, (x + 6, y + 6, x + w - 6, y + h - 6)):          # an arrow may touch the edge it points to
                found.append(f"line {p} {q} through the block {words[first]!r}")
    return list(dict.fromkeys(found))
