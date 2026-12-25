"""A seabed that a sonar has measured, instead of one made from words:

    python seabed/survey.py POINTS.csv --name "Mission G"                    POINTS: x, y, z in metres and dB of the first echoes, as BRINA's leading edge gives them
    python seabed/survey.py MAPS.npz --name "Mission G"                      or the maps themselves
    python seabed/survey.py MAPS.npz --built BUILT.npz --plants seagrass     with the quay, the piles and the decks that a LiDAR saw, and the kind of weed if you know it

It leaves a folder in worlds/, like make.py. The recipe names a file of maps, all of the same size, rows from south to north:
z      depth of the bed, metres, up is more          stand  how high something stands on it, metres         solid  1 where that is stone or something else that is hard, 0 where it is weed
echo   dB over or under the usual echo of this bed   known  1 where the sonar has been
What the sonar saw is kept. What is finer than its map (grains, small stones, single plants) is made up in the way that nature does it, and what it never saw is smooth and blue. Where the echo is faint, the weed is thin. A map says how high the weed stands and not how many plants there are: thin is the share of the plants of a full meadow, set so that a ping over it is as loud as a real one."""
import json, os, sys
import numpy as np


def area(args):
    """The size of a measured seabed, or nothing. args: those of build.py"""
    a = [q for q in args[args.index("--") + 1:] if not q.startswith("--")] if "--" in args else [q for q in args[1:] if q.endswith(".json") or os.path.isdir(q)]
    for f in a[:1] + [os.path.join(q, "recipe.json") for q in a[-1:]]:
        if f.endswith(".json") and os.path.exists(f): r = json.load(open(f)); m = r.get("recipe", r).get("measured"); return m and tuple(m["area"])


def finer(a, ny, nx, smooth=True):
    """A map on the fine grid: straight between its cells, then rounded off"""
    y, x = (np.arange(ny) + .5) * a.shape[0] / ny - .5, (np.arange(nx) + .5) * a.shape[1] / nx - .5; j, i = np.clip(np.floor(y).astype(int), 0, a.shape[0] - 2), np.clip(np.floor(x).astype(int), 0, a.shape[1] - 2); v, u = np.clip(y - j, 0, 1)[:, None], np.clip(x - i, 0, 1)[None]
    if smooth: v, u = v * v * (3 - 2 * v) * .5 + v * .5, u * u * (3 - 2 * u) * .5 + u * .5
    b = lambda j, i: a[j[:, None], i[None]]; return ((1 - v) * ((1 - u) * b(j, i) + u * b(j, i + 1)) + v * ((1 - u) * b(j + 1, i) + u * b(j + 1, i + 1))).astype("f4")


