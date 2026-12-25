"""Checks of the simulated ping against theory. Each prints what theory says beside what the engine gives."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fondale import engine as E


def flat(n=1200, res=.025): E.L.sw_world_new(n, n, res); E.L.sw_faces(0, 0, 0, 0, 1); E.L.sw_stones(0, 1)
def plain(**kw):
    """A sonar that a textbook would draw: one row of elements, 20 degrees high, driven evenly from end to end, and nothing else."""
    d = E.set_sonar('blueview900', array=[0] * 14, driver=[0, 0, 0, -99, 0, 0, .5, 0, 0], **{'vbeam': 20, 'hbw': 1., 'pulse': .025, 'absorb': .3, 'tilt': 30, **kw}); E.L.sw_shade(1, -99, 0, .5); return d


def speckle(k=60):
    """Echo energy over an even bed: many scatterers add up to an exponential law, contrast 1, and the mean of wave sums is the mean image."""
    plain(snr=60, side=-60); flat(); rng = np.random.default_rng(0); m = E.ping((15, 15, 4, 0, 0, 0), 1).copy(); S = np.array([E.ping((15 + rng.uniform(-3, 3), 15 + rng.uniform(-3, 3), 4, rng.uniform(-3, 3), 0, 0)).copy() for _ in range(k)]); q = m > .1 * m.max(); x = (S[:, q] / m[q]).ravel(); return dict(mean_ratio=x.mean(), contrast=x.std() / x.mean(), above3=(x > 3).mean(), above3_theory=np.exp(-3))


def law():
    """Mean image of an even bed against Lambert's law times the vertical beam, along the middle beam, for three altitudes."""
    out = []
    for H in (3., 4., 5.):
        plain(snr=60, side=-60, r1=12); flat(); m = E.ping((15, 15, H, .3, 0, 0), 1)[120:141].mean(0); r = 1.2 + (np.arange(440) + .5) * 10.8 / 440; sd = np.minimum(H / r, 1); psi = np.radians(30) - np.arcsin(sd); x = .4429 * np.sin(psi) / np.sin(np.radians(10)) * np.pi; b = np.where(np.abs(x) < 1e-6, 1, np.sin(x) / x) ** 4; t = b * sd ** 2 / np.sqrt(np.maximum(1 - sd ** 2, 1e-3)); q = (t > .08 * t.max()) & (r > 1.15 * H) & (r < 11.6); g = m[q] / t[q]; out.append((H, float(g.mean() / 10 ** -2.4), float(g.std() / g.mean())))
    return out


def shadow():
    """A wall 30 cm high: its shadow on a flat bed must end where the ray over its top meets the bed. With the boat level and rolled."""
    out = []
    for d, roll in ((4.8, 0), (5.5, 0), (6.2, 0), (5.5, .15), (5.5, -.15)):
        plain(snr=60, side=-60, r1=12); flat(); h = E.arr(E.L.sw_h(), 1200, 1200); H = 4.; x0 = int((15 + d) / .025); h[480:720, x0:x0 + 4] = .3; m = E.ping((15, 15, H, 0, 0, roll), 1); mid = int(130 + np.degrees(0) / .5); p = m[mid - 6:mid + 7].mean(0); h[:] = 0; f = E.ping((15, 15, H, 0, 0, roll), 1)[mid - 6:mid + 7].mean(0); r = 1.2 + (np.arange(440) + .5) * 10.8 / 440; q = p / np.maximum(f, 1e-9); face = np.hypot(d, H); inside = (r > face + .06) & (q < .5); end = r[inside].max() if inside.any() else np.nan; w = d + .1; g = w * H / (H - .3); out.append((d, roll, float(np.hypot(g, H)), float(end)))
    return out


def renewal(khz=900):
    """How far the sonar can move before the speckle is new: sideways and straight ahead, at a bed point 7 m away."""
    plain(khz=khz, snr=60, side=-60); flat(); res = {}
    for name, dx, dy in (('ahead', 1, 0), ('sideways', 0, 1)):
        s = np.array([0, .01, .02, .03, .04, .06, .08, .12, .16, .2, .3, .4, .5]); c = np.zeros(len(s)); n = 0
        for x0 in np.arange(10, 16, .5):
            A = None
            for i, q in enumerate(s):
                x, y = x0 + dx * q, 15 + dy * q; I = E.ping((x, y, 4, 0, 0, 0)); g = np.linspace(-.25, .25, 31)[None] + 15; gx = np.linspace(4.9, 6.3, 57)[:, None] + x0 + .3; u, v = gx - x, g - y; r = np.sqrt(u ** 2 + v ** 2 + 16); b = np.arctan2(v, u * np.cos(np.radians(30)) + 4 * np.sin(np.radians(30))); fr = ((r - 1.2) / 8.8 * 440 - .5); fb = (b + np.radians(65)) / np.radians(130) * 260; P = I[np.round(fb).astype(int), np.round(fr).astype(int)]; P = P - P.mean()
                if A is None: A = P
                c[i] += (A * P).mean() / np.sqrt((A * A).mean() * (P * P).mean())
            n += 1
        res[name] = (s, c / n)
    return res


