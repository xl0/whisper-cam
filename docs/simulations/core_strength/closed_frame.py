"""Is a closed frame worth it? The chosen core (floor 4, rim 3.5) with parts added to the grid of bricks: bottom rim, a bar or strip at the battery
doors, and Shield's front sheet of 1 mm taken as a part that carries load. Three loads of core_strength.py; bow of the floor behind the microphone board.

    CCX_HOST=name uv run --group docs python docs/simulations/core_strength/closed_frame.py        (two minutes there, some twenty here without CCX_HOST)

The sheet is taken as one with what it lies on, as if glued all along: screws every 30 to 40 mm come near to that, not quite."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import core_strength as c

c.WORK.mkdir(parents=True, exist_ok=True)
x, y, z, full, _ = c.grid(4, 3.5, 0)
y = np.concatenate([[-7.5, -6.5, -3.2], y])                # before the core: the sheet, and 6.5 mm of room
full = np.concatenate([np.zeros((3,) + full.shape[1:], bool), full])
xm, ym, zm = [(a[1:] + a[:-1]) / 2 for a in (x, y, z)]


def add(f, xr, yr, zr):
    f = f.copy()
    for s in (1, -1):
        f[np.ix_((ym > yr[0]) & (ym < yr[1]), (zm > zr[0]) & (zm < zr[1]), (s * xm > xr[0]) & (s * xm < xr[1]))] = True
    return f


def sheet(f, low=False):
    """On the aluminium wedges under the fingers and along the top edge; low: on the bottom rim too."""
    f = f.copy()
    f[0][np.ix_((zm > 3) & (zm < 161), abs(xm) < 118)] = True
    f[0][np.ix_((zm > 74) & (zm < 90), abs(xm) < 8)] = False
    f = add(add(f, (84, 112), (-6.5, 0), (52, 146)), (0, 90), (-6.5, 0), (157, 161))
    return add(f, (20, 112), (-6.5, 0), (0, 3.5)) if low else f


bottom = add(full, (10, 122), (0, 22.9), (0, 3.5))
strip = add(add(bottom, (112, 122), (0, 4), (0, 52)), (10, 122), (0, 4), (0, 3.5))
bar = lambda f: add(f, (112, 122), (19.5, 22.9), (0, 52))
FORMS = {"as it is, open below": full, "bottom rim": bottom, "bottom rim, strip before the doors": strip, "bottom rim, bar behind the doors": bar(bottom),
         "bottom rim, strip and bar": bar(strip), "front sheet": sheet(full), "front sheet, bottom rim": sheet(bottom, True),
         "front sheet, bottom rim, bar": sheet(bar(bottom), True)}


def bow(name):
    m = c.Mesh(x, y, z, FORMS[name])
    cases = {k: v for k, v in c.loads(m).items() if k in ("twist", "push", "tripod")}
    at = (abs(m.node[:, 1]) < 1e-6) & (abs(m.node[:, 0]) < 75) & (m.node[:, 2] > 50) & (m.node[:, 2] < 157)
    plane = np.column_stack([m.node[at][:, 0], m.node[at][:, 2], np.ones(at.sum())])
    out = [m.volume.sum() * .0027]
    for case, (u, _, held) in c.solve(m, cases, "frame-" + "".join(w[0] for w in name.split())).items():
        assert abs(held).max() < 1, (name, case, held)
        out.append(abs(u[at, 1] - plane @ np.linalg.lstsq(plane, u[at, 1], rcond=None)[0]).max())
    return name, out


with ThreadPoolExecutor(8 if c.FAR else 2) as pool:
    print(f"{'':36}weight   twist    push  tripod (bow, mm)")
    for name, (w, *b) in pool.map(bow, FORMS):
        print(f"{name:36}{w:4.0f} g " + "".join(f"{v:8.3f}" for v in b), flush=True)
