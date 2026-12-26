#!/usr/bin/env python3
"""A buck converter's high side fails short while it runs: how high do the voltages go?

    buck_short.py                     worst corner of each rail, with and without the TVS
    buck_short.py --worst             the sizing case: delay 3 us, inductor down to 10 %,
                                      source 10.6 V (the USB eFuse's cut-off) behind 0.05 ohm
    buck_short.py --delay 2 --cap-5v 20 ...   vary one assumption (-h for all)

The options change the assumptions below. The capacitance at the eFuse output (--cap-5v, --cap-vm)
is the least the design counts on, not the nominal fitted.

Circuit: stiff source - short - inductor - converter output (capacitors, TVS; the eFuse's IN) -
eFuse - output capacitance and load. The eFuse opens 1.2 us after its input passes its threshold.

Assumed (all pessimistic or typical, none measured):
  source 9.45 V (USB) with 0.1 ohm, no current limit; the eFuse ahead of it and the MCU do not act
  the low-side switch never turns on (no damping from the controller), its body diode unused
  inductor: DCR 20 mohm, falls to 30 % of its value (--sat) above its saturation current
  capacitors: ESR 3 mohm, no ESL, no wiring inductance, so no spikes faster than about 1 us
  TVS: 0 A below breakdown, then a straight line through the datasheet's (Ipp, Vc)
  load on the converter side none; the eFuse's output has its load or none
Corners: all combinations of the pairs below.
"""
import argparse
import itertools

import numpy as np

DT, T_END = 8e-9, 100e-6
V_SRC, R_PATH = 9.45, 0.1 + 0.02 + 0.003   # --vsrc, --rsrc
T_OVLO, R_EF, SAT = 1.2e-6, 0.028, 0.3     # --delay, --sat
# name: set, L, Isat, Cout range (effective), eFuse-out C range, trip range, loads, TVS (Vbr, Vc, Ipp)
RAILS = {
    "VM": dict(v0=(4.0, 5.1), l=2.2e-6, isat=8.0, cout=(35e-6, 66e-6), cdn=(220e-6, 500e-6),
               trip=(5.40, 5.60), load=(0.0, 4.0),
               tvs=dict(vbr=(6.67, 7.37), vc=10.3, ipp=58.3, name="SMBJ6.0A"), limit=(28.0, 6.0)),
    "5V": dict(v0=(4.9, 5.1), l=6.8e-6, isat=5.0, cout=(30e-6, 66e-6), cdn=(220e-6, 500e-6),
               trip=(5.40, 5.60), load=(0.0, 2.3),
               tvs=dict(vbr=(6.67, 7.37), vc=10.3, ipp=58.3, name="SMBJ6.0A"), limit=(28.0, 6.0)),
}


def run(r, tvs):
    keys = ("v0", "cout", "cdn", "trip", "load")
    c = np.array(list(itertools.product(*(r[k] for k in keys), (0.8, 1.2), (0, 1))), float).T
    v0, cout, cdn, trip, load, lf, vbi = c
    n = len(v0)
    vbr = np.where(vbi == 0, *r["tvs"]["vbr"])
    rd = (r["tvs"]["vc"] - r["tvs"]["vbr"][1]) / r["tvs"]["ipp"]
    i = load.copy()                  # inductor
    vc, vd = v0.copy(), v0.copy()    # charge on Cout, on the eFuse's output
    t_trip = np.full(n, np.inf)
    peak_in, peak_out, e_tvs = v0.copy(), v0.copy(), np.zeros(n)
    for k in range(int(T_END / DT)):
        t = k * DT
        closed = t < t_trip + T_OVLO
        # node voltage: cap with ESR 3 mohm, TVS and eFuse draw from it
        v = vc + 0.003 * i
        itvs = np.maximum(v - vbr, 0) / (rd + 0.003) if tvs else 0.0
        ie = np.where(closed, np.maximum(v - vd, 0) / (R_EF + 0.003), 0.0)   # reverse blocking
        v = vc + 0.003 * (i - itvs - ie)
        t_trip = np.where((v > trip) & np.isinf(t_trip), t, t_trip)
        lv = r["l"] * lf * np.where(np.abs(i) > r["isat"], SAT, 1.0)
        i = i + DT * (V_SRC - R_PATH * i - v) / lv
        vc = vc + DT * (i - itvs - ie) / cout
        vd = np.maximum(vd + DT * (ie - load) / cdn, 0)
        peak_in = np.maximum(peak_in, v)
        peak_out = np.maximum(peak_out, vd)
        e_tvs += DT * itvs * v
    return peak_in.max(), peak_out.max(), e_tvs.max(), n


def options():
    global V_SRC, R_PATH, T_OVLO, SAT
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--worst", action="store_true", help="delay 3 us, sat 0.1, 10.6 V, 0.05 ohm")
    ap.add_argument("--delay", type=float, help="eFuse overvoltage delay, us (1.2)")
    ap.add_argument("--sat", type=float, help="inductance left above saturation current (0.3)")
    ap.add_argument("--vsrc", type=float, help="source, V (9.45)")
    ap.add_argument("--rsrc", type=float, help="source and switch resistance, ohm (0.1)")
    ap.add_argument("--tvs-r", type=float, default=1.0, help="factor on the TVS resistance")
    for rail in ("5v", "vm"):
        ap.add_argument(f"--cap-{rail}", type=float, help="minimum at the eFuse output, uF")
        ap.add_argument(f"--cin-{rail}", type=float, help="minimum at the converter output, uF")
    a = ap.parse_args()
    pick = lambda v, worst, typ: v if v is not None else worst if a.worst else typ
    T_OVLO = pick(a.delay, 3.0, 1.2) * 1e-6
    SAT = pick(a.sat, 0.1, 0.3)
    V_SRC = pick(a.vsrc, 10.63, 9.45)
    R_PATH = pick(a.rsrc, 0.05, 0.1) + 0.02 + 0.003
    for name, r in RAILS.items():
        tvs = r["tvs"]
        tvs["vc"] = tvs["vbr"][1] + a.tvs_r * (tvs["vc"] - tvs["vbr"][1])
        for key, v in (("cdn", getattr(a, f"cap_{name.lower()}")),
                       ("cout", getattr(a, f"cin_{name.lower()}"))):
            if v is not None:
                r[key] = (v * 1e-6, max(v * 1e-6, r[key][1]))
    print(f"delay {T_OVLO * 1e6:g} us, saturated L {SAT:g}, source {V_SRC:g} V; eFuse-out minimum "
          + ", ".join(f"{n} {r['cdn'][0] * 1e6:g} uF" for n, r in RAILS.items()))


if __name__ == "__main__":
    options()
    for name, r in RAILS.items():
        for tvs in (False, True):
            pin, pout, e, n = run(r, tvs)
            tag = r["tvs"]["name"] if tvs else "no TVS"
            print(f"{name:>3} {tag:<9} {n} corners: eFuse IN {pin:5.1f} V (abs {r['limit'][0]}), "
                  f"eFuse OUT {pout:5.2f} V (limit {r['limit'][1]}), "
                  f"TVS {1e3 * e:.2f} mJ in {T_END * 1e6:.0f} us")
        vbr = r["tvs"]["vbr"]
        rd = (r["tvs"]["vc"] - vbr[1]) / r["tvs"]["ipp"]
        i = (V_SRC - vbr[0]) / (rd + R_PATH)
        print(f"    held on the source, a TVS would take {i:.0f} A: more than the input eFuses give (5.5 A), "
              f"about {5.5 * vbr[1]:.0f} W until the MCU cuts it: leave it out if the peaks allow")
