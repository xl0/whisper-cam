# SPDX-License-Identifier: CERN-OHL-S-2.0
"""power-tree.svg: the camera's power from the sources to the loads (docs/boards/power.md 1 to 3; watts: docs/research/device.md 2.1)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL
f = Fig(1100, 800, "Power: from the sources to the loads", "Typical and peak values, estimated for 128 microphones. All together 13 W, at the peak 25 W.")
f.frame(20, 92, 200, 292, "Sources", GREY)
for y, name, sub, limit, rail in ((126, "Battery A", "NP-F550, 6 to 8.4 V", "5 A", "BUS"), (212, "Battery B", "NP-F550, 6 to 8.4 V", "5 A", "BUS"), (298, "USB-C", "9 V from a charger", "3 A", "USB")):
    f.box(32, y, 176, R[rail], name, [sub])
    f.box(248, y, 90, R[rail], "eFuse", [limit])
    f.power([(208, y + 28), (248, y + 28)], rail)
    f.power([(338, y + 28), (380, y + 28)], "BUS", arrow=False)
f.power([(380, 140), (380, 713)], "BUS", arrow=False, width=9)
f.text(400, 262, "bus, 6 to 9.5 V", weight="bold"), f.texts(400, 282, ["the highest source feeds,", "none is fed backwards"], color=GREY)
for y, name, amps, fused in ((126, "Converter 4.1 V", "1.3 A, peak 3", "VM"), (326, "Converter 5 V", "1.6 A, peak 2.5", "5V"), (684, "Converter 3.3 V", "0.3 A, peak 1.5", None)):
    f.box(420, y, 170, R["BUS"], name, [amps]), f.power([(380, y + 28), (420, y + 28)], "BUS")
    if fused:
        f.box(630, y, 90, R[fused], "eFuse", ["4.4 A"]), f.power([(590, y + 28), (630, y + 28)], fused)
f.power([(720, 154), (800, 154)], "VM"), f.box(800, 126, 270, R["VM"], "Computer module", ["5.0 W, peak 12"])
f.power([(720, 354), (760, 354)], "5V", arrow=False), f.power([(760, 251), (760, 509)], "5V", arrow=False)
for y, name, watts in ((222, "Screen", "3.0 W, peak 4.0"), (298, "USB camera, in place of the head", "1.0 W, peak 1.5"), (374, "Key board, touch, spare port", "little")):
    f.box(800, y, 270, R["5V"], name, [watts]), f.power([(760, y + 28), (800, y + 28)], "5V")
f.frame(786, 442, 298, 196, "Array: 1.5 W, peak 2.1", fill=PANEL)
f.box(800, 480, 270, R["5V"], "Linear regulator 3.3 V", ["network chip, flash; 2.5 V from it"]), f.power([(760, 508), (800, 508)], "5V")
f.box(800, 566, 270, R["2V2"], "Linear regulators 1.8 and 1.1 V", ["microphones; core of the FPGA"])
f.box(590, 566, 130, R["5V"], "Converter", ["2.3 V"]), f.power([(675, 383), (675, 566)], "5V"), f.power([(720, 594), (800, 594)], "2V2")
f.box(800, 684, 270, R["3V3"], "Wi-Fi card, camera head", ["switched on by the computer"]), f.power([(590, 712), (800, 712)], "3V3")
f.box(32, 440, 306, R["BUS"], "Small regulator 3.3 V", ["from all three sources by diodes"]), f.power([(120, 384), (120, 440)], "BUS")
f.box(32, 540, 306, R["3V3"], "Power controller", ["reads currents, switches the eFuses", "and converters, gives them one clock"]), f.power([(120, 497), (120, 540)], "3V3")
f.text(32, 652, "Live when?", weight="bold")
f.texts(32, 674, ["Always: small regulator and controller,", "30 µA from each battery.", "After the power key: bus, 5 V, and 0.1 s", "later 4.1 V. Off: 4.1 and 5 V together,", "when the computer has shut down."])
f.legend(420, 778, [("BUS", "6 to 9.5 V"), ("VM", "4.1 V"), ("5V", "5 V"), ("3V3", "3.3 V"), ("2V2", "2.3 V")], step=125)
f.save("power-tree")
