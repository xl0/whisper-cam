"""Planar microphone array simulator. numpy only. SI units (m, Hz, rad), CSV files in mm.

Conventions
  p      (N,2) microphone positions, m, front view, array centre at 0,0
  w      (N,) channel weights; real = shading, complex = also gain/phase/position errors
  u      direction cosines (x,y) of a direction; |u| = sin(angle off axis)
  q      k*(u_steer - u_source), rad/m. Far-field power pattern is a function of q ONLY:
         B(q) = |sum w exp(j q.p)|^2 / (sum w)^2
         so frequency scales the picture and steering shifts it. A source at angle th, with the
         map searched over the whole front hemisphere, sees |q| up to k(1+sin th).
  wave() exact spherical wave, used for near field and for the CSM beamformers.
"""
import numpy as np

C = 343.0
GOLDEN = np.pi * (3 - 5 ** 0.5)
db = lambda x: 10 * np.log10(np.maximum(x, 1e-30))
k_of = lambda f: 2 * np.pi * np.asarray(f) / C


# ---------- layouts: n mics, d = diameter through outer centres, hole = same for the inner ones
def load(path):
    return np.loadtxt(path, delimiter=",", comments="#", usecols=(0, 1)) * 1e-3


def save(path, p, note):
    np.savetxt(path, p * 1e3, "%.2f", ",", header=note + "\nx_mm,y_mm")


def radii(s, d, hole, m):
    """s in 0..1 -> radius. m=2 uniform density per area; m<2 denser at the centre."""
    a, b = (hole / 2) ** m, (d / 2) ** m
    return (a + (b - a) * s) ** (1 / m)


def polar(r, t):
    return np.stack([r * np.cos(t), r * np.sin(t)], -1).reshape(-1, 2)


def vogel(n, d, hole=0.02, angle=GOLDEN, m=2.0):
    i = np.arange(n)
    return polar(radii(i / (n - 1), d, hole, m), i * angle)


