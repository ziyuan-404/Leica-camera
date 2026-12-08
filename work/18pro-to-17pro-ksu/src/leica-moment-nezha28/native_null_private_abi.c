// Ponytail full: offline contract candidate for three owned-clone bridges.
// Production is fail-closed: C++ unwind/partial construction and cross-return
// shadow lifetime are not proven. HOST_CONTRACT enables only mock vendor calls.
// NULL-private only; no installer, inline hooks, owner fabrication or hot unload.
#include <stdint.h>
uint64_t leica_abi_disable(void);
uint64_t leica_abi_ready(void);
#define LEICA_EXTRA_DISABLE() leica_abi_disable()
#define LEICA_ABI_READY() leica_abi_ready()
#include "native_bootstrap.c"

typedef _Bool (*MiaMethod)(void *,void *);
typedef int32_t (*StatusMethod)(void *,void *);
struct abi_helpers {
    void (*string_copy)(void *,const void *,uint64_t);
    int64_t (*retain)(int64_t,void *);
    void (*mia_destroy)(void *);
    void (*pre_copy)(void *,const void *);
    void (*pre_destroy)(void *);
    void (*map_copy)(void *,const void *,const void *);
    void (*request_destroy)(void *);
    void (*vector_copy)(void *,const void *,const void *,uint64_t);
};
struct abi_slot {unsigned kind;uint64_t va;};
struct abi_spec {const char *path,*id;uint64_t method[3],connect;uint32_t mia_hash;unsigned count;struct abi_slot slots[15];};
static const struct abi_spec abi_specs[6]={
    {"/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamformatconvertor.so","50a4ba45bedc612fcfe1596d99e2dedd",{0x21028,0x2e064,0x32724},0x20cf8,0xcdc11a33,9,{{0,0x60948},{0,0x60c60},{0,0x61598},{1,0x60940},{1,0x60c58},{1,0x61590},{2,0x60960},{2,0x60c78},{2,0x615b0}}},
    {"/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcammfnr.so","c2ad6a0b1e2026909ce3e89479173aec",{0x21034,0x33dc0,0x38480},0x20cf8,0x66e1783b,15,{{0,0x64948},{0,0x64c60},{0,0x64fc0},{0,0x652d8},{0,0x65bf8},{1,0x64940},{1,0x64c58},{1,0x64fb8},{1,0x652d0},{1,0x65bf0},{2,0x64960},{2,0x64c78},{2,0x64fd8},{2,0x652f0},{2,0x65c10}}},
    {"/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamjpeg.so","1c206649e8724e9a99ab17e63ec59c4a",{0x1d028,0x27b4c,0x20548},0x1ccf8,0x4fd9109c,10,{{0,0x58948},{0,0x58c60},{0,0x58f90},{0,0x592a8},{1,0x58940},{1,0x58c58},{1,0x58f88},{1,0x592a0},{2,0x58960},{2,0x58c78}}},
    {"/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so","5c5b9f75f7d8c7de4fc0b06100e36211",{0x6568,0x0,0x0},0x4160,0x6d843ff8,1,{{0,0xc6e8}}},
    {"/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so","60ccc9ca97a4613ab439501e5c67698f",{0x11d10,0x0,0x0},0xc288,0xa05d66b6,1,{{0,0x208c8}}},
    {DIR "com.xiaomi.plugin.legendST.so","610bba80296baa57f128bbc721436157",{0xbabc,0x0,0x0},0x8160,0xebe90b6b,1,{{0,0x106e8}}}
};
static struct abi_helpers abi_ops;
static struct leica_native_image abi_engine;
static uintptr_t abi_methods[6][3];
static struct leica_native_image abi_sources[6];
static void *abi_handles[7]; // exact target engine and six exact existing source DSOs.
static _Atomic uint64_t abi_prepared,abi_prepare_attempted,abi_disabled,abi_attempted,abi_published;
// Per-kind calls, bridged, source forwarded, private rejected, shape rejected, returned, active.
static _Atomic uint64_t abi_counts[3][7];
static int abi_fail(unsigned error){atomic_store_explicit(&abi_disabled,1,memory_order_release);return fail(error);}
#ifdef LEICA_ABI_HOST_CONTRACT
static void bytes_copy(void *dst,const void *src,size_t n){unsigned char*d=dst;const unsigned char*s=src;for(size_t i=0;i<n;i++)d[i]=s[i];}
static void bytes_zero(void *dst,size_t n){unsigned char*d=dst;for(size_t i=0;i<n;i++)d[i]=0;}
static int abi_map(const unsigned char *p,uint64_t *count){
    uintptr_t begin=word(p,8),root=word(p+8,8);*count=word(p+16,8);
    if(*count>4096)return 0;
    if(!*count)return !root&&begin==(uintptr_t)p+8;
    return begin&&root&&begin!=(uintptr_t)p+8&&word((const unsigned char *)root+16,8)==(uintptr_t)p+8;
}
static int abi_string(const unsigned char *p,const void **data,uint64_t *size){
    if(p[0]&1){*size=word(p+8,8);*data=(const void *)(uintptr_t)word(p+16,8);}
    else {*size=p[0]>>1;*data=p+1;if(*size>22)return 0;}
    return *size<=4096&&*data;
}
static int abi_pair(const unsigned char *p){
    uintptr_t owner=word(p+8,8);if(!owner)return 1;
    int64_t count=(int64_t)word((const unsigned char *)owner+8,8);return count>=0&&count<=1000000;
}
static void abi_copy_pair(unsigned char *dst,const unsigned char *src){
    uintptr_t owner=word(src+8,8);if(owner)abi_ops.retain(1,(void *)(owner+8));bytes_copy(dst,src,16);
}
static int abi_self(unsigned index,const void *self){
    if(!self)return 0;
    uintptr_t vptr=word(self,8);const struct abi_spec *spec=abi_specs+index;
    for(unsigned i=0;i<spec->count;i++)if(spec->slots[i].kind==0&&vptr==(uintptr_t)abi_sources[index].base+spec->slots[i].va-0x10)return 1;
    return 0;
}
static int32_t abi_call(unsigned index,unsigned kind,void *self,void *argument){
    if(kind==0)return ((MiaMethod)abi_methods[index][0])(self,argument);
    return ((StatusMethod)abi_methods[index][kind])(self,argument);
}
#endif
// Exact native return registers: needPreProcess bool, preProcess -1, V1 1.
// Request failure callbacks remain unproven; production never publishes these.
static int32_t abi_reject(unsigned kind){return kind==0?0:(kind==1?-1:1);}
static int32_t abi_dispatch(unsigned index,unsigned kind,void *self,void *argument,uintptr_t caller){
    if(index>=6||kind>=3||!abi_methods[index][kind]||!atomic_load_explicit(&abi_prepared,memory_order_acquire))return abi_reject(kind);
    _Atomic uint64_t *c=abi_counts[kind];atomic_fetch_add(c+0,1);
#ifndef LEICA_ABI_HOST_CONTRACT
    (void)self;(void)argument;(void)caller;atomic_fetch_add(c+4,1);return abi_reject(kind);
#else
    uintptr_t base=(uintptr_t)abi_engine.base;
    if(!argument||!abi_self(index,self)){atomic_fetch_add(c+4,1);return abi_reject(kind);}
    if(caller<base||caller-base>=abi_engine.size){
        const struct leica_native_image *source=abi_sources+index;
        if(caller<(uintptr_t)source->base||!mapped(source,caller-(uintptr_t)source->base,4,5)){atomic_fetch_add(c+4,1);return abi_reject(kind);}
        atomic_fetch_add(c+2,1);return abi_call(index,kind,self,argument);
    }
    // A disabled bridge may never forward a target-sized object to source code.
    static const uint64_t target_returns[3]={0x110744,0x1546e8,0x11edec};
    if(atomic_load_explicit(&abi_disabled,memory_order_acquire)||caller-base!=target_returns[kind]){
        atomic_fetch_add(c+4,1);return abi_reject(kind);
    }
    const unsigned char *original=argument;unsigned private_offset=kind==0?0x80:(kind==1?0x48:0x70);
    if(word(original+private_offset,8)){atomic_fetch_add(c+3,1);return abi_reject(kind);}
    _Alignas(16) unsigned char clone[0x90];bytes_zero(clone,sizeof(clone));
    uint64_t inputs=0,outputs=0,names=0,size=0;const void *data=0;
    if(kind==0){
        if(!abi_string(original,&data,&size)||!abi_pair(original+0x18)||!abi_pair(original+0x28)){atomic_fetch_add(c+4,1);return 0;}
        abi_ops.string_copy(clone,data,size);abi_copy_pair(clone+0x18,original+0x18);abi_copy_pair(clone+0x28,original+0x28);
        bytes_copy(clone+0x38,original+0x38,0x50);
    }else{
        if(!abi_map(original,&inputs)||!abi_map(original+0x18,&outputs)){atomic_fetch_add(c+4,1);return abi_reject(kind);}
        if(kind==1){abi_ops.pre_copy(clone,original);}
        else{
            uintptr_t begin=word(original+0x30,8),end=word(original+0x38,8);
            if(!abi_ops.vector_copy||end<begin||(end-begin)%24||(end-begin)>24*4096){atomic_fetch_add(c+4,1);return abi_reject(kind);}
            names=(end-begin)/24;
            *(uintptr_t *)(clone+0)=(uintptr_t)clone+8;*(uintptr_t *)(clone+0x18)=(uintptr_t)clone+0x20;
            bytes_copy(clone+0x48,original+0x48,0x30);
            abi_ops.map_copy(clone,(const void *)(uintptr_t)word(original,8),original+8);
            abi_ops.map_copy(clone+0x18,(const void *)(uintptr_t)word(original+0x18,8),original+0x20);
            abi_ops.vector_copy(clone+0x30,(const void *)begin,(const void *)end,names);
        }
        // Exact extra owner stays NULL; private raw pointer was rejected above.
        *(uintptr_t *)(clone+(kind==1?0x50:0x78))=0;
    }
    atomic_fetch_add(c+1,1);atomic_fetch_add(c+6,1);
    int32_t status=abi_call(index,kind,self,clone);
    if(kind==0)abi_ops.mia_destroy(clone);
    else if(kind==1)abi_ops.pre_destroy(clone);
    else abi_ops.request_destroy(clone);
    atomic_fetch_add(c+5,1);atomic_fetch_sub(c+6,1);return status;
#endif
}
// Original caller LR is captured at each actual vtable entry, before calling C helpers.
#define ABI_MIA(I) static __attribute__((noinline)) _Bool abi_entry_##I##_0(void*s,void*p){return abi_dispatch(I,0,s,p,(uintptr_t)__builtin_extract_return_addr(__builtin_return_address(0)))!=0;}
#define ABI_STATUS(I,K) static __attribute__((noinline)) int32_t abi_entry_##I##_##K(void*s,void*p){return abi_dispatch(I,K,s,p,(uintptr_t)__builtin_extract_return_addr(__builtin_return_address(0)));}
ABI_MIA(0) ABI_STATUS(0,1) ABI_STATUS(0,2)
ABI_MIA(1) ABI_STATUS(1,1) ABI_STATUS(1,2)
ABI_MIA(2) ABI_STATUS(2,1) ABI_STATUS(2,2)
ABI_MIA(3) ABI_MIA(4) ABI_MIA(5)
static const uintptr_t abi_entries[6][3]={{(uintptr_t)abi_entry_0_0,(uintptr_t)abi_entry_0_1,(uintptr_t)abi_entry_0_2},{(uintptr_t)abi_entry_1_0,(uintptr_t)abi_entry_1_1,(uintptr_t)abi_entry_1_2},{(uintptr_t)abi_entry_2_0,(uintptr_t)abi_entry_2_1,(uintptr_t)abi_entry_2_2},{(uintptr_t)abi_entry_3_0,0,0},{(uintptr_t)abi_entry_4_0,0,0},{(uintptr_t)abi_entry_5_0,0,0}};
PUBLIC int leica_abi_prepare(const struct leica_native_image *engine){
    if(!atomic_load(&state.staged)||atomic_load(&state.stopped)||atomic_load(&abi_disabled)||atomic_exchange(&abi_prepare_attempted,1))return -1;
    if(!engine||!image(engine,ENGINE))return abi_fail(20);
    const struct guard helpers[]={
        {ENGINE,0xb2be0,"3f2303d5fd7bbda9f65701a9f44f02a9"},{ENGINE,0x1ca8c0,"5f2403d5900000d010427c3970000034"},{ENGINE,0x111a70,"3f2303d5fd7bbea9f44f01a9fd030091"},
        {ENGINE,0x111b20,"3f2303d5fd7bbca9f85f01a9f65702a9"},{ENGINE,0x111ca0,"3f2303d5fd7bbea9f44f01a9fd030091"},{ENGINE,0x1548c0,"3f2303d5ff8302d1fd7b04a9fc6f05a9"},
        {ENGINE,0x10ac30,"3f2303d5fd7bbda9f50b00f9f44f02a9"},{ENGINE,0x110740,"e0003fd6f6a340f9f303002a760100b4"},
        {ENGINE,0x1546d4,"8e0240f9cd0540f9e1230091e00314aa"}};
    for(unsigned i=0;i<sizeof(helpers)/sizeof(*helpers);i++)if(!instruction(engine,helpers+i))return abi_fail(20);
#ifndef LEICA_ABI_HOST_CONTRACT
    // An identity check cannot prove exception cleanup or shadow-body lifetime.
    // Fail before pinning helpers or allowing publication, with no override API.
    return abi_fail(22);
#endif
    abi_handles[6]=api.caller_load(engine->path,6,engine->base+0xb2be0);
    if(!abi_handles[6]||api.symbol(abi_handles[6],"_ZN7mialgo27MiaNodeD2Ev")!=engine->base+0x142e80)return abi_fail(20);
    abi_engine=*engine;abi_engine.path=paths[ENGINE];
    abi_ops=(struct abi_helpers){(void *)engine->base+0xb2be0,(void *)engine->base+0x1ca8c0,(void *)engine->base+0x111a70,
        (void *)engine->base+0x111b20,(void *)engine->base+0x111ca0,(void *)engine->base+0x1548c0,(void *)engine->base+0x10ac30,0};
    if(atomic_load(&state.stopped))return abi_fail(20);
    atomic_store_explicit(&abi_prepared,1,memory_order_release);return 0;
}
PUBLIC int leica_abi_arm(unsigned index,const struct leica_native_image *source,const struct leica_native_range *ranges,uint64_t count,uint64_t page_size){
    if(index>=6||!source||!ranges||!atomic_load(&abi_prepared)||atomic_load(&abi_disabled)||atomic_load(&state.stopped))return -1;
    uint64_t bit=1ULL<<index;if(atomic_fetch_or(&abi_attempted,bit)&bit)return -1;
    const struct abi_spec *spec=abi_specs+index;if(count!=spec->count||!identity(source,spec->path,spec->id))return abi_fail(21);
    struct guard guard={0,spec->method[0],"3f2303d5ff4303d1fd7b0aa9f55b00f9"};
    if(!instruction(source,&guard)||!mapped(source,spec->method[0],0x1d0,5))return abi_fail(21);
    uint32_t hash=0x811c9dc5;for(unsigned i=0;i<0x1d0;i++)hash=(hash^source->base[spec->method[0]+i])*0x1000193;
    if(hash!=spec->mia_hash)return abi_fail(21);
    if(index<3){
        guard.va=spec->method[1];guard.hex="3f2303d5e923b96dfd7b01a9fc6f02a9";if(!instruction(source,&guard))return abi_fail(21);
        guard.va=spec->method[2];guard.hex=index==2?"3f2303d5ffc304d1eb2b0b6de9230c6d":"3f2303d5fd7bbaa9fc6f01a9fa6702a9";if(!instruction(source,&guard))return abi_fail(21);
    }
    if(index==0){guard.va=0x2985c;guard.hex="3f2303d5ff4302d1fd7b05a9f85f06a9";if(!instruction(source,&guard))return abi_fail(21);}
    if(index<3&&index!=0&&!abi_ops.vector_copy)return abi_fail(21);
    for(unsigned i=0;i<spec->count;i++){
        const struct abi_slot *slot=spec->slots+i;
        if(!page_valid(source,slot->va,(uintptr_t)source->base+spec->method[slot->kind],(uintptr_t)abi_entries[index][slot->kind],ranges+i,page_size))return abi_fail(21);
    }
    // Caller-bound NOLOAD pins the exact source mapping, including source vector helper.
    abi_handles[index]=api.caller_load(source->path,6,source->base+spec->method[0]);
    if(!abi_handles[index]||api.symbol(abi_handles[index],"miviconnect")!=source->base+spec->connect)return abi_fail(21);
    abi_sources[index]=*source;abi_sources[index].path=spec->path;
    for(unsigned k=0;k<3;k++)abi_methods[index][k]=spec->method[k]?(uintptr_t)(source->base+spec->method[k]):0;
    if(index==0)abi_ops.vector_copy=(void *)(source->base+0x2985c);
    atomic_thread_fence(memory_order_release);
    if(atomic_load(&state.stopped)||atomic_load(&abi_disabled))return abi_fail(21);
    for(unsigned i=0;i<spec->count;i++){
        const struct abi_slot *slot=spec->slots+i;
        if(publish(source,slot->va,(uintptr_t)source->base+spec->method[slot->kind],(uintptr_t)abi_entries[index][slot->kind],ranges+i,page_size))return abi_fail(21);
    }
    atomic_fetch_or_explicit(&abi_published,bit,memory_order_release);return 0;
}
// No ready-mask bypass. Even host mock publication does not attest vendor safety.
PUBLIC uint64_t leica_abi_ready(void){return 0;}
PUBLIC uint64_t leica_abi_blockers(void){return 3;} // bit0: shadow lifetime; bit1: C++ exceptions/partial construction.
PUBLIC uint64_t leica_abi_disable(void){atomic_store_explicit(&abi_disabled,1,memory_order_release);uint64_t active=0;for(unsigned k=0;k<3;k++)active+=atomic_load(abi_counts[k]+6);return active;}
PUBLIC const void *leica_abi_stats(void){return abi_counts;}
