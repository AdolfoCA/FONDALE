"""The seabed painter. A generator makes heights and backscatter; sonar physics (shadow, slope, speckle, noise) turns them into a
picture; a critic that sees only pictures says whether they look like real sonar. So the generator learns a seabed from real sonar
images without ever drawing a sonar image itself (the idea of AmbientGAN, Bora et al. 2018, with sonar as the measurement)."""
import sys, os, glob, time, math, numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F
N, NZ = 40, 12


def real_patches(base, step=2):
    P, S = [], []
    for si, s in enumerate(['143319', '143818', '144358', '144757', '145239', '145337', '143000']):
        for x in sorted(glob.glob(f'{base}/2016-06-22_{s}/*.png'))[::step]:
            im = cv2.imread(x, cv2.IMREAD_UNCHANGED); a = im[..., 0].astype(np.float32); ok = ((im[..., 3] > 0) & (im[..., :3].min(2) < 252)).astype(np.float32); d = cv2.resize(a * a, None, fx=1 / 3, fy=1 / 3, interpolation=cv2.INTER_AREA); w = cv2.resize(ok, None, fx=1 / 3, fy=1 / 3, interpolation=cv2.INTER_AREA)
            for y in range(28, d.shape[0] - N - 14, 12):
                for z in range(6, d.shape[1] - N - 5, 9):
                    if w[y:y + N, z:z + N].min() < .99: continue
                    q = d[y:y + N, z:z + N]
                    if q.mean() < 900 or np.median(q) < 180 or (q > 62000).mean() > .01: continue   # enough echo, nothing saturated
                    P.append(q[::-1].copy()); S.append(si)                                             # rows now run away from the sonar
    return np.array(P), np.array(S)


def squash(e):                                          # what the critic sees: log energy with the fall-off along range taken out
    x = torch.log(e / e.mean((-1, -2), True) + .03); r = torch.linspace(-1, 1, x.shape[-2]).view(1, 1, -1, 1); m = x.mean((-1, -2), True); b = ((x - m) * r).mean((-1, -2), True) / (r ** 2).mean(); return x - m - b * r


class G(nn.Module):
    def __init__(s, c=(40, 24, 14, 8)):
        super().__init__(); C = lambda i, o: nn.Conv2d(i, o, 3, 1, 1); s.c = c; s.k0, s.k1, s.k2, s.k3, s.out = C(NZ, c[0]), C(c[0], c[1]), C(c[1], c[2]), C(c[2], c[3]), C(c[3], 2); s.n = nn.ParameterList([nn.Parameter(torch.full((1, q, 1, 1), .1)) for q in c])
        with torch.no_grad(): s.out.weight *= .3; s.out.bias[:] = torch.tensor([-2., 0.])

    def forward(s, z, noise=None):
        x = z
        for i, k in enumerate((s.k0, s.k1, s.k2, s.k3)):
            if i: x = F.interpolate(x, scale_factor=2, mode='nearest')
            x = k(x); e = torch.randn(x.shape[0], 1, *x.shape[2:]) if noise is None else noise[i]; x = F.leaky_relu(x + s.n[i] * e, .2)
        o = s.out(x); return .30 * F.softplus(o[:, :1]), 1.8 * torch.tanh(o[:, 1:])    # height above the bare bed (m), backscatter (natural log)


def sonar(h, m, cell=.035):
    """Parallel rays at a random grazing angle, sound travelling down the rows. Returns energy."""
    B = h.shape[0]; g = torch.rand(B, 1, 1, 1) * .35 + .25; tg = torch.tan(g); x = (torch.arange(h.shape[2]) * cell).view(1, 1, -1, 1); e = h + x * tg; hz = torch.cummax(e, 2)[0]; hz = torch.cat([hz[:, :, :1] - 1, hz[:, :, :-1]], 2); vis = torch.sigmoid((e - hz) / .012 + 2)
    s = torch.zeros_like(h); s[:, :, 1:-1] = (h[:, :, 2:] - h[:, :, :-2]) / (2 * cell); t = torch.zeros_like(h); t[..., 1:-1] = (h[..., 2:] - h[..., :-2]) / (2 * cell); lam = F.softplus((torch.sin(g) + s * torch.cos(g)) * 8) / 8; I = torch.exp(m) * lam ** 2 / torch.sqrt(1 + s ** 2 + t ** 2) * vis
    ref = torch.sin(g) ** 2; k = torch.distributions.Gamma(torch.tensor(4.), torch.tensor(4.)).sample(h.shape); a = torch.rand(B, 1, 1, 1) * .12 + .14; b = torch.rand(B, 1, 1, 1) * .08 + .06; I = I * k; I = I * (1 - 2 * a) + a * (F.pad(I, (1, 0, 0, 0), 'replicate')[..., :-1] + F.pad(I, (0, 1, 0, 0), 'replicate')[..., 1:])
    I = I * (1 - 2 * b) + b * (F.pad(I, (0, 0, 1, 0), 'replicate')[:, :, :-1] + F.pad(I, (0, 0, 0, 1), 'replicate')[:, :, 1:]); fl = ref * torch.exp(torch.rand(B, 1, 1, 1) * 2.3 - 4.2); return I + fl * torch.distributions.Gamma(torch.tensor(8.), torch.tensor(8.)).sample(h.shape)


