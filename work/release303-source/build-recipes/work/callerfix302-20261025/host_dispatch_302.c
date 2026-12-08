#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Include the production selector so the harness exercises its actual dispatch. */
#include "../../work/18pro-to-17pro-ksu/src/leica-moment-nezha28/legend_final_selector.c"

static unsigned source_calls;
static unsigned target_calls;
static int sentinel;

static void source_cb(void *self, const void *name, const void *metadata,
        void *nodes, void *through, void *ports) {
    (void)self; (void)name; (void)metadata; (void)nodes; (void)through; (void)ports;
    source_calls++;
}

static void target_cb(void *self, const void *name, const void *metadata,
        void *nodes, void *through, void *ports) {
    (void)self; (void)name; (void)metadata; (void)nodes; (void)through; (void)ports;
    target_calls++;
}

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    uintptr_t configured = (uintptr_t)strtoull(argv[1], NULL, 0);
    uintptr_t actual = (uintptr_t)strtoull(argv[2], NULL, 0);
    const char *name = argv[3];
    size_t length = strlen(name);
    unsigned char object[32] = {0};
    if (length <= 15) {
        object[0] = (unsigned char)(length << 1);
        memcpy(object + 1, name, length);
    } else {
        const uint64_t n = length;
        const char *p = name;
        object[0] = 1;
        memcpy(object + 8, &n, sizeof(n));
        memcpy(object + 16, &p, sizeof(p));
    }
    if (leica_final_prepare(configured, source_cb, &sentinel) != 0) return 3;
    if (leica_final_set_target(target_cb) != 0) return 4;
    dispatch(&sentinel, object, &sentinel, &sentinel, &sentinel, &sentinel, actual);
    printf("{\"sourceCalls\":%u,\"targetCalls\":%u}\n", source_calls, target_calls);
    return 0;
}
