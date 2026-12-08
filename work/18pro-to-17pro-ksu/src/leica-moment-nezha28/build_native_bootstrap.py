#!/usr/bin/env python3
"""Build/test the explicit native bootstrap offline. Never execute vendor ELF."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from check_legend_preview_original import ROOT, elf
from check_snapshot_request_abi import elf_loads_and_id
from build_legend_final_selector import LLVM

SRC = Path(__file__).with_name('native_bootstrap.c')
OUT = ROOT/'evidence/leica-moment-nezha28/m9-native/libnezha28_native_bootstrap.so'
P = ROOT/'evidence/leica-moment-nezha28/phone-integration'
N = ROOT/'src/nezha28-native/odm/lib64'
FILES = [P/'target-libmialgoengine.so', P/'target-libmialgoengine_custom.so', P/'target-libcom.xiaomi.pluginutils.so',
         ROOT/'evidence/gallery-v2-research/namespace/target-libdl.so', N/'libmialgoengine_custom.so',
         N/'camera/plugins/com.xiaomi.plugin.legendST.so', N/'libmetadataHelper.so', N/'libmetatagwrapper.so',
         N/'libmialgo_styletrans.so', N/'libQnnHtp.so', N/'libQnnSystem.so', N/'libQnnHtpV81Stub.so']
ROLES = 'ENGINE TARGET UTILS DL SOURCE ST HELPER METATAG STYLE QNN_HTP QNN_SYSTEM QNN_STUB'.split()

def run(*args):
    return subprocess.check_output([str(x) for x in args], text=True)

def main():
    source = SRC.read_text()
    ids = re.search(r'ids\[IMAGE_COUNT\]=\{(.*?)\};', source, re.S)[1]
    expected_ids = re.findall(r'"([0-9a-f]+)"', ids)
    rows = [elf(p) for p in FILES]
    for index, row in enumerate(rows):
        assert row[1] == expected_ids[index], FILES[index]
    guards = re.findall(r'\{(\w+),(0x[0-9a-f]+),"([0-9a-f]{32})"\}', source)
    for role, va, head in guards:
        assert rows[ROLES.index(role)][4](int(va, 16), 16).hex() == head, (role, va)
    block = re.search(r'pointers\[\]=\{(.*?)\};', source, re.S)[1]
    pointers = re.findall(r'\{(\w+),(0x[0-9a-f]+),(\w+),(0x[0-9a-f]+)\}', block)
    for role, va, owner, target in pointers:
        row = rows[ROLES.index(role)][3][int(va, 16)]
        # Cross-DSO MetaTagWrapper is still a symbol relocation; compare its real
        # exported source value instead of treating the unresolved GOT as data.
        if role == owner:
            assert row['value']+row['addend'] == int(target, 16), (role, va, row)
        else:
            assert dict(rows[ROLES.index(owner)][2])[row['symbol']] == int(target, 16), (role, va)
    for index, va, symbol in [(2,0x89418,'dlopen'),(5,0x10d20,'dlopen'),(3,0x8140,'__loader_dlopen')]:
        row = rows[index][3][va]
        assert row['type'] == 1026 and row['symbol'] == symbol
    row = rows[1][3][0x64048]
    assert row['type'] == 257 and row['value'] == 0x5ba0c
    symbols = ['QnnInterface_getProviders','QnnSystemInterface_getProviders','stubLoadTransportFuncs']
    qnn_vas = [dict(rows[9+i][2])[name] for i,name in enumerate(symbols)]
    assert dict(rows[4][2])['GetInstance'] == 0x126a4
    assert dict(rows[5][2])['miviconnect'] == 0x8160
    assert dict(rows[6][2])['GetInstance'] == 0x45960
    assert dict(rows[8][2])['MialgoAi_DIPS_Init'] == 0x474358
    assert rows[5][4](0x32df,32) == b'/odm/lib64/libmetadataHelper.so\0'
    for index, va, word in [(5,0xc294,0x52802041),(5,0xc2a4,0x940004c7),(5,0xaed4,0x52802041),(5,0xaed8,0x940009ba),(2,0x2817c,0x94017405)]:
        assert int.from_bytes(rows[index][4](va,4),'little') == word
    with tempfile.TemporaryDirectory(prefix='nezha28-bootstrap-') as directory:
        tmp = Path(directory)
        # Produce loaded-image bytes, including zeroed BSS, without executing them.
        for index, row in enumerate(rows):
            raw = row[0]; off = struct.unpack_from('<Q',raw,32)[0]
            size, count = struct.unpack_from('<HH',raw,54)
            loads = [struct.unpack_from('<IIQQQQQQ',raw,off+i*size) for i in range(count)]
            loads = [p for p in loads if p[0] == 1]
            mapped = bytearray(max(p[3]+p[6] for p in loads))
            for p in loads: mapped[p[3]:p[3]+p[5]] = raw[p[2]:p[2]+p[5]]
            (tmp/f'{index}.bin').write_bytes(mapped)
        test = tmp/'check.c'
        test.write_text('#include "'+str(SRC)+'"\n'+r'''
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static struct leica_native_image images[IMAGE_COUNT];
static unsigned creates,links,loads,symbols,protects,disabled,fail_rw,fail_restore,race;
static uintptr_t *race_slot;
int leica_final_prepare(uintptr_t c,Final f,void*p){(void)c;(void)f;(void)p;assert(0);return -1;}
int leica_final_set_target(Final f){(void)f;assert(0);return -1;}
void leica_final_select(void*a,const void*b,const void*c,void*d,void*e,void*f){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;}
uint64_t leica_final_disable(void){disabled++;return 0;}
int leica_m9_configure(uintptr_t a,uintptr_t b,uintptr_t c,const void*d,Loader e,ExtLoader f){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;assert(0);return -1;}
void *leica_m9_dlopen(const char*a,int b){(void)a;(void)b;return 0;}
void *leica_m9_helper_dlopen(const char*a,int b){(void)a;(void)b;return 0;}
uint64_t leica_m9_disable(void){disabled++;return 0;}
static void *create(const char*n,const char*s,const char*d,uint64_t t,const char*p,void*parent){
 assert(same(n,creates?"nezha28_legend_pruner_trial":"nezha28_m9_original_trial"));
 assert(same(s,creates?ROOT "/lib":"")&&same(d,"")&&t==1&&same(p,ROOT)&&!parent);
 return (void *)(uintptr_t)(++creates);
}
static _Bool link_ns(void*n,void*parent,const char*s){assert(n==(void *)(uintptr_t)(links+1)&&!parent&&same(s,links?shared:shared_qnn));links++;return 1;}
static void *load(const char*p,int flags,const void*e){unsigned n=loads>=10;assert(loads<12&&same(p,files[loads])&&flags==2&&e==ext[n]&&ext[n][0]==0x200&&ext[n][5]==n+1);return (void *)(uintptr_t)(++loads);}
static void *caller(const char*p,int f,const void*c){(void)p;(void)f;(void)c;assert(0);return 0;}
static void *symbol(void*h,const char*n){symbols++;uintptr_t i=(uintptr_t)h;
 if(i>=1&&i<=3){static const uint64_t q[]={QNN_VAS};return (void *)(images[QNN_HTP+i-1].base+q[i-1]);}
 if(i==12&&same(n,"GetInstance"))return (void *)(images[SOURCE].base+0x126a4);
 if(i==10&&same(n,"miviconnect"))return (void *)(images[ST].base+0x8160);
 if(i==8&&same(n,"GetInstance"))return (void *)(images[HELPER].base+0x45960);
 if(i==9&&same(n,"MialgoAi_DIPS_Init"))return (void *)(images[STYLE].base+0x474358);
 assert(0);return 0;
}
static int protect(void*p,size_t n,int prot){assert((n==4096||n==16384||n==65536)&&!((uintptr_t)p&(n-1))&&(prot==1||prot==3));protects++;if(prot==3&&fail_rw)return -1;if(prot==1&&fail_restore)return -1;if(prot==3&&race)*race_slot=0xabc;return 0;}
int main(int argc,char**argv){assert(argc==2);
 for(unsigned i=0;i<IMAGE_COUNT;i++){char path[1024];snprintf(path,sizeof(path),"%s/%u.bin",argv[1],i);FILE*f=fopen(path,"rb");assert(f);assert(!fseek(f,0,SEEK_END));long n=ftell(f);assert(n>0);rewind(f);unsigned char*b=malloc((size_t)n);assert(b&&fread(b,1,(size_t)n,f)==(size_t)n);fclose(f);images[i]=(struct leica_native_image){b,(uint64_t)n,paths[i]};assert(image(images+i,i));}
 struct leica_native_api functions={1,create,link_ns,load,symbol,caller,protect};
 functions.version=2;assert(leica_native_stage(&functions)==-1&&creates==0);functions.version=1;
 assert(leica_native_stage(&functions)==0&&creates==2&&links==2&&loads==12&&atomic_load(&state.handles)==12);
 assert(leica_native_stage(&functions)==-1&&loads==12);
 for(unsigned i=0;i<sizeof(pointers)/sizeof(*pointers);i++){const struct pointer_guard*p=pointers+i;*(uintptr_t *)(images[p->role].base+p->va)=(uintptr_t)images[p->owner].base+p->target;}
 *(uintptr_t *)(images[DL].base+0x8140)=(uintptr_t)caller;
 *(uintptr_t *)(images[TARGET].base+0x64048)=(uintptr_t)images[TARGET].base+0x5ba0c;
 *(uintptr_t *)(images[UTILS].base+0x89418)=(uintptr_t)images[DL].base+0x401c;
 *(uintptr_t *)(images[ST].base+0x10d20)=(uintptr_t)images[DL].base+0x401c;
 assert(validate(images)==0&&symbols==7);
 const char*path=images[ENGINE].path;images[ENGINE].path="wrong";assert(validate(images)==-1&&atomic_load(&state.error)==10);images[ENGINE].path=path;
 unsigned char*b=(unsigned char*)images[ENGINE].base;unsigned char saved=b[0x170b8c];b[0x170b8c]^=1;assert(validate(images)==-1&&atomic_load(&state.error)==11);b[0x170b8c]=saved;
 uint64_t phoff=word(b+32,8);*(uint64_t *)(b+32)=4097;assert(!image(images,ENGINE));*(uint64_t *)(b+32)=phoff;
 unsigned char machine=b[18];b[18]=62;assert(!image(images,ENGINE));b[18]=machine;
 assert(validate(images)==0);
 uintptr_t*slot=(uintptr_t *)(images[TARGET].base+0x64048),original=*slot,entry=original+4;
 struct leica_native_range range={(uintptr_t)slot&~(uintptr_t)4095,4096,1};unsigned before=protects;
 assert(leica_native_publish(images,IMAGE_COUNT,&range,3,4096,0)==-1&&!atomic_load(&state.final_attempted)&&protects==before);
 range.protection=5;assert(publish(images+TARGET,0x64048,original,entry,&range,4096)==-1&&protects==before);range.protection=1;
 fail_rw=1;assert(publish(images+TARGET,0x64048,original,entry,&range,4096)==-1&&*slot==original);fail_rw=0;
 race=1;race_slot=slot;before=protects;assert(publish(images+TARGET,0x64048,original,entry,&range,4096)==-1&&*slot==0xabc&&protects==before+2);race=0;*slot=original;
 assert(publish(images+TARGET,0x64048,original,entry,&range,4096)==0&&*slot==entry);*slot=original;
 fail_restore=1;assert(publish(images+TARGET,0x64048,original,entry,&range,4096)==-1&&*slot==entry&&atomic_load(&state.protection_failures)==1);fail_restore=0;
 *slot=original;assert(!page_valid(images+TARGET,0x64048,original,entry,&range,3));
 for(uint64_t size=16384;size<=65536;size*=4){range.base=(uintptr_t)slot&~(uintptr_t)(size-1);range.size=size;assert(publish(images+TARGET,0x64048,original,entry,&range,size)==0);*slot=original;}
 struct leica_native_range bad[3]={{0,4096,5},{0,4096,5},{0,4096,5}};before=protects;
 assert(leica_native_publish(images,IMAGE_COUNT,bad,3,4096,7)==-1&&atomic_load(&state.final_attempted)&&atomic_load(&state.error)==14&&protects==before);
 before=protects;unsigned before_symbols=symbols;assert(leica_native_disable()==0&&atomic_load(&state.stopped));assert(protects==before&&symbols==before_symbols&&loads==12);
 assert(leica_native_stage(&functions)==-1&&leica_native_status()==&state);assert(disabled>0);
 return 0;
}
'''.replace('QNN_VAS', ','.join(hex(x) for x in qnn_vas)))
        executable = tmp/'check'
        run('cc','-std=c11','-Wall','-Wextra','-Werror','-O2',test,'-o',executable)
        run(executable,tmp)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    sources = [SRC,SRC.with_name('legend_final_selector.c'),SRC.with_name('m9_dlopen_shim.c')]
    run(LLVM/'aarch64-linux-android35-clang','-std=c11','-shared','-nostdlib','-ffreestanding','-fno-builtin',
        '-fno-stack-protector','-funwind-tables','-fvisibility=hidden','-mbranch-protection=none','-mno-outline-atomics',
        '-Wall','-Wextra','-Werror','-O2','-Wl,--build-id=sha1,--no-undefined,-Bsymbolic-functions,-z,relro,-z,now,-z,max-page-size=16384',*sources,'-o',OUT)
    dynamic = run(LLVM/'llvm-readelf','-dW',OUT)
    assert '(NEEDED)' not in dynamic and '(INIT_ARRAY)' not in dynamic
    assert not run(LLVM/'llvm-nm','--dynamic','--undefined-only',OUT).strip()
    assert '.eh_frame' in run(LLVM/'llvm-readelf','-SW',OUT)
    raw = OUT.read_bytes(); loads, build_id = elf_loads_and_id(raw)
    def read(va, size):
        off = next(o+va-v for o,v,n in loads if v<=va and va+size<=v+n)
        return raw[off:off+size]
    exports = {}
    for line in run(LLVM/'llvm-nm','--dynamic','--defined-only',OUT).splitlines():
        va, kind, name = line.split(); assert kind == 'T' and name.startswith('leica_')
        address = int(va,16); guard_size = min(16,next(v+n-address for o,v,n in loads if v<=address<v+n))
        assert guard_size>=8 and guard_size%4==0
        exports[name] = {'va':address,'guardSize':guard_size,'guard':read(address,guard_size).hex()}
    assert set(exports) == {'leica_native_stage','leica_native_publish','leica_native_disable','leica_native_status','leica_final_prepare','leica_final_set_target','leica_final_select','leica_final_disable','leica_final_stats','leica_m9_configure','leica_m9_dlopen','leica_m9_helper_dlopen','leica_m9_disable','leica_m9_stats'}
    assert 'leica_' not in run(LLVM/'llvm-readelf','-rW',OUT), 'Our native calls/addresses must bind to this DSO, never an earlier exported helper'
    report = dict(passed=True,offlineOnly=True,vendorElfExecuted=False,deviceAccess=False,deployed=False,
        artifact=str(OUT.relative_to(ROOT)),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),buildId=build_id,
        needed=[],undefinedSymbols=[],constructors=False,nativeUnwindInformation=True,
        actualElfBuildIdsChecked=len(rows),actualInstructionGuards=len(guards),actualPointerRelocations=len(pointers),
        originalLoaderRelocations=3,originalFinalSlotRelocations=1,hostContractGroups=16,ownHelperSymbolsBound=True,exports=exports,
        sourceSha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        lifetime='All namespace/ext/handles/static strings/source singleton/pruner/helper code remain pinned until owned provider restart; disable only sets native routing flags.',
        limits=['Explicit native entry only; provider loading entry and actual cold-start ordering remain unimplemented/unverified.',
                'Caller must prebind real platform APIs and pass current readable module views/ranges from verified process maps; this DSO has no discovery/injection code.',
                'verified_abi_mask=7 is an external unmet dependency: the three JS ABI bridges have not been nativeized, and non-NULL private pointer ownership is not proven.',
                'Host checks execute our C with mock loaders/guarded slot publication only; they do not execute Android/vendor instructions or prove device linker compatibility.',
                'No gallery identity, sourcewide lens routing, CCT, preview or capture algorithm implementation is changed.'])
    OUT.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ['exports','sourceSha256']},indent=2))

if __name__ == '__main__':main()
