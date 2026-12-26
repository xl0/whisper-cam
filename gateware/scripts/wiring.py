#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The one table from microphone position to channel: makes it from the positions. numpy, scipy.

    wiring.py           write docs/array-208.csv (columns clock, line, select) and
                        docs/array-208-wiring.csv, and report trace lengths and delays

In: x, y, fit and pair of docs/array-208.csv, docs/array-208-balls.csv, and the settings below. Rerun after changing either.

line 0-103    data line = one pair of microphones; line = 8 * buffer + 2 * output + h
buffer 0-12   1:4 clock buffer (LMK1C1104), 8 lines, 16 microphones near each other
output 0-3    buffer output = clock net = 2 lines, 4 microphones; csv column clock = line // 2
select        1: SELECT = VDD, the even channel of its line; 0: SELECT = GND, the odd one
"""
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "docs/array-208.csv"
WIRING = ROOT / "docs/array-208-wiring.csv"
BALLS = ROOT / "docs/array-208-balls.csv"
IODB = ROOT / ".local/tools/oss-cad-suite/share/trellis/database/ECP5/LFE5U-25F/iodb.json"
BUILDS = (208, 128, 96, 64)

# ---- settings: the assignments a layout may change ----
FPGA_AT = (0.0, -84.0)          # centre of the caBGA256, mm, front view; the discs' radius is 66
FPGA_TURN = 45                  # degrees anticlockwise; None: the shortest wiring of 0, 90, 180, 270
PDM_BANKS = (0, 1, 6, 7)        # at 1.8 V (pins.py has every bank's supply); 2, 3 and 8 are not
# balls fixed by the layout, {"line 5": "A3", "clock 2": "B4"}; any not in the file are placed around them
FIXED = {net.replace("PDM", "line ").replace("FCLK", "clock "): ball for net, ball in
         (r.split(",") for r in BALLS.read_text().split() if r.startswith(("PDM", "FCLK")))}

HOLE_KEEPOUT = 12.0             # mm from the centre: no buffer under the camera
DETOUR = 1.2                    # routed length / straight line (assumed)
PS_PER_MM = 6.7                 # FR4 (assumed)
PF_PER_MM = 0.11                # about 50-60 ohm trace (assumed)


def read_positions():
    rows = [r.split(",") for r in CSV.read_text().splitlines() if r[:1] not in ("#", "x", "")]
    assert len(rows) == 208
    return rows, np.array([[float(r[0]), float(r[1])] for r in rows])


def length(points):
    return sum(np.hypot(*(b - a)) for a, b in zip(points, points[1:]))


def path_from(start, mics, p):
    """Shortest trace from start through all of mics: (length, order)."""
    return min((length([start, *p[list(o)]]), o) for o in itertools.permutations(mics))


def clusters(mid, n=13, size=8, tries=200):
    """Pair midpoints into n groups of exactly size, each as compact as can be found."""
    best = None
    for seed in range(tries):
        rng = np.random.default_rng(seed)
        c = mid[[rng.integers(len(mid))]]
        while len(c) < n:                                   # spread-out starting centres
            d = ((mid[:, None] - c[None]) ** 2).sum(-1).min(1)
            c = np.vstack([c, mid[rng.choice(len(mid), p=d / d.sum())]])
        old = None
        while True:
            cost = ((mid[:, None] - np.repeat(c, size, 0)[None]) ** 2).sum(-1)
            label = np.empty(len(mid), int)
            i, j = linear_sum_assignment(cost)
            label[i] = j // size
            if old is not None and (label == old).all():
                break
            old = label
            c = np.array([mid[label == k].mean(0) for k in range(n)])
        total = sum(cost[i, j])
        if best is None or total < best[0]:
            best = total, label
    return [np.flatnonzero(best[1] == k) for k in range(n)]


def matchings(items):
    if not items:
        yield []
        return
    for k in range(1, len(items)):
        rest = items[1:k] + items[k + 1:]
        for m in matchings(rest):
            yield [(items[0], items[k])] + m


def from_fpga(q):
    """Angle as seen from the FPGA, growing from left to right: the order of numbering."""
    d = np.asarray(q) - FPGA_AT
    return -np.arctan2(d[..., 1], d[..., 0])


def lines_and_buffers(p, pair):
    """line of each pair number, buffer positions, and the mic order along each clock net."""
    ids = np.unique(pair)
    mics = [np.flatnonzero(pair == i) for i in ids]
    mid = np.array([p[m].mean(0) for m in mics])
    groups = clusters(mid)
    at = []
    for g in groups:
        b = mid[g].mean(0)
        r = np.hypot(*b)
        at.append(b * max(1, HOLE_KEEPOUT / r))
    order = np.argsort([from_fpga(b) for b in at])
    line, buffers, nets = {}, [], []
    for n, k in enumerate(order):
        b = at[k]
        net = {(i, j): path_from(b, [*mics[i], *mics[j]], p)
               for i, j in itertools.combinations(groups[k], 2)}
        four = min(matchings(sorted(groups[k])), key=lambda m: sum(net[q][0] for q in m))
        four = sorted(four, key=lambda q: from_fpga(mid[list(q)].mean(0)))
        for o, q in enumerate(four):
            for h, i in enumerate(sorted(q, key=lambda i: from_fpga(mid[i]))):
                line[ids[i]] = 8 * n + 2 * o + h
            nets.append(net[q][1])
        buffers.append(b)
    return line, np.array(buffers), nets


def ball_places():
    """{ball: (x, y) mm} from the package centre, seen from the board's front; {ball: bank}."""
    db = json.loads(IODB.read_text())
    bank = {(b["col"], b["row"], b["pio"]): b["bank"] for b in db["pio_metadata"]}
    at, banks = {}, {}
    for ball, v in db["packages"]["CABGA256"].items():
        row, col = "ABCDEFGHJKLMNPRT".index(ball[0]), int(ball[1:]) - 1
        # the part is on the back face: mirrored as seen from the front
        at[ball] = np.array([-(col - 7.5) * 0.8, (7.5 - row) * 0.8])
        banks[ball] = bank[v["col"], v["row"], v["pio"]]
    return at, banks


