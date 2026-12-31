"""Plugging and unplugging while the board runs: how deep do 5V and 2V2 dip, does the FPGA start anew, does anything flow back?

    uv run --group docs python docs/simulations/supply_changeover/supply_changeover.py            (about 40 s)

Small board and array. A circuit of ten nodes, solved step by step (backward Euler); the chips are small state machines
made from their data sheets, for no maker's model of them exists:

  port - eFuse (TPS259470A) \\
  port - eFuse (TPS259470A) - 5V_SW - \\
                       5V_CAR - switch (TPS2116) - 5V - regulator - 3V3
                                                    \\- own converter (TPS62A02A) - 2V2_REG \\
                                                                        2V2_CAR - switch (TPS2116) - 2V2 - regulator - 1V1

The carrier's 5 V does three things: it feeds the board, it chooses the source of both switches (above 4.0 to 4.6 V), and
through a transistor (Q902, threshold 1.0 to 2.5 V) it holds the board's own 2.2 V converter off.
"""
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import style as st  # noqa: E402

NODES = ["A", "B", "SW", "C5", "V5", "R22", "C22", "V22", "V33", "V11"]
IX = {n: i for i, n in enumerate(NODES)}
REGS = [(IX["V5"], IX["V33"], 3.3, 0.4), (IX["V22"], IX["V11"], 1.1, 0.5)]        # volts; ohm when the input is too low (LD39100, TLV758P)
POR = 0.77, 0.87          # ECP5: the core below this and the FPGA forgets its program (data sheet, power-on reset, falling)
U = 1e-6
# Capacitance left at the working voltage (X5R ceramics lose 20-50 %), F; loads in A, at their peak
SMALL = dict(cap=dict(A=1.5 * U, B=1.0 * U, SW=2.5 * U, C5=7 * U, V5=84 * U, R22=36 * U, C22=8 * U, V22=19 * U,
                      V33=26 * U, V11=30 * U), i33=0.47, i11=0.40, i18=0.13)
ARRAY = dict(cap=dict(A=1.5 * U, B=1.0 * U, SW=1.5 * U, C5=8 * U, V5=37 * U, R22=36 * U, C22=9 * U, V22=19 * U,
                      V33=26 * U, V11=30 * U), i33=0.47, i11=0.40, i18=0.52)
MORE = 47 * U                   # of the 84 uF on 5V: C934 to C937, 4 x 22 uF against the dip between two ports
BLEED = 1 / (1 / 1e3 + 1 / 43e3)  # empties the carrier's 5 V when it is off: R915, 1 k, beside the divider of 33 k + 10 k
LIMIT, FAST = 1.34, 2.68        # the eFuse's limit (2.49 k) and the current at which it cuts at once


class Fuse:
    """TPS259470A: ideal diode with 28 mohm, cuts at twice its limit, 50 us (more: `wake`) to conduct again after blocking."""
    def __init__(self, a, b, on, wake=50e-6):
        self.a, self.b, self.state, self.t, self.wake = IX[a], IX[b], "on" if on else "off", 0.0, wake
        self.back = 0.0

    def step(self, t, dt, v):
        d = v[self.a] - v[self.b]
        if v[self.a] < 2.42:
            self.state = "off"
        elif self.state == "off" and v[self.a] > 2.53:
            self.state, self.t, self.v0 = "ramp", t + 1.5e-3, None        # delay, then 0.6 V/ms
        elif self.state == "ramp" and t > self.t and v[self.b] > v[self.a] - 0.05:
            self.state = "on" if d > -0.0293 else "blocked"
        elif self.state in ("on", "limit") and d < -0.0293:
            self.state = "blocked"
        elif self.state == "blocked" and d > 0.104:
            self.state, self.t = "wakes", t + self.wake
        elif self.state == "wakes" and t > self.t:
            self.state = "on"
        elif self.state == "on" and d / 0.028 > FAST:
            self.state, self.t = "cut", t + 30e-6
        elif self.state == "cut" and t > self.t:
            self.state = "limit"
        elif self.state == "limit" and d / 0.028 < LIMIT:
            self.state = "on"

    def stamp(self, g, j, t, dt, v):
        if self.state == "on":
            link(g, j, self.a, self.b, 0.028)
        elif self.state == "limit":
            push(j, self.a, self.b, LIMIT)
        elif self.state == "ramp" and t > self.t:
            want = min(0.61e3 * (t - self.t), v[self.a])
            if want > v[self.b]:
                hold(g, j, self.b, want, 0.05); j[self.a] -= max(0, (want - v[self.b]) / 0.05)