def ground(B, rec, seed):
    """Height, echo, colour, plants and steepness, as build.ground gives them, and the stones. B: the module build.py"""
    if rec["measured"].get("sound"): B.R.WEED.update({k: (*v[:3], *rec["measured"]["sound"], *v[9:]) for k, v in B.R.WEED.items()})   # how the weed of this place echoes, if that was measured too
    M = np.load(rec["measured"]["maps"] if os.path.isabs(rec["measured"]["maps"]) else os.path.join(rec["measured"]["at"], rec["measured"]["maps"])); b, g = rec["bed"], rec["relief"]; f = lambda k, s=True: finer(M[k].astype("f4"), B.NY, B.NX, s); z, stand, solid, echo, known = f("z"), f("stand"), f("solid", False) > .5, np.clip(f("echo"), -9, 9), f("known", False); low, tiny = B.field(9, 1.2, seed), B.field(.12, .2, seed + 2); h = z - np.median(M["z"][M["known"] > 0])
    if g["natural_cm"] > 0: fine = B.field(2.2, .69, seed + 6); one = round(1 / B.RES); h += .6 * known * g["natural_cm"] / 100 / np.sqrt(np.mean((fine[:, one:] - fine[:, :-one]) ** 2)) * fine      # rule 25 for all that is smaller than two metres: larger forms were measured
    weedy = np.where(solid, 0, stand) * known; mu = b["echo_db"] + np.where(weedy > .05, np.minimum(echo, 2), echo) * known + .6 * b["patchy_db"] * B.field(1.5, .45, seed + 7, .3) * known
    base = B.rgb(b["colour"]); col = base * (1 + .05 * low + .03 * echo * known)[..., None]; steep = B.steepest(h); r = np.random.default_rng(seed + 80); on = np.flatnonzero((M["solid"] > 0) & (M["stand"] > .04) & (M["known"] > 0)); r.shuffle(on); w = M["z"].shape[1]; taken = np.zeros(M["z"].shape, bool); found = []
    for c in on:      # hard ground stands there as stones: as high as it was measured, side by side
        j, i = divmod(int(c), w); s = float(np.clip(1.45 * M["stand"][j, i], .12, 1.6)); k = max(1, int(.42 * s / rec["measured"].get("cell", .1)))
        if not taken[j, i]: found.append((*((np.array([i, j]) + r.uniform(0, 1, 2)) * rec["measured"].get("cell", .1)), s)); taken[max(0, j - k):j + k + 1, max(0, i - k):i + k + 1] = True
    grey = np.array([.30, .36, .40]); w = (1 - B.smooth((known - .2) / .6))[..., None]; col = col * (1 - w) + grey * w; plants = []
    for kind, lo, hi in rec["measured"].get("weed", [["turf", .05, .2], ["bladderwrack", .2, .75], ["kelp", .75, 9]]): c = B.smooth((weedy - lo) / .04 + .5) * (weedy < hi) * np.clip(10 ** (echo / 10), .08, 1) * rec["measured"].get("thin", .25); (c > .05).any() and plants.append((kind, np.s_[:, :], c.astype("f4"), np.maximum(weedy, .05).astype("f4")))
    g_ = .55 * B.smooth(weedy / .3)[..., None] * np.clip(10 ** (echo / 10), .35, 1)[..., None]; col = col * (1 - g_) + np.array([.23, .24, .11]) * g_
    return h.astype("f4"), mu.astype("f4"), col.astype("f4"), plants, steep, np.array(found or np.zeros((0, 3)))



def built(B, rec, seed):
    """Walls, piles and decks that were measured too, by a LiDAR for example: they stand where they were measured. What is above the water is there for the eye only"""
    m = rec["measured"]; f = m.get("built")
    if not f: return
    A = np.load(f if os.path.isabs(f) else os.path.join(m["at"], f)); v0 = f0 = 0; r = np.random.default_rng(seed + 50)
    for name, stuff, heard, nv, nf, own in zip(A["names"].tolist(), A["stuff"].tolist(), A["heard"], A["nv"], A["nf"], A["colour"].tolist() if "colour" in A else [""] * len(A["nv"])):
        V, F = A["v"][v0:v0 + nv], A["f"][f0:f0 + nf]; v0 += nv; f0 += nf; c = np.tile(B.rgb(own or B.R.STUFF[stuff][1]), (len(V), 1)) * r.uniform(.85, 1.1, (len(V), 1))
        if heard: wet = np.clip((V[:, 2:] - V[:, 2].min()) / max(np.ptp(V[:, 2]), .1), 0, 1); c = c * (.65 - .15 * wet) + np.array([.20, .23, .12]) * (.35 + .15 * wet)      # what stands in the sea for years is overgrown, most of all near the light
        o = B.mesh(name, V, F, B.group("Things"), [B.skin(stuff)], colours=c, soft=30); o["line"], o["sonar"], o["growth"] = 1, int(heard), .6


