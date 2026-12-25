"""The picture of a seabed, for the eye alone: what the sonar hears is already written. Every plant of the list gets its true shape, the ground gets grains, shells and worm casts,
silt lies on whatever looks up, the light is soft and green, small things drift in front of the lens, and the lens has a depth of field. Called by build.py, inside Blender."""
import bpy, math
import numpy as np
import recipe as R, sense as S

hexa = lambda c: np.array([int(c[k:k + 2], 16) for k in (1, 3, 5)], "f4") / 255
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


class Shape:
    """Corners, triangles and colours of one thing, put together from strips."""
    def __init__(s): s.V, s.F, s.C, s.n = [], [], [], 0
    def add(s, V, F, C): s.V.append(V); s.F.append(F + s.n); s.C.append(np.broadcast_to(C, V.shape)); s.n += len(V)
    def strip(s, p, side, w, c, across=3, ruffle=None, up=None):
        """A band along the points p, w wide on each side, across corners wide; ruffle: how far each corner leaves the band"""
        k = len(p); u = np.linspace(-1, 1, across)[None, :, None]; V = p[:, None] + u * (side * np.asarray(w)[:, None])[:, None]; V = V if ruffle is None else V + ruffle[..., None] * up[:, None]; i = np.arange(k * across).reshape(k, across); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4); s.add(V.reshape(-1, 3).astype("f4"), np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), np.repeat(np.broadcast_to(c, (k, 3)), across, 0))
    def done(s): return np.concatenate(s.V), np.concatenate(s.F), np.clip(np.concatenate(s.C), 0, 1)


def bladderwrack(r):
    """Flat fronds that fork again and again, with pairs of bladders; one metre tall, to be scaled."""
    s = Shape(); dark, tip = hexa("#3b3316"), hexa("#85713a"); ball = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1.7], [0, 0, -1.7]], "f4"); tri = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    def frond(p, d, side, level):
        L = (.27, .2, .17, .14, .11, .08)[level] * r.uniform(.75, 1.2); n = np.cross(d, side); t = np.linspace(0, 1, 4)[:, None]; d2 = unit(d + side * r.normal() * .22 + n * r.normal() * .22 + [0, 0, .16 - .06 * level]); q = p + L * (t * d + t * t * .5 * (d2 - d)); g = (level + t) / 6; w = np.interp(t[:, 0], [0, .5, 1], [.7, 1, .9]) * (.016 - .0008 * level); s.strip(q, side, w, (dark + (tip - dark) * g ** 1.4) * r.uniform(.8, 1.2))
        if 1 < level < 5 and r.uniform() < .55: [s.add(ball * .011 + q[2] + k * side * .012, tri, tip * .95) for k in (-1, 1)]
        if level < 5 and (level < 3 or r.uniform() < .85):
            a = r.uniform(.24, .5); turn = r.normal() * .5; n2 = np.cross(d2, side); sd = unit(side * math.cos(turn) + n2 * math.sin(turn)); [frond(q[-1], unit(d2 * math.cos(a) + k * sd * math.sin(a)), unit(np.cross(np.cross(d2 * math.cos(a) + k * sd * math.sin(a), sd), d2 * math.cos(a) + k * sd * math.sin(a))), level + 1) for k in (-1, 1)]
    for _ in range(r.integers(6, 11)): a = r.uniform(0, 6.28); lean = r.uniform(.15, 1.1); d = np.array([math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean)]); frond(np.array([math.cos(a), math.sin(a), 0]) * .03, d, unit(np.cross(d, [math.sin(a + .5), math.cos(a), .3])), 0)
    return s.done()