def assign_balls(ends, buffers):
    """ends: per line the mic positions. Returns (turn, {signal: ball}), signals "line n", "clock n"."""
    at, banks = ball_places()
    pool = sorted(b for b in at if banks[b] in PDM_BANKS and b not in FIXED.values())
    signals = [f"line {i}" for i in range(len(ends))] + [f"clock {g}" for g in range(len(buffers))]
    goal = [e for e in ends] + [b[None] for b in buffers]
    free = [i for i, s in enumerate(signals) if s not in FIXED]
    best = None
    for turn in (0, 90, 180, 270) if FPGA_TURN is None else (FPGA_TURN,):
        a = np.radians(turn)
        rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        ball = np.array([rot @ at[b] + FPGA_AT for b in pool])
        cost = np.array([np.hypot(*(ball[None] - goal[i][:, None]).T).min(1) for i in free]).reshape(len(free), len(pool))
        i, j = linear_sum_assignment(cost)
        if best is None or cost[i, j].sum() < best[0]:
            best = cost[i, j].sum(), turn, {signals[free[k]]: pool[n] for k, n in zip(i, j)}
    _, turn, balls = best
    a = np.radians(turn)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    balls.update(FIXED)
    return turn, balls, {b: rot @ at[b] + FPGA_AT for b in at}


