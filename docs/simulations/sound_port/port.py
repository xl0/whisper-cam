"""Lumped / transmission-line model of the sound path to a bottom-port MEMS mic.

    OPENBLAS_NUM_THREADS=1 uv run --group docs python docs/simulations/sound_port/port.py            all tables (a minute)
    OPENBLAS_NUM_THREADS=1 uv run --group docs python docs/simulations/sound_port/port.py --plot     the pictures (half a minute)

One thread: the many small matrix products crawl with more.

Path, outside to diaphragm: [front plate hole, gasket] -> PCB hole -> solder-ring cavity ->
mic port -> mic front volume. Ducts are lossy 1-D transmission lines, area steps add an end
mass. The front volume is solved so that the reference mic resonates at its datasheet figure;
port damping is set for Q. Lengths in mm in the parameters, SI inside. 20 C air.
"""
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

RHO, C, MU, GAMMA, PR = 1.204, 343.0, 1.81e-5, 1.4, 0.71
F = np.arange(2000.0, 110001.0, 250.0)
W = 2 * np.pi * F

# SPH0655LM4H-1: port 0.325 mm, substrate 0.307 mm, ring ID 1.025 mm, resonance 36 kHz typ.
NOMINAL = dict(f0=36e3, q=7.5, port_d=0.325, port_l=0.307, port_mass=1.0, ring_h=0.05, end=0.85,
               ref_board=0.0, ref_hole=0.8)


def duct(d, length):
    """ABCD matrix of a round duct with viscous and thermal wall losses."""
    a, length = d / 2e3, length / 1e3
    s = np.pi * a * a
    dv = np.sqrt(2 * MU / (RHO * W))
    z = 1j * W * RHO / s * (1 + (1 - 1j) * dv / a)
    y = 1j * W * s / (RHO * C * C) * (1 + (GAMMA - 1) * (1 - 1j) * dv / np.sqrt(PR) / a)
    g, zc = np.sqrt(z * y), np.sqrt(z / y)
    ch, sh = np.cosh(g * length), np.sinh(g * length)
    return np.array([[ch, zc * sh], [sh / zc, ch]]).transpose(2, 0, 1)


def series(z):
    m = np.tile(np.eye(2, dtype=complex), (len(W), 1, 1))
    m[:, 0, 1] = z
    return m


def shunt(volume):
    """Compliance of a volume (m^3) to ground."""
    m = np.tile(np.eye(2, dtype=complex), (len(W), 1, 1))
    m[:, 1, 0] = 1j * W * volume / (RHO * C * C)
    return m


def end_mass(d, length):
    a = d / 2e3
    return series(1j * W * RHO * length * a / (np.pi * a * a))


def response(segments, volume, p, r_port=0.0):
    """Pressure in the mic front volume per pressure at the mouth.
    segments: [(diameter, length), ...] outside of the mic, outer first; may be empty."""
    k = p['end']
    chain = []
    first = segments[0][0] if segments else p['port_d']
    chain += [series(RHO * W**2 / (2 * np.pi * C)), end_mass(first, k)]  # flanged mouth
    for i, (d, length) in enumerate(segments):
        chain.append(duct(d, length))
        if i + 1 < len(segments):  # area step
            small, big = sorted((d, segments[i + 1][0]))
            chain.append(end_mass(small, k * max(0.0, 1 - 1.25 * small / big)))
    if segments:
        chain.append(shunt(np.pi * (1.025e-3 / 2) ** 2 * p['ring_h'] * 1e-3))
        chain.append(end_mass(p['port_d'], k * p['port_mass']))
    elif p['port_mass'] != 1.0:
        chain.append(end_mass(p['port_d'], k * (p['port_mass'] - 1)))
    chain += [duct(p['port_d'], p['port_l'] * p['port_mass']), series(r_port),
              end_mass(p['port_d'], k * p['port_mass']), shunt(volume)]
    m = chain[0]
    for n in chain[1:]:
        m = m @ n
    return 1 / m[:, 0, 0]


