"""A recipe becomes a seabed. Runs inside Blender:

    blender -b --factory-startup -P seabed/build.py -- recipe.json folder        make it
    blender -b folder/seabed.blend -P seabed/build.py -- --from-blend folder     you changed it by hand in Blender: write the folder again

numpy shapes the ground. Blender makes the things, drops them, lets them come to rest, colours everything and takes a picture."""
import bpy, copy, json, math, os, shutil, sys, time, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import recipe as R, survey as V; R.AREA = V.area(sys.argv) or R.AREA; import sense as S, shapes as Q   # a measured seabed brings its own size

RES, STEP = .025, 4                                               # cells of the sonar's seabed in metres; every fourth one is a corner in Blender
W, H = R.AREA; NX, NY = round(W / RES), round(H / RES); XS, YS = (np.arange(NX, dtype="f4") + .5) * RES, (np.arange(NY, dtype="f4") + .5) * RES
rad, T0 = math.radians, time.time()
say = lambda *a: print("SAY", *a, flush=True)                     # the app shows these lines
smooth = lambda x: (lambda t: t * t * (3 - 2 * t))(np.clip(x, 0, 1))
rgb = lambda c: np.array([int(c[k:k + 2], 16) for k in (1, 3, 5)], "f4") / 255
linear = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
CUT = {1: .6, 2: .16, 3: .09, 4: .055}; PEBBLES = {1: 0, 2: .3, 3: .9, 4: 2.2}; PLANTS = {1: .4, 2: 1, 3: 1.6, 4: 2.4}; SAMPLES = {1: 12, 2: 24, 3: 32, 4: 48}   # what a level of detail means here: longest edge of a thing in metres, small stones to a square metre, plants, quality of the picture
CROWN = {"seagrass": .2, "kelp": .3, "bladderwrack": .25, "turf": .25}   # how much lower a plant is at its edge
CLUMP = [12, 1, 8, .2, .2]                                     # weed closes into clumps: their size in metres, how ragged (0) or round (2), how sharp their edge, how much the clumps and the plants in them differ in height (rule 27)
_k = None


def field(L, soft, seed, short=0):
    """Random relief with a spread of 1. L: length of its largest features in metres, short: of its smallest. soft: 0 jagged, 2 smooth."""
    global _k
    if _k is None: _k = np.hypot(np.fft.fftfreq(NY, RES)[:, None], np.fft.rfftfreq(NX, RES)[None]).astype("f4")
    a = (1 + (_k * L) ** 2) ** (-.5 * (soft + 1)) * (_k * short < 1); a[0, 0] = 0; n = np.fft.irfft2(np.fft.rfft2(np.random.default_rng(seed).standard_normal((NY, NX), "f4")) * a, s=(NY, NX)).astype("f4"); return n / n.std()


def win(x0, x1, y0, y1): i, j, k, l = max(0, int(x0 / RES)), min(NX, int(x1 / RES) + 1), max(0, int(y0 / RES)), min(NY, int(y1 / RES) + 1); return np.s_[k:l, i:j], XS[None, i:j], YS[k:l, None]
def sample(h, x, y): return h[np.clip((np.asarray(y) / RES).astype(int), 0, NY - 1), np.clip((np.asarray(x) / RES).astype(int), 0, NX - 1)]


def ground(rec, seed):
    """Height in metres, echo in dB, colour, and where plants grow."""
    b, g = rec["bed"], rec["relief"]; low, mid, tiny = field(9, 1.2, seed), field(2.5, .8, seed + 1), field(.12, .2, seed + 2); base = rgb(b["colour"]); a = rad(g["down_toward_deg"]); u = XS[None] * math.cos(a) + YS[:, None] * math.sin(a); plants = []
    h = -g["slope_m"] * R.drop(u - (u.min() + u.max()) / 2, np.ptp(u), g["slope_over_m"])
    if g["hills_m"] > 0: h = h + g["hills_m"] / 4 * field(g["hills_length_m"], 1.6, seed + 3)
    if g["rough_cm"] > 0: h = h + g["rough_cm"] / 400 * field(g["rough_length_m"], .9, seed + 4)
    if g["natural_cm"] > 0: f = field(12, .69, seed + 5) * np.exp(.42 * field(3.5, 1.3, seed + 6)); one = round(1 / RES); h = h + g["natural_cm"] / 100 / np.sqrt(np.mean((f[:, one:] - f[:, :-one]) ** 2)) * f   # rule 25: rough at every size, here more and there less
    spots = field(5, .45, seed + 7, .5); h = h.astype("f4"); mu = b["echo_db"] + b["patchy_db"] * spots; col = base * (1 + .07 * low + .04 * mid + .05 * spots)[..., None]   # rule 28

    def disc(q, soft=.3):                                         # a round place with a ragged edge; radius 0 is everywhere
        r = q["radius"]
        if r <= 0: return np.s_[:, :], XS[None], YS[:, None], np.ones((1, 1), "f4")
        s, x, y = win(q["x"] - 1.3 * r, q["x"] + 1.3 * r, q["y"] - 1.3 * r, q["y"] + 1.3 * r); return s, x, y, smooth((1 + soft / 2 - np.hypot(x - q["x"], y - q["y"]) / r * (1 + .13 * low[s])) / soft)
    for q in rec["mounds"]: s, x, y = win(q["x"] - 2.4 * q["radius"], q["x"] + 2.4 * q["radius"], q["y"] - 2.4 * q["radius"], q["y"] + 2.4 * q["radius"]); d = np.hypot(x - q["x"], y - q["y"]) / q["radius"] * (1 + .15 * low[s]); h[s] += q["height_m"] * np.exp(-1.6 * d ** 2.4)
    for q in rec["channels"]:
        p = np.array(q["points"], "f4"); hw = q["width"] / 2; pad = 2.2 * hw; s, x, y = win(p[:, 0].min() - pad, p[:, 0].max() + pad, p[:, 1].min() - pad, p[:, 1].max() + pad); d = np.full(h[s].shape, 1e9, "f4")
        for (x0, y0), (x1, y1) in zip(p[:-1], p[1:]): L2 = max((x1 - x0) ** 2 + (y1 - y0) ** 2, 1e-6); t = np.clip(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / L2, 0, 1); d = np.minimum(d, np.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0)))
        t = d / hw * (1 + .12 * low[s]); deep = np.where(t < 1, .5 + .5 * np.cos(np.pi * np.clip(t, 0, 1)), 0); h[s] -= q["depth_m"] * (deep - .1 * np.exp(-((t - 1.15) / .25) ** 2)); col[s] *= 1 - .1 * deep[..., None]
    for k, q in enumerate(rec["ripples"]):
        if q["height_cm"] <= 0 or q["length_m"] <= 0: continue
        s, x, y, m = disc(q); lam, t = q["length_m"], rad(q["crest_deg"] + 90); bend = field(5 * lam, 1.1, seed + 20 + k)[s]; ph = 2 * np.pi / lam * (x * math.cos(t) + y * math.sin(t)) + 1.1 * bend; crest = (1 - np.abs(np.sin(ph / 2))) ** 1.25; a = m * np.clip(.8 + .3 * low[s], .15, 1.2)
        h[s] += q["height_cm"] / 100 * a * (crest - .32); col[s] *= (1 - .14 * a * (.45 - crest))[..., None]
    for k, q in enumerate(rec["scars"]):
        r = np.random.default_rng(seed + 40 + k)
        for _ in range(int(round(q["count"]))):
            w = q["width_m"] / 2; L = q["length_m"] * r.uniform(.45, 1); a = rad(q["heading_deg"] + r.normal() * q["spread_deg"] / 2); v, c = r.uniform() ** .5 * (q["radius"] - .3 * L if q["radius"] > .3 * L else 0), r.uniform(0, 2 * np.pi); x0, y0 = q["x"] + v * math.cos(c), q["y"] + v * math.sin(c); e = L / 2 + 3 * w
            s, x, y = win(x0 - abs(e * math.cos(a)) - 1, x0 + abs(e * math.cos(a)) + 1, y0 - abs(e * math.sin(a)) - 1, y0 + abs(e * math.sin(a)) + 1); al = (x - x0) * math.cos(a) + (y - y0) * math.sin(a); t = np.abs(-(x - x0) * math.sin(a) + (y - y0) * math.cos(a) + r.uniform(-.03, .03) * al * al / L * 4) / w; end = smooth((L / 2 - np.abs(al)) / (.12 * L)) * r.uniform(.6, 1)
            cut = np.clip(1 - t * t, 0, 1); h[s] -= q["depth_cm"] / 100 * end * (cut - .4 * np.exp(-((t - 1.35) / .35) ** 2)); col[s] *= (1 - .12 * end * cut)[..., None]
    h = slide(h, S.Sea(rec).steep); steep = steepest(h)            # of the ground itself, before plants and mussels grow on it
    for k, q in enumerate(rec["patches"]):
        db, stones, c = R.BEDS[q["kind"]]; weed = q["kind"] in R.WEED; living = weed or q["kind"] == "mussels"; s, x, y, m = disc(q); n = field(*(CLUMP[:2] if living else (3.2, .7)), seed + 60 + k)[s]; inside = n[np.broadcast_to(m, n.shape) > .5]
        if not len(inside): continue
        cov = smooth((n - np.quantile(inside, 1 - min(q["cover"], .995))) * (CLUMP[2] if living else 1.8) + .5) * m; lump = np.clip(.62 + .38 * tiny[s], 0, 1.7)
        h[s] += {"mussels": .045, "shells": .01, "gravel": .015, "rock": .1}.get(q["kind"], 0) * cov * (np.clip(.7 + .35 * mid[s], .2, 1.6) if q["kind"] == "rock" else lump); mu[s] += (db + b["patchy_db"] * spots[s] + (.35 * stones - .5 * b["stones_db"]) * tiny[s] - mu[s]) * cov; col[s] += (rgb(c) * (1 + .22 * (lump - .6))[..., None] - col[s]) * (cov * .93)[..., None]
        if weed: plants.append((q["kind"], s, cov, q["tall_m"]))
    h -= h.mean(); np.minimum(h, rec["water_depth_m"] - 1.3, out=h); col *= (1 + (.02 + .012 * b["stones_db"]) * tiny)[..., None]; return h, mu, col, plants, steep


