# SPDX-License-Identifier: CERN-OHL-S-2.0
"""small-board-power.svg, array-power.svg: from the sources to the chips (docs/boards/small-board.md "Supply", array.md 11a, power.md 2)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL


def draw(name, title, sub, ports, amps, low, small):
    f = Fig(1100, 700, title, sub)
    f.frame(20, 92, 336, 232 if small else 120, "Ports" if small else "Port of the PC build", GREY, dashed=not small)
    for i, (port, volts, rail) in enumerate(ports):
        y = 126 + 64 * i
        f.box(32, y, 180, R[rail], port, [volts], h=54), f.box(252, y, 92, R[rail], "eFuse", ["1.3 A"], h=54)
        f.power([(212, y + 27), (252, y + 27)], rail), f.power([(344, y + 27), (380, y + 27)], "5V", arrow=False)
    f.power([(380, 150), (380, 290), (416, 290)], "5V")
    f.frame(20, 346, 336, 268, "Flat cable", GREY)
    f.box(32, 384, 180, R["5V"], "5 V", [amps["5V_CAR"]]), f.box(32, 530, 180, R["2V2"], "2.3 V", [amps["2V2_CAR"]])
    f.power([(212, 402), (416, 402)], "5V"), f.power([(212, 558), (600, 558)], "2V2")
    f.box(416, 268, 124, R["5V"], "Switch", ["TPS2116:", "the carrier", "goes first"], h=156, dashed=not small)
    f.power([(540, 346), (570, 346)], "5V", arrow=False), f.power([(570, 154), (570, 346)], "5V", arrow=False)
    f.box(600, 126, 180, R["5V"], "Regulator 3.3 V", [amps["3V3"]]), f.power([(570, 154), (600, 154)], "5V")
    f.power([(780, 154), (850, 154)], "3V3"), f.box(850, 126, 230, R["3V3"], "3.3 V", ["network chip, flash, clock,", "pins of the FPGA"])
    f.power([(814, 154), (814, 250), (850, 250)], "3V3"), f.box(850, 222, 230, R["3V3"], "Regulator 2.5 V", [amps["2V5"], "pins to the network chip"])
    f.box(600, 318, 180, R["5V"], "Converter 2.3 V", ["off while the", "carrier feeds"], dashed=not small), f.power([(570, 346), (600, 346)], "5V")
    f.box(600, 456, 180, R["2V2"], "Switch", ["TPS2116:", "the carrier", "goes first"], h=130, dashed=not small)
    f.power([(690, 394), (690, 456)], "2V2"), f.text(704, 430, "2.3 V")
    f.power([(780, 521), (814, 521)], "2V2", arrow=False)
    ys = [340 + 88 * i for i in range(len(low))]
    f.power([(814, ys[0] + 38), (814, ys[-1] + 38)], "2V2", arrow=False)
    for y, (rail, head, *lines) in zip(ys, low):
        f.box(850, y, 230, R["2V2"], head, lines), f.power([(814, y + 38), (850, y + 38)], "2V2")
    f.badge(212, 384, 1), f.badge(540, 268, 1), f.badge(600, 456, 1), f.badge(780, 318, 1)
    f.badge(44, 650, 1), f.text(66, 655, "The carrier's 5 V, once above 4.3 V, turns both switches to the carrier and stops the converter.")
    f.text(32, 684, "Nothing feeds backwards: every eFuse and every switch blocks that way." + ("" if small else " Dashed: missing in the build for the camera, links in its place."), color=GREY)
    f.save(name)


draw("small-board-power", "The small board's supplies", "Amperes typical and at the peak, estimated, with the network in use. Together 0.47 A at 5 V, at the peak 0.74.",
     (("USB-C Program", "5 V", "USB"), ("USB-C Data", "5 V", "USB"), ("Laboratory terminal", "5 V; stands 12 V", "5V")),
     {"5V_CAR": "0.30 A, peak 0.49", "2V2_CAR": "0.37 A, peak 0.53", "3V3": "0.29 A, peak 0.47", "2V5": "0.07 A, peak 0.15"},
     (("1V8", "Regulator 1.8 V, quiet", "0.08 A, peak 0.09", "microphones, clock buffers"), ("1V1", "Regulator 1.1 V", "0.25 A, peak 0.40", "core of the FPGA"),
      ("1V8", "Regulator 1.8 V, USB", "0.04 A", "USB chip for the sound")), True)
draw("array-power", "The array's supplies", "Amperes typical and at the peak, estimated, with 128 microphones.",
     (("USB-C Program", "5 V; must give 1.5 A", "USB"),),
     {"5V_CAR": "0.29 A, peak 0.47", "2V2_CAR": "0.54 A, peak 0.74", "3V3": "0.29 A, peak 0.47", "2V5": "0.07 A, peak 0.15"},
     (("1V8", "Regulator 1.8 V, A", "up to 0.3 A; microphones of", "buffers 0–5, pins of the FPGA"), ("1V8", "Regulator 1.8 V, B", "up to 0.3 A; microphones of", "buffers 6–12"),
      ("1V1", "Regulator 1.1 V", "0.25 A, peak 0.40", "core of the FPGA")), False)
