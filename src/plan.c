// Choosing where to go next. The same bookkeeping serves the practice ground (thousands of quick surveys, no sonar pictures)
// and the real robot: what has been seen, how easy it would be to recognise again, and how sure the robot was when it saw it.
#include "slam.h"
#include "nn.h"
#define CX 24               // survey area in cells of 2 m
#define CY 16
#define NCELL (CX * CY)
#define MK 220
#define OB 5                // picture given to the policy: 16 x 16 cells turned to the boat's heading, five layers, and six numbers
#define OS (OB * 256 + 6)
typedef struct {
    float tex[NCELL], see[NCELL], tx[NCELL], ef[NCELL]; // true texture; seen; texture measured; best effective path length when seen
    uint8_t trk[NCELL]; int hist[NCELL][12]; uint8_t nh[NCELL];
    float px[MK], py[MK], pa[MK], eff[MK], pl[MK]; int n; int ci[MK * 2], cj[MK * 2], nc;
    int gx, gy, dir, step; float len, budget, phi, hard; int nseen; uint32_t rs; int live;
} Env;
static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static uint32_t rnd32(Env *e) { e->rs ^= e->rs << 13; e->rs ^= e->rs >> 17; e->rs ^= e->rs << 5; return e->rs; }
static float u01(Env *e) { return (rnd32(e) >> 8) * (1.f / 16777216.f); }
static float gauss(Env *e) { float u = u01(e) + 1e-7f; return sqrtf(-2 * logf(u)) * cosf(6.2831853f * u01(e)); }
static float HLO = 0.4f, HHI = 3.0f; // how much recognisable ground two pictures must share to be matched: chance = 1 - exp(-shared / hard). 0.4 is what the matcher shows in this simulator; real water may be worse, so every survey draws its own
API void sw_plan_model(float lo, float hi) { HLO = lo; HHI = hi; }
static int foot(float x, float y, float a, int *out) { // cells in the lit part of the fan
    int n = 0; float c = cosf(a), s = sinf(a); int i0 = (int)((x - 10) / 2), j0 = (int)((y - 10) / 2);
    for (int i = i0; i < i0 + 11; i++) for (int j = j0; j < j0 + 11; j++) { if (i < 0 || j < 0 || i >= CX || j >= CY) continue; float dx = i * 2 + 1 - x, dy = j * 2 + 1 - y, u = c * dx + s * dy, v = -s * dx + c * dy, r2 = u * u + v * v; if (u <= 0 || r2 < 4.2f * 4.2f || r2 > 9.0f * 9.0f || fabsf(v) > 1.9f * u) continue; if (n < 64) out[n++] = i * CY + j; }
    return n;
}
// one keyframe: mark what it sees, and in the practice ground decide whether it recognises an older one
static void keyf(Env *e, float x, float y, float a, float l, const float *seen_tex) {
    if (e->n >= MK) return; int k = e->n++; e->px[k] = x; e->py[k] = y; e->pa[k] = a; e->pl[k] = k ? e->pl[k - 1] + l : 0; float ef = k ? e->eff[k - 1] + l : 0; int f[64], nf = foot(x, y, a, f); static float T[MK]; memset(T, 0, 4 * (k + 1));
    if (!e->live) {
        for (int q = 0; q < nf; q++) for (int h = 0; h < e->nh[f[q]]; h++) { int j = e->hist[f[q]][h]; if (e->pl[k] - e->pl[j] > 9) T[j] += e->tex[f[q]]; }
        for (int b = 0; b < 2; b++) { int bj = -1; float bs = 0; for (int j = 0; j < k; j++) if (T[j] > 0.3f) { float s = T[j] * (0.3f + fminf(fabsf(ef - e->eff[j]), 60) / 60); if (s > bs) { bs = s; bj = j; } } if (bj < 0) break; float p = 1 - expf(-T[bj] / e->hard); if (u01(e) < p && e->nc < 2 * MK) { e->ci[e->nc] = bj; e->cj[e->nc++] = k; if (e->eff[bj] + 1.5f < ef) ef = e->eff[bj] + 1.5f; } for (int j = bj - 2; j <= bj + 2; j++) if (j >= 0 && j < k) T[j] = 0; }
    }
    e->eff[k] = ef;
    for (int q = 0; q < nf; q++) { int c = f[q]; if (!e->see[c]) { e->see[c] = 1; e->nseen++; e->ef[c] = ef; e->tx[c] = 0; } float t = seen_tex ? seen_tex[q] : e->tex[c]; if (t > e->tx[c]) e->tx[c] = t; if (ef < e->ef[c]) e->ef[c] = ef; if (e->nh[c] < 12) e->hist[c][e->nh[c]++] = k; else e->hist[c][rnd32(e) % 12] = k; }
    int ti = (int)(x / 2), tj = (int)(y / 2); if (ti >= 0 && tj >= 0 && ti < CX && tj < CY) e->trk[ti * CY + tj] = 1;
}
static float phi(const Env *e) { float s = 0; for (int k = 0; k < e->n; k++) s += sqrtf(e->eff[k]); return e->n ? -s / e->n : 0; }
// ---- mean position error after the graph is solved, for one draw of the drift (errors are small, so the problem is linear)
static float survey_error(Env *e) {
    int n = e->n, m = e->nc; if (n < 4) return 0; static double Dg[MK][6], L[MK][9], O[MK][9], r[MK][3], z[MK][3], p[MK][3], q[MK][3], x[MK][3], tr[MK][3]; memset(tr, 0, sizeof tr);
    const double sx = .27, sy = .12, sa = .31 * D2R, sc = .22, sca = 1.6 * D2R; static double od[MK][3], cz[2 * MK][3]; // the drift that happens, seen in the world frame at the true track
    for (int k = 1; k < n; k++) { double l = sqrt(fmax(e->pl[k] - e->pl[k - 1], .1)), c = cos(e->pa[k]), s = sin(e->pa[k]), a = sx * l * gauss(e), b = sy * l * gauss(e), g = sa * l * gauss(e), dx = e->px[k] - e->px[k - 1], dy = e->py[k] - e->py[k - 1]; od[k][0] = c * a - s * b; od[k][1] = s * a + c * b; od[k][2] = g; tr[k][0] = tr[k - 1][0] - dy * tr[k - 1][2] + od[k][0]; tr[k][1] = tr[k - 1][1] + dx * tr[k - 1][2] + od[k][1]; tr[k][2] = tr[k - 1][2] + g; }
    for (int c = 0; c < m; c++) { cz[c][0] = sc * gauss(e); cz[c][1] = sc * gauss(e); cz[c][2] = sca * gauss(e); }
    // unknown: correction u with (track error + u) small in every relative measurement; residual rows F: u_j - u_i - J u_i(angle)
#define EDGE(i, j, wt, wa, v0, v1, v2, A) do { double dx = e->px[j] - e->px[i], dy = e->py[j] - e->py[i], R0 = A[j][0] - A[i][0] + dy * A[i][2], R1 = A[j][1] - A[i][1] - dx * A[i][2], R2 = A[j][2] - A[i][2]; v0 = R0 * (wt); v1 = R1 * (wt); v2 = R2 * (wa); } while (0)
#define BACK(i, j, v0, v1, v2, B) do { double dx = e->px[j] - e->px[i], dy = e->py[j] - e->py[i]; B[j][0] += v0; B[j][1] += v1; B[j][2] += v2; B[i][0] -= v0; B[i][1] -= v1; B[i][2] += dy * v0 - dx * v1 - v2; } while (0)
    double wo[MK], wao[MK]; for (int k = 1; k < n; k++) { double l = fmax(e->pl[k] - e->pl[k - 1], .1); wo[k] = 1 / (.035 * l); wao[k] = 1 / (sa * sa * l); } const double wc = 1 / (sc * sc), wac = 1 / (sca * sca);
    memset(r, 0, sizeof(double) * 3 * n); memset(Dg, 0, sizeof(double) * 6 * n); memset(O, 0, sizeof(double) * 9 * n);
    for (int c = 0; c < m; c++) { int i = e->ci[c], j = e->cj[c]; double a, b, g; EDGE(i, j, wc, wac, a, b, g, tr); a = -a + wc * cz[c][0]; b = -b + wc * cz[c][1]; g = -g + wac * cz[c][2]; BACK(i, j, a, b, g, r); }
    for (int t = 0; t < n - 1 + m; t++) { int i = t < n - 1 ? t : e->ci[t - n + 1], j = t < n - 1 ? t + 1 : e->cj[t - n + 1]; double w = t < n - 1 ? wo[t + 1] : wc, wa = t < n - 1 ? wao[t + 1] : wac, dx = e->px[j] - e->px[i], dy = e->py[j] - e->py[i]; Dg[j][0] += w; Dg[j][2] += w; Dg[j][5] += wa; Dg[i][0] += w; Dg[i][2] += w; Dg[i][3] += -dy * w; Dg[i][4] += dx * w; Dg[i][5] += wa + w * (dx * dx + dy * dy); if (t < n - 1) { double *o = O[j]; o[0] = -w; o[2] = dy * w; o[4] = -w; o[5] = -dx * w; o[8] = -wa; } }
    Dg[0][0] += 1e5; Dg[0][2] += 1e5; Dg[0][5] += 1e7;
    for (int k = 0; k < n; k++) { double a[9] = {Dg[k][0], 0, 0, Dg[k][1], Dg[k][2], 0, Dg[k][3], Dg[k][4], Dg[k][5]}; if (k) { double *P = L[k - 1], *o = O[k]; for (int i = 0; i < 3; i++) { double *t = o + 3 * i; t[0] /= P[0]; t[1] = (t[1] - t[0] * P[3]) / P[4]; t[2] = (t[2] - t[0] * P[6] - t[1] * P[7]) / P[8]; } for (int i = 0; i < 3; i++) for (int j = 0; j <= i; j++) a[3 * i + j] -= o[3 * i] * o[3 * j] + o[3 * i + 1] * o[3 * j + 1] + o[3 * i + 2] * o[3 * j + 2]; } double *d = L[k]; d[0] = sqrt(a[0]); d[3] = a[3] / d[0]; d[6] = a[6] / d[0]; d[4] = sqrt(a[4] - d[3] * d[3]); d[7] = (a[7] - d[6] * d[3]) / d[4]; d[8] = sqrt(a[8] - d[6] * d[6] - d[7] * d[7]); }
#define PREC(R, Z) do { for (int k = 0; k < n; k++) { double t[3], *d = L[k]; for (int i = 0; i < 3; i++) { t[i] = R[k][i]; if (k) t[i] -= O[k][3 * i] * Z[k - 1][0] + O[k][3 * i + 1] * Z[k - 1][1] + O[k][3 * i + 2] * Z[k - 1][2]; } Z[k][0] = t[0] / d[0]; Z[k][1] = (t[1] - d[3] * Z[k][0]) / d[4]; Z[k][2] = (t[2] - d[6] * Z[k][0] - d[7] * Z[k][1]) / d[8]; } for (int k = n - 1; k >= 0; k--) { double t[3], *d = L[k]; for (int i = 0; i < 3; i++) { t[i] = Z[k][i]; if (k + 1 < n) t[i] -= O[k + 1][i] * Z[k + 1][0] + O[k + 1][3 + i] * Z[k + 1][1] + O[k + 1][6 + i] * Z[k + 1][2]; } Z[k][2] = t[2] / d[8]; Z[k][1] = (t[1] - d[7] * Z[k][2]) / d[4]; Z[k][0] = (t[0] - d[3] * Z[k][1] - d[6] * Z[k][2]) / d[0]; } } while (0)
    memset(x, 0, sizeof(double) * 3 * n);
    if (m) { PREC(r, z); memcpy(p, z, sizeof(double) * 3 * n); double rz = 0; for (int k = 0; k < n; k++) for (int i = 0; i < 3; i++) rz += r[k][i] * z[k][i]; double rz0 = rz;
        for (int it = 0; it < 60 && rz > 1e-6 * rz0; it++) { memset(q, 0, sizeof(double) * 3 * n); for (int t = 0; t < n - 1 + m; t++) { int i = t < n - 1 ? t : e->ci[t - n + 1], j = t < n - 1 ? t + 1 : e->cj[t - n + 1]; double w = t < n - 1 ? wo[t + 1] : wc, wa = t < n - 1 ? wao[t + 1] : wac, a, b, g; EDGE(i, j, w, wa, a, b, g, p); BACK(i, j, a, b, g, q); } q[0][0] += 1e5 * p[0][0]; q[0][1] += 1e5 * p[0][1]; q[0][2] += 1e7 * p[0][2]; double pq = 0, nz = 0; for (int k = 0; k < n; k++) for (int i = 0; i < 3; i++) pq += p[k][i] * q[k][i]; double al = rz / pq; for (int k = 0; k < n; k++) for (int i = 0; i < 3; i++) { x[k][i] += al * p[k][i]; r[k][i] -= al * q[k][i]; } PREC(r, z); for (int k = 0; k < n; k++) for (int i = 0; i < 3; i++) nz += r[k][i] * z[k][i]; double be = nz / rz; rz = nz; for (int k = 0; k < n; k++) for (int i = 0; i < 3; i++) p[k][i] = z[k][i] + be * p[k][i]; } }
    // mean error after the best rigid fit
    double mx = 0, my = 0, ex = 0, ey = 0, sxx = 0, sr = 0; for (int k = 0; k < n; k++) { mx += e->px[k]; my += e->py[k]; ex += tr[k][0] + x[k][0]; ey += tr[k][1] + x[k][1]; } mx /= n; my /= n; ex /= n; ey /= n;
    for (int k = 0; k < n; k++) { double a = e->px[k] - mx, b = e->py[k] - my, u = tr[k][0] + x[k][0] - ex, v = tr[k][1] + x[k][1] - ey; sxx += a * a + b * b; sr += a * v - b * u; } double w = sr / sxx, s = 0; for (int k = 0; k < n; k++) { double a = e->px[k] - mx, b = e->py[k] - my, u = tr[k][0] + x[k][0] - ex + w * b, v = tr[k][1] + x[k][1] - ey - w * a; s += sqrt(u * u + v * v); } return (float)(s / n);
}
// ---- the practice ground
static Env *EV; static int nev;
static void texture(Env *e) { // patchy recognisability: anything from a bare bed with a few good spots to good everywhere
    float lev = u01(e), wl = 2.0f + 5 * u01(e), con = 0.8f + 2.2f * u01(e); uint32_t s = rnd32(e); for (int i = 0; i < CX; i++) for (int j = 0; j < CY; j++) { float v = 0; for (int o = 0; o < 2; o++) { float w = wl / (1 << o), x = i / w, y = j / w; int a = (int)x, b = (int)y; float f = x - a, g = y - b; f = f * f * (3 - 2 * f); g = g * g * (3 - 2 * g); float q = (sw_u01(a, b, s + o) * (1 - f) + sw_u01(a + 1, b, s + o) * f) * (1 - g) + (sw_u01(a, b + 1, s + o) * (1 - f) + sw_u01(a + 1, b + 1, s + o) * f) * g; v += (o ? .35f : .65f) * q; } v = (v - .5f) * 2.6f * con + (lev - .5f) * 2.6f; e->tex[i * CY + j] = 1 / (1 + expf(-1.8f * v)); }
}
static void env_reset(Env *e, uint32_t seed) { uint32_t r = seed; memset(e, 0, sizeof *e); e->rs = r * 2654435761u + 12345; for (int k = 0; k < 6; k++) rnd32(e); e->hard = HLO * powf(HHI / HLO, u01(e)); texture(e); e->gx = 1; e->gy = 1; e->dir = 0; e->budget = 190 + 70 * u01(e); if (u01(e) < .5f) { e->gx = 1; e->gy = 1 + (int)(u01(e) * 6); } keyf(e, e->gx * 4.f, e->gy * 4.f, 0, 0, 0); e->phi = phi(e); }
API int sw_plan_size(void) { return OS; }
API void sw_plan_make(int n) { free(EV); EV = calloc(n, sizeof(Env)); nev = n; }
API void sw_plan_reset(int i, uint32_t seed) { env_reset(&EV[i], seed); }
static int legal(const Env *e, int d) { int x = e->gx + DX[d], y = e->gy + DY[d], t = abs(((d - e->dir) % 8 + 12) % 8 - 4); return x >= 0 && y >= 0 && x <= CX / 2 && y <= CY / 2 && t < 4; } // no turning on the spot
static void observe(const Env *e, float *o, float *mask) {
    memset(o, 0, 4 * OS); float a = e->dir * 0.78539816f, c = cosf(a), s = sinf(a), X = e->gx * 4.f, Y = e->gy * 4.f, ef = e->n ? e->eff[e->n - 1] : 0;
    for (int i = 0; i < 16; i++) for (int j = 0; j < 16; j++) { float u = (i - 4.5f) * 2, v = (j - 7.5f) * 2, x = X + c * u - s * v, y = Y + s * u + c * v; int p = (int)floorf(x / 2), q = (int)floorf(y / 2), k = i * 16 + j; if (p < 0 || q < 0 || p >= CX || q >= CY) continue; int z = p * CY + q; o[k] = 1; o[256 + k] = e->see[z]; o[512 + k] = e->see[z] ? e->tx[z] : 0; float d = (ef - e->ef[z]) / 50; o[768 + k] = e->see[z] ? (d > 2 ? 2 : d < -1 ? -1 : d) : 0; o[1024 + k] = e->trk[z]; }
    float *g = o + OB * 256, ux = 0, uy = 0; int nu = 0; for (int i = 0; i < CX; i++) for (int j = 0; j < CY; j++) if (!e->see[i * CY + j]) { ux += i * 2 + 1; uy += j * 2 + 1; nu++; } if (nu) { ux = ux / nu - X; uy = uy / nu - Y; g[3] = (c * ux + s * uy) / 20; g[4] = (-s * ux + c * uy) / 20; } g[0] = (e->budget - e->len) / 100; g[1] = ef / 100; g[2] = (float)nu / NCELL * 2; g[5] = -phi(e) / 8;
    for (int d = 0; d < 8; d++) mask[d] = legal(e, (e->dir + d) & 7);
}
API void sw_plan_obs(float *o, float *mask) { for (int i = 0; i < nev; i++) observe(&EV[i], o + (size_t)i * OS, mask + 8 * i); }
// ---- the simple rival of the learned policy: five things a navigator would weigh, added up with fixed weights (tuned in the practice ground)
static int by_rule(const Env *e, const float *w) {
    float ef = e->n ? e->eff[e->n - 1] : 0, X = e->gx * 4.f, Y = e->gy * 4.f, ux = 0, uy = 0; int nu = 0, best = -1; float bs = 0;
    for (int i = 0; i < CX; i++) for (int j = 0; j < CY; j++) if (!e->see[i * CY + j]) { ux += i * 2 + 1 - X; uy += j * 2 + 1 - Y; nu++; } float un = hypotf(ux, uy) + 1e-3f;
    for (int a = 0; a < 8; a++) { int d = (e->dir + a) & 7; if (!legal(e, d)) continue; static uint8_t in[NCELL]; memset(in, 0, NCELL); float ang = d * .78539816f, fresh = 0, known = 0; int nk_ = (d & 1) ? 3 : 2;
        for (int k = 1; k <= nk_; k++) { int f[64], n = foot(X + DX[d] * 4.f * k / nk_, Y + DY[d] * 4.f * k / nk_, ang, f); for (int q = 0; q < n; q++) in[f[q]] = 1; }
        for (int c = 0; c < NCELL; c++) if (in[c]) { if (!e->see[c]) fresh++; else { float g = (ef - e->ef[c]) / 50; known += e->tx[c] * (g > 1.2f ? 1.2f : g < 0 ? 0 : g); } }   // ground not seen yet; ground seen while the position was still good
        float s = w[0] * fresh / 10 + w[1] * known / 10 + w[2] * (a == 0) - w[3] * abs((a + 4) % 8 - 4) + (nu ? w[4] * (cosf(ang) * ux + sinf(ang) * uy) / un : 0); if (best < 0 || s > bs) { bs = s; best = a; } }
    return best < 0 ? 0 : best;
}
API void sw_plan_rule(const float *w, int per, int *act) { for (int i = 0; i < nev; i++) act[i] = by_rule(&EV[i], w + (per ? 5 * (i / per) : 0)); }   // per: boats to a set of weights, 0 = one set for all
static float LW[5]; static int lw_on; API void sw_live_rule(const float *w) { lw_on = w != 0; if (w) memcpy(LW, w, 20); }
static float W_COV = .02f, W_PHI = .5f, W_ERR = 2.f, W_UNS = 6.f;
// actions are turns: 0 straight on, 1 to 7 in steps of 45 degrees. info per boat: mean error, share seen, length (only when a survey ends)
API void sw_plan_step(const int *act, float *rew, uint8_t *done, float *info) {
    for (int i = 0; i < nev; i++) { Env *e = &EV[i]; int d = (e->dir + act[i]) & 7; float leg = (d & 1) ? 5.6568f : 4.f, a = d * .78539816f, turn = abs(((d - e->dir) % 8 + 12) % 8 - 4) * .45f; int before = e->nseen, nk_ = (d & 1) ? 3 : 2; float x0 = e->gx * 4.f, y0 = e->gy * 4.f;
        for (int k = 1; k <= nk_; k++) keyf(e, x0 + DX[d] * 4.f * k / nk_, y0 + DY[d] * 4.f * k / nk_, a, leg / nk_ + (k == 1 ? turn : 0), 0);
        e->gx += DX[d]; e->gy += DY[d]; e->dir = d; e->len += leg + turn; e->step++; float p = phi(e); rew[i] = W_COV * (e->nseen - before) + W_PHI * (p - e->phi); e->phi = p; done[i] = 0; int any = 0; for (int q = 0; q < 8; q++) any |= legal(e, q);
        if (e->len > e->budget - 4 || e->n > MK - 6 || !any) { float er = 0; for (int q = 0; q < 3; q++) er += survey_error(e) / 3; float un = 1 - (float)e->nseen / NCELL; rew[i] += -W_ERR * er - W_UNS * un; done[i] = 1; info[3 * i] = er; info[3 * i + 1] = 1 - un; info[3 * i + 2] = e->len; env_reset(e, rnd32(e)); } }
}
// drive a given list of turns through one practice survey (for the fixed patterns)
API float sw_plan_fixed(uint32_t seed, float budget, const int *dirs, int n, int gx, int gy, int dir, float *info) { static Env e; env_reset(&e, seed); memset(e.see, 0, sizeof e.see); memset(e.nh, 0, sizeof e.nh); e.n = e.nc = e.nseen = 0; e.gx = gx; e.gy = gy; e.dir = dir; e.budget = budget; keyf(&e, gx * 4.f, gy * 4.f, dir * .78539816f, 0, 0);
    for (int i = 0; i < n; i++) { int d = dirs[i]; float leg = (d & 1) ? 5.6568f : 4.f, turn = abs(((d - e.dir) % 8 + 12) % 8 - 4) * .45f; int nk_ = (d & 1) ? 3 : 2; if (e.len + leg + turn > budget) break; for (int k = 1; k <= nk_; k++) keyf(&e, e.gx * 4.f + DX[d] * 4.f * k / nk_, e.gy * 4.f + DY[d] * 4.f * k / nk_, d * .78539816f, leg / nk_ + (k == 1 ? turn : 0), 0); e.gx += DX[d]; e.gy += DY[d]; e.dir = d; e.len += leg + turn; }
    float er = 0; for (int q = 0; q < 6; q++) er += survey_error(&e) / 6; info[0] = er; info[1] = (float)e.nseen / NCELL; info[2] = e.len; info[3] = e.nc; return er; }