def stones(rec, h, mu, col, seed, found=()):
    """Loose rocks: pressed into the map that the sonar hears, and as shapes for the eye. Returns the shapes, for the app and for the picture alone, where weed finds a hold in a dense field (2 on a stone, little between them), and how high the stones that have a shape stand."""
    r = np.random.default_rng(seed + 80); kinds = [[Q.rock(1, 1, 1, seed + 100 + k, f) for k in range(12)] for f in (1, 2, 3)]; tri = [Q.triangles(k[0][1]) for k in kinds]; place = [found] if len(found) else []   # found: x, y and size of the stones that a sonar saw
    for q in rec["rocks"]:
        n = min(12000, int(S.many(q) * math.pi * q["radius"] ** 2 / 100)); a, d = r.uniform(0, 2 * np.pi, n), q["radius"] * r.uniform(0, 1, n) ** .5; s = S.size(q, r.uniform(0, 1, n)); x, y = q["x"] + d * np.cos(a), q["y"] + d * np.sin(a)
        if "cover" in q: x, y = (v + .1 * q["radius"] * r.normal(size=n) + 1.5 * sample(field(5, .8, seed + 82 + k), x, y) for k, v in enumerate((x, y)))   # no field of stones is a circle, and none is even
        place.append(np.stack([x, y, s], 1))
    place = np.concatenate(place or [np.zeros((0, 3))]); place = place[(place[:, 0] > .5) & (place[:, 0] < W - .5) & (place[:, 1] > .5) & (place[:, 1] < H - .5)]; place = place[np.argsort(-place[:, 2])][:16000]; full = len(place) > 4000; shown = 1500 if full else 2500; V, F, C, k0 = [], [], [], 0; top = h.copy(); tone = rgb(R.STUFF["stone"][1])
    for i_, (x, y, s) in enumerate(place):
        if i_ == 5000: large = top.copy()
        f = 0 if s < .22 else 1 if s < (1. if full else .7) else 2; k = r.integers(12); v = kinds[f][k][0] * [s * r.uniform(.85, 1.2), s * r.uniform(.6, 1), s * r.uniform(.45, .8)] @ Q.turn(r.normal() * 9, r.normal() * 9, r.uniform(0, 360)).T; v += [x, y, sample(h, x, y) + np.ptp(v[:, 2]) * r.uniform(-.05, .38)]; t = tri[f]
        m = int(14 * (s / RES) ** 2) + 40; w = t[r.integers(len(t), size=m)]; p, q = r.uniform(size=(2, m)); o = p + q > 1; p[o], q[o] = 1 - p[o], 1 - q[o]; z = v[w[:, 0]] + p[:, None] * (v[w[:, 1]] - v[w[:, 0]]) + q[:, None] * (v[w[:, 2]] - v[w[:, 0]])
        i, j = np.clip((z[:, 0] / RES).astype(int), 0, NX - 1), np.clip((z[:, 1] / RES).astype(int), 0, NY - 1); np.maximum.at(top, (j, i), z[:, 2].astype("f4")); tint = tone * r.uniform(.72, 1.18) * [1, r.uniform(.96, 1.02), r.uniform(.92, 1.04)]
        if len(V) < 5000: k0 *= len(V) != shown; V.append(v); F.append(t + k0); C.append(np.full((len(v), 3), tint)); k0 += len(v)   # the smaller ones are in the ground, which the picture shows as well
    for _ in range(2): low, c = np.minimum(np.minimum(top[1:-1, :-2], top[1:-1, 2:]), np.minimum(top[:-2, 1:-1], top[2:, 1:-1])), top[1:-1, 1:-1]; pit = (low > c + .02) & (low > h[1:-1, 1:-1] + .02); c[pit] = low[pit]   # single cells that no point fell on
    large = top if len(place) <= 5000 else large; lift = np.where((large > h + .006) & (top < large + .02), top - h, 0); new = top > h + .006; mu[new] = R.STUFF["stone"][0] + 1.5 * np.random.default_rng(seed + 81).standard_normal(int(new.sum())); col[new] = tone * .8; h[:] = top; say(len(place), "rocks"); hold = None
    for q in rec["rocks"]:
        if (c := S.share(q)) > .1: hold = np.ones((NY, NX), "f4") if hold is None else hold; s, x, y = win(q["x"] - q["radius"], q["x"] + q["radius"], q["y"] - q["radius"], q["y"] + q["radius"]); hold[s] = np.minimum(hold[s], np.where(np.hypot(x - q["x"], y - q["y"]) < q["radius"], max(.25, 1.375 - 3.75 * c), 1))
    if hold is not None: hold[new] = 2
    return [tuple(map(np.concatenate, (V[a], F[a], C[a]))) if V[a] else None for a in (slice(shown), slice(shown, None))], hold, lift


def pebbles(n, h, mu, col, seed):
    """Small stones of 4 to 14 cm, straight into the map."""
    if n < 1: return
    r = np.random.default_rng(seed + 85); n = int(n); i, j = r.integers(4, NX - 4, n), r.integers(4, NY - 4, n); a = .02 * 3.4 ** (r.uniform(size=n) ** 2.2) / RES; b = a * r.uniform(.6, 1, n); t = r.uniform(0, np.pi, n); g = np.arange(-3, 4); dy, dx = np.meshgrid(g, g, indexing="ij"); dx, dy = dx.ravel()[None], dy.ravel()[None]; u, v = (dx * np.cos(t)[:, None] + dy * np.sin(t)[:, None]) / a[:, None], (-dx * np.sin(t)[:, None] + dy * np.cos(t)[:, None]) / b[:, None]; q = 1 - u * u - v * v; q[:, 24] = np.maximum(q[:, 24], .5); w = q > 0; J, I = (j[:, None] + dy)[w], (i[:, None] + dx)[w]
    top = (h[j, i][:, None] + b[:, None] * RES * .75 * np.sqrt(np.maximum(q, 0)))[w]; np.maximum.at(h, (J, I), top.astype("f4")); mu[J, I] = (R.STUFF["stone"][0] - 2 + 2 * r.standard_normal((n, 1)) * np.ones((1, 49)))[w]; c = rgb(R.STUFF["stone"][1]) * r.uniform(.6, 1.1, (n, 1)); col[J, I] = np.repeat(c[:, None], 49, 1)[w]


