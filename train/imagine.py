"""The imagination: from one keyframe picture guess the heights. Sonar geometry (slope, shadow, layover) then says how the echo of
each spot changes when it is seen from another side, and that change is added to the picture that was really taken. With no
heights guessed nothing changes, so training starts from plain matching and can only be worth its cost if it improves on it."""
import glob, os, sys, time, math, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
NR, NT, HX, HY, HC = 48, 104, 56, 104, 0.2
RR0, DR, DT = 2.0, 0.2, math.radians(1.45)            # polar grid: ground range and direction
rho = RR0 + (torch.arange(NR) + .5) * DR; th = (torch.arange(NT) + .5 - NT / 2) * DT
FLAT = bool(os.environ.get('FLAT'))
SR = 20                                                # shifts looked at: +-4 m


def gs(img, x, y, mode='bilinear'):                    # sample a canonical 20 cm (or finer) picture at metres ahead x, left y
    n, m = img.shape[-2:]; cx, cy = 11.2 / n, 20.8 / m
    return F.grid_sample(img, torch.stack([((y + 10.4) / cy) * 2 / m - 1, (x / cx) * 2 / n - 1], -1), mode=mode, align_corners=False)


def gp(img, x, y):                                     # sample a polar map at metres x, y
    r = torch.hypot(x, y); t = torch.atan2(y, x); return F.grid_sample(img, torch.stack([(t / DT + NT / 2) * 2 / NT - 1, (r - RR0) / DR * 2 / NR - 1], -1), align_corners=False)


PX, PY = torch.outer(rho, torch.cos(th)), torch.outer(rho, torch.sin(th))
r2 = RR0 + (torch.arange(2 * NR) + .5) * DR / 2; t2 = (torch.arange(2 * NT) + .5 - NT) * DT / 2; QX, QY = torch.outer(r2, torch.cos(t2)), torch.outer(r2, torch.sin(t2))
CX, CY = torch.meshgrid((torch.arange(HX) + .5) * HC, (torch.arange(HY) + .5) * HC - 10.4, indexing='ij')
_k = torch.exp(-.5 * (torch.arange(-8, 9) / 2.5) ** 2)


def gp_(R, W): g = lambda z: z[None].expand(R.shape[0], -1, -1); return gs(R * (W > 0), g(PX), g(PY))


def blur(a): a = F.conv2d(a, _k.view(1, 1, 17, 1), padding=(8, 0)); return F.conv2d(a, _k.view(1, 1, 1, 17), padding=(0, 8))


def highpass(p, w, c=1.5): m = blur(p * w) / (blur(w) + 1e-3); return ((p - m) * (w > 0)).clamp(-c, c)


def load(files):
    D = []
    for f in files:
        d = np.load(f); n = len(d['pose']); L = torch.from_numpy(d['L'].astype(np.float32)); w = torch.from_numpy(d['w'].astype(np.float32) / 255)
        full = torch.zeros(n, 1, 112, 208); fw = full.clone()
        for q in range(4): full[:, 0, q >> 1::2, q & 1::2] = L[:, q]; fw[:, 0, q >> 1::2, q & 1::2] = w[:, q]
        g = lambda z: z[None].expand(n, -1, -1); pw = gs(fw, g(QX), g(QY)); pl = gs(full * fw, g(QX), g(QY)) / (pw + 1e-3)
        pl4 = torch.cat([pl[:, :, a::2, b::2] for a in (0, 1) for b in (0, 1)], 1); pw1 = F.avg_pool2d(pw, 2)
        lin = (torch.exp(L) * w).sum(1, True) / (w.sum(1, True) + 1e-3); w1 = w.mean(1, True); p = torch.log(lin + 1e-3) * (w1 > .2); w1 = w1 * (w1 > .2)
        P = highpass(p, w1); R = p; ht = torch.from_numpy(d['h'].astype(np.float32))[:, None]; mt = torch.from_numpy(d['m'].astype(np.float32))[:, None].clamp(-60, 20)
        hp = gs(ht, g(PX), g(PY)); mp = gs(mt, g(PX), g(PY)) * 0.2303
        D.append(dict(L=pl4.clamp(-4, 4).half(), w=pw1.half(), P=P.half(), W=w1.half(), R=R.half(), h=hp.half(), m=mp.half(), pose=torch.from_numpy(d['pose']), meta=torch.from_numpy(d['meta'])))
    return D


