#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the engine's maps with the reference simulator on simulated scenes. numpy only.

    test.py [case...] [--device NAME] [--wcam PATH] [--fp16]

The reference takes the same window of the same recording through its own FFT and calibration,
then agent-loop/array/sim.py's das_dr() and functional() with exact steering on the output grid,
bin by bin. Three kernels are held against it: --exact (same grid, must agree closely), matched
grid direct, and matched grid two-stage. Cases run two at a time.
"""
import argparse
import concurrent.futures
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
# With automatic focus and every default: each source must be listed at its place and level, those in
# the map before those outside it (and marked so), in order of level, and nothing else.
# (sources, further sim.py options)
MACHINE = "noise,60,0,3,-30,25000,60000"      # loud, outside the map
LISTS = {
    "tone at 1.5 m beside far noise": (["noise,20,15,inf,-30,25000,45000", "tone,-35,-8,1.5,-45,70000"], []),
    "0.5 m beside far": (["noise,-20,10,0.5,-38,36000,44000", "noise,25,-12,inf,-32,50000,60000"], []),
    "25 dB under a strong one": (["noise,20,15,inf,-30,25000,45000", "noise,-30,-20,2,-55,30000,50000"],
                                 ["--seed", "11"]),
    "25 dB under, 8 deg away": (["noise,20,15,inf,-30,25000,45000", "noise,12,15,inf,-55,30000,50000"],
                                ["--seed", "11"]),
    "25 dB under, 7 deg away": (["noise,20,15,inf,-30,25000,45000", "noise,25,10,inf,-55,30000,50000"],
                                ["--seed", "11"]),
    "weak, near the noise": (["noise,20,15,inf,-85,30000,50000"], []),
    "silence": ([], ["--seed", "11"]),
    "diffuse sound only": ([], ["--diffuse", "-55", "--seed", "3"]),
    "outside the map": ([MACHINE], []),
    "15 dB under one outside": ([MACHINE, "noise,-10,5,2,-45,25000,60000"], []),
    "20 dB under one outside": ([MACHINE, "noise,-10,5,2,-50,25000,60000"], []),
    "25 dB under one outside": ([MACHINE, "noise,-10,5,2,-55,25000,60000"], []),
    "outside at 90 deg, near": (["noise,-90,0,0.5,-30,25000,60000", "noise,-10,5,2,-45,25000,60000"], []),
    "second tone 6 dB under": (["tone,-8,0,3,-30,40000", "tone,8,0,3,-36,40000"], []),
}
# Hard surfaces: (source, --surface options, --order). Broadband: the source and every mirror image in
# view must be listed at its place and level, the images marked as delayed copies of the source and
# nothing else left unmarked. Tone: the source alone needs to be right, and nothing may be marked.
ECHOES = {
    "corridor": ("noise,4,-5,3,-30,25000,60000", ["x=-1", "x=1", "y=-1.2"], 2),
    "floor close under": ("noise,10,0,3,-30,25000,60000", ["y=-0.3"], 1),
    "tone beside a wall": ("tone,10,-5,3,-30,40000", ["x=0.8128"], 1),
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
    n = int(live.sum())
    for b in bins:
        f = b * BIN
        h = response * np.where(np.arange(mics) % 2, np.exp(2j * np.pi * f * scene.HALF_PDM), 1)
        s = (spec[:, b] / h).T[live]
        c = s @ s.conj().T / K
        g = ref.wave(p[live], u, focus or np.inf, f)
        # c has rank K: sim.py's das() and functional() on its signal subspace give the same numbers
        # ten times faster. Their 1 / K factors become 1 / n below.
        basis = np.linalg.eigh(c)[1][:, -K:]
        small, h = basis.conj().T @ c @ basis, basis.conj().T @ g
        das += (ref.das(small, h) * K ** 2 - np.trace(c).real) / (n * (n - 1))
        fun += ref.functional(small, h, NU) * (K / n) ** (NU + 1)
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


def kernels(name, case, tmp, wcam, extra, fp16):
    """The three kernels' maps against the reference's. Returns (report, failures)."""
    text, failed = [], []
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
        run(wcam, "maps", rec, "--mics", mics, "--band", *case["band"], "--focus", focus,
            "--out", out, *flags, *extra, *(["--cal", cal] if cal else []))
        info = json.loads(pathlib.Path(f"{out}.json").read_text())
        results[kernel] = (np.load(f"{out}_levels.npy"), np.load(f"{out}_functional.npy"))
    ny, nx = results["exact"][0].shape
    sx, sy = info["span"]
    grid = np.stack(np.meshgrid(np.linspace(-sx, sx, nx), np.linspace(-sy, sy, ny)), -1)
    bins = range(round(info["band"][0] / BIN), round(info["band"][1] / BIN) + 1)
    dead = [int(a) for a in case["sim"][case["sim"].index("--dead") + 1:]] \
        if "--dead" in case.get("sim", []) else []
    results = {"reference": reference(rec, mics, bins, grid, focus, cal, dead), **results}

    text.append(f"\n{name}: {mics} mics, {info['band'][0] / 1e3:.1f}-{info['band'][1] / 1e3:.1f} kHz,"
                f" focus {focus or 'far'}")
    text.append("  map         kernel      max diff  | per source: off by deg / level dB      | worst sidelobe dB")
    for i, kind in enumerate(["levels", "functional"]):
        truth = results["reference"][i]
        for kernel, maps in results.items():
            m = maps[i]
            diff = np.abs(m - truth).max() / truth.max()
            peaks = [peak_near(m, grid, u, 0.6 * beam) for u in sources]
            lobe = sidelobe(m, grid, sources, 1.5 * beam)
            text.append(f"  {kind:11s} {kernel:11s} {diff:8.1e}  | " +
                        "  ".join(f"{d:4.2f} / {l:6.1f}" for d, l in peaks) + f"  | {lobe:6.1f}")
            if kernel == "reference":
                base = peaks, lobe
                continue
            # exact: the same arithmetic. matched and two-stage: peaks where and as high as the
            # reference's, sidelobes not much worse. The functional map's value is not a level:
            # the two-stage phase error at a block's rim, 0.4 dB, is raised to the nu-th there.
            limit = (0.2 if i else 1e-2) if fp16 else (3e-2 if i else 2e-3)
            bad = diff > limit if kernel == "exact" else any(
                abs(d - d0) > 1.0 or abs(l - l0) > ((3 if kernel == "two-stage" else 1) if i else 1.0)
                for (d, l), (d0, l0) in zip(peaks, base[0])) or \
                lobe > max(base[1] + 3, -35 if i else -99)      # below any range shown
            if bad:
                failed.append(f"{name}, {kind}, {kernel}")
    return "\n".join(text), failed


def listed(name, case, tmp, wcam, extra, fp16):
    """The engine's list of sources, all defaults, against the scene."""
    src, options = case
    rec = tmp / "scene.wcr"
    run(sys.executable, HERE / "sim.py", rec, "--seconds", 0.2, *[a for s in src for a in ("--source", s)],
        *options)
    run(wcam, "maps", rec, "--out", tmp / "f", *extra)
    peaks = json.loads((tmp / "f.json").read_text())["peaks"]
    truth = [[*scene.direction(float(s.split(",")[1]), float(s.split(",")[2])), float(s.split(",")[4])] for s in src]
    truth = sorted(([u, v, l, abs(u) > 0.732 or abs(v) > 0.616] for u, v, l in truth), key=lambda t: (t[3], -t[2]))
    text = f"\n{name}: (az, el, dB) listed " + (", ".join(
        f"({np.degrees(np.arcsin(p['ux'])):.1f}, {np.degrees(np.arcsin(p['uy'])):.1f}, {p['level']:.1f}"
        f"{', out' if p['outside'] else ''})" for p in peaks) or "none")
    bad = len(peaks) != len(truth) or any(p["echo_of"] >= 0 for p in peaks) or any(
        np.hypot(p["ux"] - u, p["uy"] - v) > 0.02 or abs(p["level"] - l) > 1.5 or p["outside"] != out
        for p, (u, v, l, out) in zip(peaks, truth))
    return text, [name] if bad else []


