// Two local GOT slots. No libc, constructors, callbacks or algorithm changes.
#include <stdint.h>
#include <stdatomic.h>

#define PUBLIC __attribute__((visibility("default")))
typedef void *(*Loader)(const char *, int, const void *);
typedef void *(*ExtLoader)(const char *, int, const void *);
static Loader original_loader;
static ExtLoader namespace_loader;
static uintptr_t expected_return;
static uintptr_t helper_constructor_return, helper_retry_return;
static const void *private_ext;
static _Atomic uint64_t enabled, configured;
// total, private attempts, private success, private failure, forwarded, active.
static _Atomic uint64_t counters[12];
static const char original_path[] = "/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so";
static const char private_path[] = "/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/com.xiaomi.plugin.legendST.so";
static const char original_helper[] = "/odm/lib64/libmetadataHelper.so";
static const char private_helper[] = "/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so";

static int exact_path(const char *path, const char *expected) {
    if (!path) return 0;
    for (unsigned i = 0; ; ++i) {
        if (path[i] != expected[i]) return 0;
        if (!expected[i]) return 1;
    }
}

PUBLIC int leica_m9_configure(uintptr_t caller, uintptr_t constructor, uintptr_t retry,
        const void *ext, Loader loader, ExtLoader extloader) {
    if (!caller || !constructor || !retry || ((caller | constructor | retry) & 3) ||
            caller == constructor || caller == retry || constructor == retry ||
            !ext || !loader || !extloader || atomic_load(&configured)) return -1;
    expected_return = caller;
    helper_constructor_return = constructor;
    helper_retry_return = retry;
    private_ext = ext;
    original_loader = loader;
    namespace_loader = extloader;
    atomic_store(&configured, 1);
    atomic_store_explicit(&enabled, 1, memory_order_release);
    return 0;
}

static void *dispatch(const char *path, int flags, const void *caller, int helper) {
    _Atomic uint64_t *stats = counters + (helper ? 6 : 0);
    atomic_fetch_add(&stats[5], 1);
    atomic_fetch_add(&stats[0], 1);
    void *result;
    if (atomic_load_explicit(&enabled, memory_order_acquire) &&
            (helper ? (flags == 0x102 && ((uintptr_t)caller == helper_constructor_return ||
                (uintptr_t)caller == helper_retry_return) && exact_path(path, original_helper)) :
                ((uintptr_t)caller == expected_return && exact_path(path, original_path)))) {
        atomic_fetch_add(&stats[1], 1);
        result = namespace_loader(helper ? private_helper : private_path, flags, private_ext);
        atomic_fetch_add(&stats[result ? 2 : 3], 1);
    } else {
        atomic_fetch_add(&stats[4], 1);
        result = original_loader(path, flags, caller);
    }
    atomic_fetch_sub(&stats[5], 1);
    return result;
}

PUBLIC __attribute__((noinline)) void *leica_m9_dlopen(const char *path, int flags) {
    return dispatch(path, flags, __builtin_extract_return_addr(__builtin_return_address(0)), 0);
}

PUBLIC __attribute__((noinline)) void *leica_m9_helper_dlopen(const char *path, int flags) {
    return dispatch(path, flags, __builtin_extract_return_addr(__builtin_return_address(0)), 1);
}

PUBLIC uint64_t leica_m9_disable(void) {
    atomic_store_explicit(&enabled, 0, memory_order_release);
    return atomic_load(&counters[5]) + atomic_load(&counters[11]);
}

PUBLIC const void *leica_m9_stats(void) { return counters; }
