"""Pictures of lost objects for the finder: random seabeds, random sonars, one ping (or a few averaged) at a time, cut to 192 x 192 at 4 cm."""
import sys, os, numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fondale import engine as E, worlds as R
PX, N = .04, 192
ARIS = dict(khz=1800, fov=30, vbeam=14, tilt=30, nb=128, nr=512, r0=.7, r1=5, hbw=.35, pulse=.01, absorb=.9, snr=22, side=-24)


def fan(I, s, scale=1.0):
    """Ping (beams x bins) to a picture seen from above in the plane of the fan: ahead is down the rows, left is right to left."""
    nb, nr = I.shape; px = PX / scale; h = int(np.ceil(s['r1'] / px)); half = int(np.ceil(s['r1'] * np.sin(np.radians(min(s['fov'] / 2, 90))) / px)); x, y = np.meshgrid((np.arange(h) + .5) * px, (np.arange(2 * half) + .5 - half) * px, indexing='ij')
    r = (np.hypot(x, y) - s['r0']) / (s['r1'] - s['r0']) * nr - .5; t = (np.degrees(np.arctan2(y, x)) + s['fov'] / 2) / s['fov'] * (nb - 1); ok = (r > 1) & (r < nr - 2) & (t >= 0) & (t <= nb - 1)
    k = max(1, int(px / 2 / ((s['r1'] - s['r0']) / nr))); J = cv2.blur(I, (2 * k + 1, 1)); L = np.log(J + 1e-7); return cv2.remap(L, r.astype(np.float32), t.astype(np.float32), cv2.INTER_LINEAR) * ok, ok, half, px


def norm(L, ok):
    """Local contrast: distance from the neighbourhood's mean in units of its spread, so gain and compression of the picture do not matter."""
    w = ok.astype(np.float32); g = lambda z: cv2.GaussianBlur(z, (0, 0), 16, borderType=cv2.BORDER_CONSTANT); m = g(w) + 1e-3; u = g(L * w) / m; v = np.sqrt(np.maximum(g(L * L * w) / m - u * u, 1e-3)); return np.clip((L - u) / (v + .15), -3, 5) * w


if __name__ == '__main__':
    out, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    for f in range(a, b):
        fn = f'{out}/{f:04d}.npz'
        if os.path.exists(fn): continue
        rng = np.random.default_rng(10_000 + f); X, Y = [], []
        for w in range(14):
            aris = rng.random() < .35; U = rng.uniform
            if aris: s = dict(ARIS, tilt=U(22, 50), r1=U(3.2, 6), snr=U(10, 28), hbw=U(.28, .5), absorb=U(.6, 1.6)); depth = U(1.0, 2.6); sz = (12, 12); sc = U(.55, 1.0)
            else: q = R.random_sonar(rng); keys = ["khz", "fov", "vbeam", "tilt", "nb", "nr", "r0", "r1", "hbw", "pulse", "absorb", "snr", "side"]; s = dict(zip(keys, E.SONARS[q['name']])); s.update(r1=q['r1'], tilt=q['tilt'], snr=q['snr']); depth = U(2.4, 5); sz = (20, 20); sc = 1.0
            E.L.sw_sonar(*[s[k] for k in ["khz", "fov", "vbeam", "tilt", "nb", "nr", "r0", "r1", "hbw", "pulse", "absorb", "snr", "side"]]); sp = R.seabed(rng, sz, objects=0); ob = []
            for _ in range(int(rng.integers(5, 11))):
                t = int(rng.integers(1, 13)) if rng.random() > .18 else 1; k = U(.85, 1.15) * sc; r = E.L.sw_object_radius(t) * k; p = np.array([U(2, sz[0] - 2), U(2, sz[1] - 2)])
                if all(np.hypot(*(p - o[1])) > r + o[2] + .25 for o in ob): ob.append((t, p, r, k))
            sp['objects'] = [dict(type=E.OBJECTS[t], x=p[0], y=p[1], yaw=U(0, 360), scale=k, buried=U(0, .4) ** 1.5) for t, p, r, k in ob]; E.world(sp); hh = E.arr(E.L.sw_h(), int(sz[1] / .025), int(sz[0] / .025))
            for _ in range(24):
                t, p, r, k = ob[rng.integers(len(ob))]; g = np.sqrt(max(s['r1'] ** 2 - depth ** 2, 1)); d = U(.35, .95) * g; az = U(0, 2 * np.pi); yaw = az + np.radians(U(-.42, .42) * s['fov']); c = np.array([*(p - d * np.array([np.cos(az), np.sin(az)])), depth]); att = [yaw, U(-.06, .06), U(-.06, .06)]
                n = int(rng.choice([1, 1, 2, 4])); I = 0
                for q in range(n): I = I + np.ctypeslib.as_array(E.L.sw_ping(float(c[0] + .03 * q), float(c[1] + .02 * q), depth, *map(float, att), 0), (s['nb'], s['nr'])).copy() / n
                z = U(.8, 1.25); L, ok, half, px = fan(I.astype(np.float32), s, z); G = norm(L.astype(np.float32), ok); T = []
                M = np.zeros(9, np.float32); cy, sy = np.cos(yaw), np.sin(yaw); cp, spn = np.cos(att[1]), np.sin(att[1]); cr, sr = np.cos(att[2]), np.sin(att[2]); A = np.array([[cy * cp, cy * spn * sr - sy * cr, cy * spn * cr + sy * sr], [sy * cp, sy * spn * sr + cy * cr, sy * spn * cr - cy * sr], [-spn, cp * sr, cp * cr]]); tl = np.radians(s['tilt']); Rm = A @ np.array([[np.cos(tl), 0, np.sin(tl)], [0, 1, 0], [-np.sin(tl), 0, np.cos(tl)]])
                for t2, p2, r2, k2 in ob:
                    v = Rm.T @ (np.array([*p2, .1]) - c); rr = np.linalg.norm(v); be = np.arctan2(v[1], v[0]); el = np.arcsin(v[2] / rr)
                    if v[0] > 0 and rr < s['r1'] - .15 and rr > s['r0'] and abs(be) < np.radians(s['fov'] / 2) - .3 * r2 / rr and abs(el) < np.radians(s['vbeam'] * .95): T.append((rr * np.cos(be) / px, rr * np.sin(be) / px + half, t2, r2 / px))
                if not T: continue
                q = T[rng.integers(len(T))]; x0 = int(np.clip(q[0] - U(.2, .8) * N, -20, max(G.shape[0] - N + 20, -20))); y0 = int(np.clip(q[1] - U(.2, .8) * N, -20, max(G.shape[1] - N + 20, -20))); C = np.zeros((N, N), np.float32); a0, b0 = max(x0, 0), max(y0, 0); piece = G[a0:x0 + N, b0:y0 + N]; C[a0 - x0:a0 - x0 + piece.shape[0], b0 - y0:b0 - y0 + piece.shape[1]] = piece
                lab = [(u - x0, v - y0, c2, e) for u, v, c2, e in T if 2 < u - x0 < N - 2 and 2 < v - y0 < N - 2]; X.append(np.round(C * 25).astype(np.int8)); Y.append(np.array(lab + [(0, 0, 0, 0)] * (12 - len(lab)), np.float32)[:12])
        np.savez(fn, X=np.array(X), Y=np.array(Y))
