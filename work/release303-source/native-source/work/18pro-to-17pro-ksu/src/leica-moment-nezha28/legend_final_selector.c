// Select one complete original Final. No container edits or fabricated return.
#include <stdint.h>
#include <stdatomic.h>
#define PUBLIC __attribute__((visibility("default")))
typedef void (*Final)(void *, const void *, const void *, void *, void *, void *);
static Final source_final;
static void *source_pruner;
static uintptr_t expected_return;
static _Atomic(Final) target_trampoline;
static _Atomic uint64_t enabled, prepared;
// total, source selected, source completed, target forwarded, active.
static _Atomic uint64_t counters[5];
static const char m9[]="legendsnapshot";
static const char m3[]="legendmonopansnapshot";

static int exact_name(const void *object) {
    if (!object) return 0;
    const unsigned char *bytes=object;
    uint64_t length;
    const char *data;
    if (bytes[0]&1) {
        const uint64_t *words=object;
        length=words[1]; data=(const char *)(uintptr_t)words[2];
    } else {
        length=bytes[0]>>1; data=(const char *)(bytes+1);
    }
    const char *expected;
    if (length==sizeof(m9)-1) expected=m9;
    else if (length==sizeof(m3)-1) expected=m3;
    else return 0;
    if (!data) return 0;
    for (uint64_t i=0;i<length;i++) if (data[i]!=expected[i]) return 0;
    return 1;
}

PUBLIC int leica_final_prepare(uintptr_t caller, Final source, void *pruner) {
    if (!caller || (caller&3) || !source || !pruner || atomic_load(&prepared)) return -1;
    expected_return=caller; source_final=source; source_pruner=pruner;
    atomic_store_explicit(&prepared,1,memory_order_release);
    return 0;
}

PUBLIC int leica_final_set_target(Final target) {
    if (!target || !atomic_load_explicit(&prepared,memory_order_acquire) ||
            atomic_load(&target_trampoline)) return -1;
    atomic_store_explicit(&enabled,1,memory_order_relaxed);
    atomic_store_explicit(&target_trampoline,target,memory_order_release);
    return 0;
}

static void dispatch(void *self,const void *name,const void *metadata,void *nodes,
        void *through,void *ports,uintptr_t caller) {
    atomic_fetch_add(&counters[4],1);
    atomic_fetch_add(&counters[0],1);
    Final target;
    // replaceFast returns the original trampoline before JS can publish it.
    // Concurrent native entrants wait only for that publication; no JS callback.
    while (!(target=atomic_load_explicit(&target_trampoline,memory_order_acquire))) {}
    if (atomic_load_explicit(&enabled,memory_order_acquire) &&
            caller==expected_return && exact_name(name)) {
        atomic_fetch_add(&counters[1],1);
        source_final(source_pruner,name,metadata,nodes,through,ports);
        atomic_fetch_add(&counters[2],1);
    } else {
        atomic_fetch_add(&counters[3],1);
        target(self,name,metadata,nodes,through,ports);
    }
    atomic_fetch_sub(&counters[4],1);
}

PUBLIC __attribute__((noinline)) void leica_final_select(void *self,const void *name,
        const void *metadata,void *nodes,void *through,void *ports) {
    dispatch(self,name,metadata,nodes,through,ports,
        (uintptr_t)__builtin_extract_return_addr(__builtin_return_address(0)));
}
PUBLIC uint64_t leica_final_disable(void) {
    atomic_store_explicit(&enabled,0,memory_order_release);
    return atomic_load(&counters[4]);
}
PUBLIC const void *leica_final_stats(void) { __asm__ volatile("nop"); return counters; }
