"""What lies there? Spatial AI on your own recording: a language model proposes, the physics of the sonar judges.

    python -m fondale what BAG --at X Y                 X, Y: a place in the frame of the reference track, in metres
    python -m fondale what BAG --at X Y --pictures satellite.png lidar.png

1. Every ping of the recording that looks at the place is cut out.
2. A 3D model of the place is built from these pings alone: each point of space is looked up in all of them.
3. Claude sees cuts through the model, the pings, and what else you give it (satellite, LiDAR, camera), and says what it could be: some candidates, each built from simple parts. Without Claude the things of Fondale's library are the candidates.
4. Fondale builds each candidate at the place, hears it from where the boat was, and changes its place, turn, size and loudness until the pings fit best. How well they fit, times how likely Claude found it, is its probability.
   The track need not be perfect: each pass of the boat may move a little until it fits. So the thing is a landmark that puts the track right, and with the better track the 3D model is built again.
5. The 3D model of the pings and the form of the best candidate are laid on each other. With few looks that is nearer to the truth than either of them.
6. The next look should come from the side that is farthest from all looks so far.

Writes what/<x>_<y>/: report.html, model.npz, answer.json"""
import base64, html, json, os, shutil, sys, time, multiprocessing as mp
import numpy as np
from . import engine as E, bag as B

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(HERE, "seabed"))
S = {}                                                             # the place under test, shared with the workers
WEIGH = 10.                                                        # how fast a better likeness makes a candidate more probable; found on 22 real things on a turntable (see README)


def axes(yaw, pitch, roll, tilt):
    """The sonar's axes ahead, left and up, as columns in the world; the same as in the engine."""
    cy, sy, cp, sp, cr, sr, ct, st = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll), np.cos(tilt), np.sin(tilt)
    A = np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr], [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr], [-sp, cp * sr, cp * cr]]); return np.stack([A[:, 0] * ct - A[:, 2] * st, A[:, 1], A[:, 0] * st + A[:, 2] * ct], 1)


def flat(P, look):
    """Where points of space (metres from the place, up from the bed) lie in the fan of one look: metres to the right and metres ahead in the plane of the picture; and how far off the middle of the beam."""
    q = (P - np.array([look["x"], look["y"], look["h"]])) @ axes(look["yaw"], look["pitch"], look["roll"], np.radians(look["tilt"])); r = np.linalg.norm(q, axis=-1); a = np.arctan2(q[..., 1], q[..., 0]); return -r * np.sin(a), r * np.cos(a), np.degrees(np.arcsin(np.clip(q[..., 2] / np.maximum(r, 1e-6), -1, 1)))


def cut(I, th0, dth, r0, dr, look, n, px):
    """The part of a ping round the place, n x n pixels of px metres, ahead is up, in dB. I: beams (first on the right) x ranges, energy."""
    import cv2; g = (np.arange(n) - (n - 1) / 2) * px; u, v = np.meshgrid(g, -g); u, v = u + look["u"], v + look["v"]; r = np.hypot(u, v); a = -np.arctan2(u, v); D = cv2.remap(I.astype(np.float32), ((r - r0) / dr - .5).astype(np.float32), ((a - th0) / dth).astype(np.float32), cv2.INTER_LINEAR, borderValue=0)
    return 10 * np.log10(np.maximum(D, 1e-9)), D > 0


def calm(D, ok):
    """What changes slowly is the bed, the beam and the range, not the thing: it is taken away. The rest gets a spread of 1."""
    import cv2; n = len(D); s = n * .22; m = ok.astype(np.float32); D = np.where(ok, D, 0).astype(np.float32); q = D - cv2.GaussianBlur(D * m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3); q = np.where(ok, q, 0); q -= np.where(ok, q[ok].mean() if ok.any() else 0, 0); return np.clip(q / (np.sqrt((q * q).sum() / max(ok.sum(), 1)) + 1e-6), -3, 5)


def first(I, dr):
    """The first echo of the bed in every beam, as a number of ranges: smoothed, it rises three quarters of the way from water to bed and stays there for 11 cm; the rule of BRINA."""
    import cv2; p = cv2.blur(np.sqrt(I), (11, 5)); lo, hi = np.percentile(p, 8, axis=1, keepdims=True), np.percentile(p, 85, axis=1, keepdims=True); up = p > lo + .75 * (hi - lo); n = max(2, int(.11 / dr)); run = cv2.erode(up.astype(np.uint8), np.ones((1, n), np.uint8), anchor=(0, 0)); return np.where(run.any(1), run.argmax(1), -1)


