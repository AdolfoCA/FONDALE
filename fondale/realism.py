"""Does a simulated ping look like a real one? The test, on a recording of your own:

    python tests/realism.py BAG                    a ROS 2 bag, or a folder of .npy pings (beams x ranges) with --khz --fov --r0 --r1
    python tests/realism.py BAG --judge BAG2       two real days: the first one tunes, the second one judges

1. Pings are taken from the whole recording: the first half to tune, the second half to judge.
2. A natural seabed (weed, stones, roughness, echo patches, things in the water) is tuned until simulated pings have the statistics of the first half, as a whole and piece by piece.
   The instrument keeps the beam, the pulse and the frequency span that were measured on real cells: it is the same on every seabed.
3. Five judges compare new simulated pings with the second half: statistics, pieces of the picture, sonar algorithms, a machine, and you (blind.html).
   Every distance is read against the first half compared with the second: that is how much the sea itself changes.

Writes results/realism/: report.md, real_and_simulated.png, blind.html, numbers.json"""
import argparse, base64, json, os, time, multiprocessing as mp, warnings
import numpy as np, cv2
from . import engine as E, bag as B, looks as K

# the instrument, by frequency, as measured on real pings: beam (deg) and pulse (m), share by which the frequency falls across one array, receiver noise, gain of the driver in dB per metre and its scale, how evenly the height
# of an array works and how far its beam follows the wave, noise ray at the inner edge of each array (degrees of an array, dB, width) and share of the other noise that has the grain of the beam, the counts at which the receiver is full (0: never), and how much louder it is where two arrays meet (dB)
KIT = {2250: dict(hbw=.75, pulse=.019, band=.66, snr=11.5, floor=.15, gain=2.1, k=22000., even=.55, follow=.5, seam=(21.2, 18.2, 3.4), coarse=1., absorb=(1.2, 2.1), full=0., rise=0.), 900: dict(hbw=1.0, pulse=.06, band=.8, snr=44., floor=.2, gain=.4, k=100000., even=.55, follow=.3, seam=(21.6, 2.5, 1.5), coarse=0., absorb=(.2, .35), full=250., rise=4.2)}
#           from, to, 1: in equal ratios
BED = dict(alt=(.80, 1.3, 1), k=(.4, 2.5, 1), pitch=(-3, 3, 0), mu=(-38, -6, 0), natural=(.03, .2, 1), down=(-.12, .3, 0), side=(-.2, .2, 0), patch=(.3, 9, 0), pmin=(.35, 2.5, 1), pbeta=(1.5, 3.5, 0), stones=(.2, 4, 0), stones_n=(.3, 12, 1),    # ground
    cover=(0, .8, 0), tall=(.1, 1.2, 0), plants=(2, 40, 1), slim=(.12, .5, 1), sv=(-40, -8, 0), spread=(3, 9, 0), ext=(.1, 2.5, 1), per=(40, 3000, 1), wide=(.01, .15, 1), air=(0, .6, 0), strings=(.1, 120, 1), string_db=(-70, -42, 0), string_m=(.4, 1.8, 0), bunch=(1, 30, 1),       # weed
    fper=(5, 3000, 1), fdb=(-30, -10, 0), fspread=(3, 8, 0), fwide=(.03, .2, 1),                                                                                                                                                              # shells and edges that shine
    num=(.3, 300, 1), ts=(-122, -84, 0), tsd=(4, 11, 0), layer=(.3, 4, 1), haze=(-100, -80, 0), skirt=(-30, -6, 0), lobes=(-55, -30, 0), noise=(-4, 4, 0), long=(.4, 1.3, 1))                                                                                    # water, and what leaks into it
START = dict(alt=1., k=1., pitch=0., mu=-21., natural=.09, down=.05, side=0., patch=5., pmin=.8, pbeta=2.9, stones=2.5, stones_n=5., cover=.6, tall=.5, plants=14., slim=.25, sv=-16., spread=5., ext=.6, per=200., wide=.04, air=.2, strings=20., string_db=-48., string_m=1., bunch=3., fper=250., fdb=-17., fspread=5.5, fwide=.09, num=15., ts=-103., tsd=7., layer=1.5, haze=-90., skirt=-14., lobes=-42., noise=0., long=1.)
S = {}                                                             # the recording under test, shared with the workers


