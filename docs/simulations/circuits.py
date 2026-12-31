"""The small circuit figures of the reports: circuit.png in each folder.

    uv run --group docs python docs/simulations/circuits.py
"""
import pathlib

import matplotlib.pyplot as plt
import style as st

HERE = pathlib.Path(__file__).resolve().parent
PLAIN, HOT, GOOD = "#f3f3f3", "#fdeee6", "#e6f1fd"


def blocks(folder, height, boxes, wires, notes=(), elbows=()):
    """boxes: name: (x, y, width, text, colour); wires: (from, to, text); elbows: lists of points, an arrow at the last. The width is 20."""
    fig = plt.figure(figsize=(st.WIDTH, height))
    ax = fig.add_axes((0, 0, 1, 1)); ax.axis("off")
    ax.set_xlim(0, 20); ax.set_ylim(0, 20 * height / st.WIDTH)
    for x, y, w, text, colour in boxes.values():
        ax.add_patch(plt.matplotlib.patches.FancyBboxPatch((x - w / 2, y - 0.62), w, 1.24, boxstyle="round,pad=0,rounding_size=0.15", fc=colour,
                                                          ec=st.SOFT, lw=1.3, zorder=3))
        ax.text(x, y, text, ha="center", va="center", fontsize=11.5, zorder=4, linespacing=1.2)
    for path in elbows:
        ax.plot(*zip(*path[:-1]), color=st.INK, lw=1.7, zorder=2, solid_joinstyle="miter")
        ax.annotate("", path[-1], path[-2], arrowprops=dict(arrowstyle="-|>", color=st.INK, lw=1.7, shrinkA=0, shrinkB=0), zorder=2)
    for a, b, text in wires:
        (x0, y0, w0, *_), (x1, y1, w1, *_) = boxes[a], boxes[b]
        if abs(x1 - x0) < 0.1:
            s = 1 if y1 > y0 else -1
            p, q = (x0, y0 + s * 0.62), (x1, y1 - s * 0.62)
        else:
            s = 1 if x1 > x0 else -1
            p, q = (x0 + s * w0 / 2, y0), (x1 - s * w1 / 2, y1)
        ax.annotate("", q, p, arrowprops=dict(arrowstyle="-|>", color=st.INK, lw=1.7, shrinkA=0, shrinkB=0), zorder=2)
        ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 0.14, text, ha="center", va="bottom", fontsize=10.5, color=st.SOFT, zorder=5)
    for x, y, text in notes:
        ax.text(x, y, text, fontsize=11, color=st.SOFT, ha="center", va="center")
    fig.savefig(HERE / folder / "circuit.png", dpi=180); plt.close(fig)
    print("wrote", folder + "/circuit.png")


blocks("converter_stability", 2.6, {
    "in": (1.7, 3.6, 2.6, "batteries, USB\n6 to 9.5 V", PLAIN), "con": (6.0, 3.6, 2.9, "converter\nTPS54620", GOOD),
    "cer": (10.4, 3.6, 2.9, "3 x 22 uF\nceramic", PLAIN), "ef": (14.4, 3.6, 2.4, "eFuse\n28 mohm", PLAIN),
    "out": (18.2, 3.6, 2.9, "330 or 660 uF\npolymer, load", PLAIN), "fb": (8.2, 1.0, 5.4, "feedback divider, amplifier,\n5.1 k + 10 nF, 47 pF", HOT)},
    [("in", "con", ""), ("con", "cer", "2.2 uH"), ("cer", "ef", ""), ("ef", "out", "")], [(15.6, 1.0, "The loop measures here, ahead of the eFuse;\nmost of the capacitance sits behind it.")],
    [[(10.4, 2.98), (10.4, 1.62)], [(6.0, 1.62), (6.0, 2.98)]])
blocks("converter_fails_short", 1.9, {
    "in": (1.7, 2.3, 2.6, "source\n10.6 V", PLAIN), "sw": (5.6, 2.3, 3.0, "high-side switch\nfailed: a short", HOT),
    "cer": (10.0, 2.3, 2.9, "converter side\n35 to 66 uF", HOT), "ef": (14.2, 2.3, 2.6, "eFuse opens\nabove 4.8 V", GOOD),
    "out": (18.1, 2.3, 3.1, "module\n440 uF or more", PLAIN)},
    [("in", "sw", ""), ("sw", "cer", "2.2 uH"), ("cer", "ef", ""), ("ef", "out", "")], [(10, 0.8, "The coil keeps pushing current after the eFuse has opened, so the converter side rises above the source.")])
