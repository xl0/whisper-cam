"""Two questions to the case of revision 7ba5a09 (core, aluminium frame, front sheet on screws, from the grids of shield_sheet.py of that revision:
check it out to run this; the answers are built in since):
1. Fall from 1 m on a lower corner: what if the battery door bears between the solid corner and the core above? 2. Can the frame before the core go?

    CCX_HOST=name uv run --group docs python docs/simulations/core_strength/door_carries.py [corner|frame]      after shield_sheet.py

The door fills x 105 to 122 from the corner (z 11) up to the wall of the strap post's pocket (z 54); hollow: open towards the battery, walls of 3 mm.
It is joined to both as if glued; the gap it has in truth is reckoned afterwards: until it is closed, the corner works alone."""
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import core_strength as c

MASS = 2.08
c.FALL = 2 * MASS * 9.81 * c.DROP / (c.CRUSH / 1000)
core, frame, sheet = (np.load(c.WORK / f"{n}.npz") for n in ("core", "front_frame", "front_piece"))
x, y, z = core["x"], core["y"], core["z"]
xm, ym, zm = ((a[1:] + a[:-1]) / 2 for a in (x, y, z))
Y, Z, X = np.meshgrid(ym, zm, xm, indexing="ij")
SHEET = [(83, v) for v in (17, 49.5, 82, 114.5, 147)] + [(v, w) for v in (17.5, 52.5) for w in (2.9, 161.1)]      # as in sandwich.py
FRAME = [(v, 159.2) for v in (20, 40, 97)] + [(v, 2.6) for v in (36, 68, 99)] + [(96, v) for v in (66, 98, 130)] + [(116, 17), (117.5, 43), (117.5, 27)]
DIRECT = [(84, v) for v in (59, 81, 103, 125, 147)] + [(v, w) for v in (17.5, 52.5, 84) for w in (2.9, 161.1)] + [(117.5, 27), (117.5, 43)]      # sheet straight to the core
ALU, NYLON, ABS = c.E, 8000., 2300.


def near(screws):
    return np.any([(abs(abs(X[0]) - a) < 3) & (abs(Z[0] - b) < 3) for a, b in screws], 0)


def shield():
    f = core["full"] | frame["full"] | sheet["full"]
    f[1] = near(SHEET) & frame["full"][2]
    f[5] = near(FRAME) & core["full"][6]
    return f


def door(hollow):
    """The cells it fills, behind the strip."""
    a = abs(X)
    d = (a > 105) & (a < 122) & (a - Z < 106) & (Z > 10) & (Z < 54) & (Y > 3) & (Y < 23.7)
    return d & ~((a < 119) & (a - Z < 101.5) & (Z > 13) & (Z < 51) & (Y > 5.5) & (Y < 19.5)) if hollow else d


def run(name, full, young=None, cases=("low",)):
    m = c.Mesh(x, y, z, full, young)
    loads = {k: v for k, v in c.loads(m).items() if k in cases}
    return m, c.solve(m, loads, name)


