"""The building blocks of things, as corners and faces. x ahead, y left, z up, metres. Every shape is closed, so that the sonar knows its inside from its outside."""
import math
import numpy as np


def grid(P, close_u=False, close_v=False, flip=False):
    """Faces for points laid out as rows and columns."""
    n, m = P.shape[:2]; F = []
    for i in range(n - (not close_u)):
        for j in range(m - (not close_v)): a, b, c, d = i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + (j + 1) % m, (i + 1) % n * m + j; F.append([a, d, c, b] if flip else [a, b, c, d])
    return P.reshape(-1, 3), F


def join(*q): V, F, k = [], [], 0; [(V.append(v), F.extend([[a + k for a in p] for p in f]), k := k + len(v)) for v, f in q]; return np.concatenate(V), F
def ring_of(r, z, n): a = np.arange(n) * 2 * math.pi / n; return np.stack([r * np.cos(a), r * np.sin(a), np.full(n, z)], 1)
def segs(d): return int(min(48, max(8, 8 + 22 * math.sqrt(max(d, 0)))))


def loft(rings):
    """A skin over a stack of rings with as many points each, closed at both ends. The rings run against the clock seen from the side they climb to."""
    P = np.stack(rings); V, F = grid(P, close_v=True); n = P.shape[1]; k = len(V) - n
    return V, F + [list(range(n))[::-1], [k + j for j in range(n)]]


def box(x, y, z, wall=0, open="none"):
    c = lambda a, b, h: np.array([[-a / 2, -b / 2, h], [a / 2, -b / 2, h], [a / 2, b / 2, h], [-a / 2, b / 2, h]])
    if wall <= 0 or open == "none" or 2 * wall >= min(x, y): return loft([c(x, y, -z / 2), c(x, y, z / 2)])
    i, j = x - 2 * wall, y - 2 * wall
    if open == "top": return loft([c(x, y, -z / 2), c(x, y, z / 2), c(i, j, z / 2), c(i, j, min(z / 2 - .001, wall - z / 2))])
    return grid(np.stack([c(x, y, -z / 2), c(x, y, z / 2), c(i, j, z / 2), c(i, j, -z / 2)]), True, True)


def cylinder(d0, d1, L, wall=0, open="none"):
    n = segs(max(d0, d1)); a, b, t = max(d0, .001) / 2, max(d1, .001) / 2, L / 2; k = max(1, int(L / .5)); side = [ring_of(a + (b - a) * q / k, -t + L * q / k, n) for q in range(k + 1)]
    if wall <= 0 or open == "none" or wall >= min(a, b): return loft(side)
    if open == "top": return loft(side + [ring_of(b - wall, t, n), ring_of(a - wall, min(t - .001, wall - t), n)])
    return grid(np.stack(side + [ring_of(b - wall, t, n), ring_of(a - wall, -t, n)]), True, True)


def ball(x, y, z):
    n = segs(max(x, y, z)); m = n // 2; th = np.linspace(0, math.pi, m + 1)[1:-1]; return loft([ring_of(math.sin(t), -math.cos(t), n) * [x / 2, y / 2, z / 2] for t in th])


def ring(D, d):
    n, m = segs(D) + 8, max(6, min(16, int(6 + 40 * d))); a, b = np.arange(n) * 2 * math.pi / n, np.arange(m) * 2 * math.pi / m; R = (D - d) / 2 + d / 2 * np.cos(b)
    return grid(np.stack([np.cos(a)[:, None] * R, np.sin(a)[:, None] * R, np.tile(d / 2 * np.sin(b), (n, 1))], 2), True, True, True)


