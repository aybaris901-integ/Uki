/* Heat test load shaped like training math: dense float products near the core's vector peak, plus memory traffic.
 * It trains nothing. GCC/Clang vector extensions: NEON on ARM, SSE/AVX on the host where it is unit-tested. */
#include "load.h"

typedef float v4 __attribute__((vector_size(16), aligned(4)));
#define MR 4  /* rows of a per kernel call */
#define NR 16 /* columns of b per kernel call: 4 vectors */

static void kernel(size_t n, const float *a, const float *bp, float *c) {
    v4 r[MR][4] = {0};
    for (size_t k = 0; k < n; k++) {
        const v4 *b = (const v4 *) (bp + k * NR);
        for (int i = 0; i < MR; i++) {
            float s = a[(size_t) i * n + k];
            v4 x = {s, s, s, s};
            r[i][0] += x * b[0];
            r[i][1] += x * b[1];
            r[i][2] += x * b[2];
            r[i][3] += x * b[3];
        }
    }
    for (int i = 0; i < MR; i++) {
        v4 *o = (v4 *) (c + (size_t) i * n);
        for (int j = 0; j < 4; j++) o[j] += r[i][j];
    }
}

void uki_gemm(size_t n, const float *a, const float *b, float *c, float *scratch) {
    for (size_t j = 0; j < n; j += NR) {
        for (size_t k = 0; k < n; k++)
            for (size_t q = 0; q < NR; q++) scratch[k * NR + q] = b[k * n + j + q];
        for (size_t i = 0; i < n; i += MR) kernel(n, a + i * n, scratch, c + i * n + j);
    }
}

float uki_stream(size_t m, float *x) {
    float s = 0;
    for (size_t i = 0; i < m; i++) {
        s += x[i];
        x[i] = x[i] * 0.999f + 0.001f;
    }
    return s;
}
