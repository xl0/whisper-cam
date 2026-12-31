# SPDX-License-Identifier: CERN-OHL-S-2.0
"""software.svg: the programs in the camera (ARCHITECTURE.md 7, app/README.md)."""
from fig import GREY, PANEL, RAIL, Fig

R = RAIL
f = Fig(1100, 470, "The programs and what they say to each other", "Each is a process of its own, so that a fault in one does not end a recording.")
f.frame(300, 92, 520, 330, "Computer module, Linux", fill=PANEL)
f.box(316, 130, 210, R["VM"], "Service", ["wcamd", "", "engine: from packets", "to maps and sources", "", "video, sound, files", "", "the past ten seconds", "of sound, in memory"], h=276)
f.box(640, 130, 164, R["VM"], "Screen", ["wcam-ui, in Qt 6:", "keys and pictures"], h=95), f.box(640, 311, 164, R["VM"], "Web page", ["wcam-web, for", "phones"], h=95)
for y, text in ((177, "socket"), (358, "socket")):
    f.signal([(526, y), (640, y)], both=True), f.text(583, y - 9, text, "middle")
for y, name, color, sub, text in ((130, "Array", R["1V1"], ["sound of all microphones"], "Ethernet"), (239, "Video camera", R["5V"], ["pictures"], "USB"), (349, "Power controller", R["3V3"], ["\u201cshut down\u201d, power left"], "serial")):
    f.box(20, y, 200, color, name, sub), f.signal([(220, y + 28), (316, y + 28)], both=name != "Video camera"), f.text(258, y + 20, text, "middle")
f.box(900, 130, 180, R["5V"], "Screen, 8 inch"), f.signal([(804, 149), (900, 149)])
f.box(900, 180, 180, R["5V"], "Key board", ["as a USB keyboard"]), f.signal([(900, 208), (804, 208)])
f.box(900, 330, 180, GREY, "Phone", ["by the camera's Wi-Fi"], dashed=True), f.signal([(804, 358), (900, 358)], both=True, dashed=True)
f.text(30, 450, "What keys do and what is shown is decided in one part without a window system, app/ui-core; screen and web page both use it.", color=GREY)
f.save("software")
