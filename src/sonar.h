#pragma once
#define PADB 14
#define PADR 9
typedef struct { float khz, c, fov, vh, tilt, r0, r1, dr, db, hbw, pulse, absorb, snr, side; int nb, nr; float sect, seam, seamw, grain, common, band, off[8]; float haze, bub, bubz, num, ts, t; uint32_t wseed; int sub; } Sonar;   // sub: grains along each side of a 2.5 cm cell
extern Sonar S;
float sw_elv(float s, int beam), sw_elv0(float s), sw_elmin(void);
float sw_leaves(int ia, int ik, float slope);   // what is left of an echo's amplitude after both ways through the plants
void sw_rot(float yaw, float pitch, float roll, float tilt, float M[9]);
// things of any shape, in mesh.c
int sw_things_look(float sx, float sy, float sz, float yaw);
void sw_things_top(float *top, int nx, int ny, float cell);      // raises a coarse map to the top of every thing
void sw_things_near(float *near, int n, float az0, float daz);
int sw_things_hide(float x, float y, float z, float slack);
void sw_things_echo(float sx, float sy, float sz, float yaw, const float M[9], float *re, float *im, int stride, const float *hz, int na, float az0, float daz, float hstep, int nh, int mode);
