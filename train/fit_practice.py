"""How much recognisable ground must two views share before the robot knows the place again? Measured with the real matcher on simulated
missions, for the practice ground of the planner. fit_practice.py pairs_folder [way: 0 plain, 1 imagined]"""
import sys, os, glob, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'unity', 'Assets', 'StreamingAssets')
from fondale import engine as E, recognise as G
how = int(sys.argv[2]) if len(sys.argv) > 2 else 1; E.weights(0, DATA + '/nets/imagine.bin'); gate = np.array(json.load(open(DATA + '/gates.json'))['g%d' % (2 + how)][:5]); rng = np.random.default_rng(4); names = ['blueview900', 'blueview2250', 'oculus750']; gx, gy = np.meshgrid((np.arange(56) + .5) * .2, (np.arange(104) + .5) * .2 - 10.4, indexing='ij'); T, Y = [], []


def cells(k, p):
    """2 m cells of the world in the lit part of the fan, and how recognisable each looks (the same measure as on board)."""
    E.L.sw_kf_prepare(k, 0); P = E.arr(E.L.sw_kf_p2(k), 56, 104); r = np.hypot(gx, gy); lit = (r > 4.2) & (r < 9) & (np.abs(gy) < 1.9 * gx) & (P != 0); x = p[0] + np.cos(p[2]) * gx - np.sin(p[2]) * gy; y = p[1] + np.sin(p[2]) * gx + np.cos(p[2]) * gy; c = (np.floor(x / 2) * 1000 + np.floor(y / 2)).astype(int)[lit]; v = P[lit]; u, i, n = np.unique(c, return_inverse=True, return_counts=True); m = np.bincount(i, v) / n; sd = np.sqrt(np.maximum(np.bincount(i, v * v) / n - m * m, 0)); return {a: 1 / (1 + np.exp(-(b - .42) / .1)) for a, b, k_ in zip(u, sd, n) if k_ > 40}


for f in sorted(glob.glob(sys.argv[1] + '/*.npz'))[:12]:
    d = np.load(f)['meta']; E.set_sonar(names[int(d[4])], tilt=float(d[0]), r1=float(d[1])); P, path, _ = G.load(f); C = [cells(k, p) for k, p in enumerate(P)]; n = len(P); k = 0
    for _ in range(4000):
        i, j = sorted(rng.integers(0, n, 2))
        if path[j] - path[i] < 9: continue
        s = sum((C[i][c] + C[j][c]) / 2 for c in C[i].keys() & C[j].keys())
        if len(C[i].keys() & C[j].keys()) < 3: continue
        t = G.rel(P[i], P[j]); o = G.match(i, j, t + np.r_[rng.normal(0, .8, 2), np.radians(rng.normal(0, 1.))], 2.5, np.radians(3), how); acc = 0
        if o is not None: acc = 1 / (1 + np.exp(-(gate @ np.array([1, o[3], o[3] - o[4], o[6], np.log(max(o[5], 1))])))) > .9 and np.hypot(o[0] - t[0], o[1] - t[1]) < 1
        T.append(s); Y.append(acc); k += 1
        if k >= 160: break
T, Y = np.array(T), np.array(Y, float); e = [0, .02, .05, .1, .2, .3, .5, .8, 1.2, 2, 4, 20]; print('shared texture', ' '.join(f'{a}-{b}: {Y[(T >= a) & (T < b)].mean() * 100:.0f}%({((T >= a) & (T < b)).sum()})' for a, b in zip(e, e[1:]) if ((T >= a) & (T < b)).any())); best = min((((1 - np.exp(-(T + b) / a)).clip(1e-3, 1 - 1e-3), a, b) for a in np.geomspace(.1, 3, 25) for b in (0, .02, .05, .1)), key=lambda q: -(Y * np.log(q[0]) + (1 - Y) * np.log(1 - q[0])).mean()); print('1 - exp(-(T + b) / a): a', best[1].round(2), 'b', best[2]); w = np.zeros(2); X = np.c_[np.ones(len(T)), T]
for _ in range(30): p = 1 / (1 + np.exp(-X @ w)); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(2); w -= np.linalg.solve(H, X.T @ (p - Y))
print(len(T), 'pairs; half chance at', round(-w[0] / w[1], 2), 'cells, spread', round(1 / w[1], 2)); q = np.quantile(T, np.linspace(0, 1, 9)); print('shared', ((q[1:] + q[:-1]) / 2).round(1), 'accepted', np.array([Y[(T >= a) & (T <= b)].mean() for a, b in zip(q, q[1:])]).round(2))
