"""Does a seabed make sense? The guidelines as numbers.

The limits come out of GUIDELINES.md, which Claude reads too, so that what is said and what is tested cannot drift apart.
follow() works out the consequences from the causes, look() tests every rule, report() is what the app shows. Nothing here needs Blender or Claude."""
import copy, math, os, re
import numpy as np
import recipe as R, shapes as Q

HERE = os.path.dirname(os.path.abspath(__file__)); TEXT = open(os.path.join(HERE, "GUIDELINES.md"), encoding="utf-8").read()
L = {k: float(v) for v, k in re.findall(r"\[([\d.]+)\]\(#(\w+)\)", TEXT)}; NAMES = {int(n): t.strip() for n, t in re.findall(r"^### (\d+)\. (.+)$", TEXT, re.M)}
G, RHO, NU = 9.81, 1025., 1.36e-6                                 # gravity, and sea water of 10 degrees
NEAR, SHUT, OPEN = ("harbour", "marina", "canal", "pier"), ("harbour", "marina", "canal"), ("open coast", "offshore"); LOST = ("thrown in", "lost from a boat", "carried by the water")
DENSE = {"steel": 7850, "rust": 7850, "rubber": 1200, "tread": 1200, "wood": 1120, "treated wood": 1150, "concrete": 2400, "stone": 2650, "clay": 1900, "plastic": 1250, "rope": 1150, "glass": 2500, "growth": 1200, "foam": 380}   # kg to a cubic metre, wood soaked
FACTS = {"tyre": (9, 0), "bicycle": (15, 1.5), "barrel": (18, 1.2), "anchor": (60, 40), "crab pot": (15, 12), "mooring block": (870, 0), "pipe": (510, 0), "rowing boat": (90, 0), "chain": (60, 20), "ROV": (12, 0), "pallet": (22, 0), "shopping trolley": (22, 5), "timber pile": (500, 0), "brick": (2.7, 0), "plank": (16, 0), "log": (100, 0), "bottle": (.45, 0), "bucket": (1.2, 0), "traffic cone": (3.5, 0), "electric scooter": (14, 2), "car": (1200, .8), "boulder": (1400, 0)}   # weight in the air in kg, thinnest metal in mm
# longest side from and to in metres, years since there have been such things (and years since they were last made), L: they come from land
KNOWN = {n.strip(): (float(v[0]), float(v[1]), float(v[2]), float(v[3]) if len(v) > 3 and v[3] != "L" else 0, "L" in v) for e in """
amphora: .45 1.5 3600 1300 | cannonball: .06 .3 700 | cannon: .9 3.7 650 | anchor: .3 5 3000 | electric scooter, e-scooter: .9 1.4 10 L | motorbike, motorcycle, moped, scooter: 1.4 2.6 130 L | bicycle, bike: 1.4 1.95 140 L | shopping trolley, shopping cart: .8 1.2 90 L
traffic cone: .3 1 85 L | road sign, traffic sign, street sign: .4 3.5 110 L | lamp post, street lamp: 3 11 200 L | bench: 1 2.6 5000 L | pram, stroller: .7 1.3 160 L | washing machine: .75 1.1 110 L | fridge, refrigerator, freezer: .8 2.1 110 L | toilet: .5 .9 150 L | bathtub: 1.2 2 150 L | television: .3 1.7 90 L | computer, laptop: .2 .6 50 L
piano: 1.2 2.8 320 L | sofa, couch: 1.3 2.9 300 L | chair: .6 1.3 5000 L | table: .5 3 5000 L | safe: .3 1.8 200 L | car, taxi: 3.2 5.6 130 L | van: 4.3 7.5 125 L | bus: 6 19 125 L | truck, lorry: 4.5 19 125 L | tractor: 2.5 6.5 130 L | suitcase: .4 1 150 | phone: .1 .3 100
container: 2.4 14 70 | steel barrel, steel drum, oil drum, oil barrel: .5 1.2 120 | barrel, drum, keg, cask: .35 1.6 2000 | crate: .2 2.2 3000 | chest: .4 1.7 3000 | pallet: .8 1.5 100 | tyre, tire: .45 2.2 135 | wheel: .2 2.6 5000 | ladder: 1.2 12 5000 | rowing boat, rowboat, dinghy, skiff: 1.8 6.5 5000 | sailing boat, sailboat, yacht: 4 40 5000
fishing boat, trawler: 5 50 5000 | tugboat: 10 45 210 | kayak, canoe: 2.3 7.5 5000 | surfboard: 1.5 3.7 130 | jet ski: 2.2 3.8 55 | propeller: .15 10 190 | rudder: .4 9 3000 | outboard, outboard engine: .7 2.2 120 | engine: .3 5 230 | sea mine, naval mine: .6 2 165 | torpedo: 2.4 8.6 160 | bomb: .4 4.6 115 | depth charge: .4 1 112 | grenade: .05 .3 500
aircraft, airplane, aeroplane, plane: 5 45 120 | helicopter: 6 26 85 | statue: .3 7 5000 | column: .5 13 5000 | ship's bell: .12 1.5 1500 | brick: .15 .35 5000 | gas cylinder, gas bottle: .35 1.8 140 | bottle: .12 .45 2000 | bucket: .18 .5 3000 | helmet: .2 .45 4000 | life ring, lifebuoy: .4 .9 180 | buoy: .12 4.5 3000 | rov: .3 2.6 55 | auv, glider: .5 8 60 | drone: .2 1.6 30
crab pot, lobster pot, fish trap, creel: .35 1.8 5000 | concrete mattress: 2 11 60 | cable reel, cable drum: .4 5 170 | mooring block: .3 2.6 170 | oar, paddle: 1.2 5 5000""".replace("\n", "|").split("|") if ":" in e for names, v in [(e.split(":")[0], e.split(":")[1].split())] for n in names.split(",")}
LINES = {"power cable": (.06, .3), "cable": (.015, .06), "pipe": (.03, 1.6), "hose": (.02, .5), "rope": (.008, .1), "chain": (.02, .25)}; CUTS = {"anchor": (.1, 3, 60), "trawl": (.3, 3, 35), "keel": (.2, 2, 50)}   # widths in metres; widths, and the deepest in cm
BROKEN = re.compile(r"\b(broken|half|part|piece|shard|fragment|rest|remains|debris|collapsed|open|holed|rusted|eaten|torn|stock|ring|lid|handle|cut|crushed|skeleton|frame|rib|plate|planking|timber|wreck)s?\b", re.I)
clip = lambda v, a, b: min(b, max(a, v)); rad = math.radians


