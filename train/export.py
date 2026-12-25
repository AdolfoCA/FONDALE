"""Write a trained network as 16-bit weights in the order the C code reads them, and pack all networks for the app.
export.py imagine.pt imagine unity/Assets/StreamingAssets/nets/imagine.bin"""
import sys, os, json, base64, numpy as np, torch
def flat(sd, order): return np.concatenate([np.concatenate([sd[f'{n}.weight'].numpy().ravel(), sd[f'{n}.bias'].numpy().ravel()]) for n in order])
NOISE = {'painter': ['n.0', 'n.1', 'n.2', 'n.3']}
ORDER = {'painter': ['k0', 'k1', 'k2', 'k3', 'out'], 'imagine': ['e1', 'e2', 'd1', 'e3', 'd2', 'e4', 'e5', 'u1', 'u2', 'u3', 'out'], 'planner': ['c1', 'c2', 'c3', 'f', 'pi'], 'finder': ['c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7', 'out']}
def save(pt, which, out): sd = torch.load(pt)['net']; a = np.concatenate([flat(sd, ORDER[which])] + [sd[n].numpy().ravel() for n in NOISE.get(which, [])]).astype(np.float16); a.tofile(out); return len(a)
def pack(web): f = lambda n: os.path.join(web, n + '.bin'); json.dump({n: base64.b64encode(open(f(n), 'rb').read()).decode() for n in ORDER if os.path.exists(f(n))}, open(os.path.join(web, 'nets.json'), 'w'))   # web hosts often refuse to serve .bin files
if __name__ == '__main__': print(save(*sys.argv[1:4]), 'weights'); pack(os.path.dirname(os.path.abspath(sys.argv[3])))
