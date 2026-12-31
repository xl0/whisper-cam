# SPDX-License-Identifier: CERN-OHL-S-2.0
"""start-up.svg: the order in which a microphone board comes up (docs/boards/power.md 2, small-board.md "Supply"; gateware/README.md)."""
from fig import GREY, RAIL, Fig

R = RAIL
f = Fig(1100, 640, "How a microphone board starts", "Time runs to the right, not to scale. An arrow: this has to be there first.")
ROWS = (("5 V", R["5V"], 160, 280, "rises by 0.6 V a ms, as its eFuse lets it"), ("3.3 V", R["3V3"], 220, 290, "network chip, flash, pins of the FPGA"),
        ("2.5 V", R["2V5"], 320, 350, "pins between FPGA and network chip"), ("2.3 V", R["2V2"], 320, 350, "feeds the regulators of 1.8 and 1.1 V"),
        ("1.8 V", R["1V8"], 390, 460, "microphones and their pins at the FPGA, together"), ("1.1 V, core", R["1V1"], 510, 540, "delayed on purpose: 10 kΩ and 2.2 µF"),
        ("FPGA", GREY, 570, 570, "loads its logic from the flash, then runs"), ("Microphones", GREY, 660, 660, "clock 2.4 MHz for 100 ms, then 4.8 MHz"),
        ("Network chip", GREY, 680, 680, "let out of reset 10 ms later"), ("Sound", GREY, 960, 960, "is sent"))
END, row = 1070, lambda i: 100 + 46 * i
for i, (name, color, a, b, text) in enumerate(ROWS):
    y = row(i)
    f.text(140, y + 21, name, "end", weight="bold")
    f.raw(f'<path d="M{a},{y + 30} L{b},{y} L{END},{y} L{END},{y + 30} Z" fill="{color}" fill-opacity="0.4" stroke="{color}" stroke-width="2"/>')
    f.text(max(b + 14, 640), y + 20, text)
for a, b, x in ((0, 3, 180), (1, 2, 305), (3, 4, 375), (1, 5, 490), (5, 6, 555), (6, 7, 640), (6, 8, 620), (8, 9, 940)):
    slope = (ROWS[b][3] - ROWS[b][2]) / 2                       # the arrow ends on the edge of the bar, half way up
    f.line([(x, row(a) + 30), (x, row(b) + 15), (ROWS[b][2] + slope - 2, row(b) + 15)], on_blocks=True)
f.text(30, 594, "The FPGA needs its 3.3 V before its core; clock buffers need their 1.8 V to rise by 0.1 V a ms or more; the network chip must stay in reset", color=GREY)
f.text(30, 614, "until its 2.5 V is there. In the camera the carrier gives 5 V and 2.3 V together, and the rest is the same.", color=GREY)
f.save("start-up")
