"""Real sonar, lost objects: tyres in a water tank (ARIS Explorer 3000, 1868 pictures with boxes). The finder has only ever seen simulated sonar."""
import sys, os, glob, numpy as np, cv2, xml.etree.ElementTree as T
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
from fondale import engine as E
from make_finder import norm
BASE = os.path.join(os.environ.get('SONAR_REAL', 'real'), 'marine-debris-fls-datasets/md_fls_dataset/data/watertank-segmentation')


def boxes(f):
    out = []
    for o in T.parse(f).getroot().findall('object'): b = o.find('bndbox'); out.append((o.find('name').text, *[float(b.find(k).text) for k in 'xywh']))
    return out


def find(img, f, thr=.05):
    """Finds in one 8-bit picture (apex at the bottom), shrunk by f. Returns column, row in the original picture, score, kind, share."""
    a = img.astype(np.float32); h, w = int(np.ceil(img.shape[0] * f / 8) * 8), int(np.ceil(img.shape[1] * f / 8) * 8); e = cv2.resize(a * a, (int(img.shape[1] * f), int(img.shape[0] * f)), interpolation=cv2.INTER_AREA); ok = cv2.resize((a > 0).astype(np.float32), (e.shape[1], e.shape[0]), interpolation=cv2.INTER_AREA) > .5; ok = cv2.morphologyEx(ok.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0
    P = np.zeros((h, w), np.float32); O = np.zeros((h, w), bool); P[:e.shape[0], :e.shape[1]] = np.log(e + 25)[::-1, ::-1]; O[:e.shape[0], :e.shape[1]] = ok[::-1, ::-1]; G = np.ascontiguousarray(norm(P * O, O), np.float32); o = np.zeros((64, 5), np.float32); n = E.L.sw_find_pic(E.asf(G), None, h, w, thr, o.ctypes.data_as(E.fp), 64)
    return [(img.shape[1] - (r[1] / .04 + w / 2) / f, img.shape[0] - r[0] / .04 / f, r[2], int(r[3]), r[4]) for r in o[:n]]


def average_precision(det, ngt):  # det: (score, right?) sorted by score
    d = sorted(det, key=lambda q: -q[0]); tp = np.cumsum([q[1] for q in d]); k = np.arange(1, len(d) + 1); P, R = tp / k, tp / ngt; m = np.maximum.accumulate(P[::-1])[::-1]; return float(np.sum(np.diff(np.r_[0, R]) * m)), P, R


KINDS = {'Tire': 'tyre', 'Chain': 'chain'}


def blobs(img, f, top=12):
    """The simple rival: bright spots of a tyre's size (difference of two blurs), no learning at all. Same outputs as find."""
    a = img.astype(np.float32); w, h = int(img.shape[1] * f), int(img.shape[0] * f); e = cv2.resize(a * a, (w, h), interpolation=cv2.INTER_AREA); L = norm(np.log(e + 25), e > 0); D = cv2.GaussianBlur(L, (0, 0), 5) - cv2.GaussianBlur(L, (0, 0), 11); pk = (D == cv2.dilate(D, np.ones((15, 15)))) & (D > 0); y, x = np.nonzero(pk); k = np.argsort(-D[y, x])[:top]
    return [((x[i] + .5) / f, (y[i] + .5) / f, float(D[y[i], x[i]]), 1, 1.) for i in k]


SHRINK = (.18, .205, .23, .26, .29, .325, .36, .41)


def main(out, weights, shrink=SHRINK, first=0, last=None, step=1, how=find):
    """Runs the finder over the tank pictures. Saves every find: picture, shrink factor, column, row, score, kind, share of that kind."""
    if weights: E.weights(1, weights)
    fs = sorted(glob.glob(BASE + '/Images/*'), key=lambda f: int(os.path.splitext(f)[0].split('-')[-1]))[first:last:step]; rows = []
    for k, f in enumerate(fs):
        im = cv2.imread(f, 0)
        for s in shrink: rows += [(k, s, *q) for q in how(im, s)]
        if k % 300 == 299: print(k + 1, 'pictures', len(rows), 'finds', flush=True)
    np.savez(out, rows=np.array(rows, np.float32), files=np.array([os.path.basename(f) for f in fs])); return np.array(rows, np.float32), [os.path.basename(f) for f in fs]


def judge(rows, files, kind, shrink, margin=0.):
    """A find is right when its centre lies in a box of that kind that has not been taken yet. Returns average precision and the curve."""
    ki = E.OBJECTS.index(KINDS[kind]); G = [[b for b in boxes(f'{BASE}/BoxAnnotations/' + os.path.splitext(f)[0] + '.xml') if b[0] == kind] if f else [] for f in files]; r = rows[(np.abs(rows[:, 1] - shrink) < 1e-3) & (rows[:, 5] == ki)]; r = r[np.argsort(-r[:, 4] * r[:, 6])]; used = set(); det = []
    for k, s, x, y, sc, c, sh in r:
        hit = next((j for j, b in enumerate(G[int(k)]) if b[1] - margin <= x <= b[1] + b[3] + margin and b[2] - margin <= y <= b[2] + b[4] + margin), None); ok = hit is not None and (int(k), hit) not in used; det.append((sc * sh, ok)); ok and used.add((int(k), hit))
    n = sum(map(len, G)); return (*average_precision(det, n), n) if det else (0., np.array([0.]), np.array([0.]), n)


def merge(rows, kind, near=1.0):
    """The size of a picture element is not given with these pictures, so every size is looked at and the surest find is kept where two lie within about half a tyre of each other. Nothing is tuned on real pictures."""
    q = rows[rows[:, 5] == E.OBJECTS.index(KINDS[kind])]; q = q[np.lexsort((-q[:, 4] * q[:, 6], q[:, 0]))]; out, cur, kept = [], -1, []
    for a in q:
        if a[0] != cur: cur, kept = a[0], []
        if any(np.hypot(a[2] - b[2], a[3] - b[3]) < near * 8 / max(a[1], b[1]) for b in kept): continue
        kept.append(a); b = a.copy(); b[1] = .29; out.append(b)
    return np.array(out)


if __name__ == '__main__':
    r, fs = main(sys.argv[1], sys.argv[2]); b, _ = main(sys.argv[1].replace('.npz', '_spots.npz'), None, how=blobs)
    for kind in KINDS: ap, P, R, n = judge(merge(r, kind), fs, kind, .29); k = int(np.argmax(2 * P * R / (P + R + 1e-9))); print(f'{kind}: average precision {ap:.3f} over {n}; at the best balance {R[k] * 100:.0f}% found, {P[k] * 100:.0f}% of finds right')
    print(f"bright spots of a tyre's size: average precision {judge(merge(b, 'Tire'), fs, 'Tire', .29)[0]:.3f}")
