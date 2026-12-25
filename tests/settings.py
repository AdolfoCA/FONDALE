"""Does every setting of the sonar do what it says? Checked on a flat floor of sand:   python tests/settings.py"""
import os, sys
import numpy as np
from math import gamma as G
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); from fondale import engine as E

N = 800
def floor(): E.L.sw_world_new(N, N, .025); E.L.sw_mesh_clear(); E.L.sw_stones(0, 1); E.L.sw_faces(0, 0, 0, 0, 1); E.arr(E.L.sw_h(), N, N)[:] = 0; E.arr(E.L.sw_mu(), N, N)[:] = int((-26 + 50) * 4); E.L.sw_water(-200, -200, .5, 0, -80, 1)
def numbers(name, seed=1, height=2., pings=6, **knobs):
    """what the sonar writes down over the floor, some pings from places of their own"""
    d = E.set_sonar(name, snr=60, knobs=knobs); out = []
    for k in range(pings): E.L.sw_seed(seed + k); out.append(E.counts(E.ping([10 + .3 * k, 10, height, .5 * k, 0, 0])).copy())
    return np.array(out), d["r0"] + (np.arange(d["nr"]) + .5) * (d["r1"] - d["r0"]) / d["nr"]
def even(A, R, a=4., b=7.): return A[:, 40:-40][:, :, (R > a) & (R < b)]
def contrast(g): return np.sqrt(G(1 + g) / G(1 + g / 2) ** 2 - 1)                                # of an even floor, when the sonar writes down (echo) ^ g


if __name__ == "__main__":
    floor(); line = lambda what, should, got, unit="": print(f"{what:58s} should be {should:7.3f}{unit}   is {got:7.3f}{unit}")
    a, R = numbers("oculus750", assist=0, gamma=1, gain=40); b, _ = numbers("oculus750", assist=0, gamma=1, gain=55); line("Oculus, gain 40 % to 55 %: louder by", 6, 20 * np.log10(np.median(even(b, R)) / np.median(even(a, R))), " dB")
    for g in (1, .8, .6, .4): a, R = numbers("oculus750", assist=0, gamma=g, gain=50); v = even(a, R).reshape(-1, len(R[(R > 4) & (R < 7)])); line(f"Oculus, gamma {g}: strength of the grain", contrast(g), float((v.std(0) / v.mean(0)).mean()))
    a, R = numbers("oculus750", assist=1, gamma=1, gain=90); c, _ = numbers("oculus750", assist=0, gamma=1, gain=90); line("Oculus, gain 90 %, with Gain Assist: numbers at the limit", 0, 100 * (np.sort(a, 1)[:, :-1] >= 255).mean(), " %"); print(f"{'':58s} and without it {100 * (c >= 255).mean():.1f} %")
    own, _ = numbers("blueview2250", gain=20, smooth=0, pings=12)
    for t in (1.1, 3.1): a, R = numbers("blueview2250", gain=20, tvg=t, smooth=0, pings=12); k = (R > 4) & (R < 7); q = 20 * np.log10(np.median(a, (0, 1))[k] / np.median(own, (0, 1))[k]); line(f"BlueView 2.25 MHz, TVG slope {t}: steeper than its own 2.1 by", t - 2.1, np.polyfit(R[k], q, 1)[0], " dB/m")
    w = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float) * .04; f = [[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]; E.mesh(w + [15, 11.5, 1.], f, db=30.); at = []      # a small thing in the water
    for c in (1500, 1560): a, R = numbers("oculus750", assist=0, gamma=1, gain=0, sound=c, pings=1); q = a[0].astype(float) ** 2 * (a[0] > .5 * a[0].max()); th = ((np.arange(q.shape[0]) + .5) / q.shape[0] - .5) * 130; at.append((float(q.sum(0) @ R / q.sum()), float(q.sum(1) @ th / q.sum())))
    line("Speed of sound set to 1560 instead of 1500: a small thing at", at[0][0] * 1.04, at[1][0], " m"); line("   and its bearing", np.degrees(np.arcsin(1.04 * np.sin(np.radians(at[0][1])))), at[1][1], " deg")
    a, R = numbers("oculus750"); print("Oculus as it comes: middle of the floor's numbers", np.median(even(a, R)), "of 255")