def kelp(r):
    """Sugar kelp, one ruffled strap that arches over, or oarweed, a stem with a hand of straps."""
    s = Shape(); a, b = hexa("#5a3f14"), hexa("#9a7431"); hand = r.uniform() < .35
    for _ in range(1 if hand else r.integers(1, 4)):
        t = np.linspace(0, 1, 72); az = r.uniform(0, 6.28); out = np.array([math.cos(az), math.sin(az), 0]); side = np.array([-math.sin(az), math.cos(az), 0]); far, top = r.uniform(.6, 1.25), r.uniform(.75, 1.05); up = np.array([0, 0, 1.])
        path = lambda t, far, top, bend: out * (far * t ** 1.35)[:, None] + up * (top * np.sin(np.minimum(t * 1.55, 1.57) + np.maximum(t - 1, 0)) * (1 - bend * np.clip(t - .45, 0, 1) ** 1.3))[:, None] + side * (.10 * np.sin(3 * t + az))[:, None]
        if hand:
            stem = np.linspace(0, .16, 12); q = path(stem, far * .7, top * 1.1, 0); s.strip(q, side, np.full(12, .012), a * .7); s.strip(q, unit(np.cross(side, out + up)), np.full(12, .012), a * .7); k = r.integers(6, 10); h = q[-1]
            for j in range(k): v = (j - (k - 1) / 2) / k * 1.7; u = np.linspace(0, 1, 16); e = unit(out * math.cos(v) + side * math.sin(v)); L = r.uniform(.6, .95); p = h + e * (L * u ** 1.1)[:, None] + up * (.32 * np.sin(2.2 * u) - .55 * u ** 2 * r.uniform(.6, 1.2))[:, None]; sd = unit(np.cross(e, up)); s.strip(p, sd, np.interp(u, [0, .25, .8, 1], [.035, .04, .035, .006]), (a + (b - a) * u[:, None] * .8) * r.uniform(.85, 1.15), 3, .012 * np.sin(9 * u + r.uniform(0, 6))[:, None] * np.array([1, 0, -1.])[None], np.tile(up, (16, 1)))
            continue
        t = np.linspace(0, 1, 120); q = path(t, far, top, r.uniform(.7, 1.3)); tan = unit(np.gradient(q, axis=0)); nrm = unit(np.cross(tan, side)); tw = (.55 * np.sin(3.1 * t + az) + .25 * np.sin(7.3 * t + 2 * az))[:, None] * t[:, None]; sd, up_ = side * np.cos(tw) + nrm * np.sin(tw), nrm * np.cos(tw) - side * np.sin(tw); ease = lambda x: (lambda k: k * k * (3 - 2 * k))(np.clip(x, 0, 1))
        w = np.maximum(r.uniform(.045, .08) * ease((t - .10) / .25) * (1 - ease((t - .74) / .27)) ** .6 * (1 + .10 * np.sin(31 * t + az) + .08 * np.sin(57 * t + 3 * az)), np.where(t < .2, .006, .0015)); u = np.linspace(-1, 1, 13)[None]; T_ = t[:, None]; f = r.uniform(48, 74); swell = .6 + .4 * np.sin(6 * T_ + 2 * az)
        ruffle = w[:, None] * (.62 * np.abs(u) ** 2 * swell * np.sin(f * T_ + 1.7 * np.sign(u) + 1.1 * np.sin(8 * T_ + az)) + .10 * (1 - u * u) * np.sin(118 * T_ + 7 * np.sin(4 * u)) * np.sin(5.5 * u + 9 * T_))
        s.strip(q, sd, w, a, 13, ruffle, up_); m = r.uniform(size=(30, 3)); near = np.exp(-((T_[..., None] - m[None, None, :, 0]) / .02) ** 2 - ((u[..., None] - 2 * m[None, None, :, 1] + 1) / .22) ** 2).max(-1) * (r.uniform() < .6); k = np.clip(.18 + .5 * T_ + .22 * np.abs(u) + .16 * np.sin(23 * T_ + 3 * az) * np.sin(17 * T_ + 3 * u) + .12 * r.normal(size=(120, 13)), 0, 1)[..., None]; C = (a * .75 + (b * .85 - a * .75) * k) * r.uniform(.75, 1.15); s.C[-1] = (C + (np.array([.50, .47, .38]) - C) * (.55 * near[..., None])).reshape(-1, 3)
    return s.done()


def string_weed(r):
    s = Shape(); c = hexa("#7d7038")
    for _ in range(r.integers(3, 8)):
        t = np.linspace(0, 1, 16)[:, None]; a, f = r.uniform(0, 6.28), r.uniform(0, 6.28); d = np.array([math.cos(a), math.sin(a), 0]); e = np.array([-d[1], d[0], 0]); L = r.uniform(.6, 1.05); p = d * .02 + d * (.10 * t ** 2 * r.uniform(.2, 1.6)) + e * (.025 * np.sin(5 * t + f) * t) + [0, 0, 1] * (L * t); [s.strip(p, v, np.interp(t[:, 0], [0, .1, .9, 1], [.0016, .0024, .0022, .0006]), c * r.uniform(.7, 1.2) * (.7 + .5 * t), 2) for v in (d, e)]
    return s.done()


