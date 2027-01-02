"""How warm do batteries, computer and skin get? The whole camera in three dimensions, on a grid of bricks cut from the real shape (cells.py), solved with
CalculiX: conduction in all parts, still air and radiation in the gaps inside, free convection and radiation outside. An independent check of ../case_heat.

    CCX_HOST=name uv run --group docs python docs/simulations/case_heat_3d/case_heat_3d.py           everything, and the pictures
    ... case_heat_3d.py base                                                                         some of the sets in SETS, no pictures
    REV=abc123 ...                                                                                   the shape as of that revision (default: HEAD)

CCX_HOST: a machine with ccx, reached by ssh; it does all the solving, 4 GB and some minutes for each run (`here`: this one). Needs freecadcmd here. What is solved is kept in hardware/case/out/heat3d."""
import functools
import gzip
import hashlib
import os
import pathlib
import pickle
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
REPO = HERE.parents[2]
REV = subprocess.run(["git", "-C", REPO, "log", "-1", "--abbrev=7", "--format=%h", os.environ.get("REV", "HEAD"), "--", "hardware/case/sandwich.py"], capture_output=True, text=True, check=True).stdout.strip()      # where the case last changed
WORK = REPO / "hardware/case/out/heat3d"                   # not in git
FAR, THERE = os.environ["CCX_HOST"], os.environ.get("CCX_DIR", "heat")      # its folder for this, below the home folder
MANY = threading.Semaphore(int(os.environ.get("CCX_RUNS", 12)))                 # at once, each on one thread

# ---- what things are made of: W/mK along the camera's front, W/mK through the depth. By the beginning of the part's name
ALU = 170.                                                 # 6082-T6
KINDS = {"core": (ALU, ALU), "grip iron": (ALU, ALU), "front piece": (.2, .2), "front frame": (.2, .2), "plate": (16, 16),       # plastic (nylon); stainless steel
         "array board": (20, .35), "FPGA": (5, 5), "spacers": (110, 110), "foam": (.04, .04),            # four layers of copper in 1.0 mm; brass
         "carrier board": (16, .35), "module board": (30, .4), "chip": (50, 50), "heat pad": (3, 3), "carrier parts": (.5, .5), "camera": (1, 1),
         "screen electronics": (3, .5), "screen": (5, .4), "key board": (10, .3),
         "battery contacts": (.3, .3), "battery": (.6, .6),                                              # two round cells in a plastic box; along them, x: 10
         "well seal": (.1, .1), "": (.2, .2)}                                                          # all other parts: plastic and rubber
SHEET = 135.                                               # the front of shield: 5754
def metal(names):
    """The parts of aluminium: 0.9 of a black body's radiation anodised, 0.1 bare. Shield's sheet lies on a frame of it, which was plastic while it had grip irons."""
    sheet = "front frame" in names
    return {n for n in names if n.startswith(("core", "grip iron")) or sheet and n == "front piece" or n == "front frame" and "grip iron left" not in names}


SIGMA = 5.67e-14                                           # W/mm2K4
HIGH = 164.                                                # mm, the camera

# ---- watts. `typical` and the others say how much of each source; each has a place
PLACES = {"computer": ("chip",), "screen": ("screen electronics",), "carrier": ("carrier board",), "microphone board": ("array board",), "FPGA": ("FPGA",),
          "batteries": ("battery left", "battery right"), "camera": ("camera",)}
TYPICAL = {"computer": 5., "screen": 4., "carrier": 1.5, "microphone board": 1.4, "FPGA": 1., "batteries": .3, "camera": 0.}


def air(t):
    """Conductivity W/mmK, kinematic viscosity and thermal diffusivity mm2/s of air at t C."""
    r = (t + 273.15) / 300
    return .0263e-3 * r ** .8, 15.9 * r ** 1.75, 22.5 * r ** 1.75


def convection(rise, out, way):
    """W/mm2K to still air. way: 0 upright face (Churchill and Chu), 1 facing up, -1 facing down (McAdams; length = area / edge of the top, 17 mm)."""
    rise = np.maximum(rise, .5)
    k, nu, a = air(out + rise / 2)
    ra = lambda l: 9810 * rise / (out + 273.15 + rise / 2) * l ** 3 / (nu * a)
    upright = (.68 + .67 * ra(HIGH) ** .25 / (1 + (.492 / (nu / a)) ** (9 / 16)) ** (4 / 9)) * k / HIGH
    flat = ra(17.) ** .25 * k / 17
    return np.where(way == 0, upright, np.where(way > 0, .54, .27) * flat)


