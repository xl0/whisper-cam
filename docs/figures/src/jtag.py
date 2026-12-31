# SPDX-License-Identifier: CERN-OHL-S-2.0
"""jtag.svg: the two masters of the FPGA's JTAG lines, with the parts of the array (docs/boards/array.md 4 and 11a); two of the four lines."""
from fig import GREY, RAIL
from sym import Sch, gate, gnd, ic, nmos, rail, res

R = RAIL
f = Sch(1100, 790, "JTAG has two masters, and each lets go when it is not there", "Two of the four lines are drawn; TMS and TDI go like TCK. Any one master can load the FPGA whatever its flash holds.")
f.text(40, 108, "In the camera: the computer, over the flat cable", weight="bold")
ic(f, "J1", 40, 126, 130, 276, ["flat cable"], [("r", 40, "TCK", 27), ("r", 100, "TDO", 31), ("r", 200, "5 V", 17), ("r", 250, "nJTAG_EN", 32)], R["5V"], title_y=280)
gate(f, "U22", 420, 166, "U22, 74LVC125", enable=True, pins=("2", "3", "1"))
f.wire((188, 166), (386, 166)), f.wire((454, 166), (800, 166), (882, 166)), f.join(800, 166)
u = gate(f, "U22", 560, 226, left=True, enable=True, pins=("12", "11", "13"))
res(f, "R770", (526, 226), (450, 226), "330 Ω", "b"), f.wire((450, 226), (188, 226)), f.wire((594, 226), (830, 226), (882, 226)), f.join(830, 226)
f.wire((420, 198), (420, 280), (500, 280), (560, 280), (680, 280)), f.wire((560, 258), (560, 280)), f.join(560, 280), f.join(500, 280)
res(f, "R774", (680, 280), (750, 280), "100 kΩ", "b"), rail(f, 750, 280, "3V3", side="r")
nmos(f, "Q771", 500, 326, pins="123"), f.wire((500, 280), (500, 288)), f.wire((188, 326), (456, 326)), f.wire((188, 376), (500, 376), (500, 364))
f.texts(600, 340, ["The buffer passes only", "while the carrier feeds", "and the computer pulls", "nJTAG_EN low. Without", "supply its pins are open."], color=GREY)
ic(f, "U20", 900, 126, 140, 140, ["FPGA"], [("l", 40, "TCK", "T10"), ("l", 100, "TDO", "M10")], R["1V1"], title_y=165)
f.text(40, 466, "At a PC: a USB chip", weight="bold")
ic(f, "U33", 40, 484, 130, 130, ["CH347F"], [("r", 40, "TCK", 23), ("r", 90, "TDO", 24)], R["USB"], title_y=596)
res(f, "R806", (188, 524), (280, 524), "330 Ω")
ic(f, "U34", 480, 480, 170, 140, ["74CBTLV3245"], [("l", 44, "", 5), ("r", 44, "", 15), ("l", 94, "", 4), ("r", 94, "", 16), ("b", 85, "off", 19)], R["3V3"], title_y=500)
f.stroke([(480, 524), (545, 524), (585, 512)]), f.stroke([(585, 524), (650, 524)]), f.stroke([(480, 574), (545, 574), (585, 562)]), f.stroke([(585, 574), (650, 574)])
f.wire((280, 524), (462, 524)), f.wire((188, 574), (462, 574)), f.wire((668, 524), (800, 524), (800, 166)), f.wire((668, 574), (830, 574), (830, 226))
nmos(f, "Q801", 565, 710, pins="123"), f.wire((565, 638), (565, 656), (565, 672)), f.join(565, 656), gnd(f, 565, 748)
f.wire((565, 656), (640, 656)), res(f, "R805", (640, 656), (720, 656), "100 kΩ", "b"), rail(f, 720, 656, "3V3", side="r")
res(f, "R803", (380, 710), (480, 710), "10 kΩ"), f.wire((480, 710), (521, 710)), rail(f, 380, 710, "VBUS_P", side="l", text="USB 5 V")
f.texts(860, 548, ["The switch closes only while", "the port has 5 V. The 330 Ω let", "the computer win, should both", "drive a line."], color=GREY)
f.save("jtag", [
    "=3V3 R774.2 R805.2", "=GND Q801.2", "=VBUS_P R803.1", "J1.17 Q771.1", "J1.27 U22.2", "J1.31 R770.2", "J1.32 Q771.2", "Q771.3 R774.1 U22.1 U22.13",
    "Q801.1 R803.2", "Q801.3 R805.1 U34.19", "R770.1 U22.11", "R806.1 U33.23", "R806.2 U34.5", "U20.M10 U22.12 U34.16", "U20.T10 U22.3 U34.15",
    "U33.24 U34.4",], "array")