class Net(nn.Module):
    def __init__(s, a=20, b=32, c=48):
        super().__init__(); C = lambda i, o, st=1: nn.Conv2d(i, o, 3, st, 1)
        s.e1, s.e2 = C(7, a), C(a, a); s.d1, s.e3 = C(a, b, 2), C(b, b); s.d2, s.e4, s.e5 = C(b, c, 2), C(c, c), C(c, c); s.u1 = C(c + b, b); s.u2 = C(b + a, a); s.u3 = C(a, a); s.out = nn.Conv2d(a, 4, 1)
        nn.init.zeros_(s.out.weight); nn.init.zeros_(s.out.bias); s.out.bias.data[2] = 3.

    def forward(s, L, w, H):
        n = L.shape[0]; g = (H.view(-1, 1, 1, 1) / rho.view(1, 1, NR, 1)).expand(n, 1, NR, NT); rr = (rho.view(1, 1, NR, 1) / 6 - 1).expand(n, 1, NR, NT); r = F.relu
        x = torch.cat([L * w * .7, w, g - .6, rr], 1); a = r(s.e1(x)); a = a + r(s.e2(a)); b = r(s.d1(a)); b = b + r(s.e3(b)); c = r(s.d2(b)); c = c + r(s.e4(c)); c = c + r(s.e5(c))
        up = lambda z: F.interpolate(z, scale_factor=2, mode='nearest'); d = r(s.u1(torch.cat([up(c), b], 1))); e = r(s.u2(torch.cat([up(d), a], 1))); e = e + r(s.u3(e)); o = s.out(e)
        o = o.float(); return .25 * o[:, :1], o[:, 1:2], torch.sigmoid(o[:, 2:3]), o[:, 3:]   # height above the flat plane (m), correction to the backscatter (natural log), how much to trust each cell, correction to the picture itself


def geometry(h, H):
    """What slope and shadow do to the echo of heights h seen from H above the bed, on the polar grid of the one who looks (natural log)."""
    R = rho.view(1, NR, 1); Hv = H.view(-1, 1, 1); sl = torch.zeros_like(h); sl[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / (2 * DR); cot = R / (Hv - h).clamp(min=.5)
    lam = 2 * torch.log(F.softplus((1 + sl * cot) * 6) / 6 + .03) - .5 * torch.log1p(sl ** 2); e = (h - Hv) / R; hz = torch.cummax(e, 1)[0]; hz = torch.cat([hz[:, :1] - 1, hz[:, :-1]], 1); return lam + torch.log(torch.sigmoid((e - hz) / .012 + 2) * .95 + .05)


def view(A, h, dm, cf, HA, HB, rel):
    """A's picture as B should see it. rel: pose of B in A's frame (x, y, angle). Returns the drawing, its mask and the trust in it."""
    n = h.shape[0]; c, s = torch.cos(rel[:, 2]).view(-1, 1, 1), torch.sin(rel[:, 2]).view(-1, 1, 1); HAv, HBv = HA.view(-1, 1, 1), HB.view(-1, 1, 1); own = dm - geometry(h[:, 0], HA)[:, None]
    def back(px, py):                                   # where in A's picture lies what B sees at px, py: raised points appear nearer to whoever looks
        X, Y = rel[:, 0].view(-1, 1, 1) + c * px - s * py, rel[:, 1].view(-1, 1, 1) + s * px + c * py; r = torch.hypot(px, py).clamp(min=1.5); h0 = gp(h, X, Y)[:, 0]; ha = h0 * HAv / torch.hypot(X, Y).clamp(min=1.5) ** 2; hb = h0 * HBv / r ** 2; return X + (c * px - s * py) * hb - X * ha, Y + (s * px + c * py) * hb - Y * ha
    Xp, Yp = back(PX, PY); D = gp(own, Xp, Yp)[:, 0] + geometry(gp(h, Xp, Yp)[:, 0], HB); g = lambda z: z[None].expand(n, -1, -1); Xc, Yc = back(CX, CY)
    w = gs(A['W'], Xc, Yc); w = (w > .3).float(); return (gs(A['R'], Xc, Yc) + gp(D[:, None], g(CX), g(CY))) * w, w, gp(cf, Xc, Yc)


FS = (80, 128)


def spec(P, w): f = lambda a: torch.fft.rfft2(a[:, 0], s=FS); return f(w), f(w * P), f(w * P * P)


def ncc(E, we, P=None, wp=None, sa_=None, sb_=None):
    """Correlation of the drawing with the picture for every shift within +-4 m (masked, mean removed, less for little shared ground)."""
    a0, a1, a2 = sa_ or spec(E, we); b0, b1, b2 = sb_ or spec(P, wp); c = torch.conj; w = lambda a: torch.fft.irfft2(a, s=FS); g = torch.stack([c(a0) * b0, c(a1) * b0, c(a0) * b1, c(a1) * b1, c(a2) * b0, c(a0) * b2]); g = torch.roll(torch.fft.irfft2(g, s=FS), (SR, SR), (2, 3))[:, :, :2 * SR + 1, :2 * SR + 1]
    n = g[0].clamp(min=1e-3); num = g[3] - g[1] * g[2] / n; va = (g[4] - g[1] ** 2 / n).clamp(min=1e-4); vb = (g[5] - g[2] ** 2 / n).clamp(min=1e-4); return num / torch.sqrt(va * vb) * torch.sqrt(n / (n + 600)) * (n > 80), n


def rel_pose(a, b): d = b[:, :2] - a[:, :2]; c, s = torch.cos(a[:, 2]), torch.sin(a[:, 2]); return torch.stack([c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1], torch.remainder(b[:, 2] - a[:, 2] + math.pi, 2 * math.pi) - math.pi], 1)


