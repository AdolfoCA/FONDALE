"""python3 -m fondale app | launch | examples | claude | run | bag | live | slam | recognise | find      (add -h after any of them)"""
import argparse, json, os, sys, threading, time
import numpy as np
from . import engine as E, bag as B



def nets():
    for k, n in enumerate(["imagine", "finder", "painter", "planner"]):
        f = os.path.join(E.DATA, "nets", n + ".bin")
        if os.path.exists(f): E.weights(k, f)
    for m, g in json.load(open(os.path.join(E.DATA, "gates.json"))).items(): E.L.sw_gate(int(m[1:]), E.asf(np.array(g, np.float32)))


def errors(H, X, C):
    d = np.hypot(*np.diff(H[:, 3:5], axis=0).T).sum(); print(f"\n{len(H)} viewpoints along {d:.0f} m\n{'places recognised':24s}{'mean error':>12s}{'per 100 m':>11s}{'closures':>10s}{'wrong':>7s}")
    for m in X:
        e = E.ate(X[m], H[:, 3:5])[0]; a = []  # displacement error over 100 m of track, or over half the track if it is shorter
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(H[:, 3:5], axis=0).T))]; L = min(100, d / 2)
        for i in range(len(H)):
            j = np.searchsorted(s, s[i] + L)
            if j < len(H): a.append(abs(np.hypot(*(X[m][j, :2] - X[m][i, :2])) - np.hypot(*(H[j, 3:5] - H[i, 3:5]))) / L * 100)
        print(f"{E.RULES[m]:24s}{e:10.2f} m{np.mean(a) if a else float('nan'):10.1f}%{len(C[m]):10d}{int((C[m][:, 12] == 0).sum()) if len(C[m]) else 0:7d}")


def cmd_app(a): from . import page; page.serve(a.port, not a.quiet)


def cmd_run(a):
    nets(); M = E.mission(a.mission); E.set_sonar(M.get("sonar", "blueview900"), **M.get("tune", {})); E.world(M); T = E.sail(M, M.get("err", 1)); E.L.sw_drift(*M.get("drift", [.27, .31]), M.get("seed", 1) % 100000 + 77); t = time.time(); E.run(T, seed=M.get("seed", 1)); H = E.keyframes()[0]; X, C, _ = E.close_loops(); errors(H, X, C); print(f"({time.time() - t:.0f} s)")


def cmd_sonars(a):
    print(f"{'name in a mission':19s}{'sonar':47s}{'kHz':>5s}{'view':>10s}{'beam':>7s}{'up to':>8s}")
    for q in E.SHEETS: view = f"{q['fov']} x {q['vbeam']}"; print(f"{q['id']:19s}{q['maker'] + ' ' + q['model']:47s}{q['khz']:5d}{view:>10s}{q['bw']:7.2f}{q['rmax']:6d} m")


def cmd_bag(a):
    nets(); from . import mission; print(mission.write(a.mission, a.out, hz=a.hz, beams=a.beams, bins=a.bins, still=a.still, bits=a.bits)); print(f"\nPlay it with:  ros2 bag play {a.out} -s mcap --clock"); os.environ.get("FONDALE_APP") and print("DONE", os.path.abspath(a.out))


def cmd_live(a): from . import live; live.main(a)


def cmd_launch(a): from . import config; config.main(a)


