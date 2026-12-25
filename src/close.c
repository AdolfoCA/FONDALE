// Recognising places. Each keyframe is a picture of the seabed from one viewpoint. To compare two of them, the older one is
// redrawn as it should look from the newer viewpoint (plainly, or through the imagination) and slid over the newer one.
#include "slam.h"
#include "nn.h"
#define NR 48
#define NT 104
#define RR0 2.0f
#define DR 0.2f
#define DT (1.45f * D2R)
#define SRC 20                       // shifts of up to 4 m
static float CTH[NT], STH[NT], G7[25]; static int ready;
static float TW[NF], TWI[NF]; static int REV[NF];
static void init(void) {
    if (ready) return; ready = 1;
    for (int i = 0; i < NT; i++) { float t = (i + 0.5f - NT / 2) * DT; CTH[i] = cosf(t); STH[i] = sinf(t); }
    for (int i = 0; i < 25; i++) { float u = (i - 12) / 2.5f; G7[i] = abs(i - 12) > 8 ? 0 : expf(-0.5f * u * u); }   // what is slower than about 60 cm says little about the place
    for (int i = 0; i < NF; i++) { TW[i] = cosf(-6.2831853f * i / NF); TWI[i] = sinf(-6.2831853f * i / NF); int r = 0; for (int b = 0; b < 7; b++) if (i >> b & 1) r |= 64 >> b; REV[i] = r; }
}
// 128 x 128 complex transform; every butterfly works on whole rows
static void fftcol(float *re, float *im, int inv) {
    static float t[NF];
    for (int i = 0; i < NF; i++) if (REV[i] > i) for (int q = 0; q < 2; q++) { float *a = (q ? im : re) + i * NF, *b = (q ? im : re) + REV[i] * NF; memcpy(t, a, 4 * NF); memcpy(a, b, 4 * NF); memcpy(b, t, 4 * NF); }
    for (int len = 2; len <= NF; len <<= 1) { int h = len / 2, st = NF / len;
        for (int j = 0; j < h; j++) { float wr = TW[j * st], wi = inv ? -TWI[j * st] : TWI[j * st];
            for (int i = j; i < NF; i += len) { float *ar = re + i * NF, *ai = im + i * NF, *br = re + (i + h) * NF, *bi = im + (i + h) * NF; for (int x = 0; x < NF; x++) { float ur = br[x] * wr - bi[x] * wi, ui = br[x] * wi + bi[x] * wr; br[x] = ar[x] - ur; bi[x] = ai[x] - ui; ar[x] += ur; ai[x] += ui; } } } }
}
static void transpose(float *a) { for (int i = 0; i < NF; i++) for (int j = i + 1; j < NF; j++) { float t = a[i * NF + j]; a[i * NF + j] = a[j * NF + i]; a[j * NF + i] = t; } }
void fft2(float *re, float *im, int inv) { fftcol(re, im, inv); transpose(re); transpose(im); fftcol(re, im, inv); }   // left transposed: products are taken in that order, and the way back undoes it
static void blur7(const float *in, float *out) {
    static float t[HX * HY]; memset(t, 0, sizeof t); memset(out, 0, 4 * HX * HY);
    for (int x = 0; x < HX; x++) for (int k = -8; k <= 8; k++) { int q = x + k; if (q < 0 || q >= HX) continue; const float *s = in + q * HY; float g = G7[k + 12], *d = t + x * HY; for (int y = 0; y < HY; y++) d[y] += g * s[y]; }
    for (int x = 0; x < HX; x++) { const float *s = t + x * HY; float *d = out + x * HY; for (int k = -8; k <= 8; k++) { float g = G7[k + 12]; int a = k < 0 ? -k : 0, b = k > 0 ? HY - k : HY; for (int y = a; y < b; y++) d[y] += g * s[y + k]; } }
}
static void highpass(float *p, const float *w) { static float a[HX * HY], b[HX * HY], c[HX * HY]; for (int i = 0; i < HX * HY; i++) a[i] = p[i] * w[i]; blur7(a, b); blur7(w, c); for (int i = 0; i < HX * HY; i++) { float v = p[i] - b[i] / (c[i] + 1e-3f); p[i] = w[i] > 0 ? (v > 1.5f ? 1.5f : v < -1.5f ? -1.5f : v) : 0; } }
static float full[GX * GY], fullw[GX * GY];
static inline float at10(const float *a, float x, float y) { float u = x / GC - 0.5f, v = (y + 10.4f) / GC - 0.5f; int i = (int)floorf(u), j = (int)floorf(v); float f = u - i, g = v - j, s = 0; for (int q = 0; q < 4; q++) { int p = i + (q >> 1), r = j + (q & 1); if (p < 0 || r < 0 || p >= GX || r >= GY) continue; s += a[p * GY + r] * ((q >> 1) ? f : 1 - f) * ((q & 1) ? g : 1 - g); } return s; }
static inline float at20(const float *a, float x, float y) { float u = x / HC - 0.5f, v = (y + 10.4f) / HC - 0.5f; int i = (int)floorf(u), j = (int)floorf(v); float f = u - i, g = v - j, s = 0; for (int q = 0; q < 4; q++) { int p = i + (q >> 1), r = j + (q & 1); if (p < 0 || r < 0 || p >= HX || r >= HY) continue; s += a[p * HY + r] * ((q >> 1) ? f : 1 - f) * ((q & 1) ? g : 1 - g); } return s; }
static inline float pol(const float *a, float fr, float ft) { int i = (int)floorf(fr), j = (int)floorf(ft); float f = fr - i, g = ft - j, s = 0; for (int q = 0; q < 4; q++) { int p = i + (q >> 1), r = j + (q & 1); if (p < 0 || r < 0 || p >= NR || r >= NT) continue; s += a[p * NT + r] * ((q >> 1) ? f : 1 - f) * ((q & 1) ? g : 1 - g); } return s; }
static inline void topol(float x, float y, float *fr, float *ft) { *fr = (sqrtf(x * x + y * y) - RR0) / DR - 0.5f; *ft = atan2f(y, x) / DT + NT / 2 - 0.5f; }