def corner():
    thick = (abs(X) > 113) & (Z > 6) & (Z < 54) & (Y > 2.5) & (Y < 4)
    cell = np.diff(y)[:, None, None] * np.diff(z)[None, :, None] * np.diff(x)[None, None, :]
    made = {}
    for whole, base in (("core alone", core["full"]), ("shield", shield())):
        for what, part, young in (("strip 2.5, no door", None, 0), ("strip 4, no door", None, 0), ("door of aluminium, hollow", door(True), ALU), ("door of nylon, hollow", door(True), NYLON), ("door of nylon, solid", door(False), NYLON), ("strip 4, door of aluminium", door(True), ALU), ("strip 4, door of nylon", door(True), NYLON)):
            full, e = base.copy(), np.full(base.shape, ALU)
            if "strip 4" in what:
                full |= thick
            if part is not None:
                print(f"{whole}, {what}: door {(cell * (part & ~full & (X > 0))).sum() * (.0027 if young == ALU else .00136):.0f} g")
                e[part & ~full] = young
                full = full | part
            made[whole, what] = full, e, part
    with ThreadPoolExecutor(3) as pool:
        for key, (m, out) in zip(made, pool.map(lambda k: run("door-" + str(list(made).index(k)), *made[k][:2]), made)):
            u, mises, held = out["low"]
            assert abs(held).max() < 2, held
            a, yy, zz = abs(m.middle[:, 0]), m.middle[:, 1], m.middle[:, 2]
            right, metal = m.middle[:, 0] > 0, m.young == ALU
            n = m.node
            hit = (n[:, 0] - n[:, 2] > 103.4)[m.brick].any(1)
            between = ((yy > -7) & (yy < -6.75)) | ((yy > -.25) & (yy < 0))
            sound = right & ~hit & ~between
            part = made[key][2]
            inside = np.zeros(len(a), bool) if part is None else part[tuple(m.cells.T)]
            zone = lambda q: mises[q & sound].max() if (q & sound).any() else 0
            strip = (a > 112) & (zz > 12) & (zz < 52) & (yy < 4) & (yy > 0) & ~inside
            upper = (a > 106) & (zz > 53) & (zz < 74) & (yy > 0) & ~inside
            lower = (zz < 11) & (yy > 0) & ~inside
            low = (n[:, 0] > 108) & (n[:, 0] < 117) & (n[:, 2] == 10) & (n[:, 1] >= 4)
            top = (n[:, 0] > 108) & (n[:, 0] < 122) & (n[:, 2] == 54) & (n[:, 1] >= 4)
            close = u[low, 2].mean() - u[top, 2].mean()
            print(f"{key[0]:11} {key[1]:27} strip {zone(strip):5.0f}  corner and rim {zone(lower):5.0f}  above {zone(upper):5.0f}  door {zone(inside):5.0f}  anywhere else {zone(~strip & ~lower & ~upper & ~inside & metal):5.0f} MPa; "
                  f"corner comes {close:5.2f} mm nearer to the core above, {u[low].mean(0).round(2)}", flush=True)


def no_frame():
    fill, wedge = frame["full"] & (Y < 0), (abs(X) > 80) & (Z > 54) & (Z < 148)
    post = near(DIRECT)[None] & (Y > -7) & (Y < 0)
    joined = near(DIRECT)
    made = {"as built: frame of aluminium": (shield(), None)}
    for name, metal, soft in (("wedges and posts of aluminium, rest nylon", wedge | post, NYLON), ("wedges and posts of aluminium, rest ABS", wedge | post, ABS), ("wedges of aluminium, rest ABS, no posts", wedge, ABS), ("all nylon", np.zeros(X.shape, bool), NYLON),
                              ("wedges, bars above and below, posts; no rest", None, 0)):
        bars = (abs(Z - 82) > 76) & (abs(X) < 122)
        if metal is None:
            metal = wedge | post | bars
            solid = (fill & metal) | post
        else:
            solid = fill | (post & metal)
        full = core["full"] | sheet["full"] | solid
        full[1] = joined & full[2] & sheet["full"][0]
        full[5] = joined & core["full"][6] & full[4]
        e = np.full(X.shape, ALU)
        e[solid & ~metal] = soft
        made[name] = full, e
        cell = np.diff(y)[:, None, None] * np.diff(z)[None, :, None] * np.diff(x)[None, None, :]
        grams = (cell * (solid & metal)).sum() * .0027 + (cell * (solid & ~metal)).sum() * (.00136 if soft == NYLON else .00105)
        print(f"{name}: {grams:.0f} g between core and sheet")
    with ThreadPoolExecutor(3) as pool:
        for name, (m, out) in zip(made, pool.map(lambda k: run("frame-" + str(list(made).index(k)), *made[k], cases=("twist", "push", "tripod")), made)):
            at = (m.node[:, 1] == 0) & (abs(m.node[:, 0]) <= 75) & (m.node[:, 2] >= 54) & (m.node[:, 2] < 157)
            plane = np.column_stack([m.node[at][:, 0], m.node[at][:, 2], np.ones(at.sum())])
            bows = [abs(u[at, 1] - plane @ np.linalg.lstsq(plane, u[at, 1], rcond=None)[0]).max() for u, *_ in out.values()]
            print(f"{name:48}" + "  ".join(f"{k} {b:.3f}" for k, b in zip(out, bows)) + " mm", flush=True)


print(f"fall: {c.FALL / 1000:.1f} kN with {c.CRUSH:.0f} mm of way")
for name, work in (("corner", corner), ("frame", no_frame)):
    if len(sys.argv) < 2 or sys.argv[1] == name:
        work()