def aged(V, F, base, growth, level, seed):
    """No two old things are alike: bent a little, dirty, and overgrown in patches. Returns the corners and a colour for each."""
    size = float(np.ptp(V, axis=0).max()); n = lambda f, k: Q.noise(V * f + 17.3 * k, seed + k); col = base * (1 + .16 * n(4, 1) + .1 * n(17, 2))[:, None]
    if level > 1 and size > .4: V = V + min(.035, .011 * size) * np.stack([n(1.3 / max(size, 1) ** .5, k) for k in (3, 4, 5)], 1) * (.5 + .5 * min(1, growth * 2))
    g = smooth((n(7, 6) * .6 + n(17, 7) * .4 + 2.1 * growth - 1.05) * 3)[:, None] if growth > .01 else 0
    if growth > .01:
        kind = n(4, 8)[:, None]; fur = rgb("#5b5c42") + (rgb("#3c3d3c") - rgb("#5b5c42")) * smooth((kind - .05) * 2.2) + (rgb("#8b8670") - rgb("#5b5c42")) * smooth((-kind - .25) * 2.2); fur = fur * (1 + .28 * n(28, 9) + .12 * n(9, 11))[:, None]; col = col + (fur - col) * g * .9   # weed and silt, with mussels here and barnacles there
        if level > 1: V = V + Q.normals(V, F) * g * (.004 + .02 * np.clip(.5 + .8 * n(24, 10), 0, 1.2))[:, None] * min(1, size / .5)
    return V, np.clip(col, 0, 1)


def hollows(rec, rows, h, col):
    """The water digs around whatever stands in its way, as deep as the law in sense.py says and no steeper than the ground can hold, and lets the sand fall behind it. Returns the depth of the deepest."""
    sea = S.Sea(rec); a = rad(sea.to if sea.current >= sea.wave else sea.waves_to); c, d = math.cos(a), math.sin(a); dig, most, hold = np.zeros_like(h), 0., math.tan(rad(min(sea.steep, S.L["slide_sand"])))
    for q in rows:
        if q["stand"] == "hang": continue
        A = np.array(q["o"].matrix_world); X = q["V"] @ A[:3, :3].T + A[:3, 3]; low = X[X[:, 2] < X[:, 2].min() + .3 * np.ptp(X[:, 2]) + .1]; floor = float(np.median(sample(h, low[:, 0], low[:, 1]))); low = low if low[:, 2].min() > floor - .5 else X[np.abs(X[:, 2] - floor) < .3 + .1 * np.ptp(X[:, 2])]   # of a pile only what stands at the bed counts
        u, v = low[:, 0] * c + low[:, 1] * d, -low[:, 0] * d + low[:, 1] * c; u0, v0, lu, lv = (u.min() + u.max()) / 2, (v.min() + v.max()) / 2, np.ptp(u) / 2 + .01, np.ptp(v) / 2 + .01; deep = sea.hollow(2 * lv, X[:, 2].max() - floor)
        if deep < .01: continue
        most, reach = max(most, deep), 1.5 * deep / hold; down = .7 * deep - q["buried"] * np.ptp(X[:, 2]); q.get("low", 0) > -.05 and down > 0 and put(q["o"], A[:3, :3], A[:3, 3] - [0, 0, down])   # it goes down into its own hollow
        far = lu + lv + 2 * reach + .3; x0, y0 = u0 * c - v0 * d, u0 * d + v0 * c; w, x, y = win(x0 - far, x0 + far, y0 - far, y0 + far); p, r = (x - x0) * c + (y - y0) * d, -(x - x0) * d + (y - y0) * c; e = np.hypot(p / lu, r / lv); out = np.hypot(p, r) * (1 - 1 / np.maximum(e, 1e-6)); back = smooth(p / lu * .5 + .5) if sea.current >= sea.wave else 0
        pit = -deep * (1 - .35 * back) * (1 - smooth(np.where(out > 0, out / (reach * (1 + .8 * back)), -out / reach))); t = p - lu - 1.5 * reach; tail = .3 * deep * np.exp(-(r / (lv + .5 * reach)) ** 2) * smooth(t / reach) * np.exp(-np.maximum(t - reach, 0) / (1.5 * reach)) * back; g = pit + tail; dig[w] = np.where(np.abs(g) > np.abs(dig[w]), g, dig[w])
    h += dig; col *= (1 + np.clip(dig * 1.2, -.18, .12))[..., None]; return most


