"""The sonar engine, called from Python. All the physics and the SLAM are in the C files; this file only passes arrays."""
import base64, ctypes as C, glob, json, os, shutil, subprocess, sys, zlib
import numpy as np

_here = os.path.dirname(os.path.abspath(__file__))
f, i, u32, fp = C.c_float, C.c_int, C.c_uint32, C.POINTER(C.c_float)
ROOT = os.path.dirname(_here); DATA = os.path.join(ROOT, "unity", "Assets", "StreamingAssets")   # what all three share: the engine, the sonars, the networks
SHEETS = json.load(open(os.path.join(DATA, "sonars.json"), encoding="utf-8"))["list"]   # written by make_sonars.py
DRIVERS = {s["id"]: s.get("driver", [0, 0, 0, -99, 0, 0, .5, 0, 0]) for s in SHEETS}       # what its driver does to the echoes, where that was measured
ARRAYS = {s["id"]: s["array"] for s in SHEETS}                    # how each receiver is built: see make_sonars.py
SONARS = {s["id"]: tuple(s["set"]) for s in SHEETS}   # kHz, field of view, vertical beam, tilt, beams, bins, r0, r1, beam width, range resolution, absorption dB/m, SNR dB, side lobes dB
LAYERS = ["sediment", "ripples", "rocks", "weed", "mussels", "specks", "scours"]
OBJECTS = ["", "tyre", "rov", "bicycle", "wheel", "barrel", "pot", "anchor", "block", "pipe", "dinghy", "boulder", "chain"]


def library():
    """The engine for this computer: built here if there is a compiler, with a name that says from which source, or else the one that came with Fondale."""
    src = sorted(glob.glob(os.path.join(ROOT, "src", "*.[ch]"))); mine = os.path.join(_here, "libsw_%08x.so" % zlib.crc32(b"".join(open(q, "rb").read() for q in src))); cc = sys.platform != "win32" and (os.environ.get("CC") or shutil.which("gcc") or shutil.which("cc") or shutil.which("clang"))
    for how in ["-march=native"], []:
        if cc and not os.path.exists(mine) and subprocess.call([cc, "-O3", *how, "-ffast-math", "-shared", "-fPIC", "-fvisibility=hidden", *[q for q in src if q.endswith(".c")], "-lm", "-o", mine + ".tmp"], stderr=subprocess.DEVNULL) == 0: os.replace(mine + ".tmp", mine)
    for q in mine, os.path.join(DATA, "native", {"win32": "fondale.dll", "darwin": "libfondale.dylib"}.get(sys.platform, "libfondale.so")):
        if os.path.exists(q): return q
    raise SystemExit("The sonar engine is missing, and there is no C compiler to build it. Linux: sudo apt install gcc. Mac: xcode-select --install")


