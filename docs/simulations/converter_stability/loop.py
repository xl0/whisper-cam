#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 whisper-cam contributors
"""Loop gain and phase margin of the carrier's converters, two of them with capacitors behind an eFuse.

    uv run --group docs python docs/simulations/converter_stability/loop.py            corners per rail (seconds)
    ... loop.py --sweep     the lowest margin over all tolerances, also with the gain or the zero 30 % off (20 s)
    ... loop.py --plots     the pictures of this folder (25 s)

TPS54620 (TI SLVS949F), locked to 914 kHz: error amplifier 1300 uS, 2.4 Mohm; the network at COMP (R in series
with C, Cp beside them); 16 A/V; a sampling term at half the switching frequency, no slope compensation
(TI: the true crossover is lower).
The output network is solved as a circuit:

    converter output: ceramics, FB divider
      - eFuse resistance Re - output: polymer with ESR, more capacitance Cx downstream, the load

Re is the FET (28 mOhm) and copper. Below about 0.6 A the eFuse regulates a 17 mV drop, so its FET is
up to 17 mV / I: swept. Its blocking of reverse current is not modelled; "eFuse off" (ceramics alone,
as while the eFuse ramps) is the other extreme.
"""
import argparse
import itertools
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

F = np.logspace(2, 6.3, 900)
S = 2j * np.pi * F
# As on the board: 3 x 22 uF at each converter; behind the eFuses 2 x 330 uF (VM) and 330 uF (5V); Wi-Fi has no eFuse and
# 2 x 10 uF more at the card's socket. The 22 uF at the array's plug and what the plugged boards add are Cx, 0 to 100 uF.
#          vout, fsw, L, R top; ceramics (min, max effective at bias); polymer; its ESR; load
RAILS = {
    "VM": dict(vo=4.10, fsw=914e3, l=2.2e-6, r1=41.2e3, cer=(35e-6, 66e-6), poly=(528e-6, 800e-6),
               esr=(0.0025, 0.0075, 0.025), iout=(0.1, 0.5, 2, 4), vin=(5.9, 7.2, 9.45), comp=(5.1e3, 10e-9, 47e-12)),
    "5V": dict(vo=4.98, fsw=914e3, l=2.2e-6, r1=52.3e3, cer=(30e-6, 60e-6), poly=(260e-6, 400e-6),
               esr=(0.005, 0.015, 0.05), iout=(0.1, 0.5, 2, 4), vin=(5.9, 7.2, 9.45), comp=(5.1e3, 10e-9, 47e-12)),
    "WIFI": dict(vo=3.32, fsw=914e3, l=2.2e-6, r1=31.6e3, cer=(45e-6, 86e-6), poly=(0, 0),
                 esr=(0,), iout=(0.02, 0.3, 1, 2), vin=(5.9, 7.2, 9.45), comp=(5.1e3, 10e-9, 47e-12)),
}
#          Cff, Rff, ceramics
CHOSEN = {n: (0, 0, r["cer"]) for n, r in RAILS.items()}
# name: polymer capacitance and ESR
AGES = {"VM": {"new": (660e-6, 0.008), "aged": (528e-6, 0.02)}, "5V": {"new": (330e-6, 0.015), "aged": (264e-6, 0.040)}, "WIFI": {}}
GM_EA, R_EA, GM_PS = 1300e-6, 2.4e6, 16.0


def loop(vo, vin, fsw, l, r1, cer, poly, esr, re, cx, iout, cff=0, rff=0, gain=1.0, zero=1.0,
         r2=None, net=None):
    """T(f). poly = cx = 0: the eFuse is off."""
    y = 1 / (0.002 + 1 / (S * cer))
    if poly or cx:
        behind = iout / vo + S * cx / (1 + S * cx * 0.003)
        if poly:
            behind = behind + 1 / (esr + 1 / (S * poly))
        y = y + 1 / (re + 1 / behind)
    else:
        y = y + iout / vo
    r2 = r2 or r1 * 0.8 / (vo - 0.8)
    top = 1 / (1 / r1 + S * cff / (1 + S * cff * rff))
    rc, cc, cp = net
    z = 1 / (1 / R_EA + 1 / (rc * zero + 1 / (S * cc)) + S * cp)
    return r2 / (top + r2) * gain * GM_EA * z * GM_PS / y / (1 + S / (np.pi * fsw) + (S / (np.pi * fsw)) ** 2)