def echoes(name, case, tmp, wcam, extra, fp16):
    src, surfaces, order = case
    rec = tmp / "scene.wcr"
    run(sys.executable, HERE / "sim.py", rec, "--seconds", 0.2, "--source", src, "--order", order,
        *[a for s in surfaces for a in ("--surface", s)])
    run(wcam, "maps", rec, "--out", tmp / "f", *extra)
    peaks = json.loads((tmp / "f.json").read_text())["peaks"]
    az, el, dist, level = map(float, src.split(",")[1:5])
    u = scene.direction(az, el)
    truth = [(*u, level)]
    if src.startswith("noise"):
        band = np.linspace(*map(float, src.split(",")[5:7]), 100)
        for image, hit in scene.images(dist * np.array([*u, np.sqrt(1 - u @ u)]),
                                       [scene.surface(s) for s in surfaces], order):
            r = np.linalg.norm(image)
            if abs(image[0] / r) < 0.73 and abs(image[1] / r) < 0.61:        # in the map
                loss = sum(np.interp(band / 1e3, *w[2]) for w in hit) + scene.air(band) * (r - dist)
                truth.append((*image[:2] / r, level + 20 * np.log10(dist / r) +
                              10 * np.log10(np.mean(10 ** (-loss / 10)))))
    text = f"\n{name}: (az, el, dB, echo of) listed " + ", ".join(
        f"({np.degrees(np.arcsin(p['ux'])):.1f}, {np.degrees(np.arcsin(p['uy'])):.1f}, {p['level']:.1f},"
        f" {p['echo_of']})" for p in peaks)
    found = [[i for i, p in enumerate(peaks) if np.hypot(p["ux"] - u, p["uy"] - v) < 0.02
              and abs(p["level"] - l) < 1.5] for u, v, l in truth]
    if src.startswith("tone"):
        bad = found[0] != [0] or any(p["echo_of"] >= 0 for p in peaks)
    else:
        bad = not all(found) or found[0] != [0] or any(p["echo_of"] != (0 if i else -1) for i, p in enumerate(peaks))
    return text, [name] if bad else []