def field(n, res, longest, shortest, beta, rng):
    """Random field with a spread of 1, whose power falls as k^-beta between two wavelengths (m)."""
    k = np.hypot(np.fft.fftfreq(n, res)[:, None], np.fft.rfftfreq(n, res)[None]); a = np.where((k > 1 / longest) & (k < 1 / shortest), np.maximum(k, 1e-6) ** (-beta / 2), 0); f = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(n, n)).astype(np.float32)) * a, s=(n, n)); return (f / f.std()).astype(np.float32)


def bumps(out, x, y, r, tall, edge, res):
    """Rounded bumps of radius r (cells) and height tall, the highest one wins. edge: 2 a dome, more a block."""
    ny, nx = out.shape
    for X, Y, R, h in zip(x, y, r, tall):
        i0, i1, j0, j1 = max(int(X - R) - 1, 0), min(int(X + R) + 2, nx), max(int(Y - R) - 1, 0), min(int(Y + R) + 2, ny)
        if i0 < i1 and j0 < j1: q = 1 - np.abs((np.arange(i0, i1) + .5 - X) / R)[None] ** edge - np.abs((np.arange(j0, j1) + .5 - Y) / R)[:, None] ** edge; np.maximum(out[j0:j1, i0:i1], h * np.sqrt(np.maximum(q, 0)), out=out[j0:j1, i0:i1])
    return out


