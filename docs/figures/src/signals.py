# SPDX-License-Identifier: CERN-OHL-S-2.0
"""signals.svg: the camera's buses from end to end (docs/boards/array-link.md, carrier.md; rates: gateware/README.md)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL
f = Fig(1100, 760, "Signals: what runs between the boards", "The sound takes the thick line; everything else is slow beside it.")
f.frame(20, 92, 240, 582, "Array", fill=PANEL)
f.box(34, 130, 212, R["1V8"], "Microphones")
f.box(34, 262, 212, R["1V1"], "FPGA", h=120)
f.box(34, 440, 212, R["3V3"], "Network chip", ["and transformer"])
f.box(34, 580, 212, R["3V3"], "Temperature sensor")
f.signal([(54, 168), (54, 262)]), f.texts(64, 194, ["104 lines,", "9.6 Mbit/s,", "1.8 V"])
f.signal([(166, 262), (166, 168)], clock=True), f.texts(176, 204, ["clock", "4.8 MHz"])
f.signal([(54, 382), (54, 440)], both=True), f.text(64, 416, "RGMII, 12 wires")

f.frame(270, 200, 160, 474, "flat cable", GREY, dashed=True)
f.signal([(454, 290), (246, 290)], both=True), f.text(350, 281, "JTAG", "middle"), f.text(350, 309, "5 wires, 3.3 V", "middle", color=GREY)
f.signal([(246, 356), (454, 356)]), f.text(350, 347, "time mark", "middle"), f.text(350, 375, "2 spare wires", "middle", color=GREY)
f.line([(246, 468), (440, 468)], width=5, arrow=False), f.signal([(438, 468), (454, 468)])
f.text(350, 456, "gigabit Ethernet", "middle"), f.texts(350, 490, ["4 pairs; sound of", "128 microphones:", "527 Mbit/s,", "of 208: 858"], "middle", color=GREY)
f.signal([(246, 599), (680, 599)], both=True), f.text(350, 590, "I2C", "middle"), f.text(350, 618, "2 wires, 3.3 V", "middle", color=GREY)

f.frame(440, 92, 410, 582, "Carrier", fill=PANEL)
f.box(454, 130, 160, R["VM"], "Computer", ["module"], h=430)
f.box(680, 290, 156, R["5V"], "USB hub", ["4 ports"])
f.box(680, 374, 156, R["3V3"], "Wi-Fi card", ["Bluetooth: hub"])
f.box(680, 458, 156, R["3V3"], "microSD")
f.box(680, 571, 156, R["3V3"], "Power", ["controller"])
for y, label in ((318, "USB"), (402, "PCIe"), (477, "4 bit")):
    f.signal([(614, y), (680, y)], both=True), f.text(647, y - 9, label, "middle", 14)
f.signal([(534, 560), (534, 616), (680, 616)], both=True), f.text(610, 634, "serial line", "middle", 14)

f.box(930, 130, 150, R["5V"], "Screen", ["8 inch"]), f.signal([(614, 158), (930, 158)]), f.text(625, 149, "HDMI, 1280 x 800")
f.box(930, 214, 150, R["5V"], "Video camera"), f.signal([(930, 233), (614, 233)]), f.text(625, 224, "USB, 480 Mbit/s, own port")
f.box(930, 290, 150, R["5V"], "Key board", ["a USB keyboard"], size=16), f.signal([(930, 318), (836, 318)]), f.text(890, 309, "USB", "middle")
f.box(930, 374, 150, GREY, "Phone", ["shows a web page"], dashed=True), f.signal([(836, 402), (930, 402)], both=True, dashed=True), f.text(890, 393, "radio", "middle")
f.box(930, 515, 150, R["USB"], "USB-C socket"), f.signal([(930, 534), (614, 534)], both=True), f.text(625, 525, "USB, to load the module")
f.box(930, 580, 150, R["USB"], "Its power chip"), f.signal([(930, 599), (836, 599)], both=True), f.text(890, 590, "I2C", "middle")
f.legend(34, 712, [("signal", "data"), ("clock", "clock"), ("option", "optional")], step=130)
f.text(440, 712, "Block colours: the supply that feeds it. Red 4.1 V, green 5, blue 3.3, yellow 1.8, violet 1.1, pink USB.", size=14, color=GREY)
f.save("signals")