def grow(plants, h, seed, hold=None):
    """Every plant by itself: where it stands, how tall, how wide, what kind. Returns the list, and two maps that the sonar hears: height in cm and kind."""
    r = np.random.default_rng(seed + 90); tall, sort, rows = np.zeros(NY * NX, "f4"), np.zeros(NY * NX, "u1"), []; lift, rag = (field(CLUMP[0], .5, seed + 92), field(.25, .3, seed + 93)) if plants else (0, 0)
    def press(j, i, z, k): on = (i >= 0) & (i < NX) & (j >= 0) & (j < NY) & (z > .02); at, z = (j * NX + i)[on], z[on]; o = np.argsort(z); at, z = at[o], z[o]; up = z > tall[at]; tall[at[up]], sort[at[up]] = z[up], k   # the taller plant is the one that is heard
    for kind, s, cov, high in plants:
        wide, per, k = R.WEED[kind][1], R.WEED[kind][2], R.SORT[kind]; n = r.poisson(per * cov.size * RES * RES); y, x = r.uniform(0, cov.shape[0], n), r.uniform(0, cov.shape[1], n); c = cov[y.astype(int), x.astype(int)]; on = r.uniform(size=n) < c * 1.1 * (1 if hold is None or kind == "turf" else (lambda g: g < 2 if kind == "seagrass" else np.minimum(g, 1))(hold[s][y.astype(int), x.astype(int)])); x, y, c = x[on] + (s[1].start or 0), y[on] + (s[0].start or 0), c[on]; H = high * np.clip(np.exp(CLUMP[3] * lift[y.astype(int), x.astype(int)] + r.normal(-.1, CLUMP[4], len(x))), .25, 1.9) * (.75 + .25 * c) if np.ndim(high) == 0 else high[y.astype(int), x.astype(int)] * np.clip(r.normal(1, .12, len(x)), .6, 1.3); w = np.maximum(wide * H * r.uniform(.6, 1.4, len(x)) / 2 + .02 * (wide > 0), .6 * RES) / RES
        rows.append(np.stack([x * RES, y * RES, H, w * RES, np.full(len(x), k)], 1))
        if kind == "string weed": c = 1 + r.poisson(4, len(x)); press(*(np.floor(np.repeat(v, c) + r.normal(size=c.sum()) * .08 / RES).astype(int) for v in (y, x)), np.repeat(H, c) * r.uniform(.6, 1.1, c.sum()), k); continue   # single threads, some five to a bunch, because each bunch holds on to one stone
        for a in range(1, int(np.ceil(w.max(initial=0))) + 1):       # plants of one size at a time, none of them round
            for p in np.array_split(np.flatnonzero(np.ceil(w) == a), 1 + len(x) // 20000):
                j, i = np.floor(y[p]).astype(int)[:, None], np.floor(x[p]).astype(int)[:, None]; dy, dx = (g.ravel()[None] for g in np.mgrid[-a:a + 1, -a:a + 1]); q = 1 - ((i + dx + .5 - x[p][:, None]) / w[p][:, None]) ** 2 - ((j + dy + .5 - y[p][:, None]) / w[p][:, None]) ** 2 + .4 * rag[np.clip(j + dy, 0, NY - 1), np.clip(i + dx, 0, NX - 1)]; q = np.minimum(q, 1); q[:, q.shape[1] // 2] = 1; z = H[p][:, None] * np.where(q > 0, 1 - CROWN[kind] * (1 - q), 0); on = q > 0; press((j + dy)[on], (i + dx)[on], z[on], k)
    P = np.concatenate(rows) if rows else np.zeros((0, 5)); say(len(P), "plants"); return P, np.clip(np.round(tall * 100), 0, 255).astype("u1").reshape(NY, NX), sort.reshape(NY, NX)


def blades(P, h, seed, level):
    """The same plants for the eye."""
    r = np.random.default_rng(seed + 91); V, F, C, k0 = [], [], [], 0; budget = 110000 * PLANTS[level]; names = list(R.WEED); total = sum(R.WEED[k][10] * int((P[:, 4] == R.SORT[k]).sum()) for k in names) * 4; less = min(1, budget / max(total, 1))
    for kind in names:
        p = P[P[:, 4] == R.SORT[kind]]; per, wide, lean, c = max(2, round(R.WEED[kind][10] * less)), R.WEED[kind][11] / max(less, .35) ** .5, R.WEED[kind][12], R.WEED[kind][9]
        if not len(p): continue
        keep = min(1, budget / max(total, 1) * R.WEED[kind][10] / per); p = p[r.uniform(size=len(p)) < keep]; m = len(p) * per; q = np.repeat(p, per, 0); a = r.uniform(0, 2 * np.pi, m); d = .3 * q[:, 3]; x, y = q[:, 0] + d * np.cos(a), q[:, 1] + d * np.sin(a); L = q[:, 2] * r.uniform(.7, 1.1, m); out = np.maximum(q[:, 3] * r.uniform(.5, 1.1, m), lean * L * r.uniform(.3, 1, m) * .5); b = a + np.pi / 2 + r.normal(size=m) * .4; w = np.minimum(wide, .5 * L + .004) / 2 * r.uniform(.7, 1.2, m); wx, wy = w * np.cos(b), w * np.sin(b); z = sample(h, x, y) - .02; k = 3; X = np.zeros((m, 2 * k, 3), "f4")
        for i in range(k): t = i / (k - 1); f = (.55, 1, .3)[i]; X[:, 2 * i] = np.stack([x + out * t * t * np.cos(a) - wx * f, y + out * t * t * np.sin(a) - wy * f, z + L * t * (1 - .12 * t)], 1); X[:, 2 * i + 1] = np.stack([x + out * t * t * np.cos(a) + wx * f, y + out * t * t * np.sin(a) + wy * f, z + L * t * (1 - .12 * t)], 1)
        f = np.array([[2 * i, 2 * i + 1, 2 * i + 3, 2 * i, 2 * i + 3, 2 * i + 2] for i in range(k - 1)]).reshape(-1, 3); V.append(X.reshape(-1, 3)); F.append((f[None] + (np.arange(m) * 2 * k)[:, None, None]).reshape(-1, 3) + k0); C.append(np.repeat(rgb(c) * r.uniform(.6, 1.3, m)[:, None], 2 * k, 0) * np.tile(np.linspace(.5, 1.2, k).repeat(2), m)[:, None]); k0 += m * 2 * k
    return (np.concatenate(V), np.concatenate(F), np.concatenate(C)) if V else None


# ---- into Blender
def group(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
    return c


def material(name, colour=None, rough=.8, db=None, picture=None, bump=None, vertex=False, fog=(.012, .085, .095), grain=False, thin=False):
    """Colour, roughness, and the water between it and the camera. echo_db is what the sonar hears."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear(); new = lambda k, **v: [setattr(q := n.new(k), a, b) for a, b in v.items()] and q or q
    p = n.new("ShaderNodeBsdfPrincipled"); p.inputs["Roughness"].default_value = rough
    if colour is not None: c = [*map(float, linear(np.asarray(colour))), 1]; p.inputs["Base Color"].default_value = c; m.diffuse_color = [*map(float, colour), 1]
    if picture: t = n.new("ShaderNodeTexImage"); t.image = picture; l.new(t.outputs["Color"], p.inputs["Base Color"])
    if vertex: t = n.new("ShaderNodeVertexColor"); t.layer_name = "colour"; l.new(t.outputs["Color"], p.inputs["Base Color"])
    if bump: t, q = n.new("ShaderNodeTexImage"), n.new("ShaderNodeNormalMap"); t.image = bump; l.new(t.outputs["Color"], q.inputs["Color"]); l.new(q.outputs["Normal"], p.inputs["Normal"])
    if db is not None: m["echo_db"] = float(db)
    if thin: p.inputs["Transmission Weight" if "Transmission Weight" in p.inputs else "Transmission"].default_value = .12
    if grain:                                                     # sand, shell bits and pebbles, too small for the map
        g, j, h, q, z, y = (n.new("ShaderNode" + k) for k in ("NewGeometry", "TexNoise", "TexVoronoi", "Bump", "MixRGB", "MapRange")); j.inputs["Scale"].default_value = 60; j.inputs["Detail"].default_value = 9; h.inputs["Scale"].default_value = 26; l.new(g.outputs["Position"], j.inputs["Vector"]); l.new(g.outputs["Position"], h.inputs["Vector"]); x = n.new("ShaderNodeMath"); x.operation = "ADD"; c = n.new("ShaderNodeMath"); c.operation = "MULTIPLY"; c.inputs[1].default_value = -.9; l.new(h.outputs["Distance"], c.inputs[0]); l.new(j.outputs[0], x.inputs[0]); l.new(c.outputs[0], x.inputs[1]); q.inputs["Strength"].default_value = .75; q.inputs["Distance"].default_value = .012; l.new(x.outputs[0], q.inputs["Height"]); l.new(q.outputs["Normal"], p.inputs["Normal"])
        y.inputs["From Min"].default_value = -.2; y.inputs["From Max"].default_value = .75; y.inputs["To Min"].default_value = .55; y.inputs["To Max"].default_value = 1.35; l.new(x.outputs[0], y.inputs["Value"]); z.blend_type = "MULTIPLY"; z.inputs[0].default_value = 1; l.new(t.outputs["Color"], z.inputs[1]); l.new(y.outputs[0], z.inputs[2]); l.new(z.outputs[0], p.inputs["Base Color"])
    if colour is not None and not picture: # rust, dirt and growth in patches
        t, q, x = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMapRange"), n.new("ShaderNodeHueSaturation"); t.inputs["Scale"].default_value = 9; t.inputs["Detail"].default_value = 6; q.inputs["To Min"].default_value = .45; q.inputs["To Max"].default_value = 1.5; l.new(t.outputs[0], q.inputs["Value"]); l.new(q.outputs[0], x.inputs["Value"]); x.inputs["Color"].default_value = c; l.new(x.outputs["Color"], p.inputs["Base Color"]); b = n.new("ShaderNodeBump"); b.inputs["Strength"].default_value = .35; b.inputs["Distance"].default_value = .01; l.new(t.outputs[0], b.inputs["Height"]); l.new(b.outputs["Normal"], p.inputs["Normal"])
    d, k, e, x, o = n.new("ShaderNodeCameraData"), n.new("ShaderNodeMath"), n.new("ShaderNodeEmission"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeOutputMaterial"); k2 = n.new("ShaderNodeMath"); k2.operation = "MULTIPLY"; k2.inputs[1].default_value = -.055; k.operation = "EXPONENT"; s = n.new("ShaderNodeMath"); s.operation = "SUBTRACT"; s.inputs[0].default_value = 1; lp, w = n.new("ShaderNodeLightPath"), n.new("ShaderNodeMath"); w.operation = "MULTIPLY"
    e.inputs["Color"].default_value = [*fog, 1]; l.new(d.outputs["View Distance"], k2.inputs[0]); l.new(k2.outputs[0], k.inputs[0]); l.new(k.outputs[0], s.inputs[1]); l.new(s.outputs[0], w.inputs[0]); l.new(lp.outputs["Is Camera Ray"], w.inputs[1]); l.new(w.outputs[0], x.inputs[0]); l.new(p.outputs[0], x.inputs[1]); l.new(e.outputs[0], x.inputs[2]); l.new(x.outputs[0], o.inputs["Surface"]); return m


def mesh(name, V, F, where, mats=(), which=None, colours=None, soft=40):
    m = bpy.data.meshes.new(name)
    if isinstance(F, np.ndarray): m.vertices.add(len(V)); m.vertices.foreach_set("co", np.asarray(V, "f4").ravel()); k = F.shape[1]; m.loops.add(F.size); m.loops.foreach_set("vertex_index", F.astype("i4").ravel()); m.polygons.add(len(F)); m.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype="i4")); m.update(calc_edges=True)
    else: m.from_pydata([tuple(map(float, v)) for v in V], [], F); m.update()
    for q in mats: m.materials.append(q)
    if which is not None: m.polygons.foreach_set("material_index", np.asarray(which, "i4"))
    if colours is not None: a = m.color_attributes.new("colour", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[linear(np.clip(colours, 0, 1)), np.ones(len(colours))].astype("f4").ravel())
    if soft:
        m.polygons.foreach_set("use_smooth", np.ones(len(m.polygons), bool))
        if hasattr(m, "set_sharp_from_angle"): m.set_sharp_from_angle(angle=rad(soft))
        elif hasattr(m, "use_auto_smooth"): m.use_auto_smooth = True; m.auto_smooth_angle = rad(soft)
    o = bpy.data.objects.new(name, m); where.objects.link(o); return o


def picture(name, a, folder, data=False):
    """An array of numbers from 0 to 1, south at the bottom, as a picture file and inside Blender."""
    h, w = a.shape[:2]; i = bpy.data.images.new(name, w, h, alpha=False, is_data=data); i.pixels.foreach_set(np.concatenate([np.clip(a, 0, 1), np.ones((h, w, 1), "f4")], 2).astype("f4").ravel()); i.file_format = "JPEG"; i.filepath_raw = os.path.join(folder, name + ".jpg")
    try: i.save(quality=92)
    except TypeError: i.save()
    i.pack(); return i


def skin(n): return material(n, vertex=True, rough=.8, db=R.STUFF[n][0])


def things(rec, h, col, seed):
    """Every thing is built from its parts, then dropped, placed or hung."""
    where, fall, depth, r, level = group("Things"), [], rec["water_depth_m"], np.random.default_rng(seed + 200), rec["detail"]; own = {q["name"]: (q["stuff"], q["parts"]) for q in rec["designs"]}; shape, coarse_ = {}, {}; rows = [dict(q) for q in rec["things"]]
    for q in rec["heaps"]:
        for k in range(q["count"]): a, d = r.uniform(0, 2 * np.pi), q["radius"] * r.uniform() ** .5; rows.append(dict(look=q["look"], stand="settle", x=min(W - 1, max(1, q["x"] + d * math.cos(a))), y=min(H - 1, max(1, q["y"] + d * math.sin(a))), heading_deg=r.uniform(0, 360), pitch_deg=r.normal() * 30, roll_deg=r.normal() * 30, scale=r.uniform(q["smallest"], q["largest"]), buried=q["buried"], growth=min(1, max(0, q["growth"] + r.normal() * .1)), lift=k))
    for k, q in enumerate(rows):
        if q["look"] not in shape:
            stuff, parts = own.get(q["look"]) or R.LIBRARY[q["look"]]; made = [Q.part(p, seed + 31 * len(shape) + j) for j, p in enumerate(parts)]; names = [p["stuff"] or stuff for p in parts]; use = sorted(set(names)); V, F = Q.join(*made); vol = np.array([abs(Q.volume(*m)) for m in made]) + 1e-9; mid = sum(v * m[0].mean(0) for v, m in zip(vol, made)) / vol.sum()
            shape[q["look"]] = V - mid, F, [skin(n) for n in use], [use.index(n) for n, m in zip(names, made) for _ in m[1]], mid, V[:, 2].min(), use   # turned about the middle of its mass, as a falling body turns
            coarse_[q["look"]] = V - mid, F; U, T, tag = V - mid, Q.triangles(F), np.repeat(shape[q["look"]][3], [len(p) - 2 for p in F]); U, T, tag = Q.fine(U, T, min(CUT[level], max(.04, float(np.ptp(U, axis=0).max()) / 6)), tag); shape[q["look"]] = (U, T, shape[q["look"]][2], tag, *shape[q["look"]][4:]); owner = np.zeros(len(U), int); owner[T.ravel()] = np.repeat(tag, 3); shape[q["look"]] += (np.array([rgb(R.STUFF[n][1]) for n in use])[owner],)
        V, F, mats, which, mid, low, use, base = shape[q["look"]]; V, tint = aged(V * q["scale"], F, base, q["growth"], level, seed + 7 * k); M = Q.turn(q["roll_deg"], -q["pitch_deg"], q["heading_deg"]); o = mesh(q["look"], V, F, where, mats, which, tint); X = V @ M.T; tall = np.ptp(X[:, 2]); foot = X[X[:, 2] < X[:, 2].min() + .15 * tall]; floor = float(sample(h, q["x"] + foot[:, 0], q["y"] + foot[:, 1]).mean())
        z = floor - X[:, 2].min() - q["buried"] * tall if low > -.05 or q["stand"] != "as placed" else float(sample(h, q["x"], q["y"])) + (M @ mid)[2] * q["scale"] - q["buried"] * tall
        if q["stand"] == "hang":
            z = floor + q["height_m"] - X[:, 2].min(); top = X[np.argmax(X[:, 2])] + [q["x"], q["y"], z]
            if top[2] < depth - .1: v, f = Q.tube(.018, [top, [top[0], top[1], depth]]); mesh(q["look"] + " rope", v, f, where, [skin("rope")], colours=np.tile(rgb(R.STUFF["rope"][1]), (len(v), 1)))
        put(o, M, (q["x"], q["y"], z)); o["growth"] = float(q["growth"]); q.update(o=o, V=V, low=low)
        if q["stand"] == "settle": fall.append(q)
    if rows: rows[0]["o"]["main"] = 1   # Claude names the main thing first: the camera looks at it
    if fall: settle(fall, [(q["o"], coarse_[q["look"]][0] * q["scale"], coarse_[q["look"]][1]) for q in rows if q["stand"] == "as placed"], h, seed)
    deepest = hollows(rec, rows, h, col)
    for k, q in enumerate(rec["lines"]): line(q, h, where, level, seed + 900 + k)
    say(len(rows), "things and", len(rec["lines"]), "lines"); return deepest


def gloss(name, bare, lo, hi):
    """How smooth a material is for the sonar, and how far behind its wall the next one lies: [share of the pressure sent back, slope, metres]"""
    m, s, thin = R.SKIN.get(name, (0, 0, 0)); wide = float(np.min(np.subtract(hi, lo))); return dict(mirror=round(m * max(0, 1 - bare) ** 2, 3), wave=s, hollow=round(wide, 3) if thin and wide < .8 else 0.) if m else {}


def put(o, M, at):
    from mathutils import Matrix
    A = Matrix.Identity(4)
    for i in range(3):
        for j in range(3): A[i][j] = float(M[i][j])
        A[i][3] = float(at[i])
    o.matrix_world = A


def line(q, h, where, level, seed):
    """A cable or a pipe: it rests on the high spots, and spans the hollows as far as its stiffness allows."""
    p = np.array(q["points"], float); d = q["diameter_m"]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; n = max(3, int(s[-1] / .2)); t = np.linspace(0, s[-1], n)
    for _ in range(3): x, y = np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])
    k = np.ones(9) / 9; bend = lambda v: np.r_[v[:4], np.convolve(v, k, "valid"), v[-4:]] if n > 12 else v; x, y = bend(bend(x)), bend(bend(y)); g = np.max([sample(h, x + a, y + b) for a in (-d / 2, 0, d / 2) for b in (-d / 2, 0, d / 2)], axis=0) + d / 2; z = g.copy(); sag = .0012 if d > .25 else .004
    for _ in range(400): z[1:-1] = np.maximum(g[1:-1], (z[:-2] + z[2:]) / 2 - sag)
    V, F = Q.tube(d, np.stack([x, y, z - q["buried"] * d], 1)); F = Q.triangles(F); V, tint = aged(V, F, rgb(R.STUFF[q["stuff"]][1]), q["growth"], 1, seed); m = V.mean(0); o = mesh(q["name"], V - m, F, where, [skin(q["stuff"])], colours=tint); o.location = [*map(float, m)]; o["line"] = 1; o["growth"] = float(q["growth"])


def outline(V):
    """The corners that stick out most, in 160 directions."""
    k = np.arange(160) + .5; p, t = np.arccos(1 - k / 80), np.pi * (1 + 5 ** .5) * k; d = np.stack([np.sin(p) * np.cos(t), np.sin(p) * np.sin(t), np.cos(p)]); return V[np.unique(np.argmax(V @ d, axis=0))]


def settle(fall, fixed, h, seed):
    """Blender's own physics: the loose things sink through the water, tumble, hit the ground, the wrecks and each other, and come to rest."""
    s = bpy.context.scene; s.gravity = (0, 0, -3); bpy.ops.rigidbody.world_add(); w = s.rigidbody_world; w.collection = c = group("falling"); n = 300; w.point_cache.frame_start, w.point_cache.frame_end = 1, n; s.frame_start, s.frame_end = 1, n; w.substeps_per_frame, w.solver_iterations = 4, 10; r = np.random.default_rng(seed + 300); st = 8; g = h[::st, ::st]; ny, nx = g.shape; gx, gy = np.meshgrid(XS[::st], YS[::st]); i = np.arange(nx * ny).reshape(ny, nx); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4); floor = mesh("ground", np.stack([gx, gy, g], 2).reshape(-1, 3), f, c, soft=0)

    def body(o, kind, shape):
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]): bpy.ops.rigidbody.object_add(type=kind)
        y = o.rigid_body; y.collision_shape = shape; y.friction = .85; y.restitution = 0; y.use_margin = True; y.collision_margin = .004; y.mass = 10; y.linear_damping = .25; y.angular_damping = .4
    body(floor, "PASSIVE", "MESH")
    still = [mesh("still", V, F, c, soft=0) for _, V, F in fixed]
    for (o, _, _), b in zip(fixed, still): b.matrix_world = o.matrix_world; body(b, "PASSIVE", "MESH")
    for q in fall: q["body"] = mesh("body", outline(q["V"]), [], c, soft=0)
    for q in fall: M = np.array(q["o"].matrix_world)[:3, :3] @ Q.turn(*(r.normal(size=3) * [7, 7, 0])); size = float(np.linalg.norm(q["V"], axis=1).max()); put(q["body"], M, (q["x"], q["y"], float(sample(h, q["x"] + np.linspace(-size, size, 9)[:, None], q["y"] + np.linspace(-size, size, 9)[None]).max()) - (q["V"] @ M.T)[:, 2].min() + .12 + .75 * size * q.get("lift", 0))); body(q["body"], "ACTIVE", "CONVEX_HULL")
    for t in range(1, n + 1): s.frame_set(t)
    dg = bpy.context.evaluated_depsgraph_get(); rest = [np.array(q["body"].evaluated_get(dg).matrix_world) for q in fall]; bpy.ops.rigidbody.world_remove(); s.frame_set(1); bpy.data.objects.remove(floor); [bpy.data.objects.remove(o) for o in still + [q.pop("body") for q in fall]]
    for q, A in zip(fall, rest):
        M, V, x, y, z = A[:3, :3], q["V"], A[0, 3], A[1, 3], A[2, 3]
        if not (0 < x < W and 0 < y < H and abs(z) < 9): M, x, y, z = np.array(q["o"].matrix_world)[:3, :3], q["x"], q["y"], 1e3   # it rolled out of the area: back to where it was dropped
        X = V @ M.T; near = X[:, 2] < X[:, 2].min() + .2 * np.ptp(X[:, 2]); gap = np.sort(sample(h, x + X[near, 0], y + X[near, 1]) - X[near, 2])[int(.93 * (near.sum() - 1))]; z = float(gap) if abs(gap - z) < .1 or z > 9 else z; put(q["o"], M, (x, y, z - q["buried"] * np.ptp(X[:, 2])))   # onto the fine map, a few corners pressed in, unless it lies on something else
    for o in list(c.objects): c.objects.unlink(o)
    bpy.data.collections.remove(c)