def _load(path=None):
    L = C.CDLL(path or library())
    for name, args, res in [
        ("sw_world_new", [i, i, f], i), ("sw_layer", [i] + [f] * 8 + [u32], None), ("sw_object", [i] + [f] * 5 + [i], None), ("sw_object_radius", [i], f),
        ("sw_paste", [fp, fp, i, i, f, f, f, f, f, i], None), ("sw_h", [], fp), ("sw_mesh_clear", [], None), ("sw_mesh", [fp, C.POINTER(C.c_int32), i, f, f, i, u32], i), ("sw_mesh_skin", [f, f], None), ("sw_mesh_hollow", [f], None), ("sw_mesh_corner", [f, f], None), ("sw_beam", [f, f], None), ("sw_mesh_count", [i], i), ("sw_mu", [], C.POINTER(C.c_uint8)), ("sw_stones", [f, u32], None), ("sw_plants", [i], C.POINTER(C.c_uint8)), ("sw_plant", [i] + [f] * 6, None), ("sw_gas", [i, f], None), ("sw_faces", [f] * 5, None), ("sw_array", [f] * 6 + [fp], None), ("sw_set", [f] * 5 + [i, i, f], None), ("sw_shade", [f] * 4, None), ("sw_motes", [f] * 2, None), ("sw_twinkle", [f] * 3, None), ("sw_driver", [f] * 5, None), ("sw_counts", [fp, fp], None), ("sw_show", [fp, C.POINTER(C.c_uint8), i], None), ("sw_lab", [], C.POINTER(C.c_uint8)),
        ("sw_sonar", [f] * 4 + [i, i] + [f] * 7, None), ("sw_ping", [f] * 6 + [i], fp), ("sw_seed", [u32], None), ("sw_water", [f] * 5 + [u32], None), ("sw_murk", [f, u32], None), ("sw_time", [f], None), ("sw_track", [], fp),
        ("sw_boat", [fp, i, f, f, f, f, u32, f], i), ("sw_dive", [i, f, f, fp, i], None), ("sw_slam_reset", [f, f, f], None), ("sw_slam_ping", [fp] + [f] * 8, i), ("sw_slam_flush", [], None),
        ("sw_odo", [], fp), ("sw_drift", [f, f, u32], None), ("sw_truth", [f, f, f, f, fp, fp, C.POINTER(C.c_uint8)], None), ("sw_pose", [], fp), ("sw_nk", [], i), ("sw_kf", [i], fp), ("sw_kf_L", [i], fp), ("sw_kf_w", [i], fp), ("sw_kf_prepare", [i, i], None), ("sw_kf_h2", [i], fp), ("sw_kf_m2", [i], fp), ("sw_kf_p2", [i], fp), ("sw_kf_cf", [i], fp), ("sw_weights", [i, C.POINTER(C.c_uint16), i], fp),
        ("sw_view", [i, f, f, f, f, i, fp, fp], None), ("sw_corr", [i, i, f, f, f, i, fp, fp], None),
        ("sw_graph_reset", [], None), ("sw_kf_add", [fp, fp, fp], i), ("sw_paint", [f] * 6 + [u32], i), ("sw_find", [fp, f, f, fp, i], i), ("sw_find_pic", [fp, C.POINTER(C.c_uint8), i, i, f, fp, i], i), ("sw_fan2ground", [f] * 5 + [fp], None), ("sw_graph_eff", [i], f), ("sw_match", [i, i, f, f, f, f, f, i, fp], i), ("sw_gate", [i, fp], None), ("sw_graph_x", [i], fp), ("sw_graph_n", [i], i), ("sw_graph_nc", [i], i), ("sw_graph_tried", [i], i), ("sw_graph_c", [i, i], fp), ("sw_graph_add", [i, i, f], i), ("sw_graph_finish", [i], None), ("sw_cand", [i], fp), ("sw_ncand", [], i)]:
        g = getattr(L, name); g.argtypes = args; g.restype = res
    return L


L = _load()
arr = lambda p, *s: np.ctypeslib.as_array(p, s)
asf = lambda a: np.ascontiguousarray(a, np.float32).ctypes.data_as(fp)


SHAPE = (261, 440)   # beams and bins of the picture, always those of the sonar set last
BED = (0, 0, .025, 4.4)   # of the seabed built last: cells north and east, size of a cell, height of the surface over the zero of the seabed


def set_sonar(name="blueview900", **kw):
    global SHAPE; keys = ["khz", "fov", "vbeam", "tilt", "nb", "nr", "r0", "r1", "hbw", "pulse", "absorb", "snr", "side"]
    d = {**dict(zip(keys, SONARS.get(name, []))), **{k: v for k, v in kw.items() if k in keys}}
    if len(d) < len(keys): raise ValueError(f"There is no sonar called {name}. These there are: {', '.join(SONARS)}")
    L.sw_sonar(*[d[k] for k in keys]); a = kw.get("array", ARRAYS.get(name, [0] * 14)); L.sw_array(*a[:6], asf(a[6:])); d_ = kw.get("driver", DRIVERS.get(name, [0, 0, 0, -99, 0, 0, .5, 0, 0])); L.sw_driver(*d_[:3], d_[5], d_[8]); L.sw_shade(d_[6], d_[3], d_[7], .85); L.sw_beam(*(d_[9:11] if len(d_) > 10 else (0, 2))); SHAPE = (d["nb"], d["nr"]); turn(name, **(kw.get("knobs") or {})); return d


