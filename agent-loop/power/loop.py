#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 whisper-cam contributors
"""Loop gain and phase margin of the two rails with their capacitors behind the eFuses.

    loop.py               corners per rail (seconds)
    loop.py --sweep       the lowest margin over all tolerances, also with the gain 30 % off (about a minute)
    loop.py --check       the 5 V model against TI's six published bench points

5V, TPS62933F. Model: TI SLUAAG4 (https://www.ti.com/lit/pdf/sluaag4), eq. 1-5: the internal compensation is a
pole at 1.2 Hz, a zero at 10.6 kHz, a pole at 275 kHz, DC gain 352000 / Iout; the current loop is a pole at
Vin fsw / (pi (4356000 L + Vin - 2 Vout)), here with the sampling term (s / (pi fsw))^2 added. From
those, a power stage of 49.9 S in all.
VM, TPS54620 (SLVS949F): error amplifier 1300 uS, 2.4 Mohm; the network at COMP (R in series with C, Cp beside
them); 16 A/V; the same sampling term, no slope compensation (TI: the true crossover is lower).
The output network is solved as a circuit:

    converter output: ceramics, FB divider with Cff (and Rff in series with it)
      - eFuse resistance Re - output: polymer with ESR, more capacitance Cx downstream, the load

Re is the FET (28 mOhm) and copper. Below about 0.6 A the eFuse regulates a 17 mV drop, so its FET is
up to 17 mV / I: swept. Its blocking of reverse current is not modelled; "eFuse off" (ceramics alone,
as while the eFuse ramps) is the other extreme.

Against TI's bench (--check) the margin is off by -1 to +7 degrees at five points, so read "50" as "43
or better", and by -12 (pessimistic) at the datasheet's, whose capacitance at bias is not stated. Gain and zero have no published tolerance: +-30 % is our guess.
"""
import argparse
import itertools

import numpy as np

F = np.logspace(2, 6.3, 900)
S = 2j * np.pi * F
G_STAGE, F_ZERO, F_POLE1, F_POLE2 = 49.9, 10.6e3, 1.2, 275e3

#          vout, fsw, L, R top; ceramics (min, max effective at bias); polymer; its ESR; load
RAILS = {
    "5V": dict(vo=4.98, fsw=620e3, l=6.8e-6, r1=52.3e3, cer=(30e-6, 55e-6), poly=(260e-6, 400e-6),
               esr=(0.005, 0.015, 0.05), iout=(0.02, 0.3, 1.5, 3), vin=(5.9, 7.2, 9.45)),
    "VM": dict(vo=4.10, fsw=920e3, l=2.2e-6, r1=41.2e3, cer=(35e-6, 66e-6), poly=(260e-6, 400e-6),
               esr=(0.005, 0.015, 0.05), iout=(0.1, 0.5, 2, 4), vin=(5.9, 7.2, 9.45), comp=(5.1e3, 10e-9, 47e-12)),
}
#          Cff, Rff, ceramics
CHOSEN = {"5V": (100e-12, 0, (30e-6, 55e-6)), "VM": (0, 0, (35e-6, 66e-6))}
# name: polymer capacitance and ESR
AGES = {n: {"new": (330e-6, 0.010), "cold": (313e-6, 0.013), "aged": (264e-6, 0.030)} for n in RAILS}
GM_EA, R_EA, GM_PS = 1300e-6, 2.4e6, 16.0