def slide(h, hold):
    """Loose ground cannot stand steeper than it holds: what is too steep slides down until it rests."""
    k = 3; n, m = NY // k, NX // k; c = h[:n * k, :m * k].reshape(n, k, m, k).mean((1, 3)); c0 = c.copy(); most = .68 * math.tan(rad(hold)) * k * RES; over = lambda d: d - np.clip(d, -most, most)
    for _ in range(500):
        a, b = over(np.diff(c, axis=0)), over(np.diff(c, axis=1)); c[1:] -= .24 * a; c[:-1] += .24 * a; c[:, 1:] -= .24 * b; c[:, :-1] += .24 * b
        if max(np.abs(a).max(), np.abs(b).max()) < .002: break
    d = c - c0; at = lambda N, n: (lambda v: (v.astype(int), (v - v.astype(int)).astype("f4")))(np.clip((np.arange(N) + .5) / k - .5, 0, n - 1.001)); (j, y), (i, x) = at(NY, n), at(NX, m); y = y[:, None]; return h + (d[j][:, i] * (1 - x) + d[j][:, i + 1] * x) * (1 - y) + (d[j + 1][:, i] * (1 - x) + d[j + 1][:, i + 1] * x) * y


def steepest(h):
    """How steep the steepest thousandth of the ground is, in degrees, over 7.5 cm."""
    a, k = h[:-3:3, :-3:3], 3 * RES; return math.degrees(math.atan(float(np.quantile(np.hypot(h[:-3:3, 3::3] - a, h[3::3, :-3:3] - a), .999)) / k))


