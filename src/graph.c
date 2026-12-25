// Putting it together: one pose graph per closure rule, all fed by the same odometry, so that only the rule differs.
#include "slam.h"
#define MAXC (2 * MAXK + 100)
#define SX 0.25f                  // what the graph believes about its odometry: metres and degrees per root metre
#define SY 0.12f
#define SA (0.35f * D2R)
typedef struct { int i, j; P2 z; float sxy, sa, w, q1, q2, n, p, ang; int ok; } Clo;
typedef struct { P2 x[MAXK]; int n, nc, last, dirty; Clo c[MAXC]; } Graph;
static Graph *G; 
static float GATE[NM][6]; static int tried[NM], acc_[NM];
enum { R_NONE, R_SAME, R_ANY, R_IMAGINE };

API void sw_graph_reset(void) { if (!G) G = calloc(NM, sizeof(Graph)); for (int m = 0; m < NM; m++) { G[m].n = G[m].nc = 0; G[m].last = -99; G[m].dirty = 0; tried[m] = acc_[m] = 0; } }
API void sw_gate(int m, const float *w) { memcpy(GATE[m], w, 24); }
API float *sw_graph_x(int m) { return &G[m].x[0].x; }
API int sw_graph_n(int m) { return G[m].n; }
API int sw_graph_nc(int m) { return G[m].nc; }
API int sw_graph_tried(int m) { return tried[m]; }
API float *sw_graph_c(int m, int k) { static float o[14]; Clo *c = &G[m].c[k]; float v[14] = {(float)c->i, (float)c->j, c->z.x, c->z.y, c->z.a, c->q1, c->q2, c->n, c->p, c->w, c->ang, c->sxy, c->ok, 0}; memcpy(o, v, sizeof v); return o; }

