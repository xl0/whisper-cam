"""Validation of sim.py against closed forms and an independent time-domain beamformer.
python3 check.py  -> one line per check, exit status 1 on any failure (about 20 s)."""
import sys
import numpy as np
import sim
from sim import C, db, k_of

bad = 0


def check(name, got, want, tol):
    global bad
    ok = np.all(np.abs(np.asarray(got) - want) <= tol)
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got {np.round(got, 4)}, want {np.round(want, 4)} +-{tol}")


# 1 dense disc = uniform circular aperture: |2 J1(x)/x|^2, x = q R
R = 0.0655
disc = sim.grid(12000, 2 * R, hole=0)
pr = sim.profile(disc, 740, over=16)
f = 40e3
check("disc half-power width, deg (1.029 lambda/D)", pr.at(0, k_of(f))[0],
      np.degrees(2 * np.arcsin(1.6163 / R / k_of(f))), 0.02)
check("disc first null q R (3.832)", pr.x[pr.edge] * R, 3.832, 0.25)
check("disc first sidelobe, dB", db(pr.cum[-1]), -17.57, 0.05)

# 2 uniform line, steered: grating lobe where sin th = sin th0 - lambda/d, at full level
n, d, f, th0 = 16, 0.010, 30e3, np.radians(20)
line = np.stack([np.arange(n) * d - (n - 1) * d / 2, np.zeros(n)], -1)
u = np.linspace(-1, 1, 20001)
b = sim.pattern(line, k_of(f) * (u - np.sin(th0)), np.zeros(1))[:, 0]
want = np.sin(th0) - C / f / d
j = np.argmax(np.where(np.abs(u - np.sin(th0)) > .3, b, 0))
check("line grating lobe angle, deg", np.degrees(np.arcsin(u[j])), np.degrees(np.arcsin(want)), 0.02)
check("line grating lobe level, dB", db(b[j]), 0, 0.01)
check("line pattern = sin(Nx)/(N sin x)", b[3000:3010], (lambda x: (np.sin(n * x) / n / np.sin(x)) ** 2)(
    k_of(f) * d / 2 * (u[3000:3010] - np.sin(th0))), 1e-5)

# 3 square and hexagonal grids: first grating lobes at 2pi/a and 2pi/(a sqrt3/2)
for hexa, fac in ((False, 1), (True, 2 / 3 ** .5)):
    g = sim.grid(208, 0.131, hexa=hexa)
    a = sim.spacing(g).min()
    pr = sim.profile(g, 1.3 * 2 * np.pi / a * fac)
    j = np.argmax(np.where(pr.x > .6 * 2 * np.pi / a, pr.max, 0))
    check(f"{'hex' if hexa else 'square'} grid grating lobe q a/2pi", pr.x[j] * a / 2 / np.pi, fac, 0.02)
    check("  its level, dB", db(pr.max[j]), 0, 0.15)

# 4 white-noise gain, formula and Monte Carlo through the CSM beamformer
rng = np.random.default_rng(1)
p = sim.vogel(128, 0.131)
gsteer = sim.wave(p, np.array([[0.3, 0.1]]), np.inf, 40e3)
check("WNG uniform, dB = 10 log N", sim.wng(np.ones(128)), db(128), 1e-6)
m = sim.csm(np.zeros((128, 1)), np.zeros(1), 1.0, 20000, rng)
check("Monte Carlo noise at the beam, dB = -10 log N", db(sim.das(m, gsteer)[0]), -db(128), 0.1)
m = [sim.das_dr(sim.csm(np.zeros((128, 1)), np.zeros(1), 1.0, 100, rng), gsteer)[0] for _ in range(600)]
check("noise fluctuation after diagonal removal x N sqrt(K)", np.std(m) * 128 * 10, 1.0, 0.1)

# 5 random positions: mean sidelobe power 1/N
m = np.mean([sim.profile(sim.scatter(100, 0.3, dmin=0, seed=s), 2500, over=3).mean[-200:].mean()
             for s in range(6)])
check("random array floor, dB = -10 log N", db(m), -20, 0.2)