def tube(d, pts, sides=None):
    p = np.array(pts, float); keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-4]; p = p[keep]
    if len(p) < 2: return np.zeros((0, 3)), []
    shut = len(p) > 3 and np.linalg.norm(p[0] - p[-1]) < 1e-3; p = p[:-1] if shut else p; n = len(p); T = np.diff(np.vstack([p, p[:1]]) if shut else p, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; before, after = (T[np.arange(n) - 1], T) if shut else (np.vstack([T[:1], T]), np.vstack([T, T[-1:]]))
    m = sides or max(4, min(12, int(5 + 60 * d))); u = np.cross(after[0], [0, 0, 1.] if abs(after[0][2]) < .9 else [1., 0, 0]); u /= np.linalg.norm(u); R = []; a = np.arange(m) * 2 * math.pi / m; C, D = d / 2 * np.cos(a)[:, None], d / 2 * np.sin(a)[:, None]; b = after[0]
    for k in range(n + shut):   # carry the cross-section round each corner without twisting it, and cut both pieces at half the angle
        k %= n; f, g = before[k], after[k]; u = carry(u, b, f); t = f + g; l = np.linalg.norm(t); t = t / l if l > .3 else f; c = C * u + D * np.cross(f, u); R.append(p[k] + c - (c @ t / max(.35, f @ t))[:, None] * f); u = carry(u, f, g); b = g
    if shut: R = R[:n]
    return grid(np.stack(R), True, True) if shut else loft(R)


def carry(u, a, b):
    """The smallest rotation that takes direction a to direction b, applied to u."""
    v, c = np.cross(a, b), a @ b; return u if c < -.99 else u * c + np.cross(v, u) + v * (v @ u) / (1 + c)


def hull(L, B, D, wall=.03):
    """A boat's hull: flat stern, full middle, sharp bow that rises. Open on top."""
    wall = max(wall, .012); n, m = 22, 15; s = np.linspace(-1, 1, m); X = np.linspace(0, 1, n); O = []
    for x in np.r_[0, X]:
        b = B / 2 * (.78 + .22 * math.sin(min(1, x / .45) * math.pi / 2)) * (1 if x < .45 else max(0., 1 - ((x - .45) / .55) ** 2.3)) + .004; top = D * (.86 + .14 * abs(2 * x - .8) ** 2 / 1.44); keel = D * .55 * max(0., (x - .78) / .22) ** 2.2; O.append(np.stack([np.full(m, (x - .5) * L), b * np.sign(s) * np.abs(s) ** (.62 + .5 * x), keel + (top - keel) * np.abs(s) ** (2.6 - 1.2 * x)], 1))
    O = np.stack(O); O[0, :, 1] *= .02; I = O.copy(); I[..., 1] = np.sign(O[..., 1]) * np.maximum(np.abs(O[..., 1]) - wall, 0); I[..., 2] = np.minimum(O[..., 2] + wall * (1 - np.abs(s)) * 1.3, O[..., 2].max(1, keepdims=True)); I[:2, :, 0] += wall; I[-1, :, 0] -= 1.5 * wall; I[-2, :, 0] -= .5 * wall
    (V, F), (V2, F2) = grid(O), grid(I, flip=True); k = len(V); N = n + 1; rim = []; e = [i * m for i in range(N)] + [(N - 1) * m + j for j in range(1, m)] + [i * m + m - 1 for i in range(N - 2, -1, -1)] + [j for j in range(m - 2, 0, -1)]
    for a, b in zip(e, e[1:] + e[:1]): rim.append([a, b, b + k, a + k])
    return np.concatenate([V, V2]), F + [[a + k for a in f] for f in F2] + rim


def ico(n):
    t = (1 + 5 ** .5) / 2; V = [np.array(q, float) / math.hypot(1, t) for q in [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(n):
        mid, G = {}, []
        def half(a, b):
            q = (min(a, b), max(a, b))
            if q not in mid: v = V[a] + V[b]; V.append(v / np.linalg.norm(v)); mid[q] = len(V) - 1
            return mid[q]
        for a, b, c in F: x, y, z = half(a, b), half(b, c), half(c, a); G += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        F = G
    return np.array(V), [list(f) for f in F]


def rock(x, y, z, seed=0, fine=3):
    """A ball with slices cut off, as broken stone looks, and a rough skin."""
    r = np.random.default_rng(seed); V, F = ico(fine)
    for _ in range(11):
        n = r.normal(size=3); n /= np.linalg.norm(n); over = V @ n - r.uniform(.62, .93); V = V - np.maximum(over, 0)[:, None] * n * .93
    for f in (2.3, 5.1): d = r.normal(size=(4, 3)) * f; V = V * (1 + .07 / f * np.sin(V @ d.T + r.uniform(0, 6, 4)).sum(1))[:, None]
    lo, hi = V.min(0), V.max(0); return (V - (lo + hi) / 2) / (hi - lo) * [x, y, z], F


def net(x, y, gap):
    gap = max(gap, .025); d = min(.008, .2 * gap); nx, ny = max(1, round(x / gap)), max(1, round(y / gap)); k = max(1, (nx + ny) // 60 + 1)
    return join(*[tube(d, [(-x / 2 + x * i / nx, -y / 2, 0), (-x / 2 + x * i / nx, y / 2, 0)], 4) for i in range(0, nx + 1, k)], *[tube(d, [(-x / 2, -y / 2 + y * j / ny, 0), (x / 2, -y / 2 + y * j / ny, 0)], 4) for j in range(0, ny + 1, k)])


def turn(x, y, z):
    """First about x, then about y, then about z, in degrees."""
    a, b, c = np.radians([x, y, z]); X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]); Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]); return Z @ Y @ X


