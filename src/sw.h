#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
#define D2R 0.017453292519943f
#define DB2U(d) (((d) + 50.f) * 4.f)          // backscatter in quarter dB steps from -50 dB
#define U2DB(u) ((u) * 0.25f - 50.f)
typedef struct { int nx, ny; float res; float *h; uint8_t *mu, *lab, *ph, *pt; } World;    // ph: height of the plants in cm, pt: which kind (0 none)
typedef struct { float sv, spread, ext, sway, per, wide, gas; } Plant;   // echo of a cubic metre of leaves at 2.25 MHz (dB), spread of single leaves (dB), what a metre of leaves swallows one way (1/m), sway of the tips (m), echoing pieces per square metre their mean width (m), and the share of them that is filled with gas (below 0: as sw_twinkle says)
extern Plant PL[16];
extern World W;
enum { L_SEDIMENT, L_RIPPLES, L_ROCKS, L_WEED, L_MUSSELS, L_SPECKS, L_SCOURS };
enum { T_PLAIN, T_RIPPLES, T_ROCK, T_WEED, T_MUSSELS };
enum { O_NONE, O_TYRE, O_ROV, O_BICYCLE, O_WHEEL, O_BARREL, O_POT, O_ANCHOR, O_BLOCK, O_PIPE, O_DINGHY, O_BOULDER, O_CHAIN, O_COUNT };
uint32_t sw_hash(int32_t x, int32_t y, uint32_t s);
float sw_u01(int32_t x, int32_t y, uint32_t s);
void sw_rock(float x0, float y0, float rad, float asp, float tall, float yaw, float db, int lab, uint32_t seed);
