"""Shield as built: core, the aluminium frame before it and the folded front sheet, from the model of hardware/case/sandwich.py, held together by its
screws only, or as if glued. The loads of core_strength.py.

    STYLE=shield freecadcmd sandwich.py         first, in hardware/case
    CCX_HOST=name uv run --group docs python docs/simulations/core_strength/shield_sheet.py

Each layer between two parts is 0.25 mm thick; there only squares of 6 mm round the screws are filled (friction and the rest left out)."""
import os
import subprocess

import numpy as np

import core_strength as c

c.WORK.mkdir(parents=True, exist_ok=True)
MODEL = c.CASE / "out/sandwich-shield.FCStd"
Y = [-8, -7, -6.75, -4.5, -2, -.25, 0, .85, 1.7, 2.5, 3, 4, 5.5, 8, 10.5, 13, 16, 19.5, 23.7]
SHEET = [(83, v) for v in (17, 49.5, 82, 114.5, 147)] + [(v, w) for v in (17.5, 52.5) for w in (2.9, 161.1)]      # screws of the sheet into the frame, of the frame into the core: as in sandwich.py
FRAME = [(v, 159.2) for v in (20, 40, 97)] + [(v, 2.6) for v in (36, 68, 99)] + [(96, v) for v in (66, 98, 130)] + [(116, 17), (117.5, 43), (117.5, 27)]


def part(name):
    out = c.WORK / f"{name}.npz"
    subprocess.run(["freecadcmd", c.HERE / "slices.py"], env=os.environ | dict(MODEL=str(MODEL), PART=name, GRID=str(out), Y=",".join(map(str, Y))), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return np.load(out)


core, frame, sheet = part("core"), part("front_frame"), part("front_piece")
x, y, z = core["x"], core["y"], core["z"]
xm, zm = (x[1:] + x[:-1]) / 2, (z[1:] + z[:-1]) / 2


def near(screws):
    return np.any([(abs(abs(xm)[None, :] - a) < 3) & (abs(zm[:, None] - b) < 3) for a, b in screws], 0)


def whole(glued):
    f = core["full"] | frame["full"]
    s = sheet["full"].copy()
    f[1] = frame["full"][2] & s[0] if glued else near(SHEET) & frame["full"][2]
    f[5] = frame["full"][4] & core["full"][6] if glued else near(FRAME) & core["full"][6]
    s[1] = False                                           # the folded edges go on behind; between the parts only what is said above
    return f | s


print(f"weights: core {float(core['volume']) * .0027:.0f}, frame {float(frame['volume']) * .0027:.0f}, sheet {float(sheet['volume']) * .0027:.0f} g")
for name, full in (("core alone", core["full"]), ("with frame and sheet, screwed", whole(False)), ("with frame and sheet, glued", whole(True))):
    m = c.Mesh(x, y, z, full)
    print(f"\n{name}: {len(m.brick)} bricks", flush=True)
    loads = c.loads(m)
    for case, r in c.results(m, loads, name.replace(" ", "-").replace(",", "")).items():
        print(f"  {c.LOADS[case]:33} bow {r['bow']:.3f} mm, most {r['most']:.2f} mm, {r['stress']:4.0f} MPa at x {r['where'][0]:.0f} depth {r['where'][1]:.1f} z {r['where'][2]:.0f}; held by {np.round(r['held'], 1)} N", flush=True)
