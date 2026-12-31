# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Sources: docs/ARCHITECTURE.md "Noise"; packets a second: gateware/README.md; line rate and charger: docs/research/device.md 5."""
from math import log10

from wcfig import KIND, Fig

f = Fig("noise-map", 540, "What inside the camera makes which frequency")
f.text(24, 34, "What inside the camera makes which frequency", 17, bold=True)
X = lambda khz: 250 + 598 * (log10(khz) + 0) / 4        # 1 kHz to 10 MHz
T, B = 62, 470
f.rect(X(2), T, X(100) - X(2), B - T, "sound", r=0, fill="#e6f0fa", width=0)
f.text((X(2) + X(100)) / 2, T + 18, "heard: 2 to 100 kHz", 13, KIND["sound"][1], "middle", bold=True)
for k, s in ((1, "1 kHz"), (10, "10 kHz"), (100, "100 kHz"), (1000, "1 MHz"), (10000, "10 MHz")):
    f.line([(X(k), T), (X(k), B)], "#cfcabf", 1)
    f.text(X(k), B + 18, s, 12.5, "#5b6470", "middle")
ROWS = [
    ("Graphics load, 25 maps a second", [(1, 3, "bad", "overtones")]),
    ("USB, 8 kHz rhythm", [(7.6, 8.4, "bad", "8")]),
    ("Network packets", [(10.4, 11.4, "bad", "10.9"), (46, 50, "bad", "48"), (77, 83, "bad", "80")]),
    ("USB-C charger, seen elsewhere", [(22, 36, "bad", "22 to 36")]),
    ("Screen, line rate", [(49, 53, "bad", "51")]),
    ("Screen, backlight", [(1, 100, "plain", "not published: to be measured")]),
    ("Converter that skips pulses", [(1, 900, "none", "anywhere: therefore none is allowed to")]),
    ("Three converters, one clock", [(890, 940, "digital", "914 kHz")]),
    ("Converter for the array", [(2160, 2640, "digital", "2.4 MHz")]),
    ("Clock of the microphones", [(4650, 4950, "digital", "4.8 MHz")]),
]
for i, (name, spans) in enumerate(ROWS):
    y = T + 34 + 37 * i
    f.text(238, y + 16, name, 13, anchor="end")
    for a, b, kind, label in spans:
        w = max(X(b) - X(a), 5)
        if kind == "none":
            f.rect(X(a), y + 2, w, 20, "bad", r=3, dash=True, fill="none")
            f.text(X(a) + w / 2, y + 16, label, 12.5, anchor="middle")
            continue
        f.rect(X(a), y + 2, w, 20, kind, r=3, dash=name.endswith("backlight"))
        if w > len(label) * 7:
            f.text(X(a) + w / 2, y + 16, label, 12.5, anchor="middle")
        elif label in ("2.4 MHz", "80"):
            f.text(X(a) + w + 5, y + 16, label, 12.5)
        else:
            f.text(X(a) - 5, y + 16, label, 12.5, anchor="end")
f.text(24, 512, "Network packets: 10,900 a second with 32 microphones, 48,000 with 128, 80,000 with 208. Green: outside the band heard, by design.", 12.5, "#5b6470")
f.text(24, 528, "Red: inside it, to be kept from the microphones' supply and measured.", 12.5, "#5b6470")
f.save()
