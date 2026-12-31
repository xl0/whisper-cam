# SPDX-License-Identifier: CERN-OHL-S-2.0
"""small-board-signals.svg, array-signals.svg: every bus of a microphone board (docs/boards/small-board.md, array.md 2 to 6, array-link.md)."""
from fig import GREY, RAIL, Fig

R = RAIL


def draw(name, title, sub, mics, lines, clocks, nets, small):
    f = Fig(1100, 730, title, sub)
    pc = not small                                              # the array has jack and port only in the build for the PC
    f.box(390, 100, 110, R["1V1"], "FPGA", h=570)

    def bus(x0, x1, y, text, sub="", both=False, clock=False, dashed=False):
        f.signal([(x0, y), (x1, y)], both=both, clock=clock, dashed=dashed)
        f.text((x0 + x1) / 2, y - 8, text, "middle")
        if sub:
            f.text((x0 + x1) / 2, y + 19, sub, "middle", color=GREY)
    f.box(30, 100, 160, R["1V8"], *mics, h=76), bus(190, 390, 138, lines, "9.6 Mbit/s each, 1.8 V")
    f.box(30, 236, 160, R["1V8"], *clocks[:2]), bus(390, 190, 264, clocks[2], "4.8 MHz, 1.8 V", clock=True)
    f.signal([(60, 236), (60, 176)], clock=True), f.text(72, 212, nets)
    f.box(30, 350, 160, R["3V3"], "Oscillator"), bus(190, 390, 369, "24 MHz", "3.3 V", clock=True)
    f.box(30, 446, 160, R["3V3"], "Flash"), bus(190, 390, 465, "SPI, 4 wires", "3.3 V", both=True)
    f.box(30, 542, 160, GREY, "Light"), bus(390, 190, 561, "on: sound is sent")

    f.box(690, 100, 150, R["3V3"], "Network chip", ["and transformer"], h=170)
    bus(500, 690, 130, "RGMII, 12 wires", "125 MHz, 2.5 V", both=True), bus(690, 500, 192, "125 MHz", clock=True), bus(500, 690, 246, "control, 3 wires", both=True)
    f.box(970, 100, 110, GREY, "Jack", dashed=pc), bus(840, 970, 119, "4 pairs", "1 Gbit/s", both=True, dashed=pc)
    f.box(970, 200, 110, R["5V"], "Flat", ["cable"], h=258), bus(840, 970, 234, "4 pairs", "1 Gbit/s", both=True)
    f.box(690, 296, 150, R["3V3"], "Buffer"), bus(500, 690, 315, "JTAG, 4 wires", "3.3 V", both=True), bus(840, 970, 315, "JTAG + 1", both=True)
    bus(500, 970, 372, "2 spare wires, time mark", "3.3 V")
    f.box(690, 412, 150, R["3V3"], "Temperature"), bus(840, 970, 431, "I2C", both=True)
    if small:
        f.box(690, 480, 150, R["1V8"], "USB chip", ["for the sound"], h=76)
        bus(690, 500, 502, "60 MHz", clock=True), bus(500, 690, 536, "ULPI, 12 wires", "1.8 V", both=True, dashed=True)
        f.box(970, 480, 110, R["USB"], "USB-C", ["Data"], h=76), bus(840, 970, 518, "480 Mbit/s", both=True, dashed=True)
    f.box(690, 588, 150, R["USB"], "USB chip", ["to program"], h=82, dashed=pc), f.box(970, 588, 110, R["USB"], "USB-C", ["Program"], h=82, dashed=pc)
    bus(500, 690, 606, "JTAG, 4 wires", both=True, dashed=pc), bus(500, 690, 648, "serial line", "3.3 V", both=True, dashed=pc), bus(840, 970, 629, "480 Mbit/s", both=True, dashed=pc)
    f.legend(30, 706, [("signal", "data"), ("clock", "clock"), ("option", "logic in the FPGA not written yet" if small else "only in the build for the PC")], step=110)
    f.save(name)


draw("small-board-signals", "The small board's signals", "Number of wires, speed, level.", ("Microphones", ["32, two on a line"]), "16 lines", ("2 buffers", ["LMK1C1104"], "2 lines"),
     "8 clock nets", True)
draw("array-signals", "The array's signals", "Number of wires, speed, level, with all 208 places fitted.", ("Microphones", ["208, two on a line"]), "104 lines", ("13 buffers", ["LMK1C1104"], "13 lines"),
     "52 clock nets", False)