def known(name): k = max((k for k in KNOWN if re.search(rf"\b{re.escape(k)}(s|es)?\b", name.lower())), key=len, default=None); return KNOWN.get(k)
def grown(years): return .9 * (1 - math.exp(-max(0, years) / L["growth_years"]))
def natural(r): k = r["place"]["kind"]; return L.get("rough_shut" if k in SHUT else "rough_open" if k in ("bay", *OPEN) and r["bed"]["kind"] != "rock" else "rough_near", 0)
def light(kind, sight): return sight * L.get("grass_light" if kind == "seagrass" else "weed_light", 1.5)   # how deep it grows
def tall(c, q):
    """How tall weed grows: as its kind does, less where little light is left or where waves pull at it, and never out of the water."""
    if q["kind"] not in R.WEED: return 0
    z = c.depth(q["x"], q["y"]) if q["radius"] > 0 else c.r["water_depth_m"]; return round(min(R.WEED[q["kind"]][0] * clip(1.5 - z / max(light(q["kind"], c.p["sight_m"]), .1), .4, 1) * clip(1.15 - .5 * c.p["waves_m"], .5, 1), .75 * z), 2)
def haze(sight): return 1 / (1 + sight / 3)                       # what the picture and the water in it need: 0 clear, 1 very murky


class Sea:
    """The water at a place, and what it does to the bed."""
    def __init__(s, r):
        p, c = r["place"], r["current"]; s.h, s.kind, s.to, s.waves_to = r["water_depth_m"], r["bed"]["kind"], c["toward_deg"], p["waves_toward_deg"]; s.d = d = max(p["grain_mm"], .001) / 1000; s.soft, s.loose = s.kind in ("mud", "silt"), s.kind in ("sand", "gravel"); s.U, T = c["speed_m_s"], p["waves_s"]; w = (2 * math.pi / T) ** 2 / G; k = w
        for _ in range(200): k += .3 * (w / math.tanh(k * s.h) - k)   # the length of these waves in this depth
        s.T, s.Uw = T, math.pi * p["waves_m"] / 2 ** .5 / (T * math.sinh(min(k * s.h, 50))); s.A = s.Uw * T / (2 * math.pi); z = 2e-4 if s.soft else d / 12; q = max(s.Uw * s.A / NU, 1e-9)
        rub = 0 if s.Uw < 1e-3 else max(2 * q ** -.5, .0521 * q ** -.187) if s.soft else min(.3, 1.39 * (s.A / z) ** -.52); s.current, s.wave = RHO * (.4 / (math.log(s.h / z) - 1)) ** 2 * s.U ** 2, .5 * RHO * rub * s.Uw ** 2   # the pull of each at the bed in Pa
        s.D = D = (G * (2650 / RHO - 1) / NU ** 2) ** (1 / 3) * d; s.needs = L["mud_pull" if s.kind == "mud" else "silt_pull"] if s.soft else (.3 / (1 + 1.2 * D) + .055 * (1 - math.exp(-.02 * D))) * (2650 - RHO) * G * d if s.loose else 1e9
        s.pull = max(s.current, s.wave); s.by = "waves" if s.wave > s.current else "current"; s.theta = s.pull / ((2650 - RHO) * G * d); s.moves = s.loose and s.pull > s.needs; s.steep = L["slide_sand" if s.loose else "slide_mud"] if s.kind != "rock" else 89

    def ripples(s):
        """Height and length in metres, and which way the crests run. None where there are none."""
        if not s.moves or s.by == "current" and s.d * 1000 > L["ripple_grain"]: return None
        d, D = s.d, s.D
        if s.by == "current": a, b = (1.66 * D ** -1.3, 2.26 * D ** -1.3) if D > 1.58 else (.916, 1.25); h, l = 202 * d * D ** -.554 * clip((b - s.theta) / (b - a), 0, 1), d * (500 + 1881 * D ** -1.5)
        else: q = s.A / d; l = s.A / (1 + 1.87e-3 * q * (1 - math.exp(-(2e-4 * q) ** 1.5))); h = .15 * (1 - math.exp(-(5000 / q) ** 3.5)) * l
        return (h, l, ((s.to if s.by == "current" else s.waves_to) + 90) % 180) if h > .004 else None

    def why(s):
        """Why there are no ripples."""
        if not s.loose: return f"{s.kind} makes none"
        if not s.moves: return f"the water pulls at the bed with {s.pull:.2f} Pa and grains of {s.d * 1000:g} mm need {s.needs:.2f}"
        return f"a current makes none in grains of {s.d * 1000:g} mm" if s.by == "current" and s.d * 1000 > L["ripple_grain"] else "the water is so strong that it planes the bed flat"

    def hollow(s, wide, high):
        """Depth of the hollow around a thing, in metres."""
        if s.kind == "rock" or wide <= 0 or high <= 0: return 0.
        low, reach = min(high, L["scour"] * wide * (1 - math.exp(-1.2 * high / wide)) ** .7), s.Uw * s.T / wide; return low * max(clip(2 * math.sqrt(s.current / s.needs) - 1, 0, 1), 1 - math.exp(-.03 * (reach - 6)) if reach > 6 and s.wave > s.needs else 0)

    def sink(s, low, wide, long, kg, years, settling):
        """How far a thing goes under by itself, in metres. low: its height as it lies; kg: what is left of its weight under water; settling: cm of new mud a year."""
        if s.kind == "rock": return 0.
        if s.moves: return L["sink_sand"] * min(low, wide) * (1 - math.exp(-years / (.03 * max(1, (low / .3) ** 2))))   # larger things take longer
        firm = 1 if s.kind == "mud" else 4; a, b = L["mud_kpa"] * firm, L["mud_kpa_m"] * firm; return (max(0., (kg * G / 1000 / max(.5 * wide * long, 1e-4) - 6 * a) / (6 * b + 3)) if s.soft else 0) + settling * years / 100

    def carries(s, b, k=1., U=None):
        """Whether the water pushes a thing along: drag against friction."""
        z = .5 * b.low * k; u = (s.U if U is None else U) * min(1, z / (.32 * s.h)) ** (1 / 7) + s.Uw; return .5 * RHO * L["drag"] * .5 * b.long * b.low * k * k * u * u > L["friction"] * b.wet * k ** 3 * G