def cmd_examples(a):
    """Builds the example seabeds that are not there yet, each from its recipe in seabed/examples, with Blender. start.py does the same on its first run."""
    import glob, json, re, subprocess
    for f in sorted(glob.glob(os.path.join(E.ROOT, "seabed", "examples", "*.json"))):
        name = re.sub(r"[^a-z0-9]+", "_", json.load(open(f, encoding="utf-8"))["recipe"]["name"].lower()).strip("_")[:40]; w = os.path.join(E.ROOT, "worlds", name)
        if os.path.exists(os.path.join(w, "world.json")): print("there already:", name.replace("_", " ")); continue
        print("building", name.replace("_", " "), "(a minute or two)", flush=True); r = subprocess.run([sys.executable, os.path.join(E.ROOT, "seabed", "make.py"), "--recipe", f, "--quick"], cwd=E.ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        print("  " + next((l[4:].strip() for l in reversed(r.stdout.splitlines()) if l.startswith(("SAY Seabed ready", "FAIL"))), "done" if os.path.exists(os.path.join(w, "world.json")) else "it did not work: " + (r.stderr or r.stdout)[-300:]), flush=True)


def cmd_claude(a):
    """How Fondale reaches Claude for the seabed generation, and how to change it."""
    import getpass; sys.path.insert(0, os.path.join(E.ROOT, "seabed")); import recipe as R
    if a.what == "key":
        k = getpass.getpass("Paste the API key from platform.claude.com and press Enter. It is not shown: ").strip()
        if not k: raise SystemExit("No key was given.")
        try:
            if sys.platform == "darwin": import subprocess; subprocess.check_call(["security", "add-generic-password", "-U", "-s", "fondale", "-a", getpass.getuser(), "-w", k])
            else: import keyring; keyring.set_password("fondale", "claude", k)
            print("The key is saved in this computer's store of passwords.")
        except Exception: print("This computer has no store of passwords that Python can use (as in a container). Give the key when you start Fondale instead:\n  ANTHROPIC_API_KEY=... python3 -m fondale ...        or, with Docker, in the file fondale.env (see docker/README.md)")
        return
    kind, words = R.way(); print("Seabed generation asks Claude to design each seabed.\nNow it would use: " + words + ".\n")
    print("Three ways, the first that is there is taken:\n  1. An API key from platform.claude.com:   python3 -m fondale claude key      (or ANTHROPIC_API_KEY, or ANTHROPIC_API_KEY_FILE for a Docker secret)\n  2. Your subscription (Pro, Max, Ultra, Team): install Claude Code and sign in once by running  claude\n  3. Your subscription inside Docker or on a server: run  claude setup-token  on your own computer, and give what it prints as CLAUDE_CODE_OAUTH_TOKEN\nThe key or token is never written into a configuration file, a mission or a seabed.")


def real(p):
    p.add_argument("bag"); p.add_argument("--ref", help="reference track as t x y z qx qy qz qw; without it the topic below is read from the bag"); p.add_argument("--ref-topic", default=B.TRUTH, help="Odometry, PoseStamped or NavSatFix"); p.add_argument("--sonar", default=B.SONAR); p.add_argument("--imu", default=B.IMU)
    p.add_argument("--tilt", type=float, help="sonar looks this many degrees down; without it the bag's /tf_static, or else 30"); p.add_argument("--vbeam", type=float, default=20, help="vertical beam width, degrees"); p.add_argument("--axes", default="x,y,z", help="IMU axes that point ahead, left and up, for instance -y,x,z"); p.add_argument("--still", type=float, default=8, help="seconds at rest at the start, used for the gyro bias; 0 if there are none"); p.add_argument("--start", type=float, default=0, help="seconds to skip at the beginning"); p.add_argument("--end", type=float, default=1e9, help="stop after this many seconds"); p.add_argument("--rate", type=float, default=5, help="pings per second to use"); p.add_argument("--gamma", type=float, default=1, help="the gamma set in a sonar that writes 8 bits, so that it can be undone; an Oculus comes with 0.6")


def drive(a): from . import real as Q; nets(); log = Q.run(a.bag, a.ref, a.ref_topic, a.sonar, a.imu, a.tilt, a.vbeam, a.rate, a.axes.split(","), a.still, a.start, a.end, gamma=a.gamma); H = E.keyframes()[0]; print(f"{len(log)} pings, {len(H)} viewpoints, sonar {np.median(log[:, 8]):.1f} m above the seabed"); return log, H


def cmd_slam(a): log, H = drive(a); X, C, _ = E.close_loops(); errors(H, X, C); np.savez(a.out, keyframes=H, pings=log, **{f"track{m}": X[m] for m in X}, **{f"closures{m}": C[m] for m in C}); print("saved", a.out)


def cmd_recognise(a):
    from . import recognise as G; log, H = drive(a); rows = G.test(H[:, 3:6].astype(float), H[:, 7].astype(float), np.random.default_rng(0), a.pairs, a.tol, wrong=3); T = G.table(rows, a.tol); print(f"\nShare of places recognised within {a.tol} m, when 99 of 100 wrong places are refused\n{'headings apart':16s}" + "".join(f"{n:>12s}" for n in T) + f"{'pairs':>8s}")
    for k, (lo, hi) in enumerate(G.BINS): print(f"{lo:3d} to {hi:3d} deg  " + "".join(f"{T[n]['bins'][k][1] * 100:11.0f}%" if T[n]['bins'][k][0] else f"{'-':>12s}" for n in T) + f"{T['plain']['bins'][k][0]:8d}")
    json.dump(T, open(a.out + ".json", "w"), indent=1); np.save(a.out + ".npy", rows)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 22, "axes.spines.top": False, "axes.spines.right": False}); f, x = plt.subplots(figsize=(10, 7)); c = [(p + q) / 2 for p, q in G.BINS]
    for n, m, col in (("plain", "o", "#0b7a66"), ("imagined", "s", "#a5125a")): y = [b[1] * 100 for b in T[n]["bins"]]; k = [b[0] for b in T[n]["bins"]]; e = [1.96 * np.sqrt(max(v / 100 * (1 - v / 100), 1e-4) / max(z, 1)) * 100 for v, z in zip(y, k)]; x.errorbar(c, y, e, marker=m, ms=12, lw=3, capsize=5, color=col, label=n)
    x.set_xlabel(r"$\Delta\psi$ (°)"); x.set_ylabel(r"$P_\mathrm{rec}$ (%)"); x.set_ylim(0, 104); x.set_xticks(range(0, 181, 30)); x.legend(frameon=False); f.tight_layout(); f.savefig(a.out + ".png", dpi=160); print("saved", a.out + ".png")