def radiation(rise, out, eps):
    a, b = out + 273.15, out + 273.15 + rise
    return eps * SIGMA * (a * a + b * b) * (a + b)


def gap(d, warm, drop=10.):
    """How many times more than by conduction moves through an upright gap of d mm by the air's own flow (ElSherbiny, Raithby and Hollands 1982)."""
    _, nu, a = air(warm)
    ra = 9810 * drop / (warm + 273.15) * d ** 3 / (nu * a)
    return np.maximum.reduce([np.ones_like(d), .0605 * ra ** (1 / 3), (1 + (.104 * ra ** .293 / (1 + (6310 / np.maximum(ra, 1e-9)) ** 1.36)) ** 3) ** (1 / 3),
                              .242 * (ra * d / HIGH) ** .272])


def tree(rev):
    """The case's files as of that revision, and both models built from them."""
    d = WORK / rev
    if not d.exists():
        d.mkdir(parents=True)
        tar = subprocess.run(["git", "-C", REPO, "archive", rev, "hardware/case", "docs/array-208.csv"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "x", "-C", d], input=tar, check=True)
    return d


LOCK = threading.Lock()                                    # one FreeCAD at a time
PLAIN = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}      # FreeCAD brings its own numpy


@functools.lru_cache(8)
def grid(style, size, rev=REV, tilt=None):
    with LOCK:
        d = tree(rev) / "hardware/case"
        out = WORK / ((f"check-{tilt}" if tilt is not None else f"{rev}-{style}") + f"-{size}-{hashlib.sha1((HERE / 'cells.py').read_bytes()).hexdigest()[:6]}.npz")
        if not out.exists():
            model = d / f"out/sandwich-{style}.FCStd"
            (d / "out").mkdir(exist_ok=True)
            quiet = dict(cwd=d, check=True, stdout=open(WORK / "freecad.log", "a"), stderr=subprocess.STDOUT)
            if tilt is None and not model.exists():
                subprocess.run(["freecadcmd", "sandwich.py"], env=PLAIN | dict(STYLE=style), **quiet)
            subprocess.run(["freecadcmd", HERE / "cells.py"], env=PLAIN | dict(MODEL=str(model), GRID=str(out), SIZE=str(size)) | ({} if tilt is None else dict(TILT=str(tilt))), **quiet)
        return Grid(out)


