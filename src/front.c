// From pings to motion: altitude from the first seabed return, each ping laid on the seabed, matched to the last metres of map.
#include "slam.h"
KF K[MAXK]; int nk;
#define OC 0.05f          // odometry map cell
#define ON 512            // it wraps around: 25.6 m
#define SR 9              // search radius in cells (45 cm)
static float *OM, *OW, *OP; // map value, weight, path length when last written
static float *J, *PX, *PW, *KA, *KW;
#define FB 40
#define FR 40
static float FF[FB * FR], FN[FB * FR];   // slow average over bearing and range/altitude: what the sonar itself adds to every picture
static P2 pose, vel, kref; static float path, Hs, kpath, lastq; static int npk, np_, started; static float a0, n0, g0; // level of the water, of the receiver and of the seabed in this recording, learned as it goes
static P2 kfirst, opose, kodo; static float dsx, dsa; static uint32_t dseed; // extra drift, to match what a real mission shows
static float gs1(void) { dseed++; float u = sw_u01(dseed, 5, 43) + 1e-7f, v = sw_u01(dseed, 6, 43); return sqrtf(-2 * logf(u)) * cosf(6.2831853f * v); }
// along: metres per root metre travelled; turn: degrees per root metre
API void sw_drift(float along, float turn_deg, uint32_t seed) { dsx = along; dsa = turn_deg * D2R; dseed = seed * 6007u; }
static float OD[8]; // last step: dx, dy, dyaw, score, altitude, edge range, used
API float *sw_odo(void) { return OD; }
API float *sw_pose(void) { static float o[4]; o[0] = opose.x; o[1] = opose.y; o[2] = opose.a; o[3] = path; return o; }
API int sw_nk(void) { return nk; }
API float *sw_kf(int i) { static float o[12]; KF *k = &K[i]; float v[12] = {k->odo.x, k->odo.y, k->odo.a, k->tru.x, k->tru.y, k->tru.a, k->H, k->path, k->t, (float)k->ping, k->pitch, k->roll}; memcpy(o, v, sizeof v); return o; }
API float *sw_kf_L(int i) { return K[i].L; }
API float *sw_kf_w(int i) { return K[i].w; }