# 6 focus error on axis for a disc, Fresnel: sinc^2(k R^2/4 (1/z - 1/zf)); exact waves
u0 = np.zeros((1, 2))
for z, zf in ((1.0, np.inf), (1.0, 5.0), (0.6, 1.0)):
    a, g = sim.wave(disc, u0, z, 100e3), sim.wave(disc, u0, zf, 100e3)
    x = k_of(100e3) * R ** 2 / 4 * (1 / z - 1 / zf)
    check(f"focus error, source {z} m, focus {zf} m, dB", db(np.abs((g.conj() * a).mean()) ** 2),
          db((np.sin(x) / x) ** 2), 0.15)

# 7 random channel errors: E|B|^2 = |B0|^2 e^-s2 + (1 - e^-s2)/N   (phase s rad rms)
s, ax = 0.5, np.linspace(0, 900, 61)
m = np.mean([sim.pattern(p, ax, ax, np.exp(1j * rng.normal(0, s, 128))) for _ in range(150)], 0)
want = sim.pattern(p, ax, ax) * np.exp(-s ** 2) + (1 - np.exp(-s ** 2)) / 128
check("phase errors: main lobe, dB = -4.34 s^2", db(m[0, 0]), -4.343 * s ** 2, 0.05)
check("  sidelobes: simulated / Ruze", (m / want)[want < 0.01].mean(), 1, 0.02)

# 8 time domain: noise band 20-50 kHz arriving from us, sampled at 1.5 MHz, delayed by linear
#   interpolation and summed. Shares no code with pattern().
fs, nt = 1.5e6, 10000
us, t = np.array([0.35, -0.2]), np.arange(nt) / fs
fr = np.arange(107, 267) * fs / 8000                   # whole periods in the 8000 samples used
ph, tau = rng.uniform(0, 2 * np.pi, 160), p @ us / C            # early where p points at the source
x = np.stack([np.cos(2 * np.pi * np.outer(t + a, fr) + ph) @ np.ones(160) for a in tau])
look = np.array([[.35, -.2], [.36, -.2], [.4, -.15], [0, 0], [-.3, .5], [-.7, .2]])
mid = slice(1000, -1000)
got = []
for v in look:
    y = sum(np.interp(t, t + b, xi) for xi, b in zip(x, p @ v / C)) / len(p)
    got.append(np.mean(y[mid] ** 2) / np.mean(x[:, mid] ** 2))
want = [np.mean([sim.pattern(p, k * (v[:1] - us[0]), k * (v[1:] - us[1]))[0, 0] for k in k_of(fr)])
        for v in look]
check("time-domain delay-and-sum vs band-averaged pattern, dB", db(np.array(got)), db(np.array(want)), 0.3)

# 9 a wave with z = 50 km = plane wave; steering only shifts the pattern
a = sim.wave(p, us, 5e4, 60e3)
g = sim.wave(p, look, np.inf, 60e3)
want = [sim.pattern(p, k_of(60e3) * (v[:1] - us[0]), k_of(60e3) * (v[1:] - us[1]))[0, 0] for v in look]
check("exact far wave vs pattern", np.abs((g.conj() * a).mean(0)) ** 2, np.array(want), 2e-3)

# 10 beamformers on one clean source: right level at the source
c = sim.csm(sim.wave(p, us, np.inf, 40e3), np.ones(1), 0.01, 4000, rng)
g = sim.wave(p, look, np.inf, 40e3)
for fn in (sim.das, sim.das_dr, sim.functional, sim.clean_sc):
    check(f"{fn.__name__}: source level, dB", db(fn(c, g)[0]), 0, 0.3)

# 11 air absorption, ISO 9613-1 table (20 C, 50 % RH): 4.66 dB/km at 1 kHz, 159 at 10 kHz
check("air absorption, dB/km", sim.air_db_per_m(np.array([1e3, 1e4])) * 1e3, np.array([4.66, 159]), 1.0)

print("all checks pass" if not bad else f"{bad} FAILED")
sys.exit(bad > 0)