def margins(t):
    """(phase margin deg, last crossover Hz, gain margin dB)."""
    mag, ph = np.abs(t), np.degrees(np.angle(t))
    cross = np.where((mag[:-1] >= 1) != (mag[1:] >= 1))[0]
    wrap = np.where((np.abs(np.diff(ph)) > 180))[0]
    pm = min(180 - abs(ph[i]) for i in cross)
    gm = min((-20 * np.log10(mag[i]) for i in wrap if mag[i] < 1), default=np.inf)
    return pm, F[cross[-1]], gm


def corners():
    for name, r in RAILS.items():
        for title, (cff, rff, cer) in (("as drawn", CHOSEN[name]),):
            print(f"\n{name}, {title}: Cff {cff * 1e12:.0f} pF, Rff {rff / 1e3:g} k, ceramics "
                  f"{cer[0] * 1e6:g}-{cer[1] * 1e6:g} uF. Phase margin @ crossover, 7.2 V in, typical ceramics")
            print("  polymer        light load        full load")
            typ = sum(cer) / 2
            common = dict(vo=r["vo"], vin=7.2, net=r.get("comp"), fsw=r["fsw"], l=r["l"], r1=r["r1"], cer=typ, cff=cff,
                          rff=rff, cx=0)
            rows = [(age, c, esr) for age, (c, esr) in AGES[name].items()] + [("eFuse off", 0, 0)]
            for age, poly, esr in rows:
                out = []
                for iout, re in ((r["iout"][0], 0.17), (r["iout"][-1], 0.035)):
                    pm, fc, gm = margins(loop(**common, poly=poly, esr=esr, re=re, iout=iout))
                    out.append(f"{pm:3.0f} @ {fc / 1e3:5.1f} k")
                print(f"  {age:10s} " + "    ".join(f"{o:>14s}" for o in out))


def worst(name, cff, rff, cer, gain=1.0, zero=1.0):
    r = RAILS[name]
    low, gm_low = 999, np.inf
    for c, iout, vin in itertools.product((cer[0], sum(cer) / 2, cer[1]), r["iout"], r["vin"]):
        nets = [(0, 0, 0, 0)] + (r["poly"][0] > 0) * list(itertools.product(
            (r["poly"][0], sum(r["poly"]) / 2, r["poly"][1]), r["esr"],
            (0.02, 0.08, max(0.028, 0.017 / iout)), (0, 47e-6, 100e-6)))
        for poly, esr, re, cx in nets:
            pm, _, gm = margins(loop(r["vo"], vin, r["fsw"], r["l"], r["r1"], c, poly, esr, re, cx,
                                     iout, cff, rff, gain, zero, net=r.get("comp")))
            low, gm_low = min(low, pm), min(gm_low, gm)
    return low, gm_low


def sweep():
    print("Lowest phase margin (and gain margin) over ceramics, polymer, ESR, Re, 0-100 uF downstream,")
    print("load, 5.9-9.45 V in, eFuse on or off")
    for name in RAILS:
        for title, c in (("as drawn", CHOSEN[name]),):
            out = []
            for label, gain, zero in (("model", 1, 1), ("gain x0.7", 0.7, 1), ("gain x1.3", 1.3, 1),
                                      ("zero x0.7", 1, 0.7), ("zero x1.3", 1, 1.3)):
                pm, gm = worst(name, *c, gain, zero)
                out.append(f"{label} {pm:.0f} ({gm:.0f} dB)")
            print(f"  {name:4s} {title:15s} " + ", ".join(out))


