# SPDX-License-Identifier: CERN-OHL-S-2.0
"""noise-map.svg: ARCHITECTURE.md 9; packets a second: gateware/README.md; line rate and charger: docs/research/device.md 5."""
from math import log10

from fig import GREEN, GREY, RED, TEAL, Fig, light

f = Fig(1100, 640, "What inside the camera makes which frequency", "Red would be heard like sound, and has to be kept from the microphones. Green lies outside by design.")
X, T, B = (lambda khz: 310 + 740 * log10(khz) / 4), 96, 560                                 # 1 kHz to 10 MHz
f.ground.append(f'<rect x="{X(2):.0f}" y="{T}" width="{X(100) - X(2):.0f}" height="{B - T}" fill="{TEAL}" fill-opacity="0.13" stroke="none"/>')
f.text((X(2) + X(100)) / 2, T + 22, "what the microphones hear: 2 to 100 kHz", "middle", weight="bold", color=light(TEAL))
for k, s in ((1, "1 kHz"), (10, "10 kHz"), (100, "100 kHz"), (1000, "1 MHz"), (10000, "10 MHz")):
    f.guide([(X(k), T + (34 if k in (10,) else 0)), (X(k), B)])
    f.text(X(k), B + 22, s, "middle", color=GREY)
for i, (name, spans) in enumerate((
        ("Graphics chip, 25 maps a second", [(1, 3, RED, "overtones", "r")]), ("USB, a rhythm of 8 kHz", [(7.6, 8.4, RED, "8", "l")]),
        ("Network packets", [(10.4, 11.4, RED, "11", "l"), (46, 50, RED, "48", "l"), (77, 83, RED, "80", "r")]),
        ("USB-C charger, as seen in the reference", [(22, 36, RED, "22 to 36", "l")]), ("Screen, its lines", [(49, 53, RED, "51", "l")]),
        ("Screen, its light", [(1, 100, GREY, "not published: to be measured", "in")]),
        ("A converter that skips pulses", [(1, 900, GREY, "anywhere, so none is allowed to", "in")]),
        ("Three large converters, one clock", [(890, 940, GREEN, "914 kHz", "l")]), ("Converter for the array", [(2160, 2640, GREEN, "2.4 MHz", "r")]),
        ("Clock of the microphones", [(4650, 4950, GREEN, "4.8 MHz", "l")]))):
    y = T + 42 + 41 * i
    f.text(294, y + 18, name, "end")
    for a, b, color, label, side in spans:
        w = max(X(b) - X(a), 6)
        dash = ' stroke-dasharray="7 5"' if side == "in" else ""
        f.raw(f'<rect x="{X(a):.1f}" y="{y}" width="{w:.1f}" height="26" rx="3" fill="{color}" fill-opacity="{0.15 if dash else 0.75}" stroke="{color}" stroke-width="2"{dash}/>')
        at, anchor = {"l": (X(a) - 8, "end"), "r": (X(a) + w + 8, "start"), "in": (X(a) + w / 2, "middle")}[side]
        f.text(at, y + 18, label, anchor)
f.text(30, 620, "Network packets: 10,900 a second with 32 microphones, 48,000 with 128, 80,000 with 208.", color=GREY)
f.save("noise-map")