def coarse(h): return h[:NY // STEP * STEP, :NX // STEP * STEP].reshape(NY // STEP, STEP, NX // STEP, STEP).mean((1, 3))


def scene(rec, h, col, rocks, grass, folder, seed):
    c = coarse(h); ny, nx = c.shape; gx, gy = np.meshgrid((np.arange(nx) + .5) * STEP * RES, (np.arange(ny) + .5) * STEP * RES); i = np.arange(nx * ny).reshape(ny, nx); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4)
    near = h.copy(); [near.__setitem__(np.s_[:], (near + np.roll(near, k, a) + np.roll(near, -k, a)) / 3) for k in (1, 3, 9) for a in (0, 1)]; col = np.clip(col * (1 + np.clip((h - near) * 5, -.4, .3))[..., None], 0, 1)   # hollows are darker
    dx, dy = np.gradient(h, RES, axis=1), np.gradient(h, RES, axis=0); n = np.stack([-dx, -dy, np.ones_like(h)], 2); n /= np.linalg.norm(n, axis=2, keepdims=True); A, B = picture("colour", col, folder), picture("normal", n * .5 + .5, folder, True)
    o = mesh("Seabed", np.stack([gx, gy, c], 2).reshape(-1, 3), f, group("Seabed"), [material("seabed", picture=A, rough=.95)]); u = o.data.uv_layers.new(name="map"); uv = np.stack([gx / W, gy / H], 2).reshape(-1, 2)[f.ravel()]; u.data.foreach_set("uv", uv.astype("f4").ravel()); o["sonar"] = 0
    for name, q in (("Rocks", rocks[0]), ("Small rocks", rocks[1]), ("Plants", grass)):
        if q: mesh(name, q[0], q[1], group("Rocks and plants"), [material(name.lower(), vertex=True, rough=.9)], colours=q[2], soft=0 if name == "Plants" else 35)["sonar"] = 0
    return A, B