def peak(h):
    """Frequency and height (dB) of the first resonance."""
    a = np.abs(h)
    i = np.where((a[1:-1] > a[:-2]) & (a[1:-1] >= a[2:]))[0]
    i = i[0] + 1 if len(i) else int(a.argmax())
    return F[i], 20 * np.log10(a[i])


def solve_mic(p):
    """Front volume and port resistance that give the reference mic its f0 and Q."""
    ref = [(p['ref_hole'], p['ref_board'])] if p['ref_board'] else []
    lo, hi = 1e-11, 5e-9
    for _ in range(16):
        v = np.sqrt(lo * hi)
        lo, hi = (v, hi) if peak(response(ref, v, p))[0] > p['f0'] else (lo, v)
    r0, r1 = 0.0, 1e9
    for _ in range(20):
        r = (r0 + r1) / 2
        r0, r1 = (r, r1) if peak(response(ref, v, p, r))[1] > 20 * np.log10(p['q']) else (r0, r)
    return v, r, response(ref, v, p, r)


def board(t, hole, plate=None):
    """plate = (plate thickness, plate hole, gasket thickness, gasket hole)"""
    front = [(plate[1], plate[0]), (plate[3], plate[2])] if plate else []
    return front + [(hole, t)]


def draws(n, **fixed):
    rng = np.random.default_rng(1)
    for _ in range(n):
        yield dict(NOMINAL, q=rng.uniform(5, 10), port_mass=rng.uniform(0.7, 1.5),
                   ring_h=rng.uniform(0.03, 0.1), end=rng.uniform(0.6, 1.0), **fixed), \
              rng.uniform(0.95, 1.05), rng.uniform(-0.05, 0.05)


SHOW = [20e3, 30e3, 36e3, 40e3, 50e3, 60e3, 80e3, 100e3]
IDX = [int(np.argmin(np.abs(F - f))) for f in SHOW]


def evaluate(cases, n=300, **fixed):
    """For each case: resonance and change against the reference mic, 5/50/95 percentiles."""
    f0 = {name: [] for name in cases}
    delta = {name: [] for name in cases}
    for p, tk, dk in draws(n, **fixed):
        v, r, ref = solve_mic(p)
        for name, (t, hole, plate) in cases.items():
            h = response(board(t * tk, hole + dk, plate), v, p, r)
            f0[name].append(peak(h)[0])
            delta[name].append(20 * np.log10(np.abs(h / ref))[IDX])
    return {k: (np.percentile(f0[k], [5, 50, 95]) / 1e3,
                np.percentile(delta[k], [5, 50, 95], axis=0)) for k in cases}


def table(res):
    print('case'.ljust(22), 'f_res kHz (5-95)'.ljust(18),
          ''.join(f'{f / 1e3:>12.0f}k' for f in SHOW))
    for name, (f, d) in res.items():
        cells = ''.join(f'{d[1, i]:+6.0f}({d[0, i]:+.0f}..{d[2, i]:+.0f})'.rjust(13)
                        for i in range(len(SHOW)))
        print(name.ljust(22), f'{f[1]:4.0f} ({f[0]:.0f}-{f[2]:.0f})'.ljust(18), cells)


def check():
    """1. Closed tube = quarter wave. 2. ST AN4427 tables 1-2 (COMSOL, top-port MP34DT05,
    tube on the package): fit one front volume, compare all eight resonances."""
    h = 1 / duct(0.6, 3.0)[:, 0, 0]
    print(f'closed 3 mm tube: peak {peak(h)[0] / 1e3:.1f} kHz, c/4L = {C / 0.012 / 1e3:.1f}')
    st = [(0.4, 0.5, 39.9), (0.4, 1, 29.6), (0.4, 2, 20.6), (0.4, 3, 16.2), (0.4, 4, 13.4),
          (0.6, 2, 26.9), (0.8, 2, 31.0), (1.0, 2, 33.7)]

    def predict(v, d, length):
        m = series(RHO * W**2 / (2 * np.pi * C)) @ end_mass(d, 0.85) @ duct(d, length) @ shunt(v)
        return peak(1 / m[:, 0, 0])[0] / 1e3

    vols = np.linspace(0.1e-9, 2e-9, 200)
    err = [sum(np.log(predict(v, d, l) / f) ** 2 for d, l, f in st) for v in vols]
    v = vols[int(np.argmin(err))]
    print(f'ST AN4427, fitted front volume {v * 1e9:.2f} mm^3; hole d, length: ST / model kHz')
    for d, length, f in st:
        print(f'  {d} x {length}: {f} / {predict(v, d, length):.1f}')


