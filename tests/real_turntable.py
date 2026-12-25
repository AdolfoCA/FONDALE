"""Real sonar, any side: 23 series of real pictures (ARIS Explorer 3000, Valdenegro-Toro et al.) of objects on a turntable.
One picture of each series is taken as known; from a picture taken at another angle, which of the 23 is it? Nothing here was trained on
real pictures. real_turntable.py out.npz [imagine.bin]"""
import sys, os, glob, re, numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fondale import engine as E
BASE = os.path.join(os.environ.get('SONAR_REAL', 'real'), 'marine-debris-fls-datasets/md_fls_dataset/data/turntable-cropped')


def series(kind='object'):
    S = {}
    for d in sorted(os.listdir(BASE)):
        for f in sorted(glob.glob(f'{BASE}/{d}/{kind}-*.png')): S.setdefault((d, re.sub(r'.*-(sideways|standing)-frame.*', r'\1', f)), []).append(f)
    return S


def energy(f): a = cv2.imread(f, 0).astype(np.float32); return a * a


def angle(e):  # direction of the bright part of a long thin object
    q = cv2.GaussianBlur(e, (0, 0), 2); t = np.quantile(q, .93); y, x = np.nonzero(q > t); w = q[y, x]; x = x - np.average(x, weights=w); y = y - np.average(y, weights=w); c = np.cov(np.stack([x, -y]), aweights=w); l, v = np.linalg.eigh(c); return np.arctan2(v[1, 1], v[0, 1]), l[1] / l[0]


def keyframe(e, px=.03):  # lay the picture 7 m ahead of a boat 4 m above the bed, a picture element taken as 3 cm
    n, m = int(round(e.shape[0] * px / .1)), int(round(e.shape[1] * px / .1)); s = cv2.resize(e, (m, n), interpolation=cv2.INTER_AREA)[::-1, ::-1]; L = np.zeros((112, 208), np.float32); w = L.copy(); r0, c0 = 70 - n // 2, 104 - m // 2; L[r0:r0 + n, c0:c0 + m] = np.log(s / s.mean() + 1e-3); w[r0:r0 + n, c0:c0 + m] = 1
    q = lambda a: np.stack([a[i::2, j::2] for i in (0, 1) for j in (0, 1)]); return E.L.sw_kf_add(E.asf(q(L)), E.asf(q(w)), E.asf(np.array([0, 0, 0, 0, 0, 0, 4, 0, 0], np.float32)))


def seen_from(d): c, s = np.cos(-d), np.sin(-d); return 7 - 7 * c, -7 * s, -d


def score(i, j, d, how, r=.8): o = np.zeros(8, np.float32); x, y, a = seen_from(d); ok = E.L.sw_match(i, j, x, y, a, r, np.radians(4), how, o.ctypes.data_as(E.fp)); return o[3] if ok else 0


WAYS = ('not turned', 'plain', 'imagined')


def main(out, weights=None, gaps=(0, 20, 40, 60, 80, 100, 120, 140, 160, 180), per=12):
    """For every gap: 23 x per questions. Returns gap, series, angle, way, series answered, best score, score of the right one."""
    S = series(); keys = list(S); rows = []; weights and E.weights(0, weights)
    for gap in gaps:
        E.L.sw_slam_reset(0, 0, 0); A, Q = {}, {}
        for a, k in enumerate(keys):
            n = len(S[k])
            for b in range(per): g = 360 * b / per; A[a, b] = keyframe(energy(S[k][round(g / 360 * n) % n])); Q[a, b] = keyframe(energy(S[k][round((g + gap) / 360 * n) % n])) if gap else keyframe(energy(S[k][(round(g / 360 * n) + 1) % n]))
        for b in range(per):
            for a in range(len(keys)):
                for w, name in enumerate(WAYS):
                    if w == 2 and not weights: continue
                    q = np.array([score(A[z, b], Q[a, b], np.radians(gap if w else 0), int(w == 2)) for z in range(len(keys))]); rows.append((gap, a, b, w, int(q.argmax()), q.max(), q[a]))
        r = np.array(rows); print(f'{gap:3d} deg apart: ' + ', '.join(f"{n} {(r[(r[:, 0] == gap) & (r[:, 3] == w)][:, 4] == r[(r[:, 0] == gap) & (r[:, 3] == w)][:, 1]).mean() * 100:.0f}%" for w, n in enumerate(WAYS) if (r[:, 3] == w).any()), flush=True); np.savez(out, rows=r, names=np.array(['/'.join(k) for k in keys]))
    return np.array(rows), keys


def likeness(pics, gaps, per=12):
    """Agreement of an object with itself after a turn, with the picture turned back and without. pics: {name: pictures over one full turn}."""
    rows = []
    for a, (k, P) in enumerate(pics.items()):
        n = len(P); E.L.sw_slam_reset(0, 0, 0); at = {}
        def kf(i): i %= n; at[i] = at[i] if i in at else keyframe(P[i]); return at[i]
        for gap in gaps:
            for b in range(per): i = round(b / per * n); j = i + round(gap / 360 * n); g = np.radians(round(gap / 360 * n) * 360 / n); rows.append((a, gap, b, score(kf(i), kf(j), g, 0), score(kf(i), kf(j), 0, 0)))
    return np.array(rows)


def simulated(step=5, seed=1, size=96, px=.0045):
    """The same experiment in the simulator: small objects on a flat plate, an ARIS looking at them from 2.2 m, one picture every few degrees."""
    s = dict(khz=1800, fov=30, vbeam=14, tilt=25, nb=128, nr=512, r0=.7, r1=3.4, hbw=.3, pulse=.006, absorb=.6, snr=24, side=-26); keys = ["khz", "fov", "vbeam", "tilt", "nb", "nr", "r0", "r1", "hbw", "pulse", "absorb", "snr", "side"]; out = {}
    for k, o in enumerate(E.OBJECTS[1:], 1):
        r = E.L.sw_object_radius(k); E.world(dict(size=[2, 2], res=.005, seed=seed, layers=[dict(type='sediment', p=[-34, 0, .15, .3, .5])], objects=[dict(type=o, x=1, y=1, yaw=20, scale=.17 / r, buried=0)])); E.L.sw_sonar(*[s[q] for q in keys]); P = []
        for d in range(0, 360, step):
            a = np.radians(d); h = .95; g = 2.0; I = E.L.sw_ping(float(1 - g * np.cos(a)), float(1 - g * np.sin(a)), h, float(a), 0., 0., 0); I = E.arr(I, s['nb'], s['nr']); c = np.hypot(g, h); x, y = np.meshgrid(c + (size / 2 - .5 - np.arange(size)) * px, (size / 2 - .5 - np.arange(size)) * px, indexing='ij'); rr, t = np.hypot(x, y), np.degrees(np.arctan2(y, x)); P.append(cv2.remap(I.astype(np.float32), ((rr - s['r0']) / (s['r1'] - s['r0']) * s['nr'] - .5).astype(np.float32), ((t + 15) / 30 * (s['nb'] - 1)).astype(np.float32), cv2.INTER_LINEAR))
        out[o] = P
    return out


if __name__ == '__main__': main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
