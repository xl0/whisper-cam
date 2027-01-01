#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the engine's maps with the reference simulator on simulated scenes, and check its sound,
history, saving and times. numpy only.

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
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import wave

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
    "small board": dict(src=["noise,20,-12,inf,-30,36000,44000"], band=(38, 42), mics=32),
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
# Distance, with 0.2 rad phase errors: (source, --focus, how far off 1/distance may be in 1/m, least and
# most doubt). Every map after the first round of the sweep must list the source, and nothing else, at
# its level and with a doubt in these limits, and the truth must be within the doubt. With the focus set
# by hand nothing is to be said.
DISTANCES = {
    "half way between steps": ("noise,10,5,1.5,-35,20000,60000", "auto", 0.07, 0, 0.1),
    "distance 40 deg off": ("noise,40,0,2,-35,20000,60000", "auto", 0.07, 0, 0.1),
    "tone between two bins": ("tone,10,5,1.5,-35,40781.25", "auto", 0.07, 0, 0.1),
    "far, high": ("noise,-15,8,5,-35,80000,99000", "auto", 0.04, 0, 0.066),   # 0.066: still shown as ~5 m
    "far, low": ("noise,10,5,5,-35,8000,12000", "auto", 0.25, 0.1, 0.5),
    "far, faint": ("noise,10,5,3,-85,30000,50000", "auto", 0.2, 0.08, 0.5),
    "focus set by hand": ("noise,10,5,1.5,-35,20000,60000", "1", 10, 10, 10),
}
# The camera's own lines: (--own options, --source options, --turn). Learning must propose every line of the
# first and none of the second; then, its proposal left out, silence must list nothing.
OWN_LINES = ["tone,supply,-45,51200", "tone,supply,-50,10900", "tone,supply,-60,21800", "tone,supply,-80,43600",
             "tone,0.03:0.02:-0.1,-60,76000"]