class Body:
    """What a look measures and weighs."""
    def __init__(s, r, look):
        own = next((q for q in r["designs"] if q["name"] == look), None); s.look, s.own = look, own is not None; s.stuff, s.parts = (own["stuff"], own["parts"]) if own else R.LIBRARY[look]; made = [Q.part(p) for p in s.parts]; s.V = V = np.concatenate([v for v, _ in made]); s.F = [f for _, f in made]; s.each = [v for v, _ in made]
        s.lo, s.hi = V.min(0), V.max(0); s.low, s.mid, s.long = sorted(map(float, s.hi - s.lo)); s.kg, s.metal = (own["kg"], own["metal_mm"]) if own else FACTS[look]; full = sum(abs(Q.volume(*m)) for m in made) * DENSE[s.stuff]; s.kg = s.kg if s.kg > 0 else .5 * full; s.wet = s.kg * max(.03, 1 - RHO / DENSE[s.stuff]); s.known = known(look); s.driven = s.lo[2] < -.05

    def stands(s, q):
        """Its corners as it is placed, and its height."""
        X = s.V * q["scale"] @ Q.turn(q["roll_deg"], -q["pitch_deg"], q["heading_deg"]).T; return X, float(np.ptp(X[:, 2]))


class Case:
    """A recipe with all that the rules ask about it."""
    def __init__(s, r, words=""):
        s.r, s.words, s.p, s.sea, s.made = r, words.lower(), r["place"], Sea(r), {}; s.wish = [str(q["look"]).lower() for q in r["asked"]]
        s.rows = [(f"things/{i}", q, s.body(q["look"]), 1, q["scale"]) for i, q in enumerate(r["things"])] + [(f"heaps/{i}", q, s.body(q["look"]), q["count"], (q["smallest"] + q["largest"]) / 2) for i, q in enumerate(r["heaps"])]

    def body(s, look):
        if look not in s.made: s.made[look] = Body(s.r, look)
        return s.made[look]
    def asked(s, look): return look.lower() in s.wish
    def depth(s, x, y): g = s.r["relief"]; a = rad(g["down_toward_deg"]); u = lambda x, y: x * math.cos(a) + y * math.sin(a); c = [u(i, j) for i in (0, R.AREA[0]) for j in (0, R.AREA[1])]; return s.r["water_depth_m"] + g["slope_m"] * R.drop(u(x, y) - (min(c) + max(c)) / 2, max(max(c) - min(c), 1e-6), g["slope_over_m"])

    def hard(s, q, things=True):
        """Whether there is something to hold on to inside a patch: other ground, stones, and for mussels also things."""
        near = lambda o, r: q["radius"] <= 0 or r <= 0 or math.hypot(o["x"] - q["x"], o["y"] - q["y"]) < .8 * q["radius"] + r
        return s.r["bed"]["kind"] in ("rock", "gravel") or any(o is not q and o["kind"] in ("rock", "gravel", "shells") and near(o, o["radius"]) for o in s.r["patches"]) or any(many(o) >= 3 and near(o, o["radius"]) for o in s.r["rocks"]) or things and any(b.stuff not in ("rope", "growth") and b.long > .3 and o["buried"] < .8 and near(o, o.get("radius", .3)) for _, o, b, _, _ in s.rows)


# ---- the consequences
def settles(c, q, b, k, stand):
    """The share of a thing's height that goes under."""
    if stand == "hang" or b.driven and stand == "as placed": return 0.
    low, wide, long = b.low * k, b.mid * k, b.long * k
    if stand == "as placed": X, low = b.stands(q); wide, long = sorted(map(float, np.ptp(X[:, :2], axis=0)))
    d = c.sea.sink(low, wide, long, b.wet * k ** 3, q["years"], c.p["silting_cm_year"]); n = q.get("count", 1); d /= max(1, n * wide * long / (math.pi * q["radius"] ** 2 + .1)) if n > 1 else 1; return clip(d / max(low, .01), 0, .85)   # in a pile only the lowest go under


def follow(r):
    """Whatever Claude left at -1 is worked out here. Give it a copy: the recipe keeps its -1, so that a change of cause changes the rest."""
    r["murky"] = round(haze(r["place"]["sight_m"]), 3); c = Case(r); w = c.sea.ripples()
    if w and not r["ripples"]: r["ripples"] = [dict(x=38, y=28, radius=0, height_cm=-1, length_m=-1, crest_deg=-1)]
    g, b = r["relief"], r["bed"]; g["natural_cm"] = natural(r) if g["natural_cm"] == -1 else g["natural_cm"]; b["patchy_db"] = L.get("patchy_db", 0) if b["patchy_db"] == -1 else b["patchy_db"]
    for q in r["patches"]: q["tall_m"] = tall(c, q) if q["tall_m"] == -1 else q["tall_m"] if q["kind"] in R.WEED else 0
    for q in r["ripples"] if w else []: q["height_cm"], q["length_m"], q["crest_deg"] = round(100 * w[0], 1) if q["height_cm"] == -1 else q["height_cm"], round(w[1], 3) if q["length_m"] == -1 else q["length_m"], round(w[2], 1) if q["crest_deg"] == -1 else q["crest_deg"]
    for at, q, b, n, k in c.rows: q["growth"] = round(grown(q["years"]), 2) if q["growth"] == -1 else q["growth"]; q["buried"] = round(settles(c, q, b, k, q.get("stand", "settle")), 2) if q["buried"] == -1 else q["buried"]
    for q in r["lines"]: d = q["diameter_m"]; q["growth"] = round(grown(q["years"]), 2) if q["growth"] == -1 else q["growth"]; q["buried"] = round(clip(c.sea.sink(d, d, 1, .785 * d * d * (DENSE[q["stuff"]] - RHO), q["years"], c.p["silting_cm_year"]) / d, 0, .85), 2) if q["buried"] == -1 else q["buried"]
    return r


