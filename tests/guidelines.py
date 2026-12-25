"""Do the guidelines work?

    python tests/guidelines.py                  the test itself: the examples must pass, and 57 mistakes made on purpose must each be caught
    python tests/guidelines.py --ask 10         asks Claude for 10 seabeds in three ways: with the form alone, with the guidelines to read, and with everything. Counts the broken rules
    python tests/guidelines.py --pictures       builds what was asked and puts the pictures in random order, for people to judge without knowing which is which
    python tests/guidelines.py --judged         reads their marks

What the first number can and cannot say: a seabed made by someone who has read the rules breaks fewer of them, so counting broken rules alone goes round in a circle. The judges, and a finder trained on each kind and tried on real sonar, do not."""
import copy, csv, glob, json, math, os, random, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "seabed")); import numpy as np, recipe as R, sense as S
OUT = os.path.join(ROOT, "trial_guidelines"); ARMS = {"plain": "the form alone", "told": "guidelines to read", "full": "guidelines, laws, test and repair"}
WISHES = ["a muddy harbour with a sunken car and some bicycles", "a wooden sailing ship from 1750 off the coast of Spain, 5 m deep", "big sand ripples on an open coast and one lost anchor", "an eelgrass meadow in a Danish fjord with a sunken dinghy", "a canal in Amsterdam full of bicycles, 3 m deep", "a power cable in a trench across a sandy bay, partly washed free", "a kelp forest on rocks with lost lobster pots", "a wooden ship from 1628 in the inner Baltic, nearly whole", "a gravel bed in a strong tidal strait with a pipeline", "an old marina with ropes, chains, mooring blocks and mussels",
          "a sunken fishing boat of steel from the 1970s on silt", "a naval mine from 1943 on sand, 6 m deep", "under a busy pier at night, with fallen tools and shells", "a Greek wreck with amphorae in clear water", "a trawled fishing ground with a net caught on a boulder", "a dredged harbour basin with propeller hollows, tyres and oil barrels", "an empty sandy bay with a single traffic cone", "a shipping container that fell off a ship last winter, offshore", "a river mouth with tree trunks and a drowned bridge pile", "shopping trolleys and electric scooters below a quay in Copenhagen"]


