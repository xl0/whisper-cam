"""How thick must the aluminium core be? The core as cut by hardware/case/sandwich.py on a grid of bricks (2 mm in the plane, 0.5 to 3.5 through
the depth), solved with CalculiX for six loads: twist, push on the front, pull at a strap post, push on a tripod, falls on an upper and a lower corner.

    uv run --group docs python docs/simulations/core_strength/core_strength.py            prints the table, writes highlight.png and map.png (ten minutes)
    ... core_strength.py 4,4                                                              one core: floor, rim (and ,ribs)

CCX_HOST=name sends the solving to another machine. Needs freecadcmd and ccx. Linear: small deflections, no yielding, the core alone, without front and back piece."""
import gzip
import hashlib
import os
import pathlib
import pickle
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import style  # noqa: E402

CASE = HERE.parents[2] / "hardware/case"
WORK = CASE / "out/strength"                               # not in git
E, NU, YIELD = 70000., .33, 250.                           # MPa: 6082-T6
MASS, DROP, CRUSH = 1.95, 1.0, 4.0                         # the camera, kg; fall, m; what 6 mm of rubber give way, mm
FALL = 2 * MASS * 9.81 * DROP / (CRUSH / 1000)             # N, rubber as a spring
VARIANTS = [(2.5, 2.5, 0), (2.5, 3.5, 0), (2.5, 3.5, 1), (3, 3.5, 0), (4, 2.5, 0), (4, 3.5, 0)]
LOADS = {"twist": "Twist, 10 Nm", "push": "200 N on the front", "strap": "200 N at a strap post", "tripod": "50 N at the top, on a tripod", "fall": "Fall from 1 m on an upper corner", "low": "Fall from 1 m on a lower corner"}
FAR = os.environ.get("CCX_HOST")                            # a machine with ccx, reached by ssh, that does the heavy part
BOW = .2                                                   # mm, more would act like a wrong focus


