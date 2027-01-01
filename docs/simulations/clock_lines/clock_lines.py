"""The microphone clock on its real, branched lines: does every microphone see one clean edge?

    uv run --group docs python docs/simulations/clock_lines/clock_lines.py              (half a minute; reads the boards)
    ... clock_lines.py --corners    the coil over all corners, on the three worst nets of each board (a minute)
    ... clock_lines.py --mixed      the small board with its two types of microphone, over what the second one's input may be (a minute)

Every clock net of the small board (8) and of the array (52) is read from the KiCad files (topology.py) and driven with
the 4.8 MHz clock, at the typical values and at corners of buffer, copper and microphone.

Model: buffer = voltage source with ramps behind ROUT; each piece of track = a line with its wave impedance, delay and
loss; each microphone = a capacitor. The circuit is linear, so it is solved harmonic by harmonic over one period of the
clock (up to 20 GHz) and added up: from the far ends back to the buffer for the impedance, then forward for the volts.
"""
import csv
import itertools
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import style as st  # noqa: E402
from topology import ROOT, lines  # noqa: E402

VDD, CLOCK = 1.8, 4.8e6
HIGH, LOW = 0.65 * VDD, 0.35 * VDD           # the microphone switches between these (SPH0655LM4H-1, table 6)
HYST = 0.05 * VDD, 0.20 * VDD                # and its two thresholds are this far apart: least, most
N = 1 << 13
T = np.arange(N) / N / CLOCK
F = np.fft.rfftfreq(N, 1 / CLOCK / N)
W = 2j * np.pi * F
W[0] = 1e3j
# rout ohm; z ohm and ps/mm of the tracks; cap F a microphone; ramp s of the source behind rout; series ohm, coil H: the part
# fitted in the place at the buffer's output (0402, now 0 ohm); of {microphone: F} where one differs from cap
TYPICAL = dict(rout=60, z=50, cap=15e-12, ps=6.0, ramp=0.15e-9, series=0, coil=None)
CORNERS = dict(rout=(40, 60, 80), z=(45, 50, 55), cap=(5e-12, 8e-12, 15e-12, 20e-12), ps=(6.0,), ramp=(0.3e-9, 0.6e-9, 1.2e-9),
               series=(0,), coil=(None,))
COPPER, TAND = 5.0, 0.018                    # dB/m at 1 GHz, growing with the root of frequency; loss tangent of FR4


# Coils that fit the place: H, ohm, self-resonance Hz, Q at 100 MHz (JLCPCB's data of the two Sunlord parts; Q and resonance are minima)
COILS = {"33 nH": (33e-9, 0.8, 1.3e9, 8), "47 nH": (47e-9, 1.1, 1.0e9, 8)}


def coil(henry, ohm, resonance, q):
    """Impedance of a real coil: its losses grow with the root of frequency, and its own capacitance lies beside it."""
    x = abs(W) * henry
    z = ohm + x / q * np.sqrt(1e8 / np.maximum(F, 1e4)) + W * henry
    return z / (1 + W * z / ((2 * np.pi * resonance) ** 2 * henry))


def simulate(net, p):
    """One period of the clock at every microphone of a net: {microphone: volts}, rising edge at t = 0."""
    kids = {}
    for a, b, mm, _ in net["edges"]:
        kids.setdefault(a, []).append((b, mm))
    mic = {i: p.get("of", {}).get(m, p["cap"]) for m, i in net["mics"].items()}
    delay = p["ps"] * 1e-12
    per_mm = W * delay + 1e-3 * (COPPER / 8.686 * np.sqrt(F / 1e9)) + np.pi * F * TAND * delay

    def seen(load, mm):                       # admittance at the near end of a line
        g, y = np.tanh(per_mm * mm), load * p["z"]
        return (y + g) / (1 + y * g) / p["z"]

    def at(i):                                # admittance of a node with all behind it
        return W * mic.get(i, 0) + sum(seen(at(j), mm) for j, mm in kids.get(i, []))

    volts = {}

    def forward(i, v, mm, load):
        volts[i] = v / (np.cosh(per_mm * mm) + load * p["z"] * np.sinh(per_mm * mm))
        for j, d in kids.get(i, []):
            forward(j, volts[i], d, at(j))

    first, load = max(net["stub"], 0.4), at(net["source"])
    part = p["series"] + (coil(*p["coil"]) if p["coil"] else 0)
    behind = load / (1 + load * part)         # what the piece from the buffer to that part sees
    half = 0.5 / CLOCK
    ramp = lambda t: np.clip(t / p["ramp"], 0, 1)
    source = np.fft.rfft(VDD * (ramp(T) - ramp(T - half)))
    pin = source / (1 + p["rout"] * seen(behind, first))
    g = per_mm * first
    forward(net["source"], pin / (np.cosh(g) + behind * p["z"] * np.sinh(g)) / (1 + load * part), 0, load)
    return {m: np.fft.irfft(volts[i], N) for m, i in net["mics"].items()}


