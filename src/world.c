// The seabed: heights (m), backscatter (dB) and labels on one grid, built layer by layer.
// Same source for the laptop (gcc) and the browser (wasm), so a mission gives the same images in both.
#include "sw.h"

World W;
Plant PL[16];
static inline uint32_t mix(uint32_t h) { h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; h *= 0x297A2D39u; return h ^ (h >> 15); }
uint32_t sw_hash(int32_t x, int32_t y, uint32_t s) { return mix((uint32_t)x * 0x9E3779B1u ^ mix((uint32_t)y * 0x85EBCA77u + s * 0xC2B2AE3Du)); }
float sw_u01(int32_t x, int32_t y, uint32_t s) { return (sw_hash(x, y, s) >> 8) * (1.f / 16777216.f); }
static inline float clampf(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static inline float sstep(float t) { t = clampf(t, 0, 1); return t * t * (3 - 2 * t); }

API int sw_world_new(int nx, int ny, float res) {
    free(W.h); free(W.mu); free(W.lab); free(W.ph); free(W.pt); W.ph = W.pt = 0;
    W.nx = nx; W.ny = ny; W.res = res;
    W.h = calloc((size_t)nx * ny, 4); W.mu = malloc((size_t)nx * ny); W.lab = calloc((size_t)nx * ny, 1);
    if (!W.h || !W.mu || !W.lab) return 0;
    memset(W.mu, DB2U(-24), (size_t)nx * ny);
    return 1;
}
API float *sw_h(void) { return W.h; }
API uint8_t *sw_mu(void) { return W.mu; }
API uint8_t *sw_lab(void) { return W.lab; }
API uint8_t *sw_plants(int what) { size_t n = (size_t)W.nx * W.ny; if (!W.ph) { W.ph = calloc(n, 1); W.pt = calloc(n, 1); } return what ? W.pt : W.ph; }   // made on the first call
API void sw_plant(int kind, float sv, float spread, float ext, float sway, float per_m2, float wide) { if (kind > 0 && kind < 16) PL[kind] = (Plant){sv, spread, ext, sway, per_m2, wide, -1}; }
API void sw_gas(int kind, float share) { if (kind > 0 && kind < 16) PL[kind].gas = share; }
// small stones and shells: the echo of every cell departs from the map by db (one sigma), and stays that way
API void sw_stones(float db, uint32_t seed) { for (int y = 0; y < W.ny; y++) for (int x = 0; x < W.nx; x++) { float g = sw_u01(x, y, seed) + sw_u01(x, y, seed + 1) + sw_u01(x, y, seed + 2) - 1.5f; int v = (int)(W.mu[(size_t)y * W.nx + x] + g * 8 * db + 0.5f); W.mu[(size_t)y * W.nx + x] = v < 0 ? 0 : v > 255 ? 255 : (uint8_t)v; } }

// smooth random field with one wavelength (m), added row by row into out (one row); lattice values are uniform in -1..1
typedef struct { float wl; uint32_t seed; float *a, *b, *fx; int *ix; int n, row; } Oct;
static void oct_init(Oct *o, float wl_m, uint32_t seed) {
    o->wl = wl_m / W.res; if (o->wl < 1.01f) o->wl = 1.01f;
    o->seed = seed; o->n = (int)(W.nx / o->wl) + 3; o->row = -999;
    o->a = malloc(4 * o->n); o->b = malloc(4 * o->n); o->fx = malloc(4 * W.nx); o->ix = malloc(4 * W.nx);
    for (int x = 0; x < W.nx; x++) { float u = x / o->wl; int i = (int)u; o->ix[x] = i; o->fx[x] = sstep(u - i); }
}
static void oct_row(Oct *o, int y, float amp, float *out) {
    float v = y / o->wl; int j = (int)v; float t = sstep(v - j);
    if (j != o->row) {
        for (int i = 0; i < o->n; i++) { o->a[i] = sw_u01(i, j, o->seed) * 2 - 1; o->b[i] = sw_u01(i, j + 1, o->seed) * 2 - 1; }
        o->row = j;
    }
    for (int x = 0; x < W.nx; x++) {
        int i = o->ix[x]; float f = o->fx[x];
        float p = o->a[i] + (o->a[i + 1] - o->a[i]) * f, q = o->b[i] + (o->b[i + 1] - o->b[i]) * f;
        out[x] += amp * (p + (q - p) * t);
    }
}
static void oct_free(Oct *o) { free(o->a); free(o->b); free(o->fx); free(o->ix); }
typedef struct { Oct o[8]; float amp[8]; int n; } Fbm;
// n octaves from wavelength wl down by a factor 2, amplitude falling as 2^-rough; scaled to about unit spread
static void fbm_init(Fbm *f, float wl, int n, float rough, uint32_t seed) {
    float s = 0; f->n = n > 8 ? 8 : n;
    for (int k = 0; k < f->n; k++) { f->amp[k] = powf(2.f, -rough * k); s += f->amp[k] * f->amp[k]; oct_init(&f->o[k], wl / (1 << k), seed + 101 * k); }
    s = 1 / (sqrtf(s) * 0.40f);
    for (int k = 0; k < f->n; k++) f->amp[k] *= s;
}
static void fbm_row(Fbm *f, int y, float *out) { memset(out, 0, 4 * W.nx); for (int k = 0; k < f->n; k++) oct_row(&f->o[k], y, f->amp[k], out); }
static void fbm_free(Fbm *f) { for (int k = 0; k < f->n; k++) oct_free(&f->o[k]); }

// weight of a round region with a soft, ragged edge; r <= 0 means everywhere
static float region(float x, float y, float cx, float cy, float r, uint32_t seed) {
    if (r <= 0) return 1;
    float d = hypotf(x - cx, y - cy);
    if (d > r * 1.35f) return 0;
    float a = atan2f(y - cy, x - cx), w = 1 + 0.12f * sinf(3 * a + seed % 7) + 0.08f * sinf(7 * a + seed % 11);
    return 1 - sstep((d / (r * w) - 0.85f) / 0.3f);
}
static inline void mu_add(size_t i, float db) { float v = W.mu[i] + db * 4; W.mu[i] = (uint8_t)clampf(v + 0.5f, 0, 255); }
static inline void mu_mix(size_t i, float db, float w) { float v = W.mu[i] + (DB2U(db) - W.mu[i]) * w; W.mu[i] = (uint8_t)clampf(v + 0.5f, 0, 255); }

// p: up to 6 numbers whose meaning depends on the kind; region (cx, cy, r) in metres
API void sw_layer(int kind, float p0, float p1, float p2, float p3, float p4, float cx, float cy, float r, uint32_t seed) {
    int nx = W.nx, ny = W.ny; float res = W.res;
    float *a = malloc(4 * nx), *b = malloc(4 * nx), *c = malloc(4 * nx);
    if (kind == L_SEDIMENT) { // p0 mean dB, p1 relief cm, p2 roughness cm, p3 patch contrast dB, p4 patch size m
        Fbm rel, rgh, pat; fbm_init(&rel, 14, 4, 1.1f, seed + 1); fbm_init(&rgh, 0.8f, 5, 0.75f, seed + 2); fbm_init(&pat, p4 > 0 ? p4 : 3, 6, 0.55f, seed + 3);
        for (int y = 0; y < ny; y++) {
            fbm_row(&rel, y, a); fbm_row(&rgh, y, b); fbm_row(&pat, y, c);
            for (int x = 0; x < nx; x++) {
                float w = r > 0 ? region(x * res, y * res, cx, cy, r, seed) : 1; if (w <= 0) continue;
                size_t i = (size_t)y * nx + x;
                W.h[i] += w * 0.01f * (p1 * a[x] * 0.6f + p2 * b[x] * 0.6f);
                float d = c[x] * 1.6f; d = d / (1 + fabsf(d)) * 1.5f;     // patches with fairly sharp borders
                mu_mix(i, p0 + p3 * d + 0.5f * b[x], w); if (w > 0.5f) W.lab[i] = 0;
            }
        }
        fbm_free(&rel); fbm_free(&rgh); fbm_free(&pat);
    } else if (kind == L_RIPPLES) { // p0 wavelength m, p1 height cm, p2 direction deg
        Fbm wob, mod; fbm_init(&wob, 5, 4, 1, seed + 4); fbm_init(&mod, 6, 3, 1, seed + 5);
        float kx = cosf(p2 * D2R) / p0, ky = sinf(p2 * D2R) / p0;
        for (int y = 0; y < ny; y++) {
            fbm_row(&wob, y, a); fbm_row(&mod, y, b);
            for (int x = 0; x < nx; x++) {
                float w = region(x * res, y * res, cx, cy, r, seed); if (w <= 0) continue;
                float ph = (x * res * kx + y * res * ky) + 0.55f * a[x]; ph -= floorf(ph);
                float s = ph < 0.62f ? ph / 0.62f : (1 - ph) / 0.38f;      // asymmetric crest, as current ripples are
                float m = clampf(0.55f + 0.45f * b[x], 0, 1.2f);
                size_t i = (size_t)y * nx + x; W.h[i] += w * 0.01f * p1 * m * (sstep(s) - 0.5f); mu_add(i, w * 1.2f * m * (s - 0.5f)); if (w > 0.5f) W.lab[i] = T_RIPPLES;
            }
        }
        fbm_free(&wob); fbm_free(&mod);
    } else if (kind == L_ROCKS) { // p0 number per m2, p1 smallest radius cm, p2 largest radius cm, p3 dB
        float cell = 1; int gx = (int)(nx * res / cell) + 1, gy = (int)(ny * res / cell) + 1;
        for (int j = 0; j < gy; j++) for (int i = 0; i < gx; i++) {
            float lam = p0; int k = 0;
            for (float u = sw_u01(i, j, seed), p = expf(-lam), q = p; u > q && k < 40;) { k++; p *= lam / k; q += p; }
            for (int m = 0; m < k; m++) {
                uint32_t s = seed + 977 * (m + 1);
                float x0 = (i + sw_u01(i, j, s + 1)) * cell, y0 = (j + sw_u01(i, j, s + 2)) * cell;
                if (sw_u01(i, j, s + 9) >= region(x0, y0, cx, cy, r, seed)) continue;
                float u = sw_u01(i, j, s + 3), g = 1.8f, a1 = powf(p1, -g), a2 = powf(p2, -g), rad = 0.01f * powf(a1 + (a2 - a1) * u, -1 / g);
                sw_rock(x0, y0, rad, 0.65f + 0.35f * sw_u01(i, j, s + 4), 0.55f + 0.6f * sw_u01(i, j, s + 5), sw_u01(i, j, s + 6) * 6.2832f, p3 + 3 * (sw_u01(i, j, s + 7) - 0.5f), T_ROCK, s);
            }
        }
    } else if (kind == L_WEED) { // p0 cover 0..1, p1 height cm, p2 dB, p3 clump size m
        Fbm big, fine; fbm_init(&big, p3 > 0 ? p3 : 1.6f, 6, 0.7f, seed + 6); fbm_init(&fine, 0.22f, 3, 0.4f, seed + 7);
        // threshold that gives the wanted cover for a roughly normal field of unit spread
        float q = clampf(p0, 0.01f, 0.99f), t = sqrtf(-2 * logf(q < 0.5f ? q : 1 - q)), z = t - (2.30753f + 0.27061f * t) / (1 + 0.99229f * t + 0.04481f * t * t); if (q > 0.5f) z = -z;
        for (int y = 0; y < ny; y++) {
            fbm_row(&big, y, a); fbm_row(&fine, y, b);
            for (int x = 0; x < nx; x++) {
                float w = region(x * res, y * res, cx, cy, r, seed); if (w <= 0) continue;
                float m = sstep((a[x] + 0.22f * b[x] - z - (1 - w) * 3) / 0.7f + 0.15f); if (m <= 0.02f) continue;
                size_t i = (size_t)y * nx + x; float hh = 0.01f * p1 * m * clampf(0.75f + 0.3f * b[x], 0.15f, 1.5f);
                W.h[i] += hh; mu_mix(i, p2 + 2.0f * b[x], clampf(m * 1.4f, 0, 1)); if (m > 0.3f) W.lab[i] = T_WEED;
            }
        }
        fbm_free(&big); fbm_free(&fine);
    } else if (kind == L_MUSSELS) { // p0 cover, p1 height cm, p2 dB, p3 bank size m
        Fbm big, fine; fbm_init(&big, p3 > 0 ? p3 : 2.2f, 5, 0.9f, seed + 8); fbm_init(&fine, 0.12f, 2, 0.3f, seed + 9);
        float q = clampf(p0, 0.01f, 0.99f), t = sqrtf(-2 * logf(q < 0.5f ? q : 1 - q)), z = t - (2.30753f + 0.27061f * t) / (1 + 0.99229f * t + 0.04481f * t * t); if (q > 0.5f) z = -z;
        for (int y = 0; y < ny; y++) {
            fbm_row(&big, y, a); fbm_row(&fine, y, b);
            for (int x = 0; x < nx; x++) {
                float w = region(x * res, y * res, cx, cy, r, seed); if (w <= 0) continue;
                float m = sstep((a[x] - z - (1 - w) * 3) / 0.35f); if (m <= 0.02f) continue;
                size_t i = (size_t)y * nx + x; W.h[i] += 0.01f * p1 * m * (0.6f + 0.4f * b[x]); mu_mix(i, p2 + 2.5f * b[x], m); if (m > 0.3f) W.lab[i] = T_MUSSELS;
            }
        }
        fbm_free(&big); fbm_free(&fine);
    } else if (kind == L_SPECKS) { // shells, small litter: p0 per m2, p1 largest size cm, p2 dB
        long n = (long)(p0 * nx * res * ny * res);
        for (long k = 0; k < n; k++) {
            float x0 = sw_u01(k, 1, seed) * nx * res, y0 = sw_u01(k, 2, seed) * ny * res;
            if (sw_u01(k, 5, seed) >= region(x0, y0, cx, cy, r, seed)) continue;
            float s = 0.01f * p1 * (0.4f + 0.6f * sw_u01(k, 3, seed)), db = p2 + 6 * (sw_u01(k, 4, seed) - 0.5f);
            int xi = (int)(x0 / res), yi = (int)(y0 / res), m = (int)(s / res);
            for (int y = yi - m; y <= yi + m; y++) for (int x = xi - m; x <= xi + m; x++) {
                if (x < 0 || y < 0 || x >= nx || y >= ny || hypotf(x - xi, y - yi) > m + 0.3f) continue;
                size_t i = (size_t)y * nx + x; W.h[i] += 0.4f * s; W.mu[i] = (uint8_t)clampf(DB2U(db), 0, 255);
            }
        }
    } else if (kind == L_SCOURS) { // anchor and keel marks: p0 how many, p1 width cm, p2 depth cm
        for (int k = 0; k < (int)p0; k++) {
            float x0 = sw_u01(k, 1, seed) * nx * res, y0 = sw_u01(k, 2, seed) * ny * res, th = sw_u01(k, 3, seed) * 6.2832f, len = 5 + 25 * sw_u01(k, 4, seed);
            float cur = (sw_u01(k, 5, seed) - 0.5f) * 0.12f, w = 0.01f * p1 * (0.6f + 0.8f * sw_u01(k, 6, seed)), dep = 0.01f * p2 * (0.6f + 0.8f * sw_u01(k, 7, seed));
            for (float s = 0; s < len; s += res * 0.7f) {
                th += cur * res * 0.7f; x0 += cosf(th) * res * 0.7f; y0 += sinf(th) * res * 0.7f;
                for (float t = -1.6f * w; t <= 1.6f * w; t += res * 0.7f) {
                    int x = (int)((x0 - sinf(th) * t) / res), y = (int)((y0 + cosf(th) * t) / res); if (x < 0 || y < 0 || x >= nx || y >= ny) continue;
                    float u = fabsf(t) / w, prof = u < 1 ? -(1 - u * u) : 0.45f * (1 - fabsf(u - 1.3f) / 0.3f); if (prof > 0 && fabsf(u - 1.3f) > 0.3f) continue;
                    size_t i = (size_t)y * nx + x; W.h[i] += dep * prof * 0.55f; if (u < 1) mu_add(i, 0.5f);
                }
            }
        }
    }
    free(a); free(b); free(c);
}

void sw_rock(float x0, float y0, float rad, float asp, float tall, float yaw, float db, int lab, uint32_t seed) {
    float res = W.res, c = cosf(yaw), s = sinf(yaw), a = rad, b = rad * asp, zt = rad * tall; int m = (int)(rad / res) + 2, xi = (int)(x0 / res), yi = (int)(y0 / res);
    if (xi < -m || yi < -m || xi >= W.nx + m || yi >= W.ny + m) return;
    int xc = xi < 0 ? 0 : xi >= W.nx ? W.nx - 1 : xi, yc = yi < 0 ? 0 : yi >= W.ny ? W.ny - 1 : yi; float base = W.h[(size_t)yc * W.nx + xc];
    float f1 = 0.10f + 0.12f * sw_u01(seed, 1, 5), p1 = sw_u01(seed, 2, 5) * 6.28f, p2 = sw_u01(seed, 3, 5) * 6.28f;
    for (int y = yi - m; y <= yi + m; y++) for (int x = xi - m; x <= xi + m; x++) {
        if (x < 0 || y < 0 || x >= W.nx || y >= W.ny) continue;
        float dx = (x + 0.5f) * res - x0, dy = (y + 0.5f) * res - y0, u = (c * dx + s * dy) / a, v = (-s * dx + c * dy) / b, an = atan2f(v, u);
        float q = (u * u + v * v) * (1 + f1 * sinf(2 * an + p1) + 0.7f * f1 * sinf(5 * an + p2)); if (q >= 1) continue;
        size_t i = (size_t)y * W.nx + x; float z = base + zt * powf(1 - q, 0.42f); if (z > W.h[i]) { W.h[i] = z; W.mu[i] = (uint8_t)clampf(DB2U(db), 0, 255); W.lab[i] = lab; }
    }
}

// ---- man-made objects, each lying on the seabed: height above it and backscatter as a function of local position (m)
static float seg(float u, float v, float ax, float ay, float bx, float by) { float dx = bx - ax, dy = by - ay, t = clampf(((u - ax) * dx + (v - ay) * dy) / (dx * dx + dy * dy), 0, 1); return hypotf(u - ax - t * dx, v - ay - t * dy); }
static float bar(float d, float r, float z0) { return d < r ? z0 + sqrtf(r * r - d * d) : -1; }       // round bar of radius r whose axis is z0 up
static float ring(float u, float v, float R, float r, float z0) { return bar(fabsf(hypotf(u, v) - R), r, z0); }
static float boxz(float u, float v, float cu, float cv, float hu, float hv, float z) { return fabsf(u - cu) < hu && fabsf(v - cv) < hv ? z : -1; }
#define MX(e) do { float q_ = (e); if (q_ > z) z = q_; } while (0)
static float shape(int t, float u, float v, float *db) {
    float z = -1; *db = -9;
    switch (t) {
    case O_TYRE: { float rr = hypotf(u, v), d = (rr - 0.245f) / 0.085f; if (fabsf(d) < 1) { z = 0.19f * powf(1 - fabsf(d * d * d), 0.35f); *db = -13; } break; }
    case O_ROV: MX(boxz(u, v, 0, 0.27f, 0.23f, 0.02f, 0.25f)); MX(boxz(u, v, 0, -0.27f, 0.23f, 0.02f, 0.25f)); MX(boxz(u, v, 0, 0.13f, 0.15f, 0.085f, 0.24f)); MX(boxz(u, v, 0, -0.13f, 0.15f, 0.085f, 0.24f));
        MX(bar(fabsf(v), 0.06f, 0.13f) > 0 && fabsf(u) < 0.2f ? bar(fabsf(v), 0.06f, 0.13f) : -1);
        for (int k = 0; k < 4; k++) MX(ring(u - (k & 1 ? 0.17f : -0.17f), v - (k & 2 ? 0.2f : -0.2f), 0.045f, 0.012f, 0.2f)); *db = -7; break;
    case O_BICYCLE: MX(ring(u + 0.52f, v, 0.33f, 0.022f, 0.05f)); MX(ring(u - 0.52f, v, 0.33f, 0.022f, 0.05f)); MX(bar(seg(u, v, -0.52f, 0, -0.08f, -0.02f), 0.018f, 0.10f)); MX(bar(seg(u, v, -0.08f, -0.02f, 0.36f, 0.42f), 0.022f, 0.12f));
        MX(bar(seg(u, v, -0.08f, -0.02f, -0.24f, 0.46f), 0.022f, 0.12f)); MX(bar(seg(u, v, -0.24f, 0.42f, 0.36f, 0.42f), 0.022f, 0.12f)); MX(bar(seg(u, v, -0.52f, 0, -0.24f, 0.42f), 0.016f, 0.10f)); MX(bar(seg(u, v, 0.52f, 0, 0.33f, 0.56f), 0.02f, 0.12f));
        MX(bar(seg(u, v, 0.33f, 0.58f, 0.46f, 0.62f), 0.02f, 0.30f)); MX(boxz(u, v, -0.27f, 0.52f, 0.13f, 0.05f, 0.16f)); MX(hypotf(u + 0.08f, v + 0.02f) < 0.10f ? 0.10f : -1); *db = -6; break;
    case O_WHEEL: MX(ring(u, v, 0.30f, 0.05f, 0.05f)); MX(hypotf(u, v) < 0.07f ? 0.13f : -1); for (int k = 0; k < 5; k++) MX(bar(seg(u, v, 0, 0, 0.28f * cosf(k * 1.2566f), 0.28f * sinf(k * 1.2566f)), 0.024f, 0.05f)); *db = -7; break;
    case O_BARREL: if (fabsf(u) < 0.44f) { MX(bar(fabsf(v), 0.29f, 0.22f)); if (z > 0 && (fabsf(fabsf(u) - 0.15f) < 0.02f || fabsf(u) > 0.42f)) z += 0.015f; } *db = -6; break;
    case O_POT: { float e = fmaxf(fabsf(u) / 0.45f, fabsf(v) / 0.28f); if (e < 1) { int gx = (int)floorf((u + 10) / 0.1f), gy = (int)floorf((v + 10) / 0.1f); float fu = (u + 10) / 0.1f - gx, fv = (v + 10) / 0.1f - gy; if (e > 0.9f || fu < 0.3f || fv < 0.3f) z = 0.36f * (e > 0.9f ? 1 : 0.94f); } *db = e > 0.9f ? -7 : -14; break; }
    case O_ANCHOR: MX(bar(seg(u, v, -0.55f, 0, 0.45f, 0), 0.04f, 0.06f)); MX(bar(seg(u, v, 0.45f, 0, 0.18f, 0.34f), 0.04f, 0.08f)); MX(bar(seg(u, v, 0.45f, 0, 0.18f, -0.34f), 0.04f, 0.08f)); MX(bar(seg(u, v, 0.18f, 0.34f, 0.30f, 0.30f), 0.07f, 0.08f)); MX(bar(seg(u, v, 0.18f, -0.34f, 0.30f, -0.30f), 0.07f, 0.08f)); MX(ring(u + 0.60f, v, 0.06f, 0.02f, 0.04f)); MX(bar(seg(u, v, -0.42f, 0.28f, -0.42f, -0.28f), 0.03f, 0.10f)); *db = -5; break;
    case O_BLOCK: MX(boxz(u, v, 0, 0, 0.30f, 0.30f, 0.36f)); MX(ring(u, v, 0.05f, 0.012f, 0.40f)); *db = -10; break;
    case O_PIPE: if (fabsf(u) < 1.6f) MX(bar(fabsf(v), 0.11f, 0.08f)); *db = -7; break;
    case O_DINGHY: { float t = u / 1.45f; if (fabsf(t) < 1) { float w = 0.62f * (t > 0 ? sqrtf(1 - t * t * t) : 1 - 0.18f * t * t), e = fabsf(v) / w; if (e < 1) { z = 0.10f; if (e > 0.86f || t < -0.95f) z = 0.46f; for (int k = -1; k < 2; k++) if (fabsf(u - 0.55f * k) < 0.12f) z = fmaxf(z, 0.34f); } } *db = -9; break; }
    case O_BOULDER: { float q = (u * u / 0.36f + v * v / 0.22f); if (q < 1) z = 0.42f * powf(1 - q, 0.42f); *db = -12; break; }
    case O_CHAIN: { float w = 0.35f * sinf(u * 2.1f) + 0.1f * sinf(u * 5.3f + 1); if (fabsf(u) < 2.0f) { float k = (u + 9) / 0.09f; k -= floorf(k); MX(bar(fabsf(v - w), 0.035f + 0.015f * (k < 0.5f), 0.03f)); } *db = -6; break; }
    }
    return z;
}
static const float OBJ_R[O_COUNT] = {0, 0.36f, 0.42f, 1.0f, 0.37f, 0.56f, 0.56f, 0.72f, 0.46f, 1.65f, 1.62f, 0.7f, 2.1f};
API float sw_object_radius(int t) { return t > 0 && t < O_COUNT ? OBJ_R[t] : 0; }
API void sw_object(int t, float x0, float y0, float yaw, float scale, float buried, int id) { // buried: share of its height under the sediment
    if (t <= 0 || t >= O_COUNT) return;
    float res = W.res, c = cosf(yaw), s = sinf(yaw); int m = (int)(OBJ_R[t] * scale / res) + 2, xi = (int)(x0 / res), yi = (int)(y0 / res);
    float base = 0; int nb = 0; // the object rests on the mean seabed under it
    for (int y = yi - m / 2; y <= yi + m / 2; y += 2) for (int x = xi - m / 2; x <= xi + m / 2; x += 2) if (x >= 0 && y >= 0 && x < W.nx && y < W.ny) { base += W.h[(size_t)y * W.nx + x]; nb++; }
    if (!nb) return;
    base /= nb;
    for (int y = yi - m; y <= yi + m; y++) for (int x = xi - m; x <= xi + m; x++) {
        if (x < 0 || y < 0 || x >= W.nx || y >= W.ny) continue;
        float dx = ((x + 0.5f) * res - x0) / scale, dy = ((y + 0.5f) * res - y0) / scale, best = -1, bdb = 0;
        for (int k = 0; k < 4; k++) { float ox = (k & 1 ? 0.25f : -0.25f) * res / scale, oy = (k & 2 ? 0.25f : -0.25f) * res / scale, db, z = shape(t, c * (dx + ox) + s * (dy + oy), -s * (dx + ox) + c * (dy + oy), &db); if (z > best) { best = z; bdb = db; } }
        if (best <= 0) continue;
        size_t i = (size_t)y * W.nx + x; float z = base + best * scale * (1 - buried); if (z > W.h[i]) { W.h[i] = z; W.mu[i] = (uint8_t)clampf(DB2U(bdb), 0, 255); W.lab[i] = 100 + id; }
    }
}
// paint a patch made elsewhere (a multibeam map, or the learned seabed): heights in m and dB offsets, bilinear, with a soft border
API void sw_paste(const float *hh, const float *db, int n, int m, float pres, float x0, float y0, float gain_h, float gain_db, int replace) {
    for (int y = 0; y < W.ny; y++) for (int x = 0; x < W.nx; x++) {
        float u = (x * W.res - x0) / pres, v = (y * W.res - y0) / pres; if (u < 0 || v < 0 || u >= n - 1.001f || v >= m - 1.001f) continue;
        int i = (int)u, j = (int)v; float a = u - i, b = v - j; size_t k = (size_t)j * n + i, q = (size_t)y * W.nx + x;
#define BL(F) ((F[k] * (1 - a) + F[k + 1] * a) * (1 - b) + (F[k + n] * (1 - a) + F[k + n + 1] * a) * b)
        if (hh) { float z = gain_h * BL(hh); W.h[q] = replace ? z : W.h[q] + z; }
        if (db) { float d = gain_db * BL(db); if (replace) W.mu[q] = (uint8_t)clampf(DB2U(d), 0, 255); else mu_add(q, d); }
    }
}

// what is really there, in the frame of a keyframe picture (20 cm cells): height above the flat plane z0, backscatter dB, main label
API void sw_truth(float x0, float y0, float a, float z0, float *oh, float *om, uint8_t *ol) {
    float c = cosf(a), s = sinf(a);
    for (int i = 0; i < 56; i++) for (int j = 0; j < 104; j++) {
        float sh = 0, sm = 0; int n = 0; uint8_t lab = 0;
        for (int p = 0; p < 16; p++) { float gx = (i + ((p & 3) + 0.5f) / 4) * 0.2f, gy = (j + ((p >> 2) + 0.5f) / 4) * 0.2f - 10.4f; int x = (int)((x0 + c * gx - s * gy) / W.res), y = (int)((y0 + s * gx + c * gy) / W.res); if (x < 0 || y < 0 || x >= W.nx || y >= W.ny) continue; size_t o = (size_t)y * W.nx + x; sh += W.h[o]; sm += powf(10, U2DB(W.mu[o]) / 10); if (W.lab[o] > lab) lab = W.lab[o]; n++; }
        int o = i * 104 + j; oh[o] = n ? sh / n - z0 : 0; om[o] = n ? 10 * log10f(sm / n) : -99; ol[o] = lab;
    }
}
