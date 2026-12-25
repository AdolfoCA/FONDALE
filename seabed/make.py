"""Words to seabed:  python seabed/make.py "a muddy harbour with a sunken boat"      add -h for the rest
Claude writes the recipe, the guidelines test it, Blender builds it, and the folder it leaves in worlds/ opens in the app and in the Python tools."""
import argparse, copy, glob, json, os, re, shutil, subprocess, sys, threading, time, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import recipe as R, sense as S
LAST = [""]
def say(*a): LAST[0] = " ".join(map(str, a)); sys.stdout.write(f"SAY {LAST[0]}\n"); sys.stdout.flush()


def blender():
    """How to start Blender on this computer: the program itself, or its Python package. If neither is there, it comes from blender.org."""
    import importlib.util
    home = os.path.expanduser("~"); places = [home + "/Applications/Blender*.app/Contents/MacOS/Blender", "/Applications/Blender*.app/Contents/MacOS/Blender", "/snap/bin/blender", "/opt/blender*/blender", *[f"{home}/{q}blender-*/blender" for q in ("", "Downloads/", "Applications/", "Programs/")], home + r"\blender-*\blender.exe", r"C:\Program Files\Blender Foundation\Blender*\blender.exe"]
    for get in (lambda: fetch(home), None):
        for p in [os.environ.get("BLENDER"), shutil.which("blender"), *[f for q in places for f in sorted(glob.glob(q), reverse=True)]]:
            if p and os.path.exists(p): return [p, "-b", "--factory-startup", "--python-exit-code", "3", "-P"]
        if importlib.util.find_spec("bpy"): return [sys.executable, "-W", "ignore"]
        if get: get()
    raise SystemExit("Blender was fetched, but its program is not where it should be.")


def fetch(home, site="https://download.blender.org/release/", version="5.3.1"):   # the Blender that Fondale was tested with
    """Blender itself, unpacked in the home folder, so that nobody needs a password. On a Mac it goes to Applications there."""
    import certifi, hashlib, platform, ssl, urllib.request, webbrowser
    end = {("linux", "x86_64"): "linux-x64.tar.xz", ("darwin", "arm64"): "macos-arm64.dmg", ("win32", "amd64"): "windows-x64.zip", ("win32", "arm64"): "windows-arm64.zip"}.get((sys.platform, platform.machine().lower())); name = f"blender-{version}"; d = os.path.join(home, ".fondale_blender"); f = os.path.join(d, f"{name}-{end}"); trust = ssl.create_default_context(); trust.load_verify_locations(certifi.where())
    get = lambda q: urllib.request.urlopen(urllib.request.Request(f"{site}Blender{version.rsplit('.', 1)[0]}/{q}", headers={"User-Agent": "Fondale"}), timeout=60, context=trust)
    try:
        if not end: raise OSError("blender.org has none for this kind of processor")
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        with get(os.path.basename(f)) as r, open(f, "wb") as o:
            n, full, h = 0, int(r.headers.get("Content-Length") or 4e8), hashlib.sha256()
            while b := r.read(1 << 22): o.write(b); h.update(b); n += len(b); say(f"Blender is not on this computer, so it comes from blender.org: {n >> 20} of {full >> 20} MB")
        if h.hexdigest() not in get(name + ".sha256").read().decode(): raise OSError("the file is not the one that blender.org describes")
        say("Unpacking Blender, about a minute")
        if sys.platform == "darwin": m = d + "/disk"; subprocess.check_call(["hdiutil", "attach", "-nobrowse", "-quiet", "-mountpoint", m, f]); subprocess.check_call(["cp", "-R", m + "/Blender.app", d]); subprocess.call(["hdiutil", "detach", "-quiet", m]); os.makedirs(home + "/Applications", exist_ok=True); os.replace(d + "/Blender.app", home + "/Applications/Blender.app")
        else: shutil.unpack_archive(f, d); q = os.path.basename(f).replace(".tar.xz", "").replace(".zip", ""); os.replace(os.path.join(d, q), os.path.join(home, q))
    except Exception as e: webbrowser.open("https://www.blender.org/download/"); raise SystemExit(f"Blender could not be fetched ({e}). Its page opens in your browser: install it from there, then try again.")
    finally: shutil.rmtree(d, ignore_errors=True)


RUNNING = []


def follow():
    """The app holds our input open for as long as it wants us. When it lets go, we stop, and Blender with us."""
    sys.stdin.read(); LAST[0] = ""; [p.kill() for p in RUNNING]; print("FAIL Stopped.", flush=True); os._exit(1)


def clock():
    """Claude can think for minutes without a word, so the app gets the last line again every second, with the time."""
    t = time.time()
    while True: time.sleep(1); s = int(time.time() - t); LAST[0] and (sys.stdout.write(f"SAY {s // 60}:{s % 60:02d}  {LAST[0]}\n"), sys.stdout.flush())