def seagrass(r):
    """A tuft of eelgrass, bent towards x by the current."""
    s = Shape(); g, old = hexa("#4c6b2c"), hexa("#6d6236")
    for _ in range(r.integers(9, 17)):
        t = np.linspace(0, 1, 10)[:, None]; a = r.normal() * .9; o = np.array([r.normal() * .05, r.normal() * .05, 0]); L, b = r.uniform(.55, 1.1), r.uniform(.25, .8); d = np.array([math.cos(a), math.sin(a), 0]); p = o + d * (L * b * t ** 1.8) + [0, 0, 1] * (L * (t - .28 * b * t ** 2.4)); v = r.uniform(0, 3.14); sd = np.array([math.cos(v), math.sin(v), .1]); q = r.uniform() ** 2; c = (g + (old - g) * np.clip(q + .5 * t ** 2 * r.uniform(0, 1.4), 0, 1)) * r.uniform(.75, 1.25); s.strip(p, sd, np.interp(t[:, 0], [0, .1, .93, 1], [.006, .0075, .0065, .002]), c, 2)
    return s.done()


def turf(r):
    """A soft cushion of fine threads."""
    s = Shape(); c = hexa(r.choice(["#4a3322", "#4f4726", "#5a2f27", "#3f4023"]))
    for _ in range(230):
        t = np.linspace(0, 1, 4)[:, None]; a, lean = r.uniform(0, 6.28), 1.35 * r.uniform() ** .7; d = np.array([math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean)]); o = np.array([math.cos(a), math.sin(a), 0]) * .35 * r.uniform() ** .5; w = r.normal(size=3) * .18; p = o + d * (t * r.uniform(.5, 1)) + w * t ** 2; s.strip(p, unit(np.cross(d, r.normal(size=3))), np.interp(t[:, 0], [0, .5, 1], [.010, .012, .003]), c * r.uniform(.6, 1.5) * (.6 + .6 * t), 2)
    return s.done()


def shell(r, dark):
    """Half a mussel, or a cockle, one unit long, lying on its rim."""
    a, b = np.meshgrid(np.linspace(0, 6.28, 19), np.linspace(0, 1, 6)); x, y = np.cos(a) * b, np.sin(a) * b * (.48 if dark else .9) * (1 + (.25 * np.cos(a) if dark else 0)); z = .30 * np.sqrt(np.maximum(1 - b * b, 0)) * (1 + (.03 * np.cos(22 * np.arctan2(y, x + 1.05)) if not dark else 0)); V = np.stack([x, y, z], 2) / 2; i = np.arange(V[..., 0].size).reshape(a.shape); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4); c = hexa("#23273a") if dark else hexa("#cfc6b2"); s = Shape(); s.add(V.reshape(-1, 3).astype("f4"), np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), (c * (.75 + .5 * b.ravel()[:, None]) * r.uniform(.8, 1.15))); return s.done()


def cast(r):
    """What a lugworm leaves on the sand: a heap of coils."""
    s = Shape(); t = np.linspace(0, 1, 90)[:, None]; a = 6.28 * 4.5 * t; R_ = .42 * (1 - .75 * t); p = np.concatenate([R_ * np.cos(a + .6 * np.sin(5 * a)), R_ * np.sin(a) * .9, .08 + .5 * t ** 1.4 + .05 * np.sin(3 * a)], 1); d = unit(np.gradient(p, axis=0)); e = unit(np.cross(d, [0, 0, 1])); [s.strip(p, unit(e * math.cos(k) + np.cross(d, e) * math.sin(k)), np.full(90, .085), hexa("#8b8064") * r.uniform(.9, 1.1), 2) for k in (0, .8, 1.6, 2.4)]; return s.done()


def twig(r):
    s = Shape(); t = np.linspace(-.5, .5, 9)[:, None]; p = np.concatenate([t, .06 * np.sin(4 * t + r.uniform(0, 6)), .03 + .02 * np.cos(5 * t)], 1); [s.strip(p, np.array([0, math.cos(k), math.sin(k)]), np.interp(t[:, 0], [-.5, .5], [.022, .010]), hexa("#3c2f22") * r.uniform(.8, 1.4), 2) for k in (0, 1.05, 2.1)]; return s.done()


