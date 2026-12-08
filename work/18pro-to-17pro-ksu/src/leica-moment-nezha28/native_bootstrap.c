// Ponytail full: migrate only proven namespace and three data-slot publications.
// Explicit entry points only. The caller binds platform APIs and supplies live,
// readable module/map views outside loader callbacks. No automatic injection.
#include <stdint.h>
#include <stddef.h>
#include <stdatomic.h>
#define PUBLIC __attribute__((visibility("default")))
#define ROOT "/data/vendor/camera/leica-moment-nezha28/m9-runtime"
#define DIR ROOT "/lib/"
#ifndef LEICA_EXTRA_DISABLE
#define LEICA_EXTRA_DISABLE() 0
#endif
#ifndef LEICA_ABI_READY
#define LEICA_ABI_READY() 7
#endif
typedef void (*Final)(void *,const void *,const void *,void *,void *,void *);
typedef void *(*Loader)(const char *,int,const void *);
typedef void *(*ExtLoader)(const char *,int,const void *);
extern int leica_final_prepare(uintptr_t,Final,void *);
extern int leica_final_set_target(Final);
extern void leica_final_select(void *,const void *,const void *,void *,void *,void *);
extern uint64_t leica_final_disable(void);
extern int leica_m9_configure(uintptr_t,uintptr_t,uintptr_t,const void *,Loader,ExtLoader);
extern void *leica_m9_dlopen(const char *,int);
extern void *leica_m9_helper_dlopen(const char *,int);
extern uint64_t leica_m9_disable(void);