# ---- the rules. Each says where it is broken, what is wrong, and what would help
RULES = {}
def rule(n): return lambda f: RULES.setdefault(n, f)
def apart(a, b, turn=360): return abs((a - b + turn / 2) % turn - turn / 2)


@rule(1)
def _(c):
    k, g = c.r["bed"]["kind"], c.p["grain_mm"]; lo, hi = {"mud": (0, L["mud"]), "silt": (L["mud"], L["silt"]), "sand": (L["silt"], L["sand"]), "gravel": (L["sand"], L["gravel"])}.get(k, (0, 1e9))
    if not lo <= g <= hi: yield "place/grain_mm", f"{g:g} mm is not {k}, which has {lo:g} to {hi:g} mm", "give the grain of this bed, or the bed of this grain"


@rule(2)
def _(c):
    s = c.sea
    if s.soft and s.pull > s.needs: yield "current/speed_m_s" if s.by == "current" else "place/waves_m", f"the {s.by} pull{'s' * (s.by == 'current')} at the bed with {s.pull:.2f} Pa and would carry the {s.kind} away at {s.needs:g}", "calmer water, or a bed of sand"


@rule(3)
def _(c):
    H, T, h = c.p["waves_m"], c.p["waves_s"], c.r["water_depth_m"]
    if H > L["wave_break"] * h: yield "place/waves_m", f"waves of {H:g} m break before they reach {h:g} m of water", f"at most {L['wave_break'] * h:.1f} m"
    if H > .05 and T < L["wave_steep"] * H ** .5 * .98: yield "place/waves_s", f"waves of {H:g} m do not come every {T:g} s", f"at least {L['wave_steep'] * H ** .5:.1f} s"
    if c.p["kind"] in SHUT and H > L["sheltered"]: yield "place/waves_m", f"waves of {H:g} m do not get into a {c.p['kind']}", f"at most {L['sheltered']:g} m"


@rule(4)
def _(c):
    w = c.sea.ripples()
    if not w: yield from ((f"ripples/{i}", "there can be no ripples: " + c.sea.why(), "take them out, or choose a grain and water that make them") for i in range(len(c.r["ripples"])))
    elif not c.r["ripples"]: yield "ripples", f"the {c.sea.by} move{'s' * (c.sea.by == 'current')} this sand, so it has ripples", f"about {100 * w[0]:.1f} cm high and {w[1]:.2f} m long, everywhere"


@rule(5)
def _(c):
    w = c.sea.ripples(); far = lambda a, b: abs(a / b - 1) * 100 > L["ripple_off"]
    if w: yield from ((f"ripples/{i}", f"ripples of {q['height_cm']:g} cm and {q['length_m']:g} m, where this sand and water make {100 * w[0]:.1f} cm and {w[1]:.2f} m", "-1 for both, or a grain and water that give the size that was asked for") for i, q in enumerate(c.r["ripples"]) if far(q["height_cm"], 100 * w[0]) or far(q["length_m"], w[1]))


@rule(6)
def _(c):
    w = c.sea.ripples()
    if w: yield from ((f"ripples/{i}", f"crests along {q['crest_deg']:g} degrees, but the {c.sea.by} sets them along {w[2]:.0f}", "-1") for i, q in enumerate(c.r["ripples"]) if apart(q["crest_deg"], w[2], 180) > L["crest_off"])


@rule(7)
def _(c):
    t = math.tan(rad(c.sea.steep)) * 1.02; deg = lambda v: f"{math.degrees(math.atan(v)):.0f} degrees steep, and {c.r['bed']['kind']} slides at {c.sea.steep:g}"
    for i, q in enumerate(c.r["mounds"]):
        if (v := 1.19 * abs(q["height_m"]) / q["radius"]) > t: yield f"mounds/{i}", deg(v), f"at most {t * q['radius'] / 1.19:.2f} m high or deep for this radius"
    for i, q in enumerate(c.r["channels"]):
        if (v := math.pi * abs(q["depth_m"]) / q["width"]) > t: yield f"channels/{i}", deg(v), f"at least {math.pi * abs(q['depth_m']) / t:.1f} m wide for this depth"
    for i, q in enumerate(c.r["scars"]):
        if (v := .0568 * q["depth_cm"] / q["width_m"]) > t: yield f"scars/{i}", deg(v), f"at most {17.6 * t * q['width_m']:.0f} cm deep for this width"


@rule(9)
def _(c):
    for i, q in enumerate(c.r["scars"]):
        a, b, deep = CUTS[q["cause"]]
        if not a <= q["width_m"] <= b or q["depth_cm"] > deep: yield f"scars/{i}", f"a scar of {q['width_m']:g} m by {q['depth_cm']:g} cm is not from a {q['cause']}", f"{a:g} to {b:g} m wide, at most {deep} cm deep"
        if q["cause"] == "trawl" and c.p["kind"] in SHUT: yield f"scars/{i}", f"nobody trawls in a {c.p['kind']}", "anchor or keel"
    if c.sea.moves: yield from ((f"{n}/{i}", f"it is {q['years']:g} years old, and this sand moves with every tide or storm", f"younger than {L['scar_years']:g} years, or none") for n in ("scars", "channels") for i, q in enumerate(c.r[n]) if q["years"] > L["scar_years"])


@rule(10)
def _(c):
    for i, q in enumerate(c.r["patches"]):
        if q["kind"] != "seagrass": continue
        z, deep, at = c.depth(q["x"], q["y"]) if q["radius"] > 0 else c.r["water_depth_m"], L["grass_light"] * c.p["sight_m"], f"patches/{i}"
        if z > deep: yield at, f"eelgrass at {z:.1f} m, where you see {c.p['sight_m']:g} m down: it gets light to {deep:.1f} m", "clearer water, less depth, or no eelgrass"
        if z < L["grass_top"]: yield at, f"eelgrass at {z:.1f} m is too shallow", "deeper"
        if c.r["bed"]["kind"] in ("mud", "gravel", "rock") or c.p["grain_mm"] < L["grass_grain"]: yield at, f"eelgrass on {c.r['bed']['kind']} of {c.p['grain_mm']:g} mm", "a bed of sand or coarse silt, or no eelgrass"
        if c.p["salt_psu"] < L["grass_salt"]: yield at, f"eelgrass in water of {c.p['salt_psu']:g} psu", f"at least {L['grass_salt']:g}, or no eelgrass"


