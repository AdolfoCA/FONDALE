// Things of any shape: hanging, hollow or leaning over. Their skin is cut into small pieces that echo like pieces of seabed. A picture
// of distances, taken from where the sonar is, tells which pieces it can see and which seabed they hide.
#include "sw.h"
#include "sonar.h"
#define NA 1024
#define NE 600
#define DE (150.f / NE * D2R)           // from straight down to 60 degrees up
typedef struct { float x, y, z, nx, ny, nz, a, u; } Piece;   // place, outward normal, root of area times echo strength, phase
typedef struct { float x, y, z, r; int t0, t1, p0, p1, closed; float mirror, wave, depth, keep; } Thing;   // mirror: root of the area of a piece times the echo of a smooth skin that faces the sonar; wave: how fast it fades when it turns away; depth, keep: a hollow thing, how far its far wall is and what each wall sends back
static Thing *G; static float *TV, MIRROR, WAVE = -50, KEEP, DEPTH, FLOOR, TILTS; static Piece *P; static int ng, nt, np, cg, ct, cp;
static float Z[NE][NA], CA[NA], SA[NA], CE[NE], SE[NE], NEAR[NA], half; static int seen;
#define GROW(A, n, c, k) if ((n) + (k) > c) { c = ((n) + (k)) * 3 / 2 + 16; A = realloc(A, (size_t)c * sizeof *A); }