struct leica_native_api {
    uint64_t version; // 1; all functions must be real, pre-resolved platform APIs.
    void *(*create)(const char *,const char *,const char *,uint64_t,const char *,void *);
    _Bool (*link)(void *,void *,const char *);
    ExtLoader load;
    void *(*symbol)(void *,const char *);
    Loader caller_load;
    int (*protect)(void *,size_t,int);
};
struct leica_native_image {const unsigned char *base;uint64_t size;const char *path;};
struct leica_native_range {uintptr_t base;uint64_t size;uint64_t protection;};
// Slots remain resident even after failure/disable. No pointer/page access at stop.
struct leica_native_state {
    _Atomic uint64_t attempted,staged,stopped,final_attempted,m9_attempted;
    _Atomic uint64_t handles,slots_attempted,slots_published,protection_failures;
    _Atomic uint64_t error; // stage 1..5; identity 10; guard 11; pin 12; arm 13; page 14.
};
static struct leica_native_state state;
static struct leica_native_api api;
static void *handles[13]; // 12 source/QNN handles plus exact target NOLOAD pin.
static uint64_t ext[2][6]; // android_dlextinfo flags + namespace at byte 40.
static const char shared[]="libc.so:libm.so:libdl.so:liblog.so:libz.so:libcutils.so:libutils.so:libcamera_metadata.so:libcom.xiaomi.pluginutils.so:libcom.xiaomi.metadatautils.so:libcom.xiaomi.debug.so:com.xiaomi.camdfx.so:libcamlog.so:libcom.xiaomi.cam.miexifmgr.so:libcameraopt_stub.so:libc++.so:libOpenCL.so:libcdsprpc.so:libmicamera_adapter.so";
static const char shared_qnn[]="libc.so:libm.so:libdl.so:liblog.so:libz.so:libcutils.so:libutils.so:libcamera_metadata.so:libcom.xiaomi.pluginutils.so:libcom.xiaomi.metadatautils.so:libcom.xiaomi.debug.so:com.xiaomi.camdfx.so:libcamlog.so:libcom.xiaomi.cam.miexifmgr.so:libcameraopt_stub.so:libc++.so:libOpenCL.so:libcdsprpc.so:libmicamera_adapter.so:libQnnHtp.so:libQnnSystem.so:libQnnHtpV81Stub.so";
static const char *const files[12]={"libQnnHtp.so","libQnnSystem.so","libQnnHtpV81Stub.so",DIR "libc++_shared.so",DIR "libmialgo_utils.so",DIR "libLMSceneSeg.so",DIR "libmetatagwrapper.so",DIR "libmetadataHelper.so",DIR "libmialgo_styletrans.so",DIR "com.xiaomi.plugin.legendST.so",DIR "libmetatagwrapper.so",DIR "libmialgoengine_custom.so"};
static const char final_symbol[]="_ZN7mialgo223QcomPrunerCustomization14customizeFinalERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEENS1_10shared_ptrI10MiMetadataEERNS1_6vectorIS7_NS5_IS7_EEEERNS1_3mapIS7_NSD_INS_11throughPathENS5_ISI_EEEENS1_4lessIS7_EENS5_INS1_4pairIS8_SK_EEEEEERNSH_IS7_NS1_3setINS_11disablePortENSL_IST_EENS5_IST_EEEESM_NS5_INSN_IS8_SW_EEEEEE";
enum {ENGINE,TARGET,UTILS,DL,SOURCE,ST,HELPER,METATAG,STYLE,QNN_HTP,QNN_SYSTEM,QNN_STUB,IMAGE_COUNT};
static const char *const paths[IMAGE_COUNT]={"/odm/lib64/libmialgoengine.so","/odm/lib64/libmialgoengine_custom.so","/odm/lib64/libcom.xiaomi.pluginutils.so","/apex/com.android.runtime/lib64/bionic/libdl.so",DIR "libmialgoengine_custom.so",DIR "com.xiaomi.plugin.legendST.so",DIR "libmetadataHelper.so",DIR "libmetatagwrapper.so",DIR "libmialgo_styletrans.so","/odm/lib64/libQnnHtp.so","/odm/lib64/libQnnSystem.so","/odm/lib64/libQnnHtpV81Stub.so"};
static const char *const ids[IMAGE_COUNT]={"4005a05d8f264351c50719b41e5ebb60","588a1d0e6fb12c85b4965a9c6953bb72","38901992031c2fd9a124c8ea8c6a9853","43bc85b43a74828fb4551ddc0b85d870","30642adbe0c90d1e7786bf5ed493b1bc","610bba80296baa57f128bbc721436157","f104c12664f3260b6238fe1901654a59","1e4324525c32df80ae4613d9f2a0210d","f785fa644b7e5d83b1d047efa44b742743b34934","044fa30a8c20befb","ccf07da702264f01","28c6bd2fd3fb1082"};
static int fail(unsigned error){atomic_store(&state.error,error);leica_final_disable();leica_m9_disable();return -1;}
static int same(const char *a,const char *b){if(!a)return 0;for(unsigned i=0;i<512;i++){if(a[i]!=b[i])return 0;if(!b[i])return 1;}return 0;}
static uint64_t word(const unsigned char *p,unsigned n){uint64_t out=0;for(unsigned i=0;i<n;i++)out|=(uint64_t)p[i]<<(8*i);return out;}
static int bound(const struct leica_native_image *m,uint64_t va,uint64_t n){return m->base&&va<=m->size&&n<=m->size-va;}
static int mapped(const struct leica_native_image *m,uint64_t va,uint64_t n,unsigned flags){
    if(!bound(m,va,n))return 0;
    uint64_t off=word(m->base+32,8),count=word(m->base+56,2);
    for(uint64_t i=0;i<count;i++){
        const unsigned char *p=m->base+off+i*56;uint64_t start=word(p+16,8),size=word(p+40,8);
        if(word(p,4)==1&&(word(p+4,4)&flags)==flags&&va>=start&&va-start<=size&&n<=size-(va-start))return 1;
    }return 0;
}
static int identity(const struct leica_native_image *m,const char *path,const char *expected_id){
    if(!same(m->path,path)||m->size<64||m->size>0x20000000||!bound(m,0,64))return 0;
    const unsigned char *b=m->base;
    if(word(b,4)!=0x464c457f||b[4]!=2||b[5]!=1||word(b+18,2)!=183)return 0;
    uint64_t off=word(b+32,8),count=word(b+56,2);
    if(off>4096||word(b+54,2)!=56||!count||count>32||!bound(m,off,count*56))return 0;
    for(uint64_t i=0;i<count;i++){
        const unsigned char *p=b+off+i*56;if(word(p,4)!=4)continue;
        uint64_t va=word(p+16,8),n=word(p+40,8);if(n>4096||!mapped(m,va,n,4))return 0;
        for(uint64_t j=0;j+12<=n;){
            const unsigned char *q=b+va+j;uint64_t a=word(q,4),d=word(q+4,4),t=word(q+8,4);
            if(a>4096||d>4096)return 0;
            uint64_t step=12+((a+3)&~3ULL)+((d+3)&~3ULL);if(step>n-j)return 0;
            if(a==4&&t==3&&word(q+12,4)==0x00554e47&&d>=8&&d<=32){
                const char *id=expected_id;static const char hex[]="0123456789abcdef";
                for(uint64_t k=0;k<d;k++)if(!id[k*2]||!id[k*2+1]||id[k*2]!=hex[q[16+k]>>4]||id[k*2+1]!=hex[q[16+k]&15])return 0;
                return id[d*2]==0;
            }j+=step;
        }
    }return 0;
}
static int image(const struct leica_native_image *m,unsigned role){return role<IMAGE_COUNT&&identity(m,paths[role],ids[role]);}
struct guard {unsigned role;uint64_t va;const char *hex;};
static const struct guard guards[]={
    {ENGINE,0x170b6c,"3b0340f9761b40f9e1430a91e2430791"},{ENGINE,0x170b8c,"c0023fd6fbef40f97b0100b461230091"},{ENGINE,0x170b90,"fbef40f97b0100b46123009100008092"},
    {ENGINE,0xcaa70,"3f2303d5ff4303d1fd7b07a9fc6f08a9"},{TARGET,0x5ba0c,"3f2303d5ff0302d1fd7b03a9f92300f9"},{TARGET,0x5fdc8,"280000b0087942f9600600f908410091"},
    {UTILS,0x28138,"3f2303d5fd7bbca9f70b00f9f65702a9"},{UTILS,0x2c860,"3f2303d5ff8302d1fd7b04a9fc6f05a9"},
    {DL,0x401c,"3f2303d5fd7bbfa9fd030091ff2003d5"},{DL,0x402c,"e2031eaaa2000094fd7bc1a8bf2303d5"},
    {SOURCE,0x126a4,"3f2303d5fd7bbea9f30b00f9fd030091"},{SOURCE,0x149c8,"3f2303d5fd7bbea9f30b00f9fd030091"},{SOURCE,0x510ec,"3f2303d5ffc303d1fd7b09a9fc6f0aa9"},{SOURCE,0x64e4c,"3f2303d5ff4302d1fd7b04a9f92b00f9"},
    {ST,0x8160,"3f2303d5fd7bbea9f30b00f9fd030091"},{HELPER,0x45960,"3f2303d5fd7bbea9f30b00f9fd030091"}};
