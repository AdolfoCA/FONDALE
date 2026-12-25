// Finding lost objects in one ping, and painting seabed learned from real sonar pictures.
#include "slam.h"
#include "nn.h"
#define PX 0.04f
#define NC 12
static float *FI, *FA, *FB_, *FC_, *FT; static int fh, fw, cap_;
static void grow(int h, int w) { if (h * w <= cap_) return; cap_ = h * w; free(FI); free(FA); free(FB_); free(FC_); free(FT); FI = malloc(4 * cap_); FA = malloc(4 * (cap_ / 4 + 999) * 12); FB_ = malloc(4 * (cap_ / 16 + 999) * 24); FC_ = malloc(4 * (cap_ / 64 + 999) * 40); FT = malloc(4 * (cap_ / 4 + 999) * 15); }
// polar energies to the network's input: seen from above in the plane of the fan, local contrast only. scale stretches small scenes
static void picture(const float *I, float scale) {
    int nb = S.nb, nr = S.nr; float px = PX / scale, hb = 0.5f * S.fov; fh = ((int)ceilf(S.r1 / px) + 7) & ~7; int half = ((int)ceilf(S.r1 * sinf(fminf(hb, 1.5707963f)) / px) + 3) & ~3; fw = 2 * half; grow(fh, fw);
    int k = (int)(px / 2 / S.dr); if (k < 1) k = 1; static float *Lg; static int lc; if (nb * nr > lc) { lc = nb * nr; free(Lg); Lg = malloc(4 * lc); }
    for (int b = 0; b < nb; b++) { const float *s = I + (size_t)b * nr; float *d = Lg + (size_t)b * nr, run = 0; for (int r = 0; r < k; r++) run += s[r]; for (int r = 0; r < nr; r++) { if (r + k < nr) run += s[r + k]; if (r - k - 1 >= 0) run -= s[r - k - 1]; d[r] = logf((run > 0 ? run : 0) / (2 * k + 1) + 1e-7f); } }
    int h4 = fh / 4, w4 = fw / 4; static float *A[3], *T; static int ac; if (h4 * w4 > ac) { ac = h4 * w4; for (int q = 0; q < 3; q++) { free(A[q]); A[q] = malloc(4 * ac); } free(T); T = malloc(4 * ac); } for (int q = 0; q < 3; q++) memset(A[q], 0, 4 * h4 * w4);
    for (int i = 0; i < fh; i++) for (int j = 0; j < fw; j++) { float x = (i + .5f) * px, y = (j + .5f - half) * px, r = (sqrtf(x * x + y * y) - S.r0) / S.dr - .5f, t = (atan2f(y, x) + hb) / S.db; float *o = &FI[i * fw + j]; *o = -99; if (r <= 1 || r >= nr - 2 || t < 0 || t > nb - 1) continue; int a = (int)t, c = (int)r; if (a > nb - 2) a = nb - 2; float f = t - a, g = r - c; const float *p = Lg + (size_t)a * nr + c, *q = p + nr; float v = (p[0] * (1 - g) + p[1] * g) * (1 - f) + (q[0] * (1 - g) + q[1] * g) * f; *o = v; int z = (i >> 2) * w4 + (j >> 2); A[0][z] += .0625f; A[1][z] += v * .0625f; A[2][z] += v * v * .0625f; }
    float G[33]; for (int i = 0; i < 33; i++) { float u = (i - 16) / 4.f; G[i] = expf(-.5f * u * u) * 0.09974f; }
    for (int q = 0; q < 3; q++) { memset(T, 0, 4 * h4 * w4); for (int i = 0; i < h4; i++) for (int k2 = -16; k2 <= 16; k2++) { int s = i + k2; if (s < 0 || s >= h4) continue; float g = G[k2 + 16]; float *d = T + i * w4, *p = A[q] + s * w4; for (int j = 0; j < w4; j++) d[j] += g * p[j]; } memset(A[q], 0, 4 * h4 * w4); for (int i = 0; i < h4; i++) for (int k2 = -16; k2 <= 16; k2++) { float g = G[k2 + 16]; float *d = A[q] + i * w4, *p = T + i * w4; int a = k2 < 0 ? -k2 : 0, b = k2 > 0 ? w4 - k2 : w4; for (int j = a; j < b; j++) d[j] += g * p[j + k2]; } }
    for (int i = 0; i < fh; i++) { float u = (i + .5f) / 4 - .5f; int a = (int)floorf(u); float f = u - a; int a0 = a < 0 ? 0 : a, a1 = a + 1 >= h4 ? h4 - 1 : a + 1; for (int j = 0; j < fw; j++) { float *o = &FI[i * fw + j]; if (*o < -90) { *o = 0; continue; } float v = (j + .5f) / 4 - .5f; int b = (int)floorf(v); float g = v - b; int b0 = b < 0 ? 0 : b, b1 = b + 1 >= w4 ? w4 - 1 : b + 1; float m[3]; for (int q = 0; q < 3; q++) m[q] = (A[q][a0 * w4 + b0] * (1 - g) + A[q][a0 * w4 + b1] * g) * (1 - f) + (A[q][a1 * w4 + b0] * (1 - g) + A[q][a1 * w4 + b1] * g) * f; float w = m[0] + 1e-3f, mu = m[1] / w, sd = sqrtf(fmaxf(m[2] / w - mu * mu, 1e-3f)), z = (*o - mu) / (sd + .15f); *o = z < -3 ? -3 : z > 5 ? 5 : z; } }
}
// finds in the picture that is loaded: rows of (ahead m, left m, score, kind, share of that kind) in the plane of the fan
static int detect(float px, float thr, float *out, int maxn) {
    const float *w = weights(W_FINDER); if (!w) return 0; int h1 = fh / 2, w1 = fw / 2, h2 = fh / 4, w2 = fw / 4, h3 = fh / 8, w3 = fw / 8, n = 0; static float *O; static int oc; if (h3 * w3 * (3 + NC) > oc) { oc = h3 * w3 * (3 + NC); free(O); O = malloc(4 * oc); }
#define CV(in, ci, h, wd, o, co, st, hh, ww) do { conv3(in, ci, h, wd, w, w + (ci) * (co) * 9, o, co, st); w += (ci) * (co) * 9 + (co); relu(o, (size_t)(co) * (hh) * (ww)); } while (0)
#define AD(d, s, n_) for (int o_ = 0; o_ < (n_); o_++) (d)[o_] += (s)[o_]
    CV(FI, 1, fh, fw, FA, 12, 2, h1, w1); CV(FA, 12, h1, w1, FB_, 24, 2, h2, w2); CV(FB_, 24, h2, w2, FT, 24, 1, h2, w2); AD(FB_, FT, 24 * h2 * w2); CV(FB_, 24, h2, w2, FC_, 40, 2, h3, w3); for (int r = 0; r < 3; r++) { CV(FC_, 40, h3, w3, FT, 40, 1, h3, w3); AD(FC_, FT, 40 * h3 * w3); } conv1(FC_, 40, h3 * w3, w, w + 40 * (3 + NC), O, 3 + NC);
    int N = h3 * w3; for (int i = 0; i < h3; i++) for (int j = 0; j < w3; j++) { float v = O[i * w3 + j]; int top = 1; for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) { int p = i + a, q = j + b; if (p >= 0 && q >= 0 && p < h3 && q < w3 && O[p * w3 + q] > v) top = 0; } float s = 1 / (1 + expf(-v)); if (!top || s < thr || n >= maxn) continue; int o = i * w3 + j, bk = 0; float sum = 0, bv = -1e9f; for (int k = 0; k < NC; k++) { float z = O[(3 + k) * N + o]; if (z > bv) { bv = z; bk = k; } } for (int k = 0; k < NC; k++) sum += expf(O[(3 + k) * N + o] - bv); float *r = out + 5 * n++; r[0] = (i + .5f + O[N + o]) * 8 * px; r[1] = ((j + .5f + O[2 * N + o]) * 8 - fw / 2) * px; r[2] = s; r[3] = bk + 1; r[4] = 1 / sum; }
    return n;
}
API int sw_find(const float *I, float thr, float scale, float *out, int maxn) { picture(I, scale); return detect(PX / scale, thr, out, maxn); }
// the same for a picture that came from elsewhere: h x w log energies seen from above, metres per pixel already matched to 4 cm; mask 0 where there is no picture
API int sw_find_pic(const float *P, const uint8_t *mask, int h, int w, float thr, float *out, int maxn) { fh = h; fw = w; grow(h, w); memcpy(FI, P, 4 * (size_t)h * w); (void)mask; return detect(PX, thr, out, maxn); }
API float *sw_find_input(int *h, int *w) { *h = fh; *w = fw; return FI; }
// a point of the fan picture (ahead, left, both in the fan's plane) on a flat seabed H below: metres ahead and left of the boat's heading
API void sw_fan2ground(float x, float y, float pitch, float roll, float H, float *out) { float M[9]; sw_rot(0, pitch, roll, S.tilt, M); float r = hypotf(x, y), b = atan2f(y, x), A = M[6] * cosf(b) + M[7] * sinf(b), B = M[8], R = hypotf(A, B), t = -H / (r * R); if (t < -1) t = -1; float e = asinf(t) - atan2f(A, B), qx = r * cosf(e) * cosf(b), qy = r * cosf(e) * sinf(b), qz = r * sinf(e); out[0] = M[0] * qx + M[1] * qy + M[2] * qz; out[1] = M[3] * qx + M[4] * qy + M[5] * qz; }