class Switch:
    """TPS2116 with priority: input 1 while the divider's pin is above 1 V, else input 2; both off for `gap` in between;
    blocks an output that is higher than its input; from under 1 V it starts softly."""
    def __init__(self, in1, in2, out, gap, first, at, r=0.045):
        self.inp, self.out, self.gap, self.use, self.at, self.r = (IX[in1], IX[in2]), IX[out], gap, first, at, r
        self.free, self.soft, self.back = 0.0, None, 0.0

    def step(self, t, dt, v):
        want = 0 if v[IX["C5"]] > self.at else 1
        if want != self.use:
            self.use, self.free, self.soft = want, t + self.gap, None
        i, o = v[self.inp[self.use]], v[self.out]
        if i < 1.6:
            self.soft = None if o >= 1 else "wait"
        elif t > self.free and self.soft in (None, "wait") and o < 1 and i - o > 0.3:
            self.soft = t + 1.2e-3                                      # delay, then up in about 1 ms
        elif isinstance(self.soft, float) and t > self.soft and o > i - 0.06:
            self.soft = None

    def stamp(self, g, j, t, dt, v):
        i = self.inp[self.use]
        if t < self.free or v[i] < 1.6 or self.soft == "wait" or v[i] - v[self.out] < -0.042:
            return
        if self.soft is None:
            link(g, j, i, self.out, self.r)
        elif t > self.soft:
            want = min(2000 * (t - self.soft), v[i])
            if want > v[self.out]:
                hold(g, j, self.out, want, 0.05); j[i] -= (want - v[self.out]) / 0.05


def link(g, j, a, b, r):
    g[a, a] += 1 / r; g[b, b] += 1 / r; g[a, b] -= 1 / r; g[b, a] -= 1 / r


def hold(g, j, a, v, r):
    g[a, a] += 1 / r; j[a] += v / r


def push(j, a, b, i):
    j[a] -= i; j[b] += i


