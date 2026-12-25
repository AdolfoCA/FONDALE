import sys, os, numpy as np, ctypes as C, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fondale import engine as E, worlds as R
out, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
for s in range(a, b):
    fn = f'{out}/{s:05d}.npz'
    if os.path.exists(fn): continue
    rng = np.random.default_rng(s); so = R.random_sonar(rng); E.set_sonar(**so); depth = rng.uniform(.27, .46) * so['r1']
    sp = R.seabed(rng); E.world(sp); tr = E.boat(R.wander(rng, (36, 36), 100), speed=rng.uniform(.6, 1.1), depth=depth, waves=rng.uniform(0, .5) ** 1.5, err=1, seed=s)
    E.L.sw_drift(0, 0, 1); log, _ = E.run(tr, every=int(rng.integers(8, 13)), seed=s); H, L, w = E.keyframes(); n = len(H)
    h = np.zeros((n, 56, 104), np.float32); m = h.copy(); l = np.zeros((n, 56, 104), np.uint8)
    for k in range(n): E.L.sw_truth(*[float(v) for v in H[k, 3:6]], float(depth - H[k, 6]), h[k].ctypes.data_as(E.fp), m[k].ctypes.data_as(E.fp), l[k].ctypes.data_as(C.POINTER(C.c_uint8)))
    np.savez(fn, pose=H, L=L.astype(np.float16), w=(w * 255).astype(np.uint8), h=h.astype(np.float16), m=m.astype(np.float16), l=l, meta=np.array([so['tilt'], so['r1'], depth, so['snr'], ['blueview900', 'blueview2250', 'oculus750'].index(so['name'])], np.float32), ate=np.array(E.ate(log[:, 1:3], log[:, 5:7])))