SHEET = ([20, 25, 30, 36.5, 40, 45, 50, 55, 60, 70, 80], [2.5, 4, 7.5, 17.5, 12, 6, 2.5, 2.7, 1, 2.5, 5.5])   # Knowles, figure 10


def plot():
    import style as st
    db = lambda h: 20 * np.log10(np.abs(h))
    v, r, ref = solve_mic(NOMINAL)
    k = F / 1e3
    fig, ax = st.figure("A 0.8 mm hole through a 1 mm board moves the microphone's resonance from 36 to about 30 kHz",
                        "What the microphone adds to the sound it hears. Band: 5 to 95 % of 150 draws of drill, solder gap, port and damping.", 5.9)
    many = []
    for p, tk, dk in draws(150):
        v1, r1, _ = solve_mic(p)
        many.append(db(response(board(1.0 * tk, 0.8 + dk), v1, p, r1)))
    lo, hi = np.percentile(many, [5, 95], axis=0)
    own = db(response(board(1.0, 0.8), v, NOMINAL, r))
    ax.axvspan(80, 100, color="#efefef", lw=0)
    ax.text(90, 29.4, "model not\nto be used", ha="center", va="top", fontsize=11.5, color=st.SOFT)
    ax.fill_between(k, lo, hi, color=st.BLUE, alpha=0.18, lw=0)
    ax.plot(k, db(ref), color=st.ORANGE)
    ax.plot(k, own, color=st.BLUE)
    ax.plot(*SHEET, "o", ms=7, color=st.INK, mec="white", mew=1.2)
    st.label(ax, 27, 22.5, "through our board", ha="right", dx=0)
    st.label(ax, 38.5, 18, "bare microphone, model")
    st.label(ax, 20, 2.5, "points: Knowles' data sheet", dx=-6, dy=-22)
    ax.set(xlim=(2, 100), ylim=(-20, 30), xlabel="frequency, kHz", ylabel="gain against 1 kHz, dB")
    st.save(fig, HERE / "highlight.png")

    fig, ax = st.figure("A thinner board and a wider hole keep the resonance high; 1 mm with 0.8 mm is the compromise",
                        "Resonance of microphone and hole together, nominal values.", 5.4)
    ts = np.linspace(0.4, 1.8, 15)
    for d, colour in ((1.0, st.AQUA), (0.8, st.BLUE), (0.6, st.ORANGE)):
        f = [peak(response(board(t, d), v, NOMINAL, r))[0] / 1e3 for t in ts]
        ax.plot(ts, np.convolve(np.pad(f, 1, mode="reflect", reflect_type="odd"), [0.25, 0.5, 0.25], "valid"), color=colour)
        st.label(ax, ts[-1], f[-1], f"hole {d} mm")
        if d == 0.8:
            here = np.interp(1.0, ts, f)
    ax.plot(1.0, here, "o", ms=12, color=st.BLUE, mec="white", mew=2, zorder=5)
    ax.plot([1.0, 1.0], [here + 0.3, 33.3], color=st.SOFT, lw=1.2)
    st.label(ax, 1.0, 33.4, f"our boards: {here:.0f} kHz", dx=0, dy=9, ha="center")
    ax.axhline(36, color=st.SOFT, lw=1.4, ls=(0, (5, 3)))
    ax.annotate("microphone alone: 36 kHz", (1.8, 36), xytext=(0, 4), textcoords="offset points", ha="right", color=st.SOFT, fontsize=11.5)
    ax.set(xlim=(0.4, 2.02), ylim=(20, 38), xlabel="thickness of the board, mm", ylabel="resonance, kHz")
    ax.set_xticks([0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8])
    st.save(fig, HERE / "hole_and_thickness.png")

    fig, ax = st.figure("A thick front plate in front of the board makes a second tube, and a resonance near 20 kHz",
                        "1 mm board with a 0.8 mm hole, nominal values; the plate has 1.5 mm holes and a gasket behind it.", 5.6,
                        key=[(st.BLUE, "nothing in front"), (st.AQUA, "0.5 mm gasket alone"), (st.ORANGE, "2 mm plate on that gasket")])
    for plate, colour, text in (((2.0, 1.5, 0.5, 1.5), st.ORANGE, "2 mm plate"), ((0.01, 1.5, 0.5, 1.5), st.AQUA, "gasket alone"),
                                (None, st.BLUE, "nothing in front")):
        h = db(response(board(1.0, 0.8, plate), v, NOMINAL, r))
        ax.plot(k, h, color=colour)
        print(f"{text}: resonance {peak(response(board(1.0, 0.8, plate), v, NOMINAL, r))[0] / 1e3:.1f} kHz")
    ax.set(xlim=(2, 80), ylim=(-20, 30), xlabel="frequency, kHz", ylabel="gain against 1 kHz, dB")
    st.save(fig, HERE / "front_plate.png")