_r, _a = np.meshgrid(np.array([4.8, 6.0, 7.2, 8.4]), np.radians(np.arange(-55, 56, 11))); _f = np.stack([(_r * np.cos(_a)).ravel(), (_r * np.sin(_a)).ravel()], 1)


def share(p, q):
    c, s = np.cos(p[2]), np.sin(p[2]); x = p[0] + c * _f[:, 0] - s * _f[:, 1] - q[0]; y = p[1] + s * _f[:, 0] + c * _f[:, 1] - q[1]; c, s = np.cos(q[2]), np.sin(q[2]); u, v = c * x + s * y, -s * x + c * y; r = np.hypot(u, v); return ((u > 0) & (r > 4.4) & (r < 8.9) & (np.abs(np.arctan2(v, u)) < 1.05)).mean()


def pairs(D, rng, n, amin=0, group=1):
    out = []; k = 0
    while len(out) < n:
        if len(out) % group == 0: k = rng.integers(len(D))
        T = D[k]['pose'][:, 3:6].numpy(); i = rng.integers(len(T)); c = T[:, :2] + 6.3 * np.stack([np.cos(T[:, 2]), np.sin(T[:, 2])], 1); d = np.hypot(*(c - c[i]).T); j = np.flatnonzero((d < 10.5) & (np.arange(len(T)) != i) & (np.abs(np.arange(len(T)) - i) > 5))
        if len(j) == 0: continue
        # how much of i's footprint lies inside j's: sideways overlaps between neighbouring lines count as much as head-on ones
        ov = np.array([share(T[i], T[q]) for q in j]); j = j[ov > .2]
        if len(j) == 0: continue
        j = rng.choice(j); da = abs((T[i, 2] - T[j, 2] + np.pi) % (2 * np.pi) - np.pi)
        if da < amin: continue
        out.append((k, i, j))
    return out


def batch(D, pr, rng, shift=True):
    G = lambda key, q: torch.stack([D[k][key][(i, j)[q]] for k, i, j in pr]).float()
    A = {x: G(x, 0) for x in ('L', 'w', 'P', 'W', 'R', 'h', 'm')}; B = {x: G(x, 1) for x in ('P', 'W', 'L', 'w', 'R')}; pa, pb = G('pose', 0), G('pose', 1); rel = rel_pose(pa[:, 3:6], pb[:, 3:6]); off = torch.zeros(len(pr), 3)
    if shift: off[:, :2] = torch.from_numpy(rng.uniform(-3, 3, (len(pr), 2)).astype(np.float32)); off[:, 2] = torch.from_numpy(rng.normal(0, math.radians(1.2), len(pr)).astype(np.float32))
    return A, B, pa[:, 6], pb[:, 6], rel, off


