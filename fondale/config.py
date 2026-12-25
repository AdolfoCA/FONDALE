"""One file for a whole run: the seabed, the path, the vehicle, the sonar, how ROS 2 is reached, and whether the screen is used.

    python3 -m fondale launch config/harbour.yaml            sails it and sends everything into ROS 2
    python3 -m fondale launch config/harbour.yaml --check    only reads the file and says what it would do
    python3 -m fondale launch config/harbour.yaml --gui      opens the app in the browser, with these settings for ROS 2

The file is YAML or JSON. config/example.yaml explains every line. A key is never written into it: see  python3 -m fondale claude"""
import copy, json, os, subprocess, sys
from .engine import ROOT, SONARS, KNOBS

RMW = ("", "rmw_fastrtps_cpp", "rmw_cyclonedds_cpp")
DEFAULT = dict(
    name="mission",
    seabed=dict(folder="", words="", detail=2, model="claude-opus-5-6"),
    path=dict(points=[], speed=0.8, still=10.0),
    vehicle=dict(kind="usv", over=3.0, dive=[], waves=0.1),
    sonar=dict(type="blueview900", ping_rate=10.0, range_min=None, range_max=None, tilt=None, beams=None, ranges=None, bits=None, settings={}),
    water=0.3, seed=1,
    ros2=dict(domain_id=0, namespace="", rmw="", localhost_only=False, interface="", time_factor=1.0, imu_rate=100.0, pose_rate=10.0, picture=True, clock=True, reliability="reliable", depth=10, wait_for_start=False, steer=False,
              topics=dict(sonar="/blueview_message_polar", imu="/ouster/imu", pose="/ground_truth/odom", depth="/depth", picture="/fondale/picture")),
    run=dict(gui=False, port=8765, bag=""))


class Wrong(SystemExit):
    """A line of the configuration that cannot be used, said in words."""


def read(path):
    """The file as a dictionary, with everything that it leaves out filled in."""
    if not os.path.isfile(path): raise Wrong(f"There is no configuration file at {path}")
    text = open(path, encoding="utf-8").read()
    try:
        if path.endswith(".json"): c = json.loads(text)
        else:
            try: import yaml
            except ImportError: raise Wrong("To read a .yaml file Python needs the package pyyaml (pip install pyyaml). A .json file with the same keys works without it.")
            c = yaml.safe_load(text)
    except Wrong: raise
    except Exception as e: raise Wrong(f"{path} is not valid {'JSON' if path.endswith('.json') else 'YAML'}: {' '.join(str(e).split())[:300]}")
    if not isinstance(c, dict): raise Wrong(f"{path} is empty. config/example.yaml shows what goes into it.")
    return fill(c, DEFAULT, "", os.path.splitext(os.path.basename(path))[0])


def fill(c, d, at, name=None):
    out = copy.deepcopy(d)
    for k, v in c.items():
        if k not in d: raise Wrong(f"The configuration has a key that Fondale does not know: {at}{k}. Known here: {', '.join(d)}")
        if isinstance(d[k], dict) and k not in ("settings", "topics"):
            if not isinstance(v, dict): raise Wrong(f"{at}{k} needs keys below it: {', '.join(d[k])}")
            out[k] = fill(v, d[k], f"{at}{k}.")
        elif k == "topics":
            if not isinstance(v, dict) or set(v) - set(d[k]): raise Wrong(f"{at}topics can rename these: {', '.join(d[k])}")
            out[k] = {**d[k], **v}
        elif v is not None: out[k] = v
    if name and "name" not in c: out["name"] = name
    return out


