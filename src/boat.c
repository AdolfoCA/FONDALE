// The vehicle: a boat at the surface, or an AUV that also goes up and down. It follows the drawn path, rolls with the waves, and carries an imperfect IMU. 50 steps a second.
#include "slam.h"
#define BDT 0.02f
static float *TR; static int nt, cap; // per step: t x y z yaw pitch roll | gyro increment, measured pitch, measured roll
API float *sw_track(void) { return TR; }
static uint32_t gs; static float gau(void) { gs++; float u = sw_u01(gs, 3, 41) + 1e-7f, v = sw_u01(gs, 4, 41); return sqrtf(-2 * logf(u)) * cosf(6.2831853f * v); }
// how: 0 a boat at the surface, 1 an AUV that keeps so many metres over the bed and over what stands on it, 2 an AUV with a height of its own at every way point (z, in the frame of the world). top: where the surface is
static int dhow; static float dkeep, dtop, *dz, *over; static int dn, ox, oy;
#define OC 0.5f
API void sw_dive(int how, float keep, float top, const float *z, int n) { dhow = how; dkeep = keep; dtop = top; dn = how == 2 ? n : 0; if (dn) { dz = realloc(dz, 4 * (size_t)dn); memcpy(dz, z, 4 * (size_t)dn); } }
static float ground(float x, float y, float a) { float m = -1e9f; for (float d = 0; d < 2.6f; d += 0.5f) { int i = (int)((x + d * cosf(a)) / OC), j = (int)((y + d * sinf(a)) / OC); i = i < 0 ? 0 : i >= ox ? ox - 1 : i; j = j < 0 ? 0 : j >= oy ? oy - 1 : j; m = fmaxf(m, over[j * ox + i]); } return m; }   // the highest point from here to 2.5 m ahead
// xy: way points; depth: height of the sonar above the mean seabed; waves 0..1; err: 1 = a typical calibrated IMU and mount, 0 = perfect
API int sw_boat(const float *xy, int n, float speed, float depth, float waves, float err, uint32_t seed, float maxt) {
    gs = seed * 7919u; if (n < 2) return 0;
    float am[4][3], fr[4][3], ph[4][3]; for (int a = 0; a < 4; a++) for (int k = 0; k < 3; k++) { am[a][k] = 0.4f + 0.6f * sw_u01(a, k, seed + 5); fr[a][k] = (0.35f + 0.28f * k + 0.2f * sw_u01(a, k, seed + 6)) * 6.2832f; ph[a][k] = 6.2832f * sw_u01(a, k, seed + 7); }
    float bias = err * 0.010f * D2R * gau(), bp = err * 0.25f * D2R * gau(), br = err * 0.25f * D2R * gau(), mount = err * 0.40f * D2R * gau(), cur = 0.04f * gau(), curd = 6.2832f * sw_u01(1, 9, seed);
    if (dhow) { ox = (int)(W.nx * W.res / OC) + 1; oy = (int)(W.ny * W.res / OC) + 1; over = realloc(over, 4 * (size_t)ox * oy); for (int i = 0; i < ox * oy; i++) over[i] = -1e9f; for (int j = 0; j < W.ny; j++) for (int i = 0; i < W.nx; i++) { float *o = over + (int)(j * W.res / OC) * ox + (int)(i * W.res / OC), h = W.h[(size_t)j * W.nx + i]; if (h > *o) *o = h; } sw_things_top(over, ox, oy, OC); }
    float yaw = atan2f(xy[3] - xy[1], xy[2] - xy[0]), x = xy[0], y = xy[1], zz = -1e9f, uz = 0, r = 0, u = speed; int sg = 0; nt = 0; float t = 0, py = 0; int first = 1; float seglen = 0, along = 0;
    while (t < maxt) {
        // the point 1.6 m further along the way points
        for (;;) { float dx = xy[2 * sg + 2] - xy[2 * sg], dy = xy[2 * sg + 3] - xy[2 * sg + 1]; seglen = hypotf(dx, dy) + 1e-6f; along = ((x - xy[2 * sg]) * dx + (y - xy[2 * sg + 1]) * dy) / seglen; if (sg < n - 2 && (along > seglen - 0.35f || hypotf(x - xy[2 * sg + 2], y - xy[2 * sg + 3]) < 1.3f)) sg++; else break; }
        if (sg == n - 2 && along > seglen - 0.05f) break;
        float want = fmaxf(along, 0) + 1.6f, tx, ty; int q = sg; float len = seglen; while (want > len && q < n - 2) { want -= len; q++; len = hypotf(xy[2 * q + 2] - xy[2 * q], xy[2 * q + 3] - xy[2 * q + 1]) + 1e-6f; }
        tx = xy[2 * q] + (xy[2 * q + 2] - xy[2 * q]) * want / len; ty = xy[2 * q + 1] + (xy[2 * q + 3] - xy[2 * q + 1]) * want / len;
        float e = wrapa(atan2f(ty - y, tx - x) - yaw), rc = 1.6f * e, lim = 0.55f; rc = rc > lim ? lim : rc < -lim ? -lim : rc; r += (rc - r) * BDT / 0.35f;
        float ce = cosf(e), uc = speed * (ce > 0.3f ? ce : 0.3f); u += (uc - u) * BDT / 0.8f; yaw = wrapa(yaw + r * BDT);
        x += (u * cosf(yaw) + cur * cosf(curd)) * BDT; y += (u * sinf(yaw) + cur * sinf(curd)) * BDT;
        float w[4] = {0, 0, 0, 0}; for (int a = 0; a < 4; a++) for (int k = 0; k < 3; k++) w[a] += am[a][k] * sinf(fr[a][k] * t + ph[a][k]) / 1.4f;
        if (dhow) {      // heave: at most 0.35 m/s, never into the bed and never out of the water
            float g = ground(x, y, yaw), a = along < 0 ? 0 : along > seglen ? 1 : along / seglen, to = dhow == 1 ? g + dkeep : dz[sg < dn ? sg : dn - 1] + a * (dz[sg + 1 < dn ? sg + 1 : dn - 1] - dz[sg < dn ? sg : dn - 1]); to = fmaxf(to, g + 0.8f); to = fminf(to, dtop - 0.3f); if (zz < -1e8f) zz = to;
            float v = 0.8f * (to - zz); v = v > 0.35f ? 0.35f : v < -0.35f ? -0.35f : v; uz += (v - uz) * BDT / 0.6f; zz += uz * BDT;
        }
        float calm = dhow ? waves * expf(-1.2f * fmaxf(dtop - zz, 0)) : waves;      // waves of about 5 m length die away below the surface
        float roll = calm * 6 * D2R * w[0] + 0.02f * r, pitch = calm * 4.5f * D2R * w[1], z = (dhow ? zz : depth) + calm * 0.10f * w[2], yy = yaw + calm * 1.5f * D2R * w[3];
        if (nt >= cap) { cap = cap ? cap * 2 : 8192; TR = realloc(TR, (size_t)cap * 40); }
        float *o = TR + 10 * nt++; o[0] = t; o[1] = x; o[2] = y; o[3] = z; o[4] = yy; o[5] = pitch + mount; o[6] = roll;
        o[7] = first ? 0 : wrapa(yy - py) + (bias + err * 0.02f * D2R * gau()) * BDT; o[8] = pitch + bp + err * 0.08f * D2R * gau(); o[9] = roll + br + err * 0.08f * D2R * gau(); py = yy; first = 0; t += BDT;
    }
    return nt;
}
