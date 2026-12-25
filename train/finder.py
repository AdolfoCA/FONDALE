"""The object finder: a small network that marks tyres, ROVs, bicycles... in one sonar picture. Learns only from simulated pictures."""
import sys, os, glob, time, math, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
NC = 12


class Finder(nn.Module):  # one output cell per 8 x 8 pixels (32 cm): how sure, where inside the cell, which object
    def __init__(s, a=12, b=24, c=40):
        super().__init__(); C = lambda i, o, st=1: nn.Conv2d(i, o, 3, st, 1); s.c1, s.c2, s.c3, s.c4, s.c5, s.c6, s.c7 = C(1, a, 2), C(a, b, 2), C(b, b), C(b, c, 2), C(c, c), C(c, c), C(c, c); s.out = nn.Conv2d(c, 3 + NC, 1);
        with torch.no_grad(): s.out.bias[0] = -3.5

    def forward(s, x): r = F.relu; x = r(s.c1(x)); x = r(s.c2(x)); x = x + r(s.c3(x)); x = r(s.c4(x)); x = x + r(s.c5(x)); x = x + r(s.c6(x)); x = x + r(s.c7(x)); return s.out(x)


def targets(Y, n):
    B = len(Y); g = torch.arange(n) + .5; heat = torch.zeros(B, n, n); idx, off = [], []
    for k in range(Y.shape[1]):
        u, v, c, e = Y[:, k, 0] / 8, Y[:, k, 1] / 8, Y[:, k, 2].long(), Y[:, k, 3] / 8; ok = c > 0
        if not ok.any(): break
        sg = (e * .5).clamp(.55, 1.6).view(-1, 1, 1); h = torch.exp(-((g.view(1, -1, 1) - u.view(-1, 1, 1)) ** 2 + (g.view(1, 1, -1) - v.view(-1, 1, 1)) ** 2) / (2 * sg ** 2)) * ok.view(-1, 1, 1); heat = torch.maximum(heat, h); i_, j_ = u[ok].long().clamp(0, n - 1), v[ok].long().clamp(0, n - 1); off.append(torch.stack([u[ok] - i_ - .5, v[ok] - j_ - .5], 1)); idx.append(torch.stack([torch.arange(B)[ok], i_, j_, c[ok] - 1], 1)); heat[idx[-1][:, 0], idx[-1][:, 1], idx[-1][:, 2]] = 1
    return heat, torch.cat(idx), torch.cat(off)


def main():
    fs = sorted(glob.glob(sys.argv[1] + '/*.npz')); D = [np.load(f) for f in fs]; X = torch.from_numpy(np.concatenate([d['X'] for d in D])); Y = torch.from_numpy(np.concatenate([d['Y'] for d in D])); n = len(X); nv = 600; print(n, 'pictures', flush=True); torch.manual_seed(0); net = Finder().to(memory_format=torch.channels_last); print(sum(p.numel() for p in net.parameters()), 'weights'); hours = float(sys.argv[3]); t0 = time.time(); opt = torch.optim.AdamW(net.parameters(), 3e-3, weight_decay=1e-4); k = 0; ma = {}; ck = sys.argv[2] + '.ck'
    if os.path.exists(ck): c = torch.load(ck, weights_only=False); net.load_state_dict(c['net']); opt.load_state_dict(c['opt']); k = c['k']; t0 -= c['el']; torch.manual_seed(k); print('resumed at', k)
    while (el := time.time() - t0) < hours * 3600:
        lr = 3e-3 * min(1, k / 200 + .05) * .5 * (1 + math.cos(math.pi * el / hours / 3600)); [g.update(lr=lr) for g in opt.param_groups]
        i = torch.randint(0, n - nv, (24,)); x = X[i].float() / 25; y = Y[i].clone(); ok = y[..., 2] > 0
        if torch.rand(1) < .5: x = x.flip(2); y[..., 1] = torch.where(ok, 192 - y[..., 1], y[..., 1])
        x = x * (.7 + .6 * torch.rand(24, 1, 1)) + torch.randn_like(x) * .25 * torch.rand(24, 1, 1); 
        with torch.autocast('cpu', dtype=torch.bfloat16): o = net(x[:, None].contiguous(memory_format=torch.channels_last))
        o = o.float(); h, ix, of = targets(y, 24); p = torch.sigmoid(o[:, 0]).clamp(1e-4, 1 - 1e-4); pos = h == 1
        L1 = -(((1 - p) ** 2 * torch.log(p)) * pos).sum() - (((1 - h) ** 4 * p ** 2 * torch.log(1 - p)) * ~pos).sum(); q = o[ix[:, 0], :, ix[:, 1], ix[:, 2]]; cls = F.cross_entropy(q[:, 3:], ix[:, 3], reduction='sum'); loss = (L1 + .5 * cls + (q[:, 1:3] - of).abs().sum()) / max(len(ix), 1); opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 2.); opt.step(); k += 1; acc = (q[:, 3:].argmax(1) == ix[:, 3]).float().mean().item()
        for a, b in (('det', L1.item() / len(ix)), ('cls', cls.item() / len(ix)), ('acc', acc)): ma[a] = ma.get(a, b) * .98 + .02 * b
        if k % 200 == 0: print(k, f'{el / k:.3f}s', {a: round(b, 3) for a, b in ma.items()}, flush=True)
        if k % 500 == 0: torch.save({'net': net.state_dict()}, sys.argv[2]); torch.save({'net': net.state_dict(), 'opt': opt.state_dict(), 'k': k, 'el': time.time() - t0}, ck + '~'); os.replace(ck + '~', ck)
    torch.save({'net': net.state_dict()}, sys.argv[2])


if __name__ == '__main__': main()