KNOBS = {s["id"]: s.get("knobs", []) for s in SHEETS}             # what can be turned on each sonar: gain, TVG slope, gamma and so on
def turn(name="blueview900", **to):
    """Turns the settings of a sonar: turn("oculus750", gamma=.5, gain=60), in the units of its own program. What is not named goes back to the value that the maker gives it. Returns all values."""
    e = dict(gain=0, tvg=0, gamma=1, low=0, bright=1, assist=0, smooth=1, sound=1); now = {}
    for q in KNOBS.get(name, []): v = now[q["k"]] = float(to.get(q["k"], q["v"])); e[q["k"]] = (v - q["at"]) * q["per"]
    L.sw_set(e["gain"], e["tvg"], e["gamma"], e["low"], e["bright"], int(round(e["assist"])), int(round(e["smooth"])), e["sound"]); return now


def world(spec):
    """Build the seabed described by a mission (see missions/), or open the folder that Blender made. Returns the grid size."""
    global BED; L.sw_faces(0, 0, 0, 0, 1)
    if "folder" in spec: w = load(spec["folder"]); BED = w["ny"], w["nx"], w["res"], w["depth"]; L.sw_murk(float(spec.get("water", w["murky"])), int(spec.get("seed", 1))); return w["nx"], w["ny"]
    res = spec.get("res", 0.025); w, h = spec["size"]; nx, ny = int(round(w / res)), int(round(h / res)); L.sw_world_new(nx, ny, res); seed = int(spec.get("seed", 1)); BED = ny, nx, res, spec.get("depth", 4) + .4
    q = spec.get("water", 0); L.sw_water(q.get("haze", -200), q.get("bubbles", -200), q.get("bubble_depth", .5), q.get("per_m3", 0), q.get("echo", -65), seed) if isinstance(q, dict) else L.sw_murk(q, seed)   # 0 clear to 1 very murky, or each part by itself
    for k, l in enumerate(spec["layers"]):
        if l["type"] == "map": L.sw_paste(asf(np.frombuffer(base64.b64decode(l["z"]), "<i2").astype(np.float32) / 100), None, l["n"], l["m"], l["cell"], l.get("x0", 0), l.get("y0", 0), 1, 1, 0); continue   # a depth map of your own, heights in cm
        p = list(l.get("p", [])) + [0] * 5; c = l.get("at", [0, 0, 0])
        if l["type"] == "learned": L.sw_paint(*c, (p[2] or 3.5) / 100, p[0], p[1], seed + 1000 * (k + 1)); continue
        L.sw_layer(LAYERS.index(l["type"]), *p[:5], *c, seed + 1000 * (k + 1))
    for k, o in enumerate(spec.get("objects", [])):
        L.sw_object(OBJECTS.index(o["type"]), o["x"], o["y"], np.radians(o.get("yaw", 0)), o.get("scale", 1), o.get("buried", 0.08), k)
    return nx, ny


def mesh(v, t, db=-12., grain=.0125, closed=True, seed=1, mirror=0., wave=.1, hollow=0.):
    """A thing of any shape: corners (n x 3, metres), triangles (m x 3, seen from outside against the clock), echo strength in dB, side of its echoing pieces in metres. mirror, wave: a smooth skin, how much of the sound pressure it sends back and how uneven it is (slope). hollow: metres to its far wall, where it is only a thin wall with water inside."""
    t = np.ascontiguousarray(t, np.int32); L.sw_mesh_skin(mirror, wave); L.sw_mesh_hollow(hollow); return L.sw_mesh(asf(v), t.ctypes.data_as(C.POINTER(C.c_int32)), len(t), db, grain, int(closed), seed)


