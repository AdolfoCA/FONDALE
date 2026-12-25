"""The simple rival of the learned policy: a rule with five weights (unseen ground, known ground seen when the position was still good, going
straight on, turning, heading for what is left), tuned in the same practice ground for the same reward. tune_rule.py out.json"""
import sys, os, json, time, ctypes as C, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); out = sys.argv[1]; sys.argv = sys.argv[:1]
import planner as P
from fondale import engine as E
L = E.L; L.sw_plan_rule.argtypes = [E.fp, C.c_int, P.ip]


def play(W, per, seed):
    """Every set of weights sails the same surveys. Returns error, share seen, length."""
    n = len(W) * per; L.sw_plan_make(n); [L.sw_plan_reset(i, seed + i % per) for i in range(n)]; r, d, inf, a = np.zeros(n, np.float32), np.zeros(n, np.uint8), np.zeros((n, 3), np.float32), np.zeros(n, np.int32); done = np.zeros(n, bool); res = np.zeros((n, 3)); w = np.ascontiguousarray(W, np.float32)
    while not done.all(): L.sw_plan_rule(E.asf(w), per, a.ctypes.data_as(P.ip)); L.sw_plan_step(a.ctypes.data_as(P.ip), E.asf(r), d.ctypes.data_as(P.u8), inf.ctypes.data_as(E.fp)); new = (d > 0) & ~done; res[new] = inf[new]; done |= d > 0
    return res.reshape(len(W), per, 3)


if __name__ == '__main__':
    rng = np.random.default_rng(0); mu, sd = np.array([1., 1., .3, .2, .3]), np.array([1., 1.5, .5, .3, .6]); t = time.time()
    for g in range(28):
        W = mu + sd * rng.normal(size=(40, 5)); W[0] = mu; r = play(W, 48, 1000 * (g + 1)); s = -2 * r[..., 0].mean(1) - 6 * (1 - r[..., 1].mean(1)); k = np.argsort(-s)[:8]; mu = .3 * mu + .7 * W[k].mean(0); sd = .3 * sd + .7 * W[k].std(0) + .01
        if g % 4 == 3: print(g + 1, f'{time.time() - t:.0f}s', 'reward', s[k].mean().round(3), 'error', r[k, :, 0].mean().round(3), 'seen', r[k, :, 1].mean().round(3), 'weights', mu.round(2), flush=True)
    r = play(mu[None], 400, 500_000)[0]; print(f'rule on new surveys: error {r[:, 0].mean():.3f} (sd {r[:, 0].std():.3f}) seen {r[:, 1].mean() * 100:.1f}% length {r[:, 2].mean():.0f} m'); json.dump([float(v) for v in mu], open(out, 'w'))