def run(board, plan, times, at=4.3, q902=1.7, wake=50e-6, bleed=BLEED, more=0.0, drain=0.0, extra=0.0):
    """plan(t) -> dict of voltages of the sources A, B, C5, C22, or None where nothing is plugged.
    times: [(until, step)]. bleed: ohm that empty the carrier's 5 V when it is off; more: capacitance of the
    carrier still joined to it; drain: amperes the carrier's own loads take from it down to 2.4 V;
    extra: more on 5V. Returns t, volts, and what flowed back into each source (A s)."""
    v = np.zeros(10)
    s = plan(0.0)
    for n in ("A", "B"):
        v[IX[n]] = s[n] or 0
    on = max(v[IX["A"]], v[IX["B"]])
    v[IX["SW"]] = on
    car = s["C5"] is not None
    v[IX["C5"]], v[IX["C22"]] = (s["C5"], s["C22"]) if car else (0, 0)
    v[IX["V5"]] = s["C5"] if car else on - 0.05
    v[IX["R22"]] = 0 if car else 2.28
    v[IX["V22"]] = s["C22"] - 0.03 if car else 2.25
    v[IX["V33"]], v[IX["V11"]] = 3.3, 1.1
    fuses = [Fuse("A", "SW", v[IX["A"]] > 3, wake), Fuse("B", "SW", v[IX["B"]] > 3, wake)]
    for f in fuses:
        if f.state == "on" and v[f.a] < on - 0.03:
            f.state = "blocked"
    sw5 = Switch("C5", "SW", "V5", 8e-6, 0 if car else 1, at)
    sw2 = Switch("C22", "R22", "V22", 18e-6, 0 if car else 1, at)
    buck = dict(on=not car, t=-1.0)
    cap = np.array([board["cap"][n] for n in NODES])
    cap[IX["C5"]] += more
    cap[IX["V5"]] += extra
    drop, busy = [False, False], 0.0
    t, out, ts, flow = 0.0, [], [], dict(C5=0.0, C22=0.0, A=0.0, B=0.0)
    while t < times[-1][0] - 1e-9:
        dt = next(d for until, d in times if t < until - 1e-9)
        if t < busy:
            dt = min(dt, 2e-6)
        s = plan(t)
        for x in (*fuses, sw5, sw2):
            x.step(t, dt, v)
        g, j = np.diag(cap / dt + 1e-9), cap / dt * v
        for n, r in (("A", 0.12), ("B", 0.12), ("C5", 0.06), ("C22", 0.06)):
            if s[n] is not None:
                hold(g, j, IX[n], s[n], r)
        g[IX["C5"], IX["C5"]] += 1 / bleed
        if s["C5"] is None:
            j[IX["C5"]] -= drain if v[IX["C5"]] > 2.4 else 0
        for x in (*fuses, sw5, sw2):
            x.stamp(g, j, t, dt, v)
        # own converter: off while the carrier's 5 V holds its EN low, or without 5 V
        run_it = v[IX["C5"]] < q902 and v[IX["V5"]] > (2.3 if buck["on"] else 2.4)
        if run_it and not buck["on"]:
            buck["t"], busy = t + 0.1e-3, t + 6e-3                      # small steps while it starts
        buck["on"] = run_it
        want = 2.28 * min(1, max(0, (t - buck["t"]) / 1e-3)) if run_it else 0
        r22 = v[IX["R22"]]
        if want > r22 - 0.05:
            i = np.clip((want - r22) / 0.03, 0, 2.7)
            if i < 2.7:
                hold(g, j, IX["R22"], want, 0.03)
            else:
                j[IX["R22"]] += 2.7
            j[IX["V5"]] -= i * r22 / 0.85 / max(v[IX["V5"]], 2)
        elif r22 > 0.05 and not run_it:
            j[IX["R22"]] -= 0.076                                       # it empties its output when off
        load = np.zeros(10)
        load[IX["V33"]] = board["i33"] * min(1, max(0, v[IX["V33"]] / 2.6))
        load[IX["V11"]] = board["i11"] * min(1, max(0, v[IX["V11"]] / 0.9))
        load[IX["V22"]] = board["i18"] * min(1, max(0, (v[IX["V22"]] - 0.3) / 1.5))
        # the two linear regulators: hold their volts, or are a resistor when their input is too low
        for _ in range(3):
            gg, jj = g.copy(), j - load
            for k, (x, y, set_, r) in enumerate(REGS):
                if drop[k]:
                    link(gg, jj, x, y, r)
                else:
                    gg[y, y] += 50; jj[y] += 50 * set_; gg[x, y] -= 50; jj[x] -= 50 * set_
            new = np.linalg.solve(gg, jj)
            now = [new[y] < set_ if d else (new[x] - new[y]) / r < 50 * (set_ - new[y])
                   for d, (x, y, set_, r) in zip(drop, REGS)]
            if now == drop:
                break
            drop = now
        v = np.maximum(new, 0)
        for n, r in (("A", 0.12), ("B", 0.12), ("C5", 0.06), ("C22", 0.06)):
            if s[n] is not None:
                flow[n] += max(0, v[IX[n]] - s[n]) / r * dt
        t += dt
        ts.append(t); out.append(v)
    return np.array(ts), np.array(out), flow


def leaves(t0, usb=5.0):
    return lambda t: dict(A=usb, B=None, C5=4.95 if t < t0 else None, C22=2.28 if t < t0 else None)


def comes(t0, usb=5.0, rate=0.61e3):
    """The carrier's rails come up through its eFuse; its 2.2 V converter starts when its 5 V is above 2.4 V."""
    def plan(t):
        up = min(4.95, rate * (t - t0))
        late = max(0, t - t0 - 2.4 / rate - 0.1e-3) / 1e-3
        return dict(A=usb, B=None, C5=up if t > t0 else None, C22=min(2.32, 2.32 * late) if t > t0 else None)
    return plan