def cmd_find(a):
    from . import real as Q; nets(); found = []; buf = np.zeros((24, 5), np.float32); g = np.zeros(2, np.float32); rf, _ = Q.reference(a.ref or a.bag, a.ref_topic); old = E.L.sw_slam_ping; E_ping = old
    def ping(I, dt, dy, pi, ro, x, y, h, t):
        r = E_ping(I, dt, dy, pi, ro, x, y, h, t); H = float(E.arr(E.L.sw_odo(), 8)[4])
        if H > .3:
            for q in range(E.L.sw_find(I, .3, 1., buf.ctypes.data_as(E.fp), 24)): u, v, s, k, sh = buf[q]; E.L.sw_fan2ground(float(u), float(v), pi, ro, H, g.ctypes.data_as(E.fp)); found.append((x + np.cos(h) * g[0] - np.sin(h) * g[1], y + np.sin(h) * g[0] + np.cos(h) * g[1], s, int(k), sh))
        return r
    class L2:
        def __getattr__(s, n): return ping if n == "sw_slam_ping" else getattr(real_L, n)
    real_L = E.L; E.L = L2(); drive(a); E.L = real_L; C = []
    for x, y, s, k, sh in found:
        c = min((c for c in C if np.hypot(c[0] - x, c[1] - y) < 1.2), key=lambda c: np.hypot(c[0] - x, c[1] - y), default=None)
        if c is None: c = [x, y, 0, 0, np.zeros(13)]; C.append(c)
        w = s / (c[2] + s); c[0] += w * (x - c[0]); c[1] += w * (y - c[1]); c[2] += s; c[3] += 1; c[4][k] += s * sh
    print(f"\n{'object':14s}{'x (m)':>9s}{'y (m)':>9s}{'hits':>6s}{'sure':>7s}")
    for x, y, s, n, v in sorted((c for c in C if c[3] >= a.hits and c[2] / c[3] > .5), key=lambda c: -c[2]): print(f"{E.OBJECTS[int(v.argmax())]:14s}{x:9.1f}{y:9.1f}{n:6d}{s / n:7.2f}")


def cmd_what(a):
    nets(); import pathlib, webbrowser; from . import what; p = what.main(a)[-1]; a.quiet or webbrowser.open(pathlib.Path(p).resolve().as_uri())