API void sw_slam_reset(float x, float y, float a) {
    void corr_reset(void); corr_reset();
    for (int i = 0; i < nk; i++) { free(K[i].L); free(K[i].w); free(K[i].h2); free(K[i].m2); free(K[i].w2); free(K[i].p2); free(K[i].praw); free(K[i].own); free(K[i].p3); free(K[i].w3); free(K[i].cf); memset(&K[i], 0, sizeof(KF)); }
    nk = 0; path = kpath = 0; npk = np_ = 0; started = 0; Hs = 0; a0 = n0 = g0 = 0; lastq = 0; pose = opose = (P2){x, y, a}; vel = (P2){0, 0, 0};
    if (!OM) { OM = malloc(4 * ON * ON); OW = malloc(4 * ON * ON); OP = malloc(4 * ON * ON); PX = malloc(4 * ON * ON); PW = malloc(4 * ON * ON); KA = malloc(4 * GX * GY); KW = malloc(4 * GX * GY); }
    memset(OW, 0, 4 * ON * ON); memset(OM, 0, 4 * ON * ON); for (int i = 0; i < ON * ON; i++) OP[i] = -1e9f;
    memset(KA, 0, 4 * GX * GY); memset(KW, 0, 4 * GX * GY); memset(FF, 0, sizeof FF); memset(FN, 0, sizeof FN);
    free(J); J = malloc((size_t)4 * S.nb * S.nr);
}
// smooth over about 1.5 deg and 6 cm
static void smooth(const float *I) {
    int nb = S.nb, nr = S.nr, hb = (int)(0.75f * D2R / S.db + 0.5f), hr = (int)(0.03f / S.dr + 0.5f); if (hb < 1) hb = 1; if (hr < 1) hr = 1;
    static float acc[4096], tmp[4096]; memset(acc, 0, 4 * nr); int lo = 0, hi = -1;
    for (int b = 0; b < nb; b++) {
        while (hi < b + hb && hi < nb - 1) { hi++; const float *s = I + (size_t)hi * nr; for (int r = 0; r < nr; r++) acc[r] += s[r]; }
        while (lo < b - hb) { const float *s = I + (size_t)lo * nr; for (int r = 0; r < nr; r++) acc[r] -= s[r]; lo++; }
        float k = 1.f / ((hi - lo + 1) * (2 * hr + 1)), run = 0; float *d = J + (size_t)b * nr;
        for (int r = 0; r < nr; r++) tmp[r] = acc[r] > 0 ? acc[r] : 0;
        for (int r = 0; r < hr; r++) run += tmp[r];
        for (int r = 0; r < nr; r++) { if (r + hr < nr) run += tmp[r + hr]; if (r - hr - 1 >= 0) run -= tmp[r - hr - 1]; d[r] = (run > 0 ? run : 0) * k; }
    }
}
// echo expected from a flat, even seabed at depression whose sine is sd, seen at elevation sine sp inside the beam
static inline float flat(float sp, float sd) { float e = sw_elv0(sp), c2 = 1 - sd * sd; return e * e * sd * sd / sqrtf(c2 > 0.01f ? c2 : 0.01f); }
// the quiet water before the first return, v at ranges r: what grows with range is the haze (a), what grows with its cube the receiver (b)
static void quiet(const float *v, const float *r, int n, float *a, float *b) {
    float m = 0, c = 0, x1 = 0, y1 = 0, xx = 0, xy = 0; for (int i = 0; i < n; i++) m += v[i] / (r[i] * n);
    for (int i = 0; i < n; i++) { float y = v[i] / r[i], x = r[i] * r[i]; if (y > 3 * m) continue; c++; x1 += x; y1 += y; xx += x * x; xy += x * y; }
    float q = (xy - x1 * y1 / c) / (xx - x1 * x1 / c + 1e-9f); *b = q < 0 ? 0 : q; *a = (y1 - *b * x1) / c; if (*a < 0) { *a = 0; *b = xy / xx; }
}
// altitude: the average echo of 13 groups of beams against range is compared with the same curve of a flat seabed; the
// altitude whose curve fits best (worst quarter of the points left out) is kept. Most of the information is in the first return.
#define NRH 120
#define RH0 1.03f
#define RHK 0.0130f
static float altitude(float pitch, float roll, float *edge) {
    int nb = S.nb, nr = S.nr; float M[9]; sw_rot(0, pitch, roll, S.tilt, M); static float P[13][256], T[13][NRH + 1]; int hw = (int)(3 * D2R / S.db + 0.5f), nj = (int)((S.r1 - S.r0) / 0.05f), use[13], ng = 0; if (nj > 256) nj = 256;
    for (int g = 0; g < 13; g++) {
        float be = (g - 6) * 6 * D2R; if (fabsf(be) > 0.43f * S.fov) continue;
        int bc = (int)(nb / 2 + be / S.db), u = ng; use[ng++] = g; static float s[256]; static int c[256]; memset(s, 0, sizeof s); memset(c, 0, sizeof c);
        for (int b = bc - hw; b <= bc + hw; b++) if (b >= 0 && b < nb) { const float *q = J + (size_t)b * nr; for (int r = 0; r < nr; r++) { int j = (int)((r + 0.5f) * S.dr / 0.05f); if (j < nj) { s[j] += q[r]; c[j]++; } } }
        for (int j = 0; j < nj; j++) P[u][j] = c[j] ? s[j] / c[j] : 0;
        float A = M[6] * cosf(be) + M[7] * sinf(be), B = M[8], R = hypotf(A, B), ph = atan2f(A, B);
        for (int i = 0; i < NRH; i++) { float sd = expf(-RHK * i) / RH0, t = -sd / R; T[u][i] = fabsf(t) < 1 ? flat(sinf(asinf(t) - ph), sd) : 0; } T[u][NRH] = 0;
    }
    if (ng < 3) return 0;
    float gbest = 0, lo = Hs > 0 ? Hs * 0.92f : S.r0 * 0.8f, hi = Hs > 0 ? Hs * 1.08f : S.r1 / 1.7f, bestc = 1e9f, bestH = 0, prevc = 1e9f, nextc = 1e9f, lastc = 1e9f; int nh = Hs > 0 ? 18 : 90, wait = 0; float kH = powf(hi / lo, 1.f / nh);
    static float LP[13][256], lr[256], rj[256]; for (int j = 0; j < nj; j++) { float r = S.r0 + (j + 0.5f) * 0.05f; lr[j] = logf(r / RH0) / RHK + 0.5f; rj[j] = r; } for (int u = 0; u < ng; u++) for (int j = 0; j < nj; j++) LP[u][j] = logf(P[u][j] + 1e-9f);
    int j0 = Hs > 0 ? (int)((0.90f * Hs - S.r0) / 0.05f) : 0, j1 = Hs > 0 ? (int)((2.6f * Hs - S.r0) / 0.05f) : nj; if (j0 < 0) j0 = 0; if (j1 > nj) j1 = nj;   // the same stretch of water for every candidate
    for (int k = 0; k <= nh; k++) {
        float H = lo * powf(kH, k), cost = 0, sg = 0, lH = logf(H) / RHK; int cn = 0, sn = 0, ii[256], ja = (int)((1.6f * H - S.r0) / 0.05f), jb = (int)((2.6f * H - S.r0) / 0.05f), jn = (int)((0.95f * H - S.r0) / 0.05f); if (jb > j1) jb = j1; if (ja < j0) ja = j0;
        for (int j = 0; j < nj; j++) { float q = lr[j] - lH; ii[j] = q < 0.5f ? NRH : q >= NRH ? NRH - 1 : (int)q; }
        for (int u = 0; u < ng; u++) {
            float ha = a0, nz = n0, sm = 0, sp = 0, d[256], m = 0; if (jn > 9) quiet(P[u] + jn / 2, rj + jn / 2, jn - jn / 2, &ha, &nz);
            for (int j = ja; j < jb; j++) { sm += T[u][ii[j]]; sp += P[u][j]; }
            if (sm <= 0 || sp <= 0 || j1 - j0 < 12) continue;
            float sc = sp / sm; sg += sc; sn++; int n = j1 - j0;
            for (int j = j0; j < j1; j++) { d[j - j0] = LP[u][j] - logf(sc * T[u][ii[j]] + rj[j] * (ha + nz * rj[j] * rj[j]) + 1e-9f); m += d[j - j0]; }
            m /= n; float v = 0, m2 = 0, c2 = 0; for (int i = 0; i < n; i++) v += (d[i] - m) * (d[i] - m); v = 2.25f * v / n + 1e-9f;
            for (int i = 0; i < n; i++) { float w = (d[i] - m) * (d[i] - m) < v; m2 += w * d[i]; c2 += w; } m = m2 / (c2 + 1e-6f);   // bright objects and holes count at most 1.0 (natural log units)
            for (int i = 0; i < n; i++) { float e = fabsf(d[i] - m); cost += e < 1 ? e * e : 2 * e - 1; } cn += n;
        }
        if (cn < 30) continue;
        cost /= cn; if (wait) { nextc = cost; wait = 0; } if (cost < bestc) { gbest = sg / sn; bestc = cost; bestH = H; prevc = lastc; wait = 1; nextc = 1e9f; } lastc = cost;
    }
    if (bestH <= 0) return 0;
    if (prevc < 1e8f && nextc < 1e8f) { float q = prevc + nextc - 2 * bestc; if (q > 1e-9f) bestH *= powf(kH, 0.5f * (prevc - nextc) / q); }
    (void)use; g0 = g0 > 0 ? 0.95f * g0 + 0.05f * gbest : gbest; *edge = bestH / sinf(S.tilt + S.vh) ; return bestH;
}
// value and weight of the ping at a seabed point (gx ahead, gy left of the boat's heading), flat seabed H below
typedef struct { float M[9], H, ib, b0, ir, ka, kn, g, smax, fr1; int nb, nr; } Proj;
static inline int sample(const Proj *P, float gx, float gy, float *val, float *wt, float *cellf) {
    const float *M = P->M; float qx = M[0] * gx + M[3] * gy - M[6] * P->H; if (qx <= 0.05f) return 0;
    float qy = M[1] * gx + M[4] * gy - M[7] * P->H, qz = M[2] * gx + M[5] * gy - M[8] * P->H, r2 = gx * gx + gy * gy + P->H * P->H, r = sqrtf(r2);
    float fr = (r - S.r0) * P->ir - 0.5f; if (fr < 3 || fr > P->fr1) return 0;
    float t = qy / qx, at = fabsf(t) <= 1 ? t / (1 + 0.28086f * t * t) : (t > 0 ? 1.5707963f : -1.5707963f) - t / (t * t + 0.28086f), fb = (at + P->b0) * P->ib; if (fb < 2 || fb > P->nb - 4) return 0;
    int b = (int)fb, k = (int)fr; float u = fb - b, v = fr - k; const float *a = J + (size_t)b * P->nr + k, *c = a + P->nr;
    float I = (a[0] * (1 - v) + a[1] * v) * (1 - u) + (c[0] * (1 - v) + c[1] * v) * u;
    float sp = qz / r; if (fabsf(sp) > P->smax) return 0;          // main lobe of the vertical beam only
    float e = P->g * flat(sp, P->H / r), N = r * (P->ka + P->kn * r * r), w = e / (e + 3 * N); if (w < 0.3f) return 0;
    *val = I / e + 0.03f; *wt = w; cellf[0] = fb * (FB - 1.01f) / P->nb; float jc = (r / P->H - 1) * 13; cellf[1] = jc > FR - 1.01f ? FR - 1.01f : jc; return 1;
}
static inline float ffget(const float *q) { int i = (int)q[0], j = (int)q[1]; float u = q[0] - i, v = q[1] - j; const float *a = FF + i * FR + j; return (a[0] * (1 - v) + a[1] * v) * (1 - u) + (a[FR] * (1 - v) + a[FR + 1] * v) * u; }
static void kf_close(P2 tru, float t, float pitch, float roll) {
    if (npk < 1 || nk >= MAXK) return;
    KF *k = &K[nk]; k->odo = kodo; k->tru = tru; k->H = Hs; k->path = kpath; k->t = t; k->pitch = pitch; k->roll = roll; k->L = calloc(4 * HX * HY, 4); k->w = calloc(4 * HX * HY, 4);
    for (int x = 0; x < GX; x++) for (int y = 0; y < GY; y++) { int i = x * GY + y, o = ((x & 1) * 2 + (y & 1)) * HX * HY + (x >> 1) * HY + (y >> 1); if (KW[i] > 0.3f) { k->L[o] = logf(KA[i] / KW[i] + 1e-3f); k->w[o] = fminf(1, KW[i] / npk); } }
    nk++;
}
static P2 ktru; static float kt, kpi, kro; static int kping;
#define KSTEP 1.6f

