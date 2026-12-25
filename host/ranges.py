#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""How well the distance of a source is told: its spread and bias over many maps of simulated scenes,
behind "Distance" in README.md. numpy only.

    ranges.py [case...] [--wcam PATH] [--phase 0 0.2] [--jobs N]

Each row is a case at one phase error (rad rms per microphone, unknown to the engine), each column a
true distance: the median of the distances listed and their 10th and 90th percentile, in m ("far" =
no curvature). Then, over all of them: bias and rms of 1/distance in 1/m, how many maps held the
truth within the interval given (1/distance +- doubt), and in how many the app shows a distance (~),
a bound it may not be under (>, and how often the truth is over it) or nothing.
"""
import argparse
import concurrent.futures
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
DISTANCES = [0.4, 0.7, 1.0, 1.5, 2, 3, 5, 10]
SKIP = 4            # maps before the sweep has been round once
MAPS = 15

# name: (azimuth, elevation, type, level, band kHz, further sources)
CASES = {
    "20-60k": (10, 5, "noise", -35, (20, 60), []),
    "40 deg off": (40, 0, "noise", -35, (20, 60), []),
    "8-12k": (10, 5, "noise", -35, (8, 12), []),
    "80-100k": (-15, 8, "noise", -35, (80, 99), []),
    "8-100k": (-15, -8, "noise", -35, (8, 99), []),
    "tone 40.8k": (10, 5, "tone", -35, (40.78125,), []),
    "weak -75": (10, 5, "noise", -75, (20, 60), []),
    "weak 8-12k": (10, 5, "noise", -70, (8, 12), []),
    "weak -85": (10, 5, "noise", -85, (30, 50), []),
    "2nd 8 deg": (10, 5, "noise", -35, (20, 60), ["noise,18,5,3,-35,20000,60000"]),
    "2nd louder": (10, 5, "noise", -45, (20, 60), ["noise,-25,-10,0.6,-25,20000,60000"]),
}


def shown(focus, doubt):
    """What app/ui-core/ui.cpp writes beside the level: ("~" | ">" | "", metres)."""
    w = 1 / focus if focus > 0 else 0
    if doubt * 3 <= w:
        return "~", 1 / w
    near = 1 / (w + doubt) if w + doubt > 0 else np.inf
    return (">", np.floor(near)) if near >= 1 else ("", 0)


def measure(wcam, tmp, case, dist, phase, seed):
    """Per map after the first round: (focus, doubt or None) of the source, or None if not listed."""
    az, el, kind, level, band, others = CASES[case]
    src = ",".join(map(str, [kind, az, el, dist, level, *[f * 1000 for f in band]]))
    rec, log = tmp / "r.wcr", tmp / "r.log"
    subprocess.run([sys.executable, HERE / "sim.py", rec, "--seconds", str(MAPS * 0.04), "--seed", str(seed),
                    "--phase-spread", str(phase), "--source", src, *[a for s in others for a in ("--source", s)]],
                   check=True, capture_output=True)
    subprocess.run([wcam, "maps", rec, "--count", str(SKIP + MAPS), "--log", log], check=True, capture_output=True)
    u = np.sin(np.radians([az, el]))
    out = []
    for line in log.read_text().splitlines()[SKIP:]:
        peaks = [[float(v) for v in p.split(",")] for p in line.split()[3:]]
        near = [p for p in peaks if np.hypot(p[0] - u[0], p[1] - u[1]) < 0.04]
        out.append((near[0][3], near[0][4] if len(near[0]) > 4 else None) if near else None)
    rec.unlink()
    return out


def report(case, phase, results):
    cells, errors, held, kinds, over, missed = [], [], [], {"~": 0, ">": 0, "": 0}, [], 0
    for dist, maps in zip(DISTANCES, results):
        missed += sum(m is None for m in maps)
        maps = [m for m in maps if m is not None]
        if not maps:
            cells.append("not listed")
            continue
        z = np.array([f if f > 0 else np.inf for f, _ in maps])
        lo, mid, hi = np.quantile(z, [0.1, 0.5, 0.9], method="nearest")
        fmt = lambda v: "far" if np.isinf(v) else f"{v:.2f}" if v < 3 else f"{v:.1f}"
        cells.append(f"{fmt(mid)} [{fmt(lo)}-{fmt(hi)}]")
        for f, doubt in maps:
            w = 1 / f if f > 0 else 0
            errors.append(w - 1 / dist)
            if doubt is None:
                continue
            held.append(abs(w - 1 / dist) <= doubt)
            kind, metres = shown(f, doubt)
            kinds[kind] += 1
            if kind == ">":
                over.append(dist >= metres)
    e = np.array(errors)
    text = f"{case:11s} {phase:3.1f} " + " ".join(f"{c:16s}" for c in cells)
    if len(e):
        text += f" | 1/m {e.mean():+.3f} rms {np.sqrt((e ** 2).mean()):.3f}"
    if held:
        n = len(held)
        text += (f", held {100 * np.mean(held):.0f} %, ~ {100 * kinds['~'] / n:.0f} %, > {100 * kinds['>'] / n:.0f} %"
                 + (f" (true {100 * np.mean(over):.0f} %)" if over else "") + f", none {100 * kinds[''] / n:.0f} %")
    return text + (f", {missed} not listed" if missed else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--wcam", default=HERE / "build/wcam")
    ap.add_argument("--phase", nargs="*", type=float, default=[0, 0.2])
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    print(f"{'case':11s} rad " + " ".join(f"{f'{d} m':16s}" for d in DISTANCES))
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        def job(j):
            case, phase, i = j
            where = pathlib.Path(tmp) / f"{case.replace(' ', '-')}-{phase}-{i}"
            where.mkdir()
            # each distance another set of phase errors: another device
            return measure(args.wcam, where, case, DISTANCES[i], phase, 1 + i)
        rows = [(c, p) for c in args.cases or CASES for p in args.phase]
        results = pool.map(job, [(c, p, i) for c, p in rows for i in range(len(DISTANCES))])
        for case, phase in rows:
            print(report(case, phase, [next(results) for _ in DISTANCES]), flush=True)


if __name__ == "__main__":
    main()