def make():
    """The two files' contents, and what report() needs."""
    rows, p = read_positions()
    pair = np.array([int(r[3]) for r in rows])
    fit = np.array([int(r[2]) for r in rows])
    line_of, buffers, nets = lines_and_buffers(p, pair)
    line = np.array([line_of[i] for i in pair])
    select = np.zeros(len(p), int)
    ends = []
    for n in range(104):
        m = np.flatnonzero(line == n)
        assert len(m) == 2 and fit[m[0]] == fit[m[1]], "a pair is shared by builds or not whole"
        near, far = sorted(m, key=lambda i: np.hypot(*(p[i] - FPGA_AT)))
        select[far] = 1
        ends.append(p[[near, far]])
    turn, balls, ball_at = assign_balls(ends, buffers)

    table = ["# 208 positions, seen from the front (the sound side), +y up; fit = smallest build "
             "(64, 96, 128, 208); pair = shared data line; clock = clock net; line, select: "
             "gateware/scripts/wiring.py", "x_mm,y_mm,fit,pair,clock,line,select"]
    table += [",".join(r[:4]) + f",{n // 2},{n},{s}" for r, n, s in zip(rows, line, select)]

    # trace lengths, mm: data ball -> near mic -> far mic; clock ball -> buffer -> along the net
    data = [(np.hypot(*(ball_at[balls[f"line {n}"]] - e[0])), np.hypot(*(e[1] - e[0])))
            for n, e in enumerate(ends)]
    data = DETOUR * np.array(data)
    feed = DETOUR * np.array([np.hypot(*(ball_at[balls[f"clock {g}"]] - b))
                              for g, b in enumerate(buffers)])
    wiring = ["# One row per data line; made by gateware/scripts/wiring.py. FPGA LFE5U-25F caBGA256 "
              f"centred at {FPGA_AT} mm, turned {turn} degrees, on the back face. data_mm and "
              "clock_mm: estimated trace from the ball to the line's farther mic and to the buffer",
              "line,buffer,output,data_ball,data_mm,buffer_x_mm,buffer_y_mm,clock_ball,clock_mm"]
    for n in range(104):
        g = n // 8
        wiring.append(f"{n},{g},{n % 8 // 2},{balls[f'line {n}']},{data[n].sum():.0f},"
                      f"{buffers[g][0]:.1f},{buffers[g][1]:.1f},{balls[f'clock {g}']},{feed[g]:.0f}")
    est = dict(p=p, line=line, select=select, fit=fit, buffers=buffers, nets=nets, data=data,
               feed=feed, turn=turn)
    return "\n".join(table) + "\n", "\n".join(wiring) + "\n", est


def report(e):
    p, buffers = e["p"], e["buffers"]
    trace = np.zeros(len(p))            # clock ball -> mic -> data ball, mm
    net_len, clock_load = [], []
    for c, order in enumerate(e["nets"]):
        along, at = 0, buffers[c // 4]
        for m in order:
            along += DETOUR * np.hypot(*(p[m] - at))
            at = p[m]
            n = e["line"][m]
            near = e["data"][n][0]
            far = np.hypot(*(p[m] - p[(e["line"] == n) & (e["select"] == 0)][0])) * DETOUR
            trace[m] = e["feed"][c // 4] + along + near + (far if e["select"][m] else 0)
        net_len.append(along)
        clock_load.append(4 * 15 + PF_PER_MM * along)
    reach = [max(np.hypot(*(p[m] - buffers[e["line"][m] // 8])) for m in np.flatnonzero(e["line"] // 8 == g))
             for g in range(13)]
    ns = trace * PS_PER_MM / 1000
    data_len = e["data"].sum(1)
    print(f"FPGA turned {e['turn']} degrees; buffers reach {max(reach):.0f} mm at most")
    for name, v in (("clock: FPGA to buffer", e["feed"]), ("clock net: buffer through 4 mics", net_len),
                    ("data line: FPGA through both mics", data_len), ("clock + data round trip", trace)):
        print(f"  {name:36s}{np.min(v):4.0f} - {np.max(v):3.0f} mm")
    print(f"  round trip in traces {ns.min():.2f} - {ns.max():.2f} ns; spread within one buffer's "
          f"16 mics up to {max(np.ptp(ns[e['line'] // 8 == g]) for g in range(13)):.2f} ns")
    print(f"  clock net load {max(clock_load):.0f} pF at most; data line load "
          f"{55 + 8 + PF_PER_MM * data_len.max():.0f} pF at most (limit 110)")
    for b in BUILDS:
        fitted = e["fit"] <= b
        used = len({(n // 2) for n in e["line"][fitted]})
        print(f"  build {b}: {fitted.sum()} mics on {used} of 52 clock nets, "
              f"{len(set(e['line'][fitted] // 8))} of 13 buffers")


def main():
    table, wiring, est = make()
    CSV.write_text(table)
    WIRING.write_text(wiring)
    report(est)


if __name__ == "__main__":
    main()