@rule(11)
def _(c):
    for i, q in enumerate(c.r["patches"]):
        if (k := q["kind"]) not in R.WEED or k == "seagrass": continue
        z, deep = c.depth(q["x"], q["y"]) if q["radius"] > 0 else c.r["water_depth_m"], L["weed_light"] * c.p["sight_m"]
        if z > deep: yield f"patches/{i}", f"{k} at {z:.1f} m gets light only to {deep:.1f} m here", f"clearer water, less depth, or no {k}"
        if k != "turf" and not c.hard(q, False): yield f"patches/{i}", f"{k} with no stone to hold on to", f"rocks, gravel or a rock patch in the same place, or no {k}"


@rule(12)
def _(c): yield from ((f"patches/{i}", "mussels with nothing hard to hold on to", "shells, stones or things in the same place, or put the mussels where they are") for i, q in enumerate(c.r["patches"]) if q["kind"] == "mussels" and not c.hard(q))


@rule(13)
def _(c):
    if re.search(r"clean|new|overgrown|covered", c.words): return   # the wish says how overgrown it is
    for at, q, name in [(at, q, b.look) for at, q, b, _, _ in c.rows] + [(f"lines/{i}", q, q["name"]) for i, q in enumerate(c.r["lines"])]:
        if abs(q["growth"] - grown(q["years"])) > L["growth_off"] + .005: yield at, f"{name}: {100 * q['growth']:.0f} % overgrown after {q['years']:g} years, where {100 * grown(q['years']):.0f} % is usual", "-1, or the age that fits"


@rule(14)
def _(c):
    if re.search(r"bur(y|ied)|sunk in|half[- ]?(hidden|under)|covered|uncovered|exposed|bare", c.words): return
    for at, q, b, n, k in c.rows:
        if q.get("stand", "settle") != "settle": continue         # a wreck, a wall or a pile was put where it is
        v = settles(c, q, b, k, "settle")
        if abs(q["buried"] - v) > L["sink_off"] + .005: yield at, f"{b.look}: {100 * q['buried']:.0f} % under the bed after {q['years']:g} years, where {100 * v:.0f} % is what this bed and this water do", "-1, or the age that fits"


@rule(15)
def _(c):
    if c.p["salt_psu"] < L["worm_salt"]: return
    for at, q, name, stuff in [(at, q, b.look, b.stuff) for at, q, b, _, _ in c.rows] + [(f"lines/{i}", q, q["name"], q["stuff"]) for i, q in enumerate(c.r["lines"])]:
        if stuff == "wood" and q["years"] > L["wood_years"] and q["buried"] < L["wood_buried"] - .005: yield at, f"{name}: bare wood, {q['years']:g} years in water of {c.p['salt_psu']:g} psu and {100 * q['buried']:.0f} % under the bed. The shipworm has eaten what stands free", f"at least {L['wood_buried']:g} buried, treated wood, a younger thing, or only what the worm leaves: cargo, stone, metal"


@rule(16)
def _(c):
    for at, q, b, n, k in c.rows:
        if b.metal > 0 and b.stuff in ("steel", "rust") and not BROKEN.search(b.look) and q["years"] > (t := b.metal / L["rust"] * (2 if q["buried"] >= .5 else 1)): yield at, f"{b.look}: metal of {b.metal:g} mm is not whole after {q['years']:g} years", f"at most {t:.0f} years, or a design of what is left of it, with a name that says so (broken, open, remains)"


@rule(17)
def _(c):
    for at, q, b, n, k in c.rows:
        old, new = b.known[2:4] if b.known else (1e9, 0); old = min(old, {"plastic": 75, "rubber": 150}.get(b.stuff, 1e9))
        if q["years"] > old: yield at, f"{b.look}: {q['years']:g} years ago there was no such thing", f"at most {old:g} years"
        if q["years"] < new: yield at, f"{b.look}: nobody has made such things for {new:g} years", f"at least {new:g} years"


@rule(18)
def _(c):
    big = [q for _, q, b, _, k in c.rows if q["came_by"] in ("sank", "built or laid") and b.long * k >= 1.5] + [dict(x=p[0], y=p[1]) for q in c.r["lines"] for p in q["points"]]
    for at, q, b, n, k in c.rows:
        how, wished = q["came_by"], c.asked(b.look)
        if (b.known and b.known[4] or how == "thrown in") and how != "fell off" and c.p["kind"] not in NEAR and not wished: yield at, f"{b.look}: nobody throws one into the water {'offshore' if c.p['kind'] == 'offshore' else 'at an ' + c.p['kind'] if c.p['kind'] == 'open coast' else 'in a ' + c.p['kind']}", "leave it out, or choose something that a boat would lose there"
        if how == "fell off" and not any(math.hypot(o["x"] - q["x"], o["y"] - q["y"]) < L["fell_m"] + q.get("radius", 0) for o in big if o is not q): yield at, f"{b.look} fell off something, but nothing that it could have fallen from is within {L['fell_m']:g} m", "nearer to it, or another reason"
        if how == "carried by the water" and not c.sea.carries(b, k, max(.5, 2 * c.sea.U)): yield at, f"{b.look} of {b.kg * k ** 3:.0f} kg is too heavy for this water to have carried it", "another reason, or something lighter"


@rule(19)
def _(c):
    n = sum(n for _, q, b, n, _ in c.rows if q["came_by"] in LOST and not c.asked(b.look)); most = L["open_litter"] * R.AREA[0] * R.AREA[1] / 1e4
    if c.p["kind"] in OPEN and n > most: yield "things", f"{n} lost things on an open seabed of {R.AREA[0] * R.AREA[1] / 1e4:.2f} hectare", f"at most {most:.0f}, besides what was asked for"


@rule(20)
def _(c):
    f = 1 + L["size_off"] / 100
    for at, q, b, n, k in c.rows:
        if not b.known: continue
        a, z = b.known[0] / f * (.1 if BROKEN.search(b.look) else 1), b.known[1] * f; s = [b.long * v for v in ((q["scale"],) if "scale" in q else (q["smallest"], q["largest"]))]
        if min(s) < a or max(s) > z: yield at, f"{b.look}: {min(s) if min(s) < a else max(s):.2g} m long, where such things measure {b.known[0]:g} to {b.known[1]:g} m", "its real size"
    for i, q in enumerate(c.r["lines"]):
        k = next((k for k in LINES if k in q["name"].lower()), None)
        if k and not LINES[k][0] / f <= q["diameter_m"] <= LINES[k][1] * f: yield f"lines/{i}", f"a {k} is {LINES[k][0]:g} to {LINES[k][1]:g} m thick, not {q['diameter_m']:g}", "its real thickness"