static int instruction(const struct leica_native_image *m,const struct guard *g){
    if(!mapped(m,g->va,16,5))return 0;static const char hex[]="0123456789abcdef";
    for(unsigned i=0;i<16;i++){unsigned char c=m->base[g->va+i];if(g->hex[i*2]!=hex[c>>4]||g->hex[i*2+1]!=hex[c&15])return 0;}return 1;
}
struct pointer_guard {unsigned role;uint64_t va;unsigned owner;uint64_t target;};
static const struct pointer_guard pointers[]={
    {TARGET,0x644f0,TARGET,0x64008},{SOURCE,0x68818,SOURCE,0x54d60},{SOURCE,0x68810,SOURCE,0x52678},{SOURCE,0x68808,SOURCE,0x510ec},
    {ST,0x10b48,ST,0x14198},{ST,0x10b50,ST,0x14180},
    {HELPER,0x48ff8,HELPER,0x48758},{HELPER,0x49000,HELPER,0x48cc8},{HELPER,0x49008,HELPER,0x4535c},{HELPER,0x49010,HELPER,0x48cf8},
    {HELPER,0x49158,HELPER,0x45340},{HELPER,0x49048,HELPER,0x183d0},{HELPER,0x48790,HELPER,0x1a344},{HELPER,0x48a28,HELPER,0x277dc},
    {HELPER,0x48a30,HELPER,0x2a73c},{HELPER,0x48ae0,HELPER,0x3be10},{HELPER,0x48ce8,HELPER,0x453f8},{HELPER,0x48cf0,HELPER,0x45404},
    {HELPER,0x49078,METATAG,0x8448},{HELPER,0x49080,METATAG,0x8a10}};
