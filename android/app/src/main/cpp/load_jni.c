#include <jni.h>
#include <stdlib.h>
#include "load.h"

typedef struct {
    size_t n, m;
    float *a, *b, *c, *scratch, *stream;
} work;

static void release(work *w) {
    if (!w) return;
    free(w->a); free(w->b); free(w->c); free(w->scratch); free(w->stream);
    free(w);
}

JNIEXPORT jlong JNICALL
Java_online_getuki_night_SyntheticLoadEngine_create(JNIEnv *env, jclass cls, jint n, jint streamFloats) {
    (void) env; (void) cls;
    work *w = calloc(1, sizeof *w);
    if (!w) return 0;
    w->n = (size_t) n;
    w->m = (size_t) streamFloats;
    size_t nn = w->n * w->n;
    w->a = malloc(nn * sizeof(float));
    w->b = malloc(nn * sizeof(float));
    w->c = calloc(nn, sizeof(float));
    w->scratch = malloc(w->n * 16 * sizeof(float));
    w->stream = malloc(w->m * sizeof(float));
    if (!w->a || !w->b || !w->c || !w->scratch || !w->stream) {
        release(w);
        return 0;
    }
    for (size_t i = 0; i < nn; i++) {
        w->a[i] = (float) (i % 13) * 0.01f - 0.06f;
        w->b[i] = (float) (i % 7) * 0.01f - 0.03f;
    }
    for (size_t i = 0; i < w->m; i++) w->stream[i] = 1.0f;
    return (jlong) (intptr_t) w;
}

/* One worker's share of a step: `reps` products, then one pass over the streamed buffer. */
JNIEXPORT jfloat JNICALL
Java_online_getuki_night_SyntheticLoadEngine_work(JNIEnv *env, jclass cls, jlong h, jint reps) {
    (void) env; (void) cls;
    work *w = (work *) (intptr_t) h;
    for (size_t i = 0; i < w->n * w->n; i++) w->c[i] = 0; /* stays finite over a whole night */
    for (jint r = 0; r < reps; r++) uki_gemm(w->n, w->a, w->b, w->c, w->scratch);
    return w->c[w->n + 1] + uki_stream(w->m, w->stream);
}

JNIEXPORT void JNICALL
Java_online_getuki_night_SyntheticLoadEngine_destroy(JNIEnv *env, jclass cls, jlong h) {
    (void) env; (void) cls;
    release((work *) (intptr_t) h);
}
