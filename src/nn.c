// Small convolution networks, enough for the imagination, the object finder and the seabed painter.
#include "slam.h"
#include "nn.h"
// 3x3 convolution with zero border, stride 1 or 2; planes stored one after another
void conv3(const float *in, int ci, int h, int w, const float *k, const float *bias, float *out, int co, int st) {
    int H = (h + st - 1) / st, Wd = (w + st - 1) / st, pw = w + 2; static float *pad; static size_t cap; size_t need = (size_t)ci * (h + 2) * pw; if (need > cap) { free(pad); pad = malloc(4 * need); cap = need; }
    memset(pad, 0, 4 * need); for (int c = 0; c < ci; c++) for (int y = 0; y < h; y++) memcpy(pad + ((size_t)c * (h + 2) + y + 1) * pw + 1, in + ((size_t)c * h + y) * w, 4 * w);
    for (int o = 0; o < co; o++) {
        float *d0 = out + (size_t)o * H * Wd; for (int i = 0; i < H * Wd; i++) d0[i] = bias ? bias[o] : 0;
        for (int c = 0; c < ci; c += 2) {
            const float *a = k + ((size_t)o * ci + c) * 9, *b = c + 1 < ci ? a + 9 : 0;
            for (int y = 0; y < H; y++) {
                float *d = d0 + y * Wd; const float *p = pad + ((size_t)c * (h + 2) + y * st) * pw, *q = p + pw, *r = q + pw;
                if (b) { const float *P = p + (size_t)(h + 2) * pw, *Q = P + pw, *R = Q + pw;
                    if (st == 1) for (int x = 0; x < Wd; x++) d[x] += a[0] * p[x] + a[1] * p[x + 1] + a[2] * p[x + 2] + a[3] * q[x] + a[4] * q[x + 1] + a[5] * q[x + 2] + a[6] * r[x] + a[7] * r[x + 1] + a[8] * r[x + 2] + b[0] * P[x] + b[1] * P[x + 1] + b[2] * P[x + 2] + b[3] * Q[x] + b[4] * Q[x + 1] + b[5] * Q[x + 2] + b[6] * R[x] + b[7] * R[x + 1] + b[8] * R[x + 2];
                    else for (int x = 0; x < Wd; x++) { int u = 2 * x; d[x] += a[0] * p[u] + a[1] * p[u + 1] + a[2] * p[u + 2] + a[3] * q[u] + a[4] * q[u + 1] + a[5] * q[u + 2] + a[6] * r[u] + a[7] * r[u + 1] + a[8] * r[u + 2] + b[0] * P[u] + b[1] * P[u + 1] + b[2] * P[u + 2] + b[3] * Q[u] + b[4] * Q[u + 1] + b[5] * Q[u + 2] + b[6] * R[u] + b[7] * R[u + 1] + b[8] * R[u + 2]; }
                } else for (int x = 0; x < Wd; x++) { int u = st * x; d[x] += a[0] * p[u] + a[1] * p[u + 1] + a[2] * p[u + 2] + a[3] * q[u] + a[4] * q[u + 1] + a[5] * q[u + 2] + a[6] * r[u] + a[7] * r[u + 1] + a[8] * r[u + 2]; }
            }
        }
    }
}
void conv1(const float *in, int ci, int n, const float *k, const float *bias, float *out, int co) { for (int o = 0; o < co; o++) { float *d = out + (size_t)o * n; for (int i = 0; i < n; i++) d[i] = bias[o]; for (int c = 0; c < ci; c++) { float a = k[o * ci + c]; const float *s = in + (size_t)c * n; for (int i = 0; i < n; i++) d[i] += a * s[i]; } } }
void relu(float *a, size_t n) { for (size_t i = 0; i < n; i++) a[i] = a[i] > 0 ? a[i] : 0; }
void upsample2(const float *in, int c, int h, int w, float *out) { for (int k = 0; k < c; k++) for (int y = 0; y < 2 * h; y++) { const float *s = in + ((size_t)k * h + (y >> 1)) * w; float *d = out + ((size_t)k * 2 * h + y) * 2 * w; for (int x = 0; x < w; x++) d[2 * x] = d[2 * x + 1] = s[x]; } }
static float *WT[8]; static int WN[8];
// weights arrive as 16-bit floats, in the order the network uses them
API float *sw_weights(int slot, const uint16_t *half, int n) {
    free(WT[slot]); WT[slot] = malloc(4 * (size_t)n); WN[slot] = n;
    for (int i = 0; i < n; i++) { uint32_t h = half[i], s = (h & 0x8000u) << 16, e = (h >> 10) & 31, m = h & 1023, b; if (e == 0) { float v = m * 5.9604645e-8f; memcpy(&b, &v, 4); b |= s; } else b = s | ((e + 112) << 23) | (m << 13); memcpy(&WT[slot][i], &b, 4); }
    return WT[slot];
}
const float *weights(int slot) { return WT[slot]; }
