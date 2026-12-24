#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What hard surfaces do to the list of sources, all engine defaults. numpy only.

    echoes.py GROUP...|NAME... [--wcam PATH] [--mics N] [--device NAME] [--weak] [--list]

Each case is a scene of sim.py with surfaces. Every listed source is matched to the true source
("S", level error against its direct sound), to a mirror image within 3 degrees ("R": a
reflection, honestly placed) or to neither ("G": ghost). --weak adds a second source 15 dB under
the first. Behind "Echoes" in README.md.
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
_spec = importlib.util.spec_from_file_location("scene", HERE / "sim.py")
sim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sim)

LEVEL, WEAK = -30, -45
NOISE, TONE = ("noise", 25000, 60000), ("tone", 40000)


def position(az, el, dist):
    u = sim.direction(az, el)
    return dist * np.array([*u, np.sqrt(1 - u @ u)])


def case(group, name, dist, surfaces=(), az=10, el=-5, kind=NOISE, order=1):
    return dict(group=group, name=name, az=az, el=el, dist=dist, surfaces=list(surfaces), kind=kind, order=order)


def cases():
    out = []
    for d in (1, 3, 10):
        out.append(case("free", f"free {d} m", d))
        x, _, z = position(10, -5, d)
        for gap in (0.05, 0.3, 2):
            out.append(case(f"behind{d}", f"{d} m, behind {gap}", d, [f"z={z + gap:.4f}"]))
            out.append(case(f"beside{d}", f"{d} m, beside {gap}", d, [f"x={x + gap:.4f}"]))
        walls = ["x=-1", "x=1", "y=-1.2,1"]
        out.append(case("corridor", f"corridor {d} m", d, walls, az=4, order=2))
    # a floor under both array and source: the image is h / (d / 2) below the source
    for d, h in ((1, 0.1), (3, 0.1), (3, 0.3), (10, 0.3), (10, 1.2)):
        out.append(case("graze", f"floor {h} under, {d} m", d, [f"y={-h}"], el=0))
    for d in (1, 3, 10):                   # a plate 20 x 20 cm on the floor, at the mirror point
        x, y, z = position(10, -5, d)
        h = 0.4
        t = h / (y + 2 * h)
        plate = f"y={-h},1,x={x * t - 0.1:.3f}:{x * t + 0.1:.3f},z={z * t - 0.1:.3f}:{z * t + 0.1:.3f}"
        out.append(case("plate", f"{d} m, plate 0.4 under", d, [plate]))
    x, _, z = position(10, -5, 3)
    for step in range(4):                  # quarter-wave steps: the phase between the two copies
        dg = step * 0.0021
        out.append(case("tone", f"tone, behind 0.3+{step}", 3, [f"z={z + 0.3 + dg:.4f}"], kind=TONE))
        out.append(case("tone", f"tone, beside 0.3+{step}", 3, [f"x={x + 0.3 + dg:.4f}"], kind=TONE))
        out.append(case("tone", f"tone, floor 0.1+{step}", 3, [f"y={-0.1 - dg * 4:.4f}"], el=0, kind=TONE))
        out.append(case("tonecorr", f"tone, corridor +{step}", 3 + 0.05 * step, ["x=-1", "x=1", "y=-1.2,1"],
                        az=4, order=2, kind=TONE))
    out.append(case("tone", "tone, free", 3, kind=TONE))
    for lo, hi in ((30000, 50000), (35000, 45000), (38000, 42000), (39500, 40500)):
        for gap in (0.3, 1):
            out.append(case("band", f"{(hi - lo) // 1000} kHz wide, beside {gap}", 3, [f"x={x + gap:.4f}"],
                            kind=("noise", lo, hi)))
    return out


