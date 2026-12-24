#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the engine's maps with the reference simulator on simulated scenes. numpy only.

    test.py [case...] [--device NAME] [--wcam PATH] [--fp16]

The reference takes the same window of the same recording through its own FFT and calibration,
then agent-loop/array/sim.py's das_dr() and functional() with exact steering on the output grid,
bin by bin. Three kernels are held against it: --exact (same grid, must agree closely), matched
grid direct, and matched grid two-stage. Under a minute on a GPU.
"""
import argparse
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ref = module("reference", HERE.parent / "agent-loop/array/sim.py")
scene = module("scene", HERE / "sim.py")
CSV = HERE.parent / "docs/array-208.csv"
FS, NFFT, WINDOW, K, NU = 240_000, 512, 9600, 20, 4
BIN = FS / NFFT

# name: sources "TYPE,az,el,dist,level,f1,f2", band in kHz, and options
CASES = {
    "one": dict(src=["noise,30,-15,inf,-30,30000,36000"], band=(31, 35)),
    "close": dict(src=["noise,10,5,inf,-30,36000,44000", "noise,15.5,5,inf,-30,36000,44000"], band=(38, 42)),
    "weak": dict(src=["noise,-15,0,inf,-26,36000,44000", "noise,12,8,inf,-46,36000,44000"], band=(38, 42)),
    "off-axis": dict(src=["noise,42,30,inf,-30,46000,54000"], band=(48, 52)),
    "near": dict(src=["noise,-20,12,0.5,-30,36000,44000"], band=(38, 42), focus=0.5),
    "64 mics": dict(src=["noise,20,-10,inf,-30,36000,44000", "noise,-25,15,inf,-36,36000,44000"],
                    band=(38, 42), mics=64),
    "errors": dict(src=["noise,30,-15,inf,-30,36000,44000"], band=(38, 42),
                   sim=["--gain-spread", "1", "--phase-spread", "0.3", "--dead", "17", "90"], cal=True),
}
# With automatic focus and every default: each source must be listed at its place and level, in
# order of level, and nothing else.
FOCUS = {
    "tone at 1.5 m beside far noise": ["noise,20,15,inf,-30,25000,45000", "tone,-35,-8,1.5,-45,70000"],
    "0.5 m beside far": ["noise,-20,10,0.5,-38,36000,44000", "noise,25,-12,inf,-32,50000,60000"],
}
# swapped channels: the self-check must name them and nothing else
SWAPS = {"swap across": [10, 150], "swap in pair": [20, 21]}


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{' '.join(map(str, cmd))}\n{r.stdout}{r.stderr}")


def read_window(path, mics):
    """First WINDOW samples of a recording, (samples, mics)."""
    raw = pathlib.Path(path).read_bytes()
    per = (723 - 13) // mics
    size = 26 + 2 * mics * per
    return np.concatenate([np.frombuffer(raw, "<i2", mics * per, i * size + 26).reshape(per, mics)
                           for i in range((WINDOW + per - 1) // per)])[:WINDOW]


def reference(path, mics, bins, grid, focus, cal, dead):
    """(levels, functional) on grid (ny, nx, 2), summed over FFT bins."""
    p = scene.positions(CSV, mics)
    x = read_window(path, mics).astype(float)
    win = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(NFFT) / NFFT)
    snaps = np.stack([x[i * (WINDOW - NFFT) // (K - 1):][:NFFT] for i in range(K)])
    spec = np.fft.rfft(snaps * win[None, :, None], axis=1) * np.sqrt(2 / (NFFT * (win ** 2).sum())) / 32768
    response = np.ones(mics, complex)
    if cal:
        t = np.loadtxt(cal, delimiter=",", comments="#")
        response = 10 ** (t[:, 2] / 20) * np.exp(1j * np.radians(t[:, 3]))
    live = np.ones(mics, bool)
    live[[c for m in dead for c in (m, m ^ 1)]] = False
    u = grid.reshape(-1, 2)
    das, fun = np.zeros(len(u)), np.zeros(len(u))
    for b in bins:
        f = b * BIN
        h = response * np.where(np.arange(mics) % 2, np.exp(2j * np.pi * f * scene.HALF_PDM), 1)
        s = (spec[:, b] / h).T[live]
        c = s @ s.conj().T / K
        g = ref.wave(p[live], u, focus or np.inf, f)
        das += ref.das_dr(c, g)
        fun += ref.functional(c, g, NU)
    return das.reshape(grid.shape[:2]), fun.reshape(grid.shape[:2])


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-20))


def peak_near(m, grid, u, radius):
    """Highest point of m within radius of direction u: (distance in deg, dB)."""
    d = np.hypot(*(grid - u).transpose(2, 0, 1))
    i = np.unravel_index(np.where(d < radius, m, -np.inf).argmax(), m.shape)
    return np.degrees(d[i]), db(m[i])


def sidelobe(m, grid, sources, radius):
    """Highest point outside all sources' main lobes, dB re the map's maximum."""
    away = np.all([np.hypot(*(grid - u).transpose(2, 0, 1)) > radius for u in sources], axis=0)
    return db(m[away].max()) - db(m.max())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--wcam", default=HERE / "build/wcam")
    ap.add_argument("--device", default="")
    ap.add_argument("--fp16", action="store_true")
    args = ap.parse_args()
    extra = (["--device", args.device] if args.device else []) + (["--fp16"] if args.fp16 else [])
    failed = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for name, case in CASES.items():
            if args.cases and name not in args.cases:
                continue
            mics, focus = case.get("mics", 208), case.get("focus", 0)
            rec, cal = tmp / "scene.wcr", tmp / "cal.csv" if case.get("cal") else None
            run(sys.executable, HERE / "sim.py", rec, "--mics", mics, "--seconds", 0.1,
                *[a for s in case["src"] for a in ("--source", s)], *case.get("sim", []),
                *(["--cal-out", cal] if cal else []))
            sources = [scene.direction(*map(float, s.split(",")[1:3])) for s in case["src"]]
            beam = np.radians(3.9 * 40 / np.mean(case["band"]))      # beam width of the full array
            results = {}
            for kernel, flags in [("exact", ["--exact"]), ("matched", ["--direct"]), ("two-stage", [])]:
                out = tmp / kernel
                run(args.wcam, "maps", rec, "--mics", mics, "--band", *case["band"], "--focus", focus,
                    "--out", out, *flags, *extra, *(["--cal", cal] if cal else []))
                info = json.loads(pathlib.Path(f"{out}.json").read_text())
                results[kernel] = (np.load(f"{out}_levels.npy"), np.load(f"{out}_functional.npy"))
            ny, nx = results["exact"][0].shape
            sx, sy = info["span"]
            grid = np.stack(np.meshgrid(np.linspace(-sx, sx, nx), np.linspace(-sy, sy, ny)), -1)
            bins = range(round(info["band"][0] / BIN), round(info["band"][1] / BIN) + 1)
            dead = [int(a) for a in case.get("sim", [])[case["sim"].index("--dead") + 1:]] \
                if "--dead" in case.get("sim", []) else []
            results = {"reference": reference(rec, mics, bins, grid, focus, cal, dead), **results}

            print(f"\n{name}: {mics} mics, {info['band'][0] / 1e3:.1f}-{info['band'][1] / 1e3:.1f} kHz,"
                  f" focus {focus or 'far'}")
            print("  map         kernel      max diff  | per source: off by deg / level dB      "
                  "| worst sidelobe dB")
            for i, kind in enumerate(["levels", "functional"]):
                truth = results["reference"][i]
                for kernel, maps in results.items():
                    m = maps[i]
                    diff = np.abs(m - truth).max() / truth.max()
                    peaks = [peak_near(m, grid, u, 0.6 * beam) for u in sources]
                    lobe = sidelobe(m, grid, sources, 1.5 * beam)
                    print(f"  {kind:11s} {kernel:11s} {diff:8.1e}  | " +
                          "  ".join(f"{d:4.2f} / {l:6.1f}" for d, l in peaks) + f"  | {lobe:6.1f}")
                    if kernel == "reference":
                        base = peaks, lobe
                        continue
                    # exact: the same arithmetic. matched and two-stage: peaks where and as high as the
                    # reference's, sidelobes not much worse. The functional map's value is not a level:
                    # the two-stage phase error at a block's rim, 0.4 dB, is raised to the nu-th there.
                    limit = (0.2 if i else 1e-2) if args.fp16 else (3e-2 if i else 2e-3)
                    bad = diff > limit if kernel == "exact" else any(
                        abs(d - d0) > 1.0 or abs(l - l0) > ((3 if kernel == "two-stage" else 1) if i else 1.0)
                        for (d, l), (d0, l0) in zip(peaks, base[0])) or \
                        lobe > max(base[1] + 3, -35 if i else -99)      # below any range shown
                    if bad:
                        failed.append(f"{name}, {kind}, {kernel}")

        for name, src in FOCUS.items():
            if args.cases and name not in args.cases:
                continue
            rec = tmp / "scene.wcr"
            run(sys.executable, HERE / "sim.py", rec, "--seconds", 0.2,
                *[a for s in src for a in ("--source", s)])
            run(args.wcam, "maps", rec, "--out", tmp / "f", *extra)
            peaks = json.loads((tmp / "f.json").read_text())["peaks"]
            truth = sorted(([*scene.direction(float(s.split(",")[1]), float(s.split(",")[2])), float(s.split(",")[4])]
                            for s in src), key=lambda t: -t[2])
            print(f"\n{name}: (az, el, dB) listed " + ", ".join(
                f"({np.degrees(np.arcsin(p['ux'])):.1f}, {np.degrees(np.arcsin(p['uy'])):.1f}, {p['level']:.1f})"
                for p in peaks))
            if len(peaks) != len(truth) or any(
                    np.hypot(p["ux"] - u, p["uy"] - v) > 0.02 or abs(p["level"] - l) > 1.5
                    for p, (u, v, l) in zip(peaks, truth)):
                failed.append(name)

        for name, channels in SWAPS.items():
            if args.cases and name not in args.cases:
                continue
            rec = tmp / "scene.wcr"
            run(sys.executable, HERE / "sim.py", rec, "--seconds", 0.2, "--swap", "%d:%d" % tuple(channels),
                "--source", "noise,35,-20,inf,-30,25000,60000")
            run(args.wcam, "maps", rec, "--band", 25, 60, "--check", "--out", tmp / "s", *extra)
            info = json.loads((tmp / "s.json").read_text())
            a = np.array(info["agreement"])
            found = np.flatnonzero(a < 0.6).tolist()
            print(f"\n{name} {channels}: self-check over {info['check_bins']} bins names {found}, agreement "
                  f"{[round(float(v), 2) for v in a[channels]]}, lowest other {np.delete(a, channels).min():.2f}")
            if found != channels:
                failed.append(name)

    print("\nFAILED: " + "; ".join(failed) if failed else "\nall within limits")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