def lookout(rec, h, T, tall):
    """Where a diver would stop: bare stones and weed together in the picture, some ground, the lost things among them, nothing right in front of the mask. For seabeds with rocks. Returns eye, heading and what to look at."""
    r = np.random.default_rng(7); n = round(1.6 / RES); a = h[:NY // n * n, :NX // n * n].reshape(NY // n, n, NX // n, n).mean((1, 3)); bump = h - np.repeat(np.repeat(a, n, 0), n, 1)[np.clip(np.arange(NY), 0, NY // n * n - 1)][:, np.clip(np.arange(NX), 0, NX // n * n - 1)]; best = (-99,); d = np.linspace(.5, 8, 61)[:, None]; f = np.linspace(-.55, .55, 21)
    at = [(o.matrix_world.translation.x, o.matrix_world.translation.y) for o in T]; R_ = [(q["x"], q["y"], q["radius"]) for q in rec["rocks"]]
    for _ in range(2500):
        q = R_[r.integers(len(R_))]; x, y, c = np.clip(q[0] + r.normal() * q[2] * .5, 8.2, W - 8.2), np.clip(q[1] + r.normal() * q[2] * .5, 8.2, H - 8.2), r.uniform(0, 2 * np.pi); X, Y = x + d * np.cos(c + f), y + d * np.sin(c + f); g, weed = sample(h, X, Y), sample(tall, X, Y) * .01; z = float(sample(h, x, y)) + 1.45
        up = np.maximum.accumulate(np.clip(np.arctan2(g + weed - z, d), -.6, .1), 0); seen = np.diff(up, axis=0, prepend=-.6) / (1 + (d / 5) ** 2) / len(f); stone = (sample(bump, X, Y) > .1) & (weed < .08)   # how much of the picture each piece of ground fills
        s = 4 * min((seen * stone).sum() / .2, 1) + 2 * min((seen * (weed > .12)).sum() / .13, 1) + .7 * min((seen * ~stone * (weed < .08)).sum() / .05, 1) - 5 * (up[d[:, 0] < 2.4] > -.42).mean() + .4 * np.clip(g[-1].mean() - g[0].mean(), -1, 1.5)
        for u, v in at: e = math.hypot(u - x, v - y); s += .5 * (2.5 < e < 6.5 and abs((math.atan2(v - y, u - x) - c + np.pi) % (2 * np.pi) - np.pi) < .35)
        if s > best[0]: best = (s, x, y, z, c)
    s, x, y, z, c = best; k = 4.6; return (x, y, z), c, (x + k * math.cos(c), y + k * math.sin(c), float(sample(h, x + k * math.cos(c), y + k * math.sin(c))) + .25)


def camera(rec, h, tall):
    """Looks at the largest thing, from where most of the others, and of the cables, are behind it; at the stones or the weed where there is much of it."""
    bpy.context.view_layer.update(); s = bpy.context.scene; T = [o for o in group("Things").objects if not o.name.endswith("rope") and not o.get("line")]; big = next((o for o in T if o.get("main")), None) or max(T, key=lambda o: min(o.dimensions.x, 9) * min(o.dimensions.y, 9) if max(o.dimensions) < 20 else 0, default=None); at = np.array(big.matrix_world.translation) if big else np.array([*rec.get("measured", {}).get("look", (W / 2, H / 2)), 0]); size = min(max(big.dimensions), 14) if big else 6; best = None; P = np.array([(*o.matrix_world.translation,) for o in T] + [(x, y, 0) for q in rec["lines"] for x, y in q["points"]]).reshape(-1, 3)
    for a in np.arange(0, 2 * np.pi, .3):
        d = 2.8 + 1.05 * size; e = at[:2] - d * np.array([math.cos(a), math.sin(a)])
        if not (3 < e[0] < W - 3 and 3 < e[1] < H - 3): continue
        v = P[:, :2] - e; dist = np.hypot(*v.T); off = np.abs((np.arctan2(v[:, 1], v[:, 0]) - a + np.pi) % (2 * np.pi) - np.pi); score = (np.where((off < .5) & (dist > d) & (dist < 22), 1, 0) - np.where((off < .35) & (dist < .7 * d), 2, 0)).sum() + .8 * abs(math.sin(a - big.rotation_euler.z if big else a)); t = np.linspace(.12, .95, 24); score -= 6 * (sample(h, e[0] + t * d * math.cos(a), e[1] + t * d * math.sin(a)) > (1 - t) * (max(at[2], 0) + 1.1 + .3 * size) + t * (at[2] + .1 * size)).any(); best = max(best or (-9,), (score, a, d))
    a, d = best[1:] if best else (0, 8); from mathutils import Vector; stony = max(map(S.share, rec["rocks"]), default=0); wild = rec["rocks"] and (size < 3 and ((tall > 15).mean() > .08 or stony > .05) or size < 8 and stony > .25) and lookout(rec, h, T, tall)
    if wild: a = wild[1]
    e = Vector(wild[0]) if wild else Vector((at[0] - d * math.cos(a), at[1] - d * math.sin(a), max(at[2], 0) + 1.1 + .3 * size)); c = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); s.collection.objects.link(c); c.data.lens = 28; c.location = e; c.rotation_euler = (Vector(wild[2] if wild else (at[0], at[1], at[2] + .05 * size)) - e).to_track_quat("-Z", "Y").to_euler(); s.camera = c
    l = bpy.data.objects.new("Daylight", bpy.data.lights.new("Daylight", "SUN")); l.data.energy = 4.6; l.data.angle = .12; l.data.color = (.72, .95, 1); l.rotation_euler = (rad(38), rad(8), a - .9); s.collection.objects.link(l); w = bpy.data.worlds.new("Water"); s.world = w; w.use_nodes = True; b = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); b.inputs[0].default_value = (.03, .16, .18, 1); b.inputs[1].default_value = 1.1
    if not any(q.type == "OUTPUT_WORLD" for q in w.node_tree.nodes): w.node_tree.links.new(b.outputs[0], w.node_tree.nodes.new("ShaderNodeOutputWorld").inputs[0])


def photo(path, size=(1280, 720), samples=24):
    s = bpy.context.scene; r = s.render
    if "CYCLES" not in {e.identifier for e in r.bl_rna.properties["engine"].enum_items}: bpy.ops.preferences.addon_enable(module="cycles")
    r.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.max_bounces = 3; s.cycles.use_adaptive_sampling = True
    try: s.cycles.use_denoising = True; s.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception: s.cycles.use_denoising = False
    r.resolution_x, r.resolution_y = size; r.resolution_percentage = 100; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 92; r.filepath = path; s.view_settings.view_transform = "Standard"; s.view_settings.exposure = .45; bpy.ops.render.render(write_still=True)


def view():
    """Where the camera stands and which way it looks: x, y, z, heading, for the first view in the app."""
    c = bpy.context.scene.camera
    if not c: return [W / 2, H / 2 - 12, 4, math.pi / 2]
    m = c.matrix_world; return [*map(float, m.translation), math.atan2(-m[1][2], -m[0][2])]


def m_corner(l, m): c = np.empty(len(m.loops), "i4"); m.loops.foreach_get("vertex_index", c); return c[l]


