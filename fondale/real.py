"""A recorded mission through the same front end: sonar and IMU in, keyframes and closures out, scored against your reference track."""
import numpy as np
from . import engine as E, bag as B


def attitude(t, w, a, still=None, tau=4.0):
    """Roll and pitch from gravity and gyro, heading change from the gyro. Axes: ahead, left, up. Bias from the first seconds at rest."""
    n = np.flatnonzero(t < t[0] + still) if still else np.arange(0); bias = np.median(w[n], 0) if len(n) > 50 and w[n].std(0).max() < .01 else np.zeros(3); w = w - bias; ro, pi = np.arctan2(a[:50, 1].mean(), a[:50, 2].mean()), np.arctan2(-a[:50, 0].mean(), np.hypot(a[:50, 1].mean(), a[:50, 2].mean())); y = 0.; out = np.zeros((len(t), 3))
    for k in range(len(t)):
        dt = min(max(t[k] - t[k - 1], 0), .1) if k else 0; p, q, r = w[k]; ro += dt * (p + np.sin(ro) * np.tan(pi) * q + np.cos(ro) * np.tan(pi) * r); pi += dt * (np.cos(ro) * q - np.sin(ro) * r); y += dt * (np.sin(ro) * q + np.cos(ro) * r) / np.cos(pi); g = dt / (tau + dt); g = g if abs(np.linalg.norm(a[k]) - 9.81) < .6 else g * .1; ro += g * (np.arctan2(a[k, 1], a[k, 2]) - ro); pi += g * (np.arctan2(-a[k, 0], np.hypot(a[k, 1], a[k, 2])) - pi); out[k] = ro, pi, y
    return out, bias


def reference(path, topic=None):
    """x y heading over time from a text file (t x y z qx qy qz qw, as SLAM tools write) or from a pose, odometry or GNSS topic in the bag."""
    if path.endswith((".txt", ".tum", ".csv")): d = np.loadtxt(path, delimiter="," if path.endswith(".csv") else None, comments="#", ndmin=2); t, x, y, q = d[:, 0], d[:, 1], d[:, 2], d[:, 4:8]; h = np.arctan2(2 * (q[:, 3] * q[:, 2] + q[:, 0] * q[:, 1]), 1 - 2 * (q[:, 1] ** 2 + q[:, 2] ** 2))
    else:
        r = np.array([B.read_pose(ty, b) for tp, ty, _, b in B.messages(path, [topic])]); len(r) or B.absent(path, topic, "--ref-topic, or give a text file with --ref"); t, x, y, h = r[:, 0], r[:, 1], r[:, 2], r[:, 4]
        if np.isnan(h).all(): la, lo = np.radians(x), np.radians(y); y = (la - la[0]) * 6371000.; x = (lo - lo[0]) * 6371000. * np.cos(la[0]); h = None
    if h is None: # heading of the track; needs a boat that moves ahead
        from scipy.ndimage import gaussian_filter1d
        k = max(1, int(2 / np.median(np.diff(t)))); h = np.arctan2(np.gradient(gaussian_filter1d(y, k)), np.gradient(gaussian_filter1d(x, k)))
    h = np.unwrap(h); return lambda s: np.array([np.interp(s, t, x), np.interp(s, t, y), np.interp(s, t, h)]), (t[0], t[-1])


