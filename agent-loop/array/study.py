"""The studies behind docs/research/array-simulation.md: python3 study.py NAME [NAME...] prints the tables and writes
its plots to docs/img/array/. Names: see README. Each docstring says what was expected beforehand and
what would refute it; docs/research/array-simulation.md says how it came out."""
import glob
import pathlib
import re
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sim
from sim import C, db, k_of

HERE = pathlib.Path(__file__).parent
DOCS = HERE.parents[1] / "docs"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
INK, INK2, RULE = "#191919", "#666666", "#e6e6e6"
SEQ = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
STEPS = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0a2c5c"]    # ordered series
plt.rcParams.update({
    "font.size": 9, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": RULE, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": RULE, "grid.linewidth": .8, "axes.axisbelow": True, "lines.linewidth": 2,
    "lines.solid_capstyle": "round", "axes.titlesize": 10, "axes.titlelocation": "left",
    "legend.frameon": False, "figure.dpi": 130, "savefig.bbox": "tight"})


def soniccam():
    """SonicCam-64 (github.com/jlcjak/sonic_camera): a formula we fitted to its placement file,
    within 1.1 mm; 12 spiral positions are skipped."""
    i = np.setdiff1d(np.arange(76), [5, 13, 18, 26, 39, 47, 52, 60, 68, 69, 70, 73])
    return sim.polar(8.873e-3 * (i + 8.815) ** .4786, -np.radians(137.5078) * i)


REF = sim.load(DOCS / "cry8124-array-from-render.csv")
BOARD = sim.load(DOCS / "array-208.csv")
FIT = np.loadtxt(DOCS / "array-208.csv", delimiter=",", usecols=2)
LAYOUTS = {   # name: positions, colour
    "proposed 208": (BOARD, BLUE),
    "CRY8124": (REF, ORANGE),
    "Vogel, golden angle": (sim.vogel(208, .1318, .0186), AQUA),
    "SonicCam-64": (soniccam(), YELLOW),
    "128 of 208": (BOARD[FIT <= 128], MAGENTA)}
QMAX = k_of(100e3) * (1 + np.sin(np.radians(60)))
kf = lambda f, th: k_of(f) * (1 + np.sin(np.radians(th)))
psl = lambda pr, q: db(pr.cum[int(q / pr.x[1])])


def fig(name, *a, **k):
    f, ax = plt.subplots(*a, **k)
    f._name = name
    return f, ax


def done(f):
    DOCS.joinpath("img/array").mkdir(parents=True, exist_ok=True)
    f.savefig(DOCS / f"img/array/{f._name}.png")
    plt.close(f)


def label(ax, x, y, s, **k):
    ax.annotate(s, (x, y), **{"xytext": (5, 0), "textcoords": "offset points", "va": "center",
                              "fontsize": 8, "color": INK, **k})


def ref():
    """CRY8124 layout against frequency and angle; the same table for the proposals.
    Expect: beam 1.03 lambda/D (1.5 deg at 100 kHz); worst sidelobe -17 dB (first ring of a disc) while
    k(1+sin th) < 825 rad/m, then about -12; mean floor -23.2 dB = 1/N above, about -30 below.
    Refute 'no grating lobes': any sidelobe above -6 dB."""
    for nm, p in (("CRY8124", REF), ("CRY8124 scaled to 125 mm", REF * 125 / 131.8), ("proposed 208", BOARD)):
        pr, s = sim.profile(p, QMAX), sim.spacing(p) * 1e3
        print(f"\n{nm}: {len(p)} mics, spacing min {s.min():.2f} median {np.median(s):.2f} mm, "
              f"WNG {sim.wng(np.ones(len(p))):.1f} dB, lambda/2 = min spacing at {C/2/s.min():.1f} kHz")
        print("  beam width deg / worst sidelobe dB / mean sidelobe dB\n  kHz " + "".join(f"{f'{t} deg':>20}" for t in (0, 30, 45, 60)))
        for f in (2, 5, 10, 20, 30, 40, 50, 60, 80, 100):
            print(f"  {f:3d} " + "".join("{:8.1f}{:6.1f}{:6.1f}".format(*pr.at(np.radians(t), k_of(f * 1e3)))
                                        for t in (0, 30, 45, 60)))


