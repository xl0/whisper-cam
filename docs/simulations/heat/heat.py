"""How hot do the regulators, switches and converters get? One sum per part: watts times thermal resistance.

    uv run --group docs python docs/simulations/heat/heat.py

Each part gets a cool and a hot estimate at its peak current. Cool: typical losses, and the thermal resistance the maker
gives for its own test board (or 0.65 of the standard one, the ratio TI gives for the TLV757P). Hot: losses at the
maximum of the data sheet, and the thermal resistance of the standard (JEDEC) board.
For U26 on the small board also a sum with the real board: how its copper spreads the heat, alone and with all other parts at their peak.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import numpy as np  # noqa: E402
import style as st  # noqa: E402

AIR = 50          # degrees C around the boards in the closed case


def linear(vin, vout, amps):
    w = (vin - vout) * amps
    return w, w


def switch(amps, typ, worst):
    """Loss in a switch that is on, ohm typical and at most, hot."""
    return amps ** 2 * typ, amps ** 2 * worst


def small_buck(vout, amps):
    """TPS62A02A: 90 % typical, 85 % assumed at worst; the coil's part of the loss is counted to the chip."""
    return vout * amps * (1 / 0.90 - 1), vout * amps * (1 / 0.85 - 1)


def buck(vin, vout, amps):
    """TPS54620 at 914 kHz: both switches (36 and 19 mohm, a third more when hot), edges 20 to 30 ns, dead time, its own supply."""
    d = vout / vin
    on = amps ** 2 * (0.036 * d + 0.019 * (1 - d))
    rest = 0.914e6 * (0.7 * amps * 40e-9) + 0.1
    return tuple(on * hot + 0.5 * vin * amps * edge * 0.914e6 + rest for hot, edge in ((1.15, 20e-9), (1.35, 30e-9)))


def ratio(jedec):
    return 0.65 * jedec, jedec


#     what, amps, (watts cool, hot), (K/W cool, hot), limit of the junction
PARTS = {
    "Array and small board": [
        ("3.3 V regulator (U26, LD39100)", 0.49, linear(4.95, 3.3, 0.49), ratio(55), 125),
        ("2.2 V converter, 208 microphones (U32, TPS62A02A)", 0.92, small_buck(2.28, 0.92), ratio(132.1), 125),
        ("1.1 V regulator, FPGA core (U28, TLV75801P)", 0.40, linear(2.25, 1.1, 0.40), ratio(80.3), 125),
        ("2.5 V regulator (U27, TLV75725P)", 0.15, linear(3.3, 2.5, 0.15), (100.8, 231.1), 125),
        ("1.8 V regulator, 112 microphones (U25, TPS7A2018)", 0.28, linear(2.25, 1.8, 0.28), ratio(187.1), 125),
        ("2.2 V changeover switch (U39, TPS2116)", 0.92, switch(0.92, 0.041, 0.066), ratio(111.5), 125),
    ],
    "Carrier": [
        ("4.1 V converter, module (U301, TPS54620)", 3.0, buck(8.4, 4.1, 3.0), ratio(40.1), 150),
        ("5 V converter (U401, TPS54620)", 2.5, buck(8.4, 5.0, 2.5), ratio(40.1), 150),
        ("Battery eFuse, one battery (U11, TPS259470A)", 4.0, switch(4.0, 0.0282, 0.045), (41.7, 74.5), 125),
        ("2.3 V converter for the array (U204, TPS62A02A)", 0.92, small_buck(2.32, 0.92), ratio(132.1), 125),
        ("4.1 V eFuse (U201, TPS259470A)", 3.0, switch(3.0, 0.0282, 0.045), (41.7, 74.5), 125),
        ("5 V eFuse (U202, TPS259470A)", 2.5, switch(2.5, 0.0282, 0.045), (41.7, 74.5), 125),
        ("USB-C eFuse (U13, TPS259470A)", 2.3, switch(2.3, 0.0282, 0.045), (41.7, 74.5), 125),
        ("3.3 V converter, Wi-Fi (U501, TPS54620)", 1.0, buck(8.4, 3.3, 1.0), ratio(40.1), 150),
    ]}


# The small board seen from the parts, mm from its upper left corner: (x, y), radius, watts at the peak
U26 = (51.8, 124.4), 1.5, 0.81
OTHERS = [((41, 130.5), 3, 1.07), ((33, 100.5), 7, 0.70), ((54.1, 108), 2, 0.47), ((68, 119), 2, 0.21), ((47, 47), 40, 0.20),     # U23, U20, U28, U32, microphones
          ((51.8, 115.5), 2, 0.12), ((31, 118.7), 2, 0.12), ((16.5, 99.5), 3, 0.10)]                                              # U27, U21, U40


