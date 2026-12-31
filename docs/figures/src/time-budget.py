# SPDX-License-Identifier: CERN-OHL-S-2.0
"""time-budget.svg: host/README.md ("Measured", "Host time", "Focus"), docs/research/device.md 4. Laptop figures are not the camera's."""
from fig import GREY, RAIL, Fig

R = RAIL
f = Fig(1100, 560, "From a sound to its mark on the screen", "Bars: middle values on a laptop with a fast graphics chip. The camera's own computer was not timed; it will be slower.")
X, T, B = (lambda ms: 300 + 5.4 * ms), 100, 420
for ms in range(0, 141, 20):
    f.guide([(X(ms), T), (X(ms), B)])
    f.text(X(ms), B + 22, f"{ms} ms", "middle", color=GREY)
for i, (name, a, b, color, label) in enumerate((
        ("Filters in the FPGA, network", 0, 1, R["1V1"], "under 1 ms"), ("Collect sound for one map", 0, 40, R["1V8"], "40 ms"),
        ("Spectra, CPU", 40, 59, R["VM"], "12 to 35 ms on a loaded laptop"), ("Beams, GPU", 59, 62, R["VM"], "3 ms"),
        ("List of sources, CPU", 62, 77, R["VM"], "5 to 20 ms"), ("Wait for the next frame, draw", 77, 94, R["VM"], "up to 17 ms"),
        ("Video, from light to screen", 0, 130, GREY, "80 to 130 ms, estimated"))):
    y, w = T + 12 + 44 * i, max(5.4 * (b - a), 5)
    f.text(282, y + 20, name, "end")
    dash = ' stroke-dasharray="7 5"' if color == GREY else ""
    f.raw(f'<rect x="{X(a):g}" y="{y}" width="{w:g}" height="30" rx="4" fill="{color}" fill-opacity="0.45" stroke="{color}" stroke-width="2"{dash}/>')
    inside = w > 7.6 * len(label)
    f.text(X(a) + w / 2 if inside else X(b) + 12, y + 20, label, "middle" if inside else "start")
f.legend(30, 484, [("1V8", "sound"), ("1V1", "FPGA"), ("VM", "computer"), (GREY, "video, beside it")], step=120)
f.texts(30, 514, ["Whichever is early, picture or map, is held back, so that both show the same moment.",
                  "The focus is searched over five distances, one a map: a new source is at its sharpest after 200 ms."], color=GREY)
f.save("time-budget")