def layouts():
    """Which pattern. Expect: Vogel like the reference; log spirals worse at a fixed minimum spacing;
    hexagonal grid 0 dB lobes; optimised positions 1-2 dB better than Vogel. Refute: Vogel within 0.5 dB."""
    d, h = .1318, .02
    rng = np.random.default_rng(3)

    def search(make, tries):          # best worst-sidelobe of a parametric family, spacing >= 5 mm
        best = (0, None)
        for _ in range(tries):
            p = make()
            if sim.spacing(p).min() >= 5e-3:
                s = psl(sim.profile(p, kf(50e3, 45), over=5), kf(50e3, 45) - 20)
                best = min(best, (s, p), key=lambda t: t[0])
        return best[1]
    a = [x for x in range(4, 27) if 208 % x == 0]
    rows = {"hexagonal grid": sim.grid(208, d, h),
            "square grid": sim.grid(208, d, h, hexa=False),
            "concentric rings": sim.rings(208, d, h, 8),
            "random, spacing >= 5.5 mm": sim.scatter(208, d, h, 5.5e-3, 1),
            "log spiral arms, hole 20-35 mm": search(lambda: sim.arms(
                208, d, rng.uniform(h, .035), rng.choice(a), np.radians(rng.uniform(5, 40)), rng.uniform(1, 2.3)), 1500),
            "Vogel, best angle of 100": search(lambda: sim.vogel(
                208, d, h, rng.uniform(.02, .5) * 2 * np.pi, rng.uniform(1.4, 2.2)), 100)}
    rows.update({n: LAYOUTS[n][0] for n in ("Vogel, golden angle", "CRY8124", "proposed 208")})
    print("worst sidelobe, dB, for f(1+sin th) up to ... kHz\n" + " " * 34 +
          "mics  spacing   34    51    85   109   137   171   beam at 40 kHz")
    prof = {}
    for n, p in rows.items():
        pr = prof[n] = sim.profile(p, QMAX, over=6)
        print(f"{n:34s}{len(p):4d}{sim.spacing(p).min()*1e3:8.2f} " + "".join(
            f"{psl(pr, k_of(x*1e3)):6.1f}" for x in (34, 51, 85, 109, 137, 170)) +
              f"{np.degrees(2*np.arcsin(pr.half/k_of(40e3))):8.2f} deg")

    f, ax = fig("sidelobes", figsize=(7.2, 3.9))
    for n, (p, c) in LAYOUTS.items():
        pr = sim.profile(p, k_of(180e3))
        x = pr.x * C / 2 / np.pi / 1e3
        m = (np.arange(len(x)) >= pr.edge + 6) & (x < 175)
        ax.plot(x[m], db(pr.cum[m]), color=c, label=n)
    ax.set(xlim=(0, 175), ylim=(-24, -6), xlabel="f (1 + sin θ), kHz", ylabel="worst sidelobe, dB",
           title="Worst sidelobe anywhere in front of the camera, source at angle θ, tone f")
    ax.axvline(50 * 1.707, color=INK2, lw=1.2, ls=(0, (5, 3)))
    label(ax, 50 * 1.707, -23.2, "50 kHz at 45°")
    ax.legend(ncol=3, loc="upper left", fontsize=8)
    done(f)

    f, axs = fig("maps", 2, 3, figsize=(8.2, 5.8), gridspec_kw={"height_ratios": [1, 1.15]})
    s = np.linspace(-1, 1, 401)
    u0 = np.array([np.sin(np.radians(30)), 0])
    for (n, p), top, ax in zip([(n, LAYOUTS[n][0]) for n in ("CRY8124", "Vogel, golden angle", "proposed 208")],
                               axs[0], axs[1]):
        top.scatter(*p.T * 1e3, s=7, color=INK2, lw=0)
        top.set(aspect="equal", xlim=(-72, 72), ylim=(-72, 72), title=n, xticks=(-50, 0, 50), yticks=(-50, 0, 50))
        k = k_of(50e3)
        b = db(sim.pattern(p, k * (s - u0[0]), k * (s - u0[1]))).T
        b[np.hypot(s[:, None], s[None]) > 1] = np.nan
        im = ax.imshow(b, origin="lower", extent=(-1, 1, -1, 1), vmin=-30, vmax=0,
                       cmap=matplotlib.colors.LinearSegmentedColormap.from_list("b", SEQ))
        ax.set(xticks=(-1, 0, 1), yticks=(-1, 0, 1))
        ax.grid(False)
    axs[0, 0].set_ylabel("microphones, mm")
    axs[1, 0].set_ylabel("sin(angle), 50 kHz, source at 30°")
    f.colorbar(im, ax=axs, shrink=.4, anchor=(0, .1), label="dB")
    done(f)