def small_board(sources, cover, h, step=2.0):
    """Rise of the board below U26, K: all copper as one sheet, `cover` of it there, cooled on both sides by h W/m2K."""
    y, x = np.mgrid[step / 2:155.5:step, step / 2:94:step]
    disc = np.hypot(x - 47, y - 47)
    on = ((disc < 47) | ((y > 72) & (abs(x - 47) < 40))) & (disc > 10)
    n = np.full(on.shape, -1)
    n[on] = np.arange(on.sum())
    sheet, air = 390 * 100.4e-6 * cover, 2 * h * (step * 1e-3) ** 2
    g, q = np.eye(on.sum()) * air, np.zeros(on.sum())
    for a, b in ((n[:, 1:], n[:, :-1]), (n[1:], n[:-1])):
        i = (a >= 0) & (b >= 0)
        for u, v in ((a[i], b[i]), (b[i], a[i])):
            np.add.at(g, (u, u), sheet)
            g[u, v] -= sheet
    for (px, py), radius, watts in sources:
        near = np.hypot(x - px, y - py)[on] <= max(radius, step * 0.75)
        q[near] += watts / near.sum()
    t = np.linalg.solve(g, q)
    return t[np.hypot(x - U26[0][0], y - U26[0][1])[on].argmin()]


def main():
    fig, axes = st.figure("At peak load in 50 °C air every part stays 20 K or more below its limit",
                          "Junction temperature: from the cool to the hot estimate. Red marks: the limit of each part.",
                          8.4, rows=2, sharex=True, height_ratios=[len(p) for p in PARTS.values()])
    for ax, (board, parts) in zip(axes, PARTS.items()):
        rows = sorted(parts, key=lambda p: p[2][1] * p[3][1])
        for y, (name, amps, w, k, limit) in enumerate(rows):
            cool, hot = AIR + w[0] * k[0], AIR + w[1] * k[1]
            near = limit - hot < 10
            ax.plot([cool, hot], [y, y], color=st.ORANGE if near else st.BLUE, lw=9, solid_capstyle="butt")
            ax.plot([limit] * 2, [y - 0.36, y + 0.36], color=st.BAD, lw=2.2)
            if cool - AIR > 5:
                ax.text(cool - 1.2, y, f"{cool:.0f}", ha="right", va="center", fontsize=11.5)
            ax.text(hot + 1.2, y, f"{hot:.0f} °C" if limit - hot > 9 else f"{hot:.0f}", va="center", fontsize=11.5,
                    bbox=dict(fc="white", ec="none", pad=0.4), zorder=5) if limit - hot > 4 else ax.text(
                        limit + 1.2, y, f"{hot:.0f} °C, limit {limit}", va="center", fontsize=11.5)
            print(f"{board[:7]:8s}{name:52s}{amps:5.2f} A {w[0]:.2f}-{w[1]:.2f} W, rise {cool - AIR:.0f}-{hot - AIR:.0f} K, "
                  f"{cool:.0f}-{hot:.0f} of {limit} C; stands air of {limit - (hot - AIR):.0f} C at least")
        ax.set_yticks(range(len(rows)), ["%s\n%s, %.2g A" % (*[x.rstrip(")") for x in r[0].split(" (")], r[1]) for r in rows], fontsize=10.8)
        ax.tick_params(axis="y", length=0, labelcolor=st.INK)
        ax.grid(axis="y", visible=False)
        ax.set_title(board)
        ax.set_ylim(-0.6, len(rows) - 0.4)
        ax.axvline(AIR, color=st.FAINT, lw=1.5)
    axes[-1].set_xlim(44, 158)
    axes[-1].set_xlabel("junction temperature, °C (grey line: the air)")
    st.save(fig, HERE / "highlight.png")


    for words, cover, h in (("much copper, moving air", 0.8, 10), ("little copper, still air", 0.6, 7)):
        alone, all_ = (small_board(s, cover, h) + U26[2] * 12.5 for s in ([U26], [U26, *OTHERS]))      # 12.5 K/W: chip to board, 10 K/W to its pad
        print(f"U26 on the small board, {words}: {AIR + alone:.0f} C by its own heat, {AIR + all_:.0f} C with all other parts at their peak")


if __name__ == "__main__":
    main()