def plots():
    import style as st
    names = {"VM": "4.1 V for the computer module", "5V": "5 V for array, screen, camera", "WIFI": "3.3 V for the Wi-Fi card"}
    fig, ax = st.figure("All three converters stay stable whatever the tolerances do",
                        "Lowest phase margin over 6,000 corners of capacitors, load, input voltage and eFuse resistance.", 4.5,
                        key=[(st.AQUA, "typical"), (st.BLUE, "worst corner of the tolerances"), (st.ORANGE, "the same with the model itself 30 % off")])
    for y, name in enumerate(list(RAILS)[::-1]):
        c = CHOSEN[name]
        model = worst(name, *c)[0]
        off = min(worst(name, *c, gain, zero)[0] for gain, zero in ((0.7, 1), (1.3, 1), (1, 0.7), (1, 1.3)))
        r = RAILS[name]
        poly = AGES[name].get("new", (0, 0))
        typ, _, _ = margins(loop(r["vo"], 7.2, r["fsw"], r["l"], r["r1"], sum(c[2]) / 2, *poly, 0.035, 32e-6 * bool(poly[0]),
                                 r["iout"][2], net=r["comp"]))
        ax.plot([off, typ], [y, y], color=st.FAINT, lw=3, zorder=2)
        for x, colour in ((off, st.ORANGE), (model, st.BLUE), (typ, st.AQUA)):
            ax.plot(x, y, "o", ms=13, color=colour, mec="white", mew=2, zorder=3)
            ax.annotate(f"{x:.0f}°", (x, y), xytext=(0, 13), textcoords="offset points", ha="center", fontsize=12.5)
        print(f"{name}: typical {typ:.0f}, worst corner {model:.0f}, model 30 % off {off:.0f} degrees")
    st.limit(ax, 45, "45°: usual least margin", axis="x")
    st.limit(ax, 0, "0°: oscillates", axis="x")
    ax.set_yticks(range(3), [names[n] for n in list(RAILS)[::-1]])
    ax.tick_params(axis="y", length=0, labelcolor=st.INK)
    ax.grid(axis="y", visible=False)
    ax.set(xlim=(-3, 130), ylim=(-0.5, 2.75), xlabel="phase margin, degrees")
    st.save(fig, HERE / "highlight.png")

    r = RAILS["VM"]
    fig, (a, b) = st.figure("The 4.1 V converter: the loop is slow, and far from trouble where its gain falls to one",
                            "", 7.2, rows=2, sharex=True,
                            key=[(st.BLUE, "typical, eFuse on"), (st.AQUA, "eFuse off"), (st.FAINT, "300 random corners of the tolerances")])
    rng = np.random.default_rng(1)

    def draw(**k):
        p = dict(vo=r["vo"], vin=7.2, fsw=r["fsw"], l=r["l"], r1=r["r1"], cer=50e-6, poly=660e-6, esr=0.008, re=0.035, cx=0, iout=2,
                 net=r["comp"])
        return loop(**{**p, **k})
    for _ in range(300):
        on = rng.random() > 0.15
        t = draw(cer=rng.uniform(*r["cer"]), poly=on * rng.uniform(*r["poly"]), esr=rng.uniform(0.0025, 0.025), re=rng.uniform(0.028, 0.17),
                 cx=0, iout=rng.uniform(0.1, 4), vin=rng.uniform(5.9, 9.45))
        a.semilogx(F, 20 * np.log10(np.abs(t)), color=st.FAINT, lw=0.8, alpha=0.5); b.semilogx(F, np.degrees(np.unwrap(np.angle(t))), color=st.FAINT, lw=0.8, alpha=0.5)
    for t, colour in ((draw(), st.BLUE), (draw(poly=0, esr=0), st.AQUA)):
        a.semilogx(F, 20 * np.log10(np.abs(t)), color=colour); b.semilogx(F, np.degrees(np.unwrap(np.angle(t))), color=colour)
    a.axhline(0, color=st.INK, lw=1.2)
    a.annotate("gain of one", (1.05e2, 0), xytext=(0, -5), textcoords="offset points", va="top", fontsize=11.5)
    st.limit(b, -180, "-180°: where a gain above one would oscillate", side="left", above=False)
    a.set(ylabel="loop gain, dB", ylim=(-60, 75), xlim=(1e2, 1e6)); b.set(ylabel="phase, degrees", xlabel="frequency, Hz", ylim=(-300, 0))
    b.set_yticks([-270, -180, -90, 0])
    st.save(fig, HERE / "loop_gain.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--plots", action="store_true")
    a = ap.parse_args()
    plots() if a.plots else sweep() if a.sweep else corners()