def check(c):
    """Stops at the first line that cannot be used, with the name of the key and what would be right."""
    def number(at, v, lo, hi, whole=False, none=False):
        if v is None and none: return
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or (whole and v != int(v)): raise Wrong(f"{at} has to be a {'whole ' if whole else ''}number from {lo:g} to {hi:g}, and it is {v!r}")
    s, p, v, so, r, run = c["seabed"], c["path"], c["vehicle"], c["sonar"], c["ros2"], c["run"]
    if bool(s["folder"]) == bool(s["words"]): raise Wrong("seabed needs exactly one of two: folder (a seabed that is already built, for instance worlds/harbour_with_a_sunken_rowing_boat) or words (a sentence from which the seabed is generated)")
    if s["folder"] and not os.path.exists(os.path.join(place(s["folder"]), "world.json")): raise Wrong(f"seabed.folder: there is no seabed in {place(s['folder'])}. These there are: {', '.join(sorted(seabeds())) or 'none yet'}. The example seabeds are built by: python3 -m fondale examples")
    number("seabed.detail", s["detail"], 1, 4, True)
    P = p["points"]
    if not isinstance(P, list) or len(P) < 2 or any(not isinstance(q, (list, tuple)) or len(q) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in q) for q in P): raise Wrong("path.points needs at least two points, each as [metres east, metres north], for instance [[24, 29], [51, 29]]")
    number("path.speed", p["speed"], 0.05, 5); number("path.still", p["still"], 0, 600)
    if v["kind"] not in ("usv", "auv"): raise Wrong(f"vehicle.kind is usv or auv, and it is {v['kind']!r}")
    number("vehicle.over", v["over"], 0.5, 20); number("vehicle.waves", v["waves"], 0, 2)
    if so["type"] not in SONARS: raise Wrong(f"sonar.type: there is no sonar called {so['type']!r}. These there are: {', '.join(SONARS)}")
    number("sonar.ping_rate", so["ping_rate"], 0.1, 50); number("sonar.range_min", so["range_min"], 0.1, 50, none=True); number("sonar.range_max", so["range_max"], 1, 300, none=True); number("sonar.tilt", so["tilt"], -90, 90, none=True); number("sonar.beams", so["beams"], 16, 2048, True, True); number("sonar.ranges", so["ranges"], 50, 4096, True, True)
    if so["bits"] not in (None, 8, 16): raise Wrong("sonar.bits is 8 or 16, or left out")
    can = {q["k"]: q for q in KNOBS.get(so["type"], [])}
    for k, x in (so["settings"] or {}).items():
        if k not in can: raise Wrong(f"sonar.settings: {so['type']} has no setting called {k}. It has: {', '.join(can) or 'none'}")
        number(f"sonar.settings.{k}", x, can[k]["min"], can[k]["max"])
    number("water", c["water"], 0, 1); number("seed", c["seed"], 0, 2 ** 31 - 1, True)
    number("ros2.domain_id", r["domain_id"], 0, 232, True)      # the DDS ports of higher domains fall outside of what a computer has
    if r["rmw"] not in RMW: raise Wrong(f"ros2.rmw is one of: {', '.join(q for q in RMW if q)}, or left out for the one of this computer")
    if not isinstance(r["namespace"], str) or (r["namespace"] and not r["namespace"].startswith("/")): raise Wrong("ros2.namespace starts with a slash, for instance /otter, or is left empty")
    number("ros2.time_factor", r["time_factor"], 0, 100); number("ros2.imu_rate", r["imu_rate"], 1, 100); number("ros2.pose_rate", r["pose_rate"], 1, 100); number("ros2.depth", r["depth"], 1, 1000, True)
    if r["reliability"] not in ("reliable", "best_effort"): raise Wrong("ros2.reliability is reliable or best_effort")
    for k, t in r["topics"].items():
        if not isinstance(t, str) or not t.startswith("/") or " " in t: raise Wrong(f"ros2.topics.{k} has to be a topic name that starts with a slash, and it is {t!r}")
    number("run.port", run["port"], 1024, 65535, True)
    return c


def place(folder): return folder if os.path.isabs(folder) else os.path.join(ROOT, folder)
def seabeds(): d = os.path.join(ROOT, "worlds"); return ["worlds/" + f for f in os.listdir(d) if os.path.exists(os.path.join(d, f, "world.json"))] if os.path.isdir(d) else []


def mission(c, folder=None):
    """The same run as a mission, as the app and the other commands know it."""
    so, v = c["sonar"], c["vehicle"]; tune = {k: so[q] for k, q in (("r0", "range_min"), ("r1", "range_max"), ("tilt", "tilt")) if so[q] is not None}
    return dict(name=c["name"], folder=place(folder or c["seabed"]["folder"]), sonar=so["type"], tune=tune, knobs=dict(so["settings"] or {}), track=[x for q in c["path"]["points"] for x in q], speed=c["path"]["speed"], waves=v["waves"], water=c["water"], seed=c["seed"], auv=v["kind"] == "auv", over=v["over"], dive=list(v["dive"] or []))