def mission(f):
    """A mission file, from the web page or from the Unity app, which writes its points one after the other."""
    M = json.load(open(f)) if isinstance(f, str) else dict(f)
    if "track" in M and "path" not in M: M["path"] = np.array(M["track"], float).reshape(-1, 2).tolist()
    if "folder" in M and not os.path.isdir(M["folder"]): M["folder"] = os.path.join(ROOT, "worlds", os.path.basename(M["folder"].rstrip("/\\")))      # a mission from another computer, or from outside a container
    return M


def load(folder):
    """A seabed that Blender built: the maps of the bed, and every thing on it or above it."""
    w = json.load(open(os.path.join(folder, "world.json"))); nx, ny = w["nx"], w["ny"]; L.sw_world_new(nx, ny, w["res"]); L.sw_mesh_clear(); arr(L.sw_h(), ny, nx)[:] = np.fromfile(os.path.join(folder, "height.i16"), "<i2").reshape(ny, nx) / 1000.; arr(L.sw_mu(), ny, nx)[:] = np.fromfile(os.path.join(folder, "echo.u8"), "u1").reshape(ny, nx); L.sw_stones(w["stones_db"], w["seed"]); L.sw_faces(*w.get("faces", [0] * 5)); [L.sw_plant(int(q[0]), *q[1:]) for q in zip(*[iter(w.get("weed", []))] * 7)]; [L.sw_gas(int(k), g) for k, g in zip(w.get("weed", [])[::7], w.get("gas", []))]; q = os.path.join(folder, "plants.u8")
    if os.path.exists(q): tall, sort = np.fromfile(q, "u1").reshape(2, ny, nx); arr(L.sw_plants(0), ny, nx)[:] = tall; arr(L.sw_plants(1), ny, nx)[:] = sort
    b = open(os.path.join(folder, "things.bin"), "rb").read(); n = w["corners"]; V = np.frombuffer(b, "<f4", 3 * n).reshape(-1, 3); F = np.frombuffer(b, "<i4", 3 * w["triangles"], 20 * n).reshape(-1, 3)   # corners, then their colours and slopes for the app, then triangles
    for k, t in enumerate(w["things"]):
        if t["heard"]: mesh(V[t["v0"]:t["v0"] + t["nv"]], F[t["t0"]:t["t0"] + t["nt"]], t["db"], t["grain"], True, w["seed"] + k, t.get("mirror", 0.), t.get("wave", .1), t.get("hollow", 0.))
    return w


def ping(p, mode=0):
    nb, nr = SHAPE; return arr(L.sw_ping(*[float(v) for v in p], mode), nb, nr)


def counts(I):
    """what the driver hands over for the echoes of a ping: numbers like those of the real sonar"""
    o = np.empty(I.shape, np.float32); L.sw_counts(asf(I), o.ctypes.data_as(fp)); return o