class Grid:
    """Bricks, nodes and outer faces; the text of the mesh lies on the other machine."""
    def __init__(self, path):
        f = np.load(path)
        self.x, self.y, self.z, self.names = f["x"], f["y"], f["z"], [str(n) for n in f["names"]]
        self.step = [np.diff(v) for v in (self.y, self.z, self.x)]
        keep = ~f["outside"]
        self.keep, shape = keep, keep.shape
        self.part = f["part"][:, keep].astype(np.float32) / 255
        self.part /= np.maximum(self.part.sum(0), 1)
        self.cell = np.argwhere(keep)
        k, j, i = self.cell.T
        ny, nz, nx = (n + 1 for n in shape)
        at = lambda a, b, c: (k + a) * nz * nx + (j + b) * nx + i + c
        corners = np.stack([at(*c) for c in ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))], 1)      # x, y, z right-handed
        used, back = np.unique(corners, return_inverse=True)
        self.brick = back.reshape(corners.shape)
        self.node = np.stack([self.x[used % nx], self.y[used // (nz * nx)], self.z[used // nx % nz]], 1)
        dy, dz, dx = (s[c] for s, c in zip(self.step, (k, j, i)))
        self.volume, self.middle = dx * dy * dz, self.node[self.brick].mean(1)
        # outer faces: ccx's number, its corners, towards which brick
        wide = np.pad(keep, 1)
        normal, last = f["normal"], [n - 1 for n in shape]
        face = []
        for number, nodes, (a, b, c), size, axis in ((1, (0, 1, 2, 3), (0, -1, 0), dx * dy, 2), (2, (4, 5, 6, 7), (0, 1, 0), dx * dy, 2), (3, (0, 4, 5, 1), (-1, 0, 0), dx * dz, 1),
                                                     (4, (1, 5, 6, 2), (0, 0, 1), dy * dz, 0), (5, (2, 6, 7, 3), (1, 0, 0), dx * dz, 1), (6, (3, 7, 4, 0), (0, 0, -1), dy * dz, 0)):
            e = np.flatnonzero(~wide[k + 1 + a, j + 1 + b, i + 1 + c])
            n = normal[:, np.clip(k[e] + a, 0, last[0]), np.clip(j[e] + b, 0, last[1]), np.clip(i[e] + c, 0, last[2])]      # in the brick of air before it
            face.append((e, np.full(len(e), number), self.brick[e][:, nodes], size[e], 1 / np.maximum(abs(n).sum(0), 1), n))
        self.face_of, self.face_no, self.face_nodes, self.area0, self.lean, self.normal = (np.concatenate(v) for v in zip(*[f[:5] + (f[5].T,) for f in face]))
        self.area = self.area0 * self.lean                 # as the face really lies, not as the steps do
        self.way = np.where(abs(self.normal[:, 2]) > .7, np.sign(self.normal[:, 2]), 0).astype(int)
        self.main = np.where(self.part.sum(0) > .5, self.part.argmax(0), -1)      # -1: air
        if "carrier board" in self.names:
            assert not (self.main[self.face_of] == self.names.index("carrier board")).any(), "the outer air gets inside: a hole in the case wider than 7 mm"
        self._gaps()
        self.key = hashlib.sha1(path.read_bytes()).hexdigest()[:12]
        rows = ["*NODE, NSET=ALL"] + [f"{n + 1},{a:.4f},{b:.4f},{c:.4f}" for n, (a, b, c) in enumerate(self.node.tolist())]
        rows += ["*ELEMENT, TYPE=DC3D8, ELSET=CAMERA"] + [f"{n + 1}," + ",".join(map(str, b)) for n, b in enumerate((self.brick + 1).tolist())]
        far(f"mkdir -p {THERE} && t=$(mktemp {THERE}/mesh.XXXXXX) && gunzip > $t && mv $t {THERE}/{self.key}.mesh", "\n".join(rows) + "\n")

    def _gaps(self):
        """For each brick of air the width of its gap, the smallest of three directions, and the parts on its two sides there."""
        full = np.full(self.keep.shape, -2)
        full[self.keep] = self.main
        best, ends = np.full(full.shape, 1e9), np.full((2, *full.shape), -2)
        for axis in range(3):
            f, d = np.moveaxis(full, axis, 0), self.step[axis]
            sums, side = np.zeros((2, *f.shape)), np.full((2, *f.shape), -2)
            for s, order in enumerate((range(len(d)), range(len(d) - 1, -1, -1))):
                run, last = np.zeros(f.shape[1:]), np.full(f.shape[1:], -2)
                for n in order:
                    void = f[n] == -1
                    run = np.where(void, run + d[n], 0)
                    last = np.where(void, last, f[n])
                    sums[s, n], side[s, n] = run, last
            wide = np.moveaxis(sums.sum(0) - d[:, None, None], 0, axis)
            side = np.moveaxis(side, 1, axis + 1)
            less = wide < best
            best = np.where(less, wide, best)
            ends = np.where(less, side, ends)
        self.wide, self.ends = best[self.keep], ends[:, self.keep]

    def of(self, *names):
        """Bricks that are mostly of these parts."""
        return np.isin(self.main, [i for i, n in enumerate(self.names) if n.startswith(names) and (n != "screen electronics" or "screen" not in names)])


def far(command, text, back=False):
    """Runs a command on the other machine, or here; text goes in and comes back packed."""
    call = ["ssh", "-a", FAR, command] if FAR != "here" else ["sh", "-c", f"cd {WORK} && {command}"]
    got = subprocess.run(call, input=gzip.compress(text.encode(), 1), capture_output=True)
    assert got.returncode == 0, got.stderr.decode()[-1500:]
    return gzip.decompress(got.stdout).decode() if back else None


def conductivity(g, v):
    """W/mmK of each brick in x, y, z, and the emissivity of each part."""
    names, times = g.names, v.get("k", {})
    alu = metal(names) | ({"door left", "door right"} if v.get("door") else set())
    eps = np.array([v.get("metal", .9) if n in alu else .9 for n in names] + [.9, .9])      # last: air, outside
    k = np.zeros((len(names), 3))
    for i, n in enumerate(names):
        kind = next(c for c in KINDS if n.startswith(c))
        flat, through = KINDS[kind] if n not in alu else (SHEET, SHEET) if n == "front piece" else (ALU, ALU)
        if n.startswith("well") and v.get("well") == "aluminium":
            flat = through = ALU
        k[i] = np.array([10 if kind == "battery" else flat, through, flat]) * times.get(n, times.get(kind, 1))
    part = np.where(g.part < .15, 0, np.where(g.part > .85, 1, g.part))      # edges that miss a line of the grid by a hair
    if v.get("sharp"):                                     # a check: no mixed bricks, each is what fills more than half of it
        part = (np.arange(len(names))[:, None] == g.main).astype(np.float32)
    solid = part.T @ k
    warm = v.get("air", 25) + 15
    a, b = eps[g.ends]
    still = air(warm)[0] * 1000 * gap(np.clip(g.wide, .1, 100), warm) + 4000 * SIGMA * (warm + 273.15) ** 3 / (1 / a + 1 / b - 1) * g.wide
    still = np.where(g.wide > 1e8, .03, still) * v.get("inside", 1)
    if v.get("well"):                                      # the gap between well and core filled
        well, core = (np.array([n.startswith(w) for n in names] + [False, False]) for w in (("well left", "well right"), "core"))
        between = (well[g.ends[0]] & core[g.ends[1]]) | (core[g.ends[0]] & well[g.ends[1]])
        still = np.where(between & (g.wide < 2.5), ALU if v["well"] == "aluminium" else .2, still)
    return (solid + np.maximum(1 - part.sum(0), 0)[:, None] * np.where(g.main == -1, still, .03)[:, None]) / 1000, eps


def run(g, k, heat, film, out):
    """Temperature of the nodes, C. k: W/mmK [brick, 3]; heat: W/mm3 of each brick; film: W/mm2K of each outer face; out: the air, C."""
    code = np.round(np.log(k) / .02).astype(int)           # materials in steps of 2 %
    kinds, which = np.unique(code, axis=0, return_inverse=True)
    which = which.ravel()
    order = np.argsort(which, kind="stable")
    rows = [f"*INCLUDE, INPUT=../{g.key}.mesh"]
    for m, bricks in enumerate(np.split(order + 1, np.cumsum(np.bincount(which))[:-1])):
        b = bricks.tolist()
        rows += [f"*ELSET, ELSET=E{m}"] + [",".join(map(str, b[i:i + 12])) for i in range(0, len(b), 12)]
        rows += [f"*MATERIAL, NAME=M{m}", "*CONDUCTIVITY, TYPE=ORTHO", ",".join(f"{c:.5g}" for c in np.exp(kinds[m] * .02)), f"*SOLID SECTION, ELSET=E{m}, MATERIAL=M{m}"]
    rows += ["*INITIAL CONDITIONS, TYPE=TEMPERATURE", f"ALL,{out + 10}", "*STEP", "*HEAT TRANSFER, STEADY STATE, SOLVER=ITERATIVE CHOLESKY", "1.,1."]      # seven times as quick as the direct solver, same result
    rows += ["*DFLUX"] + [f"{e + 1},BF,{heat[e]:.6g}" for e in np.flatnonzero(heat)]
    rows += ["*FILM"] + [f"{e},F{n},{out},{h:.6g}" for e, n, h in zip((g.face_of + 1).tolist(), g.face_no.tolist(), film.tolist())]
    rows += ["*NODE PRINT, NSET=ALL", "NT", "*END STEP"]
    with MANY:
        text = far(f"cd {THERE} && d=$(mktemp -d run.XXXXXX) && cd $d && gunzip > c.inp && OMP_NUM_THREADS=1 ccx c > log 2>&1; grep -q time c.dat || {{ tail -20 log >&2; exit 1; }}; gzip -1 < c.dat; cd .. && rm -r $d", "\n".join(rows) + "\n", back=True)
    t = np.fromstring(text[text.index("time") :].split("\n", 1)[1], sep=" ").reshape(-1, 2)
    assert len(t) == len(g.node)
    got, given = (film * g.area0 * (t[:, 1][g.face_nodes].mean(1) - out)).sum(), (heat * g.volume).sum()
    assert abs(got / given - 1) < .01, f"heat in {given:.3f} W, out {got:.3f} W"
    return t[:, 1], got / given


def sources(g, watts):
    """W/mm3 of each brick."""
    q = np.zeros(len(g.brick))
    for what, w in watts.items():
        at = g.of(*PLACES[what])
        assert at.any(), what
        q[at] += w / g.volume[at].sum()
    return q


TOUCH = ("front piece", "core", "back piece", "screen", "guards", "door", "keys", "grip")      # what a hand finds outside


def of(v):
    return grid(v.get("style", "shield"), v.get("size", 2.5), v.get("rev", REV))


def solve(v):
    """One state of the camera: dict(rev, style, size, air, watts, metal, flow, rays, inside, well, door, k), all may be left out; SETS has examples.
    Solved again until the film outside fits the temperatures."""
    g = of(v)
    text = repr(sorted(v.items(), key=str)) + g.key + SOURCE
    kept = WORK / f"result-{hashlib.sha1(text.encode()).hexdigest()[:14]}.pickle"
    if kept.exists():
        return pickle.loads(kept.read_bytes())
    k, eps = conductivity(g, v)
    out, heat = v.get("air", 25.), sources(g, TYPICAL | v.get("watts", {}))
    skin = eps[g.main[g.face_of]]
    rise, was = np.full(len(g.face_of), 12.), None
    for turn in range(8):
        flow, rays = (convection(rise, out, g.way) * v.get("flow", 1), radiation(rise, out, skin) * v.get("rays", 1))
        film = (flow + rays) * g.lean
        t, balance = run(g, k, heat, film, out)
        rise = t[g.face_nodes].mean(1) - out
        if was is not None and abs(t - was).max() < .1:
            break
        was = t
    r = dict(t=(t - out).astype(np.float32), balance=balance, turns=turn + 1, film=film.astype(np.float32), **read(g, t - out))
    leaves = film * g.area0 * rise
    r["leaves"] = {n: float(leaves[g.main[g.face_of] == i].sum()) for i, n in enumerate(g.names)}
    r["leaves"]["air before it"] = float(leaves[g.main[g.face_of] == -1].sum())
    r["rays"] = float((rays / (flow + rays) * leaves).sum() / leaves.sum())
    r["film"], r["h"] = film.astype(np.float32), float((film * g.area0).sum() / g.area.sum() * 1e6)
    kept.write_bytes(pickle.dumps(r))
    return r


def read(g, rise):
    """The numbers that count, K over the air."""
    b = rise[g.brick].mean(1)
    mean = lambda *n: float(np.average(b[g.of(*n)], weights=g.volume[g.of(*n)]))
    out = dict(battery=max(mean("battery left"), mean("battery right")), battery_most=float(b[g.of("battery left", "battery right")].max()),
               chip=float(b[g.of("chip")].max()), core=mean("core"), board=mean("array board"), fpga=mean("FPGA"), carrier=mean("carrier board"), screen=mean("screen"), electronics=mean("screen electronics"))
    f, of = rise[g.face_nodes].mean(1), g.main[g.face_of]
    for n in TOUCH:
        pick = np.flatnonzero(np.isin(of, [i for i, m in enumerate(g.names) if m.startswith(n) and m != "screen electronics"]))
        if len(pick):
            top = pick[np.argmax(f[pick])]
            out["touch " + n] = float(f[top]), *np.round(g.node[g.face_nodes[top]].mean(0), 0).tolist()
    return out


def each(v):
    """K per watt of each source: batteries, chip and the rest, with the film as it is in that state."""
    g, r = of(v), solve(v)
    k = conductivity(g, v)[0]
    kept = WORK / f"each-{hashlib.sha1((repr(sorted(v.items(), key=str)) + g.key + SOURCE).encode()).hexdigest()[:14]}.pickle"
    if not kept.exists():
        with ThreadPoolExecutor() as pool:
            rows = pool.map(lambda s: read(g, run(g, k, sources(g, {s: 1.}), r["film"].astype(float), 0.)[0]), PLACES)
            kept.write_bytes(pickle.dumps(dict(zip(PLACES, rows))))
    return pickle.loads(kept.read_bytes())


TEXT = pathlib.Path(__file__).read_text()                  # what a kept result depends on: materials, laws, sources; not how the files are sent
SOURCE = "".join("".join(TEXT.split(f"{a}")[1].split(f"\n{b}")[0].split()) for a, b in (("# ---- what things", "def tree("), ("def conductivity(", "def run("), ("def sources(", "def each(")))


def check():
    """Against formulas: a strip of aluminium leaning across the bricks, warmed at one end, in air; and the film against two rules of thumb."""
    for tilt, size in ((0., 2.5), (11.6, 2.5), (49., .75)):      # as the front of shield leans at the sides and above, with bricks as there
        g = grid("", size, tilt=tilt)
        a = np.radians(tilt)
        along = g.middle[:, 0] * np.cos(a) + g.middle[:, 1] * np.sin(a)
        end = along < 3
        k = np.repeat(np.maximum(g.part.sum(0), .01)[:, None] * ALU / 1000, 3, 1)
        t, balance = run(g, k, end * 1. / g.volume[end].sum(), 10e-6 * g.lean, 0.)
        m = (10e-6 * 82 / (ALU / 1000 * 40)) ** .5
        long = 120 + 40 / 82
        should = np.cosh(m * (long - along)) / np.sinh(m * long) / (10e-6 * 82 * ALU / 1000 * 40) ** .5
        got = t[g.brick].mean(1)
        tip, mid = along > 117, abs(along - 60) < 2
        print(f"check, strip at {tilt:4.1f} degrees: area {g.area.sum() / (2 * (120 * 40 + 120 + 40)):.3f} of the true one; " +
              "; ".join(f"{n} {got[w].mean():.2f} K, formula {should[w].mean():.2f}" for n, w in (("warm end", end), ("middle", mid), ("tip", tip))) + f"; heat out / in {balance:.5f}", flush=True)
    print(f"check, upright face 15 K over air of 25 C: {convection(15., 25., 0) * 1e6:.2f} W/m2K by flow (rule of thumb 1.42 (dT / L)^1/4: {1.42 * (15 / .164) ** .25:.2f}) and {radiation(15., 25., .9) * 1e6:.2f} by radiation; facing up {convection(15., 25., 1) * 1e6:.1f}, down {convection(15., 25., -1) * 1e6:.1f}")
    print("check, gap upright, times still air, 5 to 25 mm:", np.round(gap(np.array([5., 10, 15, 20, 25]), 40), 2))


def pictures(every, simple):
    """highlight.png: this calculation beside the simple sum. temperatures.png: skin and cuts at 5 W. simple: {(what, watts): K} of ../case_heat."""
    import style
    from matplotlib.collections import LineCollection
    plt = style.plt
    five, twelve = every["5 W"], every["12 W"]
    fig, ax = style.figure(f"Batteries {five['battery']:.0f} K above the air at 5 W, {twelve['battery']:.0f} at 12 W: the simple sum holds within {max(abs(r['battery'] - simple['battery', w]) for r, w in ((five, 5), (twelve, 12))):.0f} K",
                           "Warmer than the air outside, K; air 25 °C, computer at 5 and at 12 W. The simple sum has the core's lower corners open and doesn't give the skin", height=5.2, key=[(style.BLUE, "3D calculation"), (style.FAINT, "simple sum (case_heat)")])
    bars = [("batteries\n5 W", "battery", five, 5), ("batteries\n12 W", "battery", twelve, 12), ("computer's chip\n5 W", "chip", five, 5), ("computer's chip\n12 W", "chip", twelve, 12), ("warmest place\noutside, 5 W", "touch", five, 5), ("warmest place\noutside, 12 W", "touch", twelve, 12)]
    for n, (_, what, r, w) in enumerate(bars):
        v = touch(r)[0] if what == "touch" else r[what]
        for at, value, colour in ((n - .2, v, style.BLUE), (n + .2, simple.get((what, w)), style.FAINT)):
            if value:
                ax.bar(at, value, .36, color=colour)
                ax.text(at, value + .6, f"{value:.0f}", ha="center")
    ax.set(xticks=range(len(bars)), xticklabels=[b[0] for b in bars], ylabel="K above the air")
    ax.grid(axis="x", visible=False)
    fig.savefig(HERE / "highlight.png", dpi=180)

    g, r = of({}), five
    warm = np.full(g.keep.shape, np.nan)
    warm[g.keep] = r["t"][g.brick].mean(1)
    full = np.full(g.keep.shape, -2)
    full[g.keep] = g.main
    top = np.nanmax(warm[g.keep & (full >= 0)])
    shades = dict(cmap="YlOrRd", vmin=0, vmax=np.ceil(touch(r)[0] * 1.35))
    fig = plt.figure(figsize=(style.WIDTH, 10.4))
    fig.text(.016, .99, f"The case is warm all over, some {r['core']:.0f} K above the air; only the chips and the\nscreen's electronics stand out", fontsize=16.5, weight="bold", va="top", linespacing=1.15)
    fig.text(.016, .934, "Computer at 5 W. Colour: K above the air outside. Lines: edges of the parts. Cuts: depth stretched 1.5 times", fontsize=12, color=style.SOFT, va="top")

    def draw(ax, across, up, field, parts, title):
        im = ax.pcolormesh(across, up, field, **shades, rasterized=True)
        a = [[(across[i], up[j]), (across[i + 1], up[j])] for j, i in np.argwhere(parts[1:] != parts[:-1]) + [1, 0]]
        b = [[(across[i], up[j]), (across[i], up[j + 1])] for j, i in np.argwhere(parts[:, 1:] != parts[:, :-1]) + [0, 1]]
        ax.add_collection(LineCollection(a + b, colors=style.INK, lw=.45, alpha=.55))
        ax.set_title(title, fontsize=12.5); ax.grid(False); ax.set(xticks=[], yticks=[])
        for side in ax.spines.values():
            side.set_visible(False)
        return im

    def note(ax, text, at, to):
        ax.annotate(text, at, xytext=to, fontsize=11, ha="center", va="center", arrowprops=dict(arrowstyle="-", color=style.INK, lw=1), bbox=dict(fc="white", ec="none", alpha=.85, pad=1.5), zorder=9)

    def skin(front):                                       # the first brick met from there
        k = np.argmax(g.keep if front else g.keep[::-1], 0)
        k = k if front else g.keep.shape[0] - 1 - k
        j, i = np.indices(k.shape)
        seen = full[k, j, i]
        seen = np.where(np.isin(seen, [i for i, n in enumerate(g.names) if n.startswith(TOUCH)]), seen, g.names.index("front piece") if front else -1)      # not every sound hole
        return np.where(g.keep.any(0), warm[k, j, i], np.nan), np.where(g.keep.any(0), seen, -2)
    low, high = g.x[0], g.x[-1]
    for n, front in enumerate((True, False)):
        ax = fig.add_axes([.02 + .49 * n, .582, .47, .29])
        sign = 1 if front else -1
        f, p = skin(front)
        im = draw(ax, sign * g.x, g.z, f, p, "Skin, seen from the front" if front else "Skin, seen from behind: screen and keys")
        ax.set(aspect="equal", xlim=(low, high))
    which = lambda v, at: int(np.clip(np.searchsorted(v, at) - 1, 0, len(v) - 2))
    chip, cell = (g.middle[g.of(n)].mean(0) for n in ("chip", "battery left"))
    mean = lambda n: float(np.average(r["t"][g.brick].mean(1)[g.of(n)], weights=g.volume[g.of(n)]))
    for bottom, z, name in ((.325, chip[2], "Cut at the height of the computer's chip, seen from above, the front below"), (.07, cell[2], "The same through the batteries")):
        ax = fig.add_axes([.02, bottom, .96, .225])
        j = which(g.z, z)
        draw(ax, g.x, g.y, warm[:, j], full[:, j], name)
        ax.set(aspect=1.5, xlim=(low, high), ylim=(g.y[0] - 1, g.y[-1] + 1))
        if z == chip[2]:
            note(ax, f"chip +{r['chip']:.0f}", chip[:2], (chip[0] - 50, 13))
            note(ax, f"core +{r['core']:.0f}", (72, g.y[0] + 13), (98, 22))
            note(ax, f"screen +{r['screen']:.0f}", (74, mean_y(g, "screen")), (80, 30))
            note(ax, f"carrier board +{r['carrier']:.0f}", (-78, mean_y(g, "carrier board")), (-97, 27))
            ax.text(-20, mean_y(g, "screen electronics"), f"screen's electronics +{r['electronics']:.0f}", ha="center", va="center", fontsize=11, color="white")
        else:
            for s in ("left", "right"):
                c = g.middle[g.of(f"battery {s}")].mean(0)
                ax.text(c[0], c[1], f"battery +{mean('battery ' + s):.0f}", ha="center", va="center", fontsize=12)
            f = g.middle[g.of("FPGA")].mean(0)
            note(ax, f"FPGA +{r['fpga']:.0f}", f[:2], (f[0] - 45, 5))
    fig.colorbar(im, cax=fig.add_axes([.3, .045, .4, .014]), orientation="horizontal", extend="max")
    fig.savefig(HERE / "temperatures.png", dpi=180)


def mean_y(g, name):
    return g.middle[g.of(name)].mean(0)[1]


def touch(r):
    """The warmest place outside: K, which part, where."""
    return max((r[w][0], w[6:], r[w][1:]) for w in r if w.startswith("touch "))


def tell(name, r):
    hot = touch(r)
    print(f"{name:44} battery {r['battery']:5.1f} (most {r['battery_most']:5.1f})  chip {r['chip']:5.1f}  core {r['core']:5.1f}  board {r['board']:5.1f}  fpga {r['fpga']:5.1f}  carrier {r['carrier']:5.1f}  screen {r['screen']:5.1f}  "
          f"touch {hot[0]:.1f} {hot[1]} {hot[2]};  h {r['h']:.1f}, by rays {r['rays']:.0%}, {r['turns']} turns, {r['balance']:.4f}", flush=True)


FULL, OPEN, BEVEL = dict(watts=dict(computer=12.)), dict(rev="b4d736c"), dict(style="bevel")      # OPEN: the shape before: corners of the core cut away round the batteries
GUESSES = {"Air and radiation outside": ("flow", "rays"), "Air and radiation in the gaps inside": ("inside",), "Conductivity of aluminium": ("core", "grip iron", "front piece", "front frame"), "Plastic, rubber, foam": ("", "foam"),
           "Microphone board's copper, spacers": ("array board", "spacers"), "Screen and its electronics": ("screen", "screen electronics"), "Carrier's and module's copper": ("carrier board", "module board"),
           "Heat pad": ("heat pad",), "Inside of the batteries": ("battery",)}
SETS = {"base": {"5 W": {}, "12 W": FULL, "5 W, air 45 C": dict(air=45.), "12 W, air 45 C": FULL | dict(air=45.)},
        "before": {"corners open, 5 W": OPEN, "corners open, 12 W": OPEN | FULL},
        "mesh": {"coarser bricks, 4 mm": dict(size=4.), "finer bricks, 1.7 mm": dict(size=1.7), "no bricks of two materials": dict(size=1.7, sharp=True)},
        "well": {"well touches, 5 W": dict(well="plastic"), "well touches, 12 W": dict(well="plastic") | FULL, "well of aluminium, 5 W": dict(well="aluminium"), "well of aluminium, 12 W": dict(well="aluminium") | FULL,
                 "door of aluminium, 5 W": dict(door=True), "door of aluminium, 12 W": dict(door=True) | FULL},
        "style": {"bevel, 5 W": BEVEL, "bevel, 12 W": BEVEL | FULL, "bare metal, 5 W": dict(metal=.1), "bare metal, 12 W": dict(metal=.1) | FULL, "bevel, bare metal, 5 W": BEVEL | dict(metal=.1), "bevel, bare metal, 12 W": BEVEL | dict(metal=.1) | FULL},
        "guess": {f"{what} x {m}": dict(size=4.) | ({n: m for n in parts} if set(parts) <= {"flow", "rays", "inside"} else dict(k={n: m for n in parts})) for what, parts in GUESSES.items() for m in (.7, 1.3)}}


def rough():
    """The simple sum's answers, K: well with air round it, corners open."""
    sys.path.insert(0, str(HERE.parent / "case_heat"))
    import battery
    return {(what, w): float(v) for w in (5, 12) for what, v in zip(("battery", "core", "chip"), battery.solve(**battery.W | dict(module=w)))}


if __name__ == "__main__":
    wanted = sys.argv[1:] or [*SETS, "check", "pictures"]
    if "check" in wanted:
        check()
    jobs = {name: v for s, set_ in SETS.items() if s in wanted or s == "base" and "pictures" in wanted for name, v in set_.items()}
    with ThreadPoolExecutor(12) as pool:
        every = dict(zip(jobs, pool.map(solve, jobs.values())))
    for name, r in every.items():
        tell(name, r)
    if "base" in wanted:
        for name in ("5 W", "12 W"):
            r = every[name]
            print(f"{name}, W that leave through", {k: round(v, 2) for k, v in r["leaves"].items() if v > .05}, "warmest places", {k[6:]: np.round(v, 1).tolist() for k, v in r.items() if k.startswith("touch")})
        for s, r in each({}).items():
            print(f"per watt of {s:18} " + "  ".join(f"{n} {r[n]:5.2f}" for n in ("battery", "chip", "core", "board", "fpga", "carrier", "screen", "electronics")))
    if "pictures" in wanted:
        pictures(every, rough())