def builds():
    """One board, partly fitted, against dedicated boards. Expect: same beam as 208; mean floor 1/N, so 5.1 dB
    higher at 64; no grating lobes; whole pairs cost under 1 dB. Refute: a sidelobe above -8 dB."""
    rows = {"208": BOARD, "128 of 208": BOARD[FIT <= 128], "96 of 208": BOARD[FIT <= 96], "64 of 208": BOARD[FIT <= 64]}
    rows.update({n: sim.load(HERE / f"layouts/{f}.csv") for n, f in (
        ("128, own layout, 132 mm", "free128"), ("96, own layout, 132 mm", "free96"),
        ("64, own layout, 132 mm", "free64"), ("64, own layout, 73 mm", "small64"))})
    rows.update({"CRY8124": REF, "SonicCam-64, 149 mm": soniccam()})
    fs = (5, 10, 20, 30, 40, 50, 60, 80, 100)
    prof = {n: sim.profile(p, QMAX) for n, p in rows.items()}
    val = {n: np.array([[*pr.at(0, k_of(f * 1e3))[:1], *pr.at(np.radians(45), k_of(f * 1e3))[1:]] for f in fs]) for n, pr in prof.items()}
    for j, t in enumerate(("beam width on axis, deg", "worst sidelobe, dB, source at 45 deg", "mean sidelobe, dB, source at 45 deg")):
        print(f"{t}\n{'kHz':28s}" + "".join(f"{f:7d}" for f in fs) + ("    WNG" if j == 0 else ""))
        for n, v in val.items():
            print(f"  {n:26s}" + "".join(f"{x:7.1f}" for x in v[:, j]) + (f"{db(len(rows[n])):7.1f}" if j == 0 else ""))
    print("20-50 kHz noise at 45 deg, worst / mean sidelobe, dB")
    for n, p in rows.items():
        print("  {:26s}{:7.1f}{:7.1f}".format(n, *sim.band_profile(p, 20e3, 50e3, 1.72, nf=40).at(np.radians(45))[1:]))
    f, axs = fig("builds", 1, 3, figsize=(9.4, 3.2))
    for n, c in (("208", BLUE), ("64, own layout, 73 mm", ORANGE), ("64 of 208", AQUA)):
        for j, ax in enumerate(axs):
            ax.plot(fs, val[n][:, j], color=c, marker="o", ms=4, label=n + (" fitted" if n == "208" else ""))
    for ax, t in zip(axs, ("Beam width on axis, degrees", "Worst sidelobe at 45°, dB", "Mean sidelobe at 45°, dB")):
        ax.set(xlabel="kHz", title=t, xlim=(0, 104))
    axs[0].set(yscale="log", yticks=(1, 2, 5, 10, 20, 50), yticklabels=(1, 2, 5, 10, 20, 50))
    axs[0].minorticks_off()
    axs[1].set_ylim(-26, -6), axs[2].set_ylim(-30, -10)
    axs[1].legend(ncol=3, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.2))
    done(f)
    f, ax = fig("fit", figsize=(5.4, 4.4))
    for n, c, t in zip((64, 96, 128, 208), ("#0a2c5c", "#257de0", "#84b9f3", "#ffffff"),
                       ("first 64", "to 96", "to 128", "to 208")):
        ax.scatter(*BOARD[FIT == n].T * 1e3, s=34, color=c, edgecolors=INK2 if n == 208 else "white", lw=.8, label=t)
    ax.set(aspect="equal", xlabel="mm", title="Proposed board: which positions to fit first")
    ax.legend(loc="center left", bbox_to_anchor=(1, .5))
    done(f)