def show(I, per=1):
    """8-bit picture of a ping, beams x ranges, as the app shows it"""
    o = np.empty((I.shape[0], I.shape[1] // per), np.uint8); L.sw_show(asf(I), o.ctypes.data_as(C.POINTER(C.c_uint8)), per); return o


def boat(xy, speed=0.8, depth=4.0, waves=0.1, err=1.0, seed=1, maxt=3000):
    xy = np.asarray(xy, np.float32); n = L.sw_boat(asf(xy), len(xy), speed, depth, waves, err, seed, maxt); return arr(L.sw_track(), n, 10).copy()


def sail(M, err=1.):
    """The track of a mission, of a boat or, with "auv": true, of an AUV. It keeps "over" metres above the bed; where "dive" gives points of the path a depth of their own (m, null or -1 for the others), it goes from depth to depth instead."""
    p = np.asarray(M["path"], float)[:, :2]; ny, nx, res, top = BED; bed = arr(L.sw_h(), ny, nx); keep = M.get("over", 3.); own = (list(M.get("dive") or []) + [None] * len(p))[:len(p)]
    z = [bed[int(np.clip(y / res, 0, ny - 1)), int(np.clip(x / res, 0, nx - 1))] + keep if d is None or d < 0 else top - d for (x, y), d in zip(p, own)]; L.sw_dive((2 if any(d is not None and d >= 0 for d in own) else 1) if M.get("auv") else 0, keep, top, asf(z), len(p))
    return boat(p, M.get("speed", .8), M.get("depth", 4), M.get("waves", .1), err, int(M.get("seed", 1)))


def run(track, every=10, seed=1, keep=False, on_ping=None):
    """Send the boat along its track: every so many steps (of 1/50 s) a ping, straight into the SLAM. Returns per-ping logs."""
    L.sw_seed(seed); k0 = track[0]; L.sw_slam_reset(k0[1], k0[2], k0[4]); log = []; pings = []
    cum = np.cumsum(track[:, 7]); last = 0.0
    for k in range(0, len(track), every):
        t = track[k]; L.sw_time(float(t[0])); I = L.sw_ping(*[float(v) for v in t[1:7]], 0); dy = float(cum[k] - last); last = float(cum[k])
        made = L.sw_slam_ping(I, every * 0.02, dy, float(t[8]), float(t[9]), float(t[1]), float(t[2]), float(t[4]), float(t[0]))
        o = arr(L.sw_odo(), 8); p = arr(L.sw_pose(), 4); log.append([t[0], *p, t[1], t[2], t[4], *o[:6], made])
        if keep: pings.append(arr(I, *SHAPE).copy())
        if on_ping: on_ping(k, I)
    L.sw_slam_flush(); return np.array(log, np.float32), pings


def keyframes():
    n = L.sw_nk(); H = np.array([arr(L.sw_kf(k), 12).copy() for k in range(n)]); return H, np.array([arr(L.sw_kf_L(k), 4, 56, 104).copy() for k in range(n)]), np.array([arr(L.sw_kf_w(k), 4, 56, 104).copy() for k in range(n)])


RULES = ["no closures", "similar heading", "any side", "any side, imagined"]
CAND = "i j x y a q1 q2 n z shift p r err aerr ang eff".split()


def close_loops(rules=(0, 1, 2, 3), budget=3, pmin=0.9, finish=True):
    """Feed the keyframes of the last run to one pose graph per closure rule. Returns poses, closures and every comparison made."""
    L.sw_graph_reset(); n = L.sw_nk(); cand = {m: [] for m in rules}
    for k in range(n):
        for m in rules:
            L.sw_graph_add(m, budget, pmin); cand[m] += [arr(L.sw_cand(q), 16).copy() for q in range(L.sw_ncand())]
    X, Cl = {}, {}
    for m in rules:
        if finish: L.sw_graph_finish(m)
        X[m] = arr(L.sw_graph_x(m), n, 3).copy(); Cl[m] = np.array([arr(L.sw_graph_c(m, q), 14).copy() for q in range(L.sw_graph_nc(m))]).reshape(-1, 14)
    return X, Cl, {m: np.array(c).reshape(-1, 16) for m, c in cand.items()}


def ate(est, tru):
    """Mean and RMS position error after the best rigid fit (no scale), as in the BRINA paper."""
    a, b = est[:, :2] - est[:, :2].mean(0), tru[:, :2] - tru[:, :2].mean(0); H = a.T @ b; th = np.arctan2(H[0, 1] - H[1, 0], H[0, 0] + H[1, 1]); R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    e = np.hypot(*(a @ R.T - b).T); return float(e.mean()), float(np.sqrt((e ** 2).mean()))


def weights(slot, path):
    a = np.fromfile(path, np.float16) if isinstance(path, str) else np.asarray(path, np.float16); L.sw_weights(slot, a.ctypes.data_as(C.POINTER(C.c_uint16)), len(a))
