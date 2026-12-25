"""Learning where to go. Thousands of quick surveys; the reward at the end of each is minus the true position error and minus the
ground left unseen. The robot is never told how sure its own estimate is right: only the simulator's truth pays."""
import sys, os, time, math, numpy as np, torch, torch.nn as nn, torch.nn.functional as F, ctypes as C
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fondale import engine as E
L = E.L; ip = C.POINTER(C.c_int); u8 = C.POINTER(C.c_uint8); L.sw_plan_make.argtypes = [C.c_int]; L.sw_plan_reset.argtypes = [C.c_int, C.c_uint32]; L.sw_plan_obs.argtypes = [E.fp, E.fp]; L.sw_plan_step.argtypes = [ip, E.fp, u8, E.fp]; L.sw_plan_fixed.argtypes = [C.c_uint32, C.c_float, ip, C.c_int, C.c_int, C.c_int, C.c_int, E.fp]; L.sw_plan_fixed.restype = C.c_float; L.sw_plan_model.argtypes = [C.c_float] * 2
OS = L.sw_plan_size()


class Policy(nn.Module):
    def __init__(s): super().__init__(); s.c1, s.c2, s.c3 = nn.Conv2d(5, 16, 3, 1, 1), nn.Conv2d(16, 24, 3, 2, 1), nn.Conv2d(24, 32, 3, 2, 1); s.f, s.pi, s.v = nn.Linear(518, 96), nn.Linear(96, 8), nn.Linear(96, 1); nn.init.orthogonal_(s.pi.weight, .01); nn.init.zeros_(s.pi.bias); s.pi.bias.data[0] = 1.

    def forward(s, o): x = o[:, :1280].view(-1, 5, 16, 16); x = F.relu(s.c1(x)); x = F.relu(s.c2(x)); x = F.relu(s.c3(x)); h = F.relu(s.f(torch.cat([x.flatten(1), o[:, 1280:]], 1))); return s.pi(h), s.v(h)[:, 0]


class Boats:
    def __init__(s, n, seed=0): s.n = n; L.sw_plan_make(n); [L.sw_plan_reset(i, seed + i) for i in range(n)]; s.o = np.zeros((n, OS), np.float32); s.m = np.zeros((n, 8), np.float32); s.r = np.zeros(n, np.float32); s.d = np.zeros(n, np.uint8); s.i = np.zeros((n, 3), np.float32)
    def obs(s): L.sw_plan_obs(s.o.ctypes.data_as(E.fp), s.m.ctypes.data_as(E.fp)); return torch.from_numpy(s.o.copy()), torch.from_numpy(s.m.copy())
    def step(s, a): a = np.ascontiguousarray(a, np.int32); L.sw_plan_step(a.ctypes.data_as(ip), s.r.ctypes.data_as(E.fp), s.d.ctypes.data_as(u8), s.i.ctypes.data_as(E.fp)); return s.r.copy(), s.d.copy(), s.i.copy()


def fixed(kind, seed, budget):
    """Fixed patterns on the 4 m grid (area 48 x 32 m): lawnmower every 8 m, with tighter lines or a cross line if there is budget left."""
    info = np.zeros(4, np.float32); d = []; y, x, e = 1, 0, 1
    rows = [1, 3, 5, 7] if kind != 'tight' else [1, 2.5, 4, 5.5, 7]
    if kind == 'tight': rows = [1, 2, 4, 6, 7]
    for k, r in enumerate(rows):
        if k: d += [2] * (rows[k] - rows[k - 1])
        d += ([0] if k % 2 == 0 else [4]) * 12
    if kind.startswith('cross'):
        f = int(kind[5:] or 6); at = 0 if len(rows) % 2 == 0 else 12; d += ([0] * (f - at) if f > at else [4] * (at - f)) + [6] * 6
    a = np.array(d, np.int32); L.sw_plan_fixed(seed, budget, a.ctypes.data_as(ip), len(a), 0, 1, 0, info.ctypes.data_as(E.fp)); return info


def main():
    out, hours = sys.argv[1], float(sys.argv[2]); torch.manual_seed(0); N, T = 384, 32; env = Boats(N, 1000); net = Policy(); opt = torch.optim.Adam(net.parameters(), 1e-3, eps=1e-5); t0 = time.time(); k = 0; ep = []; print(sum(p.numel() for p in net.parameters()), 'weights'); o, m = env.obs(); steps = 0; ck = out + '.ck'
    if os.path.exists(ck): c = torch.load(ck, weights_only=False); net.load_state_dict(c['net']); opt.load_state_dict(c['opt']); k, steps = c['k'], c['steps']; t0 -= c['el']; torch.manual_seed(k); print('resumed at', k)
    while (el := time.time() - t0) < hours * 3600:
        fr = el / hours / 3600; [g.update(lr=1e-3 * (1 - fr) + 5e-5) for g in opt.param_groups]; O, Mk, A, LP, V, R, Dn = [], [], [], [], [], [], []
        with torch.no_grad():
            for t in range(T):
                l, v = net(o); l = l.masked_fill(m < .5, -1e9); p = torch.distributions.Categorical(logits=l); a = p.sample(); r, d, i = env.step(a.numpy()); O.append(o); Mk.append(m); A.append(a); LP.append(p.log_prob(a)); V.append(v); R.append(torch.from_numpy(r)); Dn.append(torch.from_numpy(d.astype(np.float32))); ep += [i[q] for q in np.flatnonzero(d)]; o, m = env.obs(); steps += N
            _, v = net(o); ad, G = 0, [0] * T
            for t in reversed(range(T)): nv = v if t == T - 1 else V[t + 1]; de = R[t] + .995 * nv * (1 - Dn[t]) - V[t]; ad = de + .995 * .95 * (1 - Dn[t]) * ad; G[t] = ad
        O, Mk, A, LP, V, G = (torch.cat(q) for q in (O, Mk, A, LP, V, G)); Rt = G + V; G = (G - G.mean()) / (G.std() + 1e-6)
        for _ in range(3):
            for ix in torch.randperm(len(O)).split(1536): l, v = net(O[ix]); l = l.masked_fill(Mk[ix] < .5, -1e9); p = torch.distributions.Categorical(logits=l); ra = torch.exp(p.log_prob(A[ix]) - LP[ix]); ls = -torch.min(ra * G[ix], ra.clamp(.8, 1.2) * G[ix]).mean() + .5 * F.smooth_l1_loss(v, Rt[ix]) - (.02 * (1 - fr) + .002) * p.entropy().mean(); opt.zero_grad(); ls.backward(); nn.utils.clip_grad_norm_(net.parameters(), .5); opt.step()
        k += 1
        if k % 25 == 0: e = np.array(ep[-3000:]); print(k, f'{steps / 1e6:.2f}M steps {steps / el:.0f}/s', 'error', e[:, 0].mean().round(3), 'seen', e[:, 1].mean().round(3), 'len', e[:, 2].mean().round(0), 'entropy', round(p.entropy().mean().item(), 2), flush=True)
        if k % 50 == 0: torch.save({'net': net.state_dict()}, out); torch.save({'net': net.state_dict(), 'opt': opt.state_dict(), 'k': k, 'steps': steps, 'el': time.time() - t0}, ck + '~'); os.replace(ck + '~', ck)
    torch.save({'net': net.state_dict()}, out)


if __name__ == '__main__': main()
