#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Files for JLCPCB from what `kc export gerbers pos bom` wrote, corrected:

    python3 lib-tools/fab.py EXPORT_DIR PROJECT.kicad_pcb [MICS]

The BOM must carry the order numbers: `kc export gerbers pos bom --fields 'Reference,Value,Footprint,LCSC,${QUANTITY}'`.
- positions: the origin of the microphones' footprint is the sound port and that of the header is pin 1,
  the fab wants the middle of the body; parts that are not bought are left out;
- parts soldered by hand are left out too (BY_HAND: the tile's header): their joints are on the sound side, beside the open
  sound holes, which no solder wave or flux spray may reach;
- MICS, array only: 128, 96 or 64 fits only the microphones that docs/array-208.csv gives to that build, with
  their capacitors, and leaves out the resistors of clock nets without any;
- writes PROJECT-cpl.csv and PROJECT-jlc-bom.csv there, and fails if a part to be fitted has no order number.
Rotations are KiCad's: compare every part's pin 1 in the fab's preview."""
import csv
import math
import re
import sys
from pathlib import Path

BY_HAND = {"tile": {"J1"}, "array": set()}

# the body's middle from the footprint's origin, mm, y down, unturned
MIDDLE = {"Knowles_LGA-5": (0, -0.71),               # datasheet: 3.50 / 2 - 1.04
          "IDC-Header_2x15": (1.27, 17.78)}

out, board = Path(sys.argv[1]), Path(sys.argv[2])
name = board.stem
BY_HAND, omit, build = BY_HAND[name], set(), ""
if len(sys.argv) > 3:
    assert name == "array", "only the array has builds"
    mics, build = int(sys.argv[3]), f"-{sys.argv[3]}"
    table = Path(__file__).resolve().parents[2] / "docs/array-208.csv"
    rows = [[float(v) for v in r.split(",")] for r in table.read_text().splitlines() if r[0] not in "#x"]
    clocks = {int(r[4]) for r in rows if r[2] <= mics}
    out_of = [int(2 * r[5] + 2 - r[6]) for r in rows if r[2] > mics]            # numbers of MK and its C
    assert 208 - len(out_of) == mics, f"no build of {mics}"
    omit = {f"{k}{n}" for n in out_of for k in ("MK", "C")} | {f"R{n + c}" for c in set(range(52)) - clocks for n in (1, 101)}
bom = list(csv.DictReader(open(out / f"{name}-bom.csv")))
wanted = {}
for row in bom:
    for ref in re.split(r"[ ,]+", row["Reference"].strip()):
        if ref not in BY_HAND | omit:
            wanted[ref] = row
missing = sorted(r for r, row in wanted.items() if not row["LCSC"])
assert not missing, f"no order number: {missing}"
pos = list(csv.DictReader(open(out / f"{name}-pos.csv")))
key = {k.lower().replace(" ", ""): k for k in pos[0]}
col = lambda *names: next(key[n] for n in names if n in key)
REF, PACKAGE, X, Y, ROT, SIDE = col("ref", "designator"), col("package", "footprint"), col("posx", "midx", "x"), col("posy", "midy", "y"), col("rot", "rotation"), col("side", "layer")
lines, moved = [], 0
for p in pos:
    if p[REF] not in wanted:
        continue
    x, y, rot = float(p[X]), float(p[Y]), float(p[ROT])
    for start, (dx, dy) in MIDDLE.items():
        if p[PACKAGE].startswith(start):
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            x, y, moved = x + dx * c + dy * s, y + dx * s - dy * c, moved + 1
    lines.append([p[REF], f"{x:.4f}mm", f"{y:.4f}mm", "Top" if p[SIDE].lower() in ("top", "front", "f.cu") else "Bottom", f"{rot % 360:g}"])
assert {l[0] for l in lines} == set(wanted), sorted(set(wanted) ^ {l[0] for l in lines})
with open(out / f"{name}{build}-cpl.csv", "w", newline="") as f:
    csv.writer(f).writerows([["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], *lines])
with open(out / f"{name}{build}-jlc-bom.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
    for row in bom:
        refs = [r for r in re.split(r"[ ,]+", row["Reference"].strip()) if r in wanted]
        if refs:
            w.writerow([row["Value"], ",".join(refs), row["Footprint"].split(":")[-1], row["LCSC"]])
print(f"{len(lines)} parts, {len(omit)} left out of this build, {moved} given by their middle, by hand: {', '.join(sorted(BY_HAND))}")