OWN = {
    "own lines, swung": (OWN_LINES, ["tone,0,0,inf,-45,40000", "tone,0,0,inf,-50,6000", "tone,15,5,inf,-50,60000"], 30),
    "own lines, held still": (OWN_LINES, ["tone,15,0,inf,-45,40000", "tone,0,89,inf,-50,30000"], 0),
}
# Lenses: (fisheye or not, focal length in pixels, k1-k4, picture's size and centre). Dots painted at known
# directions by the formula here must come out where they belong in both views, and the marks of the sources,
# which are at two of the dots, on them.
LENSES = {
    "fisheye 180 deg": (True, 390, (-0.02, 0.003, -0.001, 0.0001), (1280, 960), (645, 470)),
    "fisheye 120 deg across": (True, 611, (0, 0, 0, 0), (1280, 720), (639.5, 359.5)),
    "pinhole": (False, 537, None, (1280, 720), (639.5, 359.5)),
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
    p = scene.positions(scene.layout(mics), mics)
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
    # beam width of the full array; the small board's 80 mm
    beam = np.radians((6 if mics == 32 else 3.9) * 40 / np.mean(case["band"]))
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


def distances(name, case, tmp, wcam, extra, fp16):
    src, focus, off, least, most = case
    rec = scene_of(tmp, "--phase-spread", 0.2, seconds=0.48, sources=[src])
    run(wcam, "maps", rec, "--focus", focus, "--count", 12, "--log", tmp / "d.log", *extra)
    az, el, dist, level = map(float, src.split(",")[1:5])
    u, w = scene.direction(az, el), 1 / dist
    found, bad = [], False
    for line in open(tmp / "d.log").read().splitlines()[4:]:      # the sweep has been round once
        peaks = [[float(v) for v in p.split(",")] for p in line.split()[3:]]
        if len(peaks) != 1 or np.hypot(peaks[0][0] - u[0], peaks[0][1] - u[1]) > 0.02:
            bad = True
            continue
        _, _, heard, z, doubt = peaks[0]
        at = 1 / z if z else 0
        found.append((at, doubt))
        bad |= abs(heard - level) > 1.5 or not least <= doubt <= most
        if focus == "auto":
            bad |= abs(at - w) > min(doubt, off)
    at, doubt = np.array(found).T if found else (np.array([np.nan]),) * 2
    text = (f"\n{name}: {len(found)} maps, 1/distance {at.min():.3f} to {at.max():.3f} for {w:.3f}, "
            f"doubt {doubt.min():.3f} to {doubt.max():.3f}")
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


def restart(name, _, tmp, wcam, extra, fp16):
    """The first two packets swapped: the engine takes the second for a restart of the array's clock, and
    the first map then begins one packet before that clock's zero."""
    rec = scene_of(tmp, "--mics", 64, seconds=0.1, sources=["noise,10,0,3,-30,25000,60000"])
    data, n = rec.read_bytes(), 26 + 11 * 2 * 64
    rec.write_bytes(data[n:2 * n] + data[:n] + data[2 * n:])
    run(wcam, "maps", "--file", rec, "--mics", 64, "--maps", 2, "--log", tmp / "t.log", *extra)
    times = [int(line.split()[1]) for line in open(tmp / "t.log")]
    want = [-11 * 400, WINDOW * 400 - 11 * 400]
    return f"\n{name}: maps at {times} ticks, expected {want}", [name] if times != want else []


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
    off = np.hypot(*scene.positions(scene.layout(208), 208)[0])
    r1, r2 = np.hypot(off, 2), np.hypot(off, 3)
    expected = 1 + r1 / r2 * 10 ** (-scene.air(f) * 1 / 20) * np.exp(-2j * np.pi * f * (r2 - r1) / 343)
    ratio = x[1][band] / x[0][band]
    error = np.median(np.abs(ratio - expected[band]))
    gain = 20 * np.log10(np.abs(ratio))
    text = (f"\n{name}: paths {r1:.4f} and {r2:.4f} m, spectrum {gain.min():.1f} to {gain.max():+.1f} dB, "
            f"off the two-path formula by {error:.4f} (median)")
    return text, [name] if not error < 0.01 else []


def own_noise(name, case, tmp, wcam, extra, fp16):
    own, outside, turn = case
    rec = scene_of(tmp, *[a for s in own for a in ("--own", s)], "--turn", turn, seconds=2, sources=outside)
    run(wcam, "maps", rec, "--learn", 2, "--out", tmp / "l", *extra)
    slices = json.loads((tmp / "l.json").read_text())["own"]
    near = lambda t, far: any(lo < float(t.split(",")[-1]) + far and hi > float(t.split(",")[-1]) - far for lo, hi in slices)
    missed, wrong = [t for t in own if not near(t, BIN / 2)], [t for t in outside if near(t, 3 * BIN)]
    # the same camera in silence, with and without its lines
    rec = scene_of(tmp, *[a for s in own for a in ("--own", s)], seconds=0.2, sources=[])
    heard = []
    (tmp / "own.slices").write_text("".join(f"{lo},{hi}\n" for lo, hi in slices))
    for left_out in ([], ["--slices", tmp / "own.slices"]):
        run(wcam, "maps", rec, "--out", tmp / "f", *left_out, *extra)
        info = json.loads((tmp / "f.json").read_text())
        heard.append([(round(float(np.degrees(np.arcsin(p["ux"]))), 1), round(p["level"])) for p in info["peaks"]])
    text = (f"\n{name}: proposed {', '.join(f'{lo / 1e3:.1f}-{hi / 1e3:.1f}' for lo, hi in slices)} kHz, "
            f"{100 * info['left_out']:.0f} % of the band; missed {missed}, wrong {wrong}; in silence lists (az, dB) "
            f"{heard[0]}, with them left out {heard[1]}")
    return text, [name] if missed or wrong or heard[1] or not heard[0] else []


def lenses(name, case, tmp, wcam, extra, fp16):
    fisheye, focal, k, (w, h), (cx, cy) = case
    (tmp / "lens").write_text(f"model {'fisheye' if fisheye else 'pinhole'}\nsize {w} {h}\nfocal {focal} {focal}\n"
                              f"centre {cx} {cy}\n" + (f"k {' '.join(map(str, k))}\n" if k else ""))

    def picture(d):                                    # direction -> pixel of the camera
        r, t = np.hypot(d[0], d[1]), np.arctan2(np.hypot(d[0], d[1]), d[2])
        out = focal * (t * (1 + sum(c * t ** (2 * i + 2) for i, c in enumerate(k))) if fisheye else r / d[2]) / max(r, 1e-9)
        return np.array([cx + out * d[0], cy - out * d[1]])

    scale = min(880 / w, 640 / h)
    views = {"wide": lambda d: np.array([440, 320]) + (picture(d) - [(w - 1) / 2, (h - 1) / 2]) * scale,
             "normal": lambda d: np.array([440 + 440 / np.tan(np.radians(47)) * d[0] / d[2],
                                           320 - 440 / np.tan(np.radians(47)) * d[1] / d[2]])}
    at = [(20, -12), (-62, 20) if focal == 390 else (-38, 10)]                    # the sources'
    dots = [np.array([*(u := scene.direction(*a)), np.sqrt(1 - u @ u)]) for a in
            at + [(0, 0), (10, 20), (30, 15), (-20, -20), (44, -10), (-5, -33), (50, 2), (65, -15), (80, 3), (0, 60), (-50, -35)]]
    image = np.full((h, w, 3), 60, np.uint8)
    y, x = np.mgrid[:h, :w]
    for d in dots:
        px, py = picture(d)
        image[np.hypot(x - px, y - py) < 7] = 255, 0, 255
    (tmp / "dots.ppm").write_bytes(b"P6\n%d %d\n255\n" % (w, h) + image.tobytes())
    rec = scene_of(tmp, seconds=0.2, sources=[f"noise,{a},{e},inf,-40,30000,60000" for a, e in at])
    text, bad = f"\n{name}:", False
    ring = {(round(12 * np.cos(a)), round(12 * np.sin(a))) for a in np.linspace(0, 2 * np.pi, 96)}
    for view, where in views.items():
        run(wcam, "view", "--file", rec, "--lens", tmp / "lens", "--picture", tmp / "dots.ppm", "--maps", 5,
            "--screenshot", tmp / "v.ppm", *(["--wide"] if view == "wide" else []), *extra)
        shot = np.frombuffer((tmp / "v.ppm").read_bytes()[-1280 * 800 * 3:], np.uint8).reshape(800, 1280, 3)[:640, :880].astype(int)
        inside = [(i, p) for i, p in enumerate(where(d) for d in dots) if 20 < p[0] < 820 and 20 < p[1] < 620 and
                  (view == "wide" or np.all((picture(dots[i]) > 10) & (picture(dots[i]) < [w - 10, h - 10])))]
        # the test needs dots in front of the pinhole, and not those the mark and its colours lie over
        off_dot, off_mark = [], []
        white = (shot > 250).all(2)
        pink = (shot[..., 0] > 250) & (shot[..., 1] < 5) & (shot[..., 2] > 250)
        for i, (px, py) in inside:
            X, Y = round(px), round(py)
            if i < 2:
                best = max(((sum(white[Y + b + q, X + a + p] for p, q in ring), -np.hypot(a, b), a, b)
                            for a in range(-7, 8) for b in range(-7, 8)))
                off_mark.append(np.hypot(X + best[2] - px, Y + best[3] - py) if best[0] > 0.9 * len(ring) else 99)
            elif (found := np.argwhere(pink[Y - 18:Y + 19, X - 18:X + 19])).size:
                off_dot.append(np.hypot(*(found.mean(0) + [Y - 18 - py, X - 18 - px])))
            else:
                off_dot.append(99)
        text += f"  {view}: {len(off_dot)} dots off by up to {max(off_dot):.1f} px, {len(off_mark)} marks by up to {max(off_mark):.1f}."
        bad |= max(off_dot) > 1.5 or max(off_mark) > 2 or len(off_dot) < 4
    return text, [name] if bad else []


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


def stream(tmp, wcam, extra, rec, play, live, command="live"):
    """The recording over loopback: `wcam live` receives what `wcam play` sends. Returns the output of both."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("", 0))
        port = s.getsockname()[1]
    receiver = subprocess.Popen([str(c) for c in (wcam, command, "--port", port, *live, *extra)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    head = receiver.stdout.readline()
    sender = subprocess.run([str(c) for c in (wcam, "play", rec, "--dest", f"127.0.0.1:{port}", *play)],
                            capture_output=True, text=True)
    out = head + receiver.communicate()[0]
    if receiver.returncode or sender.returncode:
        sys.exit(f"stream: {out}{sender.stdout}{sender.stderr}")
    return out, sender.stdout


def wav(path):
    """Samples of a 48 kHz mono 16-bit file, full scale 1."""
    with wave.open(str(path)) as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (48000, 1, 2)
        return np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32767


def spectrum(x, rate):
    """(frequencies, mean square of each bin), Hann: the bins of a tone sum to its mean square."""
    w = np.hanning(len(x))
    p = np.abs(np.fft.rfft(x * w)) ** 2 * 2 / (len(x) * (w ** 2).sum())
    return np.fft.rfftfreq(len(x), 1 / rate), p


def tone_and_rest(x, rate, f0, lo, hi):
    """Mean squares of the tone at f0 and of everything else from lo to hi."""
    f, p = spectrum(x, rate)
    at = np.abs(f - f0) < 10
    return p[at].sum(), p[(f >= lo) & (f <= hi) & ~at].sum()


def scene_of(tmp, *args, seconds=1, sources=()):
    rec = tmp / "scene.wcr"
    run(sys.executable, HERE / "sim.py", rec, "--seconds", seconds, *[a for s in sources for a in ("--source", s)],
        *args)
    return rec


def listen(tmp, wcam, rec, az, el, band, *args, gain=25, out="a.wav"):
    run(wcam, "listen", rec, "--dir", az, el, "--band", *band, "--gain", gain, "--out", tmp / out, *args)
    return wav(tmp / out)[2400:], json.loads(pathlib.Path(f"{tmp / out}.json").read_text())


def tone(name, _, tmp, wcam, extra, fp16):
    """A tone, heard: its frequency, level, and signal to noise against one microphone's in the same band."""
    text, failed = [f"\n{name}:"], []
    spread = ["--gain-spread", 1, "--phase-spread", 1, "--cal-out", tmp / "cal.csv"]     # 1 rad: 4 dB if ignored
    for f0, band, dist, mics, what in [(40000, (36, 44), "inf", 208, ""), (40000, (36, 44), "inf", 128, ""),
                                       (5000, (3, 8), "inf", 208, ""), (95000, (90, 99), "inf", 208, ""),
                                       (40000, (36, 44), 0.5, 208, ""), (40000, (36, 44), "inf", 208, "calibration"),
                                       (40000, (36, 44), "inf", 208, "dead")]:
        cal = what == "calibration"
        rec = scene_of(tmp, "--mics", mics, *(spread if cal else []),
                       *(["--dead", 17, 90, 91, 200] if what == "dead" else []),
                       sources=[f"tone,20,-10,{dist},-30,{f0}"])
        x, info = listen(tmp, wcam, rec, 20, -10, band, "--mics", mics, "--distance", 0 if dist == "inf" else dist,
                         *(["--cal", tmp / "cal.csv"] if cal else []))
        carrier = band[0] * 1000 - 300 if band[0] > 20 else 0
        f, p = spectrum(x, 48000)
        heard = f[p.argmax()]
        signal, noise = tone_and_rest(x, 48000, f0 - carrier, band[0] * 1000 - carrier, band[1] * 1000 - carrier)
        raw = pathlib.Path(rec).read_bytes()
        per = (723 - 13) // mics
        one = np.concatenate([np.frombuffer(raw, "<i2", mics * per, i + 26)[::mics]
                              for i in range(0, len(raw), 26 + 2 * mics * per)]) / 32768
        s1, n1 = tone_and_rest(one, FS, f0, band[0] * 1000, band[1] * 1000)
        gain = db(signal / noise) - db(s1 / n1)
        level = db(signal) - 25
        spec = np.array(info["spectrum"])
        peak = spec.argmax()
        text.append(f"  {f0 / 1e3:g} kHz at {dist} m, {mics} mics{', ' + what if what else ''}: heard at "
                    f"{heard:.0f} Hz, level {level:+.2f} dB re -30, SNR {db(signal / noise) - 0:.1f} dB, "
                    f"{gain:.1f} dB over one microphone (10 log N = {10 * np.log10(mics):.1f}); beam spectrum "
                    f"peak {(peak + 5) * BIN / 1e3:.1f} kHz {db(spec[max(peak - 2, 0):peak + 3].sum()):.1f} dB; "
                    f"{100 * info['load']:.0f} % of a core")
        # level re full scale squared: a sine of rms -30 dB
        if abs(heard - (f0 - carrier)) > 3 or abs(db(signal) - 25 + 30) > 0.5 or gain < 10 * np.log10(mics) - 1.5 \
                or abs((peak + 5) * BIN - f0) > BIN or abs(db(spec[max(peak - 2, 0):peak + 3].sum()) + 30) > 0.7:
            failed.append(f"{name}: {f0} Hz, {dist} m, {mics}")
    return "\n".join(text), failed


def steady(name, _, tmp, wcam, extra, fp16):
    """Automatic gain on bursts: against the same at a fixed gain, how much it varies from burst to burst."""
    rec = scene_of(tmp, seconds=3, sources=["burst,0,0,inf,-40,36000,44000"])
    fixed = listen(tmp, wcam, rec, 0, 0, (36, 44))[0]
    run(wcam, "listen", rec, "--band", 36, 44, "--out", tmp / "auto.wav")
    auto = wav(tmp / "auto.wav")[2400:]
    on = [slice(int(48000 * (0.25 * k + 0.01)), int(48000 * (0.25 * k + 0.09))) for k in range(1, 11)]
    gain = np.array([10 * np.log10(np.mean(auto[s] ** 2) / np.mean(fixed[s] ** 2)) + 25 for s in on])
    level = db(np.mean([np.mean(auto[s] ** 2) for s in on]))
    text = (f"\n{name}: gain over {len(on)} bursts {gain.min():.1f} to {gain.max():.1f} dB, the bursts at "
            f"{level:.1f} dBFS, peak {np.abs(auto).max():.2f}")
    return text, [name] if np.ptp(gain) > 3 or not -30 < level < -14 or np.abs(auto).max() > 0.99 else []


def reject(name, _, tmp, wcam, extra, fp16):
    """A second source 20 degrees from the first: how much weaker it is heard than when listened to."""
    rec = scene_of(tmp, sources=["tone,0,0,inf,-30,40000", "tone,20,0,inf,-30,41500"])
    x = listen(tmp, wcam, rec, 0, 0, (36, 44))[0]
    first, second = (tone_and_rest(x, 48000, f - 35700, 300, 8300)[0] for f in (40000, 41500))
    rec = scene_of(tmp, "--noise", -200, sources=["noise,20,0,inf,-30,36000,44000"])
    on, off = (np.mean(listen(tmp, wcam, rec, az, 0, (36, 44))[0] ** 2) for az in (20, 0))
    text = f"\n{name}: 20 deg away, a tone is {db(first / second):.1f} dB down, noise 36-44 kHz {db(on / off):.1f} dB"
    return text, [name] if db(first / second) < 15 or db(on / off) < 15 else []


def change(name, _, tmp, wcam, extra, fp16):
    """Direction, then band, changed while a tone is heard: no step larger than the tone's own."""
    rec = scene_of(tmp, "--noise", -90, seconds=1.2, sources=["tone,0,0,inf,-30,40000"])
    changes = [(0.2, 5, 0, 36, 44), (0.4, 40, 20, 36, 44), (0.6, 0, 0, 36, 44), (0.8, 0, 0, 38, 42),
               (1.0, 3, 0, 36, 44)]
    x = listen(tmp, wcam, rec, 0, 0, (36, 44), *[a for c in changes for a in ("--then", *c)])[0]
    amplitude = np.abs(x[:4800]).max()
    own = 2 * amplitude * np.sin(np.pi * 4300 / 48000)        # 4300 Hz: the highest heard here
    step = np.abs(np.diff(x)).max()
    quiet = np.sqrt(np.mean(x[int(0.45 * 48000):int(0.55 * 48000)] ** 2)) / (amplitude / np.sqrt(2))
    text = (f"\n{name}: largest step {step / own:.3f} of the tone's own; 40 deg off it is "
            f"{20 * np.log10(quiet):.1f} dB down")
    return text, [name] if step > 1.05 * own or quiet > 0.1 else []


def latency(name, _, tmp, wcam, extra, fp16):
    """Bursts over loopback: from a sample's capture to its arrival at the client of the engine. 64
    microphones, here and for the times: a quarter of the packets, which the sender can keep up with."""
    rec = scene_of(tmp, "--mics", 64, seconds=0.5, sources=["burst,0,0,inf,-30,36000,44000"])
    out, sent = stream(tmp, wcam, extra, rec, ["--seconds", 4, "--jitter", 0],
                       ["--seconds", 5, "--mics", 64, "--gain", 25, "--band", 36, 44, "--out", tmp / "l.wav",
                        "--log", tmp / "l.log"], command="listen")
    t0 = float(re.search(r"sample 0 at ([\d.]+)", sent)[1])
    x = wav(tmp / "l.wav")
    log = np.loadtxt(tmp / "l.log")                  # fetched at, first sample, count, host time of it
    env = np.sqrt(np.convolve(x ** 2, np.ones(48) / 48, "same"))
    loud = env > 0.3 * np.percentile(env, 90)
    quiet = np.concatenate([[0], np.cumsum(loud)])
    onsets = [i for i in range(4800, len(x)) if loud[i] and quiet[i] == quiet[i - 2400]]
    late, stamp = [], []
    for i in onsets:
        fetch = log[np.searchsorted(log[:, 1], i, "right") - 1]
        k = np.floor((fetch[0] - t0 - 0.001) / 0.25)
        truth = t0 + k * 0.25 + 0.001                # half way up the burst's 2 ms ramp
        late.append(fetch[0] - truth)
        stamp.append(fetch[3] + (i - fetch[1]) / 48000 - truth)
    lost = re.search(r"(\d+) samples dropped, lost (\d+)", out)
    load = re.search(r"([\d.]+) % of a core", out)[1]
    behind = float(re.search(r"behind the schedule by up to ([\d.]+)", sent)[1])
    text = (f"\n{name}: {len(late)} bursts, capture to client {1e3 * np.median(late):.1f} ms (worst "
            f"{1e3 * max(late):.1f}); the samples' host time off by {1e3 * np.median(stamp):+.1f} ms; "
            f"{load} % of a core, {lost[1]} samples dropped, {lost[2]} packets lost (64 microphones; the "
            f"sender was late by up to {behind:.1f} ms)")
    bad = len(late) < 10 or max(late) > 0.2 or abs(np.median(stamp)) > 0.003 or int(lost[1])
    return text, [name] if bad else []


def clock(name, _, tmp, wcam, extra, fp16):
    """Host time of the maps, the sender's array clock 100 ppm fast and each packet delayed at random."""
    text, failed = [f"\n{name}:"], []
    rec = scene_of(tmp, "--mics", 64, seconds=0.1, sources=["noise,10,0,3,-30,25000,60000"])
    for jitter, limit in [(0, 0.5e-3), (5, 0.5e-3)]:
        for _ in range(3):                  # a sender that stalls says nothing about the engine
            out, sent = stream(tmp, wcam, extra, rec, ["--seconds", 14, "--jitter", jitter, "--speed", 1.0001],
                               ["--seconds", 15, "--mics", 64, "--log", tmp / "t.log", "--band", 30, 40])
            behind = float(re.search(r"behind the schedule by up to ([\d.]+)", sent)[1])
            if behind < 500:
                break
        else:
            failed.append(f"{name}: jitter {jitter} ms not measured, the sender was late by {behind:.0f} ms: machine too busy")
            continue
        t0 = float(re.search(r"sample 0 at ([\d.]+)", sent)[1])
        number, ticks, host = np.loadtxt(tmp / "t.log", usecols=(0, 1, 2)).T
        at = ticks / 96e6 / 1.0001 - 5198 / 96e6        # less the array's filters (timebase.h)
        error = 1e6 * (host - t0 - at)
        early, settled = error[at < 3], error[at > 4]
        text.append(f"  jitter 0-{jitter} ms: {len(settled)} maps after 4 s: mean {settled.mean():+.0f} us, "
                    f"rms about it {settled.std():.0f} us, worst {np.abs(settled).max():.0f} us; in the first "
                    f"3 s worst {np.abs(early).max():.0f} us; the sender itself was late by up to {behind:.1f} ms")
        if not np.abs(settled).max() < 1e6 * limit:
            failed.append(f"{name}: jitter {jitter} ms")
    return "\n".join(text), failed


def freeze(name, _, tmp, wcam, extra, fp16):
    """A scene frozen, mapped in another band, against a map of the same window of the saved history."""
    rec = scene_of(tmp, seconds=0.1, sources=["noise,-20,5,inf,-30,31000,35000", "noise,15,-10,inf,-36,38000,42000"])
    out, _ = stream(tmp, wcam, extra, rec, ["--seconds", 3],
                    ["--seconds", 8, "--history", 1, "--freeze", 2, "--ago", 0.3, "--band", 38, 42, "--focus", 0,
                     "--again", 31, 35, "--out", tmp / "f", "--save", tmp / "past.wcr"])
    info = json.loads((tmp / "f.json").read_text())
    held = float(re.search(r"frozen: ([\d.]+) s", out)[1])
    raw = (tmp / "past.wcr").read_bytes()
    size = 26 + 2 * 208 * 3
    packets = [raw[i:i + size] for i in range(0, len(raw), size)]
    times = [int.from_bytes(p[12:18], "little") for p in packets]
    # the file is in the order of arrival
    window = sorted((t, p) for t, p in zip(times, packets) if info["time"] <= t < info["time"] + 400 * WINDOW)
    (tmp / "window.wcr").write_bytes(b"".join(p for _, p in window))
    run(wcam, "maps", tmp / "window.wcr", "--band", 31, 35, "--focus", 0, "--out", tmp / "w", *extra)
    diff = [np.abs(np.load(tmp / f"f_{m}.npy") - np.load(tmp / f"w_{m}.npy")).max() / np.load(tmp / f"w_{m}.npy").max()
            for m in ("levels", "functional")]
    ago = (max(times) + 1200 - info["time"]) / 96e6 - 0.04
    p = info["peaks"]
    text = (f"\n{name}: {held:.2f} s held, window {ago:.3f} s before the end; frozen map 31-35 kHz against a map "
            f"of the saved packets: levels differ by {diff[0]:.1e}, sharpened {diff[1]:.1e} of the peak; "
            f"{len(p)} source at az {np.degrees(np.arcsin(p[0]['ux'])):.1f}; "
            + out.strip().splitlines()[-1])
    bad = max(diff) > 1e-6 or not 0.99 < held < 1.1 or abs(ago - 0.3) > 0.001 or len(p) != 1 or p[0]["ux"] > -0.3 or "live again" not in out
    return text, [name] if bad else []


def pretrigger(name, _, tmp, wcam, extra, fp16):
    """A recording that starts before it is asked for."""
    rec = scene_of(tmp, seconds=0.1, sources=["noise,10,0,3,-30,25000,60000"])
    out, _ = stream(tmp, wcam, extra, rec, ["--seconds", 4],
                    ["--seconds", 5, "--history", 1, "--record", 0.5, "--before", 0.5, "--at", 2,
                     "--save", tmp / "r.wcr"])
    raw = (tmp / "r.wcr").read_bytes()
    size = 26 + 2 * 208 * 3
    seq = np.array([int.from_bytes(raw[i + 8:i + 12], "little") for i in range(0, len(raw), size)])
    # The packets come through 16 sockets, not quite in order, and the recording is cut in the order
    # of arrival: its two ends are ragged by a few ms. Inside, it must be without a hole.
    s = np.sort(seq)
    s = s[(s > s[0] + 400) & (s < s[-1] - 400)]
    missing = int((np.diff(s) - 1).sum())
    lost = int(re.search(r"lost (\d+)", out)[1])          # by the whole run: this machine's doing
    seconds = len(seq) * 3 / FS
    text = (f"\n{name}: 0.5 s before and 0.5 s after asked, {seconds:.3f} s saved, "
            f"{missing} packets missing in it ({lost} lost in the whole run)")
    return text, [name] if not 1.0 <= seconds < 1.06 or missing > lost else []


def saving(name, _, tmp, wcam, extra, fp16):
    """A save that takes long (into a pipe read late) while the stream goes on at full rate: nothing lost,
    and what was saved is whole."""
    rec, fifo, got = tmp / "scene.wcr", tmp / "fifo", []
    run(sys.executable, HERE / "sim.py", rec, "--seconds", 0.1, "--source", "noise,10,0,3,-30,25000,60000")
    os.mkfifo(fifo)

    def reader():
        with open(fifo, "rb") as f:      # opens when the save begins
            time.sleep(1.5)
            got.append(f.read())
    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    out, _ = stream(tmp, wcam, extra, rec, ["--seconds", 4], ["--seconds", 6, "--record", 1, "--save", fifo])
    thread.join(10)
    lost = int(re.search(r"lost (\d+)", out)[1])
    took = float(re.search(r"saved \d+ packets in ([\d.]+) s", out)[1])
    size = len(got[0]) if got else 0
    text = f"\n{name}: a save of {size / 1e6:.0f} MB that took {took:.2f} s, {lost} packets lost"
    return text, [name] if lost or took < 1.4 or size != 80000 * 1274 else []


def usb(name, _, tmp, wcam, extra, fp16):
    """A pretended board at USB (fakeusb.cpp, put before libusb): 24 packets dropped in it, pulled out for half a second,
    put in again; and what is said if it is absent, at a slow socket, or not ours to open."""
    rec = tmp / "scene.wcr"
    run(sys.executable, HERE / "sim.py", rec, "--mics", 32, "--seconds", 0.2, "--source", "tone,20,-12,2,-40,40000")
    fake = pathlib.Path(wcam).parent / "libfakeusb.so"

    def live(options, *args):
        env = dict(os.environ, LD_PRELOAD=str(fake), WCAM_FAKE_USB=f"{rec},{options}")
        r = subprocess.run([str(c) for c in (wcam, *args, "--mics", 32, *extra)], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr
    code, out = live("gap=0.5,unplug=1,plug=1.5", "live", "--usb", "--seconds", 3, "--out", tmp / "m")
    if code:
        return f"\n{name}: {out}", [name]
    number = lambda what: int(re.search(what + r" (\d+)", out)[1])
    got = [number(w) for w in ("packets", "lost", "rejected", "FPGA dropped", "began again")]
    p = json.load(open(str(tmp / "m.json")))["peaks"]
    az, el = np.degrees(np.arcsin([p[0]["ux"], p[0]["uy"]])) if p else (0, 0)
    wrong = {"unplug=0": "no board at USB", "slow=1": "12 Mbit/s", "refuse=1": "may not open"}
    says = [(c == 1 and text in o) for text, (c, o) in ((t, live(o, "live", "--usb", "--seconds", 1)) for o, t in wrong.items())]
    text = (f"\n{name}: {got[0]} packets in about 2.5 s, lost {got[1]} of 24 dropped, rejected {got[2]}, began again {got[4]} time;"
            f" source at {az:.1f}, {el:.1f} (true 20, -12); absent, slow, forbidden told: {says}")
    fine = got[0] > 20000 and got[1] == 24 and got[2] == 0 and got[4] == 1 and abs(az - 20) < 1 and abs(el + 12) < 1 and all(says)
    return text, [] if fine else [name]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--wcam", default=HERE / "build/wcam")
    ap.add_argument("--device", default="")
    ap.add_argument("--fp16", action="store_true")
    ap.add_argument("-j", "--jobs", type=int, default=2, help="cases at a time, two threads each; those that measure time stay alone")
    args = ap.parse_args()
    extra = ["--threads", "2"] + (["--device", args.device] if args.device else []) + \
        (["--fp16"] if args.fp16 else [])
    jobs = [(name, f, v) for f, cases in ((kernels, CASES), (listed, LISTS), (distances, DISTANCES), (swapped, SWAPS), (own_noise, OWN), (lenses, LENSES), (echoes, ECHOES),
                                        (comb, {"two paths": None}), (restart, {"restart": None}),
                                        (tone, {"tone": None}), (steady, {"gain": None}), (reject, {"reject": None}), (change, {"change": None}))
            for name, v in cases.items() if not args.cases or name in args.cases]
    # these measure time: one after another, after the rest
    timed = [(name, f, None) for name, f in (("usb", usb), ("save", saving), ("freeze", freeze), ("pretrigger", pretrigger),
                                             ("latency", latency), ("time", clock))
             if not args.cases or name in args.cases]
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        def job(j):
            name, f, value = j
            where = pathlib.Path(tmp) / name.replace(" ", "-")
            where.mkdir()
            return f(name, value, where, args.wcam, extra, args.fp16)
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            for text, bad in pool.map(job, jobs):
                print(text, flush=True)
                failed += bad
        for j in timed:
            text, bad = job(j)
            print(text, flush=True)
            failed += bad

    print("\nFAILED: " + "; ".join(failed) if failed else "\nall within limits")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