def haze(sv=-50):
    """Water alone, before the first echo from the bed: after the gain its energy must be the echo of a cubic metre times the opening of the beam times the range. Ratio to that at three ranges, and contrast (1 for sound from many small things)."""
    d = plain(snr=200, side=-200, r1=12); flat(); E.L.sw_water(sv, -200, .5, 0, 0, 1); a = np.radians(np.arange(-90, 90, .05)); x = .4429 * np.sin(a) / np.sin(np.radians(10)) * np.pi; b = np.where(np.abs(x) < 1e-6, 1, np.sin(x) / np.where(x == 0, 1, x)) ** 4; open_ = (b * np.cos(a)).sum() * np.radians(.05)
    I = np.array([E.ping((15, 15, 9, .1 * k, 0, 0)).copy() for k in range(40)]); r = 1.2 + (np.arange(440) + .5) * 10.8 / 440; out = []
    for q in (2.5, 5, 8): m = abs(r - q) < .3; v = I[:, 60:200][:, :, m] / (10 ** (sv / 10) * open_ * r[m]); out.append((q, float(v.mean()), float(v.std() / v.mean())))
    E.L.sw_water(-200, -200, .5, 0, 0, 1); return out


def wall():
    """An upright wall facing the sonar, as high as hw, a flat top behind it: how much brighter than the plain bed at the same ranges, in dB, against Lambert's law with the echoes of bed, wall and top added up."""
    out = []; H = 4.
    for hw in (.2, .4, .8):
        for D in (4, 6, 8, 10):
            E.L.sw_world_new(600, 560, .025); h = E.arr(E.L.sw_h(), 560, 600); x0 = int((2 + D) / .025); h[220:340, x0:x0 + 40] = hw; plain(fov=60, tilt=float(np.degrees(np.arctan2(H, D))), nb=120, nr=1080, r1=12, pulse=.01, snr=60, side=-60); I = E.ping((2, 7, H, 0, 0, 0), 1); r = 1.2 + (np.arange(1080) + .5) * .01; a, b = np.hypot(D, H - hw), np.hypot(D, H); q = (r > a + .02) & (r < b - .02); r = r[q]; bed = lambda z: (z / r) ** 2 * r / np.sqrt(r ** 2 - z ** 2); x = np.sqrt(r ** 2 - (H - hw) ** 2)
            t = (bed(H) + D ** 2 / (r * np.sqrt(r ** 2 - D ** 2)) + np.where((x > D) & (x < D + 1), bed(H - hw), 0)).mean() / bed(H).mean(); out.append((hw, D, float(10 * np.log10(t)), float(10 * np.log10(I[56:64][:, q].mean() / I[np.r_[8:20, 100:112]][:, q].mean()))))
    return out


def every():
    """Speckle contrast over the middle of the picture for every sonar on the list."""
    out = {}
    for n in E.SONARS:
        d = E.set_sonar(n, snr=80, side=-80); flat(); H = min(4, .42 * d['r1']); r = d['r0'] + (np.arange(d['nr']) + .5) * (d['r1'] - d['r0']) / d['nr']; dep = np.degrees(np.arcsin(np.clip(H / r, 0, 1))); ok = (r > 1.25 * H) & (abs(dep - d['tilt']) < d['vbeam'] / 2) & (r < .96 * d['r1']); mid = abs(np.linspace(-.5, .5, d['nb']) * d['fov']) < 10; q = []
        for k in range(16): p = (12 + .4 * k, 15 + .3 * k, H, .2 * k, 0, 0); I = E.ping(p, 0).copy()[mid]; m = E.ping(p, 1)[mid]; q.append(I[:, ok] / m[:, ok])
        q = np.concatenate(q); out[n] = float(q.std() / q.mean())
    return out


