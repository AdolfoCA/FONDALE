"""Can a place be recognised from another side? The test that decides whether the idea holds, for simulated and recorded missions alike.
Every pair of keyframes that look at the same ground is compared with the older one wrongly placed by up to 3 m; the answer counts as right
when the match puts it back within `tol`. The bar for accepting a match is set so that 99 of 100 wrong places are refused."""
import numpy as np
from . import engine as E
BINS = [(0, 30), (30, 60), (60, 90), (90, 120), (120, 150), (150, 180)]
WAYS = {"plain": 0, "imagined": 1}


def rel(a, b): d = b[:2] - a[:2]; c, s = np.cos(a[2]), np.sin(a[2]); return np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1], (b[2] - a[2] + np.pi) % (2 * np.pi) - np.pi])


def match(i, j, prior, r, ra, how): o = np.zeros(8, np.float32); ok = E.L.sw_match(i, j, *map(float, prior), r, ra, how, o.ctypes.data_as(E.fp)); return o if ok else None


_r, _a = np.meshgrid([4.8, 6., 7.2, 8.4], np.radians(np.arange(-55, 56, 11))); FOOT = np.stack([(_r * np.cos(_a)).ravel(), (_r * np.sin(_a)).ravel()])


def shared(p, q):
    """How much of what is seen from p is also seen from q (rows of x y heading)."""
    c, s = np.cos(p[:, 2:3]), np.sin(p[:, 2:3]); x, y = p[:, :1] + c * FOOT[0] - s * FOOT[1] - q[:, :1], p[:, 1:2] + s * FOOT[0] + c * FOOT[1] - q[:, 1:2]; c, s = np.cos(q[:, 2:3]), np.sin(q[:, 2:3]); u, v = c * x + s * y, -s * x + c * y; r = np.hypot(u, v); return ((u > 0) & (r > 4.4) & (r < 8.9) & (np.abs(np.arctan2(v, u)) < 1.05)).mean(1)


def test(poses, path, rng, per_bin=60, tol=1.0, ways=WAYS, gap=12.0, wrong=2):
    """poses: x y heading of every loaded keyframe in the reference. Returns one row per comparison: way, heading gap, right place?, agreement, error, how far the peak stands out, second peak, cells shared."""
    n = len(poses); c = poses[:, :2] + 6.3 * np.stack([np.cos(poses[:, 2]), np.sin(poses[:, 2])], 1); I, J = np.triu_indices(n, 1); d = np.hypot(*(c[I] - c[J]).T); dh = np.degrees(np.abs((poses[I, 2] - poses[J, 2] + np.pi) % (2 * np.pi) - np.pi)); far = np.abs(path[J] - path[I]) > gap; good = far & (d < 10.5); k = np.flatnonzero(good); good[k] = shared(poses[I[k]], poses[J[k]]) > .2; rows = []   # pairs that share at least a fifth of the ground
    for how in ways.values():
        if how == 1:
            for k in range(n): E.L.sw_kf_prepare(k, 1)
    for lo, hi in BINS:
        q = np.flatnonzero(good & (dh >= lo) & (dh < hi + 1e-6)); q = rng.choice(q, min(per_bin, len(q)), replace=False) if len(q) else q
        for k in q:
            i, j = int(I[k]), int(J[k]); t = rel(poses[i], poses[j]); a, m = rng.uniform(0, 2 * np.pi), 3 * np.sqrt(rng.random()); e = np.array([m * np.cos(a), m * np.sin(a), np.radians(rng.normal(0, 1.5))]); others = np.flatnonzero(np.hypot(*(c - c[j]).T) > 14)
            bad = rng.choice(others, min(wrong, len(others)), replace=False) if len(others) else []
            for name, how in ways.items():
                o = match(i, j, t + e, 4.0, np.radians(3), how); rows.append((how, dh[k], 1, o[3], np.hypot(o[0] - t[0], o[1] - t[1]), o[6], o[4], o[5]) if o is not None else (how, dh[k], 1, 0, 99, 0, 0, 1))
                for b in bad: o = match(int(b), j, t + e, 4.0, np.radians(3), how); rows.append((how, dh[k], 0, o[3], 99, o[6], o[4], o[5]) if o is not None else (how, dh[k], 0, 0, 99, 0, 0, 1))
    return np.array(rows, float).reshape(-1, 8)


def features(r): return np.stack([np.ones(len(r)), r[:, 3], r[:, 3] - r[:, 6], r[:, 5], np.log(np.maximum(r[:, 7], 1))], 1)


def fit_gate(r, tol=1.0, ridge=1e-2):
    """Logistic rule for accepting a match, from right and wrong places of one way of matching."""
    X = features(r); y = ((r[:, 2] == 1) & (r[:, 4] < tol)).astype(float); mu, sd = X.mean(0), X.std(0) + 1e-9; mu[0], sd[0] = 0, 1; Z = (X - mu) / sd; w = np.zeros(5)
    for _ in range(40): p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + ridge * len(y) * np.r_[0, w[1:]] * .01; H = (Z * (p * (1 - p))[:, None]).T @ Z + np.eye(5) * ridge * len(y) * .01; w -= np.linalg.solve(H, g)
    v = w / sd; v[0] = w[0] - (w[1:] * mu[1:] / sd[1:]).sum(); return v


def chance(r, v): return 1 / (1 + np.exp(-features(r) @ v))


def table(rows, tol=1.0, ways=WAYS, gates=None):
    """Share recognised per heading gap, at a bar that refuses 99 % of wrong places. With gates, the bar is on the accepting rule, else on the agreement."""
    rows = rows.copy()
    if gates:
        for name, how in ways.items(): q = rows[:, 0] == how; rows[q, 3] = chance(rows[q], gates[name])
    out = {}
    for name, how in ways.items():
        r = rows[rows[:, 0] == how]; w = r[r[:, 2] == 0]; bar = np.quantile(w[:, 3], .99) if len(w) > 50 else np.nan; g = r[r[:, 2] == 1]; ok = (g[:, 3] > bar) & (g[:, 4] < tol)
        out[name] = dict(bar=float(bar), wrong=len(w), bins=[(int(((g[:, 1] >= a) & (g[:, 1] < b + 1e-6)).sum()), float(ok[(g[:, 1] >= a) & (g[:, 1] < b + 1e-6)].mean()) if ((g[:, 1] >= a) & (g[:, 1] < b + 1e-6)).any() else np.nan) for a, b in BINS], all=(len(g), float(ok.mean()) if len(g) else np.nan))
    return out


def load(npz):
    """Keyframes saved by train/make_pairs.py, into the engine. Returns reference poses and path length."""
    d = np.load(npz); E.L.sw_slam_reset(0, 0, 0); P = d['pose']
    for k in range(len(P)): E.L.sw_kf_add(E.asf(d['L'][k].astype(np.float32)), E.asf(d['w'][k].astype(np.float32) / 255), E.asf(P[k][:9]))
    return P[:, 3:6].astype(float), P[:, 7].astype(float), d['meta']
