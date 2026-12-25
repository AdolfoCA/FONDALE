"""Fit the accepting rule for each way of matching on training worlds. fit_gates.py weights.bin gates.json pairs_folder [worlds]"""
import sys, os, glob, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fondale import engine as E, recognise as G
have = os.path.exists(sys.argv[1]); ways = G.WAYS if have else {'plain': 0}; have and E.weights(0, sys.argv[1]); names = ['blueview900', 'blueview2250', 'oculus750']; rng = np.random.default_rng(7); R = []
for f in sorted(glob.glob(sys.argv[3] + '/*.npz'))[::4][:int(sys.argv[4]) if len(sys.argv) > 4 else 45]: d = np.load(f)['meta']; E.set_sonar(names[int(d[4])], tilt=float(d[0]), r1=float(d[1])); P, path, _ = G.load(f); R.append(G.test(P, path, rng, per_bin=9, ways=ways, wrong=3))
R = np.concatenate(R); out = {}
for n, h in ways.items():
    r = R[R[:, 0] == h]; v = G.fit_gate(r); p = G.chance(r, v); y = (r[:, 2] == 1) & (r[:, 4] < 1); print(n, 'rule', v.round(2), 'right places accepted at 0.9:', (p[y] > .9).mean().round(3), 'wrong accepted:', (p[~y] > .9).mean().round(4), 'at 0.5:', (p[y] > .5).mean().round(3), (p[~y] > .5).mean().round(4)); out[n] = v.tolist()
g = {m: out['imagined' if m == 3 and have else 'plain'] + [0] for m in (1, 2, 3)}; json.dump(g, open(sys.argv[2], 'w')); print('saved')
