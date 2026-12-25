"""How long a sonar picture takes on this machine, one processor core, at the sizes used to time HoloOcean:  python tests/speed.py"""
import glob, json, os, platform, sys, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, ROOT)
import numpy as np
from fondale import engine as E

out = []
for f in sorted(glob.glob(os.path.join(ROOT, "worlds", "*", "world.json"))):
    t = time.time(); w = E.load(os.path.dirname(f)); E.L.sw_murk(w["murky"], 1); E.set_sonar("blueview900"); E.ping((30, 28, 4, 0, 0, 0)); first = time.time() - t
    for cells, beams in ((440, 261), (512, 512), (1024, 512)):
        E.set_sonar("blueview900", nr=cells, nb=beams, r0=.5, r1=10); T = []
        for k in range(120): p = (16 + .37 * k, 18 + 17 * (k % 7) / 6, 4, .3 * k, 0, 0); t = time.perf_counter(); E.ping(p); T.append(time.perf_counter() - t)   # all over the seabed, every heading
        out.append(dict(seabed=w["name"], things=len(w["things"]), triangles=w["triangles"], range_cells=cells, beams=beams, picture_ms=round(1000 * float(np.median(T)), 1), slowest_ms=round(1000 * max(T), 1), open_and_first_picture_s=round(first, 2)))
        print("{seabed:36s}{things:4d} things  {range_cells:4d} x {beams:3d}  {picture_ms:6.1f} ms, at most {slowest_ms:.0f}   opened in {open_and_first_picture_s:.1f} s".format(**out[-1]), flush=True)
json.dump(dict(machine=platform.platform(), processor=platform.processor(), pictures=out), open("speed_fondale.json", "w"), indent=1); print("written to speed_fondale.json")
