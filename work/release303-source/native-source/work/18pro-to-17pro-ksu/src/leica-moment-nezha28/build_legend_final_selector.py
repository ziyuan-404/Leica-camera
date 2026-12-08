#!/usr/bin/env python3
"""Build our native selector; execute host dispatch tests only, never source ELF."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from check_customizer_abi import check as check_customizer_abi

ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path(__file__).with_name('legend_final_selector.c')
OUT=ROOT/'evidence/leica-moment-nezha28/m9-native/libnezha28_legend_final_selector.so'
LLVM=Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin')
def run(*args):return subprocess.check_output([str(x) for x in args],text=True)

def main():
    with tempfile.TemporaryDirectory(prefix='legend-final-') as directory:
        test=Path(directory)/'check.c'
        test.write_text('#include "'+str(SOURCE)+'"\n'+r'''
#include <assert.h>
#include <string.h>
static unsigned selected,forwarded;
static const void *seen[6];
static void save(void *s,const void*n,const void*m,void*d,void*t,void*p) {
    seen[0]=s;seen[1]=n;seen[2]=m;seen[3]=d;seen[4]=t;seen[5]=p;
}
static void source(void*s,const void*n,const void*m,void*d,void*t,void*p){selected++;save(s,n,m,d,t,p);}
static void target(void*s,const void*n,const void*m,void*d,void*t,void*p){forwarded++;save(s,n,m,d,t,p);}
static void short_name(unsigned char out[24],const char *n){memset(out,0,24);out[0]=(unsigned char)(strlen(n)*2);memcpy(out+1,n,strlen(n));}
static void call(const void*n,uintptr_t caller){dispatch((void*)1,n,(void*)2,(void*)3,(void*)4,(void*)5,caller);assert(seen[1]==n&&seen[2]==(void*)2&&seen[3]==(void*)3&&seen[4]==(void*)4&&seen[5]==(void*)5);}
int main(void){
    unsigned char a[24],b[24],other[24];short_name(a,m9);short_name(b,m3);short_name(other,"snapshot");
    uint64_t long9[]={1,sizeof(m9)-1,(uintptr_t)m9},long3[]={1,sizeof(m3)-1,(uintptr_t)m3};
    assert(leica_final_prepare(0,source,(void*)9)==-1);
    assert(leica_final_prepare(0x170b91,source,(void*)9)==-1);
    assert(leica_final_set_target(target)==-1);
    assert(leica_final_prepare(0x170b90,source,(void*)9)==0);
    assert(leica_final_prepare(0x170b90,source,(void*)9)==-1);
    assert(leica_final_set_target(0)==-1);
    assert(leica_final_set_target(target)==0);
    assert(leica_final_set_target(target)==-1);
    call(a,0x170b90);assert(selected==1&&seen[0]==(void*)9);
    call(b,0x170b90);assert(selected==2&&seen[0]==(void*)9);
    call(long9,0x170b90);call(long3,0x170b90);assert(selected==4);
    call(other,0x170b90);assert(forwarded==1&&seen[0]==(void*)1);
    call(a,0x170b94);assert(forwarded==2&&seen[0]==(void*)1);
    short_name(other,"legendsnapshot.extra");call(other,0x170b90);assert(forwarded==3);
    short_name(other,"LegendSnapshot");call(other,0x170b90);assert(forwarded==4);
    short_name(other,"");call(other,0x170b90);assert(forwarded==5);
    call(0,0x170b90);assert(forwarded==6);
    uint64_t bad[]={1,sizeof(m9)-1,0};call(bad,0x170b90);assert(forwarded==7);
    a[0]=30;call(a,0x170b90);assert(forwarded==8);
    a[0]=28;assert(leica_final_disable()==0);call(a,0x170b90);assert(forwarded==9&&selected==4);
    assert(leica_final_stats()==counters&&atomic_load(&counters[0])==13);
    assert(atomic_load(&counters[1])==4&&atomic_load(&counters[2])==4&&atomic_load(&counters[3])==9&&atomic_load(&counters[4])==0);
    return 0;
}
''')
        binary=Path(directory)/'check'
        run('cc','-std=c11','-Wall','-Wextra','-Werror','-O2',test,'-o',binary);run(binary)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    run(LLVM/'aarch64-linux-android35-clang','-std=c11','-shared','-nostdlib','-ffreestanding',
        '-fno-builtin','-fno-stack-protector','-funwind-tables','-fvisibility=hidden','-mbranch-protection=none','-mno-outline-atomics',
        '-Wall','-Wextra','-Werror','-O2','-Wl,--build-id=sha1,--no-undefined,-z,relro,-z,now,-z,max-page-size=16384',SOURCE,'-o',OUT)
    dynamic=run(LLVM/'llvm-readelf','-dW',OUT);assert '(NEEDED)' not in dynamic
    assert not run(LLVM/'llvm-nm','--dynamic','--undefined-only',OUT).strip()
    assert '.eh_frame' in run(LLVM/'llvm-readelf','-SW',OUT), 'Native call frame must retain unwind information'
    raw=OUT.read_bytes();phoff=struct.unpack_from('<Q',raw,32)[0];ents,count=struct.unpack_from('<HH',raw,54)
    segments=[struct.unpack_from('<IIQQQQQQ',raw,phoff+i*ents) for i in range(count)]
    symbols={}
    for line in run(LLVM/'llvm-nm','--dynamic','--defined-only',OUT).splitlines():
        va,kind,name=line.split();assert kind=='T' and name.startswith('leica_final_');a=int(va,16)
        seg=next(s for s in segments if s[0]==1 and s[1]&1 and s[3]<=a<a+16<=s[3]+s[5]);off=seg[2]+a-seg[3]
        symbols[name]={'va':a,'guard16':raw[off:off+16].hex()}
    assert set(symbols)=={'leica_final_prepare','leica_final_set_target','leica_final_select','leica_final_disable','leica_final_stats'}
    assembly=run(LLVM/'llvm-objdump','-d',OUT);assert 'xpaclri' in assembly and re.search(r'cmp\s+x\d+, x30',assembly)
    bid=re.search(r'Build ID: (\w+)',run(LLVM/'llvm-readelf','-n',OUT))[1]
    sha=hashlib.sha256(raw).hexdigest();script=SOURCE.with_name('legend_pruner_custom_trial.js').read_text()
    assert "const LEGEND_FINAL_SELECTOR_ID='"+bid+"'" in script
    assert "const LEGEND_FINAL_SELECTOR_SHA='"+sha+"'" in script
    for spec in symbols.values():assert f"0x{spec['va']:x},'{spec['guard16']}'" in script
    assert 'Interceptor.replaceFast(finalAddress,selectAddress)' in script and 'originalLegend(' not in script
    for guard in ["['UltraHDR',0x68818,0x54d60]","['SuperHD',0x68810,0x52678]","['Legend',0x68808,0x510ec]"]:assert guard in script
    abi=check_customizer_abi();assert abi['passed'] and abi['source_final']['return']=='void' and abi['source_final']['pointer_arguments']==6
    report={'passed':True,'host_dispatch_cases':13,'host_config_checks':8,'target_elf_executed':False,
        'artifact':str(OUT.relative_to(ROOT)),'stage_destination':'/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/'+OUT.name,
        'bytes':len(raw),'sha256':sha,'build_id':bid,'needed':[],'undefined_symbols':[],
        'native_unwind_information':True,'javascript_identity_and_entry_guards_passed':True,
        'customizer_complete_final_abi_and_41_site_guards_passed':True,'script_sha256':hashlib.sha256(script.encode()).hexdigest(),
        'scope':'complete original sourceFinal for exact 14/21-byte M9/M3 names and real LR; original target trampoline for all other calls',
        'symbols':symbols}
    OUT.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
