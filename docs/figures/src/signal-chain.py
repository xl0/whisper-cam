# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Rates: gateware/README.md, docs/research/architecture-options.md 2.1, host/README.md."""
from wcfig import Fig

f = Fig("signal-chain", 560, "From sound to picture, with the data rate at each step")
f.text(24, 34, "From sound to picture, with the data rate at each step", 17, bold=True)
f.text(560, 62, "128 microphones", 13, "#5b6470", "middle", bold=True)
f.text(690, 62, "208 microphones", 13, "#5b6470", "middle", bold=True)
STEPS = [
    ("sound", ["Microphones", "one bit each, 4.8 million times a second"], "614 Mbit/s", "998 Mbit/s", ""),
    ("digital", ["FPGA: two filters", "16-bit samples, 240,000 a second, flat to 100 kHz"], "492 Mbit/s", "799 Mbit/s", ""),
    ("digital", ["Gigabit Ethernet", "UDP packets, time-stamped"], "527 Mbit/s", "858 Mbit/s", "limit 1000 Mbit/s"),
    ("compute", ["Computer, CPU: spectra", "512 samples: steps of 469 Hz; 20 spectra in 40 ms"], "", "", ""),
    ("compute", ["Computer, GPU: beams", "listens in every direction, in every step of frequency"], "52 G mult/s", "67 G mult/s", "2 to 100 kHz"),
    ("compute", ["Two maps, 25 times a second", "one for levels, one sharpened to tell sources apart"], "", "", ""),
    ("compute", ["List of sources", "direction, level, distance, reflection or not"], "", "", ""),
]
y = 74
for i, (kind, lines, a, b, note) in enumerate(STEPS):
    f.box(24, y, 440, 50, lines, kind)
    f.text(560, y + 30, a, 14.5, anchor="middle")
    f.text(690, y + 30, b, 14.5, anchor="middle")
    f.text(856, y + 30, note, 12, "#5b6470", "end")
    if i < len(STEPS) - 1:
        f.arrow([(244, y + 50), (244, y + 66)])
    y += 66
f.text(24, y + 14, "Calculated and simulated. The multiplications count the two-stage method; no processor of the camera has run it yet.", 12.5, "#5b6470")
f.save()
