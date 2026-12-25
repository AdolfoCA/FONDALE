#!/usr/bin/env python3
"""Fondale on Linux, Mac and Windows:    python3 start.py       (Windows: py start.py)
The first time it prepares everything: Python, the sonar engine, your Claude key, Blender, the example seabeds, the app with your Unity. After that it only opens Fondale.
    python3 start.py browser    opens it in the browser, even when the Unity app is there
    python3 start.py key        asks for a new Claude key
    python3 start.py build      builds the Unity app again; add mac, linux or windows for other systems than this one
    python3 start.py trial      the Unity app sails by itself, photographs its own window and writes trial/report.txt"""
import getpass, glob, json, os, platform, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.abspath(__file__)); os.chdir(ROOT); SYSTEM = {"darwin": "mac", "win32": "windows"}.get(sys.platform, "linux"); MAC, WINDOWS = SYSTEM == "mac", SYSTEM == "windows"; HOME = os.path.expanduser("~"); QUIET = subprocess.DEVNULL; os.environ["PYTHONUTF8"] = "1"
PY = os.path.join(ROOT, ".venv", *(["Scripts", "python.exe"] if WINDOWS else ["bin", "python"])); APP = os.path.join(ROOT, *{"mac": ["Fondale.app", "Contents", "MacOS", "Fondale"], "linux": ["Fondale_Linux", "Fondale.x86_64"], "windows": ["Fondale_Windows", "Fondale.exe"]}[SYSTEM])
NOTE = os.path.join(HOME, ".fondale.json"); KNOWN = json.load(open(NOTE)) if os.path.exists(NOTE) else {}
PACKAGES = ["anthropic", "certifi", "numpy", "scipy", "mcap", "lz4", "zstandard", "opencv-python-headless"] + ([] if MAC else ["keyring"]); SEABED = "import sys; sys.path.insert(0, 'seabed'); "