// ---- the painter: noise in, heights and backscatter out, a tile at a time so that any size fits in memory
#define NZ 12
static const int PC[4] = {40, 24, 14, 8};
static float ngau(int x, int y, uint32_t s) { float u = sw_u01(x, y, s) + 1e-7f, v = sw_u01(x, y, s + 1); return sqrtf(-2 * logf(u)) * cosf(6.2831853f * v); }
API int sw_paint(float cx, float cy, float r, float cell, float gh, float gdb, uint32_t seed) { // adds to the world; r <= 0: everywhere
    const float *w0 = weights(W_PAINTER); if (!w0) return 0; enum { T = 16, M = 3, LT = T + 2 * M }; // tiles of 16 x 16 noise cells (128 x 128 out) with 3 of margin
    static float *a, *b; if (!a) { a = malloc(4 * (size_t)LT * LT * 64 * 26); b = malloc(4 * (size_t)LT * LT * 64 * 26); } float WX = W.nx * W.res, WY = W.ny * W.res; int tx = (int)ceilf(WX / cell / (8 * T)), ty = (int)ceilf(WY / cell / (8 * T)); static float hm[(8 * T + 2) * (8 * T + 2)], db[(8 * T + 2) * (8 * T + 2)];
    for (int i = 0; i < tx; i++) for (int j = 0; j < ty; j++) {
        float X0 = i * 8 * T * cell, Y0 = j * 8 * T * cell; if (r > 0 && hypotf(X0 + 4 * T * cell - cx, Y0 + 4 * T * cell - cy) > r * 1.4f + 6 * T * cell) continue;
        for (int z = 0; z < NZ; z++) for (int x = 0; x < LT; x++) for (int y = 0; y < LT; y++) a[(z * LT + x) * LT + y] = ngau(i * T + x - M, j * T + y - M, seed + 31 * z);
        const float *w = w0; int n = LT, ci = NZ; const float *nw = w0; for (int q = 0; q < 4; q++) nw += (q ? PC[q - 1] : NZ) * PC[q] * 9 + PC[q]; nw += PC[3] * 2 * 9 + 2;
        for (int q = 0; q < 4; q++) { if (q) { upsample2(a, ci, n, n, b); float *t = a; a = b; b = t; n *= 2; } int co = PC[q]; conv3(a, ci, n, n, w, w + ci * co * 9, b, co, 1); w += ci * co * 9 + co; int s = 1 << q; for (int x = 0; x < n; x++) for (int y = 0; y < n; y++) { float e = ngau((i * T - M) * s + x, (j * T - M) * s + y, seed + 977 + 13 * q); for (int c = 0; c < co; c++) { float *p = &b[((size_t)c * n + x) * n + y], v = *p + nw[c] * e; *p = v > 0 ? v : .2f * v; } } nw += co; ci = co; float *t = a; a = b; b = t; }
        conv3(a, ci, n, n, w, w + ci * 2 * 9, b, 2, 1);
        int N = 8 * T + 2; for (int x = 0; x < N; x++) for (int y = 0; y < N; y++) { int p = x + 8 * M - 1, q = y + 8 * M - 1; float h = b[p * n + q], m = b[(n + p) * n + q], X = X0 + (x - .5f) * cell, Y = Y0 + (y - .5f) * cell, k = 1; if (r > 0) { float d = hypotf(X - cx, Y - cy) / r; k = d < .85f ? 1 : d > 1.1f ? 0 : (1.1f - d) / .25f; } hm[y * N + x] = k * gh * .30f * (h > 20 ? h : logf(1 + expf(h))); db[y * N + x] = k * gdb * 4.343f * 1.8f * tanhf(m); }
        // lay the tile down, each world cell taken once
        int x0 = (int)ceilf(X0 / W.res), x1 = (int)ceilf((X0 + 8 * T * cell) / W.res), y0 = (int)ceilf(Y0 / W.res), y1 = (int)ceilf((Y0 + 8 * T * cell) / W.res); if (x1 > W.nx) x1 = W.nx; if (y1 > W.ny) y1 = W.ny;
        for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) { float u = (x * W.res - X0) / cell + .5f, v = (y * W.res - Y0) / cell + .5f; int p = (int)u, q = (int)v; if (p > N - 2) p = N - 2; if (q > N - 2) q = N - 2; float f = u - p, g = v - q; int o = q * N + p;
#define B4(F) ((F[o] * (1 - f) + F[o + 1] * f) * (1 - g) + (F[o + N] * (1 - f) + F[o + N + 1] * f) * g)
            float dh = B4(hm), dd = B4(db); size_t z = (size_t)y * W.nx + x; W.h[z] += dh; float mv = W.mu[z] + dd * 4; W.mu[z] = mv < 0 ? 0 : mv > 255 ? 255 : (uint8_t)(mv + .5f); if (dh > .06f && W.lab[z] < 100) W.lab[z] = T_WEED; }
    }
    return 1;
}