class D(nn.Module):
    def __init__(s, c=32):
        super().__init__(); C = lambda i, o, st: nn.Conv2d(i, o, 4 if st == 2 else 3, st, 1); s.f = nn.Sequential(C(1, c, 2), nn.LeakyReLU(.2), C(c, 2 * c, 2), nn.LeakyReLU(.2), C(2 * c, 3 * c, 2), nn.LeakyReLU(.2), nn.Conv2d(3 * c + 1, 3 * c, 3, 1, 1), nn.LeakyReLU(.2), nn.Conv2d(3 * c, 1, 5))

    def forward(s, x): y = s.f[:6](x); v = y.std(0, unbiased=False).mean().expand(y.shape[0], 1, *y.shape[2:]); return s.f[6:](torch.cat([y, v], 1)).flatten()


def main():
    base, out, hours = sys.argv[1], sys.argv[2], float(sys.argv[3]); P, S = real_patches(base); print(len(P), 'real patches', np.bincount(S), flush=True); torch.manual_seed(1); X = torch.from_numpy(P[S != 5])[:, None]; g, d = G().to(memory_format=torch.channels_last), D().to(memory_format=torch.channels_last); ema = G(); fast = lambda on=True: torch.autocast('cpu', dtype=torch.bfloat16, enabled=on); ema.load_state_dict(g.state_dict()); og = torch.optim.Adam(g.parameters(), 1.5e-3, (0., .99)); od = torch.optim.Adam(d.parameters(), 1.5e-3, (0., .99)); B = 32; t0 = time.time(); k = 0; ma = {}; ck = out + '.ck'
    if os.path.exists(ck): c = torch.load(ck, weights_only=False); g.load_state_dict(c['g']); d.load_state_dict(c['d']); ema.load_state_dict(c['ema']); og.load_state_dict(c['og']); od.load_state_dict(c['od']); k = c['k']; t0 -= c['el']; torch.manual_seed(k); print('resumed at', k)
    def fake():
        with fast(): h, m = g(torch.randn(B, NZ, 7, 7))
        h, m = h.float(), m.float(); return squash(sonar(h, m)[:, :, 8:48, 8:48]), (h, m)
    def judge(x, on=True):
        with fast(on): y = d(x)
        return y.float()
    while (el := time.time() - t0) < hours * 3600:
        lr = 1.5e-3 * min(1, 2 * (1 - el / hours / 3600)); [q.update(lr=lr) for o in (og, od) for q in o.param_groups]
        r = X[torch.randint(0, len(X), (B,))]; r = r.flip(3) if torch.rand(1) < .5 else r; r = squash(r).requires_grad_(k % 4 == 0)
        with torch.no_grad(): f, _ = fake()
        a, b = judge(r, k % 4 != 0), judge(f); ld = F.softplus(-a).mean() + F.softplus(b).mean()
        if k % 4 == 0: gr, = torch.autograd.grad(a.sum(), r, create_graph=True); ld = ld + 4 * .5 * 1.0 * gr.pow(2).sum((1, 2, 3)).mean()
        od.zero_grad(); ld.backward(); od.step(); f, (h, m) = fake(); lg = F.softplus(-judge(f)).mean() + .6 * h.mean() + .02 * (m.mean((2, 3)) ** 2).mean(); og.zero_grad(); lg.backward(); og.step(); k += 1
        with torch.no_grad():
            for p, q in zip(ema.parameters(), g.parameters()): p.lerp_(q, .002 if k > 2000 else .02)
        for q, w in (('d', ld.item()), ('g', lg.item()), ('real', a.mean().item()), ('fake', b.mean().item()), ('h95 cm', 100 * h.flatten().kthvalue(int(.95 * h.numel()))[0].item()), ('m sd', m.std().item())): ma[q] = ma.get(q, w) * .98 + .02 * w
        if k % 500 == 0: print(k, f'{el / k:.3f}s', {q: round(w, 2) for q, w in ma.items()}, flush=True)
        if k % 1000 == 0: torch.save({'net': ema.state_dict(), 'd': d.state_dict()}, out); torch.save({'g': g.state_dict(), 'd': d.state_dict(), 'ema': ema.state_dict(), 'og': og.state_dict(), 'od': od.state_dict(), 'k': k, 'el': time.time() - t0}, ck + '~'); os.replace(ck + '~', ck)
    torch.save({'net': ema.state_dict(), 'd': d.state_dict()}, out)


if __name__ == '__main__': main()