// ---- least squares on the track. Chain part solved exactly, closures by conjugate gradients around it
static double Dd[MAXK][9], Oo[MAXK][9], Ld[MAXK][9], Lo[MAXK][9], rhs[MAXK][3], xs[MAXK][3], rr[MAXK][3], zz[MAXK][3], pp[MAXK][3], Ap[MAXK][3];
typedef struct { double Ai[9], Aj[9], e[3], w[3]; int i, j; } Lin; static Lin LN[MAXK + MAXC]; static int nl;
static void lin(P2 a, P2 b, int i, int j, P2 z, double sx, double sy, double sa, double rob) {
    Lin *l = &LN[nl++]; double c = cos(a.a), s = sin(a.a), dx = b.x - a.x, dy = b.y - a.y; l->i = i; l->j = j;
    l->e[0] = c * dx + s * dy - z.x; l->e[1] = -s * dx + c * dy - z.y; l->e[2] = wrapa(b.a - a.a - z.a);
    double A[9] = {-c, -s, -s * dx + c * dy, s, -c, -c * dx - s * dy, 0, 0, -1}, B[9] = {c, s, 0, -s, c, 0, 0, 0, 1}; memcpy(l->Ai, A, 72); memcpy(l->Aj, B, 72);
    l->w[0] = rob / (sx * sx); l->w[1] = rob / (sy * sy); l->w[2] = rob / (sa * sa);
}
static void mulAdd(const Lin *l, const double p[][3], double out[][3]) { double t[3]; for (int r = 0; r < 3; r++) { t[r] = 0; for (int c = 0; c < 3; c++) t[r] += l->Ai[3 * r + c] * p[l->i][c] + l->Aj[3 * r + c] * p[l->j][c]; t[r] *= l->w[r]; } for (int c = 0; c < 3; c++) for (int r = 0; r < 3; r++) { out[l->i][c] += l->Ai[3 * r + c] * t[r]; out[l->j][c] += l->Aj[3 * r + c] * t[r]; } }
static void chol3(double *a) { a[0] = sqrt(a[0]); a[3] /= a[0]; a[6] /= a[0]; a[4] = sqrt(a[4] - a[3] * a[3]); a[7] = (a[7] - a[6] * a[3]) / a[4]; a[8] = sqrt(a[8] - a[6] * a[6] - a[7] * a[7]); }
static void prec(int n, const double r[][3], double z[][3]) { // block tridiagonal solve
    for (int k = 0; k < n; k++) { double t[3]; for (int c = 0; c < 3; c++) { t[c] = r[k][c]; if (k) for (int q = 0; q < 3; q++) t[c] -= Lo[k][3 * c + q] * z[k - 1][q]; } double *L = Ld[k]; z[k][0] = t[0] / L[0]; z[k][1] = (t[1] - L[3] * z[k][0]) / L[4]; z[k][2] = (t[2] - L[6] * z[k][0] - L[7] * z[k][1]) / L[8]; }
    for (int k = n - 1; k >= 0; k--) { double t[3]; for (int c = 0; c < 3; c++) { t[c] = z[k][c]; if (k + 1 < n) for (int q = 0; q < 3; q++) t[c] -= Lo[k + 1][3 * q + c] * z[k + 1][q]; } double *L = Ld[k]; z[k][2] = t[2] / L[8]; z[k][1] = (t[1] - L[7] * z[k][2]) / L[4]; z[k][0] = (t[0] - L[3] * z[k][1] - L[6] * z[k][2]) / L[0]; }
}
static float closure_err(const Graph *g, const Clo *c) { P2 r = between(g->x[c->i], g->x[c->j]); float cz = cosf(0), ex = (r.x - c->z.x) / c->sxy, ey = (r.y - c->z.y) / c->sxy, ea = wrapa(r.a - c->z.a) / c->sa; (void)cz; return ex * ex + ey * ey + ea * ea; }
static void optimise(int m, int its, float c0, float c1) { // robust scale goes from c0 to c1
    Graph *g = &G[m]; int n = g->n; if (n < 3 || !g->nc) return;
    for (int it = 0; it < its; it++) {
        float cs = its > 1 ? c0 * powf(c1 / c0, (float)it / (its - 1)) : c1; nl = 0;
        for (int k = 1; k < n; k++) { P2 z = between(K[k - 1].odo, K[k].odo); float l = fmaxf(K[k].path - K[k - 1].path, 0.2f), q = sqrtf(l); lin(g->x[k - 1], g->x[k], k - 1, k, z, SX * q, SY * q + 0.03, SA * q, 1); }
        for (int k = 0; k < g->nc; k++) { Clo *c = &g->c[k]; float r = closure_err(g, c), w = 1 / (1 + r / (cs * cs)); c->w = w * w; lin(g->x[c->i], g->x[c->j], c->i, c->j, c->z, c->sxy, c->sxy, c->sa, c->w); }
        memset(Dd, 0, sizeof(double) * 9 * n); memset(Oo, 0, sizeof(double) * 9 * n); memset(rhs, 0, sizeof(double) * 3 * n);
        for (int k = 0; k < nl; k++) { Lin *l = &LN[k]; for (int a = 0; a < 3; a++) for (int r = 0; r < 3; r++) { rhs[l->i][a] -= l->Ai[3 * r + a] * l->w[r] * l->e[r]; rhs[l->j][a] -= l->Aj[3 * r + a] * l->w[r] * l->e[r]; for (int b = 0; b < 3; b++) { Dd[l->i][3 * a + b] += l->Ai[3 * r + a] * l->w[r] * l->Ai[3 * r + b]; Dd[l->j][3 * a + b] += l->Aj[3 * r + a] * l->w[r] * l->Aj[3 * r + b]; if (k < n - 1) Oo[l->j][3 * a + b] += l->Aj[3 * r + a] * l->w[r] * l->Ai[3 * r + b]; } } }
        for (int a = 0; a < 3; a++) Dd[0][4 * a] += 1e6;
        for (int k = 0; k < n; k++) { memcpy(Ld[k], Dd[k], 72); if (k) { double *P = Ld[k - 1], *O = Lo[k]; memcpy(O, Oo[k], 72); for (int a = 0; a < 3; a++) { double *o = O + 3 * a; o[0] /= P[0]; o[1] = (o[1] - o[0] * P[3]) / P[4]; o[2] = (o[2] - o[0] * P[6] - o[1] * P[7]) / P[8]; } for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) for (int q = 0; q < 3; q++) Ld[k][3 * a + b] -= O[3 * a + q] * O[3 * b + q]; } chol3(Ld[k]); }
        memset(xs, 0, sizeof(double) * 3 * n); memcpy(rr, rhs, sizeof(double) * 3 * n); prec(n, rr, zz); memcpy(pp, zz, sizeof(double) * 3 * n); double rz = 0, rz0; for (int k = 0; k < n; k++) for (int c = 0; c < 3; c++) rz += rr[k][c] * zz[k][c]; rz0 = rz;
        for (int q = 0; q < 250 && rz > 1e-10 * rz0 && rz > 1e-14; q++) {
            memset(Ap, 0, sizeof(double) * 3 * n); for (int k = 0; k < nl; k++) mulAdd(&LN[k], pp, Ap); for (int c = 0; c < 3; c++) Ap[0][c] += 1e6 * pp[0][c];
            double pa = 0; for (int k = 0; k < n; k++) for (int c = 0; c < 3; c++) pa += pp[k][c] * Ap[k][c]; double al = rz / pa, nz = 0; for (int k = 0; k < n; k++) for (int c = 0; c < 3; c++) { xs[k][c] += al * pp[k][c]; rr[k][c] -= al * Ap[k][c]; }
            prec(n, rr, zz); for (int k = 0; k < n; k++) for (int c = 0; c < 3; c++) nz += rr[k][c] * zz[k][c]; double be = nz / rz; rz = nz; for (int k = 0; k < n; k++) for (int c = 0; c < 3; c++) pp[k][c] = zz[k][c] + be * pp[k][c];
        }
        double step = 0; for (int k = 0; k < n; k++) { g->x[k].x += xs[k][0]; g->x[k].y += xs[k][1]; g->x[k].a = wrapa(g->x[k].a + xs[k][2]); step = fmax(step, fabs(xs[k][0]) + fabs(xs[k][1])); }
        if (step < 1e-3 && (its == 1 || c0 == c1)) break;
    }
}