API void sw_mesh_clear(void) { ng = nt = np = 0; }
// The skin of the things that follow. A skin that is smooth against the wavelength (glass, rubber, painted steel) is a mirror: it shines where it faces the sonar and is dark elsewhere.
// r: share of the sound pressure that it sends back; s: how uneven it is, as the usual slope of its waves. R^2 / (8 pi s^2) exp(-tan^2 / (2 s^2)) / cos^4 per square metre, which gives a ball of radius a its known echo R^2 a^2 / 4
API void sw_mesh_skin(float r, float s) { MIRROR = r > 0 ? r / (s * 5.01326f) : 0; WAVE = -0.5f / (s * s); KEEP = r; DEPTH = 0; }
// ... and is only a thin wall with water behind it (bottle, tin, carton). What the wall lets through comes back from the far wall, d metres further on, and again and again from wall to wall: lines behind the first one, each weaker by the square of r. The far wall is as rough as the near one, so it sends back in all directions what the near one does
API void sw_mesh_hollow(float d) { DEPTH = d; }
// The corner between a thing and the ground: sound also goes over the ground to the thing and straight back, and the other way round. Both ways are equally long, and for an upright wall just as long as to its foot: so all of the wall comes back as one bright line there.
// r: share of the sound pressure that the ground sends on like a mirror (0: no such echo); s: usual slope of its small waves, which smears the line
API void sw_mesh_corner(float r, float s) { FLOOR = r; TILTS = s; }
// v: corners, three numbers each, in the frame of the world; t: three corners per triangle, seen from outside against the clock; db: echo strength of
// the material; grain: side of a piece in metres; closed: 1 when the skin has no holes, so that its inside never shows
API int sw_mesh(const float *v, const int32_t *t, int n, float db, float grain, int closed, uint32_t seed) {
    GROW(G, ng, cg, 1); if (nt + n > ct) { ct = (nt + n) * 3 / 2 + 16; TV = realloc(TV, (size_t)ct * 36); }
    Thing *g = G + ng++; g->t0 = nt; g->p0 = np; g->closed = closed; g->mirror = MIRROR * grain; g->wave = WAVE; g->depth = DEPTH; g->keep = KEEP; int nv = 0; for (int i = 0; i < 3 * n; i++) if (t[i] >= nv) nv = t[i] + 1; float *VN = calloc((size_t)nv * 3 + 3, 4);
    for (int i = 0; i < n; i++) { const float *A = v + 3 * t[3 * i], *B = v + 3 * t[3 * i + 1], *C = v + 3 * t[3 * i + 2]; float a[3], b[3], c[3]; for (int k = 0; k < 3; k++) { a[k] = B[k] - A[k]; b[k] = C[k] - A[k]; } c[0] = a[1] * b[2] - a[2] * b[1]; c[1] = a[2] * b[0] - a[0] * b[2]; c[2] = a[0] * b[1] - a[1] * b[0]; for (int k = 0; k < 9; k++) VN[3 * t[3 * i + k / 3] + k % 3] += c[k % 3]; }   // corners that triangles share are smooth: the skin turns evenly between them
    float lo[3] = {1e9f, 1e9f, 1e9f}, hi[3] = {-1e9f, -1e9f, -1e9f}; const float mu = powf(10, db / 20), piece = grain * grain; float owed = 0.5f;
    for (int i = 0; i < n; i++) {
        float *q = TV + 9 * (size_t)nt++; for (int k = 0; k < 9; k++) { q[k] = v[3 * t[3 * i + k / 3] + k % 3]; if (q[k] < lo[k % 3]) lo[k % 3] = q[k]; if (q[k] > hi[k % 3]) hi[k % 3] = q[k]; }
        float a[3], b[3]; for (int k = 0; k < 3; k++) { a[k] = q[3 + k] - q[k]; b[k] = q[6 + k] - q[k]; } float nx = a[1] * b[2] - a[2] * b[1], ny = a[2] * b[0] - a[0] * b[2], nz = a[0] * b[1] - a[1] * b[0], l = sqrtf(nx * nx + ny * ny + nz * nz); if (l < 1e-12f) continue;
        owed += 0.5f * l / piece; int m = (int)owed; owed -= m; GROW(P, np, cp, m);   // as many pieces as the area holds; what is left over goes to the next triangle
        float N[9]; for (int k = 0; k < 3; k++) { const float *q = VN + 3 * t[3 * i + k], w = sqrtf(q[0] * q[0] + q[1] * q[1] + q[2] * q[2]) + 1e-20f, d = (q[0] * nx + q[1] * ny + q[2] * nz) / (w * l); N[3 * k] = d > .64f ? q[0] / w : nx / l; N[3 * k + 1] = d > .64f ? q[1] / w : ny / l; N[3 * k + 2] = d > .64f ? q[2] / w : nz / l; }
        for (int k = 0; k < m; k++) {
            uint32_t h = sw_hash(i, k, seed), h2 = sw_hash(k, i, seed + 77); float r = (h & 65535) / 65536.f, s = (h >> 16) / 65536.f; if (r + s > 1) { r = 1 - r; s = 1 - s; } float e[3]; for (int j = 0; j < 3; j++) e[j] = (1 - r - s) * N[j] + r * N[3 + j] + s * N[6 + j]; const float w = 1 / (sqrtf(e[0] * e[0] + e[1] * e[1] + e[2] * e[2]) + 1e-20f);
            P[np++] = (Piece){q[0] + r * a[0] + s * b[0], q[1] + r * a[1] + s * b[1], q[2] + r * a[2] + s * b[2], e[0] * w, e[1] * w, e[2] * w, mu * grain, (h2 >> 8) / 16777216.f};
        }
    }
    free(VN); g->t1 = nt; g->p1 = np; g->x = 0.5f * (lo[0] + hi[0]); g->y = 0.5f * (lo[1] + hi[1]); g->z = 0.5f * (lo[2] + hi[2]); g->r = 0.5f * sqrtf((hi[0] - lo[0]) * (hi[0] - lo[0]) + (hi[1] - lo[1]) * (hi[1] - lo[1]) + (hi[2] - lo[2]) * (hi[2] - lo[2])); return ng - 1;
}
static int away(const Thing *g, float sx, float sy, float sz, float c, float s) { // out of range, or outside the picture
    float dx = g->x - sx, dy = g->y - sy, dz = g->z - sz, x = c * dx + s * dy, y = -s * dx + c * dy; if (dx * dx + dy * dy + dz * dz > (S.r1 + g->r) * (S.r1 + g->r)) return 1;
    return x * x + y * y > g->r * g->r && fabsf(atan2f(y, x)) - asinf(fminf(1, g->r / sqrtf(x * x + y * y))) > half;
}
// the picture of distances; returns 0 when nothing of the kind is in view
int sw_things_look(float sx, float sy, float sz, float yaw) {
    seen = 0; if (!ng) return 0; const float c = cosf(yaw), s = sinf(yaw); half = fminf(0.5f * S.fov + 5 * D2R, 88 * D2R); const float da = 2 * half / NA;
    for (int i = 0; i < ng && !seen; i++) seen = !away(G + i, sx, sy, sz, c, s);
    if (!seen) return 0;
    for (int i = 0; i < NA; i++) { CA[i] = cosf(-half + (i + 0.5f) * da); SA[i] = sinf(-half + (i + 0.5f) * da); NEAR[i] = 1e9f; } for (int j = 0; j < NE; j++) { CE[j] = cosf(-1.57079633f + (j + 0.5f) * DE); SE[j] = sinf(-1.57079633f + (j + 0.5f) * DE); for (int i = 0; i < NA; i++) Z[j][i] = 1e9f; }
    for (int i = 0; i < ng; i++) {
        if (away(G + i, sx, sy, sz, c, s)) continue;
        for (int t = G[i].t0; t < G[i].t1; t++) {
            const float *q = TV + 9 * (size_t)t; float v[3][3], a0 = 9, a1 = -9, e0 = 9, e1 = -9;
            for (int k = 0; k < 3; k++) { float dx = q[3 * k] - sx, dy = q[3 * k + 1] - sy; v[k][0] = c * dx + s * dy; v[k][1] = -s * dx + c * dy; v[k][2] = q[3 * k + 2] - sz; float a = atan2f(v[k][1], v[k][0]), e = atan2f(v[k][2], sqrtf(dx * dx + dy * dy)); if (a < a0) a0 = a; if (a > a1) a1 = a; if (e < e0) e0 = e; if (e > e1) e1 = e; }
            if (a1 - a0 > 3.1f || a1 < -half || a0 > half) continue; float bulge = 0.0625f * (a1 - a0) * (a1 - a0) + 0.5f * DE;   // the edge of a large triangle bends away from its corners
            int i0 = (int)floorf((a0 + half) / da), i1 = (int)((a1 + half) / da), j0 = (int)floorf((e0 - bulge + 1.57079633f) / DE), j1 = (int)((e1 + bulge + 1.57079633f) / DE); if (i0 < 0) i0 = 0; if (i1 >= NA) i1 = NA - 1; if (j0 < 0) j0 = 0; if (j1 >= NE) j1 = NE - 1;
            float E[3][3]; for (int k = 0; k < 3; k++) { const float *a = v[k], *b = v[(k + 1) % 3]; E[k][0] = a[1] * b[2] - a[2] * b[1]; E[k][1] = a[2] * b[0] - a[0] * b[2]; E[k][2] = a[0] * b[1] - a[1] * b[0]; }
            float nx = E[0][0] + E[1][0] + E[2][0], ny = E[0][1] + E[1][1] + E[2][1], nz = E[0][2] + E[1][2] + E[2][2], vol = nx * v[0][0] + ny * v[0][1] + nz * v[0][2]; if (vol == 0) continue; const float sg = vol > 0 ? 1 : -1;
            for (int j = j0; j <= j1; j++) for (int l = i0; l <= i1; l++) {
                float x = CE[j] * CA[l], y = CE[j] * SA[l], z = SE[j]; if (sg * (E[0][0] * x + E[0][1] * y + E[0][2] * z) < 0 || sg * (E[1][0] * x + E[1][1] * y + E[1][2] * z) < 0 || sg * (E[2][0] * x + E[2][1] * y + E[2][2] * z) < 0) continue;
                float r = vol / (nx * x + ny * y + nz * z); if (r > 0 && r < Z[j][l]) { Z[j][l] = r; if (r * CE[j] < NEAR[l]) NEAR[l] = r * CE[j]; }
            }
        }
    }
    return 1;
}
// how far off the nearest thing is, for each of the coarse directions of the horizon
void sw_things_near(float *near, int n, float az0, float daz) { for (int i = 0; i < n; i++) near[i] = 1e9f; for (int l = 0; l < NA; l++) { int i = (int)((-half + (l + 0.5f) * 2 * half / NA - az0) / daz + 0.5f); for (int k = i - 1; k <= i + 1; k++) if (k >= 0 && k < n && NEAR[l] < near[k]) near[k] = NEAR[l]; } }
// is a point hidden behind a thing? x ahead and y left of the boat, z above the sonar
int sw_things_hide(float x, float y, float z, float slack) {
    float rho = sqrtf(x * x + y * y); int i = (int)((atan2f(y, x) + half) * (NA / (2 * half))); if (i < 0 || i >= NA || rho < NEAR[i]) return 0;
    int j = (int)((atan2f(z, rho) + 1.57079633f) / DE); return j >= 0 && j < NE && Z[j][i] < sqrtf(rho * rho + z * z) - slack;
}
// adds the echo of every piece in view. hz: the horizon that the seabed makes, na directions of nh steps
void sw_things_echo(float sx, float sy, float sz, float yaw, const float M[9], float *re, float *im, int stride, const float *hz, int na, float az0, float daz, float hstep, int nh, int mode) {
    const float c = cosf(yaw), s = sinf(yaw), kt = 2 * S.khz * 1000 / S.c, da = fmaxf(2 * half / NA, DE);
    for (int i = 0; i < ng; i++) {
        if (away(G + i, sx, sy, sz, c, s)) continue;
        for (int k = G[i].p0; k < G[i].p1; k++) {
            const Piece *p = P + k; float dx = p->x - sx, dy = p->y - sy, dz = p->z - sz, r2 = dx * dx + dy * dy + dz * dz, dn = -(p->nx * dx + p->ny * dy + p->nz * dz); if (r2 > S.r1 * S.r1 * 1.02f || (dn <= 0 && G[i].closed)) continue;
            float r = sqrtf(r2), ir = 1 / r, px = M[0] * dx + M[3] * dy + M[6] * dz, ct = fabsf(dn) * ir; if (px <= 0) continue;
            float fr = (r - S.r0) / S.dr + PADR, fb = (atan2f(M[1] * dx + M[4] * dy + M[7] * dz, px) + 0.5f * S.fov) / S.db + PADB + 0.5f; if (fr < 0 || fr >= stride || fb < 0 || fb >= S.nb + 2 * PADB) continue; const float B = sw_elv((M[2] * dx + M[5] * dy + M[8] * dz) * ir, (int)fb); if (B < sw_elmin()) continue;
            float x = c * dx + s * dy, y = -s * dx + c * dy, rho = sqrtf(x * x + y * y) + 1e-6f, bear = atan2f(y, x); int ia = (int)((bear - az0) / daz + 0.5f), ik = (int)(rho / hstep) - 1; if (ia < 0 || ia >= na) continue; ik = ik < 0 ? 0 : ik >= nh ? nh - 1 : ik;
            float vis = (dz / rho - hz[(size_t)ia * nh + ik]) * 500 + 1; if (vis <= 0 || sw_things_hide(x, y, dz, 0.01f + r * da * fminf(sqrtf(1 / (ct * ct + 1e-6f) - 1), 8))) continue; if (vis > 1) vis = 1;
            float a = p->a * ct, m = 0; if (G[i].mirror > 0) { const float c2 = ct * ct + 1e-6f; m = G[i].mirror * expf(0.5f * (1 / c2 - 1) * G[i].wave) / c2; m = a = sqrtf(a * a + m * m); } const float all = B * ir * ir * vis * sw_leaves(ia, ik, dz / rho); a *= all; m *= all * (1 - G[i].keep * G[i].keep); const float first = a;
            if (FLOOR > 0) {      // over the ground
                const int gx = (int)(p->x / W.res), gy = (int)(p->y / W.res); const float zf = gx >= 0 && gy >= 0 && gx < W.nx && gy < W.ny ? W.h[(size_t)gy * W.nx + gx] : sz - 1e6f, hp = p->z - zf, hs = sz - zf;
                if (hp > 0 && hs > hp) {
                    const float dw = hp + hs, d2 = sqrtf(dx * dx + dy * dy + dw * dw), q = hs / (hs + hp), bx = dx * q, by = dy * q, ib = 1 / sqrtf(bx * bx + by * by + hs * hs), n1 = dn * ir, n2 = -(p->nx * dx + p->ny * dy + p->nz * dw) / d2;      // n1, n2: how the piece faces the sonar, and its mirror image under the ground
                    const float hx = dx * ir + dx / d2, hy = dy * ir + dy / d2, hz2 = dz * ir + dw / d2, hl = sqrtf(hx * hx + hy * hy + hz2 * hz2) + 1e-9f, cn = -(p->nx * hx + p->ny * hy + p->nz * hz2) / hl, B2 = sw_elv((M[2] * bx + M[5] * by - M[8] * hs) * ib, (int)fb);
                    if (n1 > 0 && n2 > 0 && B2 >= sw_elmin() && !sw_things_hide(c * bx + s * by, -s * bx + c * by, -hs, 0.03f)) {
                        const uint32_t h = sw_hash((int)(p->u * 1e6f), k, 5); const float g1 = ((h & 1023) + (h >> 10 & 1023) + (h >> 20 & 1023)) / 512.f - 3.f, f2 = (0.5f * (r + d2) + 1.4f * g1 * TILTS * hp - S.r0) / S.dr + PADR;
                        float e = p->a * p->a * n1 * n2; if (G[i].mirror > 0) { const float c2 = cn * cn + 1e-6f, m2 = G[i].mirror * expf(0.5f * (1 / c2 - 1) * G[i].wave) / (c2 * 0.5f * hl); e += m2 * m2; }
                        const float A0 = 2 * FLOOR * sqrtf(e * B * B2) * ir / d2 * vis; float A = A0;
                        for (int n = 0; n < 9 && A >= .05f * A0; n++, A *= n == 1 ? 1 - G[i].keep * G[i].keep : G[i].keep * G[i].keep) {      // the far wall answers over the ground too: a bottle that stands is a ladder of lines
                            const float more = n * G[i].depth * ct, f3 = f2 + more / S.dr; if (f3 >= 0 && f3 < stride) { const size_t o = (size_t)(int)fb * stride + (int)f3; if (mode) re[o] += A * A; else { const float ph = ((0.5f * (r + d2) + more) * kt + p->u + .37f * n) * 6.28318531f; re[o] += A * cosf(ph); im[o] += A * sinf(ph); } }
                            if (G[i].depth <= 0) break;
                        }
                    }
                }
            }
            for (int n = 0; n < 9; n++) {      // 0: the skin; 1, 2, ..: the far wall of a hollow thing
                const float more = n * G[i].depth * ct, f2 = fr + more / S.dr; if (f2 >= stride) break; size_t o = (size_t)(int)fb * stride + (int)f2; if (mode) re[o] += a * a; else { float ph = ((r + more) * kt + p->u + .37f * n) * 6.28318531f; re[o] += a * cosf(ph); im[o] += a * sinf(ph); }
                if (G[i].depth <= 0) break; a = m; m *= G[i].keep * G[i].keep; if (a < .05f * first) break;
            }
        }
    }
}
void sw_things_top(float *top, int nx, int ny, float cell) { for (int k = 0; k < 3 * nt; k++) { const float *v = TV + 3 * (size_t)k; int i = (int)(v[0] / cell), j = (int)(v[1] / cell); if (i >= 0 && j >= 0 && i < nx && j < ny && v[2] > top[j * nx + i]) top[j * nx + i] = v[2]; } }
API int sw_mesh_count(int what) { return what == 0 ? ng : what == 1 ? nt : np; }