def count():
    """Microphone count and diameter; every point is its own optimised layout (layouts/, spacing >= 5 mm,
    optimised up to 50 kHz at 45 deg). Expect: worst sidelobe = -10 log N + about 8-9 dB, 3 dB per doubling;
    beam 1/D; at fixed N a larger disc is slightly worse. Refute: slope under 2 or over 4 dB per doubling."""
    tab = {}
    for fn in sorted(glob.glob(str(HERE / "layouts/n*_d*.csv"))):
        n, d = map(int, re.findall(r"n(\d+)_d(\d+)", fn)[0])
        pr = sim.profile(sim.load(fn), kf(50e3, 45) + 40, over=6)
        tab[n, d] = psl(pr, kf(50e3, 45)), np.degrees(2 * np.arcsin(pr.half / k_of(40e3)))
    ns, ds = sorted({a for a, _ in tab}), sorted({b for _, b in tab})
    print("worst sidelobe, dB, up to 50 kHz at 45 deg; last line beam width at 40 kHz, on axis\n  N   1/N  " +
          "".join(f"{d:>6} mm" for d in ds))
    for n in ns:
        print(f"{n:4d} {-db(n):5.1f}  " + "".join(f"{tab.get((n, d), (np.nan,))[0]:9.1f}" for d in ds))
    print("beam        " + "".join(f"{np.mean([tab[n, d][1] for n in ns if (n, d) in tab]):9.2f}" for d in ds))
    ys = np.array([[tab[n, d][0] for d in ds] for n in ns])
    for n in ns:
        b = sim.band_profile(sim.load(HERE / f"layouts/n{n}_d131.csv"), 20e3, 50e3, 1.72, nf=40)
        print(f"  N {n}, 131 mm, 20-50 kHz noise at 45 deg: worst {b.at(np.radians(45))[1]:.1f}, mean {b.at(np.radians(45))[2]:.1f} dB")
    print("dB per doubling of N, by diameter:", np.round([np.polyfit(np.log2(ns), y, 1)[0] for y in ys.T], 2))
    f, ax = fig("count", figsize=(6.2, 3.7))
    for i, d in enumerate(ds):
        ax.plot(ns, ys[:, i], color=STEPS[i], marker="o", ms=5, label=f"{d} mm")
    ax.plot(ns, -db(np.array(ns)), color=INK2, lw=1.5, ls=(0, (5, 3)))
    label(ax, ns[2], -db(ns[2]), "mean floor of a sparse array, 1/N", xytext=(0, -10), va="top", ha="right")
    r = sim.profile(REF, kf(50e3, 45) + 40)
    ax.plot(208, psl(r, kf(50e3, 45)), "o", ms=8, color=ORANGE, mec="white", mew=2)
    label(ax, 208, psl(r, kf(50e3, 45)), "CRY8124 layout", xytext=(8, 0))
    ax.set(xscale="log", xticks=ns, xticklabels=ns, xlabel="microphones", ylabel="dB",
           title="Worst sidelobe of optimised layouts, up to 50 kHz at 45°, by disc diameter")
    ax.minorticks_off()
    ax.legend(ncol=5, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.16))
    done(f)


def errors():
    """Channel errors, tone at 50 kHz, 45 deg. All errors are one complex weight per channel, so phase rms,
    gain spread and dead mics cover everything. Expect: gain +-1 dB nothing, +-3 dB < 0.3 dB; phase
    s rad rms costs 4.3 s^2 dB of level and adds s^2/N of floor, so 0.3 rad (17 deg) is harmless.
    Refute: over 1 dB worse sidelobe at gain +-1 dB or phase 0.2 rad."""
    rng = np.random.default_rng(5)
    q, draws = kf(50e3, 45), 10
    cases = [("none", 0)] + [("gain +-dB, uniform", v) for v in (1, 3, 6)] + \
        [("phase rms, rad", v) for v in (.1, .2, .3, .5, .7)] + [("dead, %", v) for v in (2, 5, 10, 20)] + \
        [("resonance f0 spread, % rms", v) for v in (1, 3, 5)]
    print("worst sidelobe dB: mean and worst of 10 draws; level loss dB")
    for nm in ("proposed 208", "CRY8124"):
        p = LAYOUTS[nm][0]
        n = len(p)
        print(nm)
        for kind, v in cases:
            r = []
            for _ in range(1 if v == 0 else draws):
                w = np.ones(n, complex)
                if kind[0] == "g":
                    w *= 10 ** (rng.uniform(-v, v, n) / 20)
                elif kind[0] == "p":
                    w *= np.exp(1j * rng.normal(0, v, n))
                elif kind[0] == "d":
                    w[rng.permutation(n)[:round(n * v / 100)]] = 0
                elif kind[0] == "r":      # 2nd-order resonance, 36 kHz, Q 7, at its worst frequency
                    x = 1 / (1 + rng.normal(0, v / 100, n))
                    w = 1 / (1 - x ** 2 + 1j * x / 7) * 1j ** 1 / 7
                    w *= 10 ** (rng.uniform(-1, 1, n) / 20)
                pr = sim.profile(p, q + 30, w if v else None, over=5)
                r.append((psl(pr, q), db(np.abs(w.sum()) ** 2 / np.abs(w).sum() ** 2)))
            r = np.array(r)
            print(f"  {kind:28s}{v:5}: {r[:,0].mean():6.1f} {r[:,0].max():6.1f}   {r[:,1].mean():5.2f}")
    k = k_of(100e3)
    print(f"phase per error at 100 kHz: 0.1 mm = {k*1e-4:.2f} rad, 1 us = {2*np.pi*.1:.2f} rad, "
          f"board bow 0.5 mm = {k*5e-4:.2f} rad at the rim; half of these at 50 kHz")
    print("temperature: a 10 C error in c moves a source at 45 deg by "
          f"{np.degrees(np.tan(np.radians(45)) * .5 * 10 / 293.15):.2f} deg")


