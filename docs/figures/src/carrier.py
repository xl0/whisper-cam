# SPDX-License-Identifier: CERN-OHL-S-2.0
"""carrier-overview.svg, carrier-power.svg, carrier-signals.svg (docs/boards/carrier.md, power.md 3 and 5)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL

# ---------------------------------------------------------------- what is on it, what is plugged where
f = Fig(1100, 640, "The carrier: what is on it, what is plugged where", "The computer is a bought module in a socket; the carrier gives it power and plugs.")
f.frame(170, 92, 760, 520, "Carrier, 172 x 82 mm", fill=PANEL)
for y, h, plug, name, color, other, what, rail in (
        (132, 57, "J1", "XH 8", R["BUS"], "Contacts", ["two batteries"], "BUS"), (222, 90, "J2", "GH 10", R["USB"], "Port board", ["USB-C socket"], "USB"),
        (376, 57, "J10", "GH 5", GREY, "Power key", ["and its light"], None), (500, 76, "J8", "flat, 40", R["5V"], "Array", ["or small board"], None)):
    f.box(170, y, 84, color, plug, [name], h=h), f.box(20, y + h / 2 - 28.5, 124, GREY, other, what)
    mid = y + h / 2
    f.power([(144, mid), (170, mid)], rail) if rail else f.signal([(144, mid), (170, mid)], arrow=False)
f.box(300, 132, 150, R["BUS"], "3 eFuses", ["one a source"], h=120), f.power([(254, 160), (300, 160)], "BUS"), f.power([(254, 236), (300, 236)], "USB")
f.box(300, 306, 150, R["BUS"], "Converters", ["and 2 eFuses"]), f.power([(375, 252), (375, 306)], "BUS")
f.box(300, 400, 150, R["3V3"], "Controller", ["always on"]), f.signal([(375, 400), (375, 363)]), f.signal([(254, 414), (300, 414)], both=True)
f.box(300, 510, 150, GREY, "Transformer"), f.signal([(254, 529), (300, 529)], both=True), f.signal([(450, 529), (530, 529)], both=True)
f.text(274, 516, "net"), f.signal([(254, 565), (530, 565)], both=True), f.text(274, 585, "JTAG, time mark")
f.box(530, 132, 130, R["VM"], "Computer", ["module:", "Radxa CM5,", "later one", "of our own"], h=452)
f.power([(450, 334), (530, 334)], "VM"), f.text(490, 322, "4.1 V", "middle"), f.signal([(450, 428), (530, 428)], both=True)
f.signal([(254, 280), (530, 280)], both=True), f.text(520, 271, "USB data", "end")
f.box(716, 262, 90, R["5V"], "USB hub", ["4 ports"], h=150), f.signal([(660, 337), (716, 337)], both=True)
for y, plug, name, color, other, _, x in ((122, "J3", "HDMI", R["5V"], "Screen", ["picture"], 660), (171, "J13", "flat, 22", R["3V3"], "Camera head", ["MIPI"], 660),
                                             (220, "J6", "GH 4", R["5V"], "USB camera", ["its own port"], 660),
                                             (269, "J4", "GH 6", R["5V"], "Screen", ["5 V, touch"], 806), (318, "J7", "GH 4", R["5V"], "Key board", [], 806),
                                             (367, "J9", "GH 4", R["5V"], "Spare", ["e.g. sound"], 806)):
    f.box(856, y, 74, color, plug, h=38), f.box(956, y, 130, GREY, other, h=38)
    f.signal([(x, y + 19), (856, y + 19)], both=plug != "J3"), f.signal([(930, y + 19), (956, y + 19)], arrow=False)
for y, name, what in ((436, "Wi-Fi card", ["M.2 socket"]), (510, "microSD, clock", ["with a coin cell"])):
    f.box(716, y, 160, R["3V3"], name, what), f.signal([(660, y + 28), (716, y + 28)], both=True)
f.box(956, 440, 130, GREY, "Phone", h=50, dashed=True), f.signal([(876, 464), (956, 464)], both=True, dashed=True)
f.save("carrier-overview")

# ---------------------------------------------------------------- power
f = Fig(1100, 820, "The carrier's supplies", "Amperes typical and at the peak, estimated, with 128 microphones. eFuse: TPS259470A. Converter: TPS54620, 914 kHz.")
for y, name, sub, limit, on, rail in ((104, "Battery A", ["6 to 8.4 V", "fuse 7 A at it"], "5.0 A", ["on 6.5 V, off 5.9"], "BUS"), (204, "Battery B", ["6 to 8.4 V", "fuse 7 A at it"], "5.0 A", ["on 6.5 V, off 5.9"], "BUS"),
                                      (304, "USB-C", ["9 V, 2 A or more", "clamp 16 V"], "3.0 A", ["on 7.9 V, off 7.2,", "off above 10.9"], "USB")):
    h = 76
    f.box(24, y, 156, R[rail], name, sub), f.box(214, y, 160, R[rail], "eFuse " + limit, on, h=h)
    f.power([(180, y + 38), (214, y + 38)], rail), f.power([(374, y + 38), (404, y + 38)], "BUS", arrow=False)
f.power([(404, 132), (404, 676)], "BUS", arrow=False, width=9)
f.text(420, 232, "bus, 2 x 220 µF", weight="bold")
for y, name, amps, cut, rail in ((104, "Converter 4.1 V", "1.3 A, peak 3", ["cuts above 4.7 V"], "VM"), (304, "Converter 5 V", "1.6 A, peak 2.5", ["cuts above 5.5 V"], "5V"), (648, "Converter 3.3 V", "0.3 A, peak 1.5", None, "3V3")):
    f.box(434, y, 156, R["BUS"], name, [amps]), f.power([(404, y + 28), (434, y + 28)], "BUS")
    if cut:
        f.box(622, y, 150, R[rail], "eFuse 4.4 A", cut), f.power([(590, y + 28), (622, y + 28)], rail)
f.power([(772, 132), (850, 132)], "VM"), f.box(850, 104, 230, R["VM"], "Computer module", ["buffered by 2 x 330 µF"])
f.box(850, 184, 230, R["3V3"], "Clock chip, microSD", ["3.3 V from the module"]), f.power([(965, 161), (965, 184)], "3V3")
f.power([(772, 332), (806, 332)], "5V", arrow=False), f.power([(806, 294), (806, 574)], "5V", arrow=False)
for y, name, sub in ((266, "J4: screen", "0.8 A, fuse 1.5 A"), (332, "J6: USB camera", "0.3 A, fuse 0.75 A"), (398, "J7, J9, HDMI", "fuse 0.5 A each"), (464, "USB hub", None), (546, "J8: array, 5 V", "0.29 A, peak 0.47")):
    f.box(850, y, 230, R["5V"], name, [sub] if sub else []), f.power([(806, y + (28 if sub else 19)), (850, y + (28 if sub else 19))], "5V")
f.box(622, 598, 150, R["5V"], "Converter 2.3 V", ["2.4 MHz"]), f.power([(697, 361), (697, 598)], "5V")
f.box(850, 612, 230, R["2V2"], "J8: array, 2.3 V", ["0.54 A, peak 0.74"]), f.power([(772, 640), (850, 640)], "2V2")
f.power([(590, 676), (600, 676), (600, 706), (850, 706)], "3V3"), f.box(850, 678, 230, R["3V3"], "Wi-Fi card", ["on when the module says so"])
f.power([(806, 706), (806, 772), (850, 772)], "3V3"), f.box(850, 744, 230, R["3V3"], "J13: camera head", ["0.35 A, a switch of its own"])
f.box(24, 460, 350, R["BUS"], "Regulator 3.3 V, HT7533", ["from all three sources, by diodes"]), f.power([(102, 380), (102, 460)], "BUS")
f.box(24, 560, 350, R["3V3"], "Controller, STM32G031", ["switches inputs, 4.1 V and 5 V; one clock for the", "three converters; reads currents and voltages"]), f.power([(102, 517), (102, 560)], "3V3")
f.text(24, 690, "Live when?", weight="bold")
for i, (when, what) in enumerate((("Off, asleep", "regulator and controller only, 30 µA from each battery"), ("Power key", "inputs on, clock on, 5 V, 0.1 s later 4.1 V; the Wi-Fi card when the computer runs"),
                                  ("Shut down", "the computer halts first, then 4.1 V, 5 V and the inputs go off"), ("A battery taken out", "the other source carries on; the bus capacitors bridge the 50 µs"))):
    f.text(24, 720 + 24 * i, when, weight="bold"), f.text(190, 720 + 24 * i, what)
f.save("carrier-power")

# ---------------------------------------------------------------- signals
f = Fig(1100, 780, "The carrier's signals", "Number of wires, speed, level. All that is 3.3 V, if nothing else is said.")
f.box(470, 100, 130, R["VM"], "Computer", ["module"], h=640)


def bus(x0, x1, y, text, sub="", both=True, clock=False, dashed=False):
    f.signal([(x0, y), (x1, y)], both=both, clock=clock, dashed=dashed), f.text((x0 + x1) / 2, y - 8, text, "middle")
    if sub:
        f.text((x0 + x1) / 2, y + 19, sub, "middle", color=GREY)


f.box(20, 100, 120, R["5V"], "J8: flat", ["cable to the", "array"], h=230)
f.box(250, 108, 110, GREY, "Transformer"), bus(140, 250, 127, "4 pairs"), bus(360, 470, 127, "4 pairs", "1 Gbit/s")
bus(470, 140, 206, "JTAG, 5 wires", "SPI port and one pin"), bus(140, 470, 262, "time mark, 1 wire", both=False)
f.box(210, 380, 150, R["3V3"], "Controller", ["STM32G031"], h=196)
f.signal([(80, 330), (80, 400), (210, 400)], both=True), f.text(92, 392, "I2C, sensor")
f.box(20, 440, 120, GREY, "J10: key,", ["light"]), bus(140, 210, 468, "3")
f.box(20, 540, 120, R["USB"], "J2: port", ["board"], h=200), bus(140, 210, 562, "I2C")
bus(360, 470, 408, "serial, 2"), bus(360, 470, 462, "power key", both=False), bus(470, 360, 516, "it runs", both=False)
f.signal([(140, 716), (470, 716)], both=True), f.text(305, 707, "USB 2.0, 480 Mbit/s: loads the module", "middle")
f.box(210, 620, 150, R["BUS"], "Converters", ["eFuses"]), f.signal([(240, 576), (240, 620)]), f.text(252, 603, "on, off"), f.signal([(330, 576), (330, 620)], clock=True)
rows = ((100, "J3: screen", [], GREY, "HDMI, 4 pairs", "and 4 wires", False), (160, "J13: camera head", [], R["3V3"], "MIPI, 5 pairs", "and I2C", True), (216, "J6: USB camera", [], R["5V"], "USB, 480 Mbit/s", "port of its own", True))
for y, name, sub, color, text, below, both in rows:
    f.box(900, y, 180, color, name, sub), bus(600, 900, y + 19, text, below, both)
f.box(730, 272, 110, R["5V"], "USB hub", ["CH334R"], h=218), bus(600, 730, 306, "USB", "480 Mbit/s")
for y, name in ((276, "J4: touch"), (332, "J7: key board"), (388, "J9: spare")):
    f.box(900, y, 180, R["5V"], name), f.signal([(840, y + 19), (900, y + 19)], both=True)
f.box(900, 446, 180, R["3V3"], "Wi-Fi card", ["Bluetooth by USB"], h=110), f.signal([(840, 470), (900, 470)], both=True)
bus(600, 900, 532, "PCIe, 3 pairs", "1 lane, with its clock")
f.box(900, 590, 180, R["3V3"], "microSD"), bus(600, 900, 609, "6 wires", "3.3 or 1.8 V")
f.box(900, 646, 180, R["3V3"], "Clock chip"), bus(600, 900, 665, "I2C, 2 wires")
f.box(900, 702, 180, GREY, "J12: console"), bus(600, 900, 721, "serial, 2 wires, 1.5 Mbaud")
f.legend(24, 762, [("signal", "data"), ("clock", "914 kHz, one clock for all converters")], step=110)
f.save("carrier-signals")
