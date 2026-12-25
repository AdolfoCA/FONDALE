#pragma once
#include "sw.h"
#include "sonar.h"
#define GX 112            // keyframe picture: cells ahead of the sonar and across it, 10 cm each
#define GY 208
#define GC 0.10f
#define HX 56             // the same picture at 20 cm, where places are compared
#define HY 104
#define HC 0.20f
#define NF 128            // size of the correlation grid (20 cm cells)
#ifdef __wasm__
#define MAXK 700          // viewpoints: about 900 m of track in the browser
#else
#define MAXK 5000         // about 7 km on a laptop
#endif
#define NM 4              // closure rules kept side by side
#define NWA 20            // widths of the imagination network
#define NWB 32
#define NWC 48
typedef struct { float x, y, a; } P2;
typedef struct {
    P2 odo, tru; float H, path, t, pitch, roll; int ping;
    float *L, *w;         // log echo level relative to a flat seabed (natural log) and weight, HX*HY*4 (2x2 cells as channels)
    float *h2, *m2, *w2;  // guessed height (m) and backscatter without the geometry (natural log) on the polar grid, and the plain 20 cm weight
    float *p2, *praw;     // plain 20 cm picture, high-passed and as it was
    float *cf, *own;      // how far to trust each cell; what to add to the echo so that it no longer depends on the viewpoint
    float *p3, *w3;       // the 20 cm picture and weight with the network's corrections, for comparing with a drawing
} KF;
extern KF K[MAXK]; extern int nk;
static inline float wrapa(float a) { while (a > 3.14159265f) a -= 6.2831853f; while (a < -3.14159265f) a += 6.2831853f; return a; }
static inline P2 comp(P2 p, P2 d) { float c = cosf(p.a), s = sinf(p.a); P2 r = {p.x + c * d.x - s * d.y, p.y + s * d.x + c * d.y, wrapa(p.a + d.a)}; return r; }
static inline P2 between(P2 p, P2 q) { float c = cosf(p.a), s = sinf(p.a), dx = q.x - p.x, dy = q.y - p.y; P2 r = {c * dx + s * dy, -s * dx + c * dy, wrapa(q.a - p.a)}; return r; }
float sw_elv0(float sinpsi);   // two-way vertical pattern, amplitude
void fft2(float *re, float *im, int inv);