// what slope and shadow do to the echo of heights h (polar grid of the one who looks, H above the bed), natural log
static void geometry(const float *h, float H, float *g) {
    for (int j = 0; j < NT; j++) { float hz = -1e9f; for (int r = 0; r < NR; r++) { int o = r * NT + j; float R = RR0 + (r + 0.5f) * DR, sl = r > 0 && r < NR - 1 ? (h[o + NT] - h[o - NT]) / (2 * DR) : 0, d = H - h[o]; if (d < 0.5f) d = 0.5f; float q = (1 + sl * R / d) * 6, sp = q > 20 ? q : logf(1 + expf(q)), e = (h[o] - H) / R, top = r ? hz : e - 1, v = 1 / (1 + expf(-((e - top) / 0.012f + 2))); g[o] = 2 * logf(sp / 6 + 0.03f) - 0.5f * logf(1 + sl * sl) + logf(v * 0.95f + 0.05f); if (e > hz) hz = e; } }
}
// 20 cm picture for comparing, and the network's guess of the heights
API void sw_kf_prepare(int i, int imagine) {
    init(); KF *k = &K[i]; if (!k->p2) {
        k->p2 = malloc(4 * HX * HY); k->w2 = malloc(4 * HX * HY);
        for (int o = 0; o < HX * HY; o++) { float s = 0, w = 0; for (int q = 0; q < 4; q++) { float ww = k->w[q * HX * HY + o]; w += ww; if (ww > 0) s += ww * expf(k->L[q * HX * HY + o]); } float m = w * 0.25f; k->w2[o] = m > 0.2f ? m : 0; k->p2[o] = m > 0.2f ? logf(s / (w + 1e-3f) + 1e-3f) : 0; }
        k->praw = malloc(4 * HX * HY); memcpy(k->praw, k->p2, 4 * HX * HY); highpass(k->p2, k->w2);
    }
    const float *w = weights(W_IMAGINE); if (!imagine || !w || k->h2) return;
    enum { A = NWA, B = NWB, C = NWC }; const int N1 = NR * NT, N2 = N1 / 4, N3 = N1 / 16;
    for (int q = 0; q < 4; q++) for (int x = 0; x < HX; x++) for (int y = 0; y < HY; y++) { int o = (2 * x + (q >> 1)) * GY + 2 * y + (q & 1); fullw[o] = k->w[(q * HX + x) * HY + y]; full[o] = k->L[(q * HX + x) * HY + y] * fullw[o]; }
    static float x0[7 * NR * NT], a[2 * NWA * NR * NT], b[2 * NWB * NR * NT / 4], c[2 * NWC * NR * NT / 16], t[(NWA + NWB + NWC) * NR * NT], base[NR * NT]; memset(base, 0, sizeof base);
    static float pw[NR * NT]; memset(pw, 0, sizeof pw);
    for (int q = 0; q < 4; q++) for (int r = 0; r < NR; r++) for (int j = 0; j < NT; j++) {
        float rr = RR0 + (2 * r + (q >> 1) + 0.5f) * DR / 2, tt = (2 * j + (q & 1) + 0.5f - NT) * DT / 2, gx = rr * cosf(tt), gy = rr * sinf(tt), ww = at10(fullw, gx, gy), v = at10(full, gx, gy) / (ww + 1e-3f); v = v > 4 ? 4 : v < -4 ? -4 : v; x0[(q * NR + r) * NT + j] = v; pw[r * NT + j] += 0.25f * ww; }
    for (int o = 0; o < N1; o++) { for (int q = 0; q < 4; q++) { base[o] += 0.25f * x0[q * N1 + o] * pw[o]; x0[q * N1 + o] *= pw[o] * 0.7f; } x0[4 * N1 + o] = pw[o]; float rr = RR0 + (o / NT + 0.5f) * DR; x0[5 * N1 + o] = k->H / rr - 0.6f; x0[6 * N1 + o] = rr / 6 - 1; }
#define CONV(in, ci, h, wd, out, co, st) do { conv3(in, ci, h, wd, w, w + (size_t)(ci) * (co) * 9, out, co, st); w += (size_t)(ci) * (co) * 9 + (co); relu(out, (size_t)(co) * (((h) + (st) - 1) / (st)) * (((wd) + (st) - 1) / (st))); } while (0)
#define ADD(d, s, n) for (int o_ = 0; o_ < (n); o_++) (d)[o_] += (s)[o_]
    CONV(x0, 7, NR, NT, a, A, 1); CONV(a, A, NR, NT, t, A, 1); ADD(a, t, A * N1);
    CONV(a, A, NR, NT, b, B, 2); CONV(b, B, NR / 2, NT / 2, t, B, 1); ADD(b, t, B * N2);
    CONV(b, B, NR / 2, NT / 2, c, C, 2); CONV(c, C, NR / 4, NT / 4, t, C, 1); ADD(c, t, C * N3); CONV(c, C, NR / 4, NT / 4, t, C, 1); ADD(c, t, C * N3);
    upsample2(c, C, NR / 4, NT / 4, t); memcpy(t + C * N2, b, 4 * B * N2); static float d[NWB * NR * NT / 4], e[NWA * NR * NT]; CONV(t, C + B, NR / 2, NT / 2, d, B, 1);
    upsample2(d, B, NR / 2, NT / 2, t); memcpy(t + B * N1, a, 4 * A * N1); CONV(t, B + A, NR, NT, e, A, 1); CONV(e, A, NR, NT, t, A, 1); ADD(e, t, A * N1);
    static float o2[4 * NR * NT], ge[NR * NT]; conv1(e, A, N1, w, w + 4 * A, o2, 4); k->cf = malloc(4 * N1); k->h2 = malloc(4 * N1); k->m2 = malloc(4 * N1); k->own = malloc(4 * N1);
    for (int o = 0; o < N1; o++) { k->cf[o] = 1 / (1 + expf(-o2[2 * N1 + o])); k->h2[o] = 0.25f * o2[o]; } geometry(k->h2, k->H, ge); for (int o = 0; o < N1; o++) { k->own[o] = o2[N1 + o] - ge[o]; k->m2[o] = base[o] + k->own[o]; }   // what the echo owes to the heights is taken out here and put back for the other viewpoint
    k->p3 = malloc(4 * HX * HY); k->w3 = malloc(4 * HX * HY); for (int x = 0; x < HX; x++) for (int y = 0; y < HY; y++) { int o = x * HY + y; float fr, ft; topol((x + 0.5f) * HC, (y + 0.5f) * HC - 10.4f, &fr, &ft); k->p3[o] = k->praw[o] + pol(o2 + 3 * N1, fr, ft); k->w3[o] = k->w2[o] * pol(k->cf, fr, ft); } highpass(k->p3, k->w2);
}
API float *sw_kf_h2(int i) { return K[i].h2; }
API float *sw_kf_m2(int i) { return K[i].m2; }
API float *sw_kf_cf(int i) { return K[i].cf; }
API float *sw_kf_p2(int i) { return K[i].p2; }

