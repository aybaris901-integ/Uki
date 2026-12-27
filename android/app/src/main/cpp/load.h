#ifndef UKI_LOAD_H
#define UKI_LOAD_H
#include <stddef.h>
/* c += a * b, n x n, row-major. n must be a multiple of 16. scratch: n * 16 floats. */
void uki_gemm(size_t n, const float *a, const float *b, float *c, float *scratch);
/* Reads and rewrites m floats: main-memory traffic, as when weights are streamed layer by layer. */
float uki_stream(size_t m, float *x);
#endif