def judge(v, LOW=LOW, HIGH=HIGH):
    """The rising edge at one microphone (the falling one is the same, upside down).
    edge: from LOW to HIGH for good. back: how far the edge falls back between the two thresholds, V."""
    v = v[:N // 2]
    first = np.argmax(v > LOW)
    last = np.nonzero(v < HIGH)[0][-1] + 1
    part = np.clip(v[first:last + 1], LOW, HIGH)
    back = float((np.maximum.accumulate(part) - part).max())
    return dict(first=T[first], last=T[last], edge=T[last] - T[first], back=back, peak=float(v.max()))


CHOSEN = "47 nH"


def study(p_list, nets):
    """[net][corner] = {microphone: judge}"""
    return [[{m: judge(v) for m, v in simulate(n, p).items()} for p in p_list] for n in nets]


def read():
    out = []
    for board, name in (("small board", "tile/tile"), ("array", "array/array")):
        for net, t in lines(ROOT / f"hardware/{name}.kicad_pcb", "MCLK").items():
            if all(m.startswith("MK") for m in t["mics"]):
                out.append((board, net.replace("Microphones/", ""), t))
    return out


def draw_edge(net, name, worst):
    fig, axes = st.figure(f"With 0 ohm the edge falls back between the two thresholds; a coil of {CHOSEN} makes it clean",
                          f"One rising clock edge on line {name} of the small board, typical values. Blue: microphone {worst}. Grey: the other three.",
                          5.6, cols=2, sharey=True)
    for ax, part, title in zip(axes, (None, COILS[CHOSEN]), ("0 ohm fitted", f"{CHOSEN} fitted")):
        waves = simulate(net, dict(TYPICAL, coil=part))
        ax.axhspan(LOW, HIGH, color="#f7e3e1", lw=0, zorder=0)
        for m, v in waves.items():
            if m != worst:
                ax.plot(T * 1e9, v, color=st.FAINT, lw=1.6)
        v = waves[worst]
        ax.plot(T * 1e9, v, color=st.BLUE, lw=2.8)
        j = judge(v)
        ax.set_title(f"{title}: falls back by {j['back'] * 1e3:.0f} mV")
        ax.text(11.8, HIGH - 0.03, "surely high above", color=st.BAD, fontsize=11.5, ha="right", va="top")
        ax.text(11.8, LOW + 0.03, "surely low below", color=st.BAD, fontsize=11.5, ha="right", va="bottom")
        ax.set(xlim=(0, 12), ylim=(-0.1, 2.0), xlabel="time, ns")
    axes[0].set_ylabel("voltage at the microphone, V")
    st.save(fig, HERE / "highlight.png")


def draw_all(nets, before, after):
    """Every microphone as a dot: how far its edge falls back, with 0 ohm and with the coil."""
    fig, axes = st.figure("With the coil no microphone comes near the 90 mV at which a second clock edge becomes possible",
                          "Every dot is one microphone, typical values: how far its clock edge falls back between the thresholds.",
                          5.4, cols=2, sharey=True)
    for ax, board in zip(axes, ("small board", "array")):
        for x, res, colour in ((0, before, st.ORANGE), (1, after, st.BLUE)):
            v = np.sort([j["back"] * 1e3 for (b, *_), r in zip(nets, res) if b == board for j in r[0].values()])
            row, spread = np.round(v / 6), np.zeros(len(v))
            for q in np.unique(row):
                k = np.flatnonzero(row == q)
                spread[k] = (np.arange(len(k)) - (len(k) - 1) / 2) * min(0.026, 0.8 / len(k))
            ax.plot(x + spread, v, "o", ms=6.5, color=colour, mec="white", mew=0.6, clip_on=False)
            ax.annotate(f"{sum(v > 90)} of {len(v)}\nabove", (x, 205), ha="center", va="bottom", fontsize=12)
        st.limit(ax, 90, "least hysteresis: 90 mV", side="mid")
        ax.set(xlim=(-0.5, 1.5), ylim=(0, 235))
        ax.set_xticks([0, 1], ["0 ohm", CHOSEN]); ax.tick_params(axis="x", labelcolor=st.INK, labelsize=12.5)
        ax.grid(axis="x", visible=False)
        ax.set_title(board[0].upper() + board[1:])
    axes[0].set_ylabel("edge falls back by, mV")
    st.save(fig, HERE / "all_microphones.png")


def tell(word, nets, res):
    for name in ("small board", "array"):
        x = [(j["back"], j["edge"], j["peak"], f"{net} {m}") for (b, net, _), r in zip(nets, res) if b == name
             for c in r for m, j in c.items()]
        w = max(x)
        print(f"{word:16s}{name:12s} falls back {w[0] * 1e3:4.0f} mV at most ({w[3]}), above 90 mV at {sum(i[0] > HYST[0] for i in x)} of {len(x)}; "
              f"slowest edge {max(i[1] for i in x) * 1e9:.1f} ns; peak {max(i[2] for i in x) / VDD * 1.98:.2f} V at a supply of 1.98 V")


def mixed():
    """The small board as it is built: SPH0641LU4H-1 on half of the places. Its data sheet gives no input capacitance (its sister
    SPH0641LM4H-1: 5 pF) and no hysteresis; it switches between 0.3 and 0.7 of the supply."""
    rows = csv.DictReader(r for r in (ROOT / "docs/array-32.csv").read_text().splitlines() if r[0] != "#")
    second = {f"MK{i}" for i, r in enumerate(rows, 1) if r["part"] == "SPH0641LU4H-1"}
    nets = [n for b, _, n in read() if b == "small board"]
    wide = dict(CORNERS, cap=(8e-12, 15e-12, 20e-12))
    for pf in (3, 5, 8, 15, 20):
        for c in ("0 ohm", CHOSEN):
            some = dict(coil=COILS.get(c), of={m: pf * 1e-12 for m in second})
            for word, ps in (("typical", [dict(TYPICAL, **some)]), ("corners", [dict(zip(wide, v)) | some for v in itertools.product(*wide.values())])):
                x = [(j["back"], j["edge"], v.min(), v.max(), m) for n in nets for p in ps for m, v in simulate(n, p).items()
                     for j in [judge(v, 0.3 * VDD, 0.7 * VDD) if m in second else judge(v)]]
                print(f"second type {pf:2d} pF, {c}, {word}: falls back {max(x)[0] * 1e3:3.0f} mV at most ({max(x)[4]}), above 90 mV at "
                      f"{len({i[4] for i in x if i[0] > HYST[0]})} of 32; slowest edge {max(i[1] for i in x) * 1e9:.1f} ns; "
                      f"{min(i[2] for i in x) * 1.1:.2f} to {max(i[3] for i in x) * 1.1:.2f} V at a supply of 1.98 V")


def main():
    if "--mixed" in sys.argv:
        return mixed()
    nets = read()
    before = study([TYPICAL], [n for *_, n in nets])
    after = study([dict(TYPICAL, coil=COILS[CHOSEN])], [n for *_, n in nets])
    tell("0 ohm", nets, before)
    for ohm in (15, 33):
        tell(f"{ohm} ohm", nets, study([dict(TYPICAL, series=ohm)], [n for *_, n in nets]))
    for c in COILS:
        tell(c, nets, after if c == CHOSEN else study([dict(TYPICAL, coil=COILS[c])], [n for *_, n in nets]))
    order = sorted(range(len(nets)), key=lambda i: -max(j["back"] for j in before[i][0].values()))
    worst = [[i for i in order if nets[i][0] == b][:3] for b in ("small board", "array")]
    print("three worst lines with 0 ohm:", "; ".join(", ".join(nets[i][1] for i in w) for w in worst))
    if "--corners" in sys.argv:
        some = [i for w in worst for i in w]
        corners = [dict(zip(CORNERS, c)) for c in itertools.product(*CORNERS.values())]
        for c, k in (("0 ohm", 1), *((c, k) for c in COILS for k in (0.95, 1.05))):
            part = (COILS[c][0] * k, *COILS[c][1:]) if c in COILS else None
            tell(f"{c}{'' if k == 1 else ' %+.0f %%' % (100 * k - 100)}", [nets[i] for i in some],
                 study([dict(p, coil=part) for p in corners], [nets[i][2] for i in some]))
        return
    board, name, net = nets[worst[0][0]]
    draw_edge(net, name, max(before[worst[0][0]][0].items(), key=lambda x: x[1]["back"])[0])
    draw_all(nets, before, after)


if __name__ == "__main__":
    main()
