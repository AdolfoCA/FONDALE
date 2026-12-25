"""Fondale in the browser, from this computer and for this computer only. It hands out the page, the seabeds and the networks, and runs the same programs as the Unity app: Claude and Blender for a new seabed, Python for a bag."""
import copy, http.server, json, os, subprocess, sys, tempfile, webbrowser
from .engine import DATA, ROOT
WORLDS, MISSIONS, PLACES = os.path.join(ROOT, "worlds"), os.path.join(ROOT, "missions"), {"/data/": DATA, "/worlds/": os.path.join(ROOT, "worlds"), "/": os.path.join(ROOT, "web")}
KINDS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json", ".wasm": "application/wasm", ".jpg": "image/jpeg", "": "application/octet-stream"}; ON = []   # the program that is running
ROS = {}   # what a configuration file says about ROS 2: the page starts with these values


def claude():
    """How the seabed generation reaches Claude here, in words. Never the key."""
    seabed = os.path.join(ROOT, "seabed"); seabed in sys.path or sys.path.insert(0, seabed); import recipe; kind, words = recipe.way(); return dict(kind=kind, words=words, code=bool(recipe.claude_code()))


def secret(q):
    """The person gives a key or a token in the page, or chooses their subscription. It stays in this program's memory, or goes into the computer's store of passwords if they ask for that. It is never written to a file and never sent back."""
    kind, s, said = q.get("kind"), str(q.get("secret", "")).strip(), ""
    if kind in ("key", "token") and not 20 <= len(s) <= 400 or any(c.isspace() for c in s): return dict(ok=False, words="That does not look like a key or a token.")
    if kind == "key":
        os.environ["ANTHROPIC_API_KEY"] = s; os.environ["FONDALE_KEY_HERE"] = "1"; os.environ.pop("FONDALE_CLAUDE", None)
        if q.get("keep"):
            try:
                if sys.platform == "darwin": subprocess.check_call(["security", "add-generic-password", "-U", "-s", "fondale", "-a", os.environ.get("USER", "fondale"), "-w", s])
                else: import keyring; keyring.set_password("fondale", "claude", s)
                said = " It is saved in this computer's store of passwords."
            except Exception: said = " This computer has no store of passwords that Python can use, so the key is kept until Fondale is closed."
    elif kind == "token": os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = s; os.environ["FONDALE_CLAUDE"] = "subscription"
    elif kind == "subscription": os.environ["FONDALE_CLAUDE"] = "subscription"
    else: return dict(ok=False, words="Choose a key, a token or your subscription.")
    c = claude(); return dict(ok=bool(c["kind"]), words=("Seabed generation now uses " if c["kind"] else "Not yet: ") + c["words"] + "." + said, claude=c)


def ros(q):
    """The ROS 2 part of a wish of the page, checked as a configuration file is."""
    from . import config as C
    r = C.fill({k: v for k, v in (q or {}).items() if k != "ping_rate"}, C.DEFAULT["ros2"], "ros2."); c = copy.deepcopy(C.DEFAULT); c["ros2"] = r; c["sonar"]["ping_rate"] = float((q or {}).get("ping_rate", 10)); c["seabed"]["folder"] = "x"; c["path"]["points"] = [[0, 0], [1, 1]]
    try: C.check({**c, "seabed": {**c["seabed"], "folder": next(iter(C.seabeds()), "x")}})
    except SystemExit as e: raise ValueError(str(e))
    return {**r, "ping_rate": c["sonar"]["ping_rate"]}


def as_config(q, folder):
    """A plan of the page as a configuration file, so that the same run can be started from a terminal."""
    from . import config as C
    r = ros(q.get("ros")); hz = r.pop("ping_rate"); P = [list(map(float, p[:2])) for p in q["path"]]; one = lambda v: json.dumps(v)
    c = dict(seabed=dict(folder="worlds/" + os.path.basename(folder)), path=dict(points=P, speed=q.get("speed", .8), still=10), vehicle=dict(kind="auv" if q.get("auv") else "usv", over=q.get("over", 3), dive=q.get("dive") or [], waves=q.get("waves", .1)),
             sonar=dict(type=q["sonar"], ping_rate=hz, range_max=(q.get("tune") or {}).get("r1"), tilt=(q.get("tune") or {}).get("tilt"), settings=q.get("knobs") or {}), water=q.get("water", .3), seed=q.get("seed", 1), ros2=r, run=dict(gui=False))
    os.makedirs(os.path.join(ROOT, "config"), exist_ok=True); k = 1
    while os.path.exists(f := os.path.join(ROOT, "config", f"{os.path.basename(folder)}_{k}.yaml")): k += 1
    L = ["# Written by the Fondale app. Start it with:  python3 -m fondale launch config/" + os.path.basename(f), "# config/example.yaml explains every line.", ""]
    for a, v in c.items():
        if not isinstance(v, dict): L.append(f"{a}: {one(v)}"); continue
        L.append(f"{a}:"); L += [f"  {b}: {one(w)}" if not (isinstance(w, dict) and w) else f"  {b}:\n" + "\n".join(f"    {d}: {one(x)}" for d, x in w.items()) for b, w in v.items() if w is not None]
    open(f, "w", encoding="utf-8").write("\n".join(L) + "\n"); C.check(C.read(f)); return "config/" + os.path.basename(f)


def called(f):
    """The name of a seabed; two of the same name get a number."""
    n = json.load(open(os.path.join(f, "world.json"), encoding="utf-8"))["name"]; k = f.rsplit("_", 1)[-1]; return f"{n} {k}" if k.isdigit() and not n.endswith(k) else n


