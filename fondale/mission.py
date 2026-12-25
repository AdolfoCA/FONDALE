"""From a mission file (copied from the app) to a ROS 2 bag."""
import json, numpy as np
from . import engine as E, bag as B


def quat(yaw, pitch, roll):
    cy, sy, cp, sp, cr, sr = np.cos(yaw / 2), np.sin(yaw / 2), np.cos(pitch / 2), np.sin(pitch / 2), np.cos(roll / 2), np.sin(roll / 2); return np.array([sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy])


def rot(q): x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Stream:
    """A mission, message by message in the order of time, for a bag or for a ROS 2 that is running (live.py).
    still: seconds at rest before the boat moves, so that the gyro bias can be measured. gyro_bias in degrees a second (one sigma). bits: 16 gives the numbers that the sonar's own driver hands over, as measured for the BlueViews; 8 gives numbers from 0 to 255, as an Oculus sends them, with its gain and gamma; also for programs that take no 16-bit pictures. steer: a function that gives the wanted speed ahead, turn to the left and speed upwards (m/s, rad/s, m/s); then the boat follows it and not the path."""
    def __init__(s, mission, hz=10, beams=None, bins=None, still=10.0, t0=1.7e9, gyro_bias=0.01, bits=None, steer=None):
        s.M = M = E.mission(mission); s.hz, s.t0, s.bits, s.steer = hz, t0, bits, steer; s.name = None; s.set(sonar=M.get("sonar", "blueview900"), beams=beams, ranges=bins, tune=M.get("tune", {}), **(M.get("knobs") or {})); E.world(M); s.seed = int(M.get("seed", 1)); s.rng = np.random.default_rng(s.seed); T = E.sail(M, 0)
        hold = np.repeat(T[:1], int(still / .02), 0); hold[:, 0] = np.arange(len(hold)) * .02; T = T.copy(); T[:, 0] += still; T = np.concatenate([hold, T]).astype(float); T[:, 4] = np.unwrap(T[:, 4])
        from scipy.interpolate import make_interp_spline
        from scipy.ndimage import gaussian_filter1d
        T[:, 1:7] = gaussian_filter1d(T[:, 1:7], 4, axis=0); s.way = make_interp_spline(T[:, 0], T[:, 1:7], 5); s.end = T[-1, 0] - .1; s.gb = np.radians(gyro_bias) * s.rng.normal(size=3); s.ab = .02 * s.rng.normal(size=3); s.pings = 0; s.gain = None

    def set(s, sonar=None, beams=None, ranges=None, range_min=None, range_max=None, tilt=None, tune=None, **knobs):
        """Changes the sonar, from the next ping on: another one by its name, its beams and ranges, how near and far it looks (m), how far down (degrees), and all that can be turned on it (gain, tvg, gamma ...)."""
        if sonar and sonar != s.name:
            if sonar not in E.SONARS: raise ValueError(f"There is no sonar called {sonar}. These there are: {', '.join(E.SONARS)}")
            s.tune = {k: v for k, v in getattr(s, "tune", {}).items() if k == "tilt"}; s.name, s.knobs, s.beams, s.ranges, s.gain = sonar, {}, None, None, None
        can = {q["k"]: q for q in E.KNOBS[s.name]}; bad = [k for k in knobs if k not in can] or [k for k, v in knobs.items() if not can[k]["min"] <= v <= can[k]["max"]]
        if bad: raise ValueError(f"{s.name} has no {bad[0]}. It has: {', '.join(can)}" if bad[0] not in can else f"{bad[0]} goes from {can[bad[0]]['min']:g} to {can[bad[0]]['max']:g} {can[bad[0]]['unit']}")
        t = {**s.tune, **(tune or {}), **{k: v for k, v in dict(r0=range_min, r1=range_max, tilt=tilt).items() if v is not None}}; g = {**dict(zip(("r0", "r1"), E.SONARS[s.name][6:8])), **t}; full = E.DRIVERS.get(s.name, [0])[0] > 0      # full: its numbers have 16 bits
        if not 0 < g["r0"] < g["r1"]: raise ValueError("range_max has to be more than range_min, and both more than 0")
        s.tune, s.beams, s.ranges = t, beams or s.beams, ranges or s.ranges; s.knobs.update(knobs); s.deep = s.bits or (16 if full else 8); nb = s.beams or min(768 if s.deep == 16 else 512, next((q["beams"] for q in E.SHEETS if q["id"] == s.name), t.get("nb", 512))); nr = s.ranges or (round((g["r1"] - g["r0"]) / E.DRIVERS[s.name][4]) if s.deep == 16 else 600)
        s.d = d = E.set_sonar(s.name, **{**t, "nb": nb, "nr": nr}, knobs=s.knobs); s.auto = s.deep == 8 and full; s.bear = np.linspace(-.5, .5, nb) * np.radians(d["fov"]); s.rg = d["r0"] + (np.arange(nr) + .5) * (d["r1"] - d["r0"]) / nr; return s

    def mount(s, t): a = np.radians(s.d["tilt"]) / 2; return "/tf_static", "tf2_msgs/msg/TFMessage", t, B.tf_msg(t, [("base_link", "os_imu", [0, 0, .42], [0, 0, 0, 1]), ("base_link", "blueview_sonar", [0, 0, 0], [0, np.sin(a), 0, np.cos(a)])])

    def poses(s):
        """time, place and angles, their speed, their acceleration, 100 times a second"""
        if not s.steer:
            for t in np.arange(0, s.end, .01): yield t, s.way(t), s.way(t, 1), s.way(t, 2)
            return
        P = s.way(0.).copy(); u = np.zeros(3); t = 0.; ny, nx, res, top = E.BED; w = float(s.M.get("waves", .1)); f = 2 * np.pi * np.array([.31, .43, .57]); a = np.array([[.5, .3, .2]] * 3) * np.array([.5 * w, .35 * w, .5 * w])[:, None]; ph = s.rng.uniform(0, 6.28, (3, 3)); z0 = P[2]      # height, pitch and roll in the waves: three swings each
        while True:
            c = np.asarray(s.steer(), float); du = (c - u) / np.array([1.5, .6, 1.]); u = u + .01 * du; y = P[3]; h = np.array([np.cos(y), np.sin(y)]); s1, c1 = np.sin(f * t + ph), np.cos(f * t + ph); z0 = float(np.clip(z0 + .01 * u[2], .5, top - .1)) if s.M.get("auv") else z0; W, dW, ddW = [(a * q).sum(1) for q in (s1, f * c1, -f * f * s1)]
            P[:2] = np.clip(P[:2] + .01 * u[0] * h, 1, [nx * res - 1, ny * res - 1]); P[3] += .01 * u[1]; P[2] = z0 + W[0]; P[4:6] = W[1:]; yield t, P.copy(), np.array([*(u[0] * h), u[2] + dW[0], u[1], *dW[1:]]), np.array([*(du[0] * h + u[0] * u[1] * np.array([-h[1], h[0]])), ddW[0], 0, 0, 0]); t += .01

    def __iter__(s):
        E.L.sw_seed(s.seed); yield s.mount(s.t0); r = s.rng; due = 0.
        for k, (t, P, V, A) in enumerate(s.poses()):
            x, y, z, yaw, pi, ro = P; vy, vp, vr = V[3:]; om = np.array([vr - vy * np.sin(pi), vp * np.cos(ro) + vy * np.cos(pi) * np.sin(ro), -vp * np.sin(ro) + vy * np.cos(pi) * np.cos(ro)]); q = quat(yaw, pi, ro); f = rot(q).T @ (A[:3] + [0, 0, 9.81]); T = s.t0 + t; yield B.IMU, "sensor_msgs/msg/Imu", T, B.imu_msg(T, q, om + s.gb + 1.5e-3 * r.normal(size=3), f + s.ab + .02 * r.normal(size=3))
            if k % 10 == 0 and s.M.get("auv"): yield B.DEPTH, "std_msgs/msg/Float64", T, B.float_msg(E.BED[3] - z + .01 * r.normal())
            if k % getattr(s, "pose_every", 10) == 0: yield B.TRUTH, "nav_msgs/msg/Odometry", T, B.odom_msg(T, [x, y, z], q)
            if t >= due - 1e-6: due += 1 / s.hz; E.L.sw_time(t); I = E.ping([x, y, z, yaw, pi, ro]); a = E.counts(I); s.seen = E.show(I), s.bear, s.rg; s.gain = s.gain or (200 / np.percentile(a, 99.5) if s.auto else 1); s.pings += 1; yield B.SONAR, "marine_acoustic_msgs/msg/ProjectedSonarImage", T + .001, B.sonar_msg(T, np.clip(a * s.gain + .5, 0, 65535 if s.deep == 16 else 255).astype(np.uint16 if s.deep == 16 else np.uint8), s.bear, s.rg, s.d["khz"])


def write(mission, out, say=print, **how):
    s = Stream(mission, **how); w = B.Bag(out); n = 0
    for topic, kind, t, data in s:
        w.put(topic, kind, t, data)
        if topic == B.SONAR and s.pings % 500 == 0: say(f"{s.pings} pings, {t - s.t0:.0f} of {s.end:.0f} s")
    w.close(); return dict(pings=s.pings, seconds=float(s.end), beams=len(s.bear), bins=len(s.rg))