# ---- into Blender
def many(name, protos, at, size, turn, tilt, mat, g, seed, mesh):
    """Puts copies of a few shapes at many places: each place is one square, whose side is the size of the copy."""
    r = np.random.default_rng(seed); which = r.integers(len(protos), size=len(at)); a = turn[:, None]; X = np.concatenate([np.cos(a), np.sin(a), 0 * a], 1); n = unit(np.concatenate([tilt, np.ones((len(at), 1))], 1)); X = unit(X - (X * n).sum(1, keepdims=True) * n); Y = np.cross(n, X)
    for k, (V, F, C) in enumerate(protos):
        w = which == k
        if not w.any(): continue
        h = size[w][:, None] / 2; Q4 = np.stack([at[w] - X[w] * h - Y[w] * h, at[w] + X[w] * h - Y[w] * h, at[w] + X[w] * h + Y[w] * h, at[w] - X[w] * h + Y[w] * h], 1).reshape(-1, 3).astype("f4"); base = mesh(f"{name} {k} places", Q4, np.arange(len(Q4)).reshape(-1, 4), g, [mat], soft=0); o = mesh(f"{name} {k}", V, F, g, [mat], colours=C, soft=179); o.parent = base; base.instance_type = "FACES"; base.use_instance_faces_scale = True; base.instance_faces_scale = 1; base.show_instancer_for_render = False; base.show_instancer_for_viewport = False


class Nodes:
    """A few words for building materials."""
    def __init__(s, m): m.use_nodes = True; s.t = m.node_tree; s.t.nodes.clear()
    def __call__(s, kind, *into, **v):
        q = s.t.nodes.new("ShaderNode" + kind); [setattr(q, a, b) for a, b in v.items()]
        for k, x in enumerate(into):
            if x is None: continue
            i = q.inputs[k]; s.t.links.new(x, i) if isinstance(x, bpy.types.NodeSocket) else setattr(i, "default_value", x)
        return q
    def math(s, op, a, b=0.): return s("Math", a, b, operation=op).outputs[0]
    def ramp(s, x, a, b, lo=0., hi=1.): q = s("MapRange", x, a, b, lo, hi); q.clamp = True; return q.outputs[0]
    def mix(s, f, a, b, how="MIX"): return s("MixRGB", f, a, b, blend_type=how).outputs[0]


def water(q, skin, fog, k):
    """What is left of a skin seen through metres of water, and the green light the water adds on the way"""
    d = q("CameraData").outputs["View Distance"]; f = q.math("SUBTRACT", 1., q.math("EXPONENT", q.math("MULTIPLY", d, -k))); f = q.math("MULTIPLY", f, q("LightPath").outputs["Is Camera Ray"]); e = q("Emission", [*map(float, fog), 1]); o = q("OutputMaterial"); q.t.links.new(q("MixShader", f, skin, e.outputs[0]).outputs[0], o.inputs["Surface"])