def run(bag, ref=None, ref_topic=B.TRUTH, sonar=B.SONAR, imu=B.IMU, tilt=None, vbeam=20., rate=5., axes=("x", "y", "z"), still=8., start=0, end=1e9, energy=True, gamma=1., say=print):
    """axes: which IMU axis points ahead, left and up, for instance ("-y", "x", "z"). energy: picture holds amplitudes, so square them. gamma: the one set in the sonar, for recordings of 8 bits."""
    tilt = tilt or B.read_tilt(bag) or 30.; ax = lambda v: np.stack([(-1 if q[0] == "-" else 1) * v[:, "xyz".index(q[-1])] for q in axes], 1); T, W, A = [], [], []
    for _, _, _, b in B.messages(bag, [imu]): t, _, w, a = B.read_imu(b); T.append(t); W.append(w); A.append(a)
    T or B.absent(bag, imu, "--imu"); T = np.array(T); run.t0 = T[0]; att, bias = attitude(T, ax(np.array(W)), ax(np.array(A)), still); say(f"IMU: {len(T)} readings, gyro bias {np.degrees(bias).round(3)} deg/s"); rf, (r0, r1) = reference(ref or bag, ref_topic); last = -1; ready = False; cum0 = None; log = []; gyh = np.unwrap(att[:, 2]); seen = []
    for _, ty, tt, b in B.messages(bag, [sonar]):
        if not ty.endswith("ProjectedSonarImage"): raise SystemExit(f"{sonar} holds {ty}. This needs marine_acoustic_msgs/ProjectedSonarImage, which has the beam table.")
        s = B.read_sonar(b); t = s["t"] if s["t"] > 0 else tt; seen.append(t)
        if t < T[0] + start or t > T[0] + end or t < r0 or t > r1 or (last > 0 and t - last < .98 / rate): continue
        k = np.argsort(s["theta"])[::-1]; I = B.straight(s["img"].T[k], gamma); I = I * I if energy else I; th, rg = s["theta"][k], s["ranges"]; fb, fr = max(1, round(len(th) / 300)), max(1, round(len(rg) / 450)); nb, nr = len(th) // fb, len(rg) // fr; I = I[:nb * fb, :nr * fr].reshape(nb, fb, nr, fr).mean((1, 3)); I = np.ascontiguousarray(I / 65025., np.float32)
        if not ready and s["img"].dtype == np.uint8 and gamma == 1: say("This recording has 8 bits. If the sonar wrote them through a gamma, say it: an Oculus comes with --gamma 0.6")
        if not ready: dr = (rg[-1] - rg[0]) / (len(rg) - 1); E.L.sw_sonar(s["hz"] / 1000 or 900, float(np.degrees(th[0] - th[-1])) * nb / (nb - 1) * (nb - 1) / nb, vbeam, tilt, nb, nr, float(rg[0] - dr / 2), float(rg[0] - dr / 2 + nr * fr * dr), 1., .025, .3, 24, -26); p = rf(t); E.L.sw_drift(0, 0, 1); E.L.sw_slam_reset(*map(float, p)); ready = True; cum0 = np.interp(t, T, gyh); say(f"sonar: {len(th)} beams over {np.degrees(th[0] - th[-1]):.0f} deg, {len(rg)} ranges to {rg[-1]:.1f} m, looking {tilt:.0f} deg down")
        c = np.interp(t, T, gyh); ro, pi = np.interp(t, T, att[:, 0]), np.interp(t, T, att[:, 1]); p = rf(t); E.L.sw_slam_ping(E.asf(I), float(t - last) if last > 0 else 1 / rate, float(c - cum0), float(pi), float(ro), *map(float, p), float(t - T[0])); cum0 = c; last = t; o = E.arr(E.L.sw_odo(), 8); q = E.arr(E.L.sw_pose(), 4); log.append([t - T[0], *q, *p, o[4], o[3], pi, ro])
    seen or B.absent(bag, sonar, "--sonar")
    if not log: raise SystemExit(f"No ping falls inside both the IMU and the reference track. Seconds: sonar {seen[0]:.1f} to {seen[-1]:.1f}, IMU {T[0]:.1f} to {T[-1]:.1f}, reference {r0:.1f} to {r1:.1f}.")
    if E.L.sw_nk() >= 5000: say("Full at 5000 viewpoints, about 7 km: the rest was left out. Run it in parts with --start and --end.")
    E.L.sw_slam_flush(); return np.array(log)