def focus():
    """Wrong focus distance. Expect: loss = sinc^2(k R^2/4 (1/z - 1/zf)): far focus loses 6.6 dB at 1 m and
    100 kHz; 4-5 focus planes cover 0.3 m to infinity. Refute: exact spherical waves off by > 0.5 dB, or a
    direction error above a tenth of the beam."""
    p = LAYOUTS["proposed 208"][0]
    zs, zf = (.3, .5, 1, 2, 5, 50), (np.inf, 5, 2, 1, .5, .3)
    s = np.linspace(-.12, .12, 49)
    for f in (20e3, 40e3, 100e3):
        for th in (0, 45):
            u0 = np.array([[np.sin(np.radians(th)), 0]])
            print(f"{f/1e3:.0f} kHz, source at {th} deg: peak level dB (direction error deg); columns = source "
                  "distance m " + " ".join(f"{z:>11}" for z in zs))
            for b in zf:
                row = []
                for z in zs:
                    a = sim.wave(p, u0, z, f, amp=True)[:, 0]
                    lvl = db(np.abs(sim.wave(p, u0 + np.stack([s, 0 * s], -1), b, f).conj().T @ a) ** 2 / len(p) ** 2)
                    j = lvl.argmax()
                    row.append(f"{lvl[24]:6.1f}({np.degrees(np.arcsin(u0[0,0]+s[j]))-th:+.1f})")
                print(f"   focus {b:>4} m  " + " ".join(f"{r:>11}" for r in row))
    R = .0659
    for f in (20e3, 40e3, 100e3):
        half = .81 * 4 / (k_of(f) * R ** 2)
        print(f"{f/1e3:.0f} kHz: 1 dB loss at an error of {half:.2f} 1/m; planes for 0.3 m..inf: {np.ceil(1/.3/2/half):.0f}")
    fg, ax = fig("focus", figsize=(6.4, 3.5))
    z = np.geomspace(.25, 50, 120)
    u0 = np.zeros((1, 2))
    for i, (b, c) in enumerate(zip((np.inf, 2, .5), (BLUE, ORANGE, AQUA))):
        for f, ls in ((40e3, "-"), (100e3, (0, (2, 1.5)))):
            l = [db(np.abs(np.vdot(sim.wave(p, u0, b, f), sim.wave(p, u0, x, f))) ** 2 / len(p) ** 2) for x in z]
            ax.plot(z, l, color=c, ls=ls, label=f"focus {'far' if np.isinf(b) else f'{b} m'}, {f/1e3:.0f} kHz")
    ax.set(xscale="log", ylim=(-15, .5), xlabel="source distance, m", ylabel="level lost, dB",
           xticks=(.3, .5, 1, 2, 5, 10, 50), xticklabels=(.3, .5, 1, 2, 5, 10, 50), title="Peak level lost by a wrong focus distance")
    ax.minorticks_off()
    ax.legend(fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(.5, -.17))
    done(fg)


