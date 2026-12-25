// One ping of a forward-looking sonar. Every 2.5 cm of seabed is a scatterer that stays where it is (up to 16 of them when the
// sonar resolves less than that); its echo is a wave with its own delay, so speckle, shadows, layover and the first seabed
// return all come out of the geometry.
#include "sw.h"
#include "sonar.h"

Sonar S = {.khz = 900, .c = 1500, .bubz = 0.5f};
static float *AR, *AI, *BR, *BI, *HZ, *OUT, MUA[256], COS[2048], ELV[1024], GAU[65536], THRU[256]; static uint8_t *LV; static int leafy, LVK;
static int ready;
static uint64_t rs = 88172645463325252ull;
static inline uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (uint32_t)(rs >> 24); }
#define NAZ 368
#define AZ0 (-110 * D2R)
#define DAZ (220.f / (NAZ - 1) * D2R)
#define HSTEP 0.05f
#define GRAINS 3.f
#define NSL 128                 // steps of slope of the rays through the plants, from SL0 (steep, down) by DSL
#define SL0 -2.2f
#define DSL (2.6f / NSL)

// TN: the height of the middle beam over the height of every beam, 1 for a row of elements. A long wave spreads more, so an array that steers by frequency hears the bed earlier at its outer
// edge, where the note is low, than at its inner edge
static int THINGS;                      // something of any shape is in view: ask whether it hides a small face or a mote
static float TN[4096 + 128];
// Two-way pattern of the vertical aperture, whose one-way half power lies at +-vh. SHADE: how evenly the aperture works from middle to end: 1 evenly, with side lobes 13 dB down
// each way, so that the ground close to the boat shines through them; 0.5 fading out at its ends, with hardly any
// What a strong echo leaks into the other frequencies of its array, and so into its other beams: side dB at 5 degrees from it, falling with the square of the angle. In blocks of about a degree
static float LKE[160][4096], LKL[160][4096]; static int LKN, LKA[160]; static float LKW;
static float SHADE = 0.5f, SKIRT = 0, FADE = 1, ELMIN = 0.003f; // SKIRT: what a real aperture, whose elements are never quite equal, still hears beside its beam: two ways, share of the middle, at 15 degrees from it, and FADE dB less with every degree
static double lobe(double u) { const double q = (1 - SHADE) / (2 * SHADE), p = 3.14159265358979; double s = 0; for (int k = -1; k <= 1; k++) { const double x = p * (u - k); s += (k ? q : 1) * (fabs(x) < 1e-6 ? 1 : sin(x) / x); } return s; }
static void beam_height(void) { double a = 0.3, b = 0.9; for (int i = 0; i < 40; i++) { const double m = 0.5 * (a + b); if (lobe(m) > 0.70710678) a = m; else b = m; } for (int i = 0; i < 1024; i++) { const double v = lobe(a * (i - 511.5) / 511.5 / sin(S.vh)); const float off = fabsf(asinf((i - 511.5f) / 511.5f)) / D2R; ELV[i] = (float)(v * v) + SKIRT * powf(10, -0.1f * FADE * fmaxf(off - 15, 0)); } }
static float FOLLOW = 0.5f;   // how far the height of the beam follows the wave: 0 not at all, 1 as a plain stave does
API void sw_shade(float even, float skirt_db, float follow, float fade) { FADE = fade; FOLLOW = follow; SHADE = even < 0.5f ? 0.5f : even > 1 ? 1 : even; SKIRT = skirt_db > -90 ? powf(10, 0.1f * skirt_db) : 0; ELMIN = SKIRT > 0 ? fminf(1e-4f * SKIRT / 0.03f + 1e-6f, 0.003f) : 0.003f; if (S.vh > 0) beam_height(); }
float sw_elmin(void) { return ELMIN; }
API void sw_sonar(float khz, float fov_deg, float vbeam_deg, float tilt_deg, int nb, int nr, float r0, float r1, float hbw_deg, float pulse_m, float absorb_db, float snr_db, float side_db) {
    if (!ready) {
        for (int i = 0; i < 256; i++) MUA[i] = powf(10, U2DB(i) / 20);
        for (int i = 0; i < 2048; i++) COS[i] = cosf(i * 6.28318531f / 2048);
        for (int i = 0; i < 65536; i++) { float u = sw_u01(i, 1, 9) + 1e-7f, v = sw_u01(i, 2, 9); GAU[i] = sqrtf(-2 * logf(u)) * cosf(6.28318531f * v); }
        for (int i = 0; i < 256; i++) THRU[i] = expf(-i / 40.f); ready = 1;
    }
    S.khz = khz; S.fov = fov_deg * D2R; S.vh = 0.5f * vbeam_deg * D2R; S.tilt = tilt_deg * D2R; S.nb = nb; S.nr = nr; S.r0 = r0; S.r1 = r1;
    S.dr = (r1 - r0) / nr; S.db = S.fov / (nb - 1); S.hbw = hbw_deg * D2R; S.pulse = pulse_m; S.absorb = absorb_db; S.snr = snr_db; S.side = side_db;
    size_t n = (size_t)(nb + 2 * PADB) * (nr + 2 * PADR);
    free(AR); free(AI); free(BR); free(BI); free(HZ); free(OUT); free(LV); LV = 0;
    AR = malloc(4 * n); AI = malloc(4 * n); BR = malloc(4 * n); BI = malloc(4 * n); OUT = malloc((size_t)4 * nb * nr); HZ = malloc(4 * NAZ * (size_t)(r1 / HSTEP + 4));
    beam_height();
}
// The receiver. sect 0: one row of elements, whose noise has the grain of the beam; common: dB by which noise that all elements share stands out
// straight ahead. sect > 0: arrays side by side, sect degrees each, that look into every direction with another frequency: band is the part of the middle
// frequency by which it falls from the inner to the outer edge of an array. Their noise changes within grain degrees, but for the share common, which has the grain of the beam, and is seam dB louder at the inner
// edge, fading over seamw degrees; off: dB of each array, from the left
API void sw_array(float sect, float seam, float seamw, float grain, float common, float band, const float *off) { S.sect = sect * D2R; S.seam = powf(10, seam / 10) - 1; S.seamw = seamw * D2R; S.grain = grain * D2R; S.common = common; S.band = band; for (int i = 0; i < 8; i++) S.off[i] = off ? powf(10, off[i] / 10) : 1; }
API float *sw_out(void) { return OUT; }
// A beam has shoulders: a share of its height belongs to a second one, so many times wider. Seen on single bright dots of real pings, which are wider at -10 dB than a bell of the same width at -3 dB
static float SHARE = 0, WIDER = 2.5f; API void sw_beam(float share, float wider) { SHARE = share; WIDER = wider; }
API void sw_seed(uint32_t s) { rs = 88172645463325252ull ^ ((uint64_t)s * 0x9E3779B97F4A7C15ull); for (int i = 0; i < 8; i++) rnd(); }
static inline uint32_t mix_(uint32_t h) { h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; h *= 0x297A2D39u; return h ^ (h >> 15); }
static inline float atan_(float t) { float q = t * t; return t * (0.99997726f + q * (-0.33262347f + q * (0.19354346f + q * (-0.11643287f + q * (0.05265332f + q * -0.01172120f))))); }
static inline float atan2pos(float y, float x) { float a = fabsf(y); if (a <= x) return atan_(y / x); float r = 1.57079633f - atan_(x / a); return y < 0 ? -r : r; } // x > 0
void sw_rot(float yaw, float pitch, float roll, float tilt, float M[9]) { // sonar axes (ahead, left, up) in world axes; positive pitch and tilt look down
    float cy = cosf(yaw), sy = sinf(yaw), cp = cosf(pitch), sp = sinf(pitch), cr = cosf(roll), sr = sinf(roll), ct = cosf(tilt), st = sinf(tilt);
    float A[9] = {cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr, sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr, -sp, cp * sr, cp * cr};
    for (int i = 0; i < 3; i++) { M[3 * i] = A[3 * i] * ct - A[3 * i + 2] * st; M[3 * i + 1] = A[3 * i + 1]; M[3 * i + 2] = A[3 * i] * st + A[3 * i + 2] * ct; }
}