// ---- looking for places seen before
static float eff[MAXK]; // metres of track between keyframe k and every other one, taking shortcuts through accepted closures
static void reach(const Graph *g, int k) {
    static uint8_t done[MAXK]; int n = g->n; for (int i = 0; i < n; i++) { eff[i] = 1e9f; done[i] = 0; } eff[k] = 0;
    for (int it = 0; it < n; it++) { int b = -1; for (int i = 0; i < n; i++) if (!done[i] && (b < 0 || eff[i] < eff[b])) b = i; if (b < 0 || eff[b] > 1e8f) break; done[b] = 1; float e = eff[b];
        if (b > 0) { float l = e + K[b].path - K[b - 1].path; if (l < eff[b - 1]) eff[b - 1] = l; } if (b + 1 < n) { float l = e + K[b + 1].path - K[b].path; if (l < eff[b + 1]) eff[b + 1] = l; }
        for (int c = 0; c < g->nc; c++) if (g->c[c].w > 0.3f) { int o = g->c[c].i == b ? g->c[c].j : g->c[c].j == b ? g->c[c].i : -1; if (o >= 0 && e + 1.5f < eff[o]) eff[o] = e + 1.5f; } }
}
void sw_corr(int a, int b, float x, float y, float an, int how, float *q, float *nn);
void sw_kf_prepare(int i, int imagine);
#define D_ 41
static float LG[64][16]; static int nlg; API float *sw_cand(int k) { return LG[k]; } API int sw_ncand(void) { return nlg; }

