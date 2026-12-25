"""How your own program works with Fondale: it takes the sonar and the pose, and changes the sonar while it runs.
First terminal:  python3 -m fondale live missions/round_the_rowing_boat.json      second terminal:  python3 tests/ros2_example.py"""
import numpy as np
import rclpy
from marine_acoustic_msgs.msg import ProjectedSonarImage
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.node import Node


class Mine(Node):
    def __init__(self):
        super().__init__("my_algorithm"); self.pose = None; self.pings = 0
        self.create_subscription(Odometry, "/ground_truth/odom", lambda m: setattr(self, "pose", m.pose.pose), 10)      # the true pose: only to score yourself
        self.create_subscription(ProjectedSonarImage, "/blueview_message_polar", self.on_sonar, 10)
        self.settings = self.create_client(SetParameters, "/fondale/set_parameters")

    def on_sonar(self, m):
        kind = np.uint16 if m.image.dtype == m.image.DTYPE_UINT16 else np.uint8
        I = np.frombuffer(bytes(m.image.data), kind).reshape(-1, m.image.beam_count)                                     # ranges x beams, the first beam is the leftmost
        bearing = np.arctan2([d.y for d in m.beam_directions], [d.z for d in m.beam_directions])                         # radians, positive to the right
        self.pings += 1; r, b = np.unravel_index(I.argmax(), I.shape); print(f"ping {self.pings}: {I.shape[0]} ranges x {I.shape[1]} beams, loudest at {m.ranges[r]:.1f} m, {np.degrees(bearing[b]):.0f} degrees")
        if self.pings == 20: self.change(range_max=8.0, gain=6.0)                                                        # from here on it looks 8 m far, 6 dB louder

    def change(self, **to):
        q = SetParameters.Request(); q.parameters = [Parameter(name=k, value=ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(v))) for k, v in to.items()]
        self.settings.call_async(q).add_done_callback(lambda f: print("changed:", to, [r.reason or "yes" for r in f.result().results]))


rclpy.init()
try: rclpy.spin(Mine())
except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException): pass