def example(n): q = json.load(open(os.path.join(ROOT, "seabed", "examples", n + ".json"), encoding="utf-8")); return q["words"], R.check(q["recipe"])[0]
def broken(r, words="", work=True): r = copy.deepcopy(r); r = R.check(r)[0]; return sorted({f["rule"] for f in S.look(S.follow(r) if work else r, words)})
def put(r, path, v): S.change(r, [dict(op="add" if path.endswith("/-") else "set", path=path, value=json.dumps(v))])
THING = dict(look="tyre", came_by="thrown in", years=3, stand="settle", x=40, y=20, height_m=0, heading_deg=0, pitch_deg=0, roll_deg=0, scale=1, buried=-1, growth=-1); HEAP = dict(look="bottle", came_by="lost from a boat", years=2, x=30, y=20, radius=6, count=12, smallest=1, largest=1, buried=-1, growth=-1)
PATCH = dict(x=20, y=40, radius=5, kind="mussels", cover=.5); SCAR = dict(cause="anchor", years=1, x=38, y=28, radius=20, count=4, length_m=10, width_m=.4, depth_cm=5, heading_deg=0, spread_deg=20); WAVY = dict(x=38, y=28, radius=0, height_cm=-1, length_m=-1, crest_deg=-1); far = dict(THING, x=66, y=6)
POLE = dict(name="pole", stuff="concrete", kg=900, metal_mm=0, parts=[R.P("cylinder", (.4, .4, 3), (0, 0, 1))]); LOOSE = dict(name="crane", stuff="steel", kg=900, metal_mm=8, parts=[R.P("box", (2, 1, 1), (0, 0, .5)), R.P("cylinder", (.2, .2, 3), (0, 0, 3))])
MISTAKES = [  # the rule, the example, and what is done to it
    (1, "muddy_harbour", {"place/grain_mm": .3}), (1, "amphora_wreck", {"place/grain_mm": 5}), (2, "muddy_harbour", {"current/speed_m_s": .7}), (2, "old_pier", {"place/waves_m": 1.5, "place/waves_s": 6}), (3, "amphora_wreck", {"place/waves_m": 3.5, "place/waves_s": 8}), (3, "amphora_wreck", {"place/waves_s": 2}), (3, "muddy_harbour", {"place/waves_m": 1., "place/waves_s": 4}),
    (4, "muddy_harbour", {"ripples/-": WAVY}), (4, "damaged_cable", {"ripples/-": WAVY}), (4, "amphora_wreck", {"ripples": []}), (5, "amphora_wreck", {"ripples/0/length_m": 1.2}), (5, "amphora_wreck", {"ripples/0/height_cm": 15}), (6, "amphora_wreck", {"ripples/0/crest_deg": 100}), (7, "damaged_cable", {"mounds/0/height_m": 1.5}), (7, "damaged_cable", {"channels/2/width": 1.2}), (7, "damaged_cable", {"scars/0/depth_cm": 20}),
    (9, "damaged_cable", {"scars/0/cause": "trawl", "scars/0/depth_cm": 38, "scars/0/width_m": 3}), (9, "muddy_harbour", {"scars/0/cause": "trawl"}), (9, "amphora_wreck", {"scars/-": SCAR}), (10, "old_pier", {"place/sight_m": 2}), (10, "amphora_wreck", {"place/salt_psu": 3}), (10, "muddy_harbour", {"patches/-": dict(PATCH, kind="seagrass")}), (11, "damaged_cable", {"patches/-": dict(PATCH, kind="kelp", x=66, y=8, radius=3)}), (11, "damaged_cable", {"patches/-": dict(PATCH, kind="kelp", x=60, y=41), "place/sight_m": 2}), (12, "muddy_harbour", {"patches/-": dict(PATCH, x=68, y=48, radius=3)}),
    (13, "muddy_harbour", {"things/0/growth": 0}), (14, "damaged_cable", {"things/8/buried": .8}), (14, "amphora_wreck", {"heaps/0/buried": .05}), (15, "amphora_wreck", {"things/0/buried": .2}), (15, "old_pier", {"designs/0/stuff": "wood"}), (15, "muddy_harbour", {"things/0/years": 40}), (16, "muddy_harbour", {"things/3/years": 60}), (16, "old_pier", {"things/-": dict(THING, look="car", years=50)}), (17, "muddy_harbour", {"things/11/years": 30}), (17, "amphora_wreck", {"heaps/0/years": 300}),
    (18, "damaged_cable", {"things/-": dict(THING, look="bicycle")}), (18, "damaged_cable", {"things/-": dict(far, came_by="fell off", x=3, y=52)}), (18, "damaged_cable", {"things/-": dict(THING, look="mooring block", came_by="carried by the water")}), (19, "damaged_cable", {"place/kind": "offshore", "heaps/-": HEAP}), (20, "amphora_wreck", {"heaps/0/largest": 3}), (20, "damaged_cable", {"lines/0/diameter_m": .3}), (20, "muddy_harbour", {"things/1/scale": 2}), (21, "old_pier", {"place/grain_mm": 8, "bed/kind": "gravel", "current/speed_m_s": 1., "heaps/-": HEAP}),
    (22, "old_pier", {"designs/-": LOOSE}), (22, "old_pier", {"designs/-": POLE, "things/-": dict(THING, look="pole", came_by="built or laid", stand="as placed", x=60, y=12), "heaps/0/count": 1, "things/30": None}), (23, "muddy_harbour", {"asked/1/how_many": 40}), (23, "muddy_harbour", {"asked/-": dict(words="a cannon", look="cannon", how_many=1)}), (23, "muddy_harbour", {"things/0/x": 14, "things/0/y": 12}), (24, "muddy_harbour", {"things/-": dict(THING, look="car", years=5), "rocks/0/per_100_m2": 60, "rocks/0/radius": 30, "rocks/0/small_m": 1, "rocks/0/large_m": 2.5}), (24, "damaged_cable", {"things/0": dict(THING, look="plank", came_by="lost from a boat", years=1, buried=.9)}),
    (11, "weedy_slope", {"rocks": [], "patches/8/kind": "sand", "patches/9/kind": "sand"}), (25, "weedy_slope", {"relief/natural_cm": .5}), (25, "damaged_cable", {"relief/natural_cm": 14}), (26, "stone_reef", {f"rocks/{i}/cover": .1 for i in range(4)}), (27, "stone_reef", {"patches/0/tall_m": 2.4}), (29, "weedy_slope", {"patches": [], "rocks": []}), (29, "muddy_harbour", {"patches": []})]


def itself():
    bad = 0
    for n in ("muddy_harbour", "amphora_wreck", "damaged_cable", "old_pier", "weedy_slope", "stone_reef"): w, r = example(n); b = broken(r, w); bad += bool(b); print(f"{n:16s} {'all hold' if not b else 'BROKEN ' + str(b)}")
    seen = set()
    for rule, n, what in MISTAKES:
        w, r = example(n); before = set(broken(r, w))
        for path, v in what.items(): path == "things/30" and put(r, "things/-", dict(r["things"][-1])) or path != "things/30" and put(r, path, v)
        b = broken(r, w, work=what != {"ripples": []}); ok = rule in b and rule not in before; seen.add(rule); bad += not ok; print(f"{'caught' if ok else 'MISSED'}  rule {rule:2d}  {n:15s} {json.dumps(what)[:76]:76s}" + (f"  and with it {[q for q in b if q != rule]}" if len(b) > ok else ""))
    left = [n for n in S.COUNT if n not in seen and n not in (8, 28)]; print(f"\n{len(MISTAKES)} mistakes on purpose, {bad} failures. Rules without a mistake: {left or 'none'}. Rules 8 and 28 are worked out by the builder, so nobody can break them."); return bad


