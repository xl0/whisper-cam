"""Which microphones of the small board get which type and which hole: 2 x 2 groups of four pairs (a pair shares a data line and stays alike).

    python3 agent-loop/array/mix.py [--search]

Without --search: beam and worst ghost of the whole board, of each half (one type, one hole) and of each group as
docs/array-32.csv has them. With it: tries all ways, prints the best as the lines of each group; writes nothing.
Wanted: each half by itself still gives a map, and all groups have the same middle and spread, so that a source that is
nearer to one side of the board does not look like a difference between groups. numpy only."""
import csv
import itertools
import sys
from pathlib import Path

import numpy as np

import sim

CSV = Path(__file__).resolve().parents[2] / "docs/array-32.csv"
rows = list(csv.DictReader(r for r in CSV.read_text().splitlines() if r[0] != "#"))
p = np.array([(float(r["x_mm"]), float(r["y_mm"])) for r in rows]) * 1e-3
line = np.array([int(r["line"]) for r in rows])


def tell(name, q):
    out = []
    for f in (20e3, 40e3):
        pr, k = sim.profile(q, 2 * sim.k_of(f)), sim.k_of(f)
        (beam, straight, _), (_, aside, _) = pr.at(0, k), pr.at(np.radians(45), k)
        out.append(f"{f / 1e3:.0f} kHz: beam {beam:4.1f} deg, ghost {straight:5.1f} dB, source at 45 deg {aside:5.1f}")
    print(f"{name:22s}{len(q):3d}  ", "   ".join(out), f"  middle {np.hypot(*q.mean(0)) * 1e3:4.1f} mm, rms radius {np.sqrt((q ** 2).sum(1).mean()) * 1e3:.1f}")


def search():
    step = 2 * np.pi / .076 / 4
    a = np.arange(-1300, 1300 + step, step)
    g = np.stack(np.meshgrid(a, a[a >= 0], indexing="ij"), -1).reshape(-1, 2)
    r = np.hypot(*g.T)
    g = g[(r > 130) & (r <= 1300)]                                           # outside a half's main lobe; 40 kHz, up to 50 degrees aside
    e = np.stack([np.exp(1j * p[line == i] @ g.T).sum(0) for i in range(16)]).astype(np.complex64)
    halves = np.array([h for h in itertools.combinations(range(16), 8) if h[0] == 0])
    m = np.zeros((len(halves), 16), np.float32)
    np.put_along_axis(m, halves, 1, 1)
    ghost = lambda m: np.concatenate([(np.abs(b @ e) ** 2).max(1) for b in np.array_split(m, 40)]) / 256
    worst = np.maximum(ghost(m), ghost(1 - m))
    best = np.argsort(worst)[:1500]
    # each pair's sums of x, y, x2 - y2, 2xy, r2, in units of the array's rms radius: what shall be alike in all groups
    x, y = (p / np.sqrt((p ** 2).sum(1).mean())).T
    what = np.stack([np.bincount(line, v) for v in (x, y, x * x - y * y, 2 * x * y, x * x + y * y)], 1) / 8
    found = []
    for n, i in enumerate(best):
        for j in best[:n]:
            t, h = m[i], m[j]
            if t @ h != 4:
                continue
            groups = np.stack([t * h, t * (1 - h), (1 - t) * h, (1 - t) * (1 - h)])
            uneven = np.abs(groups @ what - what.mean(0) * 4).max()
            found.append((10 * np.log10(worst[i]) + 10 * uneven, 10 * np.log10(worst[i]), uneven, i, j))
    for score, db, uneven, i, j in sorted(found)[:8]:
        t, h = m[i] > 0, m[j] > 0
        print(f"score {score:6.2f}  worst ghost of a half {db:5.1f} dB  uneven {uneven:.2f}  ",
              *(np.flatnonzero(s).tolist() for s in (t & h, t & ~h, ~t & h, ~t & ~h)))


if "--search" in sys.argv:
    search()
else:
    part, hole = (np.array([r[c] for r in rows]) for c in ("part", "hole"))
    tell("all", p)
    for c in (part, hole):
        for v in sorted(set(c)):
            tell(v, p[c == v])
    for v, w in sorted(set(zip(part, hole))):
        tell(f"{v} {w}", p[(part == v) & (hole == w)])