def comb(name, _, tmp, wcam, extra, fp16):
    """sim.py's reflections by hand: a source 2 m ahead, a wall 0.5 m behind it. A microphone then
    hears the sound twice, 2 and 3 m away, and its spectrum has the two paths' comb."""
    x = []
    for surfaces in ([], ["--surface", "z=2.5,0"]):
        run(sys.executable, HERE / "sim.py", tmp / "c.wcr", "--seconds", 0.2, "--noise", -200,
            "--source", "noise,0,0,2,-20,20000,60000", *surfaces)
        raw = (tmp / "c.wcr").read_bytes()
        per = (723 - 13) // 208
        channel = np.concatenate([np.frombuffer(raw, "<i2", 208 * per, i + 26).reshape(per, 208)[:, 0]
                                  for i in range(0, len(raw), 26 + 416 * per)])
        x.append(np.fft.rfft(channel.astype(float)))
    f = np.fft.rfftfreq(len(channel), 1 / FS)
    band = (f > 21000) & (f < 59000)
    off = np.hypot(*scene.positions(CSV, 208)[0])
    r1, r2 = np.hypot(off, 2), np.hypot(off, 3)
    expected = 1 + r1 / r2 * 10 ** (-scene.air(f) * 1 / 20) * np.exp(-2j * np.pi * f * (r2 - r1) / 343)
    ratio = x[1][band] / x[0][band]
    error = np.median(np.abs(ratio - expected[band]))
    gain = 20 * np.log10(np.abs(ratio))
    text = (f"\n{name}: paths {r1:.4f} and {r2:.4f} m, spectrum {gain.min():.1f} to {gain.max():+.1f} dB, "
            f"off the two-path formula by {error:.4f} (median)")
    return text, [name] if not error < 0.01 else []


def swapped(name, channels, tmp, wcam, extra, fp16):
    rec = tmp / "scene.wcr"
    run(sys.executable, HERE / "sim.py", rec, "--seconds", 0.2, "--swap", "%d:%d" % tuple(channels),
        "--source", "noise,35,-20,inf,-30,25000,60000")
    run(wcam, "maps", rec, "--band", 25, 60, "--check", "--out", tmp / "s", *extra)
    info = json.loads((tmp / "s.json").read_text())
    a = np.array(info["agreement"])
    found = np.flatnonzero(a < 0.6).tolist()
    text = (f"\n{name} {channels}: self-check over {info['check_bins']} bins names {found}, agreement "
            f"{[round(float(v), 2) for v in a[channels]]}, lowest other {np.delete(a, channels).min():.2f}")
    return text, [name] if found != channels else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--wcam", default=HERE / "build/wcam")
    ap.add_argument("--device", default="")
    ap.add_argument("--fp16", action="store_true")
    args = ap.parse_args()
    extra = ["--threads", "2"] + (["--device", args.device] if args.device else []) + \
        (["--fp16"] if args.fp16 else [])
    jobs = [(name, f, v) for f, cases in ((kernels, CASES), (listed, LISTS), (swapped, SWAPS), (echoes, ECHOES),
                                        (comb, {"two paths": None}))
            for name, v in cases.items() if not args.cases or name in args.cases]
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        def job(j):
            name, f, value = j
            where = pathlib.Path(tmp) / str(jobs.index(j))
            where.mkdir()
            return f(name, value, where, args.wcam, extra, args.fp16)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            for text, bad in pool.map(job, jobs):
                print(text, flush=True)
                failed += bad

    print("\nFAILED: " + "; ".join(failed) if failed else "\nall within limits")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