def band():
    """Broadband sources. Expect: 20-50 kHz lowers the worst sidelobe by 4-6 dB against a 50 kHz tone, towards
    the mean floor, because sidelobes sit at fixed q and so move with f. Refute: under 2 dB."""
    um = 1 + np.sin(np.radians(45))
    res = {}
    bands = ((49.9, 50), (45, 50), (40, 50), (30, 50), (20, 50))
    print("worst sidelobe dB (mean sidelobe), source at 45 deg, by band kHz" + "".join(f"{f'{a}-{b}':>16}" for a, b in bands))
    for nm, (p, c) in LAYOUTS.items():
        res[nm] = [sim.band_profile(p, a * 1e3, b * 1e3, um, nf=2 if b - a < 1 else 40) for a, b in bands]
        r = [pr.at(np.radians(45)) for pr in res[nm]]
        print(f"{nm:64s}" + "".join(f"{x[1]:8.1f} ({x[2]:5.1f})" for x in r))
    f, axs = fig("band", 1, 2, figsize=(7.4, 3.3), sharey=True)
    for ax, nm in zip(axs, ("proposed 208", "CRY8124")):
        for j, c, t in ((0, ORANGE, "50 kHz tone"), (4, BLUE, "20-50 kHz noise")):
            pr = res[nm][j]
            ax.plot(pr.x, db(pr.max), color=c, lw=1.5, label=t)
        ax.set(ylim=(-32, 0), xlim=(0, um), xlabel="|Δ sin θ| from the source", title=nm)
    axs[0].set_ylabel("worst azimuth, dB")
    axs[0].legend(fontsize=8)
    done(f)


def noise():
    """Detection limit. Expect: SPL = NSD + 10log B - 10log N - 5log(B T) + 10log d, d = 5 standard deviations
    of the noise left after averaging; diagonal removal does not change it. Refute: Monte Carlo
    detection (peak of the whole map on the source) reaches 90 % more than 1.5 dB from d = 5."""
    rng = np.random.default_rng(7)
    p, f, snaps = LAYOUTS["128 of 208"][0], 40e3, 200
    n = len(p)
    a = np.arange(-28, 29) * .025
    g0 = np.stack(np.meshgrid(a, a), -1).reshape(-1, 2)
    g = sim.wave(p, g0, np.inf, f).astype(np.complex64)
    src = 57 * 30 + 40
    print("P(peak of the map is the source), 100 trials, by source power in standard deviations d")
    for d in (3, 4, 5, 6, 7):
        hit = np.zeros(2)
        for _ in range(100):
            c = sim.csm(sim.wave(p, g0[src:src + 1], np.inf, f), np.array([d / n / snaps ** .5]), 1.0, snaps, rng)
            hit += [np.hypot(*(g0[fn(c.astype(np.complex64), g).argmax()] - g0[src])) < .04 for fn in (sim.das, sim.das_dr)]
        print(f"  d {d}: das {hit[0]:.0f} %, diagonal removed {hit[1]:.0f} %")
    fa = np.array([20, 35, 50, 80, 100]) * 1e3
    fr = np.linspace(20, 20e3, 4000)      # A-weighted bandwidth of white noise, 0-20 kHz
    aw = 12194 ** 2 * fr ** 4 / ((fr ** 2 + 20.6 ** 2) * np.sqrt((fr ** 2 + 107.7 ** 2) * (fr ** 2 + 737.9 ** 2)) * (fr ** 2 + 12194 ** 2))
    nsd0 = 94 - 66 - db(np.trapz((aw * 10 ** .1) ** 2, fr))
    print(f"SNR 66 dB(A) = {nsd0:.1f} dB SPL/sqrt(Hz) at 1 kHz sensitivity")
    resp, shape = np.array([2.5, 16, 2.5, 5.5, 5.5]), np.array([0, 0, 3, 15, 22])
    nsd = nsd0 + shape                    # cautious: the resonance lifts sound and noise alike
    print("assumed NSD at", fa / 1e3, "kHz:", np.round(nsd, 1), "; if the response counts in full:", np.round(nsd - resp, 1))
    lim = lambda nsd, b, t, n: nsd + db(b) - db(n) - db(b * t) / 2 + db(5)
    for n in (64, 96, 128, 208, 256):
        print(f"  N {n}: limit = NSD {lim(0, 2e3, .1, n):+.1f} dB in 2 kHz and 0.1 s:", np.round(lim(nsd, 2e3, .1, n), 1),
              "dB SPL at the camera")
    print("  FLIR Si2-Pro, 124 mics, published:                  [-7, 4, 10, 36, 51]")
    print("range (m) for a source of L dB SPL at 1 m in 2 kHz around f, 0.1 s, with air absorption")
    r = np.geomspace(.3, 300, 3000)
    for f, v in zip(fa, nsd):
        for L in (30, 50):
            at = L - 20 * np.log10(r) - sim.air_db_per_m(f) * (r - 1)
            print(f"  {f/1e3:.0f} kHz ({sim.air_db_per_m(f):.2f} dB/m), L {L}: " + "  ".join(
                f"N {n}: {r[at > lim(v, 2e3, .1, n)].max():.1f}" for n in (64, 96, 128, 208, 256)))


