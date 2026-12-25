"""Does a launch from a configuration file arrive in ROS 2 as the file says? Run it where ROS 2 works (in the Docker container, or after `source /opt/ros/humble/setup.bash`):

    python3 tests/ros2.py

It starts a short mission on domain 87 under the namespace /fondale_test, listens, and checks: the domain (a listener on domain 88 must hear nothing), the namespace and the new topic name, and the rates of sonar, IMU and pose, measured in the time of the mission."""
import json, os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
try: import rclpy
except ImportError: sys.exit("ROS 2 is not here: `import rclpy` fails. Run this in a terminal where `ros2 topic list` works.")
from rclpy.executors import SingleThreadedExecutor
from sensor_msgs.msg import Image, Imu
from nav_msgs.msg import Odometry
from fondale import config as C

WANT = dict(sonar=5.0, imu=50.0, pose=20.0); NS = "/fondale_test"
c = dict(name="ros2_test", seabed=dict(folder=sorted(C.seabeds())[0]), path=dict(points=[[24, 29], [44, 29], [44, 40]], speed=1.0, still=1), sonar=dict(type="blueview900", ping_rate=WANT["sonar"], range_max=12, beams=96, ranges=120, bits=8),
         ros2=dict(domain_id=87, namespace=NS, imu_rate=WANT["imu"], pose_rate=WANT["pose"], topics=dict(sonar="/sonar/fls")))
f = os.path.join(tempfile.gettempdir(), "fondale_ros2_test.json"); json.dump(c, open(f, "w"))
run = subprocess.Popen([sys.executable, "-m", "fondale", "launch", f, "--no-gui"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

def listen(domain, seconds):
    ctx = rclpy.Context(); rclpy.init(context=ctx, domain_id=domain); n = rclpy.create_node("fondale_listener", context=ctx); ex = SingleThreadedExecutor(context=ctx); ex.add_node(n); S = {}
    def on(k): return lambda m: S.setdefault(k, []).append(m.header.stamp.sec + m.header.stamp.nanosec * 1e-9)
    kinds = [("imu", NS + "/ouster/imu", Imu), ("pose", NS + "/ground_truth/odom", Odometry), ("picture", NS + "/fondale/picture", Image)]
    try: from marine_acoustic_msgs.msg import ProjectedSonarImage; kinds.append(("sonar", NS + "/sonar/fls", ProjectedSonarImage))
    except ImportError: pass
    for k, topic, kind in kinds: n.create_subscription(kind, topic, on(k), 500)
    end = time.monotonic() + seconds
    while time.monotonic() < end: ex.spin_once(timeout_sec=.02)
    n.destroy_node(); rclpy.shutdown(context=ctx); return {k: (len(v) - 1) / (v[-1] - v[0]) for k, v in S.items() if len(v) > 3}, [k for k, _, _ in kinds]

try:
    time.sleep(6); other, _ = listen(88, 3); heard, kinds = listen(87, 8)
finally:
    run.terminate(); out = run.communicate()[0]
ok = True
def line(good, text):
    global ok; ok &= bool(good); print(("  ok     " if good else "  WRONG  ") + text)
print("Fondale to ROS 2, from a configuration file")
if not heard: print(out[-1500:])
line(heard, f"domain 87: the topics arrive under {NS}" if heard else "domain 87: nothing arrived")
line(not other, "domain 88: nothing arrives there" if not other else f"domain 88 heard {sorted(other)}, and should hear nothing")
for k, name in (("imu", "IMU"), ("pose", "pose")):
    line(k in heard and abs(heard[k] / WANT[k] - 1) < .03, f"{name}: {heard.get(k, 0):.1f} Hz in mission time, asked for {WANT[k]:g}")
line("picture" in heard and abs(heard["picture"] / WANT["sonar"] - 1) < .05, f"sonar picture: {heard.get('picture', 0):.1f} Hz, asked for {WANT['sonar']:g}")
if "sonar" in kinds: line("sonar" in heard and abs(heard["sonar"] / WANT["sonar"] - 1) < .05, f"sonar pings on {NS}/sonar/fls (the new name): {heard.get('sonar', 0):.1f} Hz, asked for {WANT['sonar']:g}")
else: print("  -      sonar pings: marine_acoustic_msgs is not installed here, so this could not be tested (in the Docker image it is)")
if "too slow" in out: print("  note   this computer was slower than real time during the test: the rates above are in the time of the mission, as /clock gives it")
sys.exit(0 if ok else 1)