// share of a's lit ground that b also lights, flat seabed
static float shared(P2 a, float Ha, P2 b, float Hb) {
    int in = 0, n = 0; float ra = sqrtf(fmaxf(S.r1 * S.r1 - Ha * Ha, 1)), rb = sqrtf(fmaxf(S.r1 * S.r1 - Hb * Hb, 1)), bm = fminf(0.47f * S.fov, 1.05f), ca = cosf(a.a), sa = sinf(a.a), cb = cosf(b.a), sb = sinf(b.a);
    for (int i = 0; i < 4; i++) { float r = Ha * (1.2f + 0.3f * i); if (r > ra) break; for (int j = -5; j <= 5; j++) { float t = j * 0.19f; if (fabsf(t) > bm) continue; float x = r * cosf(t), y = r * sinf(t), X = a.x + ca * x - sa * y - b.x, Y = a.y + sa * x + ca * y - b.y, u = cb * X + sb * Y, v = -sb * X + cb * Y, q = hypotf(u, v); n++; if (u > 0 && q > 1.1f * Hb && q < rb && q < 2.4f * Hb && fabsf(v) < u * tanf(bm)) in++; } }
    return n ? (float)in / n : 0;
}
// compare keyframe j (older) with keyframe k at the expected relative pose; r: how far the peak may lie. Fills a closure
API int sw_match(int j, int k, float px, float py, float pa, float r, float ra, int how, float *out) {
    static float q[D_ * D_], n[D_ * D_], bq[D_ * D_]; P2 e = {px, py, pa}; float best = -1, ba = 0, bn = 0; int bi = 0; int na = ra < 1.0f * D2R ? 0 : ra < 3.5f * D2R ? 1 : 2; float da = na ? fminf(ra / na, 2.8f * D2R) : 0;
    int R = (int)ceilf(r / HC); if (R > 20) R = 20;
    for (int t = 0; t <= 2 * na; t++) { float off = (t & 1 ? 1 : -1) * ((t + 1) / 2) * da; sw_corr(j, k, e.x, e.y, e.a + off, how, q, n); float mx = -1; int mi = 0; for (int a = -R; a <= R; a++) for (int b = -R; b <= R; b++) { int o = (a + 20) * D_ + b + 20; if (a * a + b * b <= R * R && q[o] > mx) { mx = q[o]; mi = o; } } if (mx > best) { best = mx; ba = off; bi = mi; bn = n[mi]; memcpy(bq, q, sizeof q); } }
    if (best <= 0) return 0;
    int a0 = bi / D_, b0 = bi % D_; float q2 = 0, mean = 0, var = 0; int cn = 0; for (int a = 0; a < D_; a++) for (int b = 0; b < D_; b++) { float v = bq[a * D_ + b]; if (v == 0) continue; int d2 = (a - a0) * (a - a0) + (b - b0) * (b - b0); if (d2 > 25) { if (v > q2) q2 = v; mean += v; var += v * v; cn++; } } if (cn < 60) return 0; /* too little ground in common to say how much the best place stands out */ mean /= cn; var = sqrtf(fmaxf(var / cn - mean * mean, 1e-6f));
    float fx = 0, fy = 0; if (a0 > 0 && a0 < 40 && b0 > 0 && b0 < 40) { float c = bq[bi], u = bq[bi - D_], d = bq[bi + D_], l = bq[bi - 1], rr_ = bq[bi + 1], kx = u + d - 2 * c, ky = l + rr_ - 2 * c; if (kx < -1e-5f) fx = 0.5f * (u - d) / kx; if (ky < -1e-5f) fy = 0.5f * (l - rr_) / ky; fx = fx > .5f ? .5f : fx < -.5f ? -.5f : fx; fy = fy > .5f ? .5f : fy < -.5f ? -.5f : fy; }
    // the drawing had to move by (sx, sy) in k's assumed frame: the true viewpoint of k lies at minus that shift
    float sx = (a0 - 20 + fx) * HC, sy = (b0 - 20 + fy) * HC; P2 z = comp((P2){e.x, e.y, e.a + ba}, (P2){-sx, -sy, 0});
    out[0] = z.x; out[1] = z.y; out[2] = z.a; out[3] = best; out[4] = q2; out[5] = bn; out[6] = (best - mean) / var; out[7] = hypotf(sx, sy); return 1;
}
static float gate(int m, const float *o) { const float *w = GATE[m]; float s = w[0] + w[1] * o[3] + w[2] * (o[3] - o[4]) + w[3] * o[6] + w[4] * logf(o[5]); return 1 / (1 + expf(-s)); }