def depth(edge, tilt, vbeam):
    """How deep the bed lies under the sonar at the place: the first echo of a beam comes from its lower rim. How far down that rim reaches is found so that, over the whole track, the depth agrees with the height over the bed."""
    way = lambda q, s: (axes(q[2], q[3], q[4], np.radians(tilt)) @ np.stack([np.cos(s) * np.cos(q[7]), np.cos(s) * np.sin(q[7]), np.full(len(q[7]), -np.sin(s))]))      # directions of the lower rim of all beams
    if not edge: return None
    some = edge[::max(1, len(edge) // 60)]; S_ = np.radians(np.arange(.2 * vbeam, .95 * vbeam, .25)); off = [abs(np.nanmedian([np.nanmedian(-way(q, s)[2] * q[6]) / q[5] for q in some]) - 1) for s in S_]; s = S_[int(np.argmin(off))]; near = []
    for q in edge: d = way(q, s) * q[6]; g = np.hypot(d[0] + q[0], d[1] + q[1]); near += (-d[2])[(g > .5) & (g < 1.4)].tolist()      # beside the thing, not on it
    return float(np.percentile(near, 60)) if len(near) >= 30 else None


WIDE, CELLS = 8., 200                                              # the surroundings: half their width in metres, and pixels
def lay(I, th, rg, L, vbeam):
    """One ping laid on the map of the surroundings, seen from above: how much louder each spot is than others at its range."""
    import cv2; g = np.linspace(-WIDE, WIDE, CELLS); X, Y = np.meshgrid(g, g); u, v, e = flat(np.stack([X, Y, 0 * X], -1), L); r, b = np.hypot(u, v), -np.arctan2(u, v); N = 10 * np.log10(cv2.blur(I, (5, 5)) + 1e-9); N -= np.median(N, axis=0, keepdims=True); on = (np.abs(e) < .5 * vbeam) & (v > 0) & (r > rg[0]) & (r < rg[-1]) & (b > th[0]) & (b < th[-1])
    q = cv2.remap(N, ((r - rg[0]) / (rg[-1] - rg[0]) * (len(rg) - 1)).astype(np.float32), ((b - th[0]) / (th[-1] - th[0]) * (len(th) - 1)).astype(np.float32), cv2.INTER_LINEAR); S["loud"] += on * q; S["seen_by"] += on


def looks(a, say=print):
    """All pings that see the place, with where the sonar was. The depth of the bed at the place comes from the pings in which the first echo of the bed fell there."""
    from . import real as Q; log = Q.run(a.bag, a.ref, a.ref_topic, a.sonar, a.imu, a.tilt, a.vbeam, a.rate, a.axes.split(","), a.still, a.start, a.end, gamma=getattr(a, "gamma", 1.), say=say); t0 = Q.run.t0; tilt = a.tilt or B.read_tilt(a.bag) or 30.; T = log[:, 0] + t0; h = log[:, 8]; k = max(1, int(3 / max(np.median(np.diff(T)), .01))); h = np.array([np.median(h[max(0, i - k):i + k + 1]) for i in range(len(h))])
    out, edge, n, half, near = [], [], 64, a.size, 0; far = np.hypot(log[:, 5] - a.at[0], log[:, 6] - a.at[1]); every = max(1, int((far < WIDE + 9).sum() / 400)); S.update(loud=np.zeros((CELLS, CELLS)), seen_by=np.zeros((CELLS, CELLS)))
    for _, _, tt, b in B.messages(a.bag, [a.sonar]):
        s = B.read_sonar(b); t = s["t"] if s["t"] > 0 else tt; i = int(np.abs(T - t).argmin()); rg = s["ranges"]
        if abs(T[i] - t) > .05 or far[i] > WIDE + rg[-1]: continue
        L = dict(t=float(t - t0), x=float(log[i, 5] - a.at[0]), y=float(log[i, 6] - a.at[1]), yaw=float(log[i, 7]), h=float(h[i]), pitch=float(log[i, 10]), roll=float(log[i, 11]), tilt=float(tilt)); k = np.argsort(-s["theta"]); th = -s["theta"][k]; I = B.straight(s["img"].T[k], getattr(a, "gamma", 1.)) ** 2; near += 1      # a recording counts bearings to the right, the engine to the left
        if near % every == 0: lay(I, th, rg, L, a.vbeam)
        if far[i] < rg[-1]: dr = float(np.diff(rg).mean()); f = first(I, dr); edge.append((L["x"], L["y"], L["yaw"], L["pitch"], L["roll"], L["h"], np.where(f < 0, np.nan, rg[0] + f * dr), th))
        u, v, e = flat(np.array([0., 0., .15]), L); r, az = np.hypot(u, v), -np.arctan2(u, v)
        if v <= 0 or not th[0] + .5 * half / r < az < th[-1] - .5 * half / r or not rg[0] + .4 * half < r < rg[-1] - .7 * half or abs(e) > .75 * a.vbeam: continue
        L.update(u=float(u), v=float(v), r=float(r), side=float(np.degrees(np.arctan2(L["y"], L["x"])) % 360)); D, ok = cut(I, th[0], (th[-1] - th[0]) / (len(th) - 1), rg[0] - (rg[1] - rg[0]) / 2, (rg[-1] - rg[0]) / (len(rg) - 1), L, n, 2 * half / n); out.append(dict(L, D=D, ok=ok)); S["sonar"] = dict(khz=s["hz"] / 1000 or 900, fov=float(np.degrees(th[-1] - th[0])), r0=float(rg[0]), r1=float(rg[-1]))
    H = depth(edge, tilt, a.vbeam)
    if H: say(f"The bed lies {H:.2f} m under the sonar there"); [L.update(h=H) for L in out]
    for L, k in zip(out, passes(out)): L["pass"] = int(k)
    return out


def few(L, m):
    """m looks from as many sides and distances as there are."""
    if len(L) <= m: return L
    p = np.array([[q["x"], q["y"]] for q in L]); p = p / np.linalg.norm(p, axis=1, keepdims=True) * (2 + .35 * np.linalg.norm(p, axis=1, keepdims=True)); used = [int(np.argmin([abs(q["r"] - np.median([z["r"] for z in L])) for q in L]))]
    while len(used) < m: used.append(int(np.min(np.linalg.norm(p[:, None] - p[used][None], axis=2), axis=1).argmax()))
    return [L[i] for i in sorted(used)]


def passes(L):
    """The looks of one pass of the boat belong together: what we believe about its position is wrong by the same amount in all of them."""
    s = np.array([q["side"] for q in L]); return np.r_[0, np.cumsum((np.diff([q["t"] for q in L]) > 5) | (np.abs((np.diff(s) + 180) % 360 - 180) > 40))]
def moved(L, d): return [dict(q, x=q["x"] - d[q["pass"]][0], y=q["y"] - d[q["pass"]][1]) if q["pass"] in d else q for q in L]


def model(L, half, step=.04, top=1.4):
    """The 3D model: for every point of space the mean of what the pings show where it would lie."""
    g = np.arange(-half * .8, half * .8 + 1e-6, step); z = np.arange(-.2, top, step); Z, Y, X = np.meshgrid(z, g, g, indexing="ij"); P = np.stack([X, Y, Z], -1).reshape(-1, 3); out = np.zeros(len(P), np.float32); w = np.zeros(len(P), np.float32)
    for q in L: u, v, e = flat(P, q); n = len(q["D"]); px = 2 * half / n; c = ((u - q["u"]) / px + (n - 1) / 2).astype(np.float32); r = ((n - 1) / 2 - (v - q["v"]) / px).astype(np.float32); C = calm(q["D"], q["ok"]); on = (np.abs(e) < 13) & (c > 0) & (c < n - 1) & (r > 0) & (r < n - 1); i, j = r[on].astype(int), c[on].astype(int); a, b = r[on] - i, c[on] - j; out[on] += (1 - a) * ((1 - b) * C[i, j] + b * C[i, j + 1]) + a * ((1 - b) * C[i + 1, j] + b * C[i + 1, j + 1]); w += on
    return np.where(w >= max(1, .3 * len(L)), out / np.maximum(w, 1), 0).reshape(X.shape), g, z


# ---- the physics as the judge
def build(parts, stuff):
    """The parts of a candidate as corners and triangles, and what they are made of."""
    import shapes as Q, recipe as R; out = []
    for j, p in enumerate(parts):
        V, F = Q.part(dict(p, wall=p.get("wall", 0) or 0, open=p.get("open", "none") or "none", points=p.get("points", []) or []), 7 + j); name = p.get("stuff") or stuff; name = name if name in R.STUFF else "stone"
        if len(V): m, s, thin = R.SKIN.get(name, (0, .1, 0)); d = float(np.min(np.ptp(V, 0))); out.append((V.astype(float), Q.triangles(F), R.STUFF[name][0], m, s, d if thin and d < .8 else 0.))
    return out


def hear(C, k, L, n, px):
    """What Fondale hears of a candidate from where the boat was. k: shift x, y, turn, width, height, sink, louder (dB), bed (dB), how rough the bed is, how much higher it lies than the first echoes said."""
    N = 440; res = .025; mid = N * res / 2; lib = E.L; q = S["sonar"]
    if S.get("bed") != N: lib.sw_world_new(N, N, res); S["bed"] = N; r = np.random.default_rng(1); import cv2; S["rough"] = cv2.GaussianBlur(r.normal(size=(N, N)).astype(np.float32), (0, 0), 3) * .03
    lib.sw_mesh_clear(); lib.sw_faces(0, 0, 0, 0, 1); lib.sw_water(-200, -200, .5, 0, -80, 1); E.arr(lib.sw_h(), N, N)[:] = S["rough"] * k[8]; E.arr(lib.sw_plants(0), N, N)[:] = 0; E.arr(lib.sw_mu(), N, N)[:] = np.clip((k[7] + 50) * 4, 0, 255); lib.sw_stones(2.5, 1); c, s = np.cos(np.radians(k[2])), np.sin(np.radians(k[2]))
    for i, (V, F, db, m, w, d) in enumerate(C): W = np.c_[(c * V[:, 0] - s * V[:, 1]) * k[3] + k[0] + mid, (s * V[:, 0] + c * V[:, 1]) * k[3] + k[1] + mid, V[:, 2] * k[4] - k[5]]; E.mesh(W, F, db + k[6], .02, True, i + 1, m, w, d)
    out = []
    for z in L:
        # only the ranges round the place are needed; the boat may stand beside the piece of bed that is built here, so it is moved towards it along the line of sight only when it must
        r0, r1 = max(.6, z["r"] - 1.5 * n * px / 2), z["r"] + 1.5 * n * px / 2; nb = 200; nr = 160; fov = q["fov"]; E.set_sonar("blueview2250" if q["khz"] > 1500 else "blueview900", khz=q["khz"], fov=fov, tilt=z["tilt"], vbeam=S["vbeam"], nb=nb, nr=nr, r0=r0, r1=r1); lib.sw_seed(5); I = E.ping([z["x"] + mid, z["y"] + mid, z["h"] - k[9], z["yaw"], z["pitch"], z["roll"]], 1); D, ok = cut(I + .05 * float(np.median(I[I > 0])), -np.radians(fov / 2) + np.radians(fov / nb / 2), np.radians(fov / nb), r0, (r1 - r0) / nr, z, n, px); out.append((D, ok))
    return out


def pairs(C, k, L):
    """for every look the made ping and the real one, both calm, and zero where one of them has nothing"""
    n = len(L[0]["D"]); out = []
    for (D, ok), z in zip(hear(C, k, L, n, 2 * S["half"] / n), L): on = ok & z["ok"]; out.append((calm(D, on) * on, calm(z["D"], on) * on))
    return out
def like(C, k, L):
    """how alike they are: over all looks together, and look by look. 1 would be the same"""
    q = np.array([((a * b).sum(), (a * a).sum(), (b * b).sum()) for a, b in pairs(C, k, L)]); t = q.sum(0); return float(t[0] / np.sqrt(t[1] * t[2] + 1e-6)), q[:, 0] / np.sqrt(q[:, 1] * q[:, 2] + 1e-6)


START, STEP = np.array([0, 0, 0, 1, 1, 0, 0, -20, 1., 0]), np.array([.1, .1, 15, .12, .15, .06, 4, 3, .6, .08]); MOVE, LIFT = np.arange(-.6, .601, .06), np.arange(-.4, .41, .1)
OFF = .6                                                           # how far (metres) a pass of the boat usually lies wrong against the others
cost = lambda d: .075 * np.square(d).sum() / (2 * OFF ** 2)        # what such a shift costs in likeness: one step in log-probability is about .075
def place(C, k, L):
    """The best place for a candidate as it is turned now: its pings are made once and slid over the real ones, all looks at the same time. Each pass of the boat may move a little by itself, at a price: the thing is a landmark that puts the track right."""
    n = len(L[0]["D"]); px = 2 * S["half"] / n; P = np.stack(np.meshgrid(MOVE, MOVE, LIFT), -1).reshape(-1, 3); own = sorted({z["pass"] for z in L}); T = np.zeros((len(own), len(P))); aa = bb = 0; m = len(MOVE)
    for (a, b), z in zip(pairs(C, k, L), L): F = np.fft.irfft2(np.conj(np.fft.rfft2(a, (2 * n, 2 * n))) * np.fft.rfft2(b, (2 * n, 2 * n))); u, v, _ = flat(P, z); u0, v0, _ = flat(np.zeros(3), z); i, j = -(v - v0) / px, (u - u0) / px; p, q = np.floor(i).astype(int), np.floor(j).astype(int); f, g = i - p, j - q; w = 2 * n; T[own.index(z["pass"])] += (1 - f) * ((1 - g) * F[p % w, q % w] + g * F[p % w, (q + 1) % w]) + f * ((1 - g) * F[(p + 1) % w, q % w] + g * F[(p + 1) % w, (q + 1) % w]); aa += (a * a).sum(); bb += (b * b).sum()
    T = np.pad(T.reshape(-1, m, m, len(LIFT)) / np.sqrt(aa * bb + 1e-6), ((0, 0), (6, 6), (6, 6), (0, 0)), constant_values=-9.); D = np.arange(-6, 7); B = np.max([T[:, 6 + d:6 + d + m] - cost(.06 * d) for d in D], 0); B = np.max([B[:, :, 6 + d:6 + d + m] - cost(.06 * d) for d in D], 0).sum(0); i = int(B.argmax()); y, x, h = np.unravel_index(i, B.shape); w = k.copy(); w[[0, 1, 9]] += P[i]
    Y, X = np.meshgrid(D, D, indexing="ij"); price = .075 * .06 ** 2 * (X ** 2 + Y ** 2) / (2 * OFF ** 2); return float(B.max()), w, {o: tuple(.06 * float(e.ravel()[int((T[c, y:y + 13, x:x + 13, h] - price).argmax())]) for e in (X, Y)) for c, o in enumerate(own)}


def fit(job):
    """Finds place, turn, size and loudness with which a candidate explains the pings best."""
    i, c, L, tries = job; C = build(c["parts"], c.get("stuff", "stone")); rng = np.random.default_rng(i)
    if not C: return i, None
    T = []
    for t in np.arange(0, 360, 20 if c.get("free") else 90): k = START.copy(); k[2] = t; T.append(place(C, k, L))
    T.sort(key=lambda q: -q[0]); far = [q for q in T[1:] if 30 < abs((q[1][2] - T[0][1][2] + 180) % 360 - 180)][:1]; out = []; seen = L
    for _, k, d in T[:1] + far:
        L = moved(seen, d); b, r = like(C, k, L); s = 1.
        for _ in range(tries // 2):
            w = k + STEP * s * rng.normal(size=10) * (rng.random(10) < .4); w[3:5] = np.clip(w[3:5], .6, 1.6); w[5] = np.clip(w[5], -.05, .4); w[6] = np.clip(w[6], -14, 14); w[7] = np.clip(w[7], -36, -6); w[8] = np.clip(w[8], 0, 4); w[:2] = np.clip(w[:2], -.9, .9); w[9] = np.clip(w[9], -.6, .6); v, q = like(C, w, L)
            if v > b: k, r, b, s = w, q, v, min(1.4, s * 1.3)
            else: s = max(.15, s * .96)
        out.append((b - sum(cost(e) for e in d.values()), k, r, d))
    b, k, r, d = max(out, key=lambda q: q[0]); return i, dict(track=d, knobs=[round(float(v), 4) for v in k], r=[round(float(v), 3) for v in r], alike=round(b, 4))
def _begin(s): S.update(s)


def judge(cands, L, tries=70, workers=None, say=print):
    jobs = [(i, c, L, tries) for i, c in enumerate(cands)]; n = min(len(jobs), workers or max(1, (os.cpu_count() or 2) - 1)); done = 0; keep = {k: S[k] for k in ("sonar", "half", "vbeam")}
    with mp.get_context("spawn").Pool(n, _begin, (keep,)) as P:
        for i, f in P.imap_unordered(fit, jobs): cands[i]["fit"] = f; done += 1; say(f"{done} of {len(jobs)}: {cands[i]['name']}" + (f", r = {f['alike']:.2f}" if f else ", cannot be built"))
    cands = [c for c in cands if c["fit"]]; g = np.array([np.log(max(c["p"], .01)) - WEIGH * min(1, len(L) / 6) * np.log(1 - np.clip(c["fit"]["alike"], 0, .97) ** 2) for c in cands]); p = np.exp(g - g.max()); p /= p.sum()
    for c, q in zip(cands, p): c["after"] = round(float(q), 4)
    return sorted(cands, key=lambda c: -c["after"])


def solid(c, g, z):
    """The best candidate's form on the grid of the 3D model: 1 at its skin, falling to 0 within some centimetres."""
    from scipy.ndimage import distance_transform_edt; k = c["fit"]["knobs"]; a = np.radians(k[2]); on = np.zeros((len(z), len(g), len(g)), bool); rng = np.random.default_rng(0)
    for V, F, *_ in build(c["parts"], c.get("stuff", "stone")):
        W = np.c_[(np.cos(a) * V[:, 0] - np.sin(a) * V[:, 1]) * k[3] + k[0], (np.sin(a) * V[:, 0] + np.cos(a) * V[:, 1]) * k[3] + k[1], V[:, 2] * k[4] - k[5] + k[9]]; A, U, T = W[F[:, 0]], W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]]; w = np.linalg.norm(np.cross(U, T), axis=1); f = rng.choice(len(F), 20000, p=w / w.sum()); u, v = rng.random((2, 20000)); s = u + v > 1; u[s], v[s] = 1 - u[s], 1 - v[s]; P = A[f] + u[:, None] * U[f] + v[:, None] * T[f]; i = np.round((P - [g[0], g[0], z[0]]) / (g[1] - g[0])).astype(int); i = i[((i >= 0) & (i < [len(g), len(g), len(z)])).all(1)]; on[i[:, 2], i[:, 1], i[:, 0]] = True
    return np.exp(-(distance_transform_edt(~on) * (g[1] - g[0]) / .06) ** 2).astype(np.float32) if on.any() else on.astype(np.float32)


# ---- the language model as the one who proposes
def png(I, size=None):
    import cv2; I = cv2.resize(I, size, interpolation=cv2.INTER_CUBIC) if size else I; return cv2.imencode(".png", I)[1].tobytes()
def glow(a, lo, hi): import cv2; return cv2.applyColorMap(np.uint8(np.clip((a - lo) / (hi - lo + 1e-6), 0, 1) * 255), cv2.COLORMAP_INFERNO)


def pictures(M, g, z, L, half):
    """What Claude sees: four cuts through the 3D model, the model from two sides, some pings, and the surroundings, all with a scale in metres."""
    import cv2; lo, hi = np.percentile(M, 60), np.percentile(M, 99.93); put = lambda I, t, x, y, s=.6: cv2.putText(I, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, s, (255, 255, 255), 1, cv2.LINE_AA); A = np.zeros((1040, 1040, 3), np.uint8); w = g[-1]; tick = [t for t in np.arange(-3, 3.01, .5) if abs(t) <= w]
    for q, h in enumerate((.05, .25, .5, .85)):
        k = int(np.abs(z - h).argmin()); X, Y = q % 2 * 520 + 60, q // 2 * 520 + 40; A[Y:Y + 440, X:X + 440] = cv2.resize(glow(M[max(k - 1, 0):k + 2].mean(0)[::-1], lo, hi), (440, 440), interpolation=cv2.INTER_CUBIC); put(A, f"cut {h:.2f} m over the bed", X, Y - 12)
        for t in tick: c = int(X + (t + w) / (2 * w) * 440); r = int(Y + 440 - (t + w) / (2 * w) * 440); cv2.line(A, (c, Y + 440), (c, Y + 447), (255, 255, 255), 1); cv2.line(A, (X - 7, r), (X, r), (255, 255, 255), 1); put(A, f"{t:g}", c - 12, Y + 464, .45); put(A, f"{t:g}", X - 48, r + 5, .45)
    s = M[:, 3:-3, 3:-3]; Bp = np.zeros((420, 1040, 3), np.uint8); hh = int(440 * len(z) / len(g))
    for q, (ax, t) in enumerate(((1, "seen from the south: east to the right"), (2, "seen from the east: north to the right"))):
        X = q * 520 + 60; Bp[40:40 + hh, X:X + 440] = cv2.resize(glow(s.max(ax)[::-1], lo, hi), (440, hh), interpolation=cv2.INTER_CUBIC); put(Bp, t, X, 26)
        for m in np.arange(0, z[-1], .5): r = int(40 + hh - (m - z[0]) / (z[-1] - z[0]) * hh); cv2.line(Bp, (X - 7, r), (X, r), (255, 255, 255), 1); put(Bp, f"{m:g}", X - 40, r + 5, .45)
    P = few(L, 4); Cp = np.zeros((300, 1040, 3), np.uint8)
    for q, l in enumerate(P): I = np.uint8(np.clip(calm(l["D"], l["ok"]) * 45 + 90, 0, 255)); Cp[36:36 + 250, q * 260 + 5:q * 260 + 255] = cv2.cvtColor(cv2.resize(I, (250, 250), interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR); put(Cp, f"from {compass(l['side'])}, {l['r']:.1f} m", q * 260 + 8, 24, .55)
    n = S["seen_by"]; E_ = np.where(n > 0, S["loud"] / np.maximum(n, 1), np.nan); lo, hi = np.nanpercentile(E_, 3), np.nanpercentile(E_, 99.5); I = np.uint8(np.where(n > 0, np.clip((np.nan_to_num(E_) - lo) / (hi - lo + 1e-6), 0, 1) * 235 + 20, 0))[::-1]; Dp = np.zeros((900, 900, 3), np.uint8); Dp[40:840, 60:860] = cv2.cvtColor(cv2.resize(I, (800, 800), interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR); put(Dp, "the surroundings from above, north is up, metres", 60, 26); q = int(half / WIDE * 400); cv2.rectangle(Dp, (460 - q, 440 - q), (460 + q, 440 + q), (90, 200, 255), 2)
    for t in range(-8, 9, 2): c = int(460 + t / WIDE * 400); r = int(440 - t / WIDE * 400); cv2.line(Dp, (c, 840), (c, 847), (255, 255, 255), 1); cv2.line(Dp, (53, r), (60, r), (255, 255, 255), 1); put(Dp, f"{t}", c - 10, 868, .5); put(Dp, f"{t}", 22, r + 5, .5)
    return [png(A), png(Bp), png(Cp), png(Dp)]


def compass(deg): return ("east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east")[int(round(deg / 45)) % 8]


SYSTEM = """You help a marine robot to understand what its forward-looking sonar has seen. You get pictures of one place on the seabed: a 3D model that was built from the pings alone, and some of the pings; perhaps also a satellite picture, a LiDAR view or a camera picture of the surroundings. You say what could lie there. A simulator then builds each of your answers and compares it with the real pings, so give answers that differ in form, and build each one from simple parts with true sizes in metres.

How to read the pictures. Bright is a strong echo. Edges and smooth faces that look at the sonar echo most, so a thing can look like a few bright spots or like an outline. Behind a thing, away from the sonar, lies its shadow. The haze that widens upwards comes from the method. Weed is a soft cloud without edges; stones are rounded and cast a shadow; what people made has straight lines, circles, equal distances. It can also be that nothing but the bed or weed is there: then say so, and build it as a low soft mound.

The frame of the parts: metres; x east, y north, z up from the bed; the middle of the picture is 0, 0. `size` of a box: length, width, height. Of a cylinder: lower width, upper width, height (it stands; turn it by 90 about y to lay it down). Of a ball: three widths. Of a ring: outer width, thickness. Of a hull: length, width, height. Of a rock: three widths. Of a tube: thickness, 0, 0, and the points it runs through. `at`: its middle. `turn`: degrees about x, y, z, in this order. `wall`: thickness when it is hollow, else 0."""


def ask(out, more, L, half, say, model="claude-opus-5-6"):
    """Four or five candidates from Claude, with what speaks for each. With an API key it uses the Claude API, otherwise Claude Code, as for a seabed."""
    import recipe as R; form = R.form(candidates=R.rows(R.form(name=R.S, p=R.N, why=R.S, stuff=R.one(*R.STUFF), parts=R.rows(R.PART))), surroundings=R.S); sides = ", ".join(sorted({compass(l["side"]) for l in L})); kind = lambda f: "jpeg" if f.lower().endswith((".jpg", ".jpeg")) else "png"
    Q = [("seen_1.png", "Four cuts through the 3D model from above, north is up."), ("seen_2.png", "The model from two sides."), ("seen_3.png", "Some of the pings, the sonar is at the bottom."), ("seen_4.png", "The surroundings from above, put together from many pings. The place is the square in the middle.")]
    for i, f in enumerate(more): n = f"more_{i + 1}." + kind(f); shutil.copy(f, os.path.join(out, n)); Q.append((n, f"Also of this place: {os.path.splitext(os.path.basename(f))[0].replace('_', ' ')}."))
    first = f"The place is {2 * half:.1f} m wide in the pings. It was seen in {S['seen']} pings, from {sides}, from {min(l['r'] for l in L):.1f} to {max(l['r'] for l in L):.1f} m away."; last = "What could it be? Give four or five candidates, the most likely first, with probabilities that add up to 1. `why`: one short sentence about what in the pictures speaks for it. `surroundings`: one or two sentences about what lies round it."; k = R.key(); say("Claude looks at the pictures" + ("" if k else ", through Claude Code"))
    if k: text = lambda t: {"type": "text", "text": t}; a = R.by_api(k, model, "medium", SYSTEM, [text(first), *[b for n, t in Q for b in (text(t), {"type": "image", "source": {"type": "base64", "media_type": "image/" + kind(n), "data": base64.b64encode(open(os.path.join(out, n), "rb").read()).decode()}})], text(last)], form, say)
    else: a = R.by_claude_code(model, "medium", SYSTEM, "\n".join([first, "The pictures lie in this folder. Open each of them before you answer:", *[f"{n}: {t}" for n, t in Q], last]), form, look=os.path.abspath(out))
    return a["candidates"], a["surroundings"]


def library():
    """Fondale's own things as candidates, each as likely as the others. Where they lie and how they are turned is open."""
    import recipe as R; big = {"car", "timber pile"}; return [dict(name=n, p=1 / len(R.LIBRARY), why="From Fondale's own list.", stuff=s, parts=p, free=True) for n, (s, p) in R.LIBRARY.items() if n not in big]


def next_look(L):
    """The side that is farthest from all looks so far, and a good distance."""
    s = np.array([l["side"] for l in L]); a = np.arange(0, 360, 5.); d = np.min(np.abs((a[:, None] - s[None] + 180) % 360 - 180), axis=1); return float(a[d.argmax()]), float(d.max()), float(np.median([l["r"] for l in L]))


def report(out, a, L, M, g, z, cands, F, around, nxt):
    """One page that opens in any browser."""
    import cv2; os.makedirs(out, exist_ok=True); im = lambda b, w="100%": f'<img style="width:{w}" src="data:image/png;base64,{base64.b64encode(b).decode()}">'; lo, hi = np.percentile(M, 60), np.percentile(M, 99.93); P = few(L, 3); best = cands[0]; n = len(L[0]["D"]); px = 2 * S["half"] / n; esc = html.escape; grey = lambda D, ok: np.uint8(np.clip(calm(D, ok) * 45 + 90, 0, 255))
    rows = [("Recorded pings", [grey(l["D"], l["ok"]) for l in P])] + [(c["name"] + ", as Fondale hears it", [grey(D, ok & l["ok"]) for (D, ok), l in zip(hear(build(c["parts"], c.get("stuff", "stone")), np.array(c["fit"]["knobs"]), moved(P, c["fit"]["track"]), n, px), P)]) for c in cands[:2]]; pair = "".join(f"<p><b>{esc(t)}</b></p>" + im(png(np.hstack([cv2.copyMakeBorder(cv2.resize(i, (300, 300), interpolation=cv2.INTER_CUBIC), 0, 0, 0, 8, cv2.BORDER_CONSTANT, value=255) for i in I]))) for t, I in rows)
    low = z < .4; top = lambda V, a_, b_: glow(V[(z > -.05)].max(0)[::-1], a_, b_); two = np.hstack([cv2.resize(top(M, lo, hi), (440, 440), interpolation=cv2.INTER_CUBIC), np.full((440, 12, 3), 255, np.uint8), cv2.resize(top(F, np.percentile(F, 60), np.percentile(F, 99.93)), (440, 440), interpolation=cv2.INTER_CUBIC)]); bars = "".join(f'<div class="c"><b>{esc(c["name"])}</b> <span>{100 * c["after"]:.0f} %</span><div class="t"><i style="width:{100 * c["after"]:.1f}%"></i></div><p>{esc(c["why"])} Before the check {100 * c["p"]:.0f} %. Recorded and made pings agree with r = {c["fit"]["alike"]:.2f}.</p></div>' for c in cands[:6])
    open(os.path.join(out, "report.html"), "w", encoding="utf-8").write(f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>What lies at {a.at[0]:g}, {a.at[1]:g}?</title><style>body{{font:18px/1.5 system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#17221f}}h1{{font-size:30px;line-height:1.2}}h2{{margin-top:34px}}img{{display:block;border-radius:8px}}.c{{margin:14px 0}}.c span{{float:right}}.c p{{margin:4px 0;color:#555}}.t{{background:#e8eeeb;height:14px;border-radius:7px;overflow:hidden}}.t i{{display:block;height:100%;background:#0b7d6b}}</style>
<h1>What lies at {a.at[0]:g}, {a.at[1]:g}?</h1><p>Most likely: <b>{esc(best["name"])}</b>, {100 * best["after"]:.0f} % among the candidates. Seen in {S["seen"]} pings; {len(L)} of them were held against the candidates.</p>{f"<p>{esc(around)}</p>" if around else ""}<h2>Candidates</h2>{bars}<h2>Recorded pings and made pings</h2>{pair}<h2>The thing in 3D, from above</h2><p>Left: from the pings. Right: laid on the form of the best candidate. {2 * g[-1]:.1f} m wide, north is up. {S['moved']}</p>{im(png(two))}<h2>The surroundings</h2><p>From above, put together from many pings. The place is the square in the middle.</p><img style="width:100%" src="data:image/jpeg;base64,{base64.b64encode(cv2.imencode(".jpg", cv2.imread(os.path.join(out, "seen_4.png")), [cv2.IMWRITE_JPEG_QUALITY, 82])[1]).decode()}"><h2>Where to look next</h2><p>From the <b>{compass(nxt[0])}</b> ({(90 - nxt[0]) % 360:.0f}° on the compass), about {nxt[2]:.0f} m away: no ping came from within {nxt[1]:.0f}° of there.</p><p>Position of the sonar: x = {a.at[0] + .87 * nxt[2] * np.cos(np.radians(nxt[0])):.1f}, y = {a.at[1] + .87 * nxt[2] * np.sin(np.radians(nxt[0])):.1f}, looking back at the place.</p></html>"""); return os.path.join(out, "report.html")


def main(a, say=print):
    S.update(half=a.size, vbeam=a.vbeam); t = time.time(); L = looks(a, say=say); S["seen"] = len(L)
    if not L: raise SystemExit("No ping of this recording looks at that place. Is it in the frame of the reference track?")
    say(f"{len(L)} pings look at the place, from {', '.join(sorted({compass(l['side']) for l in L}))}"); U = few(L, 24); M, g, z = model(few(L, 60), a.size); pics = pictures(M, g, z, U, a.size); around = ""
    out = os.path.join(a.out, f"{a.at[0]:g}_{a.at[1]:g}"); os.makedirs(out, exist_ok=True); [open(os.path.join(out, f"seen_{i + 1}.png"), "wb").write(b) for i, b in enumerate(pics)]
    if a.list: cands = library()
    else: cands, around = ask(out, a.pictures or [], U, a.size, say)
    cands = judge(cands, few(L, a.pings), a.tries, a.workers, say); fit_ = cands[0]["fit"]; seen = L
    _, k, d = place(build(cands[0]["parts"], cands[0].get("stuff", "stone")), np.array(fit_["knobs"]), [q for p in sorted({q["pass"] for q in L}) for q in few([q for q in L if q["pass"] == p], 4)]); M2 = model(few(moved(L, d), 60), a.size)[0]; off = 100 * np.linalg.norm(np.array(list(d.values())) - np.mean(list(d.values()), 0), axis=1)
    if len(d) > 1 and M2.var() > M.var(): fit_.update(knobs=k.round(4).tolist(), track=d); L, M = moved(L, d), M2; S["moved"] = f"With the thing as a landmark the {len(d)} passes of the boat were moved by {np.median(off):.0f} cm (at most {off.max():.0f} cm), which made the model clearer."
    else: S["moved"] = "The passes of the boat meet well as they are."      # the track is only touched when the pings then agree better
    say(S["moved"])
    f = solid(cands[0], g, z); m = len(L); one = lambda V: (V - V.mean()) / (V.std() + 1e-6); w = .5 if m < 4 else .35 if m < 12 else .2; F = (1 - w) * one(M) + w * one(f); nxt = next_look(L); p = report(out, a, few(seen, a.pings), M, g, z, cands, F, around, nxt)
    np.savez_compressed(os.path.join(out, "model.npz"), pings=M, both=F, form=f, x=g, z=z); json.dump(dict(at=a.at, pings=m, surroundings=around, candidates=[{k: v for k, v in c.items() if k != "free"} for c in cands], next=dict(side_deg=nxt[0], gap_deg=nxt[1], range_m=nxt[2])), open(os.path.join(out, "answer.json"), "w"), indent=1)
    say(f"\nMost likely: {cands[0]['name']}, {100 * cands[0]['after']:.0f} %" + (f". Then {cands[1]['name']}, {100 * cands[1]['after']:.0f} %" if len(cands) > 1 else "") + f".\nNext look: from the {compass(nxt[0])}, about {nxt[2]:.0f} m away.\nReport: {os.path.abspath(p)}     ({time.time() - t:.0f} s)"); return cands, L, M, F, p