// keyframe a as it should look from a viewpoint at rel (in a's frame), H above the seabed. how: 0 plain, 1 imagined
static void view(const KF *a, P2 rel, float HB, int how, float *E, float *we) { // we comes back as weight; the high-pass sees it before the trust is applied
    float c = cosf(rel.a), s = sinf(rel.a);
    if (!how) { for (int x = 0; x < HX; x++) for (int y = 0; y < HY; y++) { float gx = (x + 0.5f) * HC, gy = (y + 0.5f) * HC - 10.4f, X = rel.x + c * gx - s * gy, Y = rel.y + s * gx + c * gy, w = at20(a->w2, X, Y); int o = x * HY + y; we[o] = w > 0.3f ? 1 : 0; E[o] = w > 0.3f ? at20(a->praw, X, Y) : 0; } highpass(E, we); return; }
    static float hh[NR * NT], D[NR * NT], ge[NR * NT], tc[HX * HY];
#define BACK(px, py) float X = rel.x + c * (px) - s * (py), Y = rel.y + s * (px) + c * (py), fr, ft; topol(X, Y, &fr, &ft); float h0 = pol(a->h2, fr, ft), ra = X * X + Y * Y, rb = (px) * (px) + (py) * (py); if (ra < 2.25f) ra = 2.25f; if (rb < 2.25f) rb = 2.25f; float ha = h0 * a->H / ra, hb = h0 * HB / rb, u = X + (c * (px) - s * (py)) * hb - X * ha, v = Y + (s * (px) + c * (py)) * hb - Y * ha; topol(u, v, &fr, &ft) /* where in a's picture lies what is seen at px, py: raised points appear nearer to whoever looks */
    for (int r = 0; r < NR; r++) { float R = RR0 + (r + 0.5f) * DR; for (int j = 0; j < NT; j++) { float px = R * CTH[j], py = R * STH[j]; int o = r * NT + j; BACK(px, py); hh[o] = pol(a->h2, fr, ft); D[o] = pol(a->own, fr, ft); } }
    geometry(hh, HB, ge); for (int o = 0; o < NR * NT; o++) D[o] += ge[o];
    for (int x = 0; x < HX; x++) for (int y = 0; y < HY; y++) { float gx = (x + 0.5f) * HC, gy = (y + 0.5f) * HC - 10.4f; int o = x * HY + y; BACK(gx, gy); float w = at20(a->w2, u, v), f2, t2; we[o] = w > 0.3f ? 1 : 0; tc[o] = pol(a->cf, fr, ft); topol(gx, gy, &f2, &t2); E[o] = w > 0.3f ? at20(a->praw, u, v) + pol(D, f2, t2) : 0; }
    highpass(E, we); for (int o = 0; o < HX * HY; o++) we[o] *= tc[o];
}
API void sw_view(int a, float x, float y, float an, float HB, int how, float *E, float *we) { init(); sw_kf_prepare(a, how); view(&K[a], (P2){x, y, an}, HB, how, E, we); }

