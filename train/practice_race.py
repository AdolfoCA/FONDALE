"""The race in the practice ground (no sonar pictures): the policy, random turns and fixed patterns, all given the same budget and seeds."""
import sys, os, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = sys.argv[:2]
import planner as P


def play(net, n=400, mode='best', seed0=500_000):
    """One survey per seed. The boats draw budgets of 190 to 260 m, so each is compared with fixed patterns of its own length."""
    P.L.sw_plan_make(n); env = P.Boats(n, seed0); done = np.zeros(n, bool); out = np.zeros((n, 3)); torch.manual_seed(1)
    while not done.all():
        o, m = env.obs(); l, _ = net(o); l = l.masked_fill(m < .5, -1e9); a = l.argmax(1) if mode == 'best' else torch.distributions.Categorical(logits=l).sample(); _, d, i = env.step(a.numpy()); new = (d > 0) & ~done; out[new] = i[new]; done |= d > 0
    return out


if __name__ == '__main__':
    torch.set_grad_enabled(False); net = P.Policy(); net.load_state_dict(torch.load(sys.argv[1])['net']); raw = P.Policy(); r = {'policy, best move': play(net), 'policy, drawn moves': play(net, mode='draw'), 'random turns': play(raw, mode='draw')}
    for k in ('mow', 'tight', 'cross6'): r[k] = np.array([P.fixed(k, 500_000 + s, float(b)) for s, b in enumerate(r['policy, best move'][:, 2])])[:, :3]
    for k, v in r.items(): print(f'{k:22s} error {v[:, 0].mean():.3f} (sd {v[:, 0].std():.3f})  seen {v[:, 1].mean() * 100:.1f}%  length {v[:, 2].mean():.0f} m')