// The water. haze and bubbles: echo of a cubic metre in dB, the bubbles right under the surface and thinning out over bubz metres;
// num: drifting things (fish, leaves, clumps of bubbles) per cubic metre, each with an echo of about ts dB
#define KEEL 0.4f
API void sw_water(float haze, float bub, float bubz, float num, float ts, uint32_t seed) { S.haze = haze > -150 ? powf(10, haze / 10) : 0;   // at 900 kHz
     S.bub = bub > -150 ? powf(10, bub / 10) : 0; S.bubz = bubz; S.num = num; S.ts = ts; S.wseed = seed; }
// things in the water grow fewer away from the bed: to a third every `layer` metres (0: the same everywhere); tsd: how much their echoes differ, dB
static float LAYER = 0, TSD = 7; API void sw_motes(float layer, float tsd) { LAYER = layer; TSD = tsd; }
API void sw_murk(float w, uint32_t seed) { sw_motes(1.8f, 5); if (w <= 0) sw_water(-200, -200, 0.5f, 0, 0, seed); else sw_water(-101 + 30 * w, -100 + 48 * w, 0.5f, 360 * w * sqrtf(w), -108 + 14 * w, seed); }   // one number, 0 clear to 1 very murky; 0.3 is the harbour water of a September day, as measured at 900 kHz and 2.25 MHz. Levels hold at 900 kHz
API void sw_time(float t) { S.t = t; }
// adds to every bin, before beam and pulse are formed, what comes back from anything but the seabed in view
static void water(float sx, float sy, float sz, float yaw, const float *M, int nh) {
    enum { NP = 24, NE = 29 }; const int nb = S.nb, nr = S.nr, stride = nr + 2 * PADR, nq = (int)(S.r1 * 10) + 3; static float Q[NP + 1][512], sum[4096]; memset(Q, 0, sizeof Q); memset(OUT, 0, (size_t)4 * nb * nr); memset(sum, 0, sizeof sum);
    #define HOR(dx, dy) (HZ + (size_t)nh * ({ float a_ = atan2f(dy, dx) - yaw; a_ -= 6.2831853f * floorf(a_ / 6.2831853f + 0.5f); int i_ = (int)((a_ - AZ0) / DAZ + 0.5f); i_ < 0 ? 0 : i_ >= NAZ ? NAZ - 1 : i_; }))
    // haze and bubbles: echo per cubic metre times the volume of a bin, summed over the height of the beam down to the seabed
    const float fh = powf(S.khz / 900, 4), fk = powf(S.khz / 900, 0.7f), ft = powf(S.khz / 900, 2);   // grains and small animals, much smaller than the wave: echo as the fourth power of the frequency (Rayleigh). It is why the same water looks clean at 900 kHz and hazy at 2.25 MHz
    if (S.haze + S.bub > 0) for (int p = 0; p <= NP; p++) for (int e = 0; e < NE; e++) {
        float ph = ((float)p / NP - 0.5f) * S.fov, el = (e - NE / 2) * 2.5f * D2R, x = cosf(el) * cosf(ph), y = cosf(el) * sinf(ph), z = sinf(el), B = sw_elv0(z), k = B * B * cosf(el) * 2.5f * D2R;
        float dx = M[0] * x + M[1] * y + M[2] * z, dy = M[3] * x + M[4] * y + M[5] * z, dz = M[6] * x + M[7] * y + M[8] * z, h = hypotf(dx, dy) + 1e-6f; const float *H = HOR(dx, dy);
        for (int q = 1; q < nq; q++) { float R = 0.1f * q, dep = KEEL - R * dz; int ik = (int)(R * h / HSTEP) - 1; if (dep < 0 || ik >= nh || (ik >= 0 && dz / h < H[ik])) break; Q[p][q] += k * R * (S.haze * fh + S.bub * expf(-dep / S.bubz) * fk); }
    }
    // bare ground straight below sends back some 9 dB more than a rough one does, and is heard far beside the beam: a ring at a range equal to the altitude, so faint that real pings hardly show it
    const float res = W.res, st = 2 * res, rd = 0.7f * sz;
    for (float dy = -rd; dy < rd; dy += st) for (float dx = -rd; dx < rd; dx += st) {
        int x = (int)((sx + dx) / res), y = (int)((sy + dy) / res); if (x < 1 || y < 1 || x > W.nx - 2 || y > W.ny - 2) continue;
        size_t o = (size_t)y * W.nx + x; if (W.ph && W.ph[o] > 3) continue; float dz = W.h[o] - sz, gx = (W.h[o + 1] - W.h[o - 1]) / (2 * res), gy = (W.h[o + W.nx] - W.h[o - W.nx]) / (2 * res), R = sqrtf(dx * dx + dy * dy + dz * dz), ct = (gx * dx + gy * dy - dz) / (R * sqrtf(1 + gx * gx + gy * gy)), t2 = 1 / (ct * ct + 1e-6f) - 1;
        if (ct <= 0 || t2 > 0.4f) continue; float px = M[0] * dx + M[3] * dy + M[6] * dz, py = M[1] * dx + M[4] * dy + M[7] * dz, m = MUA[W.mu[o]]; if (px <= 0) continue;
        int b = (int)((atan2pos(py, px) + 0.5f * S.fov) / S.db + 0.5f), r = (int)((R - S.r0) / S.dr); if (b < 0 || b >= nb || r < 0 || r >= nr) continue; const float B = sw_elv((M[2] * dx + M[5] * dy + M[8] * dz) / R, b + PADB); OUT[(size_t)b * nr + r] += 8 * m * m * expf(-t2 / 0.08f) * B * B * st * st / (R * R * R * R);
    }
    LKN = 0; if (S.sect > 0) { LKN = (int)ceilf(S.fov / D2R); if (LKN > 160) LKN = 160; LKW = S.fov / LKN; memset(LKE, 0, sizeof LKE); memset(LKL, 0, sizeof LKL); }
    for (int b = 0; b < nb; b++) { const float *s = AR + (size_t)(b + PADB) * stride, *t = AI + (size_t)(b + PADB) * stride; int j = LKN ? (int)((b + 0.5f) * S.db / LKW) : 0; if (LKN && j > LKN - 1) j = LKN - 1; float *u = LKN ? LKE[j] : sum; for (int r = 0; r < stride; r++) u[r] += s[r] * s[r] + t[r] * t[r]; }
    if (LKN) {
        for (int j = 0; j < LKN; j++) { const float th = (j + 0.5f) * LKW - 0.5f * S.fov; LKA[j] = (int)floorf(th / S.sect); }
        const float K = 0.5f * powf(10, 0.1f * S.side) * 26;
        for (int j = 0; j < LKN; j++) for (int i = 0; i < LKN; i++) if (i != j && LKA[i] == LKA[j]) { const float d = (i - j) * LKW / D2R, k = K / (1 + d * d); const float *e = LKE[i]; float *l = LKL[j]; for (int r = 0; r < stride; r++) l[r] += k * e[r]; }
    }
    // things that drift: the same ones from ping to ping, each swimming about its own spot
    const float kt = 2 * S.khz * 1000 / S.c, ux = 0.05f * S.t, uy = 0.03f * S.t, top = sz + KEEL;
    if (S.num > 0) for (int gz = 0; gz < top; gz++) for (int gy = (int)floorf(sy - S.r1 - uy); gy < sy + S.r1 - uy; gy++) for (int gx = (int)floorf(sx - S.r1 - ux); gx < sx + S.r1 - ux; gx++) {
        uint32_t h = sw_hash(gx, gy, S.wseed + 7919u * gz); int n = (int)S.num; n += (h & 65535) < 65536 * (S.num - n);
        for (int k = 0; k < n; k++) {
            h = mix_(h + 0x9E3779B9u * (k + 1)); uint32_t q = mix_(h ^ 0x5BD1E995u); float u = (h & 1023) / 1024.f, v = (h >> 10 & 1023) / 1024.f, w = (h >> 20) / 4096.f, a = 6.2832f * v + 0.45f * S.t, c = 6.2832f * u + 0.37f * S.t;
            float dx = gx + u + ux + 0.3f * sinf(a) - sx, dy = gy + v + uy + 0.3f * sinf(c) - sy, z = gz + w + 0.1f * sinf(a + c), dz = z - sz, px = M[0] * dx + M[3] * dy + M[6] * dz, r = sqrtf(dx * dx + dy * dy + dz * dz), rho = hypotf(dx, dy) + 1e-6f; if (px <= 0 || r >= S.r1 || r < S.r0 || z > top) continue;
            if (LAYER > 0) { int x_ = (int)((sx + dx) / res), y_ = (int)((sy + dy) / res); float b_ = x_ < 0 || y_ < 0 || x_ >= W.nx || y_ >= W.ny ? 0 : W.h[(size_t)y_ * W.nx + x_]; if (((q >> 4) & 4095) > 4096 * expf((b_ - z) / LAYER)) continue; }
            int b = (int)((atan2pos(M[1] * dx + M[4] * dy + M[7] * dz, px) + 0.5f * S.fov) / S.db + 0.5f), ik = (int)(rho / HSTEP) - 1; if (b < 0 || b >= nb) continue; const float B = sw_elv((M[2] * dx + M[5] * dy + M[8] * dz) / r, b + PADB); if (B < 0.02f || (ik >= 0 && dz / rho < HOR(dx, dy)[ik]) || (THINGS && sw_things_hide(cosf(yaw) * dx + sinf(yaw) * dy, -sinf(yaw) * dx + cosf(yaw) * dy, dz, 0.02f))) continue;
            float A = ft * powf(10, (S.ts + TSD * GAU[q & 65535]) / 20) * B / (r * r), f = r * kt + (q >> 16) / 65536.f; int ip = (int)((f - (int)f) * 2048) & 2047; size_t o = (size_t)(b + PADB) * stride + PADR + (int)((r - S.r0) / S.dr); AR[o] += A * COS[ip]; AI[o] += A * COS[(ip + 1536) & 2047];
        }
    }
    // all that is random from one ping to the next: the water and the side lobes of the row
    const float sl = 0.5f * powf(10, S.side / 10) / nb;
    for (int b = -PADB; b < nb + PADB; b++) {
        float *s = AR + (size_t)(b + PADB) * stride, *t = AI + (size_t)(b + PADB) * stride, pf = fminf(fmaxf((b + 0.5f) / nb, 0), 0.9999f) * NP; const float *O = OUT + (size_t)(b < 0 ? 0 : b >= nb ? nb - 1 : b) * nr; int p = (int)pf; pf -= p; uint32_t g = rnd() & 65535, g2 = rnd() & 65535, st1 = (rnd() & 1023) * 2 + 1;
        for (int r = 0; r < stride; r++) {
            float R = S.r0 + (r - PADR + 0.5f) * S.dr, qf = R * 10; int q = (int)qf, c = r - PADR < 0 ? 0 : r - PADR >= nr ? nr - 1 : r - PADR; qf -= q;
            float v = (Q[p][q] * (1 - qf) + Q[p][q + 1] * qf) * (1 - pf) + (Q[p + 1][q] * (1 - qf) + Q[p + 1][q + 1] * qf) * pf, k = sqrtf(0.5f * (v / TN[b + PADB] * S.db * S.dr / (R * R * R) + sl * sum[r] + O[c]));
            s[r] += k * GAU[(g + r * st1) & 65535]; t[r] += k * GAU[(g2 + r * st1) & 65535];
        }
    }
}