@rule(21)
def _(c): yield from ((at, f"{b.look} of {b.kg * k ** 3:.1f} kg would roll away in this water and is only {100 * q['buried']:.0f} % under the bed", f"at least {L['held']:g} buried, calmer water, or something heavier") for at, q, b, n, k in c.rows if q.get("stand", "settle") == "settle" and q["buried"] < L["held"] - .005 and c.sea.carries(b, k))


def skin(V, F, a): return Q.fine(V, Q.triangles(F), a, np.zeros(len(Q.triangles(F)), int))[0]


TOUCH = {}
def groups(b):
    """The parts of a thing, in groups that touch, and the width of the gap between the first two groups."""
    n, name = len(b.each), str(b.parts)
    if n < 2: return [[0]], 0.
    if name in TOUCH: return TOUCH[name]
    a = max(L["gap_cm"] / 100, .01 * b.long); P = [skin(v, f, a) for v, f in zip(b.each, b.F)]; low = np.floor(b.lo / a) - 1; _, my, mz = (np.floor(b.hi / a) - low + 2).astype("i8").tolist(); at = [np.unique(((k := (np.floor(p / a) - low).astype("i8"))[:, 0] * my + k[:, 1]) * mz + k[:, 2]) for p in P]; code, who = np.concatenate(at), np.repeat(np.arange(n), [len(c) for c in at]); o = np.argsort(code); code, who = code[o], who[o]; root = list(range(n))
    def top(i):
        while root[i] != i: i = root[i]
        return i
    for step in (0, *((dy * mz + dz) for dy in (0, 1) for dz in (-1, 0, 1) if dy or dz > 0), *((my + dy) * mz + dz for dy in (-1, 0, 1) for dz in (-1, 0, 1))):   # two parts touch if they have points in the same or in neighbouring small boxes
        lo, hi = np.searchsorted(code, code + step), np.searchsorted(code, code + step, "right")
        for k in range(int((hi - lo).max(initial=0))): w = lo + k < hi; [root.__setitem__(top(int(v) // n), top(int(v) % n)) for v in np.unique(who[w] * n + who[lo[w] + k])]
    g = {}; [g.setdefault(top(i), []).append(i) for i in range(n)]; g = sorted(g.values(), key=len, reverse=True); gap = 0.
    if len(g) > 1: A, B = (np.concatenate([P[i] for i in q]) for q in g[:2]); A, B = A[::len(A) // 1500 + 1], B[::len(B) // 1500 + 1]; gap = float(np.sqrt(((A[:, None] - B[None]) ** 2).sum(2)).min())
    TOUCH[name] = g, gap; return g, gap


@rule(22)
def _(c):
    for i, d in enumerate(c.r["designs"]):
        if not d["parts"]: continue
        g, gap = groups(c.body(d["name"]))
        if len(g) > 1: yield f"designs/{i}", f"{d['name']} is in {len(g)} pieces: parts {', '.join(map(str, g[1][:6]))} hang {100 * gap:.0f} cm away from the rest", "move them until they touch, or give the loose piece a design of its own"
    put = [(at, q, b) for at, q, b, _, _ in c.rows if q.get("stand") == "as placed"][:60]; boxes = []
    for at, q, b in put:
        X, tall = b.stands(q); P = np.concatenate([skin(v * q["scale"], f, .12) for v, f in zip(b.each, b.F)]) @ Q.turn(q["roll_deg"], -q["pitch_deg"], q["heading_deg"]).T; P += [q["x"], q["y"], 0 if b.driven else -X[:, 2].min() - q["buried"] * tall]; boxes.append((P.min(0), P.max(0), {tuple(v) for v in np.unique(np.round(P / .12).astype("i8"), axis=0).tolist()}))
    for i in range(len(put)):
        for j in range(i):
            if (boxes[i][0] > boxes[j][1]).any() or (boxes[j][0] > boxes[i][1]).any(): continue
            v = 100 * len(boxes[i][2] & boxes[j][2]) / min(len(boxes[i][2]), len(boxes[j][2]))
            if v > L["overlap"]: yield put[i][0], f"{put[i][2].look} and {put[j][0]} {put[j][2].look} are in the same place", "move one of them"


@rule(23)
def _(c):
    r = c.r; there = {}
    for _, q, b, n, _ in c.rows: there[b.look.lower()] = there.get(b.look.lower(), 0) + n
    for q in r["lines"]: there[q["name"].lower()] = there.get(q["name"].lower(), 0) + 1
    for q in r["patches"]: there[q["kind"]] = there.get(q["kind"], 0) + 1
    there[r["bed"]["kind"]] = max(1, there.get(r["bed"]["kind"], 0)); there.update({k: 1 for k in ("ripples", "rocks", "scars", "mounds", "channels") if r[k]})
    if c.words and not r["asked"]: yield "asked", "it does not say where each part of the wish is", "one row for each"
    for i, q in enumerate(r["asked"]):
        look, n = str(q["look"]).strip().lower(), max(1, q["how_many"])
        if look == "depth":
            if abs(r["water_depth_m"] - q["how_many"]) > .3 and 2 <= q["how_many"] <= 8: yield "water_depth_m", f"asked for {q['how_many']:g} m, and it is {r['water_depth_m']:g}", "the depth that was asked for"
        elif look not in there: yield f"asked/{i}", f"nothing here is called {q['look']}, which should show \"{q['words']}\"", "add it, or name what shows it"
        elif there[look] < n: yield f"asked/{i}", f"{there[look]} of {q['look']}, and {n:g} were asked for", "add the rest"
    if (m := re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m|metres?|meters?)\s+(?:deep|of water|depth)", c.words)) and 2 <= (v := float(m[1].replace(",", "."))) <= 8 and abs(r["water_depth_m"] - v) > .3: yield "water_depth_m", f"the wish says {v:g} m deep, and it is {r['water_depth_m']:g}", "the depth that was asked for"
    if r["things"]:
        q = r["things"][0]
        if (d := math.hypot(q["x"] - R.AREA[0] / 2, q["y"] - R.AREA[1] / 2)) > L["middle_m"]: yield "things/0", f"the main thing, {q['look']}, is {d:.0f} m from the middle", f"at most {L['middle_m']:g} m"
        if (names := [w for w in c.wish if w in {t["look"].lower() for t in r["things"]}]) and q["look"].lower() not in names: yield "things/0", f"the first thing is {q['look']}, but {names[0]} was asked for", "put what was asked for first"


@rule(24)
def _(c):
    r = c.r; area = R.AREA[0] * R.AREA[1]; used = sum(n * b.mid * b.long * k * k * .7 for _, _, b, n, k in c.rows)
    used += sum(share(q) * min(math.pi * q["radius"] ** 2, area) for q in r["rocks"])
    if 100 * (1 - used / area) < L["free"]: yield "things", f"only {100 * (1 - used / area):.0f} % of the bed is free", f"at least {L['free']:g} %"
    if r["things"]:
        q = r["things"][0]; b = c.body(q["look"]); up = b.stands(q)[1] if q["stand"] == "as placed" else b.low * q["scale"]; up = up if q["stand"] == "hang" else up * (1 - q["buried"]) + min(0, b.lo[2]) * (q["stand"] == "as placed"); db = R.STUFF[b.stuff][0] - r["bed"]["echo_db"]
        if up < L["main_up"] and (db < L["main_db"] or b.long * q["scale"] < .5 or up < .05): yield "things/0", f"the main thing, {q['look']}, rises {100 * up:.0f} cm above the bed and echoes {db:+.0f} dB against it", "less buried, larger, or of something that echoes more"


@rule(25)
def _(c):
    v, n = c.r["relief"]["natural_cm"], natural(c.r)
    if not re.search(r"flat|smooth|even|level", c.words) and not .4 * n <= v <= 2.5 * n: yield "relief/natural_cm", f"the ground changes by {v:g} cm over a metre, where {n:g} cm is usual in such a place", "-1"


@rule(26)
def _(c):
    most = max(map(share, c.r["rocks"]), default=0)
    if re.search(r"(stone|rock\w*|boulder|rubble)s? reef|stenrev", f"{c.words} {c.r['name'].lower()}") and 100 * most < L["reef_cover"]: yield "rocks", f"it is called a stone reef, and stones cover {100 * most:.0f} % of its ground", f"cover {L['reef_cover'] / 100:g} or more in the middle, 0.1 to 0.25 around it"


@rule(27)
def _(c):
    for i, q in enumerate(c.r["patches"]):
        if q["kind"] in R.WEED and q["tall_m"] > L["weed_tall"] * R.WEED[q["kind"]][0]: yield f"patches/{i}", f"{q['kind']} of {q['tall_m']:g} m, which grows to about {R.WEED[q['kind']][0]:g} m", "-1"


def carried(c):
    """The share of the ground that carries something taller than 10 cm."""
    a = R.AREA[0] * R.AREA[1]; s = sum(min(math.pi * q["radius"] ** 2, a) / a * q["cover"] * (min(1, WEED[2] * math.pi * (WEED[1] * q["tall_m"] / 2 + .05) ** 2 * 2.2) if (WEED := R.WEED.get(q["kind"])) and q["tall_m"] > .1 else .5 if q["kind"] in ("rock", "mussels") else 0) if q["radius"] > 0 else q["cover"] * (1 if q["kind"] in R.WEED and q["tall_m"] > .1 else .5 if q["kind"] in ("rock", "mussels") else 0) for q in c.r["patches"])
    s += sum(share(q) * min(math.pi * q["radius"] ** 2, a) / a for q in c.r["rocks"])
    return min(1, s + sum(n * b.mid * b.long * k * k * .7 for _, _, b, n, k in c.rows) / a)
def size(q, u): p = L.get("stone_power", 2.6); return q["small_m"] * (1 - u * (1 - (max(q["large_m"], 1.01 * q["small_m"]) / q["small_m"]) ** -p)) ** (-1 / p)   # rule 26: u from 0 to 1
def under(q): return .66 * float((size(q, (np.arange(4000) + .5) / 4000) ** 2).mean())   # square metres of ground under one stone
def many(q): return -100 * math.log(1 - q["cover"]) / under(q) if "cover" in q else q["per_100_m2"]   # stones on 100 square metres; they lie where they fall, so some lie on others
def share(q): return 1 - math.exp(-many(q) / 100 * under(q))


@rule(29)
def _(c):
    if c.p["kind"] not in SHUT or re.search(r"bare|empty|clean|flat|only sand|dredged", c.words) or c.r["water_depth_m"] > L["weed_light"] * c.p["sight_m"]: return
    v = 100 * carried(c)
    if v < L["alive"]: yield "patches", f"only about {v:.0f} % of this lit harbour ground carries anything taller than 10 cm", f"at least {L['alive']:g} %: weed on stones, eelgrass, mussels, more stones"


COUNT = sorted(n for n in NAMES if n in RULES or n in (8, 26, 28))   # the rules that are in GUIDELINES.md and have a test here; the builder sees to 8, 26 and 28


def look(r, words=""):
    """Tests every rule that is in GUIDELINES.md. Give it a recipe that follow() has been through."""
    c, out = Case(r, words), []
    for n in COUNT:
        try: out += [dict(rule=n, at=at, said=said, do=do) for at, said, do in (RULES[n](c) if n in RULES else ())]
        except KeyError as e: out.append(dict(rule=n, at="GUIDELINES.md", said=f"the number {e} is missing, so this rule was not tested", do="put it back"))
    return out


# ---- what the app shows
def because(r):
    """In plain sentences: from the causes to what they did."""
    c = Case(r); s, p = c.sea, r["place"]; w = r["ripples"][0] if r["ripples"] and s.ripples() else None; bed = r["bed"]["kind"]; ways = ("east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"); t = [f"{p['kind'][0].upper() + p['kind'][1:]}, {r['water_depth_m']:g} m deep. {bed[0].upper() + bed[1:]}" + (f" of {p['grain_mm']:g} mm" if bed != "rock" else "") + f", {p['salt_psu']:g} psu of salt, and you see {p['sight_m']:g} m."]
    t.append(f"The current reaches {s.U:g} m/s towards the {ways[round(s.to / 45) % 8]}, the waves {p['waves_m']:g} m. " + (f"That moves the {bed}: ripples of {w['height_cm']:g} cm, {100 * w['length_m']:.0f} cm apart." if w else f"That moves the {bed}, but {s.why()}." if s.moves else f"That does not move the {bed}, so there are no ripples."))
    d = s.hollow(1, 1); t.append(f"Around a thing of 1 m it digs a hollow of {100 * d:.0f} cm." if d > .03 else "It is too weak to dig hollows around things.")
    if any(b.stuff == "wood" for _, _, b, _, _ in c.rows): t.append(f"Bare wood lasts {L['wood_years']:g} years: there is enough salt for the shipworm." if p["salt_psu"] >= L["worm_salt"] else "Wood lasts for centuries: there is too little salt for the shipworm.")
    if any(q["kind"] == "seagrass" for q in r["patches"]): t.append(f"Eelgrass gets light down to {L['grass_light'] * p['sight_m']:.1f} m.")
    if r["things"]: q = r["things"][0]; t.append(f"{q['look'][0].upper() + q['look'][1:]}: {q['came_by']} {age(q['years'])}, {100 * q['growth']:.0f} % overgrown, {100 * q['buried']:.0f} % under the bed.")
    return t


def age(y): return f"{y:.0f} years ago" if y >= 1.5 else "a year ago" if y > .75 else f"{max(1, round(12 * y))} month{'s' * (round(12 * y) > 1)} ago"


def finished(r, steep):
    """What only the finished seabed can tell."""
    s = Sea(r); return [dict(rule=7, at="the finished seabed", said=f"it is {steep:.0f} degrees steep in places, and {s.kind} slides at {s.steep:g}", do="lower or wider forms")] if 7 in NAMES and steep > s.steep + 5 else []


def places(things, ground):
    """How a SLAM finds its way here: where there is something to recognise, and what stands in surroundings that look like others."""
    P = [(q["name"], (q["lo"][0] + q["hi"][0]) / 2, (q["lo"][1] + q["hi"][1]) / 2) for q in things if not q["name"].endswith("rope") and q["hi"][2] - ground(q["x"], q["y"]) > .12 and q["hi"][0] - q["lo"][0] < 30]
    if not P: return ["For the SLAM: nothing stands out here, so it has only the ground to go by."]
    X = np.array([p[1:] for p in P]); D = np.hypot(*(X[:, None] - X[None]).transpose(2, 0, 1)); gx, gy = np.meshgrid(np.arange(12, 65, 2), np.arange(10, 47, 2)); near = (np.hypot(gx[..., None] - X[:, 0], gy[..., None] - X[:, 1]).min(2) < 8).mean(); like = 0
    round_ = [sorted((P[j][0], D[i, j]) for j in range(len(P)) if j != i and D[i, j] < 10) for i in range(len(P))]
    for i, a in enumerate(round_): like += len(a) > 2 and any(P[k][0] == P[i][0] and sum(any(n == m and abs(d - e) < .3 for m, e in b) for n, d in a) >= .8 * max(len(a), len(b)) for k, b in enumerate(round_) if k != i)
    return [f"For the SLAM: something to recognise within 8 m in {100 * near:.0f} % of the area." + (f" {like} of {len(P)} things stand in surroundings that look like others." if like else " No two places look alike.")]


def report(r, words="", seen=(), more=()):
    """How many rules hold, why, and what is broken. seen: findings from the finished seabed; more: what it adds to the reasons."""
    f = look(r, words) + list(seen); bad = {q["rule"] for q in f}; return dict(holds=len(COUNT) - len(bad), of=len(COUNT), because=because(r) + list(more), rules=[dict(n=n, name=NAMES[n], ok=n not in bad, said="; ".join(q["said"] for q in f if q["rule"] == n)[:400]) for n in COUNT])


def table(depth=4.4):
    """What grain and water give, for Claude to choose from."""
    base = dict(water_depth_m=depth, bed=dict(kind="sand"), current=dict(toward_deg=0, speed_m_s=0), place=dict(grain_mm=.2, waves_m=0, waves_s=3, waves_toward_deg=0)); flows = [(u, 0, 3) for u in (.2, .3, .4, .6, .8)] + [(0, .3, 3), (0, .6, 4), (0, 1., 5), (0, 1.5, 7), (0, 2, 9)]; rows = ["| grain | " + " | ".join(f"current {u:g} m/s" if u else f"waves {h:g} m, {t:g} s" for u, h, t in flows) + " |", "|" + "---|" * (len(flows) + 1)]
    for g in (.1, .2, .3, .5, 1, 2):
        cells = []
        for u, h, t in flows: q = copy.deepcopy(base); q["place"].update(grain_mm=g, waves_m=h, waves_s=t); q["current"]["speed_m_s"] = u; w = Sea(q).ripples(); cells.append(f"{100 * w[0]:.1f} x {100 * w[1]:.0f}" if w else "none")
        rows.append(f"| {g:g} mm | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def change(r, changes):
    """Puts Claude's repairs into the recipe. Each is a path such as things/0/buried and a value in JSON."""
    import json; bad = []
    for q in changes:
        keys = [k for k in str(q["path"]).strip("/ ").split("/") if k]; at = r
        try:
            for k in keys[:-1]: at = at[int(k)] if isinstance(at, list) else at[k]
            k, v = keys[-1], None if q["op"] == "remove" else json.loads(q["value"])
            if isinstance(at, list):
                if q["op"] == "remove": at[int(k)] = None         # taken out at the end, so that the numbers of the others stay
                elif q["op"] == "add" or k == "-": at.append(v)
                else: at[int(k)] = v
            elif isinstance(at.get(k), list) and q["op"] == "add": at[k].append(v)
            elif q["op"] == "remove": at[k] = [] if isinstance(at.get(k), list) else at.get(k)
            else: at[k] = v
        except (KeyError, IndexError, ValueError, TypeError): bad.append(q["path"])
    for v in r.values():
        if isinstance(v, list): v[:] = [q for q in v if q is not None]
    return bad