def export(folder, rec, h, mu, tall, sort, seed, sense=None):
    """What the sonar and the app read: the maps, and every thing in the scene as it stands now."""
    dg = bpy.context.evaluated_depsgraph_get(); V, C, F, L, N, nv, nt = [], [], [], [], [], 0, 0
    for o in bpy.context.scene.objects:
        if o.type not in ("MESH", "CURVE", "FONT", "SURFACE", "META") or o.name in ("Seabed", "Small rocks") or o.hide_render: continue
        e = o.evaluated_get(dg); m = e.to_mesh(); m.calc_loop_triangles(); n = len(m.loop_triangles)
        if not n: continue
        t, k, v = np.empty(3 * n, "i4"), np.empty(n, "i4"), np.empty(3 * len(m.vertices), "f4"); m.loop_triangles.foreach_get("vertices", t); m.loop_triangles.foreach_get("material_index", k); m.vertices.foreach_get("co", v); A = np.array(o.matrix_world); v = v.reshape(-1, 3) @ A[:3, :3].T + A[:3, 3]; t = t.reshape(-1, 3)
        q, l = np.empty(3 * len(m.loops), "f4"), np.empty(3 * n, "i4"); m.loop_triangles.foreach_get("loops", l)
        if hasattr(m, "corner_normals"): m.corner_normals.foreach_get("vector", q)
        else: m.calc_normals_split(); m.loops.foreach_get("normal", q)
        q = q.reshape(-1, 3)[l] @ np.linalg.inv(A[:3, :3]); q /= np.maximum(np.linalg.norm(q, axis=1), 1e-9)[:, None]; q = np.round(q * 7).astype("i8"); code = t.ravel().astype("i8") * 4096 + (q[:, 0] + 8) * 256 + (q[:, 1] + 8) * 16 + q[:, 2] + 8; _, first, t = np.unique(code, return_index=True, return_inverse=True); from_ = m_corner(l, m)[first]; slope = q[first] / 7.; v, t = v[from_], t.reshape(-1, 3).astype("i4")   # a corner on a sharp edge counts once for each side
        if np.linalg.det(A[:3, :3]) < 0: t = t[:, ::-1]
        att = m.color_attributes.get("colour") if hasattr(m, "color_attributes") else None; tint = None
        if att and att.domain == "POINT": tint = np.empty(4 * len(m.vertices), "f4"); att.data.foreach_get("color", tint); tint = tint.reshape(-1, 4)[from_, :3]; tint = np.where(tint <= .0031308, tint * 12.92, 1.055 * np.maximum(tint, 1e-6) ** (1 / 2.4) - .055)
        ms = list(m.materials) or [None]; heard = bool(o.get("sonar", 1))
        for j in sorted(set(k.tolist())):
            f = t[k == j]; use, f = np.unique(f, return_inverse=True); f = f.reshape(-1, 3); p = v[use]; q = ms[min(j, len(ms) - 1)]; c = tint[use] if tint is not None else np.tile(list(q.diffuse_color)[:3] if q else (.5, .52, .55), (len(use), 1)); lo, hi = p.min(0), p.max(0); area = np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1).sum() / 2
            L.append(dict(name=o.name, stuff=q.name if q else "", heard=heard, db=float(q.get("echo_db", -12)) if q else -12., grain=float(np.clip(math.sqrt(area / 60000), .0125, .05)), x=float(o.matrix_world.translation.x), y=float(o.matrix_world.translation.y), z=float(o.matrix_world.translation.z), lo=[*map(float, lo)], hi=[*map(float, hi)], v0=nv, nv=len(p), t0=nt, nt=len(f), **gloss(q.name if q else "", float(o.get("growth", .3)), lo, hi))); V.append(p.astype("<f4")); C.append(np.c_[np.clip(c, 0, 1) * 255, np.full(len(c), 255)].astype("u1")); F.append(f.astype("<i4")); N.append(np.c_[np.clip(np.round(slope[use] / np.maximum(np.linalg.norm(slope[use], axis=1), 1e-9)[:, None] * 127), -127, 127), np.zeros(len(p))].astype("i1")); nv += len(p); nt += len(f)
        e.to_mesh_clear()
    h.astype("<f4"); np.round(h * 1000).astype("<i2").tofile(os.path.join(folder, "height.i16")); np.clip(np.round((mu + 50) * 4), 0, 255).astype("u1").tofile(os.path.join(folder, "echo.u8")); np.stack([tall, sort]).astype("u1").tofile(os.path.join(folder, "plants.u8")); open(os.path.join(folder, "things.bin"), "wb").write(b"".join(q.tobytes() for q in V) + b"".join(q.tobytes() for q in C) + b"".join(q.tobytes() for q in N) + b"".join(q.tobytes() for q in F))
    json.dump(dict(name=rec["name"], story=rec["story"], nx=NX, ny=NY, res=RES, step=STEP, depth=rec["water_depth_m"], murky=rec["murky"], view=view(), stones_db=rec["bed"]["stones_db"], faces=R.FACES[rec["bed"]["kind"]], weed=[float(q) for k, v in R.WEED.items() if (sort == R.SORT[k]).any() for q in (R.SORT[k], *v[3:9])], gas=[v[13] * (rec["place"]["waves_m"] < 1) for k, v in R.WEED.items() if (sort == R.SORT[k]).any()], sense=sense and sense(L), seed=seed, corners=nv, triangles=nt, things=L), open(os.path.join(folder, "world.json"), "w")); return L


def main(args):
    again = "--from-blend" in args; quick = "--quick" in args
    if "--open" in args: k = args.index("--open"); bpy.ops.wm.open_mainfile(filepath=args[k + 1]); del args[k:k + 2]
    args = [a for a in args if not a.startswith("--")]; folder = os.path.abspath(args[-1]); os.makedirs(folder, exist_ok=True)
    if again:   # the seabed as it now is in Blender: what was pushed up or down is added to the fine map
        rec = R.check(json.load(open(os.path.join(folder, "recipe.json"))))[0]; w = json.load(open(os.path.join(folder, "world.json"))); h = np.fromfile(os.path.join(folder, "height.i16"), "<i2").reshape(NY, NX).astype("f4") / 1000; mu = np.fromfile(os.path.join(folder, "echo.u8"), "u1").reshape(NY, NX) / 4. - 50; o = bpy.data.objects["Seabed"].evaluated_get(bpy.context.evaluated_depsgraph_get()); m = o.to_mesh(); c = coarse(h)
        if len(m.vertices) == c.size: z = np.empty(3 * c.size, "f4"); m.vertices.foreach_get("co", z); d = z[2::3].reshape(c.shape) - c; d[np.abs(d) < .002] = 0; h += np.repeat(np.repeat(d, STEP, 0), STEP, 1).astype("f4") if d.any() else 0
        tall, sort = np.fromfile(os.path.join(folder, "plants.u8"), "u1").reshape(2, NY, NX) if os.path.exists(os.path.join(folder, "plants.u8")) else np.zeros((2, NY, NX), "u1"); export(folder, S.follow(rec), h, mu, tall, sort, w["seed"], lambda L: w.get("sense") and {**w["sense"], "because": [q for q in w["sense"]["because"] if "by hand" not in q] + ["It was changed by hand in Blender after this test."]}); say("Seabed written again from Blender"); return
    rec = json.load(open(args[0])); words = rec.get("words", ""); rec, said = R.check(rec.get("recipe", rec)); [say("Adjusted", s) for s in said]; q = rec.get("measured"); q and (shutil.copy(os.path.join(os.path.dirname(os.path.abspath(args[0])), q["maps"]), os.path.join(folder, "maps.npz")), q.update(maps="maps.npz"), q.get("built") and (shutil.copy(os.path.join(os.path.dirname(os.path.abspath(args[0])), q["built"]), os.path.join(folder, "built.npz")), q.update(built="built.npz"))); json.dump(rec, open(os.path.join(folder, "recipe.json"), "w"), indent=1); q and q.update(at=folder); rec = S.follow(copy.deepcopy(rec)); seed = zlib.crc32(json.dumps(rec, sort_keys=True).encode()) % 1000000
    bpy.ops.wm.read_factory_settings(use_empty=True); say(f"Shaping the ground (detail {rec['detail']} of 4)"); h, mu, col, plants, steep, *found = V.ground(sys.modules[__name__], rec, seed) if rec.get("measured") else ground(rec, seed); level = rec["detail"]; rocks, hold, lift = stones(rec, h, mu, col, seed, *found) if rec["rocks"] or found else ([None, None], None, 0); pebbles(W * H * PEBBLES[level] * min(1.6, rec["bed"]["stones_db"] / 2.5), h, mu, col, seed); P, tall, sort = grow(plants, h, seed, hold); grass = blades(P, h, seed, level); say("Building and dropping the things"); before = h.copy(); deepest = things(rec, h, col, seed); rec.get("measured") and V.built(sys.modules[__name__], rec, seed); steep = max(steep, steepest(h - before)); say("Colouring"); A, _ = scene(rec, h, col, rocks, grass, folder, seed); camera(rec, h, tall); bpy.context.view_layer.update(); sense = lambda L: S.report(rec, words, S.finished(rec, steep), S.places(L, lambda x, y: float(sample(h, x, y))) + [f"The deepest hollow is {100 * deepest:.0f} cm, the steepest slope {steep:.0f} degrees."]); export(folder, rec, h, mu, tall, sort, seed, sense)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "seabed.blend"), compress=True)
    if not quick: say("Taking a picture"); import photo as eye; path = os.path.join(folder, "preview.jpg"); eye.close(rec, h, h - lift, P, A, seed, sys.modules[__name__]); photo(path, samples=SAMPLES[level]); eye.develop(path, seed)
    say(f"Seabed ready in {time.time() - T0:.0f} s: {rec['name']}")


if __name__ == "__main__": main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
