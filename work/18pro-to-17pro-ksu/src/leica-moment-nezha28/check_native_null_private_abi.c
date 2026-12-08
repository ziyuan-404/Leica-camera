// Execute our C with mock vendor methods only; Android instructions are data.
#include "native_null_private_abi.c"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static struct leica_native_image loaded[7];
static unsigned pins,protects;
static void *pin(const char *path,int flags,const void *caller){
    assert(flags==6);pins++;
    for(unsigned i=0;i<7;i++)if(same(path,loaded[i].path)){
        assert(caller==loaded[i].base+(i==6?0xb2be0:abi_specs[i].method[0]));return loaded+i;
    }assert(0);return 0;
}
static void *symbol(void *handle,const char *name){
    struct leica_native_image *m=handle;unsigned i=(unsigned)(m-loaded);assert(i<7);
    if(i==6){assert(same(name,"_ZN7mialgo27MiaNodeD2Ev"));return (void *)(m->base+0x142e80);}
    assert(same(name,"miviconnect"));return (void *)(m->base+abi_specs[i].connect);
}
static int protect(void *p,size_t n,int mode){assert(!((uintptr_t)p&4095)&&n==4096&&(mode==1||mode==3));protects++;return 0;}
#ifdef LEICA_ABI_HOST_CONTRACT
static unsigned copies,retains,destructs,calls,move_mia,forward;
static _Bool mia_result=1;
static int32_t status_result=-7;
static const void *expected_original;
static int64_t retain(int64_t n,void *count){assert(n==1);retains++;return ++*(int64_t *)count;}
static void string_copy(void *out,const void *data,uint64_t n){
    unsigned char *p=out;copies++;assert(n<=4096);
    if(n<=22){p[0]=(unsigned char)(n*2);memcpy(p+1,data,(size_t)n);p[n+1]=0;}
    else{char *copy=malloc((size_t)n+1);assert(copy);memcpy(copy,data,(size_t)n);copy[n]=0;
        *(uint64_t *)p=1;*(uint64_t *)(p+8)=n;*(uintptr_t *)(p+16)=(uintptr_t)copy;}
}
static void release_pair(unsigned char *p){if(word(p+8,8)){int64_t *count=(void *)(uintptr_t)(word(p+8,8)+8);assert(*count>0);--*count;}memset(p,0,16);}
static void mia_destroy(void *out){unsigned char *p=out;destructs++;release_pair(p+0x18);release_pair(p+0x28);if(p[0]&1)free((void *)(uintptr_t)word(p+16,8));memset(p,0,0x38);}
static void empty_map(unsigned char *p){memset(p,0,24);*(uintptr_t *)p=(uintptr_t)p+8;}
static void map_copy(void *out,const void *begin,const void *end){
    unsigned char *dst=out;const unsigned char *src=(const unsigned char *)end-8;
    assert((uintptr_t)begin==word(src,8));uint64_t n;assert(abi_map(src,&n));copies++;empty_map(dst);
    if(n){assert(n==1);unsigned char *node=calloc(1,32);assert(node);*(uintptr_t *)(node+16)=(uintptr_t)dst+8;
        *(uintptr_t *)dst=*(uintptr_t *)(dst+8)=(uintptr_t)node;*(uint64_t *)(dst+16)=1;}
}
static void map_destroy(unsigned char *p){if(word(p+16,8))free((void *)(uintptr_t)word(p+8,8));empty_map(p);}
static void pre_copy(void *out,const void *argument){
    unsigned char *p=out;const unsigned char *src=argument;
    map_copy(p,(const void *)(uintptr_t)word(src,8),src+8);map_copy(p+0x18,(const void *)(uintptr_t)word(src+0x18,8),src+0x20);
    abi_copy_pair(p+0x30,src+0x30);memcpy(p+0x40,src+0x40,16);
}
static void pre_destroy(void *out){unsigned char *p=out;destructs++;release_pair(p+0x30);map_destroy(p+0x18);map_destroy(p);}
static void vector_copy(void *out,const void *begin,const void *end,uint64_t n){
    unsigned char *p=out;assert((uintptr_t)end-(uintptr_t)begin==n*24);copies++;
    if(!n)return;unsigned char *v=calloc((size_t)n,24);assert(v);
    for(uint64_t i=0;i<n;i++){const void *data;uint64_t size;assert(abi_string((const unsigned char *)begin+i*24,&data,&size));string_copy(v+i*24,data,size);}
    *(uintptr_t *)p=(uintptr_t)v;*(uintptr_t *)(p+8)=*(uintptr_t *)(p+16)=(uintptr_t)v+n*24;
}
static void request_destroy(void *out){
    unsigned char *p=out;destructs++;uintptr_t begin=word(p+0x30,8),end=word(p+0x38,8);
    for(uintptr_t v=begin;v<end;v+=24)if(*(unsigned char *)v&1)free((void *)(uintptr_t)word((const unsigned char *)v+16,8));
    free((void *)begin);map_destroy(p+0x18);map_destroy(p);
}
static _Bool source_mia(void *self,void *argument){
    assert(self);calls++;if(forward){assert(argument==expected_original);return 1;}
    assert(argument!=expected_original&&word((const unsigned char *)argument+0x88,8)==0);
    assert(word((const unsigned char *)argument+0x80,8)==0);
    const void *data,*old;uint64_t n,m;assert(abi_string(argument,&data,&n)&&abi_string(expected_original,&old,&m)&&n==m);
    assert(data!=old&&!memcmp(data,old,(size_t)n));
    if(move_mia){mia_destroy(argument);memset((unsigned char *)argument+0x80,0,16);}return mia_result;
}
static int32_t source_status(void *self,void *argument){
    assert(self);calls++;if(forward){assert(argument==expected_original);return status_result;}
    assert(argument!=expected_original);uint64_t a,b;assert(abi_map(argument,&a)&&abi_map((const unsigned char *)argument+0x18,&b)&&a==1&&b==1);
    assert(word(argument,8)!=word(expected_original,8));return status_result;
}
static void dispatch_checks(void){
    abi_ops=(struct abi_helpers){string_copy,retain,mia_destroy,pre_copy,pre_destroy,map_copy,request_destroy,vector_copy};
    for(unsigned i=0;i<6;i++){abi_methods[i][0]=(uintptr_t)source_mia;for(unsigned k=1;k<3;k++)if(abi_specs[i].method[k])abi_methods[i][k]=(uintptr_t)source_status;}
    uintptr_t self=(uintptr_t)loaded[0].base+abi_specs[0].slots[0].va-0x10;
    unsigned char mia[0x88];memset(mia,0,sizeof(mia));const char text[]="long independent original string";
    *(uint64_t *)mia=1;*(uint64_t *)(mia+8)=sizeof(text)-1;*(uintptr_t *)(mia+16)=(uintptr_t)text;
    int64_t owners[2][2]={{0,1},{0,1}};*(uintptr_t *)(mia+0x20)=(uintptr_t)owners[0];*(uintptr_t *)(mia+0x30)=(uintptr_t)owners[1];
    unsigned char saved[0x88];memcpy(saved,mia,sizeof(mia));expected_original=mia;
    uintptr_t engine=(uintptr_t)loaded[6].base;
    assert(abi_dispatch(0,0,&self,mia,engine+0x110744)==1&&calls==1&&retains==2&&owners[0][1]==1&&owners[1][1]==1&&!memcmp(saved,mia,sizeof(mia)));
    move_mia=1;assert(abi_dispatch(0,0,&self,mia,engine+0x110744)==1&&owners[0][1]==1&&owners[1][1]==1);move_mia=0;
    mia_result=0;assert(abi_dispatch(0,0,&self,mia,engine+0x110744)==0&&owners[0][1]==1&&owners[1][1]==1);mia_result=1;
    unsigned before=calls;*(uintptr_t *)(mia+0x80)=1;assert(abi_dispatch(0,0,&self,mia,engine+0x110744)==0&&calls==before);*(uintptr_t *)(mia+0x80)=0;
    assert(abi_dispatch(0,0,&self,mia,engine+0x110748)==0&&calls==before);
    assert(abi_dispatch(0,0,&self,mia,4)==0&&calls==before);
    uint64_t old_size=word(mia+8,8);*(uint64_t *)(mia+8)=4097;assert(abi_dispatch(0,0,&self,mia,engine+0x110744)==0);*(uint64_t *)(mia+8)=old_size;
    forward=1;assert(abi_dispatch(0,0,&self,mia,(uintptr_t)loaded[0].base+abi_specs[0].method[0]+4)==1);forward=0;
    unsigned char pre[0x50];memset(pre,0,sizeof(pre));unsigned char nodes[2][32]={{0}};
    for(unsigned j=0;j<2;j++){unsigned char *p=pre+j*24;*(uintptr_t *)p=*(uintptr_t *)(p+8)=(uintptr_t)nodes[j];*(uint64_t *)(p+16)=1;*(uintptr_t *)(nodes[j]+16)=(uintptr_t)p+8;}
    *(uintptr_t *)(pre+0x38)=(uintptr_t)owners[0];expected_original=pre;
    unsigned char pre_saved[0x50];memcpy(pre_saved,pre,sizeof(pre));
    assert(abi_dispatch(0,1,&self,pre,engine+0x1546e8)==-7&&owners[0][1]==1&&!memcmp(pre,pre_saved,sizeof(pre)));
    *(uintptr_t *)(pre+0x48)=1;before=calls;assert(abi_dispatch(0,1,&self,pre,engine+0x1546e8)==-1&&calls==before);*(uintptr_t *)(pre+0x48)=0;
    unsigned char request[0x78];memset(request,0,sizeof(request));memcpy(request,pre,0x30);
    for(unsigned j=0;j<2;j++)*(uintptr_t *)(nodes[j]+16)=(uintptr_t)request+j*24+8;
    unsigned char names[24]={0};string_copy(names,text,sizeof(text)-1);*(uintptr_t *)(request+0x30)=(uintptr_t)names;*(uintptr_t *)(request+0x38)=*(uintptr_t *)(request+0x40)=(uintptr_t)names+24;
    expected_original=request;unsigned char req_saved[0x78];memcpy(req_saved,request,sizeof(request));
    assert(abi_dispatch(0,2,&self,request,engine+0x11edec)==-7&&!memcmp(request,req_saved,sizeof(request)));
    *(uintptr_t *)(request+0x70)=1;before=calls;assert(abi_dispatch(0,2,&self,request,engine+0x11edec)==1&&calls==before);*(uintptr_t *)(request+0x70)=0;
    (*(uintptr_t *)(request+0x38))++;assert(abi_dispatch(0,2,&self,request,engine+0x11edec)==1);(*(uintptr_t *)(request+0x38))--;
    free((void *)(uintptr_t)word(names+16,8));
    before=protects;unsigned old_pins=pins;assert(leica_native_disable()==0&&protects==before&&pins==old_pins&&leica_abi_ready()==0);
    assert(abi_dispatch(0,2,&self,request,engine+0x11edec)==1&&abi_dispatch(0,0,&self,mia,engine+0x110744)==0);
    for(unsigned k=0;k<3;k++)assert(atomic_load(abi_counts[k]+6)==0);
}
#endif
int main(int argc,char **argv){
    assert(argc==2);
    for(unsigned i=0;i<7;i++){
        char path[1024];snprintf(path,sizeof(path),"%s/%u.bin",argv[1],i);FILE *f=fopen(path,"rb");assert(f);
        assert(!fseek(f,0,SEEK_END));long n=ftell(f);rewind(f);unsigned char *p=malloc((size_t)n);assert(n>0&&p&&fread(p,1,(size_t)n,f)==(size_t)n);fclose(f);
        loaded[i]=(struct leica_native_image){p,(uint64_t)n,i==6?paths[ENGINE]:abi_specs[i].path};
        assert(identity(loaded+i,loaded[i].path,i==6?ids[ENGINE]:abi_specs[i].id));
    }
    api.caller_load=pin;api.symbol=symbol;api.protect=protect;atomic_store(&state.staged,1);
    assert(leica_abi_ready()==0&&leica_abi_blockers()==3);
    const char *path=loaded[6].path;loaded[6].path="unverified-copy";
    assert(leica_abi_prepare(loaded+6)==-1&&atomic_load(&state.error)==20&&pins==0&&protects==0);
    loaded[6].path=path;atomic_store(&abi_prepare_attempted,0);atomic_store(&abi_disabled,0);
#ifndef LEICA_ABI_HOST_CONTRACT
    assert(leica_abi_prepare(loaded+6)==-1&&atomic_load(&state.error)==22&&atomic_load(&abi_disabled));
    assert(pins==0&&protects==0&&leica_abi_ready()==0);
    assert(leica_native_publish(0,IMAGE_COUNT,0,3,4096,7)==-1&&!atomic_load(&state.final_attempted));
    assert(!abi_entry_0_0(0,0)&&abi_entry_0_1(0,0)==-1&&abi_entry_0_2(0,0)==1);
#else
    assert(leica_abi_prepare(loaded+6)==0&&pins==1&&protects==0);
    for(unsigned i=0;i<6;i++){
        const struct abi_spec *spec=abi_specs+i;struct leica_native_range ranges[15];
        for(unsigned j=0;j<spec->count;j++){
            uintptr_t slot=(uintptr_t)loaded[i].base+spec->slots[j].va;
            *(uintptr_t *)slot=(uintptr_t)loaded[i].base+spec->method[spec->slots[j].kind];
            ranges[j]=(struct leica_native_range){slot&~(uintptr_t)4095,4096,1};
        }
        if(i==0){
            path=loaded[i].path;loaded[i].path="wrong-source-copy";
            assert(leica_abi_arm(i,loaded+i,ranges,spec->count,4096)==-1&&atomic_load(&state.error)==21&&protects==0&&pins==1);
            loaded[i].path=path;atomic_store(&abi_attempted,0);atomic_store(&abi_disabled,0);
            uintptr_t *slot=(uintptr_t *)(loaded[i].base+spec->slots[0].va),old=*slot;*slot=old+4;
            assert(leica_abi_arm(i,loaded+i,ranges,spec->count,4096)==-1&&protects==0&&pins==1);
            *slot=old;atomic_store(&abi_attempted,0);atomic_store(&abi_disabled,0);
        }
        assert(leica_abi_arm(i,loaded+i,ranges,spec->count,4096)==0);
        for(unsigned j=0;j<spec->count;j++)assert(word(loaded[i].base+spec->slots[j].va,8)==abi_entries[i][spec->slots[j].kind]);
        assert(leica_abi_arm(i,loaded+i,ranges,spec->count,4096)==-1);
    }
    assert(pins==7&&protects==74&&atomic_load(&abi_published)==0x3f&&leica_abi_ready()==0);
    dispatch_checks();
#endif
    for(unsigned i=0;i<7;i++)free((void *)loaded[i].base);
    return 0;
}