def ask(n, model, level):
    os.makedirs(OUT, exist_ok=True); rows = []
    for k, w in enumerate(WISHES[:n]):
        for arm in ARMS:
            f = os.path.join(OUT, f"{k + 1:02d}_{arm}.json")
            if not os.path.exists(f):
                R.SPENT.clear(); print(f"\n{k + 1} of {n}, {ARMS[arm]}: {w}", flush=True); r = R.write(w, model, level, say=lambda *a: print("  ", *a, flush=True), arm=arm); json.dump(dict(words=w, arm=arm, model=model, dollars=round(sum(R.SPENT), 4), recipe=r), open(f, "w"), indent=1)
            q = json.load(open(f)); found = S.look(S.follow(copy.deepcopy(R.check(q["recipe"])[0])), w); rows.append(dict(wish=k + 1, arm=arm, rules_broken=len({x["rule"] for x in found}), findings=len(found), rules=" ".join(map(str, sorted({x["rule"] for x in found}))), dollars=q["dollars"]))
    with open(os.path.join(OUT, "result.csv"), "w", newline="") as f: c = csv.DictWriter(f, rows[0].keys()); c.writeheader(); c.writerows(rows)
    print(f"\nBroken rules in one seabed, of {len(S.RULES)}, mean over {n} wishes (and where 95 % of resampled means lie):"); table(rows, "rules_broken"); print("\nHow often each rule was broken:")
    for i in sorted(S.RULES): c = {a: sum(str(i) in q["rules"].split() for q in rows if q["arm"] == a) for a in ARMS}; any(c.values()) and print(f"  {i:2d} {S.NAMES[i][:58]:58s} " + "  ".join(f"{a} {v}" for a, v in c.items()))
    print(f"\nCost: {sum(q['dollars'] for q in rows):.2f} dollars at the list price. All of it is in {OUT}")


def table(rows, what):
    g = np.random.default_rng(1); v = {a: np.array([float(q[what]) for q in rows if q["arm"] == a]) for a in ARMS}
    for a, x in v.items(): b = x[g.integers(len(x), size=(4000, len(x)))].mean(1) if len(x) else np.zeros(1); print(f"  {ARMS[a]:36s} {x.mean() if len(x) else float('nan'):5.2f}   ({np.quantile(b, .025):.2f} to {np.quantile(b, .975):.2f})")


def pictures():
    import make; f = sorted(glob.glob(os.path.join(OUT, "[0-9]*_*.json"))); blind = os.path.join(OUT, "judge"); shutil.rmtree(blind, ignore_errors=True); os.makedirs(blind); order = list(range(1, len(f) + 1)); random.Random(7).shuffle(order); key = []
    for k, p in zip(order, f): q = json.load(open(p)); print(f"building {len(key) + 1} of {len(f)}", flush=True); w = make.build(R.check(q["recipe"])[0], OUT, q["words"]); shutil.copy(os.path.join(w, "preview.jpg"), os.path.join(blind, f"{k:03d}.jpg")); key.append((k, q["arm"], q["words"]))
    csv.writer(open(os.path.join(OUT, "key_do_not_show.csv"), "w", newline="")).writerows([("picture", "arm", "wish"), *sorted(key)]); csv.writer(open(os.path.join(blind, "marks.csv"), "w", newline="")).writerows([("picture", "wish", "could_be_real_1_to_5"), *[(k, w, "") for k, _, w in sorted(key)]]); print("The pictures and marks.csv are in", blind, "\nGive them to divers and geologists. They do not know which is which. Then run this with --judged")


def judged():
    key = {q["picture"]: q["arm"] for q in csv.DictReader(open(os.path.join(OUT, "key_do_not_show.csv")))}; rows = [dict(arm=key[q["picture"]], mark=q["could_be_real_1_to_5"]) for f in glob.glob(os.path.join(OUT, "judge", "*.csv")) for q in csv.DictReader(open(f)) if q["could_be_real_1_to_5"].strip()]; print(f"{len(rows)} marks, 1 could never be real, 5 could be a photograph:"); table(rows, "mark")


if __name__ == "__main__":
    a = sys.argv[1:]; opt = lambda n, d: a[a.index(n) + 1] if n in a and a.index(n) + 1 < len(a) else d
    if "--ask" in a: ask(min(len(WISHES), int(opt("--ask", 10))), opt("--model", "claude-opus-5-6"), int(opt("--detail", 2)))
    elif "--pictures" in a: pictures()
    elif "--judged" in a: judged()
    else: sys.exit(bool(itself()))
