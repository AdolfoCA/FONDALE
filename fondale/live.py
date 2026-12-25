"""A mission inside a ROS 2 that is running. Run it in a terminal where ROS 2 works:  python3 -m fondale live missions/NAME.json
With a configuration file (python3 -m fondale launch FILE) the ROS 2 domain, the namespace, the names of the topics and their rates come from its part ros2.
Topics: the same as in a bag, and /clock, /tf and /fondale/picture (the sonar picture as the app shows it). Every setting of the sonar is a parameter of the node /fondale and can be changed at any time, by hand or by your own program; it holds from the next ping on. Services: /fondale/start, /fondale/stop, /fondale/restart."""
import copy, json, os, time, types
import numpy as np
from . import engine as E, mission as M, bag as B


def fan(s, width=640):
    """the last ping as the app shows it: ahead is up, black outside of the fan"""
    P, b, r = s.seen; key = P.shape, r[0], r[-1], b[-1]
    if getattr(s, "map", [None])[0] != key: R = r[-1]; X = R * np.sin(min(b[-1], np.pi / 2)); h = int(width * R / (2 * X)); y, x = np.linspace(R, 0, h)[:, None], np.linspace(-X, X, width)[None]; i = np.round((np.arctan2(-x, y) - b[0]) / (b[1] - b[0])).astype(int); j = np.round((np.hypot(x, y) - r[0]) / (R - r[0]) * (P.shape[1] - 1)).astype(int); s.map = key, (i < 0) | (i >= P.shape[0]) | (j < 0) | (j >= P.shape[1]), np.clip(i, 0, P.shape[0] - 1), np.clip(j, 0, P.shape[1] - 1)
    _, out, i, j = s.map; Q = P[i, j]; Q[out] = 0; return Q


def main(a):
    """python3 -m fondale live MISSION: the ROS 2 of this terminal as it is, or what the app hands over with --ros"""
    from . import config as C
    c = copy.deepcopy(C.DEFAULT); c["sonar"].update(ping_rate=a.hz, beams=a.beams, ranges=a.bins, bits=a.bits); c["path"]["still"] = a.still; c["ros2"].update(time_factor=a.rate, steer=a.steer, wait_for_start=a.wait, domain_id=int(os.environ.get("ROS_DOMAIN_ID") or 0))
    if a.ros: q = json.load(open(a.ros)); c["sonar"]["ping_rate"] = float(q.pop("ping_rate", a.hz)); c["ros2"] = C.fill(q, C.DEFAULT["ros2"], "ros2."); os.environ.update(C.network(c["ros2"], {}))
    run(a.mission, c)


