# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Draws every figure: python3 docs/figures/src/all.py [--png DIR] (with PNG copies to look at, by inkscape)."""
import runpy
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for script in sorted(HERE.glob("*.py")):
    if script.stem not in ("all", "wcfig"):
        runpy.run_path(str(script))
        if "--png" in sys.argv:
            png = Path(sys.argv[sys.argv.index("--png") + 1]) / f"{script.stem}.png"
            subprocess.run(["inkscape", str(HERE.parent / f"{script.stem}.svg"), "-o", str(png)], check=True, capture_output=True)