// ---- on board: the same picture of the survey, filled from real keyframes, and the trained policy
static Env LV; static float ax0, ay0;
API void sw_live_begin(float x0, float y0, float budget, int gx, int gy, int dir) { memset(&LV, 0, sizeof LV); LV.live = 1; LV.rs = 7; ax0 = x0; ay0 = y0; LV.budget = budget; LV.gx = gx; LV.gy = gy; LV.dir = dir; }
void sw_kf_prepare(int i, int imagine);
// how recognisable each cell of keyframe k looked: spread of the high-passed picture inside it
API void sw_live_see(int k, float x, float y, float a, float eff) {
    sw_kf_prepare(k, 0); KF *f = &K[k]; int c[64], n = foot(x - ax0, y - ay0, a, c); float t[64], cs = cosf(a), sn = sinf(a);
    for (int q = 0; q < n; q++) { float dx = (c[q] / CY) * 2 + 1 + ax0 - x, dy = (c[q] % CY) * 2 + 1 + ay0 - y, u = cs * dx + sn * dy, v = -sn * dx + cs * dy, s = 0, m = 0; int w = 0; for (int i = -4; i <= 4; i++) for (int j = -4; j <= 4; j++) { int p = (int)((u + i * .22f) / HC), r = (int)((v + j * .22f + 10.4f) / HC); if (p < 0 || r < 0 || p >= HX || r >= HY || f->w2[p * HY + r] <= 0) continue; float z = f->p2[p * HY + r]; s += z * z; m += z; w++; } float sd = w > 20 ? sqrtf(fmaxf(s / w - m * m / w / w, 0)) : 0; t[q] = 1 / (1 + expf(-(sd - .42f) / .10f)); }
    keyf(&LV, x - ax0, y - ay0, a, k && k < nk ? K[k].path - K[k - 1].path : 1.6f, t); LV.eff[LV.n - 1] = eff; for (int q = 0; q < n; q++) if (eff < LV.ef[c[q]]) LV.ef[c[q]] = eff;
}
API float *sw_live_tex(void) { return LV.tx; }
API float *sw_live_seen(void) { return LV.see; }
static void policy(const float *o, float *logit) { // three small convolutions and two dense layers
    const float *w = weights(W_PLANNER); static float a[16 * 256], b[24 * 64], c[32 * 16], h[96]; if (!w) { memset(logit, 0, 32); return; }
    conv3(o, OB, 16, 16, w, w + OB * 16 * 9, a, 16, 1); w += OB * 16 * 9 + 16; relu(a, 16 * 256); conv3(a, 16, 16, 16, w, w + 16 * 24 * 9, b, 24, 2); w += 16 * 24 * 9 + 24; relu(b, 24 * 64); conv3(b, 24, 8, 8, w, w + 24 * 32 * 9, c, 32, 2); w += 24 * 32 * 9 + 32; relu(c, 512);
    for (int i = 0; i < 96; i++) { const float *r = w + i * 518; float s = w[96 * 518 + i]; for (int j = 0; j < 512; j++) s += r[j] * c[j]; for (int j = 0; j < 6; j++) s += r[512 + j] * o[OB * 256 + j]; h[i] = s > 0 ? s : 0; } w += 96 * 518 + 96; for (int i = 0; i < 8; i++) { float s = w[8 * 96 + i]; for (int j = 0; j < 96; j++) s += w[i * 96 + j] * h[j]; logit[i] = s; }
}
// next node to sail to; returns 0 when the budget is used up
API int sw_live_next(float *out) { static float o[OS]; float m[8], l[8]; if (LV.len > LV.budget - 4) return 0; observe(&LV, o, m); int b = -1; if (lw_on) b = by_rule(&LV, LW); else { policy(o, l); for (int d = 0; d < 8; d++) if (m[d] > 0 && (b < 0 || l[d] > l[b])) b = d; } if (b < 0) return 0; int d = (LV.dir + b) & 7; LV.len += ((d & 1) ? 5.6568f : 4.f) + abs(((d - LV.dir) % 8 + 12) % 8 - 4) * .45f; LV.gx += DX[d]; LV.gy += DY[d]; LV.dir = d; out[0] = ax0 + LV.gx * 4; out[1] = ay0 + LV.gy * 4; out[2] = LV.len; return 1; }
