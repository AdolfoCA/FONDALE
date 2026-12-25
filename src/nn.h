#pragma once
void conv3(const float *in, int ci, int h, int w, const float *k, const float *bias, float *out, int co, int st);
void conv1(const float *in, int ci, int n, const float *k, const float *bias, float *out, int co);
void relu(float *a, size_t n);
void upsample2(const float *in, int c, int h, int w, float *out);
const float *weights(int slot);
enum { W_IMAGINE, W_FINDER, W_PAINTER, W_PLANNER };