def part(p, seed=0):
    s, (a, b, c) = p["shape"], p["size"]; q = {"box": lambda: box(a, b, c or .02, p["wall"], p["open"]), "cylinder": lambda: cylinder(a, b, c or .05, p["wall"], p["open"]), "ball": lambda: ball(a, b, c or a), "ring": lambda: ring(max(a, 1.2 * b), b), "tube": lambda: tube(a, p["points"]), "hull": lambda: hull(a, b, c or .4 * b, p["wall"]), "rock": lambda: rock(a, b, c or .7 * a, seed), "net": lambda: net(a, b, c)}[s]
    V, F = q(); return V @ turn(*p["turn"]).T + np.array(p["at"], float), F


def triangles(F): return np.array([[f[0], f[k], f[k + 1]] for f in F for k in range(1, len(f) - 1)], np.int32).reshape(-1, 3)
def volume(V, F): t = V[triangles(F)]; return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


def fine(V, F, L, tag):
    """Cuts every edge longer than L in half, again and again. F: triangles; tag: a number for each of them, handed down to its pieces."""
    for _ in range(10):
        E = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1); U, k = np.unique(E, axis=0, return_inverse=True); long = np.linalg.norm(V[U[:, 0]] - V[U[:, 1]], axis=1) > L
        if not long.any(): break
        mid = np.full(len(U), -1); mid[long] = len(V) + np.arange(long.sum()); V = np.vstack([V, (V[U[long, 0]] + V[U[long, 1]]) / 2]); m = mid[k.reshape(-1, 3)]; case = (m >= 0) @ np.array([1, 2, 4]); G, H = [], []
        for c, cut in enumerate(("abc", "axc xbc", "abx axc", "axy xby ayc", "abz zbc", "axz xbc xcz", "aby ayz zyc", "axz xby zyc xyz")):
            w = case == c; q = dict(zip("abcxyz", [*F[w].T, *m[w].T]))
            if c == 2: q["x"] = q["y"]
            for t in cut.split(): G.append(np.stack([q[i] for i in t], 1)); H.append(tag[w])
        F, tag = np.concatenate(G), np.concatenate(H)
    return V, F, tag


def noise(P, seed):
    """Smooth random numbers from -1 to 1 through space, one feature to a metre."""
    i = np.floor(P).astype(np.int64); f = P - i; f = f * f * (3 - 2 * f); out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): h = ((i[:, 0] + a) * 73856093 ^ (i[:, 1] + b) * 19349663 ^ (i[:, 2] + c) * 83492791 ^ (seed * 2654435761)) & 0xFFFFFFFF; h = (h ^ h >> 15) * 0x2C1B3C6D & 0xFFFFFFFF; h = (h ^ h >> 12) * 0x297A2D39 & 0xFFFFFFFF; h ^= h >> 15; out = out + (h / 2 ** 31 - 1) * (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
    return out


def normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V); [np.add.at(N, F[:, k], n) for k in range(3)]; return N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
