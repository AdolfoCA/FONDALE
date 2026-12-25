"""Random seabeds and random paths: the training ground."""
import numpy as np
from . import engine as E


def seabed(rng, size=(36, 36), objects=None, kinds=None):
    U = rng.uniform; has = lambda p: rng.random() < p
    la = [{"type": "sediment", "p": [U(-33, -20), U(3, 20), U(.3, 1.4), U(.5, 4), U(1.5, 5)]}]; base = la[0]["p"][0]
    k = kinds or [n for n, p in [("ripples", .22), ("scours", .25), ("rocks", .4), ("weed", .35), ("mussels", .2), ("specks", .5)] if has(p)]
    mid = lambda: [U(.2, .8) * size[0], U(.2, .8) * size[1], U(.2, .45) * min(size)] if has(.35) else [0, 0, 0]
    if "ripples" in k: la.append({"type": "ripples", "p": [U(.15, .6), U(1.5, 7), U(0, 180)], "at": mid()})
    if "scours" in k: la.append({"type": "scours", "p": [rng.integers(2, 10), U(12, 45), U(4, 15)]})
    if "rocks" in k: la.append({"type": "rocks", "p": [10 ** U(-1.1, .3), U(4, 9), U(12, 45), min(base + U(6, 14), -8)], "at": mid()})
    if "weed" in k: la.append({"type": "weed", "p": [U(.04, .4), U(8, 40), min(base + U(5, 13), -9), U(.8, 3)], "at": mid()})
    if "mussels" in k: la.append({"type": "mussels", "p": [U(.05, .35), U(3, 9), min(base + U(7, 14), -9), U(1.2, 3.5)], "at": mid()})
    if "specks" in k: la.append({"type": "specks", "p": [10 ** U(-1, .2), U(4, 9), min(base + U(7, 15), -8)]})
    n = rng.integers(0, 9) if objects is None else objects
    ob = [{"type": E.OBJECTS[rng.integers(1, len(E.OBJECTS))], "x": U(.12, .88) * size[0], "y": U(.12, .88) * size[1], "yaw": U(0, 360), "scale": U(.85, 1.15), "buried": U(0, .35)} for _ in range(n)]
    return {"size": list(size), "seed": int(rng.integers(1, 1 << 30)), "layers": la, "objects": ob}


def wander(rng, size, length, margin=5, leg=(8, 20)):
    p = [np.array([rng.uniform(margin, size[0] - margin), rng.uniform(margin, size[1] - margin)])]; L = 0
    while L < length:
        for _ in range(60):
            q = np.array([rng.uniform(margin, size[0] - margin), rng.uniform(margin, size[1] - margin)]); d = np.hypot(*(q - p[-1]))
            if leg[0] < d < leg[1]: break
        L += d; p.append(q)
    return np.array(p)


def lawnmower(x0, y0, length, gap, n, cross=0):
    p = []
    for k in range(n): p += [(x0, y0 + k * gap), (x0 + length, y0 + k * gap)][:: 1 if k % 2 == 0 else -1]
    if cross: s = p[-1]; xc = x0 + length * cross; p += [(xc, s[1]), (xc, y0)]
    return np.array(p, float)


def random_sonar(rng):
    n = rng.choice(["blueview900", "blueview900", "blueview2250", "oculus750"]); r1 = rng.uniform(8, 11.5) if n != "blueview2250" else rng.uniform(7, 9)
    return dict(name=str(n), r1=float(r1), tilt=float(rng.uniform(22, 33) if n != "oculus750" else rng.uniform(18, 26)), snr=float(rng.uniform(16, 30)))