def arms(n, d, hole=0.02, arms=8, pitch=np.radians(45), m=2.0):
    """Multi-arm log spiral; m=2 is Underbrink's equal-area spacing, m=1 equal radial steps."""
    r = radii(np.linspace(0, 1, n // arms), d, hole, m)[:, None]
    return polar(np.broadcast_to(r, (n // arms, arms)),
                 np.log(r / r[0]) / np.tan(pitch) + 2 * np.pi * np.arange(arms) / arms)


def rings(n, d, hole=0.02, nr=7, seed=0):
    r = radii(np.linspace(0, 1, nr), d, hole, 1.0)
    cnt = np.maximum(1, np.round(n * r / r.sum()).astype(int))
    cnt[-1] += n - cnt.sum()
    a = np.random.default_rng(seed).uniform(0, 2 * np.pi, nr)
    return np.concatenate([polar(np.full(c, x), b + 2 * np.pi * np.arange(c) / c)
                           for c, x, b in zip(cnt, r, a)])


def grid(n, d, hole=0.02, hexa=True):
    """Regular grid with the pitch that gives n mics or just over; a control, not a proposal."""
    def make(a):
        i, j = np.meshgrid(*2 * [np.arange(-(m := int(d / a) + 1), m + 1)])
        x = (i + 0.5 * (j % 2 if hexa else 0)) * a
        p = np.stack([x, j * a * (3 ** .5 / 2 if hexa else 1)], -1).reshape(-1, 2)
        r = np.hypot(*p.T)
        return p[(r <= d / 2) & (r >= hole / 2)]
    a = d / 5
    while len(make(a)) < n:
        a *= 0.998
    return make(a)


def scatter(n, d, hole=0.02, dmin=0.005, seed=0):
    """Random with a minimum spacing (dart throwing)."""
    g, p = np.random.default_rng(seed), np.zeros((0, 2))
    for _ in range(200000):
        x = polar(np.sqrt(g.uniform((hole / 2) ** 2, (d / 2) ** 2, 1)), g.uniform(0, 2 * np.pi, 1))
        if len(p) == 0 or np.min(np.hypot(*(p - x).T)) >= dmin:
            p = np.concatenate([p, x])
            if len(p) == n:
                return p
    raise RuntimeError(f"no room for {n} mics at {dmin*1e3} mm")


def spacing(p):
    r = np.hypot(*(p[:, None] - p[None]).transpose(2, 0, 1)) + np.eye(len(p))
    return r.min(1)


# ---------- far-field pattern
def pattern(p, ax, ay, w=None):
    """B on the grid qx=ax, qy=ay (rad/m). exp(jq.p) factorises, so this is one matrix product."""
    w = np.ones(len(p)) if w is None else w
    ex = np.exp(1j * np.outer(ax, p[:, 0])).astype(np.complex64)
    ey = np.exp(1j * np.outer(p[:, 1], ay)).astype(np.complex64)
    b = (ex * w.astype(np.complex64)) @ ey
    return (b.real ** 2 + b.imag ** 2) / np.abs(w).sum() ** 2


class Profile:
    """Radial summary of a power map over a disc: per radius, max and mean over azimuth.
    x = |q| (rad/m) or |du|; edge = end of the main lobe at its widest azimuth: first minimum of
    the max, but at most 1.25 x the first minimum of the mean, so that a shoulder still counts
    as a sidelobe."""

    def __init__(s, x, step, val):
        i = np.rint(x / step).astype(int).ravel()
        n = i.max() + 1
        s.x = np.arange(n) * step
        s.max = np.zeros(n)
        np.maximum.at(s.max, i, val.ravel())
        s.mean = np.bincount(i, val.ravel(), n) / np.maximum(np.bincount(i, minlength=n), 1)
        s.edge = min(int(np.argmax(np.diff(s.max) > 0)), int(1.25 * np.argmax(np.diff(s.mean) > 0)))
        s.cum = np.maximum.accumulate(np.where(np.arange(n) >= s.edge, s.max, 0))
        h = int(np.argmax(s.mean < s.mean[0] / 2))
        s.half = np.interp(-s.mean[0] / 2, -s.mean[h - 1:h + 1], s.x[h - 1:h + 1])

    def at(s, theta, k=1.0):
        """Source at theta: beam width in the tilt plane (deg, nan when the beam meets the
        horizon), worst sidelobe over all azimuths, and mean sidelobe, dB re the main lobe."""
        a = np.sin(theta)
        hi, lo = a + s.half / k, a - s.half / k
        bw = np.degrees(np.arcsin(hi) - np.arcsin(lo)) if hi < 1 else np.nan
        rho = s.x / k
        with np.errstate(divide="ignore", invalid="ignore"):   # share of the circle rho in view
            v = np.arccos(np.clip((rho ** 2 + a ** 2 - 1) / (2 * rho * a), -1, 1)) / np.pi \
                if a > 1e-9 else (rho <= 1) * 1.0
        v = np.nan_to_num(v, nan=1.0) * rho
        v[:s.edge] = 0
        end = int(np.searchsorted(rho, 1 + a, "right")) - 1
        assert end < len(rho) - 1 or rho[-1] >= 1 + a - 2 * rho[1], "profile too short"
        if end < s.edge or v.sum() == 0:
            return bw, np.nan, np.nan
        return bw, db(s.cum[end] / s.mean[0]), db((v * s.mean).sum() / v.sum() / s.mean[0])


def profile(p, qmax, w=None, over=8):
    """Tone. over = samples per 2pi/D; 8 finds peaks within about 0.1 dB."""
    step = 2 * np.pi / (2 * np.hypot(*p.T).max()) / over
    n = int(np.ceil(qmax / step)) + 1
    ax = np.arange(-n, n + 1) * step
    ay = ax if w is not None and np.iscomplexobj(w) else ax[n:]   # |B| is even for real w
    r = np.hypot(ax[:, None], ay[None])
    m = r <= n * step
    return Profile(r[m], step, pattern(p, ax, ay, w)[m])


def band_profile(p, f1, f2, umax, w=None, nf=48, over=6):
    """Flat noise band f1..f2, powers added: profile over |du| = |u_steer - u_source|."""
    step = C / f2 / (2 * np.hypot(*p.T).max()) / over
    n = int(np.ceil(umax / step)) + 1
    a = np.arange(-n, n + 1) * step
    r = np.hypot(a[:, None], a[None, n:])
    m = r <= n * step
    tot = sum(pattern(p, k * a, k * a[n:], w)[m] for k in k_of(np.linspace(f1, f2, nf)))
    return Profile(r[m], step, tot / nf)


def wng(w):
    """White-noise gain, dB: SNR of the beam over SNR of one channel."""
    return db(np.abs(np.sum(w)) ** 2 / np.sum(np.abs(w) ** 2))


# ---------- exact waves, cross-spectra, beamformers (one frequency)
def wave(p, u, z, f, amp=False):
    """(N,M) field at the mics from directions u (M,2), range z from the array centre (m or inf),
    relative to the field at the centre. amp=False: phases only (what a steering vector uses)."""
    d = p @ np.atleast_2d(u).T
    if np.isscalar(z) and np.isinf(z):
        return np.exp(1j * k_of(f) * d)
    r = np.sqrt(z * z - 2 * z * d + (p ** 2).sum(1)[:, None])
    return np.exp(-1j * k_of(f) * (r - z)) * (z / r if amp else 1)


def csm(a, power, noise, snaps, rng):
    """Cross-spectral matrix of independent sources: a (N,S) arrivals, power (S,), noise = power
    per mic, snaps = averages."""
    g = lambda *s: (rng.standard_normal(s) + 1j * rng.standard_normal(s)) / 2 ** .5
    x = (a * np.sqrt(power)) @ g(a.shape[1], snaps) + np.sqrt(noise) * g(a.shape[0], snaps)
    return x @ x.conj().T / snaps


def das(c, g):
    """Delay and sum: c (N,N), g (N,M) unit steering vectors -> power (M,)."""
    x = c @ g
    return (g.real * x.real + g.imag * x.imag).sum(0) / len(c) ** 2


def das_dr(c, g):
    """Diagonal removed: no noise bias, can go negative."""
    n = len(c)
    return das(c - np.diag(np.diag(c)), g) * n / (n - 1)


def functional(c, g, nu=16):
    """Dougherty's functional beamforming: (g^H C^(1/nu) g)^nu."""
    l, v = np.linalg.eigh(c)
    n = len(c)
    t = np.abs(v.conj().T @ g) ** 2 / n
    return ((np.maximum(l, 0) ** (1 / nu)) @ t) ** nu / n


def clean_sc(c, g, iters=12, gain=0.8):
    """CLEAN-SC (Sijtsma) with diagonal removal -> clean component map (M,)."""
    n, c = len(c), c - np.diag(np.diag(c))
    norm = n * (n - 1)
    out, last, b = np.zeros(g.shape[1]), np.inf, das(c, g) * n * n / norm
    for _ in range(iters):
        j, s = int(b.argmax()), np.abs(c).sum()
        if b[j] <= 0 or s >= last:
            break
        last, w = s, g[:, j] / norm ** .5
        h0, h = c @ w / b[j], g[:, j]
        for _ in range(8):      # fixed point for the source component under diagonal removal
            h2 = np.abs(h) ** 2
            h = (h0 + h2 * w) / np.sqrt(1 + (np.abs(w) ** 2 * h2).sum())
        e = gain * b[j]
        out[j] += e
        c = c - e * (np.outer(h, h.conj()) - np.diag(np.abs(h) ** 2))
        b = b - e * (np.abs(h.conj() @ g) ** 2 - (np.abs(h) ** 2).sum()) / norm
    return out


# ---------- air
def air_db_per_m(f, t_c=20.0, rh=50.0):
    """ISO 9613-1 pure-tone absorption at 101.325 kPa."""
    t, t0 = t_c + 273.15, 293.15
    h = rh * 10 ** (4.6151 - 6.8346 * (273.16 / t) ** 1.261)
    fro = 24 + 4.04e4 * h * (0.02 + h) / (0.391 + h)
    frn = (t / t0) ** -.5 * (9 + 280 * h * np.exp(-4.17 * ((t / t0) ** (-1 / 3) - 1)))
    return 8.686 * f ** 2 * (1.84e-11 * (t / t0) ** .5 + (t / t0) ** -2.5 * (
        0.01275 * np.exp(-2239.1 / t) / (fro + f ** 2 / fro)
        + 0.1068 * np.exp(-3352 / t) / (frn + f ** 2 / frn)))