def beam(res=.00625):
    """One small bright spot on a silent bed, heard by every sonar on the list: how wide it looks sideways, over the beam width of the data sheet."""
    out = {}
    for n in E.SONARS:
        d = E.set_sonar(n); H = min(4., .42 * d['r1']); D = H / np.tan(np.radians(d['tilt'])); R = np.hypot(H, D); fov = min(d['fov'], 12 * d['hbw']); nb = int(np.ceil(fov / (.1 * d['hbw']))) + 1; nx = int((D + 1.2) / res)
        E.set_sonar(n, fov=fov, nb=nb, nr=100, r0=R - .5, r1=R + .5, pulse=.02, snr=200, side=-200); E.L.sw_world_new(nx, 160, res); m = E.arr(E.L.sw_mu(), 160, nx); m[:] = 0; m[80, int((.5 + D) / res)] = 240; I = E.ping((.5, 80.5 * res, H, 0, 0, 0)); b, r = np.unravel_index(I.argmax(), I.shape); v = I[:, r] / I[b, r]
        lo = np.flatnonzero(v[:b] < .5).max(); hi = b + np.flatnonzero(v[b:] < .5).min(); out[n] = ((hi - (.5 - v[hi]) / (v[hi - 1] - v[hi])) - (lo + (.5 - v[lo]) / (v[lo + 1] - v[lo]))) * fov / (nb - 1) / d['hbw']
    return out


def shell(kind, a, at):
    """A ball of radius a, or a block with half sides a, as triangles around a place."""
    if kind == 'block': v = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * a; f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; return v + at, np.array([t for q in f for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))])
    n, m = 64, 32; v = np.array([[np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)] for t in np.linspace(0, np.pi, m + 1) for p in np.arange(n) * 2 * np.pi / n]) * a + at; q = lambda i, j: i * n + j % n; return v, np.array([t for i in range(m) for j in range(n) for t in ((q(i, j), q(i + 1, j), q(i + 1, j + 1)), (q(i, j), q(i + 1, j + 1), q(i, j + 1)))])


def ball(a=.2):
    """A ball hanging in the water, over a silent bed: its whole echo against Lambert's law added up over the side that faces the sonar, and the shadow it leaves on the bed against the two rays that touch it. Distance, echo over theory, then nearest and farthest range of the shadow: theory, engine."""
    out = []; H, zb = 4., 2.2
    for D in (2.5, 3.5, 4.5):
        c = np.array([D, 0, zb - H]); R = np.linalg.norm(c); d = plain(snr=60, side=-60, tilt=float(np.degrees(np.arcsin((H - zb) / R))), r0=1, r1=14, nr=1300, pulse=.02); E.L.sw_world_new(800, 480, .025); E.arr(E.L.sw_mu(), 480, 800)[:] = 0; E.L.sw_mesh_clear(); v, f = shell('ball', a, np.array([2 + D, 6, zb])); E.mesh(v, f, -12., .005); I = E.ping((2, 6, H, 0, 0, 0), 1); r = 1 + (np.arange(1300) + .5) * .01; q = abs(r - R) < a + .1; got = (I[:, q] * r[q]).sum() * np.radians(d['fov']) / (d['nb'] - 1) * .01
        t, p = np.meshgrid((np.arange(200) + .5) / 200 * np.pi, (np.arange(400) + .5) / 400 * 2 * np.pi, indexing='ij'); n = np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], -1); w = c + a * n; l = np.linalg.norm(w, axis=-1); ct = np.maximum(-(n * w).sum(-1) / l, 0); tilt = np.arcsin((H - zb) / R); up = (w[..., 0] * np.sin(tilt) + w[..., 2] * np.cos(tilt)) / l; x = .4429 * np.pi * up / np.sin(np.radians(10)); B = np.where(abs(x) < 1e-6, 1, np.sin(x) / np.where(x == 0, 1, x)) ** 4; want = 10 ** -1.2 * (ct ** 2 * B * a * a * np.sin(t)).sum() * (np.pi / 200) * (2 * np.pi / 400)
        flat(800); bed = E.ping((2, 10, H, 0, 0, 0), 1).copy(); E.L.sw_mesh_clear(); v[:, 1] += 4; E.mesh(v, f, -40., .01); I = E.ping((2, 10, H, 0, 0, 0), 1); mid = slice(127, 134); g = bed[mid].mean(0); k = I[mid].mean(0) / np.maximum(g, 1e-12); dark = r[(k < .5) & (g > .02 * g.max())]; e, s = np.arcsin((H - zb) / R), np.arcsin(a / R); out.append((D, float(got / want), float(H / np.sin(e + s)), float(dark.min()) if len(dark) else np.nan, float(H / np.sin(e - s)), float(dark.max()) if len(dark) else np.nan))
    E.L.sw_mesh_clear(); return out