static float A0r[NF * NF], A0i[NF * NF], A1r[NF * NF], A1i[NF * NF], B0r[NF * NF], B0i[NF * NF], B1r[NF * NF], B1i[NF * NF], C0r[NF * NF], C0i[NF * NF], C1r[NF * NF], C1i[NF * NF], C2r[NF * NF], C2i[NF * NF];
static void load3(const float *p, const float *w, float *r0, float *i0, float *r1, float *i1) { // (w + i w p) and (w p^2) in two transforms
    memset(r0, 0, 4 * NF * NF); memset(i0, 0, 4 * NF * NF); memset(r1, 0, 4 * NF * NF); memset(i1, 0, 4 * NF * NF);
    for (int x = 0; x < HX; x++) for (int y = 0; y < HY; y++) { int o = x * HY + y, q = x * NF + y; r0[q] = w[o]; i0[q] = w[o] * p[o]; r1[q] = w[o] * p[o] * p[o]; }
    fft2(r0, i0, 0); fft2(r1, i1, 0);
}
static int bid = -1, bhow = -1;   // which picture is held transformed
void corr_reset(void) { bid = -1; }
// map of masked correlations between drawing (E, we) and keyframe b for all shifts; returns it as (2 SRC + 1)^2, with the overlap in cells
static void corr(const float *E, const float *we, int b, int how, float *q, float *nn) {
    if (bid != b || bhow != how) { load3(how ? K[b].p3 : K[b].p2, how ? K[b].w3 : K[b].w2, B0r, B0i, B1r, B1i); bid = b; bhow = how; }
    load3(E, we, A0r, A0i, A1r, A1i);
#define SPLIT(R, I, i, j, ar, ai, br, bi) float ar = 0.5f * (R[i] + R[j]), ai = 0.5f * (I[i] - I[j]), br = 0.5f * (I[i] + I[j]), bi = 0.5f * (R[j] - R[i])
    for (int u = 0; u < NF; u++) for (int v = 0; v < NF; v++) {
        int i = u * NF + v, j = ((NF - u) & (NF - 1)) * NF + ((NF - v) & (NF - 1));
        SPLIT(A0r, A0i, i, j, wr, wi, er, ei); SPLIT(B0r, B0i, i, j, vr, vi, pr, pi); float sr = A1r[i], si = A1i[i], tr = B1r[i], ti = B1i[i];
        // conj(a) * b for the six pairs, packed two real results to a transform
        float nr_ = wr * vr + wi * vi, ni = wr * vi - wi * vr, xr = er * pr + ei * pi, xi = er * pi - ei * pr, ar = er * vr + ei * vi, ai = er * vi - ei * vr, br = wr * pr + wi * pi, bi = wr * pi - wi * pr, cr = sr * vr + si * vi, ci = sr * vi - si * vr, dr = wr * tr + wi * ti, di = wr * ti - wi * tr;
        C0r[i] = nr_ - xi; C0i[i] = ni + xr; C1r[i] = ar - bi; C1i[i] = ai + br; C2r[i] = cr - di; C2i[i] = ci + dr;
    }
    fft2(C0r, C0i, 1); fft2(C1r, C1i, 1); fft2(C2r, C2i, 1); const float k = 1.f / (NF * NF);
    for (int i = -SRC; i <= SRC; i++) for (int j = -SRC; j <= SRC; j++) { int o = (i & (NF - 1)) * NF + (j & (NF - 1)), t = (i + SRC) * (2 * SRC + 1) + j + SRC; float n = C0r[o] * k; if (n < 80) { q[t] = 0; nn[t] = n; continue; } float a = C1r[o] * k, b2 = C1i[o] * k, num = C0i[o] * k - a * b2 / n, va = C2r[o] * k - a * a / n, vb = C2i[o] * k - b2 * b2 / n; if (va < 1e-4f) va = 1e-4f; if (vb < 1e-4f) vb = 1e-4f; q[t] = num / sqrtf(va * vb) * sqrtf(n / (n + 600)); nn[t] = n; /* agreement over little ground counts for less */ }
}
API void sw_corr(int a, int b, float x, float y, float an, int how, float *q, float *nn) { init(); sw_kf_prepare(a, how); sw_kf_prepare(b, how); static float E[HX * HY], we[HX * HY]; view(&K[a], (P2){x, y, an}, K[b].H, how, E, we); corr(E, we, b, how, q, nn); }
// a keyframe from outside (a recorded mission): log picture and weights as 4 x 56 x 104, and x y a (odometry), x y a (reference), H, path, t
API int sw_kf_add(const float *L, const float *w, const float *v) {
    if (nk >= MAXK) return -1; KF *k = &K[nk]; memset(k, 0, sizeof *k); k->L = malloc(16 * HX * HY); k->w = malloc(16 * HX * HY); memcpy(k->L, L, 16 * HX * HY); memcpy(k->w, w, 16 * HX * HY);
    k->odo = (P2){v[0], v[1], v[2]}; k->tru = (P2){v[3], v[4], v[5]}; k->H = v[6]; k->path = v[7]; k->t = v[8]; return nk++;
}
