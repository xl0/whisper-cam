#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 whisper-cam contributors
"""Loop gain and phase margin of the carrier's converters, two of them with capacitors behind an eFuse.

    loop.py               corners per rail (seconds)
    loop.py --sweep       the lowest margin over all tolerances, also with the gain 30 % off

TPS54620 (SLVS949F), locked to 914 kHz: error amplifier 1300 uS, 2.4 Mohm; the network at COMP (R in series
with C, Cp beside them); 16 A/V; a sampling term at half the switching frequency, no slope compensation
(TI: the true crossover is lower). A second reader's own model gave 64 degrees or more for VM.
The output network is solved as a circuit:

    converter output: ceramics, FB divider
      - eFuse resistance Re - output: polymer with ESR, more capacitance Cx downstream, the load

Re is the FET (28 mOhm) and copper. Below about 0.6 A the eFuse regulates a 17 mV drop, so its FET is
up to 17 mV / I: swept. Its blocking of reverse current is not modelled; "eFuse off" (ceramics alone,
as while the eFuse ramps) is the other extreme.

"""
import argparse
import itertools

import numpy as np

F = np.logspace(2, 6.3, 900)
S = 2j * np.pi * F
#          vout, fsw, L, R top; ceramics (min, max effective at bias); polymer; its ESR; load
RAILS = {
    "VM": dict(vo=4.10, fsw=914e3, l=2.2e-6, r1=41.2e3, cer=(35e-6, 66e-6), poly=(528e-6, 800e-6),
               esr=(0.0025, 0.0075, 0.025), iout=(0.1, 0.5, 2, 4), vin=(5.9, 7.2, 9.45), comp=(5.1e3, 10e-9, 47e-12)),
    "5V": dict(vo=4.98, fsw=914e3, l=2.2e-6, r1=52.3e3, cer=(30e-6, 60e-6), poly=(260e-6, 400e-6),
               esr=(0.005, 0.015, 0.05), iout=(0.1, 0.5, 2, 4), vin=(5.9, 7.2, 9.45), comp=(5.1e3, 10e-9, 47e-12)),
    "WIFI": dict(vo=3.32, fsw=914e3, l=2.2e-6, r1=31.6e3, cer=(40e-6, 66e-6), poly=(0, 0),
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
        for title, (cff, rff, cer) in (("power.md 3", CHOSEN[name]),):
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
        for title, c in (("power.md 3", CHOSEN[name]),):
            out = []
            for label, gain, zero in (("model", 1, 1), ("gain x0.7", 0.7, 1), ("gain x1.3", 1.3, 1),
                                      ("zero x0.7", 1, 0.7), ("zero x1.3", 1, 1.3)):
                pm, gm = worst(name, *c, gain, zero)
                out.append(f"{label} {pm:.0f} ({gm:.0f} dB)")
            print(f"  {name:4s} {title:15s} " + ", ".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sweep", action="store_true")
    a = ap.parse_args()
    sweep() if a.sweep else corners()
