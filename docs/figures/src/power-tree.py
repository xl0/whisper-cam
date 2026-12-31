# SPDX-License-Identifier: CERN-OHL-S-2.0
"""docs/boards/power.md 1 to 3."""
from wcfig import Fig

f = Fig("power-tree", 470, "Power: from the sources to the loads")
f.text(24, 34, "Power: from the sources to the loads", 17, bold=True)
for y, name, sub, fuse in ((70, "Battery A", "NP-F550, 6 to 8.4 V", "limit 5 A"), (140, "Battery B", "NP-F550, 6 to 8.4 V", "limit 5 A"), (210, "USB-C", "9 V from a charger", "limit 3 A")):
    f.box(24, y, 160, 54, [name, sub], "power")
    f.box(210, y, 84, 54, ["eFuse", fuse], "bad")
    f.arrow([(184, y + 27), (210, y + 27)])
    f.line([(294, y + 27), (318, y + 27)])
f.line([(318, 97), (318, 359)], width=4)
f.text(312, 82, "bus, 6 to 9.5 V: the highest source feeds", 13, "#5b6470")
for y, v, amps, fuse, load, sub in ((97, "4.1 V", "1.3 A, peak 3", True, "Computer module", ""), (200, "5 V", "1.6 A, peak 2.5", True, "Screen, camera, USB, array", ""), (332, "3.3 V", "0.1 A, peak 1", False, "Wi-Fi card", "")):
    f.arrow([(318, y + 27), (350, y + 27)])
    f.box(350, y, 124, 54, [f"Converter {v}", amps], "power", size=13.5)
    if fuse:
        f.arrow([(474, y + 27), (500, y + 27)])
        f.box(500, y, 84, 54, ["eFuse", "limit 4.4 A"], "bad", size=13)
    f.arrow([(584 if fuse else 474, y + 27), (640, y + 27)])
    f.box(640, y, 216, 54, [load], "plain", size=13.5)
f.arrow([(612, 227), (612, 293), (640, 293)])
f.box(640, 266, 100, 54, ["2.3 V", "converter"], "power", size=13.5)
f.arrow([(740, 293), (764, 293)])
f.box(764, 266, 92, 54, ["Array"], "plain", size=13.5)
f.box(24, 346, 236, 66, ["Small controller, always on", "button, currents, shutdown,", "one clock for the converters"], "digital", size=13.5)
f.arrow([(260, 402), (412, 402), (412, 386)], dash=True)
f.text(24, 438, "All three converters run on one clock of 914 kHz, so that they cannot beat against each other in the band the microphones hear.", 12.5, "#5b6470")
f.text(24, 455, "On the array board only linear regulators follow: 3.3, 2.5, 1.8 and 1.1 V.", 12.5, "#5b6470")
f.save()
