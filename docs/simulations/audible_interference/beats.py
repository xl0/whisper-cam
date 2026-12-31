#!/usr/bin/env python3
"""Which of the boards' frequencies, and of the differences between them, fall into the band that is heard (2 to 100 kHz)?

    uv run --group docs python docs/simulations/audible_interference/beats.py [--plot]        (a second)

Which mixing products |m*fa - n*fb| of two converters can land in 0-100 kHz, over tolerance.

Order = m + n; low orders are the strong ones. The module's own converters are not included: their
frequencies are not known. Also against the PDM microphone clock (4.8 or 3.84 MHz, crystal
accurate), whose difference products reach the mics through their supply.
"""
import itertools
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

BAND, TOL, F22, ORDER = 100.0, 0.10, 2400.0, 8


def hits(fa, fb, order=ORDER, tb=TOL, ta=TOL):
    """[(m+n, m, n, lowest, highest)] of the products that can fall in the band, kHz."""
    out = []
    for m, n in itertools.product(range(1, order), repeat=2):
        if m + n > order:
            continue
        lo = m * fa * (1 - ta) - n * fb * (1 + tb)
        hi = m * fa * (1 + ta) - n * fb * (1 - tb)
        low = 0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
        if low <= BAND:
            out.append((m + n, m, n, low, max(abs(lo), abs(hi))))
    return sorted(out)


def span(m, fa, ta, n, fb, tb):
    """Lowest and highest |m fa - n fb| over the tolerances, kHz."""
    lo, hi = m * fa * (1 - ta) - n * fb * (1 + tb), m * fa * (1 + ta) - n * fb * (1 - tb)
    return (0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))), max(abs(lo), abs(hi))


# what it is, on which board, and the numbers it comes from, kHz; a pair of crystals is 100 ppm off at most
LOCK = 64000 / 70
DIFFERENCES = [
    ("2.2 V converter, twice, against the microphone clock\nall boards; 2 x 2400 - 4800", span(2, F22, TOL, 1, 4800, 0), 3),
    ("2.2 V converter against the other three\ncarrier; 3 x 914 - 2400", span(3, LOCK, 0.01, 1, F22, TOL), 4),
    ("the same, weaker\ncarrier; 5 x 914 - 2 x 2400", span(5, LOCK, 0.01, 2, F22, TOL), 7),
    ("the three converters without their common clock\ncarrier, if the controller does not run; 920 - 920", span(1, 920, 0.17, 1, 920, 0.17), 2),
    ("crystals of the USB chips against the microphone clock\nall boards; 2 x 12000 - 5 x 4800, 3 x 8000 - 5 x 4800", span(2, 12000, 5e-5, 5, 4800, 5e-5), 7),
]
RHYTHMS = [
    ("USB data, 8,000 times a second\nsmall board, port Data", 8.0),
    ("network packets, 10,900 a second\nsmall board, 32 microphones", 240 / 22),
    ("network packets, 48,000 a second\narray with 128 microphones", 240 / 5),
    ("network packets, 80,000 a second\narray with 208 microphones", 240 / 3),
]


def plot():
    import style as st
    fig, (a, b) = st.figure("What can land in the band heard: the 2.2 V converter and the rhythm of the data, not the three large converters",
                            "Blue: where a difference of two frequencies can lie over all tolerances. Orange: rhythms of the load current and "
                            "their multiples. Grey: the band heard, 2 to 100 kHz.",
                            8.2, rows=2, sharex=True, height_ratios=(len(DIFFERENCES) + 1, len(RHYTHMS)))
    rows = [("the three converters on one clock\ncarrier, as designed; 914 - 914", (0, 0), 2)] + DIFFERENCES
    for y, (name, (lo, hi), order) in enumerate(rows[::-1]):
        if hi == 0:
            a.plot(0, y, "o", ms=12, color=st.AQUA, mec="white", mew=2, clip_on=False, zorder=5)
            a.annotate("exactly 0: nothing to hear", (0, y), xytext=(12, 0), textcoords="offset points", va="center", fontsize=11.5)
            continue
        a.barh(y, min(hi, 148) - lo, 0.42, left=lo, color=st.BLUE)
        if hi > 148:
            a.plot(149, y, ">", ms=9, color=st.BLUE, clip_on=False)
        text = f"up to {hi:.1f} kHz" if hi < 10 else f"from {lo:.0f} to {hi:.0f} kHz"
        a.annotate(text, (lo if hi > 10 else hi, y), xytext=(6, 0 if hi < 10 else -17), textcoords="offset points", va="center", fontsize=11)
        print(f"{name.splitlines()[0]}: {lo:.1f} to {hi:.1f} kHz, order {order}")
    a.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]], fontsize=10.5)
    a.set_title("Differences between two frequencies")
    a.set_ylim(-0.75, len(rows) - 0.4)
    for y, (name, f) in enumerate(RHYTHMS[::-1]):
        for k in range(1, int(148 / f) + 1):
            b.plot([k * f] * 2, [y - 0.32, y + 0.32], color=st.ORANGE, lw=3.4 if k == 1 else 1.8, alpha=1 if k == 1 else 0.55)
    b.set_yticks(range(len(RHYTHMS)), [r[0] for r in RHYTHMS[::-1]], fontsize=10.5)
    b.set_title("Rhythms of the data")
    for ax in (a, b):
        ax.axvspan(2, 100, color="#efefef", zorder=0, lw=0)
        ax.tick_params(axis="y", length=0, labelcolor=st.INK)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, 150)
    b.set_xlabel("frequency, kHz")
    st.save(fig, HERE / "highlight.png")


if __name__ == "__main__":
    if "--plot" in sys.argv:
        plot()
        raise SystemExit
    lock, tol = 64000 / 70, 0.01         # the MCU's 16 MHz oscillator x 4 / 70, +-1 %
    print(f"VM, 5 V and Wi-Fi locked to {lock:.0f} kHz +-1 %: no products among them. Against the 2.2 V converter, "
          f"{F22:.0f} kHz +-10 %, and the mic clock, up to order {ORDER}:")
    for name, fb, tb in (("2V2", F22, TOL), ("4800", 4800.0, 0.0), ("3840", 3840.0, 0.0)):
        h = hits(lock, fb, tb=tb, ta=tol)
        print(f"  {name}: " + (", ".join(f"{m}x{lock:.0f}-{n}x{fb:.0f} from {low:.0f} kHz" for _, m, n, low, _ in h) or "none"))
    for clk in (4800.0, 3840.0):
        print(f"  2V2 against {clk:.0f}: " + ", ".join(f"{m}x{F22:.0f}-{n}x{clk:.0f}" for _, m, n, *_ in hits(F22, clk, tb=0.0)))
    print("Not locked (no program, both RT 51.1 k): 1 x VM - 1 x 5V anywhere from 0")
