# SPDX-License-Identifier: CERN-OHL-S-2.0
"""small-board-overview.svg, array-overview.svg: what is on a microphone board and what is plugged where (docs/boards/small-board.md, array.md)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL


def draw(name, title, sub, frame, mics, buffers, small):
    f = Fig(1100, 640, title, sub)
    bottom = 606
    f.frame(174, 92, 722, bottom - 92, frame, fill=PANEL)
    f.box(24, 206, 118, GREY, "Sound", ["2–100 kHz"]), f.signal([(142, 234), (190, 234)])
    f.box(190, 132, 150, R["1V8"], *mics, h=204)
    f.box(190, 392, 150, R["1V8"], *buffers), f.signal([(265, 392), (265, 336)], clock=True), f.text(275, 368, "4.8 MHz")
    f.box(430, 132, 110, R["1V1"], "FPGA", ["reads,", "filters,", "makes", "packets"], h=317)
    f.signal([(340, 234), (430, 234)]), f.text(385, 225, "bits", "middle"), f.signal([(430, 420), (340, 420)], clock=True)
    f.box(430, 488, 110, R["3V3"], "Flash", ["holds the", "FPGA's logic"] ), f.signal([(485, 488), (485, 449)], both=True)
    later = not small
    f.box(600, 132, 140, R["3V3"], "Network chip", ["transformer"], h=108), f.signal([(540, 186), (600, 186)], both=True)
    f.box(600, 258, 140, R["3V3"], "Buffer", []), f.signal([(600, 277), (540, 277)], both=True)
    if small:
        f.box(600, 320, 140, R["3V3"], "USB chip", ["for the sound"], dashed=True), f.signal([(540, 348), (600, 348)], both=True, dashed=True)
    y = 406 if small else 350
    f.box(600, y, 140, R["USB"], "USB chip", ["to program"], dashed=later), f.signal([(600, y + 28), (540, y + 28)], both=True, dashed=later)
    rows = [(132, 38, "Jack", [], GREY, "PC", ["network cable"], ((151, 151, True),), later),
            (188, 114, "Flat cable", ["5 and", "2.3 V in"], R["5V"], "Carrier", ["in the camera"], ((216, 216, True), (277, 277, True)), False)]
    if small:
        rows += [(320, 57, "USB-C", ["Data"], R["USB"], "Phone or PC", ["sound, supply"], ((348, 348, True),), "signal")]
    rows += [(y, 57, "USB-C", ["Program"], R["USB"], "PC", ["program, supply"], ((y + 28, y + 28, True),), later)]
    if small:
        rows += [(488, 57, "Terminal", ["5 V"], R["5V"], "Laboratory", ["quiet supply"], (), False)]
    for y, h, plug, what, color, other, use, lines, dashed in rows:
        f.box(790, y, 106, color, plug, what, h=h, dashed=dashed is True)
        f.box(950, y + (h - 57) / 2, 130, GREY, other, use, h=57)
        for a, b, both in lines:
            f.signal([(740, a), (790, b)], both=both, dashed=bool(dashed))
        mid = y + h / 2
        if lines:
            f.signal([(896, mid), (950, mid)], both=True, dashed=bool(dashed))
        else:
            f.power([(950, mid), (896, mid)], "5V")
    f.box(600, 488, 140, R["5V"], "Supplies", ["carrier first,", "else any port" if small else "else the USB port"])
    if small:
        f.power([(790, 516), (740, 516)], "5V")
    f.text(24, bottom - 92, "Dashed:", weight="bold")
    f.texts(24, bottom - 73, ["logic in the", "FPGA is not", "written yet"] if small else ["only in the", "build that runs", "at a PC"])
    f.save(name)


draw("small-board-overview", "The small board: what is on it, what is plugged where", "Any plug on the right can feed it; jack and flat cable are never used together.",
     "Small board, 94 x 155.5 mm", ("32 microphones", ["round a hole", "for a camera,", "16 lines"]), ("2 clock buffers", ["8 clock nets"]), True)
draw("array-overview", "The array: what is on it, what is plugged where", "In the camera only the flat cable is used. The build for the PC has two plugs more.",
     "Array, 145 x 184.5 mm", ("Microphones", ["208 places,", "128 fitted first,", "104 lines"]), ("13 clock buffers", ["52 clock nets"]), False)