def loop(vo, vin, fsw, l, r1, cer, poly, esr, re, cx, iout, cff=0, rff=0, gain=1.0, zero=1.0,
         r2=None, net=None):
    """T(f). poly = cx = 0: the eFuse is off."""
    wz = 2 * np.pi * F_ZERO * zero
    comp = (1 + S / wz) / (S / wz + F_POLE1 / (F_ZERO * zero)) / (1 + S / (2 * np.pi * F_POLE2))
    f_ci = vin * fsw / (np.pi * (4356000 * l + vin - 2 * vo))
    current = 1 / (1 + S / (2 * np.pi * f_ci) + (S / (np.pi * fsw)) ** 2)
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
    if net:                          # TPS54620
        rc, cc, cp = net
        z = 1 / (1 / R_EA + 1 / (rc * zero + 1 / (S * cc)) + S * cp)
        return r2 / (top + r2) * gain * GM_EA * z * GM_PS / y / (1 + S / (np.pi * fsw) + (S / (np.pi * fsw)) ** 2)
    return r2 / (top + r2) * gain * G_STAGE / y * comp * current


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
        for title, (cff, rff, cer) in (("power.md 3", CHOSEN[name]),):
            print(f"\n{name}, {title}: Cff {cff * 1e12:.0f} pF, Rff {rff / 1e3:g} k, ceramics "
                  f"{cer[0] * 1e6:g}-{cer[1] * 1e6:g} uF. Phase margin @ crossover, 7.2 V in, typical ceramics")
            print("  polymer        light (20 mA)     full load")
            typ = sum(cer) / 2
            common = dict(vo=r["vo"], vin=7.2, net=r.get("comp"), fsw=r["fsw"], l=r["l"], r1=r["r1"], cer=typ, cff=cff,
                          rff=rff, cx=0)
            rows = [(age, c, esr) for age, (c, esr) in AGES[name].items()] + [("eFuse off", 0, 0)]
            for age, poly, esr in rows:
                out = []
                for iout, re in ((0.02, 0.5), (r["iout"][-1], 0.035)):
                    pm, fc, gm = margins(loop(**common, poly=poly, esr=esr, re=re, iout=iout))
                    out.append(f"{pm:3.0f} @ {fc / 1e3:5.1f} k")
                print(f"  {age:10s} " + "    ".join(f"{o:>14s}" for o in out))


def worst(name, cff, rff, cer, gain=1.0, zero=1.0):
    r = RAILS[name]
    low, gm_low = 999, np.inf
    for c, iout, vin in itertools.product((cer[0], sum(cer) / 2, cer[1]), r["iout"], r["vin"]):
        nets = [(0, 0, 0, 0)] + list(itertools.product(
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
        for title, c in (("power.md 3", CHOSEN[name]),):
            out = []
            for label, gain, zero in (("model", 1, 1), ("gain x0.7", 0.7, 1), ("gain x1.3", 1.3, 1),
                                      ("zero x0.7", 1, 0.7), ("zero x1.3", 1, 1.3)):
                pm, gm = worst(name, *c, gain, zero)
                out.append(f"{label} {pm:.0f} ({gm:.0f} dB)")
            print(f"  {name:4s} {title:15s} " + ", ".join(out))


def check():
    # vo, vin, fsw, L, C effective, R top, R bottom, Cff, TI's (crossover kHz, margin)
    points = [("SLUAAG4 5 V 500 kHz", 5, 24, 500e3, 6.8e-6, 92.4e-6, 52.5e3, 10e3, 0, None, 45.0),
              ("SLUAAG4 5 V 1.2 MHz", 5, 24, 1.2e6, 3.3e-6, 105.6e-6, 52.5e3, 10e3, 0, 14.3, 45.8),
              ("SLUAAG4 12 V 500 kHz", 12, 24, 500e3, 12e-6, 34.5e-6, 140e3, 10e3, 0, None, 46.2),
              ("SLUAAG5 5 V with Cff", 5, 24, 500e3, 6.8e-6, 264e-6, 52.5e3, 10e3, 470e-12, 13.1, 83.5),
              ("SLUAAG5 12 V with Cff", 12, 24, 500e3, 12e-6, 98.5e-6, 52.5e3, 3.75e3, 470e-12, None, 102.6),
              ("datasheet fig. 10-7", 5, 24, 500e3, 6.8e-6, 26.4e-6, 52.5e3, 10e3, 0, 49.4, 57.0)]
    for name, vo, vin, fsw, l, c, r1, r2, cff, ti_fc, ti_pm in points:
        pm, fc, _ = margins(loop(vo, vin, fsw, l, r1, c, 0, 0, 0, 0, 3, cff, r2=r2))
        print(f"  {name:22s} model {fc / 1e3:5.1f} kHz {pm:5.1f} deg, TI "
              f"{f'{ti_fc:5.1f}' if ti_fc else '    -'} kHz {ti_pm:5.1f} deg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    check() if a.check else sweep() if a.sweep else corners()