def other_port(t0, high=5.2, low=4.8):
    return lambda t: dict(A=high if t < t0 else None, B=low, C5=None, C22=None)


def usb_only(t0, on):
    """The carrier feeds; a USB port is plugged in or pulled."""
    return lambda t: dict(A=5.2 if (t > t0) == on else None, B=None, C5=4.95, C22=2.28)


def gap(t, v, node="V11", below=POR[1]):
    bad = t[v[:, IX[node]] < below]
    return (bad[-1] - bad[0], bad[0]) if len(bad) else (0.0, None)


FINE = [(1e-3, 5e-6), (3e-3, 0.5e-6)]
CASES = [  # what, plan, keywords of run, steps, boards
    ("carrier leaves, cable pulled, typical", leaves(1e-3), {}, FINE + [(0.7, 50e-6)], 2),
    ("  shortest: switch at 4.0 V, Q902 at 2.5 V", leaves(1e-3), dict(at=4.0, q902=2.5), FINE + [(0.7, 50e-6)], 2),
    ("  longest: switch at 4.6 V, Q902 at 1.0 V", leaves(1e-3), dict(at=4.6, q902=1.0), FINE + [(0.7, 50e-6)], 2),
    ("carrier switched off, cable stays, typical", leaves(1e-3), dict(more=350 * U, drain=0.5), FINE + [(3, 1e-3)], 2),
    ("  longest: switch at 4.6 V, Q902 at 1.0 V", leaves(1e-3), dict(more=350 * U, drain=0.5, at=4.6, q902=1.0), FINE + [(3, 1e-3)], 2),
    ("  typical, without the 1 k", leaves(1e-3), dict(more=350 * U, drain=0.5, bleed=43e3), FINE + [(25, 2e-3)], 2),
    ("carrier comes", comes(1e-3), {}, [(30e-3, 2e-6)], 2),
    ("higher of two USB ports pulled", other_port(1e-3), {}, FINE, 1),
    ("  the other eFuse wakes in 100 us", other_port(1e-3), dict(wake=100e-6), FINE, 1),
    ("  as the first, without the 4 x 22 uF", other_port(1e-3), dict(extra=-MORE), FINE, 1),
    ("carrier feeds, USB plugged in", usb_only(1e-3, True), {}, [(15e-3, 2e-6)], 2),
    ("carrier feeds, USB pulled", usb_only(1e-3, False), {}, [(15e-3, 2e-6)], 2)]


def main():
    res = {}
    for name, board in (("small board", SMALL), ("array", ARRAY)):
        print(name)
        for i, (what, plan, kw, times, boards) in enumerate(CASES):
            if name == "array" and boards == 1:
                continue                                                  # it has one USB port
            t, v, flow = run(board, plan, times, **kw)
            lost, since = gap(t, v)
            m = t > 0.5e-3
            low = {n: v[m, IX[n]].min() for n in ("V5", "V33", "V22", "V11")}
            res[name, i] = (t, v, lost)
            print(f"  {what:46s} lowest 5V {low['V5']:.2f}, 3V3 {low['V33']:.2f}, 2V2 {low['V22']:.2f}, 1V1 {low['V11']:.2f} V; "
                  f"core below {POR[1]} V for {lost * 1e3:.1f} ms; back into carrier {flow['C5'] * 1e6 + flow['C22'] * 1e6:.1f} uC, "
                  f"USB {1e6 * (flow['A'] + flow['B']):.1f} uC")
    draw(res)