def run(cmd, log):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL); RUNNING.append(p); tail = []
    with open(log, "w", encoding="utf-8") as f:
        for l in p.stdout:
            f.write(l); tail = (tail + [l.strip()])[-12:]
            if l.startswith("SAY "): say(l[4:].rstrip())
    if p.wait(): raise SystemExit("Blender stopped with an error: " + next((l for l in reversed(tail) if "Error" in l), tail[-1] if tail else "no message") + f"\nAll it said is in {log}")


def build(rec, out, words="", quick=False):
    slug = re.sub(r"[^a-z0-9]+", "_", unicodedata.normalize("NFKD", rec["name"].replace("ø", "o").replace("æ", "ae")).encode("ascii", "ignore").decode().lower()).strip("_")[:40] or "seabed"; k = 1
    while os.path.exists(folder := os.path.join(out, slug + (f"_{k}" if k > 1 else ""))): k += 1
    part = folder + ".part"; shutil.rmtree(part, ignore_errors=True); os.makedirs(part); src = os.path.join(part, "asked.json"); json.dump(dict(words=words, recipe=rec), open(src, "w"), indent=1); c = blender(); run(c + [os.path.join(HERE, "build.py")] + (["--"] if "-P" in c else []) + [src, part] + (["--quick"] if quick else []), os.path.join(part, "blender.log"))
    if not os.path.exists(os.path.join(part, "world.json")): raise SystemExit("Blender left no seabed. All it said is in " + os.path.join(part, "blender.log"))
    os.rename(part, folder); return folder


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("words", nargs="?", default="", help="what the seabed should be"); p.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "worlds")); p.add_argument("--model", default="claude-opus-5-6"); p.add_argument("--detail", type=int, choices=(1, 2, 3, 4), default=2, help="1 sketch, 2 normal, 3 rich, 4 full"); p.add_argument("--change", help="folder of a seabed to change instead of starting afresh"); p.add_argument("--recipe", help="build this recipe, without asking Claude"); p.add_argument("--edit", help="open the folder of a seabed in Blender, to change it by hand"); p.add_argument("--again", help="folder of a seabed that you changed by hand in Blender"); p.add_argument("--blender", action="store_true", help="only look for Blender, and fetch it if it is not there"); p.add_argument("--ask", help=argparse.SUPPRESS); p.add_argument("--quick", action="store_true", help="no picture"); a = p.parse_args(); os.makedirs(a.out, exist_ok=True)
    if a.ask: a.quick = True; q = json.load(open(a.ask)); a.words, a.detail, a.model, a.change = q["words"], q["detail"], q["model"], q["change"] or None; [threading.Thread(target=f, daemon=True).start() for f in (follow, clock)]
    if a.blender: print("DONE", blender()[0], flush=True); return
    if a.edit:
        c = blender()
        if "-P" not in c: raise SystemExit("To change it by hand you need Blender itself, from blender.org.")
        subprocess.Popen([c[0], os.path.join(os.path.abspath(a.edit), "seabed.blend")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); say("Blender opens. Change what you like and save. Then press Take over what I did in Blender."); return
    if a.again:
        c = blender(); f = os.path.abspath(a.again); b = os.path.join(f, "seabed.blend"); script = [os.path.join(HERE, "build.py")]
        run(([c[0], "-b", b, "--python-exit-code", "3", "-P", *script, "--"] if "-P" in c else c + script + ["--open", b]) + ["--from-blend", f], os.path.join(f, "blender.log")); print("DONE", f, flush=True); return
    if a.recipe: q = json.load(open(a.recipe)); rec = q.get("recipe", q); rec, said = R.check({**rec, "detail": rec.get("detail", a.detail)}); [say("Adjusted", s) for s in said]; words = q.get("words", a.words); found = S.look(S.follow(copy.deepcopy(rec)), words); [say(f"Guideline {f['rule']}, {f['at']}: {f['said']}") for f in found]; say(len(S.COUNT) - len({f["rule"] for f in found}), "of", len(S.COUNT), "guidelines hold")
    else:
        words = R.sound(a.words); blender(); rec = R.write(words, a.model, a.detail, json.load(open(os.path.join(a.change, "recipe.json"))) if a.change else None, say)
        say(rec["name"] + ": " + rec["story"])
    f = build(rec, a.out, words, a.quick); LAST[0] = ""; print("DONE", f, flush=True)


if __name__ == "__main__":
    try: main()
    except (SystemExit, Exception) as e:   # whatever goes wrong, the app must hear it
        LAST[0] = ""
        if isinstance(e, SystemExit) and not isinstance(e.code, str): raise
        print("FAIL", str(e.code).replace("\n", " ")[:900] if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}".replace("\n", " ")[-500:], flush=True); sys.exit(1)
