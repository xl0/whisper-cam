"""Which positions of a full board to fit first. Needs torch, like optimise.py.
  python subsets.py LAYOUT.csv OUT.csv [--unit pair] [--refine 1500]
1 pairs neighbours (shared data line) and pairs of pairs (shared clock, 4 microphones);
2 picks nested subsets 64 in 96 in 128 by swapping units (single, pair or quad) while the worst
  sidelobe falls; 3 --refine: moves all positions so that every build is good at once.
OUT has columns x_mm, y_mm, fit (smallest build that has this microphone), pair, clock."""
import argparse
import numpy as np
import torch
import sim

SIZES = (64, 96, 128)
DEV = "cuda"


def match(cost, tries=60, seed=0):
    """Pairs with a small total cost: random start, then swap partners while that helps."""
    rng, n, best = np.random.default_rng(seed), len(cost), (np.inf, None)
    for _ in range(tries):
        m = rng.permutation(n).reshape(-1, 2)
        better = True
        while better:
            better = False
            for a in range(len(m)):
                now = cost[m[a, 0], m[a, 1]] + cost[m[:, 0], m[:, 1]]
                for flip in (0, 1):
                    new = cost[m[a, 0], m[:, flip]] + cost[m[a, 1], m[:, 1 - flip]]
                    new[a] = np.inf
                    b = int(np.argmin(new - now))
                    if new[b] < now[b] - 1e-12:
                        x = m[b, flip], m[b, 1 - flip]
                        m[b] = m[a, 1], x[1]
                        m[a] = m[a, 0], x[0]
                        better = True
                        break
        c = cost[m[:, 0], m[:, 1]].sum()
        if c < best[0]:
            best = c, m.copy()
    return best[1]


def wiring(p):
    d2 = ((p[:, None] - p[None]) ** 2).sum(-1)
    pairs = match(d2)
    mid = p[pairs].mean(1)
    quads = match(((mid[:, None] - mid[None]) ** 2).sum(-1))
    pair, clock = np.empty(len(p), int), np.empty(len(p), int)
    for i, m in enumerate(pairs):
        pair[m] = i
    for i, q in enumerate(quads):
        clock[pairs[q].ravel()] = i
    return pair, clock


def near(r):
    """Extra weight of close-in sidelobes, +3 dB up to 250 rad/m, none from 600: noise bands smear
    far sidelobes out but not these."""
    return 10 ** (.3 * ((600 - r) / 350).clip(0, 1))


def field(p, q, over=4):
    step = 2 * np.pi / (2 * np.hypot(*p.T).max()) / over
    m = int(np.ceil(q / step))
    a = np.arange(-m, m + 1) * step
    g = np.stack(np.meshgrid(a, a[m:], indexing="ij"), -1).reshape(-1, 2)
    r = np.hypot(*g.T)
    g = g[(r > 4.4 / np.hypot(*p.T).max()) & (r <= q)]
    amp = np.sqrt(near(np.hypot(*g.T)))
    return torch.polar(torch.tensor(amp, dtype=torch.float32, device=DEV).expand(len(p), -1).contiguous(),
                       torch.tensor(p @ g.T, dtype=torch.float32, device=DEV))


SPREAD = .97      # a build keeps at least this share of the full board's mean r^2, so its beam stays


def pick(e, unit, n, pool, r2, seed=0):
    """Best n microphones made of whole units out of pool. e: field of each mic, r2: r^2 / board mean."""
    ids = np.unique(unit[pool])
    ue = torch.stack([e[torch.tensor(np.flatnonzero(unit == i), device=DEV)].sum(0) for i in ids])
    k = n // int((unit == ids[0]).sum())
    ur = torch.tensor([r2[unit == i].sum() / n for i in ids], dtype=torch.float32, device=DEV)
    rng = np.random.default_rng(seed)
    sel = np.zeros(len(ids), bool)
    sel[rng.permutation(len(ids))[:k]] = True
    beta = 6000 / 4
    score = lambda b, s: torch.logsumexp((b.real ** 2 + b.imag ** 2) / n ** 2 * beta, -1) / beta + torch.relu(SPREAD - s)
    on = torch.tensor(sel, device=DEV)
    b, sp = ue[on].sum(0), ur[on].sum()
    now, idle = score(b, sp).item(), 0
    while idle < k:
        idle = 0
        for i in rng.permutation(np.flatnonzero(sel)):
            off = np.flatnonzero(~sel)
            to = torch.tensor(off, device=DEV)
            s = score(b - ue[i] + ue[to], sp - ur[i] + ur[to])
            j = int(s.argmin())
            if s[j].item() < now - 1e-6:
                now, b, sp = s[j].item(), b - ue[i] + ue[off[j]], sp - ur[i] + ur[off[j]]
                sel[i], sel[off[j]] = False, True
            else:
                idle += 1
    return sim.db(now), np.flatnonzero(np.isin(unit, ids[sel]))


def nested(e, unit, r2, tries, seed):
    best = None
    for s in range(seed, seed + tries):          # 128 out of all, 96 out of those, 64 out of those
        pool, out = np.arange(len(unit)), {}
        for n in SIZES[::-1]:
            v, pool = min((pick(e, unit, n, pool, r2, 100 * s + t) for t in range(2)), key=lambda x: x[0])
            out[n] = v, pool
        tot = sum(out[n][0] for n in SIZES)
        if best is None or tot < best[0]:
            best = tot, out
    return best[1]