static int pointer(const struct leica_native_image *m,uint64_t va,uintptr_t expected){return mapped(m,va,8,4)&&word(m->base+va,8)==expected;}
// Exact aligned data slot only; reject all three ranges before arming either route.
static int page_valid(const struct leica_native_image *m,uint64_t va,uintptr_t original,uintptr_t entry,const struct leica_native_range *r,uint64_t page_size){
    if(page_size<4096||page_size>65536||(page_size&(page_size-1)))return 0;
    uintptr_t address=(uintptr_t)m->base+va,page=address&~(uintptr_t)(page_size-1);
    return !(address&7)&&entry&&!(entry&3)&&!(original&3)&&r&&(r->protection&1)&&!(r->protection&~3ULL)&&
       r->base<=page&&r->size>=page_size&&page-r->base<=r->size-page_size&&
       mapped(m,va,8,4)&&!mapped(m,va,8,1)&&pointer(m,va,original);
}
// Each attempted CAS restores its original page protection, including mismatch.
static int publish(const struct leica_native_image *m,uint64_t va,uintptr_t original,uintptr_t entry,const struct leica_native_range *r,uint64_t page_size){
    if(!page_valid(m,va,original,entry,r,page_size))return fail(14);
    uintptr_t address=(uintptr_t)m->base+va,page=address&~(uintptr_t)(page_size-1);
    if(api.protect((void *)page,(size_t)page_size,3)!=0)return fail(14);
    atomic_fetch_add(&state.slots_attempted,1);
    int changed=atomic_compare_exchange_strong_explicit((_Atomic uintptr_t *)address,&original,entry,memory_order_release,memory_order_relaxed);
    if(changed)atomic_fetch_add(&state.slots_published,1);
    if(api.protect((void *)page,(size_t)page_size,(int)r->protection)!=0){atomic_fetch_add(&state.protection_failures,1);return fail(14);}
    if(!changed||atomic_load_explicit((_Atomic uintptr_t *)address,memory_order_acquire)!=entry)return fail(14);
    return 0;
}
PUBLIC int leica_native_stage(const struct leica_native_api *functions){
    if(!functions||functions->version!=1||!functions->create||!functions->link||!functions->load||!functions->symbol||!functions->caller_load||!functions->protect||atomic_load(&state.stopped)||atomic_exchange(&state.attempted,1))return -1;
    api=*functions;
    for(unsigned n=0;n<2;n++){
        void *ns=api.create(n?"nezha28_legend_pruner_trial":"nezha28_m9_original_trial",n?ROOT "/lib":"","",1,ROOT,0);
        if(!ns)return fail(1);
        ext[n][0]=0x200;ext[n][5]=(uintptr_t)ns;
        if(!api.link(ns,0,n?shared:shared_qnn))return fail(2);
        unsigned first=n?10:0,last=n?12:10;
        for(unsigned i=first;i<last;i++){
            handles[i]=api.load(files[i],2,ext[n]);if(!handles[i])return fail(3);
            atomic_fetch_add(&state.handles,1);
        }
    }atomic_store_explicit(&state.staged,1,memory_order_release);return 0;
}
static int validate(const struct leica_native_image *m){
    if(!m||!atomic_load_explicit(&state.staged,memory_order_acquire)||atomic_load(&state.stopped))return -1;
    for(unsigned i=0;i<IMAGE_COUNT;i++)if(!image(m+i,i))return fail(10);
    for(unsigned i=0;i<sizeof(guards)/sizeof(*guards);i++)if(!instruction(m+guards[i].role,guards+i))return fail(11);
    for(unsigned i=0;i<sizeof(pointers)/sizeof(*pointers);i++){
        const struct pointer_guard *p=pointers+i;if(!mapped(m+p->owner,p->target,8,4)||!pointer(m+p->role,p->va,(uintptr_t)m[p->owner].base+p->target))return fail(11);
    }
    if(!pointer(m+DL,0x8140,(uintptr_t)api.caller_load)||!pointer(m+TARGET,0x64048,(uintptr_t)m[TARGET].base+0x5ba0c)||
       !pointer(m+UTILS,0x89418,(uintptr_t)m[DL].base+0x401c)||!pointer(m+ST,0x10d20,(uintptr_t)m[DL].base+0x401c))return fail(11);
    // Cold-start only: never take ownership of an already initialized source client.
    if(!mapped(m+ST,0x14180,32,4)||word(m[ST].base+0x14180,8)||word(m[ST].base+0x14188,8)||word(m[ST].base+0x14190,4)||word(m[ST].base+0x14198,8))return fail(11);
    if(!mapped(m+ST,0x32df,32,4)||!same((const char *)m[ST].base+0x32df,"/odm/lib64/libmetadataHelper.so")||
       !mapped(m+ST,0xc294,20,5)||word(m[ST].base+0xc2a4,4)!=0x940004c7||word(m[ST].base+0xc294,4)!=0x52802041||
       !mapped(m+ST,0xaed4,8,5)||word(m[ST].base+0xaed8,4)!=0x940009ba||word(m[ST].base+0xaed4,4)!=0x52802041||
       !mapped(m+UTILS,0x2817c,4,5)||word(m[UTILS].base+0x2817c,4)!=0x94017405)return fail(11);
    const char *qnn[]={"QnnInterface_getProviders","QnnSystemInterface_getProviders","stubLoadTransportFuncs"};
    for(unsigned i=0;i<3;i++){
        uintptr_t p=(uintptr_t)api.symbol(handles[i],qnn[i]);const struct leica_native_image *q=m+QNN_HTP+i;
        if(p<(uintptr_t)q->base||!mapped(q,p-(uintptr_t)q->base,4,5))return fail(11);
    }
    if(api.symbol(handles[11],"GetInstance")!=m[SOURCE].base+0x126a4||api.symbol(handles[9],"miviconnect")!=m[ST].base+0x8160||
       api.symbol(handles[7],"GetInstance")!=m[HELPER].base+0x45960||api.symbol(handles[8],"MialgoAi_DIPS_Init")!=m[STYLE].base+0x474358)return fail(11);
    return 0;
}
// Both routes are published together only after the outer installer has verified
// all three source ABI bridges. This mask is an explicit unmet dependency, not a
// claim that this DSO implements those bridges or proves private-pointer owners.
PUBLIC int leica_native_publish(const struct leica_native_image *m,uint64_t count,const struct leica_native_range *ranges,uint64_t range_count,uint64_t page_size,uint64_t verified_abi_mask){
    if(count!=IMAGE_COUNT||range_count!=3||!ranges||verified_abi_mask!=7||LEICA_ABI_READY()!=7||!atomic_load(&state.staged)||atomic_load(&state.stopped)||atomic_exchange(&state.final_attempted,1))return -1;
    atomic_store(&state.m9_attempted,1);if(validate(m))return -1;
    Final original=(Final)(m[TARGET].base+0x5ba0c);
    if(!page_valid(m+TARGET,0x64048,(uintptr_t)original,(uintptr_t)leica_final_select,ranges,page_size)||
       !page_valid(m+ST,0x10d20,(uintptr_t)m[DL].base+0x401c,(uintptr_t)leica_m9_helper_dlopen,ranges+1,page_size)||
       !page_valid(m+UTILS,0x89418,(uintptr_t)m[DL].base+0x401c,(uintptr_t)leica_m9_dlopen,ranges+2,page_size))return fail(14);
    handles[12]=api.caller_load(paths[TARGET],6,(const void *)original);
    if(!handles[12])return fail(12);atomic_fetch_add(&state.handles,1);
    if(api.symbol(handles[12],final_symbol)!=(void *)original)return fail(12);
    void *(*get_instance)(void)=(void *(*)(void))(m[SOURCE].base+0x126a4);
    void *(*get_pruner)(void *)=(void *(*)(void *))(m[SOURCE].base+0x149c8);
    void *manager=get_instance();
    if(manager!=m[SOURCE].base+0x6c008||!pointer(m+SOURCE,0x6c008,(uintptr_t)m[SOURCE].base+0x68140))return fail(13);
    void *pruner=get_pruner(manager);
    // The factory returns a retained heap object. Native lifetime is fixed by
    // the source singleton; no delete/unload is permitted before provider exit.
    if(!pruner||word(pruner,8)!=(uintptr_t)m[SOURCE].base+0x68180||!pointer(m+SOURCE,0x6c010,(uintptr_t)pruner))return fail(13);
    if(leica_final_prepare((uintptr_t)m[ENGINE].base+0x170b90,(Final)(m[SOURCE].base+0x64e4c),pruner)||leica_final_set_target(original)||
       leica_m9_configure((uintptr_t)m[UTILS].base+0x28180,(uintptr_t)m[ST].base+0xc2a8,(uintptr_t)m[ST].base+0xaedc,ext[0],api.caller_load,api.load))return fail(13);
    // A concurrent stop during either configure must never re-arm a stopped route.
    if(atomic_load(&state.stopped))return fail(13);
    if(publish(m+TARGET,0x64048,(uintptr_t)original,(uintptr_t)leica_final_select,ranges,page_size)||
       publish(m+ST,0x10d20,(uintptr_t)m[DL].base+0x401c,(uintptr_t)leica_m9_helper_dlopen,ranges+1,page_size)||
       publish(m+UTILS,0x89418,(uintptr_t)m[DL].base+0x401c,(uintptr_t)leica_m9_dlopen,ranges+2,page_size))return -1;
    return 0;
}
PUBLIC uint64_t leica_native_disable(void){atomic_store(&state.stopped,1);return leica_final_disable()+leica_m9_disable()+LEICA_EXTRA_DISABLE();}
PUBLIC const void *leica_native_status(void){return &state;}
