# SPDX-License-Identifier: CERN-OHL-S-2.0
"""fpga-inside.svg: what the gateware does (gateware/README.md, gateware/rtl/)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL
f = Fig(1100, 560, "Inside the FPGA", "Sound goes along the upper row, commands and reports along the lower one.")
C = R["1V1"]
f.frame(196, 92, 716, 420, "FPGA", fill=PANEL)
f.box(24, 140, 126, R["1V8"], "Microphones", ["up to 104 lines"], h=66)
f.box(212, 130, 150, C, "Read", ["each group of lines", "at its own instant,", "in steps of 5.2 ns"]), f.signal([(150, 158), (212, 158)]), f.signal([(212, 188), (150, 188)], clock=True)
f.text(87, 226, "clock 4.8 MHz", "middle")
f.box(396, 130, 146, C, "Filter 1", ["48 taps, on bits;", "480,000 samples", "a second"]), f.signal([(362, 177), (396, 177)])
f.box(576, 130, 146, C, "Filter 2", ["48 taps, flat to", "100 kHz; 240,000", "of 16 bit"]), f.signal([(542, 177), (576, 177)])
f.box(756, 130, 140, C, "Packets", ["one instant each,", "with time stamp", "and counter"]), f.signal([(722, 177), (756, 177)])
f.box(946, 130, 130, R["3V3"], "Network chip", h=326), f.signal([(896, 177), (946, 177)])
f.signal([(469, 225), (469, 262), (826, 262), (826, 225)]), f.text(485, 254, "raw bits instead, for tests")
f.box(212, 300, 150, C, "Clocks", ["96 MHz for all", "processing"]), f.box(24, 300, 126, R["3V3"], "Oscillator", ["24 MHz"], h=76), f.signal([(150, 338), (212, 338)], clock=True)
f.box(396, 300, 146, C, "Watch", ["lines that are stuck", "or silent"]), f.signal([(420, 225), (420, 300)])
f.box(576, 300, 146, C, "Registers", ["set from outside,", "read by reports"]), f.signal([(542, 338), (576, 338)])
f.box(756, 300, 140, C, "Commands", ["UDP packets", "of the computer"]), f.signal([(946, 338), (896, 338)]), f.signal([(756, 338), (722, 338)], both=True)
f.box(576, 418, 320, C, "Link", ["asks the network chip for its state; below", "a gigabit nothing is sent"]), f.signal([(896, 438), (946, 438)], both=True), f.signal([(649, 418), (649, 376)])
f.box(24, 428, 126, GREY, "Light", ["sound is sent"], h=57), f.signal([(576, 456), (150, 456)])
f.legend(24, 542, [("signal", "data"), ("clock", "clock")], step=110)
f.save("fpga-inside")