def draw(res):
    key = [(st.FAINT, "5 V of the carrier"), (st.BLUE, "5 V of the board"), (st.ORANGE, "2.2 V"), (st.AQUA, "1.1 V, FPGA core")]
    fig, axes = st.figure("When the carrier comes or goes, the FPGA loses its core supply and starts again; 5 V holds",
                          "Small board, a USB port plugged in all the time, peak load, typical thresholds.", 5.9, cols=2, sharey=True, key=key)
    for ax, i, title, end, scale in ((axes[0], 0, "The cable to the carrier is pulled", 20, 1), (axes[1], 6, "The carrier comes", 14, 1)):
        t, v, lost = res["small board", i]
        x = (t - 1e-3) * 1e3
        for n, c in (("C5", st.FAINT), ("V5", st.BLUE), ("V22", st.ORANGE), ("V11", st.AQUA)):
            ax.plot(x, v[:, IX[n]], color=c)
        _, since = gap(t, v)
        a = (since - 1e-3) * 1e3
        b = a + lost * 1e3
        ax.annotate("", (a, 3.0), (b, 3.0), arrowprops=dict(arrowstyle="<->", color=st.BAD, lw=1.8, shrinkA=0, shrinkB=0))
        ax.annotate(f"FPGA without core: {lost * 1e3:.0f} ms", ((a + b) / 2, 3.0), xytext=(0, 5), textcoords="offset points", ha="center",
                    color=st.BAD, fontsize=11.5)
        ax.set(xlim=(-end * 0.05, end), ylim=(0, 5.6), xlabel="time, ms")
        ax.set_title(title)
    axes[0].set_ylabel("voltage, V")
    st.save(fig, HERE / "highlight.png")

    fig, axes = st.figure("Pulling the higher of two USB ports: the ceramics on 5 V bridge the time until the other eFuse conducts",
                          "Small board, ports at 5.2 and 4.8 V, peak load. The eFuse needs typically 50 us to conduct again; no maximum is given.",
                          5.6, cols=2, sharey=True, key=[(st.BLUE, "5 V of the board"), (st.ORANGE, "3.3 V")])
    for ax, i, title in ((axes[0], 9, "Without the 4 x 22 uF"), (axes[1], 7, "With them, as fitted")):
        t, v, _ = res["small board", i]
        x = (t - 1e-3) * 1e6
        ax.plot(x, v[:, IX["V5"]], color=st.BLUE); ax.plot(x, v[:, IX["V33"]], color=st.ORANGE)
        st.limit(ax, 2.97, "network chip: 2.97 V", side="left", above=False)
        k = v[:, IX["V33"]].argmin()
        ax.plot(x[k], v[k, IX["V33"]], "o", ms=9, color=st.ORANGE, mec="white", mew=1.5)
        st.label(ax, x[k], v[k, IX["V33"]], f"{v[k, IX['V33']]:.1f} V", dx=6, dy=-17)
        ax.set(xlim=(-30, 300), ylim=(0, 5.6), xlabel="time, us")
        ax.set_title(title)
    axes[0].set_ylabel("voltage, V")
    st.save(fig, HERE / "two_ports.png")

    fig, ax = st.figure("With 1 kilohm at the carrier's 5 V the FPGA is back in a fraction of a second",
                        "Time without core supply on the small board, a USB port plugged in. Bar: typical; line: longest.", 4.0)
    rows = [("carrier comes", 6, None), ("cable pulled", 0, 2), ("carrier off, cable stays", 3, 4), ("the same without the 1 kilohm", 5, None)]
    for y, (name, i, most) in enumerate(rows):
        typ = res["small board", i][2]
        ax.barh(y, typ, 0.55, color=st.BLUE)
        far = typ
        if most:
            far = res["small board", most][2]
            ax.plot([typ, far], [y, y], color=st.INK, lw=1.8); ax.plot([far] * 2, [y - 0.13, y + 0.13], color=st.INK, lw=1.8)
        say = lambda s: f"{s * 1e3:.0f} ms" if s < 1 else f"{s:.0f} s"
        ax.annotate(say(typ) + (f", at most {say(far)}" if most else ""), (far, y), xytext=(8, 0), textcoords="offset points", va="center")
    ax.set_xscale("log"); ax.set_xlim(1e-3, 200)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows]); ax.tick_params(axis="y", length=0, labelcolor=st.INK)
    ax.set_xticks([1e-3, 1e-2, 0.1, 1, 10, 100], ["1 ms", "10 ms", "0.1 s", "1 s", "10 s", "100 s"]); ax.minorticks_off()
    ax.grid(axis="y", visible=False); ax.set_xlabel("time without core supply (logarithmic)")
    st.save(fig, HERE / "how_long.png")


if __name__ == "__main__":
    main()