blocks("supply_changeover", 4.0, {
    "u1": (1.7, 7.2, 2.6, "USB port\nProgram", PLAIN), "u2": (1.7, 5.3, 2.6, "USB port\nData", PLAIN), "car": (1.7, 2.6, 2.6, "carrier\n5 V", HOT), "c2": (1.7, 0.8, 2.6, "carrier\n2.3 V", HOT),
    "e1": (5.6, 7.2, 2.5, "eFuse", GOOD), "e2": (5.6, 5.3, 2.5, "eFuse", GOOD),
    "s5": (9.6, 5.3, 2.7, "switch\nTPS2116", GOOD), "l3": (18.2, 7.2, 2.8, "3.3 V regulator\nnetwork, flash", PLAIN), "own": (14.0, 5.3, 3.0, "own converter\n5 V to 2.3 V", PLAIN),
    "s2": (14.0, 2.6, 2.7, "switch\nTPS2116", GOOD), "l1": (18.2, 2.6, 2.8, "1.1 V regulator\nFPGA core", PLAIN)},
    [("u1", "e1", ""), ("u2", "e2", ""), ("e1", "s5", ""), ("e2", "s5", ""), ("car", "s5", ""), ("s5", "own", ""), ("own", "s2", ""), ("c2", "s2", ""), ("s2", "l1", "")],
    [(8.6, 2.75, "the carrier's 5 V also chooses for both\nswitches and stops the own converter")],
    [[(9.6, 5.92), (9.6, 7.2), (16.8, 7.2)]])
blocks("audible_interference", 1.9, {
    "a": (2.1, 2.3, 3.6, "converters, data:\ncurrent in a rhythm", HOT), "b": (7.2, 2.3, 3.0, "ripple on the\nsupplies", PLAIN),
    "c": (12.2, 2.3, 3.0, "microphone\nregulator: 1.8 V", GOOD), "d": (17.7, 2.3, 3.9, "microphone samples\nat 4.8 MHz", PLAIN)},
    [("a", "b", ""), ("b", "c", ""), ("c", "d", "")], [(10, 0.8, "Two frequencies meet in anything that is not linear, the sampling microphone above all: their difference appears as a tone.")])
blocks("voltage_drop", 1.9, {
    "a": (1.7, 2.3, 2.6, "plug or\nconverter", PLAIN), "b": (6.4, 2.3, 2.6, "eFuse,\nswitch", PLAIN), "c": (11.2, 2.3, 2.6, "linear\nregulator", GOOD), "d": (18.1, 2.3, 3.0, "load: FPGA,\nmicrophones", PLAIN)},
    [("a", "b", "copper"), ("b", "c", "copper"), ("c", "d", "copper: the load feels it")], [(10, 0.8, "The current goes back through the ground planes; what is lost there counts too.")])
blocks("heat", 1.9, {
    "a": (2.4, 2.3, 3.2, "loss in the chip\nwatts", HOT), "b": (10.0, 2.3, 4.0, "package, pads, copper\n40 to 230 K per watt", PLAIN), "c": (17.4, 2.3, 3.2, "air in the case\n50 °C", GOOD)},
    [("a", "b", ""), ("b", "c", "")], [(10, 0.8, "junction temperature = air + watts x thermal resistance")])


def port():
    """Cut through the sound port, not to scale in height only where it says so."""
    fig, ax = plt.subplots(figsize=(st.WIDTH, 4.2), layout="constrained")
    ax.axis("off"); ax.set_aspect("equal")
    rect = lambda x0, x1, y0, y1, c, **k: ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc=c, ec="none", **k))
    for s in (-1, 1):
        rect(*sorted((s * 0.4, s * 3)), 0, 1.0, "#c9dfc6")                      # board
        rect(*sorted((s * 0.75, s * 3)), -0.5, 0, "#d9d9d9")                    # gasket
        rect(*sorted((s * 0.51, s * 0.81)), 1.0, 1.08, st.YELLOW)               # solder ring
        rect(*sorted((s * 0.1625, s * 1.4)), 1.08, 1.39, "#8e8e8e")             # the microphone's bottom
        rect(*sorted((s * 1.3, s * 1.4)), 1.39, 2.06, "#8e8e8e")
    rect(-1.4, 1.4, 2.0, 2.06, "#8e8e8e")
    rect(-0.7, 0.7, 1.62, 1.66, st.BLUE)
    ax.annotate("", (0, 0.95), (0, -1.0), arrowprops=dict(arrowstyle="-|>", color=st.ORANGE, lw=3))
    for x, y, text, to in ((3.3, 2.0, "microphone, 1 mm high", (1.4, 1.8)), (3.3, 1.5, "its own port, 0.325 mm wide", (0.17, 1.25)), (3.3, 1.02, "solder ring, seals the port", (0.8, 1.04)),
                           (3.3, 0.5, "board, 1 mm, hole 0.8 mm", (2.9, 0.5)), (3.3, -0.25, "gasket, if one is fitted", (2.9, -0.25))):
        ax.annotate(text, to, (x, y), arrowprops=dict(arrowstyle="-", color=st.SOFT, lw=1.1), va="center", fontsize=12)
    ax.text(-0.3, -0.95, "sound", color=st.INK, ha="right", va="center", fontsize=12.5)
    ax.text(-1.6, 1.64, "membrane", ha="right", va="center", fontsize=12)
    ax.plot([-1.55, -0.72], [1.64, 1.64], color=st.SOFT, lw=1.1)
    ax.set(xlim=(-3.2, 7.2), ylim=(-1.1, 2.2))
    fig.savefig(HERE / "sound_port/circuit.png", dpi=180); plt.close(fig)
    print("wrote sound_port/circuit.png")


port()