def refine(p0, fit, targets, hole, dmin, steps, q=2000, q2=3130, relax=4.5):
    """Same descent as optimise.py, on the worst sidelobe of all builds relative to their targets."""
    d = 2 * np.hypot(*p0.T).max()
    order = np.argsort(fit, kind="stable")
    ends = [int((fit <= n).sum()) for n in (*SIZES, len(p0))]
    p = torch.tensor(p0[order], dtype=torch.float32, device=DEV, requires_grad=True)
    step = 2 * np.pi / d / 5
    m = int(np.ceil(q2 / step))
    ax = torch.arange(-m, m + 1, device=DEV) * step
    r = torch.hypot(ax[:, None], ax[None, m:])
    sel = (r > 4.4 / (d / 2)) & (r <= q2)
    wt = (torch.where(r <= q, 1.0, 10 ** (-relax / 10)) * near(r))[sel]
    opt = torch.optim.Adam([p], lr=1.5e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, 2e-6)
    for i in range(steps):
        opt.zero_grad()
        jit = (torch.rand(2, device=DEV) - .5) * step
        x, y = torch.outer(ax + jit[0], p[:, 0]), torch.outer(p[:, 1], ax[m:] + jit[1])
        cx, sx, cy, sy = x.cos(), x.sin(), y.cos(), y.sin()
        re = im = 0
        beta, l, a = 8 * 10 ** (i / steps), [], 0
        for n, t in zip(ends, targets):          # fields of the builds are partial sums
            re = re + cx[:, a:n] @ cy[a:n] - sx[:, a:n] @ sy[a:n]
            im = im + sx[:, a:n] @ cy[a:n] + cx[:, a:n] @ sy[a:n]
            a = n
            l.append(torch.logsumexp((re ** 2 + im ** 2)[sel] * wt / n ** 2 / 10 ** (t / 10) * beta, 0) / beta)
        gap = torch.cdist(p, p, compute_mode="donot_use_mm_for_euclid_dist") + torch.eye(len(p), device=DEV)
        rad = torch.hypot(p[:, 0], p[:, 1])
        out = (torch.relu(dmin * 1.01 - gap) ** 2).sum() / 2 + (torch.relu(rad - d / 2) ** 2).sum() \
            + (torch.relu(hole / 2 - rad) ** 2).sum()
        r2 = torch.cumsum(rad ** 2, 0)
        for n in ends:
            out = out + 1e-5 * torch.relu(SPREAD - r2[n - 1] / n / r2[-1] * len(p))
        (torch.logsumexp(torch.stack(l) * 20, 0) / 20 + 1.5e6 * out).backward()
        opt.step()
        sched.step()
    v = np.empty_like(p0)
    v[order] = p.detach().cpu().numpy()
    r = np.hypot(*v.T)[:, None]
    return v * np.clip(r, hole / 2, d / 2) / r


def show(name, p, idx):
    pr = sim.profile(p[idx], sim.k_of(171e3), over=6)
    s = [sim.db(pr.cum[int(sim.k_of(f * 1e3) / pr.x[1])]) for f in (51, 85, 109, 170)]
    print(f"  {name:34s}{len(idx):4d} " + "".join(f"{x:7.1f}" for x in s), flush=True)
    return s[2]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("layout"), a.add_argument("out")
    a.add_argument("--unit", default="pair", choices=("single", "pair", "quad"))
    a.add_argument("--tries", type=int, default=4), a.add_argument("--refine", type=int, default=0)
    a.add_argument("--dmin", type=float, default=6), a.add_argument("--hole", type=float, default=20)
    a.add_argument("--seed", type=int, default=0)
    a = a.parse_args()
    p = sim.load(a.layout)
    pair, clock = wiring(p)
    unit = {"single": np.arange(len(p)), "pair": pair, "quad": clock}[a.unit]
    e, r2 = field(p, 2000), (p ** 2).sum(1) / (p ** 2).sum(1).mean()
    print("worst sidelobe, dB, for f(1+sin th) up to 51, 85, 109, 170 kHz")
    free = {n: min((pick(e, unit, n, np.arange(len(p)), r2, s) for s in range(a.tries)), key=lambda x: x[0]) for n in SIZES}
    for n in SIZES:
        show(f"{a.unit}, free choice", p, free[n][1])
    nest = nested(e, unit, r2, a.tries, a.seed * a.tries)
    fit = np.full(len(p), len(p))
    for n in SIZES[::-1]:
        show(f"{a.unit}, nested", p, nest[n][1])
        fit[nest[n][1]] = n
    if a.refine:
        t = [show("start", p, np.flatnonzero(fit <= n)) for n in (*SIZES, len(p))]
        t = [x - 1 for x in t[:3]] + [t[3]]
        p = refine(p, fit, t, a.hole * 1e-3, a.dmin * 1e-3, a.refine)
        for n in (*SIZES, len(p)):
            show("refined together", p, np.flatnonzero(fit <= n))
    print(f"spacing {sim.spacing(p).min()*1e3:.2f} mm; largest distance within a pair "
          f"{max(np.hypot(*np.diff(p[pair == i], axis=0)[0]) for i in range(len(p)//2))*1e3:.1f} mm, within a clock group "
          f"{max(np.ptp(p[clock == i], 0).max() for i in range(len(p)//4))*1e3:.1f} mm")
    np.savetxt(a.out, np.column_stack([p * 1e3, fit, pair, clock]), "%.2f,%.2f,%d,%d,%d",
               header=f"{len(p)} positions; fit = smallest build with this microphone (64, 96, 128, {len(p)}); pair = shared "
               "data line; clock = shared clock net\nx_mm,y_mm,fit,pair,clock")
