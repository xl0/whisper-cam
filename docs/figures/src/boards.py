# SPDX-License-Identifier: CERN-OHL-S-2.0
"""boards.svg: the ways to use a microphone board (ARCHITECTURE.md 6)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL
f = Fig(1100, 610, "Three ways to use a microphone board", "Supply, sound and programming each have a way in every use.")
ROWS = (
    (96, "In the camera", "Array, or", "small board", "Carrier", ["with the computer"], False,
     (("2V2", "supply: 5 V and 2.3 V"), (None, "sound: Ethernet, 4 pairs"), (None, "programming: JTAG")), "one flat cable, 40 ways"),
    (262, "At a PC", "Array, or", "small board", "Any PC", ["network and USB"], False,
     (("USB", "supply: 5 V"), (None, "programming: USB"), (None, "sound: Ethernet")), ""),
    (428, "At a phone or PC, one cable", "Small board", "", "Phone or PC", ["USB, 0.5 A"], True,
     (("USB", "supply: 5 V"), (None, "sound: USB, 123 Mbit/s")), ""))
for y, title, a, b, other, sub, planned, lines, cable in ROWS:
    f.frame(20, y, 1060, 152, title, dashed=planned)
    f.box(40, y + 46, 230, R["1V1"], a + (" " + b if b else ""), ["microphones, FPGA,", "network chip"], h=92)
    f.box(830, y + 46, 230, R["VM"] if y < 100 else GREY, other, sub, h=92)
    for i, (rail, text) in enumerate(lines):
        yy = y + 64 + 30 * i if len(lines) == 3 else y + 78 + 36 * i
        if rail:
            f.power([(830, yy), (270, yy)], rail)
        else:
            f.signal([(270, yy), (830, yy)], both="programming" in text, dashed=planned)
        f.text(292, yy - 8, text)
    if cable:
        f.text(810, y + 26, cable, "end", color=GREY)
f.texts(560, 262 + 56, ["port \u201cProgram\u201d", "port \u201cProgram\u201d", "network jack"], step=30, color=GREY)
f.texts(560, 428 + 70, ["port \u201cData\u201d", "port \u201cData\u201d; not written yet"], step=36, color=GREY)
f.save("boards")
