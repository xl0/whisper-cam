"""Move microphones to push the worst sidelobe down. Needs torch and a GPU (10-60 s per seed):
  python optimise.py N D_mm out.csv [--q 1600] [--q2 0] [--dmin 5.5] [--seeds 4]
Minimises a soft maximum of the pattern over main-lobe edge < |q| < --q (rad/m; see sim.py), keeping
all mics between the hole and the rim and at least dmin apart. The edge is fixed 15 % outside
the uniform disc's first null, which keeps the beam within about 1 % of the disc's.
Starts from Vogel spirals of random divergence angle; some angles end 3 dB worse, so use several seeds
(random layouts as a start end within 1 dB of the good ones)."""
import argparse
import numpy as np
import torch
import sim


def optimise(p0, d, hole, dmin, qmax, q2=0, relax=4.0, steps=1000, dev="cuda"):
    p = torch.tensor(p0, dtype=torch.float32, device=dev, requires_grad=True)
    n = len(p0)
    step = 2 * np.pi / d / 5
    m = int(np.ceil(max(qmax, q2) / step))
    ax = torch.arange(-m, m + 1, device=dev) * step
    r = torch.hypot(ax[:, None], ax[None, m:])
    sel = (r > 4.4 / (d / 2)) & (r <= max(qmax, q2))
    wt = torch.where(r <= qmax, 1.0, 10 ** (-relax / 10))[sel]
    opt = torch.optim.Adam([p], lr=3e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, 2e-6)
    eye = torch.eye(n, device=dev)
    for i in range(steps):
        opt.zero_grad()
        jit = (torch.rand(2, device=dev) - .5) * step      # moves the grid, so peaks cannot hide in it
        x, y = torch.outer(ax + jit[0], p[:, 0]), torch.outer(p[:, 1], ax[m:] + jit[1])
        cx, sx, cy, sy = x.cos(), x.sin(), y.cos(), y.sin()
        b = ((cx @ cy - sx @ sy) ** 2 + (sx @ cy + cx @ sy) ** 2)[sel] * wt / n ** 2
        beta = 1000 * 10 ** (i / steps)                   # sharper maximum as it settles
        gap = torch.cdist(p, p, compute_mode="donot_use_mm_for_euclid_dist") + eye
        rad = torch.hypot(p[:, 0], p[:, 1])
        out = (torch.relu(dmin * 1.01 - gap) ** 2).sum() / 2 + (torch.relu(rad - d / 2) ** 2).sum() \
            + (torch.relu(hole / 2 - rad) ** 2).sum()
        (torch.logsumexp(b * beta, 0) / beta + 3e4 * out).backward()
        opt.step()
        sched.step()
    p = p.detach().cpu().numpy().astype(float)
    r = np.hypot(*p.T)[:, None]
    return p * np.clip(r, hole / 2, d / 2) / r


def best(n, d, hole, dmin, qmax, q2, relax, seeds, steps):
    out = []
    for s in range(seeds):
        g = np.random.default_rng(s)
        p0 = sim.vogel(n, d, hole, g.uniform(.1, .4) * 2 * np.pi, g.uniform(1.6, 2))
        p = optimise(p0, d, hole, dmin, qmax, q2, relax, steps)
        out.append((sim.db(sim.profile(p, qmax - 15).cum[-1]), sim.spacing(p).min() * 1e3, s, p))
        print(f"  n {n} d {d*1e3:.0f} seed {s}: peak {out[-1][0]:.2f} dB, spacing {out[-1][1]:.2f} mm", flush=True)
    return min((o for o in out if o[1] > dmin * 990), key=lambda o: o[0])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("n", type=int), a.add_argument("d", type=float), a.add_argument("out")
    a.add_argument("--q", type=float, default=1600), a.add_argument("--dmin", type=float, default=5.5)
    a.add_argument("--hole", type=float, default=20), a.add_argument("--seeds", type=int, default=4)
    a.add_argument("--q2", type=float, default=0, help="also hold sidelobes up to here, relaxed")
    a.add_argument("--relax", type=float, default=4, help="by this many dB")
    a.add_argument("--steps", type=int, default=1000)
    a = a.parse_args()
    psl, gap, seed, p = best(a.n, a.d * 1e-3, a.hole * 1e-3, a.dmin * 1e-3, a.q, a.q2, a.relax, a.seeds,
                             a.steps)
    sim.save(a.out, p, f"{a.n} microphones, diameter {a.d:g} mm, hole {a.hole:g} mm between centres, "
             f"spacing >= {gap:.2f} mm; optimise.py --q {a.q:g} seed {seed}: worst sidelobe {psl:.1f} dB")
