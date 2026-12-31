# SPDX-License-Identifier: CERN-OHL-S-2.0
"""host/README.md ("Measured", "Host time", "Focus"), docs/research/device.md 4. Laptop figures are not the camera's."""
from wcfig import Fig

f = Fig("time-budget", 440, "From a sound to the screen: where the time goes")
f.text(24, 34, "From a sound to the screen: where the time goes", 17, bold=True)
X = lambda ms: 250 + 4.2 * ms
T, B = 62, 340
for ms in range(0, 141, 20):
    f.line([(X(ms), T), (X(ms), B)], "#dcd8cf", 1)
    f.text(X(ms), B + 18, f"{ms} ms", 12.5, "#5b6470", "middle")
ROWS = [
    ("Filters in the FPGA, network", 0, 1, "digital", "under 1 ms"),
    ("Collect sound for one map", 0, 40, "sound", "40 ms"),
    ("Spectra (CPU)", 40, 59, "compute", "12 to 35 ms on a loaded laptop"),
    ("Beams (GPU)", 59, 62, "compute", "3 ms on a laptop"),
    ("List of sources (CPU)", 62, 77, "compute", "5 to 20 ms on a laptop"),
    ("Draw, next frame of the screen", 77, 94, "compute", "up to 17 ms"),
    ("Video camera, light to screen", 0, 130, "plain", "80 to 130 ms, estimated"),
]
for i, (name, a, b, kind, label) in enumerate(ROWS):
    y = T + 10 + 38 * i
    f.text(238, y + 17, name, 13, anchor="end")
    f.rect(X(a), y + 1, max(4.2 * (b - a), 4), 24, kind, r=3, dash=name.startswith("Video"))
    if 4.2 * (b - a) > len(label) * 7:
        f.text(X((a + b) / 2), y + 18, label, 12.5, anchor="middle")
    else:
        f.text(X(b) + 8, y + 18, label, 12.5)
for i, s in enumerate(("The bars use mid values of a laptop with a fast graphics chip. The camera's own processor has not been timed: it will be slower.",
                       "The app holds back whichever is early, picture or map, so that both show the same moment.",
                       "Focus is searched over five distances, one a map: a new source is at its best after 200 ms.")):
    f.text(24, 384 + 17 * i, s, 12.5, "#5b6470")
f.save()