def block():
    """The same block on the bed, once as a shape and once in the map of heights: how much brighter its face is than the bed at the same ranges, in dB."""
    out = []; H = 4.
    for hw in (.2, .4, .8):
        D = 6.; q = []; r = 1.2 + (np.arange(1080) + .5) * .01; a, b = np.hypot(D, H - hw), np.hypot(D, H); face = (r > a + .02) & (r < b - .02)
        for shape in (0, 1):
            plain(fov=60, tilt=float(np.degrees(np.arctan2(H, D))), nb=120, nr=1080, r1=12, pulse=.01, snr=60, side=-60); E.L.sw_world_new(600, 560, .025); E.L.sw_mesh_clear(); h = E.arr(E.L.sw_h(), 560, 600); x0 = int((2 + D) / .025)
            if shape: v, f = shell('block', np.array([.5, 1.5, hw / 2]), np.array([2 + D + .5, 7, hw / 2])); E.mesh(v, f, -24., .0125)
            else: h[220:340, x0:x0 + 40] = hw
            I = E.ping((2, 7, H, 0, 0, 0), 1); q.append(float(10 * np.log10(I[56:64][:, face].mean() / I[np.r_[8:20, 100:112]][:, face].mean())))
        out.append((hw, *q))
    E.L.sw_mesh_clear(); return out


def corner(R=.5, h=1.4, away=1.5, H=.2):
    """An upright plate on a smooth floor that sends back the share R of the pressure. Sound also goes over the floor to the plate and back, and the other way round. Theory: both arrive together at the range of the foot, with 4 R^2 times the energy of the direct echo."""
    def ping(r):
        L = E.L; n = 440; L.sw_world_new(n, n, .01); L.sw_mesh_clear(); E.arr(L.sw_h(), n, n)[:] = 0; E.arr(L.sw_mu(), n, n)[:] = 0; L.sw_stones(0., 1); L.sw_faces(0, 0, 0, 0, 1); L.sw_water(-200, -200, .5, 0, -80, 1); L.sw_mesh_corner(r, 0.); x, y = .5 + away, 2.2
        V = np.array([[x, y + .15, 0], [x, y - .15, 0], [x, y - .15, H], [x, y + .15, H]]); E.mesh(V, np.array([(0, 1, 2), (0, 2, 3)]), db=-20., grain=.004, closed=False); E.set_sonar("aris3000-hf", tilt=45., vbeam=30., r0=.8, r1=3., nb=128, nr=n, snr=-200., hbw=.25, pulse=.002, fov=29.6, array=[0] * 14); q = E.ping([.5, y, h, 0, 0, 0], 1).copy().sum(0); L.sw_mesh_corner(0., 0.); return q
    a, b = ping(0.), ping(R); d = b - a; r = .8 + (np.arange(440) + .5) * 2.2 / 440; return float(np.hypot(away, h)), float((r * d).sum() / d.sum()), 4 * R * R, float(d.sum() / a.sum())


if __name__ == '__main__':
    print('speckle', {k: round(float(v), 3) for k, v in speckle().items()}); print('level and spread against Lambert, by altitude', [tuple(round(q, 3) for q in t) for t in law()]); print('end of shadow (theory, engine)', [tuple(round(q, 2) for q in t) for t in shadow()])
    w = wall(); print('wall over bed, dB (height, distance, theory, engine)', [tuple(round(q, 1) for q in t) for t in w], 'largest error %.1f dB' % max(abs(t[2] - t[3]) for t in w))
    for k in (900, 2250):
        for n, (s, c) in renewal(k).items(): print(k, 'kHz', n, 'half gone after', round(float(np.interp(-.5, -c, s)) * 100, 1), 'cm')
    print('haze: range, level against theory, contrast', [tuple(round(v, 3) for v in t) for t in haze()]); c = every(); print(f'speckle contrast of {len(c)} sonars: {min(c.values()):.2f} to {max(c.values()):.2f}'); w = beam(); print(f'beam width in the picture over the data sheet, {len(w)} sonars: {min(w.values()):.2f} to {max(w.values()):.2f}')
    print('hanging ball: distance, echo over theory, shadow from (theory, engine) to (theory, engine)', [tuple(round(q, 2) for q in t) for t in ball()]); print('block, face over bed in dB: height, as heights, as a shape', [tuple(round(q, 1) for q in t) for t in block()])
    print('corner of an upright plate and a smooth floor: range of the foot (theory, engine), energy over the direct echo (theory, engine)', [round(v, 3) for v in corner()])
