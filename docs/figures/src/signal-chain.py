# SPDX-License-Identifier: CERN-OHL-S-2.0
"""signal-chain.svg (ARCHITECTURE.md 3). Rates: gateware/README.md, docs/research/architecture-options.md 2.1, host/README.md."""
from fig import FG, GREY, RAIL, Fig, light

R = RAIL
f = Fig(1100, 760, "From sound to picture", "What each step does, and how much data leaves it: with 128 and with 208 microphones.")
STEPS = ((R["1V8"], "Microphones", "single bits, 4.8 million a second", (614, 998)),
         (R["1V1"], "FPGA: two filters", "16-bit samples, 240,000 a second, flat to 100 kHz", (492, 799)),
         (R["3V3"], "Gigabit Ethernet", "UDP packets with a time stamp", (527, 858)),
         (R["VM"], "Computer, CPU: spectra", "512 samples each: steps of 469 Hz", "20 spectra from 40 ms of sound"),
         (R["VM"], "Computer, GPU: beams", "listens in every direction, at every frequency", "52 billion multiplications a second, 67 with 208 (2 to 100 kHz)"),
         (R["VM"], "Two maps, 25 times a second", "one for levels, one sharpened to tell sources apart", "drawn over the video"),
         (R["VM"], "List of sources", "direction, level, distance, reflection or not", "beside the picture"))
PX = 0.42                                                      # a Mbit/s
for i, (color, title, sub, out) in enumerate(STEPS):
    y = 122 + 82 * i
    f.box(30, y, 440, color, title, [sub])
    if i:
        f.signal([(250, y - 25), (250, y)])
    if isinstance(out, str):
        f.text(500, y + 34, out)
        continue
    for k, (rate, shade) in enumerate(zip(out, (0.55, 0.3))):
        f.raw(f'<rect x="500" y="{y + 4 + 26 * k}" width="{rate * PX:.0f}" height="22" rx="3" fill="{color}" fill-opacity="{shade}" stroke="none"/>')
        f.text(510, y + 20 + 26 * k, f"{rate} Mbit/s with {(128, 208)[k]}")
x = 500 + 1000 * PX
f.guide([(x, 112), (x, 352)], FG, 2, "6 5", 0.8)
f.texts(x + 10, 300, ["the most that one", "network cable", "carries: 1000"], color=GREY)
f.legend(30, 718, [("1V8", "microphones"), ("1V1", "FPGA"), ("3V3", "network"), ("VM", "computer")], step=150)
f.text(640, 718, "Calculated and simulated; not yet run on the camera's computer.", size=14, color=GREY)
f.save("signal-chain")
