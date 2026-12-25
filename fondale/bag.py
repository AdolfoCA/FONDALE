"""ROS 2 bags: write a simulated mission as the Otter would have recorded it, and read a recorded one. Needs only the mcap package."""
import struct, sqlite3, io, os
import numpy as np

SONAR, IMU, TRUTH, DEPTH = "/blueview_message_polar", "/ouster/imu", "/ground_truth/odom", "/depth"   # the depth, in metres below the surface, only from an AUV
HEAD = "std_msgs/Header header\n"
_H = "MSG: std_msgs/Header\nbuiltin_interfaces/Time stamp\nstring frame_id"; _T = "MSG: builtin_interfaces/Time\nint32 sec\nuint32 nanosec"; _V = "MSG: geometry_msgs/Vector3\nfloat64 x\nfloat64 y\nfloat64 z"; _Q = "MSG: geometry_msgs/Quaternion\nfloat64 x\nfloat64 y\nfloat64 z\nfloat64 w"; _P = "MSG: geometry_msgs/Point\nfloat64 x\nfloat64 y\nfloat64 z"
_s = "\n" + "=" * 80 + "\n"
DEFS = {
    "std_msgs/msg/Float64": "float64 data\n",
    "marine_acoustic_msgs/msg/ProjectedSonarImage": _s.join([HEAD + "marine_acoustic_msgs/PingInfo ping_info\ngeometry_msgs/Vector3[] beam_directions\nfloat32[] ranges\nmarine_acoustic_msgs/SonarImageData image", _H, _T, "MSG: marine_acoustic_msgs/PingInfo\nfloat32 frequency\nfloat32 sound_speed\nfloat32[] tx_beamwidths\nfloat32[] rx_beamwidths", _V,
        "MSG: marine_acoustic_msgs/SonarImageData\nbool is_bigendian\nuint32 DTYPE_UINT8=0\nuint32 DTYPE_INT8=1\nuint32 DTYPE_UINT16=2\nuint32 DTYPE_INT16=3\nuint32 DTYPE_UINT32=4\nuint32 DTYPE_INT32=5\nuint32 DTYPE_UINT64=6\nuint32 DTYPE_INT64=7\nuint32 DTYPE_FLOAT32=8\nuint32 DTYPE_FLOAT64=9\nuint32 dtype\nuint32 beam_count\nuint8[] data"]),
    "sensor_msgs/msg/Imu": _s.join([HEAD + "geometry_msgs/Quaternion orientation\nfloat64[9] orientation_covariance\ngeometry_msgs/Vector3 angular_velocity\nfloat64[9] angular_velocity_covariance\ngeometry_msgs/Vector3 linear_acceleration\nfloat64[9] linear_acceleration_covariance", _H, _T, _Q, _V]),
    "nav_msgs/msg/Odometry": _s.join([HEAD + "string child_frame_id\ngeometry_msgs/PoseWithCovariance pose\ngeometry_msgs/TwistWithCovariance twist", _H, _T, "MSG: geometry_msgs/PoseWithCovariance\ngeometry_msgs/Pose pose\nfloat64[36] covariance", "MSG: geometry_msgs/Pose\ngeometry_msgs/Point position\ngeometry_msgs/Quaternion orientation", _P, _Q, "MSG: geometry_msgs/TwistWithCovariance\ngeometry_msgs/Twist twist\nfloat64[36] covariance", "MSG: geometry_msgs/Twist\ngeometry_msgs/Vector3 linear\ngeometry_msgs/Vector3 angular", _V]),
    "tf2_msgs/msg/TFMessage": _s.join(["geometry_msgs/TransformStamped[] transforms", "MSG: geometry_msgs/TransformStamped\nstd_msgs/Header header\nstring child_frame_id\ngeometry_msgs/Transform transform", _H, _T, "MSG: geometry_msgs/Transform\ngeometry_msgs/Vector3 translation\ngeometry_msgs/Quaternion rotation", _V, _Q]),
}


