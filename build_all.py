"""Builds the sonar engine that comes with Fondale for Linux and Windows, from any computer:  pip install ziglang, then python build_all.py      On a Mac start.py builds it by itself. `python build_all.py web` builds the one for the browser."""
import glob, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "native"); SRC = sorted(glob.glob(os.path.join(ROOT, "src", "*.c")))
def cc(*how): subprocess.check_call([sys.executable, "-m", "ziglang", "cc", "-O3", "-ffast-math", "-fvisibility=hidden", *SRC, *how])


if __name__ == "__main__":
    if sys.argv[1:] == ["web"]:
        names = sorted({m for f in SRC for m in re.findall(r"API [^(]*?[ *](sw_\w+)\(", open(f).read())} - {"sw_dbg"}); out = os.path.join(ROOT, "web", "sw.wasm")
        cc("-target", "wasm32-wasi", "-mexec-model=reactor", "-msimd128", "-lm", *["-Wl,--export=" + n for n in ["malloc", "free", *names]], "-Wl,--strip-all", "-Wl,--initial-memory=67108864", "-Wl,--max-memory=2147483648", "-Wl,-z,stack-size=1048576", "-o", out); print("sw.wasm", os.path.getsize(out)); sys.exit()
    os.makedirs(OUT, exist_ok=True); cc("-target", "x86_64-linux-gnu.2.28", "-mcpu=haswell", "-shared", "-s", "-fPIC", "-lm", "-o", os.path.join(OUT, "libfondale.so")); cc("-target", "x86_64-windows-gnu", "-mcpu=haswell", "-shared", "-s", "-o", os.path.join(OUT, "fondale.dll"))
    [os.remove(q) for e in ("pdb", "lib") for q in glob.glob(os.path.join(OUT, "*." + e))]; print({n: os.path.getsize(os.path.join(OUT, n)) for n in sorted(os.listdir(OUT))})
