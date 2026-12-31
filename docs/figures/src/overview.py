# SPDX-License-Identifier: CERN-OHL-S-2.0
from wcfig import Fig

f = Fig("overview", 430, "The camera in one picture")
f.text(24, 34, "The camera in one picture", 17, bold=True)
f.box(24, 98, 104, 50, ["Light"], "sound")
f.box(24, 176, 104, 60, ["Sound", "2 to 100 kHz"], "sound")

f.group(170, 60, 210, 290, "front of the camera", "digital")
f.box(188, 95, 174, 56, ["Video camera", "in the middle"], "sound")
f.box(188, 178, 174, 56, ["Microphones", "208 places, 128 fitted"], "sound")
f.box(188, 270, 174, 56, ["FPGA", "reads and filters all"], "digital")
f.arrow([(128, 123), (188, 123)])
f.arrow([(128, 206), (188, 206)])
f.arrow([(275, 234), (275, 270)])

f.group(470, 60, 210, 290, "inside", "compute")
f.box(488, 178, 174, 56, ["Computer module", "finds the sources"], "compute")
f.box(488, 95, 174, 50, ["Wi-Fi"], "plain")
f.box(488, 276, 174, 50, ["Power"], "power")
f.arrow([(362, 123), (440, 123), (440, 196), (488, 196)], "USB", (412, 116))
f.arrow([(362, 298), (440, 298), (440, 218), (488, 218)], "Ethernet", (412, 291))
f.arrow([(575, 178), (575, 145)])
f.arrow([(575, 276), (575, 234)])

f.box(722, 95, 134, 50, ["Phone", "a web page"], "plain", dash=True)
f.arrow([(662, 120), (722, 120)])
f.box(722, 178, 134, 56, ["Screen", "picture and map"], "compute")
f.arrow([(662, 206), (722, 206)])
f.box(722, 256, 134, 44, ["Keys, knobs, stick"], "plain", size=13)
f.arrow([(722, 278), (700, 278), (700, 222), (662, 222)])
f.box(722, 316, 134, 50, ["2 batteries", "or USB-C, 9 V"], "power")
f.arrow([(722, 341), (700, 341), (700, 312), (662, 312)])

f.box(188, 376, 174, 40, ["any PC, on the bench"], "plain", dash=True, size=13)
f.arrow([(275, 326), (275, 376)], dash=True)
f.text(376, 400, "Each microphone board also runs alone, by network cable and USB-C.", 13, "#5b6470")
f.save()
