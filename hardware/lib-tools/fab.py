#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Files for JLCPCB from what `kc export gerbers pos bom` wrote, corrected:

    python3 lib-tools/fab.py EXPORT_DIR PROJECT.kicad_pcb [MICS] [camera]

The BOM must carry the order numbers: `kc export gerbers pos bom --fields 'Reference,Value,Footprint,LCSC,${QUANTITY}'`.
- positions: the origin of the microphones' footprint is the sound port and that of the array's header is pin 1,
  the fab wants the middle of the body; parts that are not bought are left out;
- `camera`, array only: the build for the camera, from an export with `--variant camera`; else the one for a PC;
- parts soldered by hand are left out too (BY_HAND: the jacks, the tile's terminal): their joints are on the sound side, beside the open
  sound holes, which no solder wave or flux spray may reach;
- MICS, array only: 128, 96 or 64 fits only the microphones that docs/array-208.csv gives to that build, with
  their capacitors, and leaves out the resistors of clock nets without any;
- writes PROJECT-cpl.csv and PROJECT-jlc-bom.csv there, and fails if a part to be fitted has no order number.
- THEIRS: the fab lays the part as its own library has it. Where that was read (pads compared by number with ours, 2026-12-31),
  the file gives that library's middle and rotation; for the others KiCad's, and they are listed.
Compare every part's pin 1, and every microphone's ring with its hole, in the fab's preview."""
import csv
import math
import re
import sys
from pathlib import Path

BY_HAND = {"tile": {"J2", "J3"}, "array": {"J2"}}

# the body's middle from the footprint's origin, mm, y down, unturned
MIDDLE = {"Knowles_LGA-5": (0, -0.71),               # datasheet: 3.50 / 2 - 1.04
          "IDC-Header_2x15": (1.27, 17.78)}

# order number: quarter turns by which their part must be turned to lie as our footprint does; their middle in our footprint
THEIRS = {"tile": {"C22376158": (0, 0, -1.037), "C2879853": (0, 0, -0.814), "C165948": (0, 0, -1.57), "C262674": (0, 0, -1.64), "C2286": (180, 0, 0), "C138714": (270, 0, 0),
                   "C32713286": (270, 0, 0), "C8545": (180, 0, 0), "C15155": (180, 0, 0), "C507595": (0, 0, 0), "C1855734": (0, 0, 0),
                   "C840111": (0, 0, 0), "C1550762": (0, 0, 0), "C97521": (270, 0, 0), "C6059": (270, 0, 0), "C2687133": (270, 0, 0),
                   "C2872563": (180, 0, 0), "C2877863": (180, 0, 0)}}     # the last as C2872563, same package
THEIRS["array"] = THEIRS["tile"]                      # the same footprints

args = [a for a in sys.argv[1:] if a != "camera"]
variant = "-camera" if "camera" in sys.argv else ""
out, board = Path(args[0]), Path(args[1])
name = board.stem
assert name == "array" or not variant and len(args) < 3, "only the array has builds"
BY_HAND, omit, build = BY_HAND[name], set(), variant
if len(args) > 2:
    mics, build = int(args[2]), f"-{args[2]}{variant}"
    table = Path(__file__).resolve().parents[2] / "docs/array-208.csv"
    rows = [[float(v) for v in r.split(",")] for r in table.read_text().splitlines() if r[0] not in "#x"]
    clocks = {int(r[4]) for r in rows if r[2] <= mics}
    out_of = [int(2 * r[5] + 2 - r[6]) for r in rows if r[2] > mics]            # numbers of MK and its C
    assert 208 - len(out_of) == mics, f"no build of {mics}"
    omit = {f"{k}{n}" for n in out_of for k in ("MK", "C")} | {f"R{n + c}" for c in set(range(52)) - clocks for n in (1, 101)}
bom = list(csv.DictReader(open(out / f"{name}{variant}-bom.csv")))
wanted = {}
for row in bom:
    for ref in re.split(r"[ ,]+", row["Reference"].strip()):
        if ref not in BY_HAND | omit:
            wanted[ref] = row
missing = sorted(r for r, row in wanted.items() if not row["LCSC"])
assert not missing, f"no order number: {missing}"
pos = list(csv.DictReader(open(out / f"{name}{variant}-pos.csv")))
key = {k.lower().replace(" ", ""): k for k in pos[0]}
col = lambda *names: next(key[n] for n in names if n in key)
REF, PACKAGE, X, Y, ROT, SIDE = col("ref", "designator"), col("package", "footprint"), col("posx", "midx", "x"), col("posy", "midy", "y"), col("rot", "rotation"), col("side", "layer")
lines, moved, unread = [], 0, []
for p in pos:
    if p[REF] not in wanted:
        continue
    x, y, rot = float(p[X]), float(p[Y]), float(p[ROT])
    turn, *middle = THEIRS[name].get(wanted[p[REF]]["LCSC"], (None,))
    if turn is None and p[REF][0] in "UYQDJM":
        unread.append(p[REF])
    for start, (dx, dy) in MIDDLE.items() if turn is None else [("", middle)]:
        if (dx or dy) and p[PACKAGE].startswith(start):
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            x, y, moved = x + dx * c + dy * s, y + dx * s - dy * c, moved + 1
    rot += turn or 0
    lines.append([p[REF], f"{x:.4f}mm", f"{y:.4f}mm", "Top" if p[SIDE].lower() in ("top", "front", "f.cu") else "Bottom", f"{rot % 360:g}"])
assert {l[0] for l in lines} == set(wanted), sorted(set(wanted) ^ {l[0] for l in lines})
with open(out / f"{name}{build}-cpl.csv", "w", newline="") as f:
    csv.writer(f).writerows([["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], *lines])
with open(out / f"{name}{build}-jlc-bom.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
    kinds = {}                                        # one line a number: the small board's microphones have two footprints each
    for ref, row in wanted.items():
        kinds.setdefault(row["LCSC"], (row, []))[1].append(ref)
    for number, (row, refs) in kinds.items():
        w.writerow([row["Value"], ",".join(refs), row["Footprint"].split(":")[-1], number])
print(f"{len(lines)} parts of {len(kinds)} numbers, {len(omit)} left out of this build, {moved} given by their middle, by hand: {", ".join(sorted(BY_HAND & {p[REF] for p in pos})) or "none"}")
if unread:
    print("rotation is KiCad's, not compared with the fab's library:", *unread)