// one ping: energies I (beams x bins), heading change since the last ping, measured pitch and roll; truth is only stored for scoring
API int sw_slam_ping(const float *I, float dt, float dyaw, float pitch, float roll, float tx, float ty, float ta, float t) {
    smooth(I); float edge = 0, h = altitude(pitch, roll, &edge); np_++;
    if (h > 0.3f) { if (Hs <= 0) Hs = h; float g = np_ < 12 ? 0.3f : 0.10f; if (fabsf(h - Hs) < 0.35f * Hs) Hs += g * (h - Hs); }
    if (Hs <= 0) return 0;
    Proj P; sw_rot(0, pitch, roll, S.tilt, P.M); P.H = Hs; P.ib = 1 / S.db; P.b0 = 0.5f * S.fov; P.ir = 1 / S.dr; P.nb = S.nb; P.nr = S.nr; P.g = g0; P.smax = 0.80f * sinf(S.vh) / 0.4429f; P.fr1 = S.nr - 3 - 0.05f / S.dr;
    { // quiet water before the first return gives the noise level
        static float v[4096], rr[4096]; int n = 0, r1 = (int)((0.93f * Hs - S.r0) * P.ir); for (int r = (int)fmaxf(2, r1 / 2); r < r1 && r < S.nr; r += 3) { v[n] = 0; for (int b = 0; b < S.nb; b += 7) v[n] += J[(size_t)b * S.nr + r] * 7 / S.nb; rr[n++] = S.r0 + (r + 0.5f) * S.dr; }
        if (n > 7) { float a, b, g = a0 + n0 > 0 ? 0.1f : 1; quiet(v, rr, n, &a, &b); a0 += g * (a - a0); n0 += g * (b - n0); } P.ka = a0; P.kn = n0;
    }
    P2 pred = started ? comp(pose, (P2){vel.x * dt, vel.y * dt, dyaw}) : pose;
    // lay the ping on the 5 cm map around the predicted pose
    float c = cosf(pred.a), s = sinf(pred.a), rg = fminf(sqrtf(fmaxf(S.r1 * S.r1 - Hs * Hs, 1)), (ON / 2 - SR - 2) * OC) /* 12 m: farther out the ping is seen but not used */; int ox = (int)floorf((pred.x - rg) / OC), oy = (int)floorf((pred.y - rg) / OC), n = (int)(2 * rg / OC) + 2; if (n > ON - 2 * SR - 2) n = ON - 2 * SR - 2;
    int x0 = n, x1 = -1, y0 = n, y1 = -1; static float ffs[FB * FR], ffn[FB * FR]; memset(ffs, 0, sizeof ffs); memset(ffn, 0, sizeof ffn);
    for (int y = 0; y < n; y++) { float *px = PX + (size_t)y * ON, *pw = PW + (size_t)y * ON; float wy = (oy + y + 0.5f) * OC - pred.y;
        for (int x = 0; x < n; x++) { float wx = (ox + x + 0.5f) * OC - pred.x, v, w, f[2]; pw[x] = 0; px[x] = 0; if (!sample(&P, c * wx + s * wy, -s * wx + c * wy, &v, &w, f)) continue;
            v = logf(v); int fi = (int)(f[0] + 0.5f) * FR + (int)(f[1] + 0.5f); ffs[fi] += v; ffn[fi] += 1; v -= ffget(f); v = v > 2.2f ? 2.2f : v < -2.2f ? -2.2f : v; px[x] = v; pw[x] = w; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } }
    for (int f = 0; f < FB * FR; f++) if (ffn[f] > 2) { float m = ffs[f] / ffn[f], g = FN[f] < 60 ? 1 / (1 + FN[f]) : 1 / 60.f; FF[f] += g * (m - FF[f]); FN[f] += 1; }
    float bdx = 0, bdy = 0, best = -1;
    if (started && x1 > x0) {
        static float sc[(2 * SR + 1) * (2 * SR + 1)]; int st = 2, D = 2 * SR + 1, sr = np_ < 25 || lastq < 0 ? SR : 4; if (sr == SR) st = 4; for (int q = 0; q < D * D; q++) sc[q] = -1;
        static float mrow[ON * 2], wrow[ON * 2];
        static float *cm, *cw; if (!cm) { cm = malloc(4 * ON * ON); cw = malloc(4 * ON * ON); }
        for (int y = y0 - SR; y <= y1 + SR; y++) { size_t q = (size_t)((oy + y) & (ON - 1)) * ON; float *a = cm + (size_t)(y - y0 + SR) * ON, *b = cw + (size_t)(y - y0 + SR) * ON; for (int x = x0 - SR; x <= x1 + SR; x++) { size_t o = q + ((ox + x) & (ON - 1)); int ok = path - OP[o] < 7 && OW[o] > 0; a[x - x0 + SR] = ok ? OM[o] / OW[o] : 0; b[x - x0 + SR] = ok ? fminf(1, OW[o]) : 0; } }
        (void)mrow; (void)wrow;
        for (int j = -sr; j <= sr; j++) for (int i = -sr; i <= sr; i++) {
            float a = 0, bb = 0, cc = 0, ww = 0;
            for (int y = y0; y <= y1; y += st) { const float *px = PX + (size_t)y * ON + x0, *pw = PW + (size_t)y * ON + x0, *m = cm + (size_t)(y - y0 + SR + j) * ON + SR + i, *w = cw + (size_t)(y - y0 + SR + j) * ON + SR + i; int L = x1 - x0 + 1;
                for (int x = 0; x < L; x++) { float k = pw[x] * w[x], u = k * px[x], v = k * m[x]; a += u * m[x]; bb += u * px[x]; cc += v * m[x]; ww += k; } }
            float v = ww > 400 ? a / sqrtf(bb * cc + 1e-9f) : -1; sc[(j + SR) * D + i + SR] = v; if (v > best) { best = v; bdx = i; bdy = j; }
        }
        int i = (int)bdx + SR, j = (int)bdy + SR; if (best > -1 && abs(i - SR) < sr && abs(j - SR) < sr) { float c0 = sc[j * D + i], l = sc[j * D + i - 1], r = sc[j * D + i + 1], u = sc[(j - 1) * D + i], d = sc[(j + 1) * D + i], qx = l + r - 2 * c0, qy = u + d - 2 * c0; if (qx < -1e-6f) bdx += 0.5f * (l - r) / qx; if (qy < -1e-6f) bdy += 0.5f * (u - d) / qy; }
        bdx *= OC; bdy *= OC;
        if (best < 0.10f || (np_ > 20 && hypotf(bdx, bdy) > 0.30f)) { bdx = bdy = 0; best = -best - 1e-3f; }
        lastq = best;
    }
    P2 old = pose; pose = pred; pose.x += bdx; pose.y += bdy;
    if (started && dt > 0) { P2 d = between(old, pose); float g = np_ < 15 ? 0.6f : 0.35f; if (best > 0 || np_ < 3) { vel.x += g * (d.x / dt - vel.x); vel.y += g * (d.y / dt - vel.y); } path += hypotf(d.x, d.y); OD[0] = d.x; OD[1] = d.y; OD[2] = d.a; }
    OD[3] = best; OD[4] = Hs; OD[5] = edge; started = 1;
    // write the ping into the odometry map, shifted by the correction
    int ix = (int)floorf(bdx / OC), iy = (int)floorf(bdy / OC); float fx = bdx / OC - ix, fy = bdy / OC - iy;
    for (int y = y0; y <= y1; y++) { const float *px = PX + (size_t)y * ON, *pw = PW + (size_t)y * ON;
        for (int x = x0; x <= x1; x++) { float w = pw[x]; if (w <= 0) continue; for (int q = 0; q < 4; q++) { float k = ((q & 1) ? fx : 1 - fx) * ((q >> 1) ? fy : 1 - fy) * w; if (k < 0.02f) continue; size_t o = (size_t)((oy + y + iy + (q >> 1)) & (ON - 1)) * ON + ((ox + x + ix + (q & 1)) & (ON - 1)); if (path - OP[o] > 7) { OM[o] = OW[o] = 0; } float dec = 0.90f; OM[o] = OM[o] * (OP[o] < path || k > 0.5f ? dec : 1) + k * px[x]; OW[o] = OW[o] * (OP[o] < path || k > 0.5f ? dec : 1) + k; OP[o] = path; } } }
    // keyframes: average the pings around one viewpoint
    if (npk + nk > 0 && (dsx > 0 || dsa > 0)) { // the local map stays sharp; only the reported track drifts
        P2 d = between(old, pose); float l = sqrtf(hypotf(d.x, d.y)); d.x += dsx * l * gs1(); d.y += 0.35f * dsx * l * gs1(); d.a += dsa * l * gs1(); opose = comp(opose, d);
    } else opose = started ? comp(opose, between(old, pose)) : pose;
    int made = 0; P2 dk = between(kref, pose);
    if (npk == 0 || path - kpath > KSTEP * 0.5f || fabsf(dk.a) > 14 * D2R) {
        if (npk) { int had = nk; kf_close(ktru, kt, kpi, kro); if (nk > had) { K[had].ping = kping; made = 1; } }
        memset(KA, 0, 4 * GX * GY); memset(KW, 0, 4 * GX * GY); npk = 0;
        // the new viewpoint lies half a step ahead on the predicted track
        float ah = KSTEP * 0.5f, sp = hypotf(vel.x, vel.y); kref = sp > 0.05f ? comp(pose, (P2){vel.x / sp * ah, vel.y / sp * ah, 0}) : pose; kpath = path + (sp > 0.05f ? ah : 0); ktru.x = 1e9f; kfirst = pose;
    }
    if (ktru.x > 1e8f || path <= kpath + 1e-4f) { // truth at the viewpoint, for scoring only
        P2 T = {tx, ty, ta}; ktru = comp(T, between(pose, kref)); kodo = comp(opose, between(pose, kref)); kt = t; kpi = pitch; kro = roll; kping = np_ - 1;
    }
    P2 rel = between(pose, kref); float cr = cosf(rel.a), srr = sinf(rel.a);
    for (int x = 0; x < GX; x++) { float gx = (x + 0.5f) * GC; for (int y = 0; y < GY; y++) { float gy = (y + 0.5f) * GC - GY * GC / 2, v, w, f[2]; if (!sample(&P, rel.x + cr * gx - srr * gy, rel.y + srr * gx + cr * gy, &v, &w, f)) continue; v *= expf(-ffget(f)); if (v > 12) v = 12; KA[x * GY + y] += w * v; KW[x * GY + y] += w; } }
    npk++;
    return made;
}
API void sw_slam_flush(void) { if (npk) { kf_close(ktru, kt, kpi, kro); if (nk) K[nk - 1].ping = kping; npk = 0; } }
API float *sw_dbg(int k) { return k == 0 ? PX : k == 1 ? PW : k == 2 ? J : FF; }
