# SPDX-License-Identifier: MIT
"""Draws the figures and checks them.

    python3 docs/figures/src/all.py [NAME ...] [--png DIR] [--board NAME=NETLIST ...]

NAME: scripts beside this file, all without one; the circuits of docs/simulations count as `circuits`. --png: a copy of each figure
to look at, 900 px wide. --board tile=tile.net: compares the drawn circuits of that board (tile, array, carrier) with the netlist that
`kc export netlist -o OUT` wrote in its folder. Ends with 1 if anything was found."""
import argparse
import os
import runpy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TOOLS = ("all", "fig", "sym", "check_lines", "places_data", "board_parts")

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("names", nargs="*"), p.add_argument("--png"), p.add_argument("--board", action="append", default=[])
a = p.parse_args()
if a.png:
    os.makedirs(a.png, exist_ok=True)
    os.environ["FIG_PNG"] = a.png
os.environ["FIG_BOARDS"] = os.pathsep.join(a.board)
scripts = {s.stem: s for s in sorted(HERE.glob("*.py")) if s.stem not in TOOLS} | {"circuits": HERE.parents[1] / "simulations/circuits.py"}

import fig  # noqa: E402

warnings, report = 0, fig.Fig.report


def count(self, name, found):
    global warnings
    warnings += len(found)
    report(self, name, found)


fig.Fig.report = count
for name in a.names or scripts:
    sys.argv = [str(scripts[name])]
    runpy.run_path(str(scripts[name]), run_name="__main__")
sys.exit(f"{warnings} warnings" if warnings else 0)