class Out:  # the ROS 2 wire format (CDR, little endian)
    def __init__(s): s.b = bytearray()
    def al(s, n): s.b += b"\0" * (-len(s.b) % n); return s
    def p(s, f, *v): s.al(struct.calcsize(f[-1])); s.b += struct.pack("<" + f, *v); return s
    def s(s, t): t = t.encode() + b"\0"; s.p("I", len(t)); s.b += t; return s
    def a(s, x, dt, count=True):
        x = np.ascontiguousarray(x, dt)
        if count: s.p("I", x.size)
        if x.size: s.al(x.itemsize); s.b += x.tobytes()
        return s
    def head(s, t, frame): n = int(round(t * 1e9)); return s.p("i", n // 10 ** 9).p("I", n % 10 ** 9).s(frame)
    def done(s): return b"\0\1\0\0" + bytes(s.b)


class In:
    def __init__(s, b): s.b, s.o = memoryview(b)[4:], 0; s.e = "<" if b[1] & 1 else ">"
    def al(s, n): s.o += -s.o % n
    def p(s, c): n = struct.calcsize(c); s.al(n); v = struct.unpack_from(s.e + c, s.b, s.o)[0]; s.o += n; return v
    def s(s): n = s.p("I"); v = bytes(s.b[s.o:s.o + n - 1]).decode("utf-8", "replace"); s.o += n; return v
    def a(s, dt, n=None):
        n = s.p("I") if n is None else n; dt = np.dtype(dt).newbyteorder(s.e)
        if not n: return np.zeros(0, dt)
        s.al(dt.itemsize); v = np.frombuffer(s.b, dt, n, s.o); s.o += n * dt.itemsize; return v
    def head(s): t = s.p("i") + s.p("I") * 1e-9; return t, s.s()


def sonar_msg(t, img, bearing, ranges, khz, c=1500.0, frame="blueview_sonar", vb=20., hb=1.):
    """img: beams x bins, 8 or 16 bit; bearing: radians, positive to the left. Written left beam first, rows are ranges."""
    k = np.argsort(-bearing); th = -bearing[k]; o = Out().head(t, frame).p("f", khz * 1000.).p("f", c).a([np.radians(vb)], np.float32).a([np.radians(hb)], np.float32)
    d = np.stack([np.zeros_like(th), np.sin(th), np.cos(th)], 1); o.p("I", len(th)); o.al(8); o.b += d.astype(np.float64).tobytes(); o.a(ranges, np.float32); return o.p("?", False).p("I", 2 if img.dtype == np.uint16 else 0).p("I", len(th)).a(np.frombuffer(img[k].T.tobytes(), np.uint8), np.uint8).done()


def imu_msg(t, q, w, a, frame="os_imu"): return Out().head(t, frame).a(q, np.float64, False).a(np.diag([1e-5] * 3), np.float64, False).a(w, np.float64, False).a(np.diag([1e-6] * 3), np.float64, False).a(a, np.float64, False).a(np.diag([1e-3] * 3), np.float64, False).done()
def odom_msg(t, p, q, frame="map", child="base_link"): return Out().head(t, frame).s(child).a(p, np.float64, False).a(q, np.float64, False).a(np.zeros(36), np.float64, False).a(np.zeros(6), np.float64, False).a(np.zeros(36), np.float64, False).done()


def float_msg(v): return Out().a([v], np.float64, False).done()
def clock_msg(t): n = int(round(t * 1e9)); return Out().p("i", n // 10 ** 9).p("I", n % 10 ** 9).done()
def image_msg(t, img, frame="blueview_sonar"): h, w = img.shape; return Out().head(t, frame).p("I", h).p("I", w).s("mono8").p("B", 0).p("I", w).a(img, np.uint8).done()


def tf_msg(t, items):
    o = Out().p("I", len(items))
    for parent, child, p, q in items: o.head(t, parent).s(child).a(p, np.float64, False).a(q, np.float64, False)
    return o.done()


class Bag:
    """Writes an .mcap that `ros2 bag play file.mcap -s mcap` accepts."""
    QOS = '- history: 3\n  depth: 1\n  reliability: 1\n  durability: 1\n  deadline:\n    sec: 9223372036\n    nsec: 854775807\n  lifespan:\n    sec: 9223372036\n    nsec: 854775807\n  liveliness: 1\n  liveliness_lease_duration:\n    sec: 9223372036\n    nsec: 854775807\n  avoid_ros_namespace_conventions: false'
    def __init__(s, path):
        from mcap.writer import Writer, CompressionType
        s.f = open(path, "wb"); s.w = Writer(s.f, compression=CompressionType.ZSTD); s.w.start(profile="ros2", library="fondale"); s.ch, s.n = {}, {}
    def put(s, topic, typ, t, data):
        if topic not in s.ch: sid = s.w.register_schema(typ, "ros2msg", DEFS[typ].encode()); s.ch[topic] = s.w.register_channel(topic, "cdr", sid, {"offered_qos_profiles": s.QOS if topic == "/tf_static" else ""}); s.n[topic] = 0
        n = int(round(t * 1e9)); s.w.add_message(s.ch[topic], n, data, n, s.n[topic]); s.n[topic] += 1
    def close(s): s.w.finish(); s.f.close()


def messages(path, topics=None):
    """Every message as (topic, type, time, bytes) from an .mcap file, a .db3 file or a bag folder."""
    files = [path] if os.path.isfile(path) else sorted(os.path.join(path, q) for q in os.listdir(path) if q.endswith((".mcap", ".db3")))
    for fn in files:
        if fn.endswith(".db3"):
            db = sqlite3.connect(f"file:{fn}?mode=ro", uri=True); tp = {i: (n, t) for i, n, t in db.execute("select id,name,type from topics")}
            for i, t, d in db.execute("select topic_id,timestamp,data from messages order by timestamp"):
                if topics is None or tp[i][0] in topics: yield (*tp[i], t * 1e-9, d)
        else:
            from mcap.reader import make_reader
            with open(fn, "rb") as f:
                for sc, ch, m in make_reader(f).iter_messages(topics=topics): yield ch.topic, sc.name, m.log_time * 1e-9, m.data


def absent(path, topic, flag):
    """Stops with the list of what the bag does hold."""
    from mcap.reader import make_reader
    T = {}
    for fn in [path] if os.path.isfile(path) else [os.path.join(path, q) for q in os.listdir(path)]:
        if fn.endswith(".db3"): T.update(sqlite3.connect(f"file:{fn}?mode=ro", uri=True).execute("select name,type from topics"))
        elif fn.endswith(".mcap"): c = make_reader(open(fn, "rb")).get_summary(); T.update({q.topic: c.schemas[q.schema_id].name for q in c.channels.values()} if c else {})
    raise SystemExit(f"Nothing on {topic}. This bag has:\n" + "\n".join(f"  {n}  {t}" for n, t in sorted(T.items())) + f"\nName the right topic with {flag}.")


def read_sonar(b):
    r = In(b); t, frame = r.head(); f = r.p("f"); c = r.p("f"); r.a(np.float32); r.a(np.float32); n = r.p("I"); d = r.a(np.float64, 3 * n).reshape(-1, 3) if n else np.zeros((0, 3)); rg = r.a(np.float32); r.p("?"); dt = r.p("I"); nb = r.p("I"); raw = r.a(np.uint8)
    img = np.frombuffer(raw.tobytes(), [np.uint8, np.int8, np.uint16, np.int16, np.uint32, np.int32, np.uint64, np.int64, np.float32, np.float64][dt]).reshape(-1, nb); return dict(t=t, frame=frame, hz=f, c=c, theta=np.arctan2(d[:, 1], d[:, 2]), ranges=rg.astype(float), img=img)   # rows are ranges; theta positive to the right


def straight(img, gamma=1.):
    """The echo's amplitude from the numbers of a sonar that writes 8 bits through a gamma, as an Oculus does (0.6 as it comes): number = 255 (amplitude / full)^gamma."""
    I = img.astype(np.float32); return I if gamma == 1 else 255 * (I / 255) ** (1 / gamma)


def read_imu(b): r = In(b); t, _ = r.head(); q = r.a(np.float64, 4); r.a(np.float64, 9); w = r.a(np.float64, 3); r.a(np.float64, 9); a = r.a(np.float64, 3); return t, np.array(q), np.array(w), np.array(a)


def read_tilt(path):
    """How far down the sonar looks, in degrees, if the bag says how it is mounted."""
    for _, _, _, b in messages(path, ["/tf_static"]):
        r = In(b)
        for _ in range(r.p("I")):
            r.head(); child = r.s(); v = r.a(np.float64, 7)
            if child == "blueview_sonar": return float(np.degrees(2 * np.arctan2(v[4], v[6])))


def read_pose(typ, b):
    r = In(b); t, _ = r.head()
    if typ.endswith("Odometry"): r.s(); v = r.a(np.float64, 7); return t, *v[:3], np.arctan2(2 * (v[6] * v[5] + v[3] * v[4]), 1 - 2 * (v[4] ** 2 + v[5] ** 2))
    if typ.endswith(("PoseStamped", "PoseWithCovarianceStamped")): v = r.a(np.float64, 7); return t, *v[:3], np.arctan2(2 * (v[6] * v[5] + v[3] * v[4]), 1 - 2 * (v[4] ** 2 + v[5] ** 2))
    if typ.endswith("NavSatFix"): r.p("b"); r.p("H"); la, lo, al = r.a(np.float64, 3); return t, la, lo, al, np.nan
    raise ValueError("no reader for " + typ)
