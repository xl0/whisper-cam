"""How warm do the batteries and the computer get in the closed case? The aluminium core as a plate of 4 mm cells (heat spreads in it), with
what leaves through front, rim and back. Steady state, no fan, hands left out.

    uv run --group docs python docs/simulations/case_heat/case_heat.py        prints the table, writes highlight.png and map.png
"""
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import style  # noqa: E402

W, H, CELL, THICK = .244, .160, .004, .0025                 # m; the core's floor
K_ALU = 150                                                # W/mK, 6061 or 6082, milled
CHIP, CHIP_SIZE, PAD = (.006, .1245), .018, (.001, 3.0)     # middle from the core's middle and bottom; pad: thickness, W/mK
BOARD, RIM = .150, .016                                    # side of the microphone board; width of bare aluminium round the rim
SCREEN, CARRIER, ARRAY = 4.0, 1.5, 2.4                     # W, estimates: 8 in screen, converters and hub, microphone board at 0.47 A
INSIDE = 5.0                                               # W/m2K from the core across the inner air to boards, screen and back: air and radiation
BATTERY = (.005, .046, .035, .114)                         # z from, to; |x| from, to
# front skin beside the microphone board. Hollow: 12 mm of still air conduct 2 W/m2K, radiation across it brings 4 (estimates)
SKINS = {"bare aluminium": 0.0, "plastic lying on it": .0025 / .2, "hollow plastic shell, as modelled": .0025 / .2 + 1 / 6}
SHORT = ["bare aluminium", "plastic lying on it", "hollow plastic shell, as modelled"]


def solve(module, skin, film=10.0, k=K_ALU):
    """Rise over the outer air, K: plate [z, x], back piece, chip's case. film: W/m2K from a surface to still air, with radiation."""
    nx, nz = round(W / CELL), round(H / CELL)
    x, z = (np.arange(nx) + .5) * CELL - W / 2, (np.arange(nz) + .5) * CELL
    n, a = nx * nz, CELL ** 2
    A, q = np.zeros((n + 1, n + 1)), np.zeros(n + 1)         # the last one: the back piece with the screen
    at = lambda i, j: j * nx + i

    def join(p, r, g):
        A[p, p] += g; A[r, r] += g; A[p, r] -= g; A[r, p] -= g
    under = abs(x)[None, :] * np.ones((nz, 1)) < BOARD / 2
    chip = (abs(x - CHIP[0])[None, :] < CHIP_SIZE / 2) & (abs(z - CHIP[1])[:, None] < CHIP_SIZE / 2)
    for j in range(nz):
        for i in range(nx):
            p = at(i, j)
            if i + 1 < nx: join(p, at(i + 1, j), k * THICK)
            if j + 1 < nz: join(p, at(i, j + 1), k * THICK)
            # front: behind the board 8 mm of foam, the board and its plate; beside it the skin
            A[p, p] += a / (.008 / .04 + .02 + 1 / film) if under[j, i] else a / (skin + 1 / film)
            A[p, p] += film * RIM * CELL * ((i in (0, nx - 1)) + (j in (0, nz - 1)))
            join(p, n, INSIDE * a)
            q[p] += module * chip[j, i] / chip.sum() + .6 * ARRAY * under[j, i] / under.sum()     # the board's spacers bring 60 %, a guess
    A[n, n] += a * nx * nz / (.0025 / .2 * .4 + 1 / film)     # 40 % of the back is plastic, the rest glass
    q[n] = SCREEN + CARRIER
    t = np.linalg.solve(A, q)
    plate = t[:n].reshape(nz, nx)
    assert abs(q.sum() - (module + SCREEN + CARRIER + .6 * ARRAY)) < 1e-9
    return x, z, plate, t[n], plate[chip].max() + module * PAD[0] / PAD[1] / CHIP_SIZE ** 2


def battery(x, z, plate):
    zone = (z[:, None] > BATTERY[0]) & (z[:, None] < BATTERY[1]) & (abs(x)[None, :] > BATTERY[2]) & (abs(x)[None, :] < BATTERY[3])
    return plate[zone].mean()


if __name__ == "__main__":
    table = {}
    print("rise over the air, K: battery (film 12 / 10 / 8), chip's case, back; highest air for a battery of 60 C")
    for name, skin in SKINS.items():
        for module in (5, 8, 12):
            b = [battery(*solve(module, skin, film)[:3]) for film in (12, 10, 8)]
            x, z, plate, back, chip = solve(module, skin)
            table[name, module] = b, chip, back
            print(f"{module:3} W  {b[0]:5.1f} {b[1]:5.1f} {b[2]:5.1f}   {chip:5.1f}  {back:5.1f}   {60 - b[1]:.0f} C   {name}")
    far = [battery(*solve(8, skin, k=1e-9 + K_ALU * f)[:3]) for skin in (.0125,) for f in (.5, 1, 2)]
    print("aluminium conducting half, as is, double:", np.round(far, 1))

    fig, ax = style.figure("In typical use the batteries run 21 K above the air: the camera can work in air up to about 39 °C, not 60",
                           "Highest air temperature at which the batteries stay below 60 °C, by power of the computer module. Bars: poor to good cooling by still air", height=5.2)
    for s, (name, short) in enumerate(zip(SKINS, SHORT)):
        for m, module in enumerate((5, 8, 12)):
            lo, mid, hi = table[name, module][0]
            ax.plot([m + (s - 1) * .2] * 2, [60 - lo, 60 - hi], color=style.SERIES[s], lw=9, solid_capstyle="butt")
            ax.plot(m + (s - 1) * .2, 60 - mid, "o", color="white", ms=5, zorder=3)
    style.limit(ax, 60, "wanted: 60 °C")
    ax.set(xticks=range(3), xticklabels=["5 W, typical", "8 W", "12 W, steady full load"], ylabel="Highest air temperature, °C", xlim=(-.5, 2.5), ylim=(15, 65))
    for s, short in enumerate(SHORT):
        ax.plot([], [], color=style.SERIES[s], lw=9, label=short)
    ax.legend(frameon=False, loc="lower left")
    fig.savefig(HERE / "highlight.png", dpi=180)

    x, z, plate, back, chip = solve(8, SKINS["hollow plastic shell, as modelled"])
    fig, ax = style.figure("The heat collects above and spreads down to the batteries: 28 K over the air there, at 8 W",
                           "Rise of the aluminium core over the air, K; computer module at 8 W, hollow shell at the sides; seen from the front", height=6.4)
    im = ax.imshow(plate, origin="lower", extent=(-W * 500, W * 500, 0, H * 1000), cmap="YlOrRd", interpolation="bilinear")
    ax.grid(False); fig.colorbar(im, ax=ax, label="K over the air", shrink=.8)
    for s in (-1, 1):
        ax.add_patch(style.plt.Rectangle((min(s * 35, s * 114), 5), 79, 41, fill=False, ec=style.INK, lw=1.5, ls="--"))
        ax.text(s * 74.5, 25, f"battery\n+{battery(x, z, plate):.0f} K", ha="center", va="center")
    ax.add_patch(style.plt.Rectangle((CHIP[0] * 1000 - 9, CHIP[1] * 1000 - 9), 18, 18, fill=False, ec=style.INK, lw=1.5)); ax.text(20, 124, f"computer's chip, its case +{chip:.0f} K", va="center")
    ax.set(xlabel="mm", ylabel="mm")
    fig.savefig(HERE / "map.png", dpi=180)