def step(t): print(f"\n\033[1;36m{t}\033[0m", flush=True)
def stop(t): sys.exit(f"\n\033[1;31m{t}\033[0m")
def run(*a): return subprocess.run([PY, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
def ask(code): return run("-c", code)
def newest(*places): return max(os.path.getmtime(f) for p in places for f in glob.glob(p, recursive=True))


def python():
    step("1 of 5  Python")
    if sys.version_info < (3, 10):
        for p in filter(None, map(shutil.which, ("python3.13", "python3.12", "python3.11", "python3.10", "/opt/homebrew/bin/python3", "/usr/local/bin/python3"))):
            if subprocess.call([p, "-c", "import sys; sys.exit(sys.version_info < (3, 10))"]) == 0: os.execv(p, [p, os.path.join(ROOT, "start.py"), *sys.argv[1:]])
        stop(f"Fondale needs Python 3.10 or newer, and this is {platform.python_version()}.")
    if not os.path.exists(PY) and subprocess.call([sys.executable, "-m", "venv", ".venv"]): shutil.rmtree(".venv", ignore_errors=True); stop("Python could not make its folder .venv here." + (" Run: sudo apt install python3-venv" if SYSTEM == "linux" else ""))
    if ask(f"import importlib.util as u, sys; sys.exit(not all(map(u.find_spec, {[{'opencv-python-headless': 'cv2'}.get(p, p) for p in PACKAGES]})))").returncode and subprocess.call([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", *PACKAGES]): stop("Python's packages could not be installed. Is this computer online?")
    json.dump({**KNOWN, "root": ROOT, "python": PY}, open(NOTE, "w")); print("Python", platform.python_version(), "is ready")   # the Unity app reads this note


def engine():
    step("2 of 5  The sonar engine"); lib = "unity/Assets/StreamingAssets/native/libfondale.dylib"
    if MAC and not (os.path.exists(lib) and os.path.getmtime(lib) > newest("src/*")):   # a Mac opens only what was built on it; for Linux and Windows the engine comes with Fondale
        make = ["clang", "-O3", "-ffast-math", "-fvisibility=hidden", "-dynamiclib", "-mmacosx-version-min=12.0", *glob.glob("src/*.c"), "-o", lib]
        if not shutil.which("clang") or subprocess.call(make + ["-arch", "arm64", "-arch", "x86_64"], stderr=QUIET) and subprocess.call(make): stop("The engine did not compile. Run: xcode-select --install   and then this again.")
    r = ask("from fondale import engine as E; print(len(E.SHEETS), 'sonars are ready')"); print(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else stop("The engine did not start. " + (r.stderr.strip().splitlines() or [""])[-1])


def key(new=False):
    step("3 of 5  Claude"); code = shutil.which("claude") or next((p for p in (HOME + "/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude") if os.path.exists(p)), None); there = ask(SEABED + "import recipe; sys.exit(not recipe.key())").returncode == 0
    if there and not new: return print("The key is there.")
    if new or not KNOWN.get("asked") and sys.stdin.isatty():
        print("Fondale asks Claude to write each seabed. It can use an API key from platform.claude.com" + (", or Claude Code with your plan." if code else ".") + "\nThe Max, Ultra and Team plans include monthly API credits: claude.ai, Settings, Billing, API credits."); KNOWN["asked"] = True; json.dump({**KNOWN, "root": ROOT, "python": PY}, open(NOTE, "w"))
        if new or input("Do you want to give it an API key now? [y/N] ").strip().lower().startswith("y"):
            print("Paste the key and press Enter" + (", twice" if MAC else "") + ". It is not shown. It goes into this computer's own store of passwords and nowhere else.")
            bad = subprocess.call(["security", "add-generic-password", "-U", "-s", "fondale", "-a", getpass.getuser(), "-w"] if MAC else [PY, "-c", "import getpass, keyring; keyring.set_password('fondale', 'claude', getpass.getpass('Key: ').strip())"], stderr=None if MAC else QUIET)
            return print("The key was not saved: this computer has no store of passwords that Python can use. You can still start Fondale from a terminal where ANTHROPIC_API_KEY is set." if bad else "The key is saved.")
    print("New seabeds are written by Claude Code: " + code if code else "There is no key yet, so you can sail the example seabeds. For new ones run: python3 start.py key")


def blender():
    step("4 of 5  Blender"); p = subprocess.Popen([PY, "seabed/make.py", "--blender"], stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
    for l in p.stdout: print("\r\033[K" + l[4:].strip(), end="", flush=True)
    print()
    if p.wait(): return print("Until then you can sail the seabeds that came with Fondale.")
    for f in sorted(glob.glob("seabed/examples/*.json")):
        name = re.sub(r"[^a-z0-9]+", "_", json.load(open(f, encoding="utf-8"))["recipe"]["name"].lower()).strip("_")[:40]; w = os.path.join("worlds", name); old = w + ".shipped"
        if os.path.exists(os.path.join(w, "seabed.blend")): continue
        print("building", name.replace("_", " "), flush=True); os.path.exists(w) and os.replace(w, old); r = run("seabed/make.py", "--recipe", f, "--quick"); good = os.path.exists(os.path.join(w, "world.json")); print("  " + next((l[4:].strip() for l in reversed(r.stdout.splitlines()) if l.startswith("SAY Seabed ready" if good else "FAIL")), "done" if good else "it did not work"))
        good and os.path.exists(old + "/preview.jpg") and shutil.copy(old + "/preview.jpg", w)   # the same recipe gives the same seabed, so its picture still holds
        shutil.rmtree(old, ignore_errors=True) if good else os.path.exists(old) and os.replace(old, w)


def unity(which=None):
    step("5 of 5  Unity"); hub = {"mac": "/Applications/Unity/Hub/Editor/6000.*/Unity.app/Contents/MacOS/Unity", "linux": HOME + "/Unity/Hub/Editor/6000.*/Editor/Unity", "windows": r"C:\Program Files\Unity\Hub\Editor\6000.*\Editor\Unity.exe"}[SYSTEM]; exe = os.environ.get("UNITY") or next(iter(sorted(glob.glob(hub), key=lambda p: [int(n) for n in re.findall(r"\d+", p)], reverse=True)), None)
    if not which and os.path.exists(APP) and os.path.getmtime(APP) > newest("unity/Assets/**/*.cs", "unity/Assets/**/*.shader", "unity/Assets/**/*.uss"): return print("The app is built.")
    if not exe: return print("Unity 6 is not on this computer, so Fondale opens in the browser, with the same three tabs. For the Unity app install Unity 6 with Unity Hub and run this again.")
    v = re.search(r"6000\.\w+\.\w+", exe); v and open("unity/ProjectSettings/ProjectVersion.txt", "w").write(f"m_EditorVersion: {v[0]}\n"); print("Unity", v[0] if v else exe, "builds the app. The first time takes a few minutes.", flush=True)
    bad = subprocess.call([exe, "-batchmode", "-projectPath", os.path.join(ROOT, "unity"), "-executeMethod", "Fondale.Setup.Build", "-for", which or SYSTEM, "-logFile", os.path.join(ROOT, "unity_build.log")]); log = open("unity_build.log", encoding="utf-8", errors="replace").read().splitlines() if os.path.exists("unity_build.log") else []
    print(*dict.fromkeys(l for l in log if l.startswith("FONDALE") or bad and re.search(r"error CS|Shader error|another Unity instance|No valid Unity|[Ll]icens(e|ing).*(fail|invalid|expired|not |No )", l)), sep="\n")
    if bad: print("If the lines above speak of a licence: open Unity Hub once, sign in, and run this again. If the project is open in Unity: close it first. Everything Unity said is in unity_build.log.")


def show(browser=False):
    if browser or not os.path.exists(APP): return sys.exit(subprocess.call([PY, "-m", "fondale", "app"]))
    WINDOWS or os.chmod(APP, 0o755); subprocess.Popen(["open", "Fondale.app"] if MAC else [APP], cwd=ROOT, stdout=QUIET, stderr=QUIET, start_new_session=not WINDOWS); print("\nFondale is open.")


def trial():
    if not os.path.exists(APP): stop("There is no Unity app here yet. Run: python3 start.py build")
    shutil.rmtree("trial", ignore_errors=True); WINDOWS or os.chmod(APP, 0o755); print("The app sails by itself now. Leave its window in front."); subprocess.call([APP, "-trial", os.path.join(ROOT, "trial"), "-logFile", os.path.join(ROOT, "trial.log")]); r = os.path.join("trial", "report.txt"); print(open(r, encoding="utf-8").read()) if os.path.exists(r) else stop("The app stopped before its report. See trial.log")


if __name__ == "__main__":
    WINDOWS and os.system(""); what, more = (sys.argv[1:2] or [""])[0], sys.argv[2:]   # the empty command switches on colours in a Windows terminal
    if what in ("-h", "--help", "help"): sys.exit(__doc__)
    if what == "trial": trial(); sys.exit()
    python()
    if what == "key": key(True); sys.exit()
    engine()
    if what == "build": unity(",".join(more) or SYSTEM); sys.exit()
    key(); blender(); unity(); show(what == "browser")
