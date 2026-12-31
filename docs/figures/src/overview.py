# SPDX-License-Identifier: CERN-OHL-S-2.0
"""overview.svg: the camera's parts and what crosses between its boards (ARCHITECTURE.md 1). Numbers in discs: REQUIREMENTS.md 14."""
from fig import GREY, PANEL, RAIL, Fig

f = Fig(1100, 858, "The camera in one picture", "Sound and light come in on the left; the picture with the map goes to the screen on the right.")
R = RAIL
f.box(30, 257, 140, GREY, "Sound", ["2 to 100 kHz"])
f.box(30, 121, 140, GREY, "Light")
f.box(244, 112, 272, R["5V"], "Video camera", ["in the middle of the array, USB"])
f.signal([(170, 140), (244, 140)]), f.signal([(170, 286), (244, 286)])
f.signal([(516, 160), (656, 160)])

f.frame(230, 200, 300, 400, "Array", fill=PANEL)
f.box(244, 238, 272, R["1V8"], "Microphones", ["208 places, 128 fitted first,", "on a disc of 132 mm"])
f.box(244, 340, 272, R["1V1"], "FPGA", ["reads all at the same instant,", "filters, makes network packets"])
f.box(244, 442, 272, R["3V3"], "Network chip", ["gigabit Ethernet"])
f.box(244, 525, 272, R["2V2"], "Linear regulators", ["nothing on this board switches"])
f.signal([(380, 314), (380, 340)]), f.signal([(380, 416), (380, 442)])

f.frame(536, 200, 98, 400, "flat cable", GREY, dashed=True)
f.signal([(516, 470), (606, 470), (606, 238), (656, 238)], both=True), f.text(544, 462, "sound")
f.power([(656, 541), (516, 541)], "5V"), f.power([(656, 566), (516, 566)], "2V2")
f.text(585, 531, "5 V", "middle"), f.text(585, 587, "2.3 V", "middle")

f.frame(640, 100, 230, 726, "Carrier", fill=PANEL)
f.box(656, 138, 198, R["VM"], "Computer module", ["Radxa CM5, RK3588S2:", "finds the sources, draws", "the map over the video,", "keeps the files"], h=130)
f.box(656, 306, 92, R["5V"], "USB hub", align="middle"), f.box(762, 306, 92, R["3V3"], "Wi-Fi", align="middle")
f.signal([(702, 268), (702, 306)], both=True), f.signal([(808, 268), (808, 306)], both=True)
f.box(656, 410, 198, R["3V3"], "Power controller", ["always on"])
f.box(656, 525, 198, R["BUS"], "Converters", ["4.1, 5, 3.3 and 2.3 V"])
f.box(656, 628, 198, R["BUS"], "eFuses", ["The source with the", "highest voltage feeds.", "None is fed backwards."], h=180)
f.signal([(755, 467), (755, 525)]), f.text(766, 502, "on, off")
f.power([(755, 628), (755, 582)], "BUS"), f.text(770, 612, "6 to 9.5 V")

f.box(900, 142, 170, R["5V"], "Screen", ["8 inch, 1280 x 800"]), f.signal([(854, 170), (900, 170)])
f.box(900, 306, 170, GREY, "Phone, by Wi-Fi", dashed=True), f.signal([(854, 325), (900, 325)], both=True, dashed=True)
f.box(900, 372, 170, R["5V"], "Key board", ["15 keys, 2 knobs"]), f.signal([(900, 388), (702, 388), (702, 344)])
f.box(900, 468, 170, R["5V"], "Grip boards", ["trigger, stick"]), f.signal([(985, 468), (985, 429)])
for y, name, sub, rail in ((620, "Battery A", "NP-F550", "BUS"), (690, "Battery B", "NP-F550", "BUS"), (760, "USB-C socket", "9 V charger", "USB")):
    f.box(900, y, 170, R[rail], name, [sub]), f.power([(900, y + 28), (854, y + 28)], rail)

f.text(30, 640, "Colour of a block: the supply that feeds it", weight="bold")
f.legend(30, 668, [("BUS", "batteries, bus"), ("VM", "4.1 V"), ("5V", "5 V"), ("USB", "USB")], down=24)
f.legend(200, 668, [("3V3", "3.3 V"), ("2V2", "2.3 V"), ("1V8", "1.8 V"), ("1V1", "1.1 V")], down=24)
f.legend(30, 772, [("signal", "data"), ("option", "optional")], step=170)
f.text(340, 640, "Open questions", weight="bold")
for i, (n, t) in enumerate(((1, "How weak a sound is heard?"), (3, "Live map: 10 kHz or full band?"), (4, "Which control on which grip?"), (5, "Best hole, best thickness?"), (6, "How late may the picture be?"))):
    f.badge(352, 663 + 30 * i, n), f.text(372, 668 + 30 * i, t)
for x, y, n in ((516, 238, 1), (488, 238, 5), (854, 138, 3), (1070, 468, 4), (1070, 142, 6)):
    f.badge(x, y, n)
f.save("overview")