def truth(c, weak):
    """[(tag, ux, uy, level of its direct sound or image in the band)], sources first."""
    surfaces = [sim.surface(t) for t in c["surfaces"]]
    f = np.linspace(c["kind"][1], c["kind"][-1], 100)
    az2 = -4 if c["group"] == "corridor" and c["dist"] > 3 else -14   # inside the walls
    sources = [(c["az"], c["el"], c["dist"], LEVEL)] + ([(az2, 6, c["dist"], WEAK)] if weak else [])
    out, images = [], []
    for i, (az, el, dist, level) in enumerate(sources):
        out.append((f"S{i}", *sim.direction(az, el), level))
        for image, hit in sim.images(position(az, el, dist), surfaces, c["order"]):
            r = np.linalg.norm(image)
            loss = sum(np.interp(f / 1e3, *w[2]) for w in hit) + sim.air(f) * (r - dist)
            images.append((f"R{i}", image[0] / r, image[1] / r,
                           level + 20 * np.log10(dist / r) + 10 * np.log10(np.mean(10 ** (-loss / 10)))))
    return out, images, sources


def angle(a, b):
    w = lambda u: np.array([u[0], u[1], np.sqrt(max(1 - u[0] ** 2 - u[1] ** 2, 0))])
    return np.degrees(np.arccos(min(w(a) @ w(b), 1)))


def run(c, tmp, args):
    direct, images, sources = truth(c, args.weak)
    rec = tmp / "scene.wcr"
    kind = c["kind"]
    cmd = [sys.executable, HERE / "sim.py", rec, "--seconds", 0.2, "--mics", args.mics, "--order", c["order"]]
    for az, el, dist, level in sources:
        cmd += ["--source", ",".join(map(str, [kind[0], az, el, dist, level, *kind[1:]]))]
    for s in c["surfaces"]:
        cmd += ["--surface", s]
    maps = [args.wcam, "maps", rec, "--mics", args.mics, "--out", tmp / "f", "--threads", 2, "--nu", args.nu] + \
        (["--device", args.device] if args.device else [])
    for command in (cmd, maps):
        r = subprocess.run([str(a) for a in command], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{c['name']}: {r.stdout}{r.stderr}")
    peaks = json.loads((tmp / "f.json").read_text())["peaks"]
    lines, found = [], set()
    for p in peaks:
        u = (p["ux"], p["uy"])
        nearest = min(direct + images, key=lambda t: angle(u, t[1:3]) + (0 if t[0][0] == "S" else 0.3))
        off = angle(u, nearest[1:3])
        src = min(direct, key=lambda t: angle(u, t[1:3]))
        if angle(u, src[1:3]) <= 3 and src[0] not in found:
            found.add(src[0])
            tag, text = src[0], f"off {angle(u, src[1:3]):4.2f} deg, level {p['level'] - src[3]:+5.1f} dB"
        elif off <= 3:
            tag, text = "R", f"off {off:4.2f} deg from an image, level {p['level'] - nearest[3]:+5.1f} dB of it"
        else:
            tag, text = "G", f"{off:4.1f} deg from anything"
        lines.append(f"  {tag:2s} ({np.degrees(np.arcsin(p['ux'])):6.1f}, {np.degrees(np.arcsin(p['uy'])):6.1f}) "
                     f"{p['level']:6.1f}  {text}  [{p['strength']:.0f}]"
                     + (f"  marked: echo of #{p['echo_of'] + 1}, +{p['extra']:.2f} m" if p["echo_of"] >= 0 else ""))
    lines += [f"  {t[0]} MISSING" for t in direct if t[0] not in found]
    near = [f"{angle(direct[0][1:3], t[1:3]):.1f}deg/{t[3] - LEVEL:+.0f}dB" for t in images if t[0] == "R0"]
    return f"{c['name']} [{args.mics}{', weak' if args.weak else ''}]  images at {' '.join(near) or '-'}\n" + \
        "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("which", nargs="*")
    ap.add_argument("--wcam", default=HERE / "build/wcam")
    ap.add_argument("--mics", type=int, default=208)
    ap.add_argument("--device", default="")
    ap.add_argument("--nu", type=float, default=4, help="exponent of the sharpened map")
    ap.add_argument("--weak", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        print("\n".join(f"{c['group']:10s} {c['name']}" for c in cases()))
        return
    chosen = [c for c in cases() if c["group"] in args.which or c["name"] in args.which]
    with tempfile.TemporaryDirectory() as tmp:
        def job(i):
            where = pathlib.Path(tmp) / str(i)
            where.mkdir()
            return run(chosen[i], where, args)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            for text in pool.map(job, range(len(chosen))):
                print(text, flush=True)


if __name__ == "__main__":
    main()