def skin(name, fog, k, rough=.7, thin=0., vary=.0, silt=0., bump=0., scale=30., picture=None, ground=False, wet=.25, stone=False):
    """A material for the picture: colour of the corners or of a map, a little different for every copy, with silt where it looks up."""
    m = bpy.data.materials.new(name); q = Nodes(m); g = q("NewGeometry"); pos = g.outputs["Position"]
    if picture: c = q("TexImage"); c.image = picture; c.interpolation = "Cubic"; c = c.outputs["Color"]
    else: c = q("VertexColor", layer_name="colour").outputs["Color"]
    if vary: r = q("ObjectInfo").outputs["Random"]; c = q("HueSaturation", q.ramp(r, 0., 1., .5 - .03 * vary, .5 + .03 * vary), q.ramp(q.math("FRACT", q.math("MULTIPLY", r, 7.3)), 0., 1., .75, 1.1), q.ramp(q.math("FRACT", q.math("MULTIPLY", r, 13.7)), 0., 1., 1 - .45 * vary, 1 + .5 * vary), 1., c).outputs[0]
    n1 = q("TexNoise"); n1.inputs["Scale"].default_value = scale; n1.inputs["Detail"].default_value = 8; q.t.links.new(pos, n1.inputs["Vector"]); n1 = n1.outputs[0]; height = n1
    if ground:   # grains, dark and light bits of shell, a film of brown algae in the hollows, broad patches of finer and coarser sand
        v = q("TexVoronoi"); v.inputs["Scale"].default_value = 75; q.t.links.new(pos, v.inputs["Vector"]); w = q("TexVoronoi"); w.inputs["Scale"].default_value = 28; q.t.links.new(pos, w.inputs["Vector"]); b = q("TexNoise"); b.inputs["Scale"].default_value = 1.7; b.inputs["Detail"].default_value = 5; q.t.links.new(pos, b.inputs["Vector"]); f = q("TexNoise"); f.inputs["Scale"].default_value = 260; f.inputs["Detail"].default_value = 3; q.t.links.new(pos, f.inputs["Vector"])
        c = q.mix(1., c, q("CombineColor", *[q.ramp(b.outputs[0], .32, .7, lo, hi) for lo, hi in ((.72, 1.22), (.76, 1.16), (.70, 1.10))]).outputs[0], "MULTIPLY"); c = q.mix(1., c, q("CombineColor", *[q.ramp(n1, .3, .72, .62, 1.3)] * 3).outputs[0], "MULTIPLY"); c = q.mix(1., c, q("CombineColor", *[q.ramp(f.outputs[0], .3, .7, .78, 1.25)] * 3).outputs[0], "MULTIPLY")
        s1 = q("SeparateColor", w.outputs["Color"]); near = lambda d, r_: q.math("LESS_THAN", d, r_); c = q.mix(q.math("MULTIPLY", q.math("GREATER_THAN", s1.outputs[0], .90), near(w.outputs["Distance"], .30)), c, [.62, .58, .48, 1]); c = q.mix(q.math("MULTIPLY", q.math("LESS_THAN", s1.outputs[1], .12), near(w.outputs["Distance"], .33)), c, [.03, .03, .035, 1]); s2 = q("SeparateColor", v.outputs["Color"]); c = q.mix(q.math("MULTIPLY", q.math("GREATER_THAN", s2.outputs[0], .8), near(v.outputs["Distance"], .36)), c, q.mix(s2.outputs[1], [.09, .075, .055, 1], [.42, .37, .28, 1]))
        height = q.math("ADD", q.math("MULTIPLY", n1, 1.2), q.math("ADD", q.math("MULTIPLY", f.outputs[0], .25), q.math("MULTIPLY", q.math("SUBTRACT", .5, v.outputs["Distance"]), .25)))
    if stone:   # crusts of brown and red algae, bare grey between, barnacles in clusters, a skin that is rough at every size
        noise = lambda size, more=6: (lambda t: (t.inputs["Scale"].__setattr__("default_value", size), t.inputs["Detail"].__setattr__("default_value", more), q.t.links.new(pos, t.inputs["Vector"]), t.outputs[0])[-1])(q("TexNoise")); big, mid, fine = noise(1.6), noise(7), noise(70); v = q("TexVoronoi"); v.inputs["Scale"].default_value = 42; q.t.links.new(pos, v.inputs["Vector"])
        c = q.mix(1., c, q("CombineColor", *[q.ramp(mid, .3, .7, .55, 1.4)] * 3).outputs[0], "MULTIPLY"); c = q.mix(1., c, q("CombineColor", *[q.ramp(fine, .3, .7, .7, 1.3)] * 3).outputs[0], "MULTIPLY"); c = q.mix(q.math("MULTIPLY", q.ramp(big, .46, .56), .75), c, [.075, .062, .035, 1]); c = q.mix(q.math("MULTIPLY", q.ramp(noise(3.1), .54, .60), .6), c, [.13, .055, .05, 1])
        on = q.math("MULTIPLY", q.math("LESS_THAN", v.outputs["Distance"], .3), q.math("MULTIPLY", q.ramp(noise(2.3), .50, .56), q.math("GREATER_THAN", q("SeparateColor", v.outputs["Color"]).outputs[0], .35))); c = q.mix(on, c, [.50, .48, .40, 1]); height = q.math("ADD", q.math("MULTIPLY", n1, .9), q.math("ADD", q.math("MULTIPLY", fine, .3), q.math("ADD", q.math("MULTIPLY", mid, 1.6), q.math("MULTIPLY", on, .3))))
    if silt:
        up = q("SeparateXYZ", g.outputs["Normal"]).outputs[2]; a = q("TexNoise"); a.inputs["Scale"].default_value = 6; a.inputs["Detail"].default_value = 6; q.t.links.new(pos, a.inputs["Vector"]); s_ = q.math("MULTIPLY", q.ramp(up, .35, .95), q.ramp(a.outputs[0], .35, .62, .25, 1.)); c = q.mix(q.math("MULTIPLY", s_, silt), c, [.235, .205, .135, 1])
    p = q("BsdfPrincipled"); q.t.links.new(c, p.inputs["Base Color"]); p.inputs["Roughness"].default_value = rough; sp = p.inputs.get("Specular IOR Level") or p.inputs.get("Specular")
    if sp: sp.default_value = wet
    if bump: b = q("Bump"); b.inputs["Strength"].default_value = .8; b.inputs["Distance"].default_value = bump; q.t.links.new(height, b.inputs["Height"]); q.t.links.new(b.outputs["Normal"], p.inputs["Normal"])
    s = p.outputs[0]
    if thin: t = q("BsdfTranslucent"); q.t.links.new(c, t.inputs[0]); s = q("MixShader", thin, s, t.outputs[0]).outputs[0]
    water(q, s, fog, k); return m