def shifted(rel, off):                                  # B's assumed pose is wrong by off (in B's own frame)
    c, s = torch.cos(rel[:, 2]), torch.sin(rel[:, 2]); return torch.stack([rel[:, 0] + c * off[:, 0] - s * off[:, 1], rel[:, 1] + s * off[:, 0] + c * off[:, 1], rel[:, 2] + off[:, 2]], 1)


def near(off, r=.45):                                    # a point really at p shows up at p - off in the assumed frame, so the drawing must move by +off
    g = (torch.arange(2 * SR + 1) - SR) * HC; return (g.view(1, -1, 1) - off[:, 0].view(-1, 1, 1)) ** 2 + (g.view(1, 1, -1) - off[:, 1].view(-1, 1, 1)) ** 2 < r * r


def main():
    files = sorted(glob.glob(sys.argv[1] + '/*.npz')); out = sys.argv[2]; hours = float(sys.argv[3]); init = sys.argv[4] if len(sys.argv) > 4 else None
    torch.manual_seed(0); rng = np.random.default_rng(1); tr = load(files); print(len(tr), 'worlds', sum(len(d['pose']) for d in tr), 'keyframes', flush=True)
    net = Net().to(memory_format=torch.channels_last); print(sum(p.numel() for p in net.parameters()), 'weights'); T = nn.Parameter(torch.tensor([3.4, 3.2, .3]))
    if init: old = torch.load(init)['net']; new = net.state_dict(); [new[k].copy_(v) for k, v in old.items() if new[k].shape == v.shape]; new['out.weight'].zero_(); new['out.bias'].zero_(); new['out.bias'][2] = 3.
    ps = list(net.parameters()) + [T]; opt = torch.optim.AdamW(ps, 2e-3, weight_decay=1e-4); t0 = time.time(); B = 20; k = 0; ma = {}; warm = 0 if init else 600; ck = out + '.ck'
    if os.path.exists(ck): c = torch.load(ck, weights_only=False); net.load_state_dict(c['net']); opt.load_state_dict(c['opt']); T.data[:] = torch.tensor(c['T']); k = c['k']; t0 -= c['el']; rng = np.random.default_rng(k); print('resumed at', k, flush=True)
    steps = int(os.environ.get('STEPS', 0)); done = lambda: k / steps if steps else (time.time() - t0) / (hours * 3600)   # a fixed number of steps, or a fixed time
    while (fr := done()) < 1:
        lr = 2e-3 * min(1, k / 100 + .05) * .5 * (1 + math.cos(math.pi * fr))
        for g in opt.param_groups: g['lr'] = lr
        pr = pairs(tr, rng, B, group=5); A, Bb, HA, HB, rel, off = batch(tr, pr, rng); foot = lambda q: torch.stack([torch.tensor([p[0] + 6.3 * math.cos(p[2]), p[1] + 6.3 * math.sin(p[2])]) for p in (tr[t[0]]['pose'][t[q], 3:6].tolist() for t in pr)]); fa, fb = foot(1), foot(2); wd = torch.tensor([t[0] for t in pr])
        if rng.random() < .5:                            # mirror left and right
            for d in (A, Bb):
                for q in d: d[q] = d[q].flip(-1)
                d['L'] = d['L'][:, [1, 0, 3, 2]]
            rel[:, 1:] *= -1; off[:, 1:] *= -1
        with torch.autocast('cpu', dtype=torch.bfloat16): h, m, cf, z = net(torch.cat([A['L'], Bb['L']]), torch.cat([A['w'], Bb['w']]), torch.cat([HA, HB]))
        (cf, cb), zb, h, m = cf.split(B), z[B:], h[:B] * (not FLAT), m[:B]                # FLAT: the same network without heights, to see what the geometry itself is worth
        vis = (A['w'] > .3).float(); mean0 = lambda z: z - (z * vis).sum((2, 3), True) / vis.sum((2, 3), True); own = gp_(A['R'], A['W']) - geometry(h[:, 0], HA)[:, None] + m; aux = ((h - A['h']).abs() * vis).sum() / vis.sum() * 3 + ((mean0(own) - mean0(A['m'])).abs() * vis).sum() / vis.sum() * .3
        r = shifted(rel, off); E, we, ce_ = view(A, h, m, cf, HA, HB, r); E = highpass(E, we); g = lambda z: z[None].expand(B, -1, -1); on = lambda c_: gp(c_, g(CX), g(CY)); nr = near(off); nraw = ncc(E, we, Bb['P'], Bb['W'])[1].detach(); ok = ((nraw * nr).sum((1, 2)) / nr.sum((1, 2)) > 250).float(); we = we * ce_
        sE, sB = spec(E, we), spec(highpass(Bb['R'] + on(zb), Bb['W']), Bb['W'] * on(cb)); tau = T[0].exp().clamp(max=80); q = ncc(0, 0, sa_=sE, sb_=sB)[0]; js = [1, 2, 3, 4] + rng.choice(np.arange(5, B - 4), 5, replace=False).tolist() + [B - 4, B - 3, B - 2, B - 1]; qs, bad = [], []
        for j in js: bad.append((((fa - fb.roll(j, 0)).norm(dim=1) > 11) | (wd != wd.roll(j, 0))).float()); qs.append(ncc(0, 0, sa_=sE, sb_=[x.roll(j, 0) for x in sB])[0])
        bad = torch.stack(bad, 1); right = torch.logsumexp((q * tau).masked_fill(~nr, -1e4).flatten(1), 1); far = torch.logsumexp((q * tau).masked_fill(nr, -1e4).flatten(1), 1); wr = torch.stack([torch.logsumexp((x * tau).flatten(1), 1) for x in qs], 1).masked_fill(bad < .5, -1e4)
        nce = torch.logsumexp(torch.cat([right[:, None], far[:, None], wr], 1), 1) - right; k1, b1 = T[1].exp(), T[2]; bce = F.softplus(-(right / tau - b1) * k1) + 2 * (F.softplus((wr / tau - b1) * k1) * bad).sum(1) / bad.sum(1).clamp(min=1) + .3 * F.softplus((far / tau - b1) * k1)    # one bar for all places, as in use
        loss_m = ((nce + bce) * ok).sum() / ok.sum().clamp(min=1); loss = loss_m + aux * .15
        opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(ps, 1.); opt.step(); k += 1
        with torch.no_grad(): S = lambda v: (v * ok).sum().item() / max(ok.sum().item(), 1); a_, b_ = (q * nr).flatten(1).amax(1), torch.stack([x.flatten(1).amax(1) for x in qs], 1) * bad; V = dict(loss=loss_m.item(), nce=S(nce), aux=aux.item(), hit=S((q.flatten(1).amax(1) <= a_ + 1e-6).float()), beats=S((a_ > b_.amax(1)).float()), right=S(a_), wrong=S(b_.sum(1) / bad.sum(1)), trust=cf.mean().item())
        for a, b in V.items(): ma[a] = ma.get(a, b) * .98 + .02 * b
        if k % 100 == 0: print(k, f'{(time.time() - t0) / k:.3f}s', {a: round(b, 3) for a, b in ma.items()}, f'tau {tau.item():.1f} bar {b1.item():.2f} x {k1.item():.0f} lr {lr:.5f}', flush=True)
        if k % 250 == 0: torch.save({'net': net.state_dict(), 'T': T.tolist(), 'k': k}, out); torch.save({'net': net.state_dict(), 'opt': opt.state_dict(), 'T': T.tolist(), 'k': k, 'el': time.time() - t0}, ck + '~'); os.replace(ck + '~', ck)
    if FLAT: net.out.weight.data[0] = 0; net.out.bias.data[0] = 0
    torch.save({'net': net.state_dict(), 'T': T.tolist(), 'k': k}, out)


if __name__ == '__main__': main()