def grid(floor, rim, ribs):
    """Filled cells and the weight of the true shape in g."""
    name = WORK / f"core-{floor}-{rim}-{ribs}"
    env = os.environ | dict(CORE=f"{name}.brep", GRID=f"{name}.npz", FLOOR=str(floor), RIM=str(rim), RIBS=str(ribs), STYLE="bevel")
    for script in (CASE / "sandwich.py", HERE / "slices.py"):
        subprocess.run(["freecadcmd", script], env=env, cwd=CASE, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = np.load(f"{name}.npz")
    return d["x"], d["y"], d["z"], d["full"], float(d["volume"]) * .0027


class Mesh:
    def __init__(self, x, y, z, full, young=None):
        """young: MPa of each cell, where it is not aluminium everywhere."""
        self.cells = np.argwhere(full)                     # y, z, x
        self.young = np.full(len(self.cells), E) if young is None else young[full]
        ny, nz, nx = (n + 1 for n in full.shape)
        k, j, i = self.cells.T
        at = lambda a, b, c: (k + a) * nz * nx + (j + b) * nx + i + c
        corners = np.stack([at(*c) for c in ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))], 1)      # x, y, z right-handed
        used, back = np.unique(corners, return_inverse=True)
        self.brick = back.reshape(corners.shape)
        self.node = np.stack([x[used % nx], y[used // (nz * nx)], z[used // nx % nz]], 1)
        size = np.stack([np.diff(x)[i], np.diff(y)[k], np.diff(z)[j]], 1)
        self.volume = size.prod(1)
        self.middle = self.node[self.brick].mean(1)
        self.share = np.bincount(self.brick.ravel(), np.repeat(self.volume / 8, 8), len(self.node))      # of the volume, each node's

    def near(self, x=(-999, 999), y=(-999, 999), z=(-999, 999)):
        n = self.node
        pick = np.flatnonzero((n[:, 0] >= x[0]) & (n[:, 0] <= x[1]) & (n[:, 1] >= y[0]) & (n[:, 1] <= y[1]) & (n[:, 2] >= z[0]) & (n[:, 2] <= z[1]))
        assert len(pick), (x, y, z)
        return pick

    def closest(self, *p):
        return int(np.argmin(((self.node - p) ** 2).sum(1)))


def spread(force, at, where, total):
    """Adds a force, evenly over nodes."""
    force[where] += np.array(total) / len(where)
    at.append(where)


def loads(m):
    """For each case: forces per node, what is held {(node, axis)}, and the nodes near which stresses don't count."""
    out = {}
    three = [(m.closest(-20, 0, 56), 0), (m.closest(-20, 0, 56), 1), (m.closest(-20, 0, 56), 2), (m.closest(20, 0, 56), 1), (m.closest(20, 0, 56), 2), (m.closest(0, 0, 150), 1)]
    hands = lambda s: m.near(x=(118, 122) if s > 0 else (-122, -118), z=(66, 140))
    held = lambda nodes, axes: [(int(n), a) for n in nodes for a in axes]
    f, at = np.zeros_like(m.node), []                      # one hand turns its side forward above and back below, the other the reverse
    for s in (1, -1):
        rim = (118, 122) if s > 0 else (-122, -118)
        for z, turn in (((128, 140), 1), ((66, 78), -1)):
            spread(f, at, m.near(x=rim, z=z), (0, s * turn * 10000 / 62, 0))
    out["twist"] = f, three, at
    f, at = np.zeros_like(m.node), []
    d = np.hypot(m.node[:, 0], m.node[:, 2] - 82)
    spread(f, at, np.flatnonzero((m.node[:, 1] == 0) & (d < 25)), (0, 200, 0))
    grip = np.concatenate([hands(1), hands(-1)])
    out["push"] = f, held(grip, (1,)) + [three[0], three[2], three[4]], at + [grip]
    f, at = np.zeros_like(m.node), []
    spread(f, at, m.near(x=(112, 119), y=(5, 22), z=(55, 62)), (186, 0, 74))
    out["strap"] = f, held(hands(-1), (0, 1, 2)), at + [hands(-1)]
    seat = m.near(x=(-16, 16), z=(0, 0), y=(4, 22))
    f, at = np.zeros_like(m.node), []
    spread(f, at, m.near(x=(-20, 20), z=(164, 164)), (0, 50, 0))
    out["tripod"] = f, held(seat, (0, 1, 2)), at + [seat]
    n = m.node
    centre = (n * m.share[:, None]).sum(0) / m.share.sum()
    for name, corner in (("fall", (n[:, 0] + n[:, 2] > 122 + 164 - 16 - 2.6) & ~((n[:, 1] > 2.5) & (n[:, 2] > 143) & (n[:, 2] < 159.5))),      # not the post, the guard has a hole there
                         ("low", n[:, 0] - n[:, 2] > 122 - 16 - 2.6)):
        f, at = np.zeros_like(n), []                       # the corner is stopped, the mass, spread over the core, pushes on
        corner = np.flatnonzero(corner)
        if not len(corner):                                # a core that is open there
            continue
        to = centre - n[corner].mean(0)
        to /= np.linalg.norm(to)
        spread(f, at, corner, FALL * to)
        f -= FALL * to[None, :] * (m.share / m.share.sum())[:, None]
        out[name] = f, three, at
    return out


def solve(m, cases, name):
    """Deflection of the nodes and von Mises stress of the bricks (the highest of the eight points inside each), for each case."""
    if FAR and len(cases) > 1:                             # there each load by itself, all at once
        with ThreadPoolExecutor() as pool:
            return {c: r for one in pool.map(lambda c: solve(m, {c: cases[c]}, f"{name}-{c}"), cases) for c, r in one.items()}
    path = WORK / name
    rows = ["*NODE, NSET=ALL"] + [f"{i + 1},{x:.4f},{y:.4f},{z:.4f}" for i, (x, y, z) in enumerate(m.node)]
    rows += ["*ELEMENT, TYPE=C3D8I, ELSET=CORE"] + [f"{i + 1}," + ",".join(str(n + 1) for n in b) for i, b in enumerate(m.brick)]
    for k, young in enumerate(np.unique(m.young)):
        own = np.flatnonzero(m.young == young) + 1
        rows += [f"*ELSET, ELSET=S{k}"] + [",".join(map(str, own[i:i + 12])) for i in range(0, len(own), 12)]
        rows += [f"*MATERIAL, NAME=M{k}", "*ELASTIC", f"{young},{NU}", f"*SOLID SECTION, ELSET=S{k}, MATERIAL=M{k}"]
    for force, held, _ in cases.values():
        rows += ["*STEP", "*STATIC", "*BOUNDARY, OP=NEW"] + [f"{n + 1},{a + 1},{a + 1}" for n, a in sorted(set(held))]
        rows += ["*CLOAD, OP=NEW"] + [f"{n + 1},{a + 1},{force[n, a]:.6g}" for n, a in zip(*np.nonzero(force))]
        rows += ["*NODE PRINT, NSET=ALL", "U", "*EL PRINT, ELSET=CORE", "S", "*NODE PRINT, NSET=ALL, TOTALS=ONLY", "RF", "*END STEP"]
    path.with_suffix(".inp").write_text("\n".join(rows) + "\n")
    # one thread: on four, ccx 2.21 now and then returned a wrong solution (wild stress in a brick, another one in the next run)
    if FAR:                                                # the model goes in by ssh, the numbers come back; nothing stays there
        there = "d=$(mktemp -d) && cd $d && gunzip > c.inp && OMP_NUM_THREADS=1 ccx c > log && gzip -c c.dat && rm -r $d"
        path.with_suffix(".dat").write_bytes(gzip.decompress(subprocess.run(["ssh", "-a", FAR, there], input=gzip.compress(path.with_suffix(".inp").read_bytes(), 5), stdout=subprocess.PIPE, check=True).stdout))
    else:
        subprocess.run(["ccx", name], cwd=WORK, env=os.environ | dict(OMP_NUM_THREADS="1"), check=True, stdout=open(path.with_suffix(".log"), "w"))
    blocks, now = [], None
    for line in open(path.with_suffix(".dat")):
        p = line.split()
        if line.startswith((" displacements", " stresses", " total force")):
            blocks.append([]); now = blocks[-1]
        elif now is not None and p:
            now.append(p)
    out = {}
    for i, case in enumerate(cases):
        u = np.array([r[1:4] for r in blocks[3 * i]], float)
        s = np.array([r[2:8] for r in blocks[3 * i + 1]], float).reshape(-1, 6)
        xx, yy, zz, xy, xz, yz = s.T
        mises = np.sqrt(.5 * ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) + 3 * (xy ** 2 + xz ** 2 + yz ** 2))
        out[case] = u, mises.reshape(-1, 8).max(1), np.array(blocks[3 * i + 2][0], float)
    for end in (".inp", ".dat", ".frd"):
        path.with_suffix(end).unlink(missing_ok=True)
    return out


def results(m, cases, name):
    table, front = {}, m.node[:, 1] == 0
    board = np.flatnonzero(front & (abs(m.node[:, 0]) <= 75) & (m.node[:, 2] >= 48))
    plane = np.column_stack([m.node[board][:, 0], m.node[board][:, 2], np.ones(len(board))])
    for case, (u, mises, held) in solve(m, cases, name).items():
        assert abs(held).max() < 1, (case, held)              # N: RF over all nodes is loads and holds together, so nothing may be left
        v = u[board, 1]
        v = v - plane @ np.linalg.lstsq(plane, v, rcond=None)[0]       # a tilt does no harm, a bow does
        loaded = np.zeros(len(m.node), bool)
        loaded[np.concatenate(cases[case][2])] = True
        free = ~loaded[m.brick].any(1)
        worst = np.flatnonzero(free)[np.argmax(mises[free])]
        table[case] = dict(bow=abs(v).max(), most=np.linalg.norm(u, axis=1).max(), stress=mises[worst], where=m.middle[worst], u=u, mises=mises, held=held)
    return table


def check():
    """A strip of 2.5 mm, held at one end: against the formula."""
    x, y, z = np.arange(0, 101, 2.), np.array([0, .85, 1.7, 2.5]), np.arange(0, 21, 2.)
    m = Mesh(x, y, z, np.ones((3, 10, 50), bool))
    f = np.zeros_like(m.node)
    end = m.near(x=(100, 100))
    spread(f, [], end, (0, 10, 0))
    u, mises, _ = solve(m, {"strip": (f, [(int(n), a) for n in m.near(x=(0, 0)) for a in range(3)], [end])}, "strip")["strip"]
    should = 10 * 100 ** 3 / (3 * E * 20 * 2.5 ** 3 / 12)
    print(f"check, a strip held at one end: {u[end, 1].mean():.3f} mm, by the formula {should:.3f}")
    assert abs(u[end, 1].mean() / should - 1) < .05


if __name__ == "__main__":
    only = [tuple(float(v) if i < 2 else int(v == "ribs" or v == "1") for i, v in enumerate(a.split(","))) for a in sys.argv[1:]]
    variants = [(*v, 0)[:3] for v in only] or VARIANTS
    WORK.mkdir(parents=True, exist_ok=True)
    check()
    print(f"fall: {FALL / 1000:.1f} kN")
    every = {}
    for v in variants:
        *axes, full, grams = grid(*v)
        m = Mesh(*axes, full)
        print(f"\nfloor {v[0]}, rim {v[1]}{', ribs' if v[2] else ''}: {grams:.0f} g; {len(m.brick)} bricks, which weigh {m.volume.sum() * .0027:.0f} g", flush=True)
        kept = WORK / f"result-{hashlib.sha1(full.tobytes() + pathlib.Path(__file__).read_bytes().split(b'if __name__')[0]).hexdigest()[:12]}.pickle"
        if not kept.exists():
            kept.write_bytes(pickle.dumps(results(m, loads(m), "core")))
        t = pickle.loads(kept.read_bytes())
        every[v] = m, t, grams
        for case, r in t.items():
            print(f"  {LOADS[case]:30} bow {r['bow']:.3f} mm, most {r['most']:.2f} mm, {r['stress']:4.0f} MPa at x {r['where'][0]:.0f} depth {r['where'][1]:.1f} z {r['where'][2]:.0f}; held by {np.round(r['held'], 1)} N", flush=True)
    if only:
        sys.exit()

    # ---- pictures
    short = [f"floor {v[0]:g}{' + ribs' if v[2] else ''}\nrim {v[1]:g}\n{every[v][2]:.0f} g" for v in variants]
    fig, axes = style.figure("A floor of 4 mm keeps the microphone board flat under a push; a thicker rim hardly helps, ribs do no better than the same weight of floor",
                             f"The aluminium core alone, without front and back piece. Not shown: a twist of 10 Nm, which bows even the last one by {every[variants[-1]][1]['twist']['bow']:.2f} mm", height=8.4, rows=2, key=[(style.BLUE, "200 N on the front"), (style.ORANGE, "50 N at the top, on a tripod"), (style.AQUA, "200 N at a strap post")])
    for ax, what, top in ((axes[0], "bow", "Bow, mm"), (axes[1], "stress", "Highest stress, MPa")):
        for i, case in enumerate(("push", "tripod", "strap")):
            ax.bar(np.arange(len(variants)) + (i - 1) * .26, [every[v][1][case][what] for v in variants], .24, color=style.SERIES[i])
        ax.set(xticks=range(len(variants)), xticklabels=short if what == "stress" else [], ylabel=top)
        ax.grid(axis="x", visible=False)
    style.limit(axes[0], BOW, "more acts like a wrong focus")
    style.limit(axes[1], YIELD / 2, "half of what the metal bears")
    fig.savefig(HERE / "highlight.png", dpi=180)

    m, t, grams = every[variants[-1]]
    fig, axes = style.figure("Where the chosen core bends and where it is strained", "Floor 4, rim 3.5, seen from the front. Left: how far the floor moves forward or back, mm, tilt taken out. Right: stress, MPa, the highest through the depth",
                             height=9.6, rows=3, cols=2)
    front = m.node[:, 1] == 0
    for row, case in zip(axes, ("twist", "push", "tripod")):
        p, v = m.node[front], t[case]["u"][front, 1]
        plane = np.column_stack([p[:, 0], p[:, 2], np.ones(len(p))])
        v = v - plane @ np.linalg.lstsq(plane, v, rcond=None)[0]
        im = row[0].scatter(p[:, 0], p[:, 2], c=v, s=3, marker="s", cmap="RdBu", vmin=-abs(v).max(), vmax=abs(v).max())
        fig.colorbar(im, ax=row[0], shrink=.85)
        order = np.argsort(t[case]["mises"])
        im = row[1].scatter(m.middle[order, 0], m.middle[order, 2], c=t[case]["mises"][order], s=3, marker="s", cmap="YlOrRd", vmin=0, vmax=np.percentile(t[case]["mises"], 99.8))
        fig.colorbar(im, ax=row[1], shrink=.85)
        for ax in row:
            ax.set(aspect="equal", xticks=[], yticks=[]); ax.grid(False)
            for side in ax.spines.values():
                side.set_visible(False)
        row[0].set_title(LOADS[case])
    fig.savefig(HERE / "map.png", dpi=180)