def network(r, env=os.environ):
    """What ROS 2 reads from the environment before it starts: the domain, the middleware, and the network interface. Returns what was set, for the person to read."""
    said = {"ROS_DOMAIN_ID": str(int(r["domain_id"])), "ROS_LOCALHOST_ONLY": "1" if r["localhost_only"] else "0"}
    if r["rmw"]: said["RMW_IMPLEMENTATION"] = r["rmw"]
    if r["interface"]:
        rmw = r["rmw"] or env.get("RMW_IMPLEMENTATION", "rmw_fastrtps_cpp")
        if "cyclone" in rmw: said["CYCLONEDDS_URI"] = f'<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="{r["interface"]}"/></Interfaces></General></Domain></CycloneDDS>'
        else:      # Fast DDS takes addresses, so the name of the interface is looked up
            ip = address(r["interface"]); f = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"fondale_fastdds_{r['interface']}.xml")
            open(f, "w").write(f'<?xml version="1.0" encoding="UTF-8" ?>\n<profiles xmlns="http://www.eprosima.com/XMLSchemas/fastRTPS_Profiles">\n <transport_descriptors><transport_descriptor><transport_id>fondale_udp</transport_id><type>UDPv4</type><interfaceWhiteList><address>{ip}</address><address>127.0.0.1</address></interfaceWhiteList></transport_descriptor></transport_descriptors>\n <participant profile_name="fondale" is_default_profile="true"><rtps><userTransports><transport_id>fondale_udp</transport_id></userTransports><useBuiltinTransports>false</useBuiltinTransports></rtps></participant>\n</profiles>\n')
            said["FASTRTPS_DEFAULT_PROFILES_FILE"] = f
    env.update(said); return said


def address(name):
    """The IPv4 address of a network interface of this computer."""
    import fcntl, socket, struct
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: return socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", name[:15].encode()))[20:24])
    except OSError: raise Wrong(f"ros2.interface: this computer has no network interface called {name} with an IPv4 address. It has: {', '.join(n for _, n in socket.if_nameindex())}")
    finally: s.close()


def generate(s, say=print):
    """Text to seabed: Claude and Blender make the seabed of the configuration. Returns its folder. What goes wrong is said in the words of the seabed generation."""
    say(f"Seabed generation from your words: {s['words']!r}"); p = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, "seabed", "make.py"), s["words"], "--detail", str(int(s["detail"])), "--model", s["model"], "--quick"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace"); done = None
    for l in p.stdout:
        l = l.rstrip()
        if l.startswith("SAY "): say("  " + l[4:])
        elif l.startswith("DONE "): done = l[5:].strip()
        elif l.startswith("FAIL"): p.wait(); raise Wrong(l[4:].strip())
    if p.wait() or not done: raise Wrong("Seabed generation stopped without a seabed.")
    return done


def told(c, env):
    so, r = c["sonar"], c["ros2"]; t = r["topics"]; ns = r["namespace"]
    return "\n".join([f"Fondale, configuration {c['name']}",
        f"  seabed    {c['seabed']['folder'] or 'generated from: ' + repr(c['seabed']['words'])}",
        f"  path      {len(c['path']['points'])} points at {c['path']['speed']:g} m/s, {c['vehicle']['kind'].upper()}",
        f"  sonar     {so['type']}, {so['ping_rate']:g} pings a second",
        f"  ROS 2     domain {r['domain_id']}" + (f", {r['rmw']}" if r['rmw'] else "") + (f", only the interface {r['interface']}" if r['interface'] else "") + (", this computer only" if r['localhost_only'] else "") + f", time x{r['time_factor']:g}" + (" (as fast as it goes)" if not r['time_factor'] else ""),
        f"  topics    {ns}{t['sonar']} at {so['ping_rate']:g} Hz, {ns}{t['imu']} at {r['imu_rate']:g} Hz, {ns}{t['pose']} at {r['pose_rate']:g} Hz" + (f", {ns}{t['picture']}" if r['picture'] else "") + (", /clock" if r['clock'] else ""),
        "  set       " + " ".join(f"{k}={v if len(v) < 60 else v[:57] + '...'}" for k, v in env.items())])


def main(a):
    c = check(read(a.config)); c["run"]["gui"] = (c["run"]["gui"] or a.gui) and not a.no_gui; env = {} ; said = network(c["ros2"], env); print(told(c, said), flush=True)
    if a.check: return print("The configuration is in order." + ("" if c["seabed"]["folder"] else " The seabed would be generated now: that needs Claude (python3 -m fondale claude) and Blender."))
    os.environ.update(said); folder = generate(c["seabed"]) if c["seabed"]["words"] else None; M = mission(c, folder)
    if c["run"]["bag"]:
        from . import mission as W; out = os.path.expanduser(c["run"]["bag"]); print(W.write(M, out, hz=c["sonar"]["ping_rate"], beams=c["sonar"]["beams"], bins=c["sonar"]["ranges"], still=c["path"]["still"], bits=c["sonar"]["bits"]), "\nwritten:", out); return
    if c["run"]["gui"]:
        from . import page; page.ROS.update(c["ros2"]); page.ROS["ping_rate"] = c["sonar"]["ping_rate"]; return page.serve(c["run"]["port"], not a.quiet)
    from . import live; live.run(M, c)