def seabeds():
    """Every folder with a finished seabed in it, the newest first."""
    l = [f for f in os.scandir(WORLDS) if f.is_dir() and "." not in f.name and os.path.exists(os.path.join(f.path, "world.json"))] if os.path.isdir(WORLDS) else []
    return [dict(folder="worlds/" + f.name, name=called(f.path), blend=os.path.exists(os.path.join(f.path, "seabed.blend"))) for f in sorted(l, key=lambda f: -os.path.getmtime(os.path.join(f.path, "world.json")))]


def program(what, q):
    """What to run for a wish of the page."""
    known = {s["folder"]: os.path.join(WORLDS, s["folder"][7:]) for s in seabeds()}; folder = known.get(q.get("folder") or q.get("change"))
    if what == "make": f = os.path.join(tempfile.gettempdir(), "fondale_ask.json"); json.dump(dict(words=str(q["words"]), detail=int(q["detail"]), model=str(q["model"]), change=folder), open(f, "w")); return ["seabed/make.py", "--ask", f]
    if folder and what in ("again", "edit"): return ["seabed/make.py", "--" + what, folder]
    if folder and what == "bag":
        os.makedirs(MISSIONS, exist_ok=True); k = 1
        while os.path.exists(f := os.path.join(MISSIONS, f"{os.path.basename(folder)}_{k}.json")): k += 1
        json.dump({**q, "folder": folder, "name": os.path.basename(f)[:-5]}, open(f, "w"), indent=1); return ["-m", "fondale", "bag", f, f[:-5] + ".mcap"]
    if folder and what == "live":
        f, g = (os.path.join(tempfile.gettempdir(), n) for n in ("fondale_live.json", "fondale_ros.json")); json.dump({**{k: v for k, v in q.items() if k != "ros"}, "folder": folder, "name": os.path.basename(folder)}, open(f, "w")); json.dump(ros(q.get("ros")), open(g, "w")); return ["-m", "fondale", "live", f, "--ros", g]


class Page(http.server.SimpleHTTPRequestHandler):
    extensions_map = KINDS
    def log_message(self, *a): pass
    def list_directory(self, path): self.send_error(404)
    def end_headers(self): self.send_header("Cache-Control", "no-cache"); super().end_headers()
    def translate_path(self, path): name = next(n for n in PLACES if path.startswith(n)); self.directory = PLACES[name]; return super().translate_path("/" + path[len(name):])

    def ours(self):
        """Only the page itself may ask, not another site that is open in the same browser."""
        h = self.headers.get("Host", ""); good = h.rsplit(":", 1)[0] in ("localhost", "127.0.0.1") and self.headers.get("Origin", "http://" + h) == "http://" + h; good or self.send_error(403); return good

    def do_GET(self):
        if not self.ours(): return
        if self.path != "/worlds.json": return super().do_GET()
        from . import config as C; b = json.dumps(dict(local=True, list=seabeds(), claude=claude(), ros={**C.DEFAULT["ros2"], "ping_rate": 10, **ROS}, rmw=[r for r in C.RMW if r])).encode(); self.send_response(200); self.send_header("Content-Type", KINDS[".json"]); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        if not self.ours() or self.headers.get("Content-Type") != KINDS[".json"]: return
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); what = self.path[len("/api/"):]
        if what == "stop": ON and ON[0].stdin.close(); self.send_response(204); return self.end_headers()   # the program sees this and stops, and Blender with it
        if what in ("key", "config"):
            try: b = json.dumps(secret(q)).encode() if what == "key" else ("SAY Saved as " + (n := as_config(q, {s["folder"]: os.path.join(WORLDS, s["folder"][7:]) for s in seabeds()}[q["folder"]])) + ". In a terminal: python3 -m fondale launch " + n + "\n").encode()
            except (ValueError, KeyError, SystemExit) as e: b = ("FAIL " + " ".join(str(e).split()) + "\n").encode() if what == "config" else json.dumps(dict(ok=False, words=str(e))).encode()
            self.send_response(200); self.send_header("Content-Type", KINDS[".json"] if what == "key" else "text/plain; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        try: a = program(what, q)
        except ValueError as e: b = ("FAIL " + " ".join(str(e).split()) + "\n").encode(); self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        if not a or ON: return self.send_error(409)
        p = subprocess.Popen([sys.executable, "-u", *a], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "FONDALE_APP": "1", "PYTHONUTF8": "1"}); ON.append(p); self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers(); last, told = b"", False
        def say(l):
            try: self.wfile.write(l); self.wfile.flush()
            except OSError: pass   # the page was closed. The work goes on, and the seabed is in the list the next time
        for l in p.stdout: told |= l.startswith((b"DONE", b"FAIL")); last = l.strip() or last; say(l)
        ON.clear(); p.wait() and not told and say(b"FAIL " + last + b"\n")


def serve(port, browser=True):
    for k in range(port, port + 20):
        try: s = http.server.ThreadingHTTPServer((os.environ.get("FONDALE_HOST", "127.0.0.1"), k), Page); break      # FONDALE_HOST=0.0.0.0 only inside a container whose port is published to this computer alone
        except OSError: continue   # taken, perhaps by another Fondale
    u = f"http://localhost:{k}"; print("Fondale is open in your browser at", u, "\nLeave this terminal open. Ctrl C ends it.", flush=True); browser and webbrowser.open(u)
    try: s.serve_forever()
    except KeyboardInterrupt: print()