// the receiver's own noise, snr dB below a -24 dB seabed at 30 deg grazing, 8 m; eb: energy of the beam shape. One row of elements: added before the beams
// are formed, so it has their grain, with what all elements share landing on the beam straight ahead. Arrays side by side: added after
// Arrays that steer by frequency: the frequency of beam b over the middle one. It falls from the inner to the outer edge of each array
static inline float tone(int b) { const float a = fabsf((b + 0.5f) * S.db - 0.5f * S.fov) / S.sect; return S.sect > 0 ? 1 + S.band * (0.5f - (a - (int)a)) : 1; }
#define LEVEL 5.f   // metres at which such a sonar has levelled its beams, as measured
#define RIM 0.03f
// part 0: before the beams are formed: a row of elements, or the share COMMON of the noise of frequency-steered arrays, which has the grain of their beam. part 1: after: the rest and the rays, finer
static void receiver(float *X, float *Y, int stride, float eb, int part) {
    const int row = S.sect <= 0, half = row ? 0 : (int)ceilf(0.5f * S.fov / S.sect - 0.1f); const float nref = 0.5f * powf(10, -S.snr / 10) * 0.25f * 3.98e-3f / (512 * powf(10, 0.2f * S.absorb * 8)) * S.db * S.dr, rho = !part || S.grain <= 0 ? 0 : expf(-0.6931f * S.db * S.db / (S.grain * S.grain)), q = sqrtf(1 - rho * rho); static float fade[4096], u[4096], v[4096];
    for (int r = 0; r < stride; r++) { fade[r] = powf(10, 0.1f * S.absorb * (S.r0 + (r - PADR + 0.5f) * S.dr)); u[r] = GAU[rnd() & 65535]; v[r] = GAU[rnd() & 65535]; }
    for (int b = part ? 0 : -PADB; b < S.nb + (part ? 0 : PADB); b++) {
        const float th = (b + 0.5f) * S.db - 0.5f * S.fov; float g = nref;
        if (row) { if (S.common > 0 && b == S.nb / 2) g *= 1 + eb * powf(10, 0.1f * S.common); }
        else {
            const float a = fabsf(th) / S.sect; const int k = (int)a, i = th > 0 ? half - 1 - k : half + k, thin = S.seamw < 0.05f; const float in = (a - k) * S.sect, out = S.sect - in, soft = thin ? 1.3f * D2R : 0.45f * D2R;
            g *= part ? eb * (1 - S.common + (thin || k < 2 ? S.seam * (thin || k ? 1 : 0.75f) * expf(-powf(in / (S.seamw * (thin || k ? 1 : 0.8f)), 1.6f)) : 0)) : S.common; g *= S.off[i < 0 ? 0 : i > 7 ? 7 : i];
            const int o = in < soft ? (k ? (th > 0 ? i + 1 : i - 1) : (th > 0 ? half : half - 1)) : out < soft ? (th > 0 ? i - 1 : i + 1) : i;   // arrays differ in loudness, and the step from one to the next is not sharp
            if (o != i && o >= 0 && o < 8 && (k || thin)) { const float m = 0.5f * (1 - fminf(in, out) / soft), q = S.off[i < 0 ? 0 : i > 7 ? 7 : i]; if (q > 0) g *= powf(S.off[o] / q, m); }
            if (part && k && !thin) { const int n = k == 1 ? i : th > 0 ? i + k - 1 : i - k + 1; g += nref * eb * RIM * S.seam * S.off[n < 0 ? 0 : n > 7 ? 7 : n] * expf(-(k == 1 ? out : in + (k - 2) * S.sect) / (1.8f * D2R)); }   // where the outermost array begins the ray is low and shows on both sides
        }
        const float *l0 = 0, *l1 = 0; float lf = 0; if (LKN && part) { const float q = (b + 0.5f) * S.db / LKW - 0.5f; int j = (int)floorf(q), i = j + 1; lf = q - j; const int me = (int)floorf(th / S.sect); j = j < 0 ? 0 : j; i = i > LKN - 1 ? LKN - 1 : i; if (LKA[j] != me) j = i; if (LKA[i] != me) i = j; l0 = LKL[j]; l1 = LKL[i]; }
        float g0 = 1, st0 = 1; if (!row && !part && S.band > 0) { const float f = tone(b), l = 0.2302585f * S.absorb * (f * f - 1); st0 = expf(l * S.dr); g0 = expf(l * (S.r0 + (0.5f - PADR) * S.dr - LEVEL)); }   // noise did not travel: undo beforehand what the water will take
        g = sqrtf(fmaxf(g, 0)); float *x = X + (size_t)(b + PADB) * stride, *y = Y + (size_t)(b + PADB) * stride; const uint32_t p = rnd(), p2 = rnd(), st = (rnd() & 1023) * 2 + 1;
        for (int r = 0; r < stride; r++) { u[r] = rho * u[r] + q * GAU[(p + r * st) & 65535]; v[r] = rho * v[r] + q * GAU[(p2 + r * st) & 65535]; const float n = l0 ? sqrtf(g * g * fade[r] * fade[r] + l0[r] * (1 - lf) + l1[r] * lf) : g * fade[r] * g0; g0 *= st0; x[r] += n * u[r]; y[r] += n * v[r]; }
    }
}
// What the plants swallow: for every direction, step and slope, the way of the ray through leaves so far, in fortieths of the exponent of the amplitude
static void leaves(float sx, float sy, float sz, float yaw, int nh) {
    leafy = 0; if (!W.ph) return; LVK = nh; if (!LV) LV = malloc((size_t)NAZ * (S.r1 / HSTEP + 4) * NSL); const float res = W.res;
    for (int a = 0; a < NAZ; a++) {
        const float az = yaw + AZ0 + a * DAZ, cx = cosf(az) * HSTEP / res, cy = sinf(az) * HSTEP / res; float px = sx / res, py = sy / res; float t[NSL]; memset(t, 0, sizeof t); uint8_t *o = LV + (size_t)a * nh * NSL;
        for (int k = 0; k < nh; k++, o += NSL) {
            for (int j = 0; j < NSL; j++) o[j] = t[j] < 255 ? (uint8_t)t[j] : 255;
            px += cx; py += cy; int x = (int)px, y = (int)py; if (px < 0 || py < 0 || x >= W.nx || y >= W.ny) continue; const size_t i = (size_t)y * W.nx + x; const int kind = W.pt[i]; if (!kind || !W.ph[i]) continue;
            const float rho = (k + 1) * HSTEP, lo = (W.h[i] - sz) / rho, hi = lo + 0.01f * W.ph[i] / rho; int j0 = (int)ceilf((lo - SL0) / DSL), j1 = (int)((hi - SL0) / DSL); if (j0 < 0) j0 = 0; if (j1 >= NSL) j1 = NSL - 1; leafy = 1;
            for (int j = j0; j <= j1; j++) { const float s = SL0 + j * DSL; t[j] += 40 * PL[kind & 15].ext * HSTEP * sqrtf(1 + s * s); }
        }
    }
}
float sw_leaves(int ia, int ik, float slope) { if (!leafy) return 1; int j = (int)((slope - SL0) / DSL + 0.5f); return THRU[LV[((size_t)ia * LVK + ik) * NSL + (j < 0 ? 0 : j >= NSL ? NSL - 1 : j)]]; }
// Small faces: fronds of plants, sides of stones, shells, edges of ripples. Each stays where it is, looks one way and shines when it looks at the sonar (half as strong
// lobe degrees off), so it shows as a dash, wide across and thin along the beam. On the seabed: per square metre, echo in dB over the ground's own (dB re 1 m2), spread in dB, mean width in m
static struct { float per, db, spread, wide, lobe; } GL;
API void sw_faces(float per_m2, float db, float spread, float wide, float lobe_deg) { GL.per = per_m2; GL.db = db; GL.spread = spread; GL.wide = wide; GL.lobe = lobe_deg * D2R; }
// Pieces of a plant shine over lobe degrees, and turn by up to flutter degrees as they sway: a ping later others shine. Narrower lobes are stronger, so that a cubic metre keeps its echo
// 15 and 45 degrees, as measured from ping to ping
// AIR: the share of pieces that are filled with gas, as the bladders of bladderwrack are: small round mirrors that look the same from every side, so they stay bright from ping to ping
static float LEAFLOBE = 0.2618f, FLUTTER = 0.25f, AIR = 0.1f; API void sw_twinkle(float lobe_deg, float flutter_deg, float air) { AIR = air; LEAFLOBE = lobe_deg * D2R; FLUTTER = flutter_deg * 0.31830989f * D2R; }
static void face(float dx, float dy, float dz, float A, float wide, float lobe, float turn, uint32_t g, const float *M, float cy, float sy, int nh, int mode) {
    const float rho = sqrtf(dx * dx + dy * dy) + 1e-6f, r = sqrtf(rho * rho + dz * dz), kt = 2 * S.khz * 1000 / S.c; if (M[0] * dx + M[3] * dy + M[6] * dz <= 0 || r >= S.r1 || r < S.r0) return;
    const float at = (atan2pos(M[1] * dx + M[4] * dy + M[7] * dz, M[0] * dx + M[3] * dy + M[6] * dz) + 0.5f * S.fov) / S.db + PADB + 0.5f; if (at < 0 || at >= S.nb + 2 * PADB) return; const float B = sw_elv((M[2] * dx + M[5] * dy + M[8] * dz) / r, (int)at); if (B < ELMIN) return;
    float t = (g >> 8 & 1023) / 1024.f + turn - atan2f(dy, dx) * 0.31830989f; t = 3.1415927f * (t - floorf(t + 0.5f)); if (lobe > 0) { A *= expf(-0.35f * t * t / (lobe * lobe)); if (fabsf(t) > 2.6f * lobe) return; }   // t: how far the face looks past the sonar, from where the sonar is now; it has two sides
    const float bear = atan2f(-sy * dx + cy * dy, cy * dx + sy * dy), sl = dz / rho; const int ia = (int)((bear - AZ0) / DAZ + 0.5f); int ik = (int)(rho / HSTEP) - 1; if (ia < 0 || ia >= NAZ) return; ik = ik < 0 ? 0 : ik >= nh ? nh - 1 : ik;
    float vis = (sl - HZ[(size_t)ia * nh + ik]) * 500 + 1; if (vis <= 0 || (THINGS && sw_things_hide(cy * dx + sy * dy, -sy * dx + cy * dy, dz, 0.05f))) return; if (vis > 1) vis = 1; A *= B * vis * sw_leaves(ia, ik, sl) / (r * r);
    const int stride = S.nr + 2 * PADR; const float w = wide > 0 ? fminf(-wide * logf(((g >> 18 & 1023) + 1) / 1025.f), 4 * wide) : 0; const int m = 1 + (int)(w / 0.015f); A /= sqrtf(m); const float ux = -(dy * cosf(t) + dx * sinf(t)) / rho, uy = (dx * cosf(t) - dy * sinf(t)) / rho;
    for (int j = 0; j < m; j++) {
        g = mix_(g + 0x9E3779B9u); const float u = m > 1 ? w * ((j + (g & 255) / 256.f) / m - 0.5f) : 0, ex = dx + u * ux, ey = dy + u * uy, rr = sqrtf(ex * ex + ey * ey + dz * dz), px = M[0] * ex + M[3] * ey + M[6] * dz; if (px <= 0 || rr < S.r0) continue;
        const float fb = (atan2pos(M[1] * ex + M[4] * ey + M[7] * dz, px) + 0.5f * S.fov) / S.db + PADB + 0.5f, fr = (rr - S.r0) / S.dr + PADR; if (fb < 0 || fb >= S.nb + 2 * PADB || fr >= stride) continue; const size_t o = (size_t)(int)fb * stride + (int)fr; if (mode) { AR[o] += A * A; continue; }
        const float f = rr * kt + (g >> 16) / 65536.f; const int ip = (int)((f - (int)f) * 2048) & 2047; AR[o] += A * COS[ip]; AI[o] += A * COS[(ip + 1536) & 2047];
    }
}
// the echo of the plants themselves: fronds, stalks and bladders at every height, each its own strength, swaying with the waves; and the small faces of the ground
static void plants(float sx, float sy, float sz, float yaw, const float *M, int nh, int mode) {
    const float bright = sqrtf(0.9f / LEAFLOBE), res = W.res, r1 = S.r1, leaf = 1.4f * (S.khz / 2250) * (S.khz / 2250), cy = cosf(yaw), sy_ = sinf(yaw), gd = powf(10, GL.db / 20) * S.khz / 2250; float mean[16]; for (int k = 0; k < 16; k++) mean[k] = PL[k].per > 0 ? powf(10, PL[k].sv / 20) * expf(-0.01326f * PL[k].spread * PL[k].spread) / sqrtf(PL[k].per) : 0;   // a thin leaf that faces the sonar sends back four times the pressure at twice the frequency. A bladder of radius a returns a*a/4 at any of these frequencies: 3 mm, -56 dB
    int y0 = (int)((sy - r1) / res), y1 = (int)((sy + r1) / res), x0 = (int)((sx - r1) / res), x1 = (int)((sx + r1) / res); if (y0 < 0) y0 = 0; if (x0 < 0) x0 = 0; if (y1 > W.ny - 1) y1 = W.ny - 1; if (x1 > W.nx - 1) x1 = W.nx - 1; const uint32_t some = (uint32_t)fminf(65535, 65536 * GL.per * res * res);
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
        const size_t i = (size_t)y * W.nx + x; const int kind = leafy && W.ph[i] ? W.pt[i] & 15 : 0; uint32_t h = sw_hash(x, y, 0xA11CE); const int ground = (h >> 16) < some; if (!kind && !ground) continue; const float ex = (x + 0.5f) * res - sx, ey = (y + 0.5f) * res - sy; if (ex * ex + ey * ey > r1 * r1 || M[0] * ex + M[3] * ey - M[6] * sz <= 0) continue;
        if (ground) { const uint32_t g = mix_(h ^ 0x2545F491u); face(ex, ey, W.h[i] + 0.01f - sz, MUA[W.mu[i]] * gd * expf(0.11513f * GL.spread * GAU[g & 65535]), GL.wide, GL.lobe, 0, mix_(g), M, cy, sy_, nh, mode); }
        if (!kind) continue; const Plant *p = PL + kind; const float H = 0.01f * W.ph[i], want = p->per * res * res; int n = (int)want; n += (h & 65535) < 65536 * (want - n);
        for (int k = 0; k < n; k++) {
            h = mix_(h + 0x9E3779B9u); const uint32_t g = mix_(h ^ 0x5BD1E995u); const float u = (h & 1023) / 1024.f, v = (h >> 10 & 1023) / 1024.f, w = sqrtf((h >> 20) / 4096.f), up = w * H, sw = p->sway * up, ph0 = 6.2832f * (g >> 24) / 256.f;   // more leaf towards the top
            const int gas = (mix_(h ^ 0x7F4A7C15u) & 1023) < 1024 * (p->gas < 0 ? AIR : p->gas);
            face(ex + (u - 0.5f) * res + sw * sinf(1.9f * S.t + 0.8f * (x + y) * res + ph0), ey + (v - 0.5f) * res + sw * cosf(1.7f * S.t + 0.7f * (x - y) * res + ph0), W.h[i] + up - sz, gas ? 1.28e-3f * expf(0.4605f * GAU[g & 65535]) : bright * leaf * mean[kind] * sqrtf(H) * expf(0.11513f * p->spread * GAU[g & 65535]), gas ? 0 : p->wide, gas ? 0 : LEAFLOBE, FLUTTER * sinf(2.3f * S.t + 6.2832f * (g >> 16 & 255) / 256.f), mix_(g), M, cy, sy_, nh, mode);
        }
    }
}