def methods(trials=16, snaps=80):
    """What compute buys: chance that the second-highest spot in the map is a real second source, weaker by X
    dB. 20-50 kHz noise, 10 bins x 80 averages (= 27 ms), per-mic SNR 0 dB. Expect: delay-and-sum fails near its
    band sidelobe level (about -15 dB); diagonal removal the same; functional and CLEAN-SC 6-10 dB
    deeper on perfect microphones, with functional losing it under errors. Refute: gain under 3 dB."""
    rng = np.random.default_rng(11)
    a = np.arange(-28, 29) * .025
    u = np.stack(np.meshgrid(a, a), -1).reshape(-1, 2)
    u = u[np.hypot(*u.T) < .71]
    fs, xs = np.linspace(20e3, 50e3, 10), (-12, -15, -18, -21, -24, -27)
    fns = {"delay and sum": sim.das, "diagonal removed": sim.das_dr, "functional, nu 16": sim.functional,
           "CLEAN-SC": sim.clean_sc}
    out = {}
    for nm, err in (("128 of 208", 0), ("128 of 208", .3)):
        p = LAYOUTS[nm][0]
        n = len(p)
        g = [sim.wave(p, u, np.inf, f).astype(np.complex64) for f in fs]
        tag = f"{nm}{', gain +-1 dB, phase 0.3 rad' if err else ''}"
        hit, lev = np.zeros((2, len(fns), len(xs)))
        for j, x in enumerate(xs):
            for _ in range(trials):
                while True:
                    s = u[rng.integers(len(u), size=2)] + rng.uniform(-.0125, .0125, (2, 2))
                    if np.hypot(*(s[0] - s[1])) > .22:
                        break
                e = np.exp(rng.uniform(-1, 1, (n, 1)) * .115 + 1j * rng.normal(0, err, (n, 1))) if err else 1
                cs = [sim.csm(e * sim.wave(p, s, np.inf, f), np.array([1, 10 ** (x / 10)]), 1.0, snaps, rng).astype(np.complex64)
                      for f in fs]
                for i, fn in enumerate(fns.values()):
                    m = sum(fn(c, gg) for c, gg in zip(cs, g))
                    near = np.hypot(*(u - s[0]).T)
                    lev[i, j] += db(m[near < .03].max() / len(fs)) / trials
                    m[near < .16] = -1       # main lobe down to 20 kHz
                    hit[i, j] += np.hypot(*(u[m.argmax()] - s[1])) < .05
        out[tag] = hit / trials * 100
        print(f"{tag}: % found, second source at " + " ".join(f"{x:4d}" for x in xs) + " dB")
        for nmf, h, l in zip(fns, out[tag], lev):
            print(f"   {nmf:20s}{'':22s}" + " ".join(f"{v:4.0f}" for v in h) +
                  f"   strong source reads {l.mean():+.1f} dB", flush=True)
    bw, fps, px, k = 30e3, 25, 2700, 20       # 62 bins of 488 Hz; 2 pixels per beam at 50 kHz, 94 x 76 deg
    print("complex GMAC/s, 20-50 kHz, 25 frames/s, 2700 pixels, 20 averages per bin and frame")
    for n in (128, 208):
        print(f"  N {n}: beams per snapshot {n*px*bw/1e9:.1f}; CSM {n*n/2*bw/1e9:.2f} + map from CSM "
              f"{n*n/2*px*62*fps/1e9:.1f}; functional from K x K Gram: +{(k*k*n/2+30*k**3)*62*fps/1e9:.3f}; "
              f"CLEAN-SC 12 steps: CSM + {12*n*px*62*fps/1e9:.1f}")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        print(f"=== {a}")
        globals()[a]()