def main():
    p = argparse.ArgumentParser(prog="fondale", description=__doc__); s = p.add_subparsers(dest="c", required=True)
    q = s.add_parser("app", help="open the app in the browser"); q.add_argument("--port", type=int, default=8765); q.add_argument("--quiet", action="store_true", help="do not open the browser")
    q = s.add_parser("run", help="simulate a mission and compare the ways of closing loops"); q.add_argument("mission")
    s.add_parser("sonars", help="list the sonars that a mission can use")
    q = s.add_parser("bag", help="write a simulated mission as a ROS 2 bag for BRINA"); q.add_argument("mission"); q.add_argument("out"); q.add_argument("--hz", type=int, default=10); q.add_argument("--beams", type=int, default=None); q.add_argument("--bins", type=int); q.add_argument("--bits", type=int, choices=(8, 16), help="16: the numbers of the sonar's own driver (BlueView); 8: amplitudes from 0 to 255"); q.add_argument("--still", type=float, default=10)
    q = s.add_parser("launch", help="a whole run from one configuration file: seabed (also from words), path, sonar, ROS 2 domain and rates; with the app or only in the terminal"); q.add_argument("config"); q.add_argument("--check", action="store_true", help="only read the file and say what would happen"); q.add_argument("--gui", action="store_true", help="open the app in the browser"); q.add_argument("--no-gui", action="store_true", help="only the terminal, whatever the file says"); q.add_argument("--quiet", action="store_true", help="do not open the browser by itself")
    s.add_parser("examples", help="build the example seabeds that are missing, from seabed/examples, with Blender")
    q = s.add_parser("claude", help="how the seabed generation reaches Claude: API key or subscription"); q.add_argument("what", nargs="?", choices=("status", "key"), default="status")
    q = s.add_parser("live", help="run a mission inside a ROS 2 that is running: sonar, IMU and pose as topics, the sonar's settings as parameters"); q.add_argument("mission"); q.add_argument("--ros", help=argparse.SUPPRESS); q.add_argument("--hz", type=float, default=10, help="pings a second"); q.add_argument("--rate", type=float, default=1, help="1: real time, 2: twice as fast, 0: as fast as this computer can"); q.add_argument("--beams", type=int); q.add_argument("--bins", type=int); q.add_argument("--bits", type=int, choices=(8, 16)); q.add_argument("--still", type=float, default=10); q.add_argument("--steer", action="store_true", help="the boat follows /cmd_vel and not the path of the mission"); q.add_argument("--wait", action="store_true", help="begin only when /fondale/start is called")
    q = s.add_parser("slam", help="run a recorded bag through this SLAM"); real(q); q.add_argument("--out", default="slam.npz")
    q = s.add_parser("recognise", help="the first real-data test: places from other sides"); real(q); q.add_argument("--out", default="recognise"); q.add_argument("--pairs", type=int, default=60); q.add_argument("--tol", type=float, default=1.0)
    q = s.add_parser("find", help="list the objects heard in a recorded bag"); real(q); q.add_argument("--hits", type=int, default=3)
    q = s.add_parser("what", help="what lies at one place of a recorded bag: Claude proposes, the physics of the sonar judges"); real(q); q.add_argument("--at", nargs=2, type=float, required=True, metavar=("X", "Y"), help="the place, in metres, in the frame of the reference track"); q.add_argument("--pictures", nargs="*", help="more to look at for Claude: satellite, LiDAR, camera"); q.add_argument("--list", action="store_true", help="do not ask Claude, take the things of Fondale's library as candidates"); q.add_argument("--size", type=float, default=1.3, help="half the width of the place, in metres"); q.add_argument("--pings", type=int, default=8, help="how many pings the judge compares"); q.add_argument("--tries", type=int, default=70); q.add_argument("--workers", type=int); q.add_argument("--out", default="what"); q.add_argument("--quiet", action="store_true", help="do not open the report")
    a = p.parse_args(); os.environ.get("FONDALE_APP") and threading.Thread(target=follow, args=(a,), daemon=True).start(); globals()["cmd_" + a.c](a)


def follow(a):
    """The app holds our input open for as long as it wants us. When it lets go, we stop and leave no half file."""
    sys.stdin.read(); a.c == "bag" and os.path.exists(a.out) and os.remove(a.out); print("FAIL Stopped.", flush=True); os._exit(1)


if __name__ == "__main__": main()