if __name__ == '__main__':
    if "--plot" in sys.argv:
        plot()
        raise SystemExit
    check()
    v, r, ref = solve_mic(NOMINAL)
    print(f'\nSPH0655 as bare package: front volume {v * 1e9:.2f} mm^3, '
          f'peak {peak(ref)[0] / 1e3:.1f} kHz {peak(ref)[1]:.1f} dB')
    boards = {f't={t} d={d}': (t, d, None) for t in (0.6, 0.8, 1.0, 1.6) for d in (0.6, 0.8, 1.0)}
    bare = evaluate(boards)
    fixture = evaluate(boards, ref_board=1.0, ref_hole=0.8)
    print('\nChange against the datasheet curve, dB. Datasheet read as bare package:')
    table(bare)
    print('\nIf the datasheet curve already includes a 1.0 mm board with a 0.8 mm hole:')
    table(fixture)
    print('\nBare reading median (5th..95th percentile over BOTH readings):')
    for name, (f, d) in bare.items():
        other = fixture[name][1]
        print(name.ljust(12), ' '.join(
            f'{d[1, i]:+.0f} ({min(d[0, i], other[0, i]):+.0f}..{max(d[2, i], other[2, i]):+.0f})'
            for i in range(len(SHOW))))
    # front plate: thickness, hole, gasket thickness, gasket hole
    plates = {'1.0 plate 1mm': (1.0, 1.0, (1.0, 1.5, 0.3, 1.5)),
              '1.0 plate 2mm': (1.0, 1.0, (2.0, 1.5, 0.5, 1.5)),
              '1.0 plate 2mm d1.0': (1.0, 1.0, (2.0, 1.0, 0.5, 1.0)),
              '1.6 plate 2mm': (1.6, 1.0, (2.0, 1.5, 0.5, 1.5)),
              '0.8 plate 2mm': (0.8, 1.0, (2.0, 1.5, 0.5, 1.5)),
              '1.0 gasket only 0.5': (1.0, 1.0, (0.01, 1.5, 0.5, 1.5)),
              '1.0 thin, wide': (1.0, 1.0, (0.5, 2.5, 0.3, 2.0))}
    print('\nWith a front plate (datasheet read as bare package):')
    table(evaluate(plates))
    print('\nHole contrast on one tile, nominal, f_res kHz:')
    for t in (0.8, 1.0, 1.6):
        fs = [peak(response(board(t, d), v, NOMINAL, r))[0] / 1e3 for d in (0.6, 1.0)]
        print(f'  t={t}: d=0.6 {fs[0]:.1f}, d=1.0 {fs[1]:.1f}')
