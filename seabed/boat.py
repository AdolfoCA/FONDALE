"""Makes the two vehicles for the app: a small catamaran with a mast and the sonar on a pole, and an AUV with the sonar under its nose. x ahead, y left, z up, with the sonar at the origin. For the boat the surface of the water is at .4 m.
    python seabed/boat.py unity/Assets/StreamingAssets"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import shapes as Q


def floater(y):   # one hull: round below, flat on top, sharp in front, square behind
    R = []
    for x, w, lo, hi in ((-1.72, .10, .36, .60), (-1.70, .12, .32, .62), (-1.2, .125, .28, .63), (-.4, .125, .28, .63), (.0, .11, .30, .64), (.22, .07, .36, .66), (.34, .02, .47, .67)):
        a = np.linspace(0, 2 * np.pi, 20, endpoint=False); c, s = np.cos(a), np.sin(a); R.append(np.stack([np.full(20, x), y + w * np.sign(c) * np.abs(c) ** .55, np.where(s > 0, (lo + hi) / 2 + (hi - lo) / 2 * np.abs(s) ** .5, (lo + hi) / 2 - (hi - lo) / 2 * np.abs(s) ** .9)], 1))
    return Q.loft(R)


def hull():   # the body of the AUV: a round nose, a straight middle and a slim tail
    R = []; a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    for x, r in ((-1.62, .012), (-1.60, .03), (-1.35, .065), (-1.1, .098), (-.9, .108), (.02, .108), (.10, .100), (.16, .082), (.20, .055), (.215, .02)): R.append(np.stack([np.full(28, x), r * np.cos(a), .16 + r * np.sin(a)], 1))
    return Q.loft(R)


def at(q, *p, turn=(0, 0, 0)): V, F = q; return V @ Q.turn(*turn).T + np.array(p), F


ORANGE, DARK, WHITE, BLACK, GREY, GLASS = (.96, .50, .10), (.13, .15, .17), (.93, .94, .95), (.05, .05, .06), (.55, .58, .6), (.10, .30, .42)
PARTS = [(floater(.42), ORANGE), (floater(-.42), ORANGE)] + [(at(Q.box(.07, .92, .05), x, 0, .66), DARK) for x in (-1.35, -.75, -.12)] + [(at(Q.box(1.42, .05, .05), -.72, y, .69), DARK) for y in (.2, -.2)] + [
    (at(Q.box(.62, .44, .2), -.92, 0, .81), WHITE), (at(Q.box(.5, .36, .03), -.92, 0, .925), GLASS), (at(Q.box(.3, .3, .14), -.4, 0, .78), DARK), (Q.tube(.05, [(-.55, 0, .7), (-.55, 0, 1.62)], 12), WHITE), (Q.tube(.03, [(-.55, 0, 1.3), (-.8, 0, .72)], 8), WHITE), (at(Q.cylinder(.13, .13, .09), -.55, 0, 1.68), BLACK), (at(Q.cylinder(.11, .11, .05), -.55, 0, 1.75), GREY), (Q.tube(.012, [(-1.15, .15, .9), (-1.15, .15, 1.55)], 6), BLACK), (at(Q.cylinder(.09, .07, .05), -1.15, -.15, .95), WHITE),
    (Q.tube(.045, [(-.06, 0, .72), (-.06, 0, .06)], 10), GREY), (at(Q.box(.12, .13, .10), -.06, 0, .02, turn=(0, 30, 0)), BLACK), (at(Q.box(.012, .11, .07), .0, 0, -.012, turn=(0, 30, 0)), (.85, .55, .15)), (at(Q.cylinder(.16, .16, .05), -1.66, .42, .34, turn=(0, 90, 0)), BLACK), (at(Q.cylinder(.16, .16, .05), -1.66, -.42, .34, turn=(0, 90, 0)), BLACK)]
YELLOW = (.96, .74, .08)
AUV = [(hull(), YELLOW)] + [(at(Q.cylinder(.1105, .1105, .05), x, 0, .16, turn=(0, 90, 0)), DARK) for x in (-.93, -.42, .0)] + [(at(Q.box(.16, .012, .20), -1.38, 0, z), DARK) for z in (.27, .05)] + [(at(Q.box(.16, .20, .012), -1.38, y, .16), DARK) for y in (.11, -.11)] + [
    (at(Q.cylinder(.085, .085, .03), -1.60, 0, .16, turn=(0, 90, 0)), BLACK), (at(Q.box(.10, .02, .16), -.62, 0, .33), WHITE), (Q.tube(.008, [(-.62, 0, .40), (-.62, 0, .58)], 6), BLACK), (at(Q.cylinder(.045, .045, .235), -.75, 0, .16), GREY), (at(Q.cylinder(.045, .045, .235), -.10, 0, .16), GREY),
    (at(Q.box(.12, .13, .10), -.06, 0, .02, turn=(0, 30, 0)), BLACK), (at(Q.box(.012, .11, .07), .0, 0, -.012, turn=(0, 30, 0)), (.85, .55, .15)), (at(Q.cylinder(.028, .028, .02), .19, .05, .19, turn=(0, 90, 0)), GLASS), (at(Q.cylinder(.028, .028, .02), .19, -.05, .19, turn=(0, 90, 0)), GLASS)]
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for name, parts in (("boat", PARTS), ("auv", AUV)):
        V, N, C, F, k = [], [], [], [], 0
        for (v, f), c in parts:   # every face keeps its own slope; round parts are fine enough to look round
            t = Q.triangles(f); p = v[t]; n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]; soft = Q.normals(v, t)[t]; s = np.where((soft * n[:, None]).sum(2, keepdims=True) > .82, soft, n[:, None]); V.append(p.reshape(-1, 3)); N.append(s.reshape(-1, 3)); C.append(np.tile([*c, 1], (3 * len(t), 1))); F.append(np.arange(3 * len(t)).reshape(-1, 3) + k); k += 3 * len(t)
        V, N, C, F = map(np.concatenate, (V, N, C, F)); open(os.path.join(out, name + ".bin"), "wb").write(V.astype("<f4").tobytes() + (C * 255).astype("u1").tobytes() + np.c_[np.round(N * 127), np.zeros(len(N))].astype("i1").tobytes() + F.astype("<i4").tobytes()); json.dump(dict(corners=len(V), triangles=len(F)), open(os.path.join(out, name + ".json"), "w")); print(name + ":", len(V), "corners,", len(F), "triangles, from", V.min(0).round(2), "to", V.max(0).round(2))