// What the user turns. Every sonar does the same with the echoes that its receiver has heard, under other names: turn them up (gain), more so from far away (TVG), write them down as numbers (gamma), and draw the numbers (threshold, brightness).
// gain: dB, on echoes and on the receiver's noise alike. tvg: dB per metre, more or less than what is right for this sonar. gamma: number = full * (echo / full) ^ gamma. assist: a range line whose loudest echo would not fit is turned down until it does (Gain Assist): nothing is cut,
// but the floor beside a strong echo gets dark lines. low: what is drawn black, as a share of full. bright: how much brighter the rest is drawn. smooth: mean over 3 x 3. sound: the speed of sound set in the sonar over the one of the water; ranges and the sines of the bearings are wrong by this factor
static struct { float gain, tvg, gamma, low, bright, sound; int assist, smooth; } SET = {0, 0, 1, 0, 1, 1, 0, 1};
#define clampf(v, a, b) ((v) < (a) ? (a) : (v) > (b) ? (b) : (v))
enum { FULL = 255 }; static const float LOUD = 5;      // a sonar that writes 8 bits: an echo of 1 (energy per square metre, after the usual range gain) is this many times too loud for it, so sand and mud lie at a tenth of full
API void sw_set(float gain, float tvg, float gamma, float low, float bright, int assist, int smooth, float sound) { SET.gain = gain; SET.tvg = tvg; SET.gamma = fmaxf(gamma, 0.05f); SET.low = clampf(low, 0, 0.98f); SET.bright = bright; SET.assist = assist; SET.smooth = smooth; SET.sound = sound > 0 ? sound : 1; }
// a wrong speed of sound: the sonar thinks that an echo lies at R * sound, and at a bearing whose sine is too large by the same factor
static void sound(float *o) {
    const int nb = S.nb, nr = S.nr; static float *C; static int have; if (have < nb * nr) { free(C); C = malloc(4 * (size_t)(have = nb * nr)); } memcpy(C, o, 4 * (size_t)nb * nr); const float q = 1 / SET.sound;
    for (int b = 0; b < nb; b++) {
        const float t = asinf(clampf(sinf(((b + 0.5f) / nb - 0.5f) * S.fov) * q, -1, 1)), u = clampf((t / S.fov + 0.5f) * nb - 0.5f, 0, nb - 1.001f); const int i = (int)u; const float f = u - i, *x = C + (size_t)i * nr, *y = x + (nb > 1 ? nr : 0);
        for (int r = 0; r < nr; r++) { const float v = clampf(((S.r0 + (r + 0.5f) * S.dr) * q - S.r0) / S.dr - 0.5f, 0, nr - 1.001f); const int k = (int)v; const float g = v - k; o[(size_t)b * nr + r] = f + g < 1e-4f ? x[k] : (1 - f) * ((1 - g) * x[k] + g * x[k + 1]) + f * ((1 - g) * y[k] + g * y[k + 1]); }
    }
}
// numbers from 0 to 255 of a sonar whose driver nobody measured: amplitude, gain, gamma
static void eight(const float *in, float *out) {
    const int nb = S.nb, nr = S.nr; const float mid = 0.5f * (S.r0 + S.r1);
    for (int r = 0; r < nr; r++) {
        float g = LOUD * powf(10, 0.05f * (SET.gain + SET.tvg * (S.r0 + (r + 0.5f) * S.dr - mid))); if (SET.assist) { float m = 0; for (int b = 0; b < nb; b++) m = fmaxf(m, in[(size_t)b * nr + r]); m = sqrtf(m) * g; if (m > 1) g /= m; }
        for (int b = 0; b < nb; b++) { const float a = sqrtf(in[(size_t)b * nr + r]) * g; out[(size_t)b * nr + r] = floorf(FULL * powf(a < 1 ? a : 1, SET.gamma) + 0.5f); }
    }
}
// pose: x, y, z (up, seabed near 0), yaw, pitch, roll. mode 0: waves add up (speckle); 1: energies add up, no noise (the mean image)
API float *sw_ping(float sx, float sy, float sz, float yaw, float pitch, float roll, int mode) {
    const int nb = S.nb, nr = S.nr, stride = nr + 2 * PADR; const float res = W.res, r1 = S.r1;
    size_t n = (size_t)(nb + 2 * PADB) * stride; memset(AR, 0, 4 * n); memset(AI, 0, 4 * n);
    float M[9]; sw_rot(yaw, pitch, roll, S.tilt, M); for (int b = 0; b < nb + 2 * PADB; b++) TN[b] = powf(tone(b - PADB), FOLLOW);
    // 1. what hides what: running highest slope along each direction from the sonar
    int nh = (int)(r1 / HSTEP) + 2;
    for (int a = 0; a < NAZ; a++) {
        float az = yaw + AZ0 + a * DAZ, cx = cosf(az) * HSTEP / res, cy = sinf(az) * HSTEP / res, px = sx / res, py = sy / res, top = -1e9f, *H = HZ + (size_t)a * nh;
        for (int k = 0; k < nh; k++) {
            H[k] = top; px += cx; py += cy; int x = (int)px, y = (int)py;
            if (px < 0 || py < 0 || x >= W.nx || y >= W.ny) continue;
            float e = (W.h[(size_t)y * W.nx + x] - sz) / ((k + 1) * HSTEP); if (e > top) top = e;
        }
    }
    leaves(sx, sy, sz, yaw, nh); float near[NAZ]; const int things = THINGS = sw_things_look(sx, sy, sz, yaw); if (things) sw_things_near(near, NAZ, AZ0, DAZ); const float yc = cosf(yaw), ys = sinf(yaw);
    // 2. every scatterer in view adds its echo; cells are taken 32 at a time so the arithmetic runs in vector registers
    const float lam = S.c / (S.khz * 1000), kt = 2 / lam, tmax = tanf(fminf(0.5f * S.fov + 1.5f * S.hbw, 85 * D2R)), ib = 1 / S.db, ir = 1 / S.dr, b0 = 0.5f * S.fov, rmin2 = S.r0 * S.r0 * 0.9f, rmax2 = r1 * r1, k2 = 0.5f / res, cell = res * res;
    { float patch = 0.5f * (S.r0 + r1) * S.hbw * fmaxf(S.pulse, S.dr) * 1.25f, q = sqrtf(GRAINS * cell / patch); S.sub = q <= 1 ? 1 : q > 3 ? 4 : (int)ceilf(q); while (S.sub > 1 && 0.5f * S.fov * r1 * r1 / cell * S.sub * S.sub > 1.25e6f) S.sub--; }   // the smallest patch the sonar tells apart, half way out, must hold a few grains or its speckle is not speckle
    const int ns = S.sub; const float js = 1.f / ns, ca0 = 1 / sqrtf(M[0] * M[0] + M[3] * M[3]), ca = M[0] * ca0, sa = M[3] * ca0, iD = 1 / DAZ, iH = 1 / HSTEP, tn = sqrtf(1 + tmax * tmax);
    int y0 = (int)((sy - r1) / res), y1 = (int)((sy + r1) / res); if (y0 < 1) y0 = 1; if (y1 > W.ny - 2) y1 = W.ny - 2;
    float az_off = atan2f(sa, ca) - yaw; az_off -= 6.2831853f * floorf(az_off / 6.2831853f + 0.5f);
    for (int y = y0; y <= y1; y++) {
        const float dy = (y + 0.5f) * res - sy; float w = rmax2 - dy * dy; if (w <= 0) continue; w = sqrtf(w);
        int xa = (int)((sx - w) / res), xb = (int)((sx + w) / res); if (xa < 1) xa = 1; if (xb > W.nx - 2) xb = W.nx - 2;
        const float *hh = W.h + (size_t)y * W.nx, *hu = hh + W.nx, *hd = hh - W.nx; const uint8_t *mu = W.mu + (size_t)y * W.nx;
        for (int x = xa; x <= xb; x += 32) {
            { float dx = (x + 16) * res - sx, qx = M[0] * dx + M[3] * dy - M[6] * sz, qy = M[1] * dx + M[4] * dy - M[7] * sz; if (fabsf(qy) > qx * tmax + 0.75f * tn) continue; }
            int n = xb - x + 1; if (n > 32) n = 32;
            for (int g = 0; g < ns * ns; g++) { const float ox = (g % ns + 0.5f) * js - 0.5f, oy = (g / ns + 0.5f) * js - 0.5f; const uint32_t gs = g * 0xC2B2AE3Du;
            float vR[32], vA[32], vre[32], vim[32], vel[32], vsl[32], vg2[32]; int vo[32], vh[32], vb[32], ok[32];
            const float xf = (x + 0.5f) * res - sx;
            for (int c = 0; c < n; c++) {
                float dx = xf + c * res, z = hh[x + c], dz = z - sz, gx = (hh[x + c + 1] - hh[x + c - 1]) * k2, gy = (hu[x + c] - hd[x + c]) * k2, g2 = gx * gx + gy * gy;
                float qz = M[2] * dx + M[5] * dy + M[8] * dz, rho2 = dx * dx + dy * dy, R2 = rho2 + dz * dz, R = sqrtf(R2), iR = 1 / R, rho = sqrtf(rho2) + 1e-6f, ct = (gx * dx + gy * dy - dz) * iR;
                uint32_t rn = mix_((uint32_t)(x + c) * 0x9E3779B1u ^ (uint32_t)y * 0x85EBCA77u ^ gs);
                float jx = (((int)(rn & 1023) * (1 / 1024.f) - 0.5f) * js + ox) * res, jy = (((int)((rn >> 10) & 1023) * (1 / 1024.f) - 0.5f) * js + oy) * res, u = (int)(rn >> 20) * (1 / 4096.f);
                float ex = dx + jx, ey = dy + jy, ez = dz + gx * jx + gy * jy, r = sqrtf(ex * ex + ey * ey + ez * ez);
                float px = M[0] * ex + M[3] * ey + M[6] * ez, py = M[1] * ex + M[4] * ey + M[7] * ez;
                // bearing in the picture, and direction seen from above for the shadow lookup
                float ax = fabsf(px), ay = fabsf(py), mn = ax < ay ? ax : ay, mx = (ax < ay ? ay : ax) + 1e-9f, t = mn / mx, q = t * t, at = t * (0.99997726f + q * (-0.33262347f + q * (0.19354346f + q * (-0.11643287f + q * (0.05265332f + q * -0.01172120f)))));
                at = ay > ax ? 1.57079633f - at : at; at = py < 0 ? -at : at;
                float uu = ca * dx + sa * dy, vv = -sa * dx + ca * dy, bx = fabsf(uu), by = fabsf(vv); mn = bx < by ? bx : by; mx = (bx < by ? by : bx) + 1e-9f; t = mn / mx; q = t * t;
                float az = t * (0.9998f + q * (-0.3303f + q * (0.1801f + q * (-0.0851f + q * 0.0211f)))); az = by > bx ? 1.57079633f - az : az; az = uu < 0 ? 3.14159265f - az : az; az = vv < 0 ? -az : az;
                int ia = (int)((az + az_off - AZ0) * iD + 0.5f), ik = (int)(rho * iH) - 1; ik = ik < 0 ? 0 : ik >= nh ? nh - 1 : ik;
                float fr = (r - S.r0) * ir + PADR, fb = (at + b0) * ib + PADB + 0.5f; int jr = (int)fr, jb = (int)fb;
                float ph = r * kt + u; ph = (ph - (int)ph) * 2 - 1; float ap = fabsf(ph), sn = 4 * ph * (1 - ap); sn = sn * (0.775f + 0.225f * fabsf(sn)); // sin(pi ph)
                float pc = ph + 0.5f; pc = pc > 1 ? pc - 2 : pc; float cs = 4 * pc * (1 - fabsf(pc)); cs = cs * (0.775f + 0.225f * fabsf(cs));
                ok[c] = (px > 0) & (ct > 0) & (R2 > rmin2) & (R2 < rmax2) & (ia >= 0) & (ia < NAZ) & (fr >= 0) & (jr < stride) & (fb >= 0) & (jb < nb + 2 * PADB);
                vR[c] = ct * iR * iR * sqrtf(cell / sqrtf(1 + g2)); vel[c] = qz * iR * 511.5f; vb[c] = jb; vsl[c] = ez / rho; vh[c] = ia * nh + ik; vo[c] = jb * stride + jr; vre[c] = sn; vim[c] = cs; vg2[c] = g2; vA[c] = rho;
            }
            for (int c = 0; c < n; c++) {
                if (!ok[c]) continue;
                const int e = (int)(vel[c] * TN[vb[c]] + 511.5f); const float el = ELV[e < 0 ? 0 : e > 1023 ? 1023 : e]; if (el < ELMIN) continue;
                if (things && vA[c] > near[vh[c] / nh]) { const float dx = xf + c * res; if (sw_things_hide(yc * dx + ys * dy, -ys * dx + yc * dy, hh[x + c] - sz, 0.05f)) continue; }
                float a = MUA[mu[x + c]] * el * vR[c] * js, hz = HZ[vh[c]]; if (leafy) a *= sw_leaves(vh[c] / nh, vh[c] % nh, vsl[c]);
                if (vg2[c] <= 2.25f || mode > 1) {
                    float vis = (vsl[c] - hz) * 500 + 1; if (vis <= 0) continue; if (vis < 1) a *= vis;
                    if (mode) AR[vo[c]] += a * a; else { AR[vo[c]] += a * vre[c]; AI[vo[c]] += a * vim[c]; }
                    continue;
                }
                // steep faces (sides of rocks, objects, walls): each half of the cell runs half way to its neighbour with its own slope, cut into steps so that the echo spreads over the true height
                if (g) continue;
                const float hc = hh[x + c], dx = xf + c * res, gx = (hh[x + c + 1] - hh[x + c - 1]) * k2, gy = (hu[x + c] - hd[x + c]) * k2, ig = 1 / sqrtf(vg2[c]), ux = gx * ig, uy = gy * ig, R2 = vA[c] * vA[c] + (hc - sz) * (hc - sz), q = MUA[mu[x + c]] * el * sqrtf(0.5f * cell) / (R2 * sqrtf(R2)); uint32_t rn = mix_((uint32_t)(x + c) * 0x9E3779B1u ^ (uint32_t)y * 0x85EBCA77u);
                for (int up = -1; up <= 1; up += 2) {
                    float s = up * (fabsf(ux) * (hh[x + c + (gx > 0 ? up : -up)] - hc) + fabsf(uy) * ((gy > 0) == (up > 0) ? hu[x + c] - hc : hd[x + c] - hc)) / res, ct = s * (ux * dx + uy * dy) - hc + sz; if (ct <= 0) continue; int sub = (int)(fabsf(s) + 1); if (sub > 24) sub = 24; const float af = q * ct / sqrtf(sqrtf(1 + s * s) * sub);
                    for (int k = 0; k < sub; k++, rn = rn * 1664525u + 1013904223u) {
                        float t = up * (k + 0.5f) / sub * 0.5f * res, ex = dx + t * ux + ((rn & 1023) * (1 / 1024.f) - 0.5f) * res * 0.2f, ey = dy + t * uy + (((rn >> 10) & 1023) * (1 / 1024.f) - 0.5f) * res * 0.2f, ez = hc - sz + t * s, u = (rn >> 20) * (1 / 4096.f);
                        float vis = (ez / vA[c] - hz) * 500 + 1; if (vis <= 0) continue; if (vis > 1) vis = 1;
                        float px = M[0] * ex + M[3] * ey + M[6] * ez, py = M[1] * ex + M[4] * ey + M[7] * ez, r = sqrtf(ex * ex + ey * ey + ez * ez); if (px <= 0) continue;
                        float fr = (r - S.r0) * ir + PADR, fb = (atan2pos(py, px) + b0) * ib + PADB + 0.5f; int jr = (int)fr, jb = (int)fb; if (fr < 0 || jr >= stride || fb < 0 || jb >= nb + 2 * PADB) continue;
                        size_t o = (size_t)jb * stride + jr; float b = af * vis; if (mode) AR[o] += b * b; else { float ph = r * kt + u; int ip = (int)((ph - (int)ph) * 2048) & 2047; AR[o] += b * COS[ip]; AI[o] += b * COS[(ip + 1536) & 2047]; }
                    }
                }
            } }
        }
    }
    if (leafy || GL.per > 0) plants(sx, sy, sz, yaw, M, nh, mode);
    if (things) sw_things_echo(sx, sy, sz, yaw, M, AR, AI, stride, HZ, NAZ, AZ0, DAZ, HSTEP, nh, mode);
    // 3. the water, then beam and pulse shape; the receiver's noise comes in where its kind of array lets it in
    if (!mode) water(sx, sy, sz, yaw, M, nh);
    float kb[2 * PADB + 1], kr[2 * PADR + 1]; const float ln2 = 0.693147f; float eb = 0, er = 0; float hb = sqrtf(fmaxf(S.hbw * S.hbw - S.db * S.db * 0.7f, 0.09f * S.db * S.db));
    for (int i = -PADB; i <= PADB; i++) { float t = i * S.db / hb, v = (1 - SHARE) * expf(-2 * ln2 * t * t) + SHARE * expf(-2 * ln2 * t * t / (WIDER * WIDER)); if (mode) v *= v; kb[i + PADB] = v; eb += mode ? v : v * v; }
    float pw = fmaxf(S.pulse, 0.5f * S.dr); for (int i = -PADR; i <= PADR; i++) { float t = i * S.dr / pw, v = expf(-2 * ln2 * t * t); if (mode) v *= v; kr[i + PADR] = v; er += mode ? v : v * v; }
    if (!mode && (S.sect <= 0 || S.common > 0)) receiver(AR, AI, stride, eb, 0);
    for (int pass = 0; pass < (mode ? 1 : 2); pass++) {
        float *A = pass ? AI : AR, *B = pass ? BI : BR; memset(B, 0, 4 * n);
        for (int b = PADB; b < nb + PADB; b++) { float *d = B + (size_t)b * stride; for (int i = -PADB; i <= PADB; i++) { float k = kb[i + PADB]; if (k < 1e-3f) continue; const float *s = A + (size_t)(b + i) * stride; for (int r = 0; r < stride; r++) d[r] += k * s[r]; } }
        // the water takes more of the high frequencies, at the inner edge of an array, than of the low ones at the outer edge
        if (!mode && S.band > 0) for (int b = 0; b < nb; b++) { const float f = tone(b), l = -0.2302585f * S.absorb * (f * f - 1), st = expf(l * S.dr); float g = expf(l * (S.r0 + (0.5f - PADR) * S.dr - LEVEL)), *d = B + (size_t)(b + PADB) * stride; for (int r = 0; r < stride; r++, g *= st) d[r] *= g; }
    }
    if (!mode && S.sect > 0) receiver(BR, BI, stride, eb, 1);
    // the pulse. Two steered beams hear the same patch at two frequencies: one echo is as wide as the beam, but the speckle, which hangs on the phases within a pulse, is finer
    for (int b = 0; b < nb; b++) {
        const float w = mode || S.band <= 0 ? 0 : 4 * 3.14159265f * (tone(b) - 1) * S.khz * 1000 * S.dr / S.c; const size_t o = (size_t)(b + PADB) * stride; const float *restrict p = BR + o, *restrict q = BI + o; float *restrict x = AR + o, *restrict y = AI + o; memset(x, 0, 4 * stride); if (!mode) memset(y, 0, 4 * stride);
        for (int j = -PADR; j <= PADR; j++) { const float k = kr[j + PADR], c = k * cosf(w * j), s = k * sinf(w * j); if (k < 1e-3f) continue; if (mode) for (int r = PADR; r < nr + PADR; r++) x[r] += k * p[r + j]; else for (int r = PADR; r < nr + PADR; r++) { x[r] += c * p[r + j] + s * q[r + j]; y[r] += c * q[r + j] - s * p[r + j]; } }
    }
    // 4. energy per square metre of seabed after the usual range gain. Absorption is made good by the gain, so it shows only in the noise
    float norm = 1 / (eb * er * S.db * S.dr);
    for (int b = 0; b < nb; b++) { float *s = AR + (size_t)(b + PADB) * stride + PADR, *t = AI + (size_t)(b + PADB) * stride + PADR, *o = OUT + (size_t)b * nr; for (int r = 0; r < nr; r++) { float R = S.r0 + (r + 0.5f) * S.dr, g = R * R * R * norm; o[r] = mode ? s[r] * g : (s[r] * s[r] + t[r] * t[r]) * g; } }
    if (!mode && SET.sound != 1) sound(OUT);
    return OUT;
}
// What the driver of a BlueView hands over, as measured on real pings: the envelope times a gain that grows with range, the noise of the converter, cut to whole
// numbers, then the mean over 3 x 3. k: numbers for an echo of 1, gain in dB per metre. k 0: a sonar whose driver we do not know
static struct { float k, gain, floor, top, rise; } DRV;
// TOP: where the receiver is full, in counts, 0 if never. Each array is one channel, so a strong echo in one direction takes room from all the others of its array at that moment. A cut wave keeps its shape
// (the share erf below, after Bussgang) and what is cut comes back as noise all over the band
// RISE: where two arrays meet, both hear the same direction and their beams add up: dB straight ahead, three quarters of it at the other seams
API void sw_driver(float k, float gain, float floor, float top, float rise) { DRV.rise = rise; DRV.k = k; DRV.gain = gain; DRV.floor = floor; DRV.top = top; }
API void sw_counts(const float *in, float *out) {
    if (DRV.k <= 0) { eight(in, out); return; }
    const int nb = S.nb, nr = S.nr; static float *C, *K, *D; static int have, long_; if (have < nb * nr) { free(C); C = malloc(4 * (size_t)(have = nb * nr)); } if (long_ < nr) { long_ = nr; K = realloc(K, 64 * (size_t)nr); D = realloc(D, 64 * (size_t)nr); } static float g[4096]; const float q = DRV.k * powf(10, 0.05f * SET.gain), rho = expf(-1.2f * S.dr / fmaxf(S.pulse, 1e-3f)), own = 0.798f * DRV.floor, w = sqrtf(1 - rho * rho);   // what the converter adds, as long as the pulse
    for (int r = 0; r < nr; r++) { const float R = S.r0 + (r + 0.5f) * S.dr; g[r] = q * powf(10, ((DRV.gain + SET.tvg) * R - 2 * S.absorb * R) / 20) / (R * sqrtf(R)); g[r] *= g[r]; }
    const int top = DRV.top > 0, half = S.sect > 0 ? (int)ceilf(0.5f * S.fov / S.sect - 0.05f) : 0; int chan[4096];
    for (int b = 0; b < nb; b++) { const float th = ((b + 0.5f) / nb - 0.5f) * S.fov; int k = half ? (int)floorf(th / S.sect) + half : 0; chan[b] = k < 0 ? 0 : k > 15 ? 15 : half && k > 2 * half - 1 ? 2 * half - 1 : k; }
    if (top) {
        memset(D, 0, 64 * (size_t)nr); int n[16] = {0}; for (int b = 0; b < nb; b++) { float *d = D + chan[b] * (size_t)nr; const float *i = in + (size_t)b * nr; n[chan[b]]++; for (int r = 0; r < nr; r++) d[r] += i[r] * g[r]; }
        const float al = 1 - expf(-S.dr / fmaxf(0.5f * S.pulse, 1e-3f));
        for (int c = 0; c < 16; c++) if (n[c]) {
            float *d = D + c * (size_t)nr, *k = K + c * (size_t)nr, m = d[0]; for (int r = 0; r < nr; r++) d[r] = m += al * (d[r] - m); for (int r = nr - 1; r >= 0; r--) d[r] = m += al * (d[r] - m);      // as long as the pulse
            for (int r = 0; r < nr; r++) { const float v = d[r] / n[c] + 1e-9f, t = DRV.top / sqrtf(v), e = erff(0.70710678f * t), P = e - 0.79788456f * t * expf(-0.5f * t * t) + t * t * (1 - e); k[r] = e; d[r] = sqrtf(fmaxf(0.5f * 0.2f * v * (P - e * e), 0)); }
        }
    }
    for (int b = 0; b < nb; b++) {
        const float *i = in + (size_t)b * nr, *k = K + chan[b] * (size_t)nr, *d = D + chan[b] * (size_t)nr; float *c = C + (size_t)b * nr; const uint32_t p = rnd(), st = (rnd() & 1023) * 2 + 1; float u = 0, v = 0, up = 1;
        if (half && DRV.rise > 0) { const float a = fabsf(((b + 0.5f) / nb - 0.5f) * S.fov), m = floorf(a / S.sect + 0.5f), d = (a - m * S.sect) / (2.4f * D2R); up = powf(10, 0.05f * DRV.rise * (m > 0 ? 0.75f : 1) * expf(-d * d)); }
        for (int r = 0; r < nr; r++) { u = rho * u + w * GAU[(p + r * st) & 65535]; v = rho * v + w * GAU[(p + 32771 + r * st) & 65535]; const float a = i[r] * g[r], s = top ? sqrtf(own * own + d[r] * d[r]) : own, x = top ? k[r] * sqrtf(a) + s * u : 0, y = s * v; c[r] = floorf(up * sqrtf(top ? x * x + y * y : a + s * s * (u * u + v * v))); if (c[r] > 65535) c[r] = 65535; }
    }
    if (!SET.smooth) { memcpy(out, C, 4 * (size_t)nb * nr); return; }
    for (int b = 0; b < nb; b++) { const float *c0 = C + (size_t)(b ? b - 1 : 0) * nr, *c1 = C + (size_t)b * nr, *c2 = C + (size_t)(b < nb - 1 ? b + 1 : b) * nr; float *o = out + (size_t)b * nr; for (int r = 0; r < nr; r++) { const int l = r ? r - 1 : 0, m = r < nr - 1 ? r + 1 : r; o[r] = (c0[l] + c0[r] + c0[m] + c1[l] + c1[r] + c1[m] + c2[l] + c2[r] + c2[m]) / 9; } }
}
// the picture, 0 to 255: a BlueView's numbers by their logarithm, as its 16 bits need it, the others as they are
API void sw_show(const float *in, uint8_t *out, int per) {
    const int nb = S.nb, h = S.nr / per; static float *C; static int have; if (have < nb * S.nr) { free(C); C = malloc(4 * (size_t)(have = nb * S.nr)); } sw_counts(in, C); const int log = DRV.k > 0; const float w = SET.bright / (1 - SET.low);
    for (int b = 0; b < nb; b++) for (int r = 0; r < h; r++) { float a = 0; for (int i = 0; i < per; i++) a += C[(size_t)b * S.nr + r * per + i]; a /= per; const float v = ((log ? logf(1 + a) / 6 : a / FULL) - SET.low) * w; out[(size_t)b * h + r] = v <= 0 ? 0 : v >= 1 ? 255 : (uint8_t)(255 * (log && SET.gamma != 1 ? powf(v, SET.gamma) : v)); }
}
float sw_elv0(float s) { const int i = (int)(s * 511.5f + 511.5f); return i < 0 || i > 1023 ? 0 : ELV[i]; }
float sw_elv(float s, int beam) { const int i = (int)(s * 511.5f * TN[beam] + 511.5f); return ELV[i < 0 ? 0 : i > 1023 ? 1023 : i]; }