def close(rec, h, low, P, A, seed, D):
    """Everything that is only for the picture. low: the ground without the stones that have a shape of their own. D: build.py, with its tools. Returns how far the camera looks."""
    s = bpy.context.scene; c = s.camera; e = np.array(c.location); m = c.matrix_world; a = math.atan2(-m[1][2], -m[0][2]); aim = np.array([-m[0][2], -m[1][2], -m[2][2]]); r = np.random.default_rng(seed + 95); g = D.group("Picture"); far = bpy.data.objects["Seabed"]; RES, W, H, NX, NY, STEP = D.RES, D.W, D.H, D.NX, D.NY, D.STEP; sight = rec["place"]["sight_m"]; k = float(np.clip(.62 / sight, .05, .24)); open_ = rec["place"]["kind"] in S.OPEN; fog = np.array([.016, .105, .110]) if open_ else np.array([.040, .125, .085])
    # the ground: fine in front of the camera, coarse behind
    cx, cy = e[0] + 6.5 * math.cos(a), e[1] + 6.5 * math.sin(a); i0, i1, j0, j1 = (int(np.clip(v / RES / STEP, 0, n // STEP - 1)) * STEP for v, n in ((cx - 9, NX), (cx + 9, NX), (cy - 9, NY), (cy + 9, NY))); z = low[j0:j1 + 1, i0:i1 + 1]; ny, nx = z.shape; gx, gy = np.meshgrid((np.arange(nx) + i0 + .5) * RES, (np.arange(ny) + j0 + .5) * RES); i = np.arange(nx * ny).reshape(ny, nx); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4)
    bed = skin("ground for the picture", fog, k, .92, silt=0., bump=.018, scale=22., picture=A, ground=True, wet=.12); o = D.mesh("near", np.stack([gx, gy, z], 2).reshape(-1, 3), f, g, [bed]); u = o.data.uv_layers.new(name="map"); u.data.foreach_set("uv", np.stack([gx / W, gy / H], 2).reshape(-1, 2)[f.ravel()].astype("f4").ravel())
    d = far.data; v = np.empty(3 * len(d.vertices), "f4"); d.vertices.foreach_get("co", v); v = v.reshape(-1, 3); F = np.empty(4 * len(d.polygons), "i4"); d.polygons.foreach_get("vertices", F); F = F.reshape(-1, 4); at = v[F].mean(1); out = (at[:, 0] < gx[0, 0] + .03) | (at[:, 0] > gx[0, -1] - .03) | (at[:, 1] < gy[0, 0] + .03) | (at[:, 1] > gy[-1, 0] - .03); o = D.mesh("away", v, F[out], g, [bed]); u = o.data.uv_layers.new(name="map"); u.data.foreach_set("uv", (v[F[out].ravel()][:, :2] / [W, H]).astype("f4").ravel())
    tilt = lambda x, y, q: np.stack([D.sample(h, x - q, y) - D.sample(h, x + q, y), D.sample(h, x, y - q) - D.sample(h, x, y + q)], 1) / (2 * q)
    # the plants, each at its place and height
    flow = math.radians(S.Sea(rec).to)
    if len(P):
        w = P[:, :2] - e[:2]; dist = np.hypot(*w.T); off = np.abs((np.arctan2(w[:, 1], w[:, 0]) - a + np.pi) % (2 * np.pi) - np.pi); P = P[(dist > .4 + 1.6 * P[:, 2]) & ((dist < 1.4) | (off < .8)) & (dist < min(30, 5 * sight))]
        for n, (kind, make, copies, thin, rough, vary) in enumerate((("bladderwrack", bladderwrack, 7, .22, .5, .9), ("kelp", kelp, 11, .42, .6, .7), ("string weed", string_weed, 5, .2, .6, .6), ("seagrass", seagrass, 7, .35, .5, .7), ("turf", turf, 8, .25, .9, .9))):
            p = P[P[:, 4] == R.SORT[kind]]
            if len(p): t = r.uniform(0, 6.283, len(p)) if kind != "seagrass" else flow + r.normal(size=len(p)) * .5; tall = p[:, 2] * {"turf": 1.25, "kelp": 1.05}.get(kind, 1.08); many(kind, [make(np.random.default_rng(seed + 100 * n + q)) for q in range(copies)], np.column_stack([p[:, 0], p[:, 1], D.sample(h, p[:, 0], p[:, 1]) - .012]), tall, t, .35 * tilt(p[:, 0], p[:, 1], .1) + r.normal(size=(len(p), 2)) * .06, skin(kind + " for the picture", fog, k, rough, thin, vary, silt=.35 if kind in ("turf", "bladderwrack") else .22, wet=.4, bump=.004 if kind == "kelp" else 0., scale=38.), g, seed + 5 + n, D.mesh)
    # what lies about: shells, small stones, worm casts, twigs
    sand = rec["bed"]["kind"] in ("sand", "silt", "mud"); area = 60.; th = a + r.uniform(-.75, .75, 9000); q = 9.5 * r.uniform(0, 1, 9000) ** .5; X, Y = e[0] + q * np.cos(th), e[1] + q * np.sin(th); j = 0; from shapes import rock, triangles
    stones_ = [(lambda V, F: (V.astype("f4"), triangles(F), np.broadcast_to(np.array(c_, "f4"), V.shape)))(*rock(1, .8, .55, seed + 300 + n, 1)) for n, c_ in enumerate(((.42, .40, .36), (.30, .29, .29), (.50, .42, .33), (.22, .20, .19), (.55, .53, .49), (.36, .27, .22)))]
    for name, per, make, lo, hi, silt in (("mussels", 5, [shell(np.random.default_rng(seed + n), True) for n in range(4)], .035, .075, .25), ("cockles", 7, [shell(np.random.default_rng(seed + n), False) for n in range(4)], .012, .042, .3), ("small stones", 40, stones_, .008, .05, .35), ("casts", 1.6 if sand else 0, [cast(np.random.default_rng(seed + n)) for n in range(4)], .04, .08, 0.), ("twigs", 1.2, [twig(np.random.default_rng(seed + n)) for n in range(4)], .06, .3, .4)):
        n = int(per * area)
        if n < 1: continue
        x, y = X[j:j + n], Y[j:j + n]; j += n; ok = (x > .3) & (x < W - .3) & (y > .3) & (y < H - .3); x, y = x[ok], y[ok]; m = len(x); sz = lo * (hi / lo) ** (r.uniform(size=m) ** 1.6); many(name, make, np.column_stack([x, y, D.sample(h, x, y) + .004 - .12 * sz]), sz, r.uniform(0, 6.283, m), tilt(x, y, .06) + r.normal(size=(m, 2)) * .22, skin(name + " for the picture", fog, k, .6, 0., .8, silt=silt, bump=.002 if name == "small stones" else 0., scale=60.), g, seed + 20 + j, D.mesh)
    # stones and things: silt on top, brown film, and the same water in front of them
    for q in filter(None, map(bpy.data.objects.get, ("Rocks", "Small rocks"))): q.data.materials[0] = skin("rocks for the picture", fog, k, .9, 0., 0., silt=.45, bump=.03, scale=22., wet=.1, stone=True)
    for M in bpy.data.materials:
        if not M.node_tree or "for the picture" in M.name: continue
        t, p = M.node_tree, next((n for n in M.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        for n in t.nodes:
            if n.type == "MATH" and n.operation == "MULTIPLY" and abs(n.inputs[1].default_value + .055) < 1e-4: n.inputs[1].default_value = -k
            if n.type == "EMISSION": n.inputs["Color"].default_value = [*map(float, fog), 1]
        if p and M.name not in ("seabed", "plants", "rocks"):
            old = p.inputs["Base Color"]; src = old.links[0].from_socket if old.links else None; Q = Nodes.__new__(Nodes); Q.t = t; G = Q("NewGeometry"); up = Q("SeparateXYZ", G.outputs["Normal"]).outputs[2]; b = Q("TexNoise"); b.inputs["Scale"].default_value = 7; b.inputs["Detail"].default_value = 6; t.links.new(G.outputs["Position"], b.inputs["Vector"]); f_ = Q.math("MULTIPLY", Q.ramp(up, .4, .97), Q.ramp(b.outputs[0], .36, .62, .2, .8)); x = Q.mix(f_, src if src else [*old.default_value], [.235, .205, .135, 1]); t.links.new(x, old); p.inputs["Roughness"].default_value = max(.55, p.inputs["Roughness"].default_value)
    [setattr(o, "hide_render", True) for o in (far, bpy.data.objects.get("Plants")) if o]
    # drifting specks between the lens and the bed
    n = int(260 + 2600 / sight); dd = .25 + 3.6 * r.uniform(size=n) ** .75; th, ph = a + r.uniform(-.62, .62, n), r.uniform(-.55, .25, n); at = np.column_stack([e[0] + dd * np.cos(th) * np.cos(ph), e[1] + dd * np.sin(th) * np.cos(ph), e[2] + dd * np.sin(ph)]); ok = at[:, 2] > D.sample(h, at[:, 0], at[:, 1]) + .05; at = at[ok]; m = bpy.data.materials.new("specks"); q = Nodes(m); water(q, q("Emission", [.16, .24, .17, 1], 1.).outputs[0], fog, k); o = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], "f4"); T = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]); many("specks", [(o * .5, T, np.ones((6, 3), "f4"))], at, .0007 * 5 ** r.uniform(size=len(at)), r.uniform(0, 6, len(at)), r.normal(size=(len(at), 2)), m, g, seed + 77, D.mesh)
    # light: from everywhere above, green, with a soft sun; a lens with a depth of field
    w = s.world; q = Nodes(w); up = q("SeparateXYZ", q("NewGeometry").outputs["Incoming"]).outputs[2]; f = q.ramp(q.math("MULTIPLY", up, -1.), -.15, .9); lit = q.mix(f, [*map(float, fog * 1.3), 1], [.30, .62, .50, 1] if not open_ else [.26, .60, .66, 1]); cam = q("LightPath").outputs["Is Camera Ray"]; b = q("Background", q.mix(cam, lit, [*map(float, fog), 1]), q.ramp(cam, 0., 1., 1.55, 1.)); o = q.t.nodes.new("ShaderNodeOutputWorld"); q.t.links.new(b.outputs[0], o.inputs[0])
    for l in bpy.data.lights: l.energy = 3.3; l.angle = .42; l.color = (.80, 1., .86)
    t = np.linspace(.5, 14, 300); y = e + t[:, None] * aim; hit = y[:, 2] < D.sample(h, y[:, 0], y[:, 1]) + .15; c.data.dof.use_dof = True; c.data.dof.focus_distance = float(t[np.argmax(hit)] if hit.any() else 6); c.data.dof.aperture_fstop = 2.0; return sight


def develop(path, seed):
    """What water and sensor do to a photograph: a soft veil, darker corners, a little noise."""
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, "f4"); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); x = a[..., :3]; fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]; blur = lambda s: np.fft.irfft2(np.fft.rfft2(x, axes=(0, 1)) * np.exp(-2 * (np.pi * s) ** 2 * (fx * fx + fy * fy))[..., None], s=(h, w), axes=(0, 1)); y = .80 * blur(.55) + .13 * blur(4.) + .07 * blur(30.); u, v = np.linspace(-1, 1, w)[None], np.linspace(-1, 1, h)[:, None] * h / w; y *= (1 - .30 * np.clip(u * u + v * v, 0, 1.4) ** 1.3)[..., None]; r = np.random.default_rng(seed); y += r.normal(size=(h, w, 1)) * .010 + r.normal(size=(h, w, 3)) * .006; a[..., :3] = np.clip(y, 0, 1); im.pixels.foreach_set(a.astype("f4").ravel()); im.filepath_raw = path; im.file_format = "JPEG"; im.save(); bpy.data.images.remove(im)
