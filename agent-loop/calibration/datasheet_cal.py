"""A first calibration file for the small board, from the data sheets, until one is measured (docs/TEST_PLAN.md 5).

    OPENBLAS_NUM_THREADS=1 uv run --group docs python agent-loop/calibration/datasheet_cal.py OUT.csv      (a few seconds)
    wcam ... --mics 32 --cal OUT.csv

The board has two types of microphone with two sound holes (docs/array-32.csv). Gain: sensitivity and the curve read off the data
sheet (docs/datasheets/), changed by what the board's hole does in the model of docs/simulations/sound_port. Phase: the data
sheets give none above 20 kHz; it is the model's. So it brings the types to one level and roughly to one phase; near the
resonances, 20 to 40 kHz, it may be wrong by tens of degrees. 0 dB = SPH0655LM4H-1 at 1 kHz."""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs/simulations/sound_port"))
import port  # noqa: E402

# dBFS at 94 dB SPL, 1 kHz; the curve: kHz, dB re 1 kHz; the model's reference: resonance, Q
MICS = {"SPH0655LM4H-1": (-37, (1, 20, 25, 30, 36.5, 40, 45, 50, 55, 60, 70, 80), (0, 2.5, 4, 7.5, 17.5, 12, 6, 2.5, 2.7, 1, 2.5, 5.5), 36e3, 7.5),
        "SPH0641LU4H-1": (-26, (1, 10, 20, 25, 30, 40, 50, 60, 70, 80), (0, 1.5, 9.5, 14.7, 12, 8, 8.5, 8, 9.5, 12.8), 25e3, 5.4)}
grid = np.arange(2000, 100001, 1000.0)
groups = {}
for part, (level, khz, curve, f0, q) in MICS.items():
    p = dict(port.NOMINAL, f0=f0, q=q)
    volume, r, bare = port.solve_mic(p)
    for hole in ("0.6", "0.8"):
        h = port.response(port.board(1.0, float(hole)), volume, p, r)
        gain = np.interp(grid, np.array(khz) * 1e3, curve) + level + 37 + np.interp(grid, port.F, 20 * np.log10(abs(h / bare)))
        phase = np.interp(grid, port.F, np.degrees(np.unwrap(np.angle(h))))
        groups[part, hole] = gain, phase
        show = [int(f - 2) for f in (10, 20, 30, 40, 60, 80)]
        print(f"{part} hole {hole}: resonance {port.peak(h)[0] / 1e3:.1f} kHz (bare {f0 / 1e3:.0f}); at 10, 20, 30, 40, 60, 80 kHz:",
              " ".join(f"{gain[i]:.0f}dB/{phase[i]:.0f}" for i in show))
with open(sys.argv[1], "w") as f:
    f.write("# made by agent-loop/calibration/datasheet_cal.py from the data sheets' typical curves: nothing here is measured\nchannel,freq_hz,gain_db,phase_deg\n")
    for row in csv.DictReader(r for r in (ROOT / "docs/array-32.csv").read_text().splitlines() if r[0] != "#"):
        channel = 2 * int(row["line"]) + 1 - int(row["select"])
        for hz, g, a in zip(grid, *groups[row["part"], row["hole"]]):
            f.write(f"{channel},{hz:.0f},{g:.2f},{a:.1f}\n")