def bed(p, seed, n=640, res=.025):
    """A natural seabed from the numbers in p, given to the engine. Rough at every size as two harbour surveys are (rule 25), stones as many as size^-2.6 (rule 26), weed as single plants. Returns the height under the sonar."""
    rng = np.random.default_rng(seed); one = round(1 / res); f = field(n, res, 14., .04, 3.38, rng) * np.exp(.42 * field(n, res, 8., 1., 3.5, rng)); z = p["natural"] / np.sqrt(np.mean((f[:, one:] - f[:, :-one]) ** 2)) * f; q = (np.arange(n) - n / 2) * res; z = (z - p["down"] * q[None] + p["side"] * q[:, None]).astype(np.float32)
    g = field(n, res, 6., .3, 2.4, rng); t = np.quantile(g, 1 - p["cover"]); env = p["tall"] * np.clip((g - t) / .5, 0, 1) * (g > t); N = rng.poisson(p["plants"] * (n * res) ** 2); x, y = rng.uniform(0, n, N), rng.uniform(0, n, N); e = env[y.astype(int), x.astype(int)]; k = e > .1; x, y, e = x[k], y[k], e[k]; e = e * np.clip(rng.normal(.8, .32, len(e)), .25, 1.25)
    h = bumps(np.zeros((n, n), np.float32), x, y, np.maximum((p["slim"] * e + .03) * rng.uniform(.6, 1.4, len(e)) / res, 1.), e, 2, res); N = rng.poisson(p["stones_n"] * (n * res) ** 2); d = .08 * (1 - rng.uniform(0, 1, N) * (1 - (.6 / .08) ** -2.6)) ** (-1 / 2.6); s = bumps(np.zeros((n, n), np.float32), rng.uniform(0, n, N), rng.uniform(0, n, N), d / 2 / res, .42 * d, 2.6, res)
    kind = (h > .03).astype(np.uint8); w = np.exp(.9 * field(n, res, 5., .4, 2.6, rng)); N = rng.poisson(1.5 * p["strings"] / p["bunch"] * (n * res) ** 2); x, y = rng.integers(0, n, N), rng.integers(0, n, N); k = rng.uniform(size=N) < w[y, x] / w.mean() / 1.5; x, y = x[k], y[k]; t = np.clip(rng.normal(.85, .22, len(x)), .3, 1.3)   # threads stand in bunches, because each bunch holds on to a stone
    c = 1 + rng.poisson(p["bunch"] - 1, len(x)); x, y, t = (np.repeat(v, c) for v in (x, y, t)); x, y = (np.clip(np.round(v + rng.normal(size=len(v)) * .08 / res), 0, n - 1).astype(int) for v in (x, y)); h[y, x] = np.maximum(h[y, x], p["string_m"] * t * rng.uniform(.6, 1.1, len(t))); kind[y, x] = 2
    L = E.L; L.sw_world_new(n, n, res); L.sw_mesh_clear(); E.arr(L.sw_h(), n, n)[:] = z + s; E.arr(L.sw_mu(), n, n)[:] = np.clip((p["mu"] + p["patch"] * field(n, res, 5., p["pmin"], p["pbeta"], rng) + np.where(s > .02, 2., 0) + 50) * 4, 0, 255); E.arr(L.sw_plants(0), n, n)[:] = np.clip(h * 100, 0, 255); E.arr(L.sw_plants(1), n, n)[:] = kind
    L.sw_stones(p["stones"], 1); per = 5 / (res * res * p["string_m"]); L.sw_plant(1, p["sv"], p["spread"], p["ext"], .03, p["per"], p["wide"]); L.sw_plant(2, p["string_db"] + 10 * np.log10(per), 5., .1, .06, per, .012); L.sw_faces(p["fper"], p["fdb"], p["fspread"], p["fwide"], 14.); return float((z + s)[n // 2 - 20:n // 2 + 20, 120:160].mean())


def ping(p, seed, shot=0, ahead=0., ground=None):
    """What the sonar hands over for one simulated ping, on the grid of the recording. ahead: metres further along the same bed. The boat is never still: a degree of roll and pitch, two centimetres of heave."""
    kit = S["kit"]; low = bed(p, seed) if ground is None else ground; ping.ground = low; b = S["blueview"]; e = np.random.default_rng(1000 * seed + shot).normal(size=3)
    E.set_sonar("blueview2250", khz=S["khz"], fov=S["fov"], vbeam=S["vbeam"], tilt=S["tilt"] + p["pitch"], nb=S["nb"], nr=S["nr"], r0=S["r0"], r1=S["r1"], hbw=kit["hbw"], pulse=kit["pulse"] * p["long"], absorb=p.get("absorb", sum(kit["absorb"]) / 2), snr=kit["snr"] - p["noise"], side=p["lobes"], array=[*kit["seam"], .14, kit["coarse"], kit["band"], *S["loud"]] if b else [0] * 14,
        driver=[kit["k"] * p["k"] * S["scale"], kit["gain"], kit["floor"], p["skirt"], 0, kit["full"], kit["even"], kit["follow"], kit["rise"]])
    E.L.sw_twinkle(20., 30., p["air"]); E.L.sw_water(p["haze"], -200, .5, p["num"], p["ts"], 3 + seed); E.L.sw_motes(p["layer"], p["tsd"]); E.L.sw_seed(seed + shot); E.L.sw_time(.4 * shot)
    I = E.ping([3.5 + ahead, 8., low + p["alt"] * S["alt"] + .02 * e[0], 0, np.radians(e[1]), np.radians(e[2])]).copy(); C = E.counts(I); return C if b else np.sqrt(I) * 1000 * p["k"] * S["scale"]


def grid(C):
    """Counts as a picture 0..1 on a regular grid: beams 0.17 degrees apart, cells of 1 cm. The same road for real and simulated pings."""
    b = (S["TH"] + S["fov"] / 2) / S["fov"] * S["nb"] - .5; c = (S["R"] - S["r0"]) / (S["r1"] - S["r0"]) * S["nr"] - .5; X, Y = np.meshgrid(c.astype(np.float32), b.astype(np.float32)); return np.clip(np.log1p(cv2.remap(C.astype(np.float32), X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)) / S["top"], 0, 1)


def numbers(V): return np.array([[f[k] for k in S["keys"]] for f in K.sectors(V * S["top"] * 8.686, S["R"], S["TH"])], float)
def apart(A, M):
    """How far the statistics of one set lie from those of another, in units of the natural spread."""
    d = (np.nanmean(A, 0) - np.nanmean(M, 0)) / S["spread"]; e = (np.nanstd(A, 0) - np.nanstd(M, 0)) / S["spread"]; return float(np.sqrt(np.mean(np.nan_to_num(d, nan=3) ** 2 + .25 * np.nan_to_num(e, nan=3) ** 2)))


def squares(V):
    """Pieces of 64 beams x 64 cm at four distances from the first echo (before it, on it, on the bed, far out), each as 32 numbers: spectrum by size and direction, histogram, local patterns."""
    e = K.edge_brina(V, S["R"]); m = np.nanmedian(e) if np.isfinite(e).any() else S["R"][-1] / 2; o = []
    for a in (-.55, -.1, .6, 1.8): j = int(np.clip((m + a - S["R"][0]) / .01, 0, V.shape[1] - 65)); o.append(K.look(np.stack([V[i:i + 64, j:j + 64] for i in range(4, V.shape[0] - 64, 63)]).astype(np.float32)))
    return np.array(o)
def unlike(A, B):
    """How far the pieces of one set lie from those of another: means and spreads of all numbers, in units of the spread of the second."""
    m, s = B.mean(1), B.std(1) + 1e-3; q = (A.mean(1) - m) / s; t = np.log((A.std(1) + 1e-3) / s); return float(np.sqrt(np.mean(q * q + .5 * t * t)))


def unpack(x): return {k: float(np.exp(np.log(a) + u * np.log(b / a)) if g else a + u * (b - a)) for (k, (a, b, g)), u in zip(S["bed"].items(), x)}
def one(a):
    x, seed = a
    try: V = [grid(ping(unpack(x), seed + s)) for s in (0, 50)]; return float(np.hypot(apart(np.concatenate([numbers(v) for v in V]), S["tune"]), 1.2 * unlike(np.concatenate([squares(v) for v in V], 1), S["cut"])))
    except Exception: return 99.
def share(s): S.clear(); S.update(s); cv2.setNumThreads(1); warnings.filterwarnings("ignore")


def tune(rounds, crowd, say):
    """Keeps the best quarter of every round and draws the next round around them."""
    n = len(S["bed"]); rng = np.random.default_rng(0); m = np.array([np.clip(np.log(START.get(k, a) / a) / np.log(b / a) if g else (START.get(k, (a + b) / 2) - a) / (b - a), 0, 1) for k, (a, b, g) in S["bed"].items()]); s = np.full(n, .2); best = (99, m)
    with mp.get_context("spawn").Pool(initializer=share, initargs=(dict(S),)) as pool:
        for g in range(rounds):
            X = np.clip(m + s * rng.normal(size=(crowd, n)), 0, 1); X[0] = best[1]; d = np.array(pool.map(one, [(x, 100 + g % 4) for x in X], chunksize=1)); o = np.argsort(d)[:crowd // 4]; w = np.log(len(o) + .5) - np.log(np.arange(1, len(o) + 1)); w /= w.sum(); m2 = w @ X[o]; s = np.maximum(.6 * s + .4 * np.sqrt(w @ (X[o] - m) ** 2), .04); m = m2
            if d[o[0]] < best[0]: best = (float(d[o[0]]), X[o[0]].copy())
            say(f"  round {g + 1} of {rounds}: distance {best[0]:.2f}")
    return unpack(best[1])


def read(a):
    """Pings of the recording, spread over its whole length: counts as beams x ranges, beam 0 on the right."""
    if os.path.isdir(a.recording) and any(f.endswith(".npy") for f in os.listdir(a.recording)): F = sorted(f for f in os.listdir(a.recording) if f.endswith(".npy")); C = [np.load(os.path.join(a.recording, f)).astype(np.float32) for f in F]; return C, dict(khz=a.khz or 2250, fov=a.fov, r0=a.r0, r1=a.r1)
    T = [t for _, ty, t, _ in B.messages(a.recording, [a.sonar]) if ty.endswith("ProjectedSonarImage")]; len(T) or B.absent(a.recording, a.sonar, "--sonar"); T = np.array(T); T = T[(T >= T[0] + a.start) & (T <= T[0] + a.end)]; want = set(np.round(np.linspace(0, len(T) - 1, min(4 * a.pings, len(T)))).astype(int)); C, i = [], -1
    for _, ty, t, b in B.messages(a.recording, [a.sonar]):
        if t < T[0] or t > T[-1]: continue
        i += 1
        if i in want: s = B.read_sonar(b); k = np.argsort(s["theta"])[::-1]; C.append(s["img"].T[k].astype(np.float32)); th = np.degrees(s["theta"][k]); rg = s["ranges"]
    d = (rg[-1] - rg[0]) / (len(rg) - 1); return C, dict(khz=a.khz or s["hz"] / 1000, fov=float(abs(th[0] - th[-1])) * len(th) / (len(th) - 1), r0=float(rg[0] - d / 2), r1=float(rg[-1] + d / 2))


def main(argv=None):
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q.add_argument("recording"); q.add_argument("--sonar", default=B.SONAR); q.add_argument("--khz", type=float); q.add_argument("--fov", type=float, default=130.); q.add_argument("--r0", type=float, default=.5); q.add_argument("--r1", type=float, default=10.); q.add_argument("--tilt", type=float); q.add_argument("--vbeam", type=float, default=20.)
    q.add_argument("--altitude", type=float, help="metres over the seabed, if you know it"); q.add_argument("--pings", type=int, default=40); q.add_argument("--rounds", type=int, default=24); q.add_argument("--start", type=float, default=0.); q.add_argument("--end", type=float, default=1e9); q.add_argument("--other", action="store_true", help="not a BlueView: one row of elements"); q.add_argument("--judge", help="a second recording, of another day: the first one tunes, this one judges"); q.add_argument("--out", default="results/realism"); a = q.parse_args(argv); say = lambda *x: print(*x, flush=True); t0 = time.time(); warnings.filterwarnings("ignore")
    C, info = read(a); near = min(KIT, key=lambda f: abs(np.log(f / info["khz"]))); nb, nr = C[0].shape; S.update(info, kit=KIT[near], nb=nb, nr=nr, vbeam=a.vbeam, tilt=a.tilt or (os.path.exists(a.recording) and not a.recording.endswith(".npy") and _tilt(a.recording)) or 30., blueview=not a.other, scale=1., loud=[0.] * 8); r1 = min(S["r1"], 9.0); half = min(S["fov"] / 2 - .5, 60.)
    S["TH"] = np.arange(-half, half, .1734); S["R"] = np.arange(max(S["r0"] + .05, .6), r1 - .03, .01); S["top"] = float(np.log1p(np.percentile(np.concatenate([c[::7, ::7].ravel() for c in C]), 99.8))); V = [grid(c) for c in C]; first = np.array([np.nanmedian(K.edge(v, S["R"])) for v in V]); ok = np.isfinite(first) & (first < r1 - 2.6) & (first > S["R"][0] + .5)
    if ok.sum() < 8: raise SystemExit(f"Only {ok.sum()} of {len(V)} pings show open water and then the seabed within {r1:.0f} m. Choose another part with --start and --end (seconds).")
    keep = np.flatnonzero(ok & (np.abs(np.log(first / np.median(first[ok]))) < .12)); keep = keep[np.round(np.linspace(0, len(keep) - 1, min(a.pings, len(keep)))).astype(int)]; C, V, first = [C[i] for i in keep], [V[i] for i in keep], first[keep]; h = len(V) // 2; days = ("first half", "second half")
    if a.judge:                                                    # two real days: the first tunes, the second judges
        D, i2 = read(argparse.Namespace(**{**vars(a), "recording": a.judge})); 
        if D[0].shape != (nb, nr) or abs(i2["r1"] - S["r1"]) > .1 or abs(i2["khz"] / S["khz"] - 1) > .05: raise SystemExit("Both recordings need the same sonar with the same range.")
        W = [grid(c) for c in D]; e = np.array([np.nanmedian(K.edge(v, S["R"])) for v in W]); k = np.flatnonzero(np.abs(np.log(e / np.median(first))) < .2)
        if len(k) < 4: raise SystemExit("The second recording has too few pings from a similar height over the seabed.")
        k = k[np.round(np.linspace(0, len(k) - 1, min(a.pings, len(k)))).astype(int)]; h = len(V); V, days = V + [W[i] for i in k], ("first recording", "second recording")
    S["alt"] = a.altitude or float(np.median(first) * np.sin(np.radians(S["tilt"] + 15))); say(f"{len(V)} pings, {S['khz']:.0f} kHz, {nb} beams, {nr} ranges to {S['r1']:.1f} m, seabed from {np.median(first):.1f} m on: about {S['alt']:.1f} m under the sonar")
    if S["blueview"]:                                              # how loud each array is, heard in open water
        w = np.mean([c[:, :max(int((np.median(first) * .7 - S["r0"]) / (S["r1"] - S["r0"]) * nr), 8)] ** 2 for c in C], (0, 2)); th = (np.arange(nb) + .5) / nb * S["fov"] - S["fov"] / 2; m = int(np.ceil(S["fov"] / 2 / S["kit"]["seam"][0] - .1)); mid = lambda i: np.median(w[np.abs(th - (m - i - .5) * S["kit"]["seam"][0]) < 6]) if (np.abs(th - (m - i - .5) * S["kit"]["seam"][0]) < 6).any() else np.nan; o = np.array([mid(i) for i in range(2 * m)]); o = 10 * np.log10(np.where(np.isfinite(o), o, np.nanmin(o)) + 1e-3); S["loud"] = [*np.clip(o - np.median(o), -13, 13).round(1), *[0.] * 8][:8]
    S["bed"] = dict(BED, absorb=(*S["kit"]["absorb"], 0)); S["keys"] = list(K.sectors(V[0] * S["top"] * 8.686, S["R"], S["TH"])[0]); N = [numbers(v) for v in V]; A, Z = np.concatenate(N[:h]), np.concatenate(N[h:]); S["spread"] = np.nanstd(np.concatenate(N), 0) / 1.4 + .02 * np.abs(np.nanmean(A, 0)) + 1e-3; S["tune"] = A; q = [squares(v) for v in V]; S["cut"], late = np.concatenate(q[:h], 1), np.concatenate(q[h:], 1); sea, sea2 = apart(A, Z), unlike(S["cut"], late); say(f"{days[0].capitalize()} against {days[1]}: {sea:.2f}. That is how much the sea itself changes.\nTuning on the {days[0]}, {mp.cpu_count()} cores")
    p = tune(a.rounds, 32, say); os.makedirs(a.out, exist_ok=True); beds = max(6, min(12, h)); sim, raw = [], []
    for k in range(beds):
        g = None; s = []
        for i in range(2): c = ping(p, 9000 + 97 * k, i, .12 * i, g); g = ping.ground; s.append(grid(c))
        sim.append(s)
    flat = [v for s in sim for v in s]; R = dict(sonar=info, tuned=p, distance=dict(sea=sea, simulated=apart(np.concatenate([numbers(v) for v in flat]), Z)), pieces=dict(sea=sea2, simulated=unlike(np.concatenate([squares(v) for v in flat], 1), late))); alt = S["alt"] * p["alt"]; f = lambda L: [K.per_ping(v, S["R"], S["TH"], alt) for v in L]; ra, rz, rs = f(V[:h]), f(V[h:]), f(flat); R["algorithms"] = dict(sea=K.off(rz, ra)[0], simulated=K.off(rz, rs)[0]); R["each algorithm"] = {k: [float(np.nanmedian([q[k] for q in L])) for L in (rz, ra, rs)] for k in rz[0]}
    try:
        rng = np.random.default_rng(0); cut = lambda L, n: (np.concatenate([K.patches(v, S["R"], S["TH"], n, rng) for v in L]), np.repeat(np.arange(len(L)), n)); (a1, g1), (a2, g2), (a3, g3) = cut(V[h:], 30), cut(V[:h], 30), cut(flat, 20); fold = lambda g: g % 6; R["machine"] = dict(sea=K.forest(K.look(a1), fold(g1), K.look(a2), g2)[1], simulated=K.forest(K.look(a1), fold(g1), K.look(a3), g3 // 2)[1])
    except ImportError: say("No machine judge: pip install scikit-learn")
    json.dump(R, open(os.path.join(a.out, "numbers.json"), "w"), indent=1); pic = [_fan(v) for v in V[h:]]; fake = [_fan(s[0]) for s in sim]; n = min(4, len(pic), len(fake)); cv2.imwrite(os.path.join(a.out, "real_and_simulated.png"), np.vstack([np.hstack([pic[i * len(pic) // n] for i in range(n)]), np.full((8, n * pic[0].shape[1]), 128, np.uint8), np.hstack(fake[:n])])); _page(pic, fake, os.path.join(a.out, "blind.html"))
    m = R.get("machine"); lines = ["# Realism of the simulated pings", "", f"{len(V)} real pings at {S['khz']:.0f} kHz. The {days[0]} tuned the seabed, the {days[1]} judged it. Simulated: {len(flat)} pings over {beds} new seabeds.", "", f"| Judge | {days[0]} against {days[1]} | simulated against {days[1]} |", "|---|---|---|", f"| Statistics, 0 is the same | {sea:.2f} | {R['distance']['simulated']:.2f} |", f"| Pieces of the picture, 0 is the same | {sea2:.2f} | {R['pieces']['simulated']:.2f} |", f"| Sonar algorithms, 1 is the same | {R['algorithms']['sea']:.2f} | {R['algorithms']['simulated']:.2f} |", *([f"| Machine, 0.5 cannot tell | {m['sea']:.2f} | {m['simulated']:.2f} |"] if m else []), "", "Simulated pings are as close as real ones get when the two columns are alike. The last judge is you: open blind.html.", "", f"| Algorithm | real, {days[1]} | real, {days[0]} | simulated |", "|---|---|---|---|", *[f"| {k} | {v[0]:.3g} | {v[1]:.3g} | {v[2]:.3g} |" for k, v in R["each algorithm"].items()]]
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(lines) + "\n"); say("\n".join(lines[4:13])); say(f"\nWritten to {a.out} in {time.time() - t0:.0f} s. Open blind.html and see whether you can tell them apart.")


def _tilt(path):
    try: return B.read_tilt(path)
    except Exception: return None


def _fan(V, wide=560):
    """The picture as a fan, grey, the seabed far away on top."""
    half, top = np.radians(S["TH"][-1]), S["R"][-1]; k = wide / 2 / (top * np.sin(min(half, np.pi / 2))); hgt = int(k * (top - S["R"][0] * np.cos(half))) + 4; X, Y = np.meshgrid(np.arange(wide, dtype=np.float32), np.arange(hgt, dtype=np.float32)); x, y = (wide / 2 - X) / k, (k * top + 2 - Y) / k; r, t = np.hypot(x, y), np.arctan2(x, y); F = cv2.remap(V.astype(np.float32), ((r - S["R"][0]) / .01).astype(np.float32), ((np.degrees(t) - S["TH"][0]) / .1734).astype(np.float32), cv2.INTER_LINEAR, borderValue=0); return (F * 255).astype(np.uint8)


def _page(real, fake, path, n=12):
    """One file for the blind test: works without a network, keeps nothing, shows the score at the end."""
    rng = np.random.default_rng(int(time.time())); n = min(n, len(real), len(fake)); L = [(v, 1) for v in [real[i] for i in rng.permutation(len(real))[:n]]] + [(v, 0) for v in [fake[i] for i in rng.permutation(len(fake))[:n]]]; L = [L[i] for i in rng.permutation(len(L))]; pics = ["data:image/png;base64," + base64.b64encode(cv2.imencode(".png", v)[1]).decode() for v, _ in L]; key = base64.b64encode("".join("fr"[k] for _, k in L).encode()).decode()
    open(path, "w").write(PAGE.replace("PICTURES", json.dumps(pics)).replace("KEY", json.dumps(key)))


PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Real or Fondale?</title><style>body{margin:0;background:#0b1114;color:#e6ecee;font:18px system-ui,sans-serif;text-align:center}main{max-width:720px;margin:auto;padding:16px}img{width:100%;background:#000;border-radius:8px}button{font:inherit;padding:16px 0;width:48%;border:0;border-radius:8px;background:#1f3b45;color:inherit;margin-top:12px}button:focus-visible{outline:3px solid #7fd3e6}table{margin:16px auto;text-align:left}td{padding:4px 12px}</style><main><p id="n"></p><img id="p" alt="sonar ping"><div id="b"><button id="r">Real</button> <button id="f">Fondale</button></div></main><script>
const P=PICTURES,K=atob(KEY),A=[];const $=q=>document.getElementById(q);function next(){const i=A.length;if(i<P.length){$("n").textContent=`Ping ${i+1} of ${P.length}: real or simulated?`;$("p").src=P[i];return}
const ok=A.filter((a,i)=>a===K[i]).length,n=P.length,x=ok/n,z=1.96,d=1+z*z/n,c=(x+z*z/2/n)/d,h=z*Math.sqrt(x*(1-x)/n+z*z/4/n/n)/d,t=k=>[...K].filter((q,i)=>q===k&&A[i]===k).length,m=[...K].filter(q=>q==="r").length;$("p").remove();$("b").remove();$("n").innerHTML=`<b>${ok} of ${n} right</b>, ${Math.round(100*x)} %. Guessing gives 50 %. With ${n} pings the true rate lies between ${Math.round(100*(c-h))} and ${Math.round(100*(c+h))} %.`;$("n").insertAdjacentHTML("afterend",`<table><tr><td>Real pings called real<td>${t("r")} of ${m}<tr><td>Simulated pings called simulated<td>${t("f")} of ${n-m}</table>`)}
$("r").onclick=()=>{A.push("r");next()};$("f").onclick=()=>{A.push("f");next()};onkeydown=e=>{if(A.length<P.length&&"rf".includes(e.key)){A.push(e.key);next()}};next()</script>"""
if __name__ == "__main__": main()
