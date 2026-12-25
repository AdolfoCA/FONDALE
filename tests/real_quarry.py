"""Do painted seabeds sound real? A fresh critic learns to tell real quarry pictures from simulated ones and is then asked about a
sequence nobody trained on. 50 % right means it cannot tell; 100 % means it always can. real_quarry.py painter.pt out.npz"""
import sys, os, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import painter as P
from fondale import engine as E
BASE = os.path.join(os.environ.get('SONAR_REAL', 'real'), 'marine-debris-fls-datasets/md_fls_dataset/data/quarry-fullsize')


def hand_made(n, rng, cell=.035):
    """Heights and backscatter of the seabeds I would have built by hand: sand or gravel with stones, shells and plants."""
    H, M = [], []
    while len(H) < n:
        U = rng.uniform; b = U(-30, -22); la = [dict(type='sediment', p=[b, U(3, 15), U(.4, 1.4), U(.5, 4), U(1, 4)]), dict(type='rocks', p=[10 ** U(-1, .5), 3, U(10, 35), b + U(6, 12)]), dict(type='specks', p=[10 ** U(-.5, .5), U(3, 8), b + U(6, 13)])]
        if rng.random() < .5: la.append(dict(type='weed', p=[U(.05, .4), U(8, 30), b + U(5, 12), U(.6, 2)]))
        E.world(dict(size=[20, 20], seed=int(rng.integers(1, 1 << 30)), layers=la)); h = E.arr(E.L.sw_h(), 800, 800).copy(); m = E.arr(E.L.sw_mu(), 800, 800).astype(np.float32) * .25 * .2303
        for _ in range(12):
            a, c = rng.integers(0, 800 - 80, 2); i = (np.arange(56) * cell / .025).astype(int); q = np.ix_(a + i, c + i); hh = h[q]; H.append(hh - np.quantile(hh, .1)); M.append(m[q] - m[q].mean())
    return torch.from_numpy(np.array(H[:n], np.float32))[:, None], torch.from_numpy(np.array(M[:n], np.float32))[:, None]


class Critic(P.D):                                       # judges every picture on its own
    def forward(s, x): y = s.f[:6](x); return s.f[6:](torch.cat([y, y[:, :1] * 0], 1)).flatten()


def critic(real, fake, steps=700, seed=0):
    torch.manual_seed(seed); d = Critic(24); o = torch.optim.Adam(d.parameters(), 1e-3)
    for k in range(steps):
        r = real[torch.randint(0, len(real), (48,))]; r = r.flip(3) if k % 2 else r; f = fake[torch.randint(0, len(fake), (48,))]; l = F.softplus(-d(r)).mean() + F.softplus(d(f)).mean(); o.zero_grad(); l.backward(); o.step()
    return d


def pictures(hm, seed=0): torch.manual_seed(seed); return P.squash(torch.cat([P.sonar(h, m) for h, m in zip(hm[0].split(256), hm[1].split(256))])[:, :, 8:48, 8:48])


def main(pt, out, n=3000):
    X, S = P.real_patches(BASE); X = torch.from_numpy(X)[:, None]; tr, te = P.squash(X[S != 5]), P.squash(X[S == 5]); g = P.G(); g.load_state_dict(torch.load(pt)['net']); rng = np.random.default_rng(3); torch.manual_seed(9)
    with torch.no_grad(): z = [g(torch.randn(256, P.NZ, 7, 7)) for _ in range(2 * n // 256 + 1)]
    painted = pictures((torch.cat([a for a, _ in z]), torch.cat([b for _, b in z]))); hm = hand_made(2 * n, rng); hand = pictures(hm); bare = pictures((torch.zeros(2 * n, 1, 56, 56), torch.zeros(2 * n, 1, 56, 56))); res = {}
    for name, f in (('bare bed', bare), ('built by hand', hand), ('painted', painted)):
        a = []
        for seed in range(3):
            d = critic(tr, f[:n], seed=seed)
            with torch.no_grad(): d.eval(); r, q = torch.cat([d(x) for x in te.split(64)]), torch.cat([d(x) for x in f[n:].split(64)]); a.append((((r > 0).float().mean() + (q < 0).float().mean()) / 2).item())
        res[name] = a; print(f'{name:14s} told from real: {np.mean(a) * 100:.1f}% ({min(a) * 100:.0f} to {max(a) * 100:.0f})', flush=True)
    np.savez(out, names=np.array(list(res)), acc=np.array(list(res.values())), real=te[:64].numpy(), painted=painted[:64].numpy(), hand=hand[:64].numpy(), bare=bare[:64].numpy()); return res


if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