// add keyframe k to graph m and look for closures; budget: how many comparisons are allowed
API int sw_graph_add(int m, int budget, float pmin) {
    Graph *g = &G[m]; int k = g->n, made = 0; if (k >= nk) return 0; nlg = 0;
    g->x[k] = k ? comp(g->x[k - 1], between(K[k - 1].odo, K[k].odo)) : K[0].odo; g->n++; if (m == R_NONE || k < 8) return 0;
    int how = m == R_IMAGINE; sw_kf_prepare(k, how); reach(g, k); static uint8_t used[MAXK]; memset(used, 0, k + 1);
    P2 xk = g->x[k]; float fx = xk.x + 6.3f * cosf(xk.a), fy = xk.y + 6.3f * sinf(xk.a);
    for (int b = 0; b < budget; b++) {
        int bj = -1; float bs = 0, br = 0, bra = 0;
        for (int j = 0; j < k - 5; j++) {
            if (used[j] || K[k].path - K[j].path < 9) continue; P2 xj = g->x[j]; float da = fabsf(wrapa(xk.a - xj.a)); if (m == R_SAME && da > 38 * D2R) continue;
            float d = hypotf(xj.x + 6.3f * cosf(xj.a) - fx, xj.y + 6.3f * sinf(xj.a) - fy), l = eff[j]; if (d > 10.5f || l < 6) continue; float ov = shared(xj, K[j].H, xk, K[k].H); if (ov < 0.18f) continue;
            float s = sqrtf(l), sig = 0.10f + SX * s + SA * s * 0.45f * fminf(l, 25) * 0.5f, r = fminf(0.5f + 2.4f * sig, 4), sc = ov * (0.4f + fminf(l, 40) / 40); if (sc > bs) { bs = sc; bj = j; br = r; bra = fminf(1.5f * D2R + 1.6f * SA * s, 6 * D2R); }
        }
        if (bj < 0) break;
        for (int j = bj - 2; j <= bj + 2; j++) if (j >= 0) used[j] = 1;
        sw_kf_prepare(bj, how); P2 e = between(g->x[bj], xk); float o[8]; tried[m]++; int got = sw_match(bj, k, e.x, e.y, e.a, br, bra, how, o); float p = got ? gate(m, o) : 0;
        if (nlg < 64) { float *q = LG[nlg++]; q[0] = bj; q[1] = k; memcpy(q + 2, o, 32); q[10] = p; q[11] = br; P2 t = between(K[bj].tru, K[k].tru); q[12] = got ? hypotf(t.x - o[0], t.y - o[1]) : 99; q[13] = got ? fabsf(wrapa(t.a - o[2])) : 9; q[14] = fabsf(wrapa(xk.a - g->x[bj].a)); q[15] = eff[bj]; }
        if (!got || p < pmin || g->nc >= MAXC) continue;
        Clo *c = &g->c[g->nc]; memset(c, 0, sizeof *c); c->i = bj; c->j = k; c->z = (P2){o[0], o[1], o[2]}; c->q1 = o[3]; c->q2 = o[4]; c->n = o[5]; c->p = p; c->w = 1; c->sxy = 0.22f; c->sa = 1.6f * D2R; c->ang = fabsf(wrapa(xk.a - g->x[bj].a)); { P2 t = between(K[bj].tru, K[k].tru); c->ok = hypotf(t.x - o[0], t.y - o[1]) < 1.0f; } g->nc++; acc_[m]++; made++; g->dirty = 1;
    }
    if (g->dirty && k - g->last >= 3) { optimise(m, 4, 6, 4); g->last = k; g->dirty = 0; }
    return made;
}
API void sw_graph_finish(int m) { if (m == R_NONE) return; optimise(m, 14, 12, 2.6f); optimise(m, 6, 2.6f, 2.6f); }
API float sw_graph_eff(int m) { Graph *g = &G[m]; if (g->n < 1) return 0; reach(g, g->n - 1); return eff[0]; } // metres of uncorrected track between here and the start