def run(mission, c):
    """mission: a file or a dictionary; c: a whole configuration (config.py). The environment for ROS 2 has to be set before this is called."""
    ros, so = c["ros2"], c["sonar"]; ns = ros["namespace"].rstrip("/"); t_ = ros["topics"]; a = types.SimpleNamespace(mission=mission, hz=float(so["ping_rate"]), rate=float(ros["time_factor"]), beams=so["beams"], bins=so["ranges"], bits=so["bits"], still=c["path"]["still"], steer=ros["steer"], wait=ros["wait_for_start"])
    NAMES = {B.SONAR: ns + t_["sonar"], B.IMU: ns + t_["imu"], B.TRUTH: ns + t_["pose"], B.DEPTH: ns + t_["depth"], "/fondale/picture": ns + t_["picture"]}; imu_every = max(1, round(100 / ros["imu_rate"])); app = bool(os.environ.get("FONDALE_APP"))
    try:
        import rclpy
        from geometry_msgs.msg import Twist
        from rcl_interfaces.msg import FloatingPointRange, ParameterDescriptor, SetParametersResult
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from rosidl_runtime_py.utilities import get_message
        from std_srvs.srv import Trigger
    except ImportError as e: raise SystemExit(f"ROS 2 is not here ({e}). Open a terminal where `ros2 topic list` works, for instance inside your container, and run this again.")
    rclpy.init(); node = rclpy.create_node("fondale", namespace=ns or None); say = (lambda t: print("SAY " + t, flush=True)) if app else node.get_logger().info; keep = QoSProfile(depth=int(ros["depth"]), reliability=ReliabilityPolicy.RELIABLE if ros["reliability"] == "reliable" else ReliabilityPolicy.BEST_EFFORT); want = np.zeros(3); go = dict(run=not a.wait, again=False, fresh=False, rate=a.rate, hz=a.hz)
    new = lambda: M.Stream(a.mission, hz=go["hz"], beams=a.beams, bins=a.bins, still=0 if a.steer else a.still, bits=a.bits, t0=1.7e9, steer=(lambda: want) if a.steer else None); s = new(); s.pose_every = max(1, round(100 / ros["pose_rate"]))
    a.steer and node.create_subscription(Twist, "/cmd_vel", lambda m: want.__setitem__(slice(None), [m.linear.x, m.angular.z, m.linear.z]), 10)

    # the settings as parameters
    def now(): d = s.d; return dict(range_min=(d["r0"], .1, 50, "m"), range_max=(d["r1"], 1, 300, "m"), tilt=(d["tilt"], -90, 90, "degrees down"), beams=(d["nb"], 16, 2048, ""), ranges=(d["nr"], 50, 4096, "steps of range"), ping_rate=(go["hz"], .1, 50, "a second"), rate=(go["rate"], 0, 100, "1: real time, 0: as fast as it goes"), **{q["k"]: (s.knobs.get(q["k"], q["v"]), q["min"], q["max"], f"{q['unit']}  {q['name']}: {q['say']}") for q in E.KNOBS[s.name]})
    def declare():
        node.has_parameter("sonar") or node.declare_parameter("sonar", s.name, ParameterDescriptor(description="One of: " + ", ".join(E.SONARS)))
        for k in [k for k in node._parameters if k not in (*now(), "sonar", "use_sim_time")]: node.undeclare_parameter(k)
        for k, (v, lo, hi, what) in now().items(): node.has_parameter(k) and node.undeclare_parameter(k); node.declare_parameter(k, float(v), ParameterDescriptor(description=what, dynamic_typing=True, floating_point_range=[FloatingPointRange(from_value=float(lo), to_value=float(hi), step=0.)]))
    def change(P):
        to = {p.name: p.value for p in P if p.name != "use_sim_time"}
        if go["fresh"] is None: return SetParametersResult(successful=True)      # our own words
        try:
            for k in ("rate", "ping_rate"):
                if k in to: v = float(to.pop(k)); go["hz" if k == "ping_rate" else "rate"] = v; s.hz = go["hz"]
            to and s.set(**{k: int(v) if k in ("beams", "ranges") else v for k, v in to.items()}); go["fresh"] = go["fresh"] or "sonar" in to or bool({"range_min", "range_max", "tilt"} & set(to)); say("changed: " + ", ".join(f"{p.name} = {p.value}" for p in P)); return SetParametersResult(successful=True)
        except (ValueError, TypeError) as e: return SetParametersResult(successful=False, reason=str(e))
    declare(); node.add_on_set_parameters_callback(change)

    # start, stop, restart
    def service(name, do, words): node.create_service(Trigger, f"~/{name}", lambda q, r: (do(), setattr(r, "success", True), setattr(r, "message", words), r)[-1])
    service("start", lambda: go.update(run=True), "The mission runs."); service("stop", lambda: go.update(run=False), "Stopped. The clock stands still; start goes on from here."); service("restart", lambda: go.update(again=True, run=True), "From the beginning.")

    pubs = {}; late = 0.; count = [0, time.monotonic()]; lack = []
    def send(topic, kind, data):
        topic = NAMES.get(topic, topic)
        if topic not in pubs:
            try: pubs[topic] = node.create_publisher(get_message(kind), topic, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL) if topic == "/tf_static" else keep)
            except (ModuleNotFoundError, AttributeError): pubs[topic] = None; lack.append(topic); node.get_logger().warning(f"{kind} is not installed here, so {topic} stays empty. Install it (for Humble: sudo apt install ros-humble-marine-acoustic-msgs, or build it from source), or use /fondale/picture.")
        pubs[topic] and pubs[topic].publish(data)
    say(f"ROS 2 domain {os.environ.get('ROS_DOMAIN_ID', '0')}: {NAMES[B.SONAR]} at {a.hz:g} Hz, {NAMES[B.IMU]} at {100 / imu_every:g} Hz, {NAMES[B.TRUTH]} at {100 / s.pose_every:g} Hz.")
    say(f"{s.name}, {len(s.bear)} beams, {len(s.rg)} ranges, {s.d['r0']:g} to {s.d['r1']:g} m. " + ("It follows /cmd_vel." if a.steer else f"{s.end:.0f} s along the path.") + (" It waits for /fondale/start." if a.wait else ""))
    try:
        while rclpy.ok():
            begin = None
            for topic, kind, t, data in s:
                while rclpy.ok():
                    rclpy.spin_once(node, timeout_sec=0 if go["run"] else .05)
                    if go["run"] or go["again"]: break
                    begin = None
                if go["again"] or not rclpy.ok(): break
                if go["fresh"]: go["fresh"] = None; declare(); go["fresh"] = False; send(*(lambda q: (q[0], q[1], q[3]))(s.mount(t)))
                if topic == B.IMU:
                    if begin is None or begin[2] != go["rate"]: begin = time.monotonic(), t, go["rate"]
                    if go["rate"]:
                        ahead = begin[0] + (t - begin[1]) / go["rate"] - time.monotonic()
                        if ahead > 0: time.sleep(ahead)
                        elif ahead < -1: late or node.get_logger().warning("This computer is too slow for this sonar in real time: the clock of the mission goes slower. Fewer beams, fewer ranges or a lower ping_rate help."); late = 1; begin = None
                    ros["clock"] and send("/clock", "rosgraph_msgs/msg/Clock", B.clock_msg(t)); count[0] += 1
                    if count[0] % imu_every: continue
                send(topic, kind, data)
                if topic == B.TRUTH: r = B.In(data); r.head(); r.s(); p, q = r.a(np.float64, 3), r.a(np.float64, 4); send("/tf", "tf2_msgs/msg/TFMessage", B.tf_msg(t, [("map", "base_link", p, q)]))
                if topic == B.SONAR:
                    ros["picture"] and send("/fondale/picture", "sensor_msgs/msg/Image", B.image_msg(t, fan(s)))
                    if app and time.monotonic() - count[1] > 2: count[1] = time.monotonic(); say(f"ROS 2: {s.pings} pings sent, {t - s.t0:.0f} of {s.end:.0f} s" + (f". {lack[0]} stays empty: its message type is not installed here (ros-humble-marine-acoustic-msgs)" if lack else ""))
            if go["again"]: old = s; s = new(); s.pose_every = old.pose_every; s.set(sonar=old.name, beams=old.beams, ranges=old.ranges, tune=old.tune, **old.knobs); go.update(again=False, fresh=True); continue
            say(f"The mission is over: {s.pings} pings. /fondale/restart runs it again, Ctrl+C ends it."); go["run"] = False
            while rclpy.ok() and not go["again"]: rclpy.spin_once(node, timeout_sec=.1)
    except KeyboardInterrupt: pass
    finally: node.destroy_node(); rclpy.ok() and rclpy.shutdown()
