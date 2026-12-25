"""Real sonar of the kind on the Otter: 2617 objects cut out of Oculus M750d pictures (NKSID, Jiao et al.). Can the finder, taught on
simulated sonar only, tell the 834 tyres from the other seven kinds? real_oculus.py out.npz finder.bin"""
import sys, os, glob, numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
from fondale import engine as E
from make_finder import norm
BASE = os.path.join(os.environ.get('SONAR_REAL', 'real'), 'nksid'); N = 96


def look(im, size, flip):
    """The cut-out laid in the middle of a 96 x 96 picture, its longer side size cells of 4 cm. Returns for each kind the best score near the middle."""
    a = im.astype(np.float32); f = size / max(a.shape); e = cv2.resize(a * a, (max(4, round(a.shape[1] * f)), max(4, round(a.shape[0] * f))), interpolation=cv2.INTER_AREA); L = np.log(e + 25); L = L[::-1, ::-1] if flip else L; t, l = (N - L.shape[0]) // 2, (N - L.shape[1]) // 2
    while t > 0 or l > 0: p, q = min(max(t, 0), L.shape[0] - 1), min(max(l, 0), L.shape[1] - 1); L = np.pad(L, ((p, p), (q, q)), 'reflect'); t -= p; l -= q
    L = L[:N, :N]; L = np.pad(L, ((0, N - L.shape[0]), (0, N - L.shape[1])), 'edge'); G = np.ascontiguousarray(norm(L, np.ones_like(L, bool)), np.float32); o = np.zeros((32, 5), np.float32); n = E.L.sw_find_pic(E.asf(G), None, N, N, .01, o.ctypes.data_as(E.fp), 32); s = np.zeros(13)
    for u, v, sc, k, sh in o[:n]:
        if abs(u / .04 - N / 2) < size * .6 + 4 and abs(v / .04) < size * .6 + 4: s[int(k)] = max(s[int(k)], sc * sh)
    return s


def main(out, weights, sizes=(14, 18, 23, 29, 36)):
    E.weights(1, weights); R, K = [], []; kinds = sorted(os.listdir(BASE))
    for c, k in enumerate(kinds):
        for f in sorted(glob.glob(f'{BASE}/{k}/*')): im = cv2.imread(f, 0); R.append([[look(im, z, w) for z in sizes] for w in (0, 1)]); K.append(c)
        print(k, len(K), flush=True)
    np.savez(out, scores=np.array(R, np.float32), kind=np.array(K), kinds=np.array(kinds), sizes=np.array(sizes)); return np.array(R), np.array(K), kinds


def auc(s, y): o = np.argsort(np.argsort(s, kind='stable')); r = np.empty(len(s)); u, i, n = np.unique(s, return_inverse=True, return_counts=True); c = np.cumsum(n) - (n - 1) / 2; r = c[i]; return (r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())


if __name__ == '__main__':
    R, K, kinds = main(sys.argv[1], sys.argv[2]); T = E.OBJECTS.index('tyre'); y = K == kinds.index('tire')
    for w in (0, 1): print('turned' if w else 'as stored', {z: round(auc(R[:, w, i, T], y), 3) for i, z in enumerate((14, 18, 23, 29, 36))}, 'best over sizes', round(auc(R[:, w, :, T].max(1), y), 3))