def maps(P, cell=.2, low=.1, wide=2., rounds=12):
    """Points of the first echoes (x, y, z in metres, and dB where a fourth column has it) become the maps above. The bed is a smooth sheet that lies under most of the points: a point over it pulls with the weight `low`, one under it with the rest. wide: how smooth, in metres."""
    from scipy.ndimage import binary_closing, gaussian_filter as G
    lo = np.floor(P[:, :2].min(0)); nx, ny = np.ceil((P[:, :2].max(0) - lo) / cell).astype(int) + 1; nx, ny = int(np.ceil(nx * cell / 4) * 4 / cell), int(np.ceil(ny * cell / 4) * 4 / cell); c = ((P[:, 1] - lo[1]) / cell).astype(int) * nx + ((P[:, 0] - lo[0]) / cell).astype(int); add = lambda v: np.bincount(c, v, nx * ny).reshape(ny, nx); z = P[:, 2]; s = np.full(len(z), np.median(z)); far = [wide * 4, wide * 2]
    for k in range(rounds):
        w = np.where(z > s, low, 1 - low); r = (far[k // 3] if k < 6 else wide) / cell; A, B = G(add(w * z), r), G(add(w), r); Z = A / np.maximum(B, 1e-9); s = Z.ravel()[c]
    n = add(np.ones(len(z))); known = binary_closing(np.pad(n > 0, 6), iterations=5)[6:-6, 6:-6]
    for q in (4, 8, 16, 32, 64, 128): new = B < 1e-6; A, B = np.where(new, G(A, q), A), np.where(new, G(B, q), B)
    Z = A / np.maximum(B, 1e-12); o = np.argsort(z - s); top = np.full(nx * ny, np.nan); up = (z - s)[o]; at = c[o]; q = np.lexsort((up, at)); at, up = at[q], up[q]; e = np.r_[np.flatnonzero(np.diff(at)), len(at) - 1]; b = np.r_[0, e[:-1] + 1]; top[at[e]] = up[(b + .8 * (e - b)).astype(int)]; top = top.reshape(ny, nx); have = np.isfinite(top); f = lambda v, m, r: G(np.where(m, v, 0.), r) / np.maximum(G(m.astype(float), r), 1e-6); stand = np.where(known, np.where(have, np.nan_to_num(top), f(np.nan_to_num(top), have, 1.5)), 0.)
    echo = np.zeros((ny, nx)) if P.shape[1] < 4 else np.where(known, f(add(P[:, 3]) / np.maximum(n, 1), n > 0, 1.), np.median(P[:, 3])) - np.median(P[:, 3]); return dict(z=Z.astype("f4"), stand=np.where(stand > .05, stand, 0).astype("f4"), echo=echo.astype("f4"), known=known.astype("u1"), solid=np.zeros((ny, nx), "u1"), cell=cell, origin=lo.tolist())


def window(M, wide, deep):
    """The part of the maps, turned by a quarter or not, that fits into wide x deep metres and has been seen most"""
    from scipy.ndimage import uniform_filter
    c = float(M.get("cell", .1)); nx, ny = round(wide / c), round(deep / c); best = None; K = [k for k in ("z", "stand", "solid", "echo", "known")]
    for turn in (0, 1):
        A = {k: np.rot90(np.asarray(M[k]), -turn) for k in K}; q = A["known"].astype("f4"); pad = max(0, ny - q.shape[0]), max(0, nx - q.shape[1]); A = {k: np.pad(v, ((0, pad[0]), (0, pad[1])), mode="edge" if k == "z" else "constant") for k, v in A.items()}; q = np.cumsum(np.cumsum(np.pad(A["known"].astype("f8"), ((1, 0), (1, 0))), 0), 1); s = q[ny:, nx:] - q[:-ny, nx:] - q[ny:, :-nx] + q[:-ny, :-nx]; j, i = np.unravel_index(s.argmax(), s.shape)
        if best is None or s.max() > best[0]: best = s.max(), turn, int(j), int(i), {k: v[j:j + ny, i:i + nx] for k, v in A.items()}
    return {**best[4], "cell": c}, dict(turn=best[1], at=[best[3] * c, best[2] * c], seen=float(best[0] / (nx * ny)))


def recipe(name, M, maps, look=None, **more):
    """The form of a measured seabed. What the sonar cannot tell (the grain, the salt) has plain values for a sheltered place"""
    z, k = np.asarray(M["z"]), np.asarray(M["known"]) > 0; c = float(M.get("cell", .1)); w = np.where(k, np.asarray(M["stand"]), 0)
    if look is None:      # the picture is taken where most stands in a circle of 3 m
        r = max(1, round(3 / c)); q = np.cumsum(np.cumsum(np.pad(np.minimum(w, 1.2) + .1 * k, ((r + 1, r), (r + 1, r))), 0), 1); s = q[2 * r + 1:, 2 * r + 1:] - q[:-2 * r - 1, 2 * r + 1:] - q[2 * r + 1:, :-2 * r - 1] + q[:-2 * r - 1, :-2 * r - 1]; e = round(9 / c); s[:e], s[-e:], s[:, :e], s[:, -e:] = 0, 0, 0, 0; j, i = np.unravel_index(s.argmax(), s.shape); look = [i * c, j * c]
    return dict(detail=3, name=name, story="Measured by a sonar: depth, echo and what stands on the bed. Blue is where it has not been.", asked=[], place=dict(kind="marina", grain_mm=.25, waves_m=.12, waves_s=2., waves_toward_deg=200., sight_m=4., salt_psu=12., silting_cm_year=.2), current=dict(toward_deg=0., speed_m_s=.05), water_depth_m=round(float(np.clip(-np.median(z[k]), 2, 8)), 2), bed=dict(kind="sand", echo_db=-20., stones_db=2.5, patchy_db=1.5, colour="#9a8c6c"), relief=dict(slope_m=0, down_toward_deg=0, hills_m=0, hills_length_m=14, natural_cm=2.5, rough_cm=0, rough_length_m=1., slope_over_m=0), **{k: [] for k in ("ripples", "mounds", "channels", "scars", "patches", "rocks", "lines", "designs", "things", "heaps")}, measured=dict(maps=maps, cell=c, area=[z.shape[1] * c, z.shape[0] * c], look=[float(v) for v in look], **more))


def moved(A, w, M):
    """What is built, turned and shifted like the window that was cut out of the maps; what lies outside of it stays away"""
    c = float(M.get("cell", .1)); deep = np.asarray(M["z"]).shape[0] * c; v = np.array(A["v"], float); v[:, :2] = np.c_[deep - v[:, 1], v[:, 0]] if w["turn"] else v[:, :2]; v[:, :2] -= w["at"]; return {**{k: A[k] for k in A.files}, "v": v.astype("f4")}


def main():
    import argparse, tempfile; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import make, recipe as R
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("file"); p.add_argument("--name", default="Measured seabed"); p.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "worlds")); p.add_argument("--quick", action="store_true", help="without the underwater picture")
    p.add_argument("--built", help="walls, piles and decks: an .npz with v (corners: metres from the south-west corner of the maps, height over the middle of the bed), f (four corners to a face), and for every part names, stuff, heard (0 above the water), nv, nf"); p.add_argument("--plants", choices=list(R.WEED), help="the kind of weed, if you know it; else by height"); p.add_argument("--thin", type=float, default=.15, help="share of the plants of a full meadow, .15"); p.add_argument("--echo", type=float, default=-20, help="echo of the bare bed in dB, -20. Change both until a ping is as loud as a real one"); a = p.parse_args()
    M = dict(np.load(a.file)) if a.file.endswith(".npz") else maps(np.loadtxt(a.file, delimiter="," if a.file.endswith(".csv") else None, comments="#", ndmin=2)); whole = M; M, w = window(M, *R.AREA); print(f"The app takes {R.AREA[0]} x {R.AREA[1]} m. The part taken has been seen on {100 * w['seen']:.0f} % of it" + (", turned by 90 degrees" if w["turn"] else ""))
    d = tempfile.mkdtemp(); f = os.path.join(d, "maps.npz"); np.savez_compressed(f, **M); more = dict(window=w, thin=a.thin); a.plants and more.update(weed=[[a.plants, .05, 9]])
    if a.built: more["built"] = os.path.join(d, "built.npz"); np.savez_compressed(more["built"], **moved(np.load(a.built), w, whole))
    q = recipe(a.name, M, f, **more); q["bed"]["echo_db"] = a.echo; print("DONE", make.build(R.check(q)[0], a.out, a.name, a.quick))


if __name__ == "__main__": main()
