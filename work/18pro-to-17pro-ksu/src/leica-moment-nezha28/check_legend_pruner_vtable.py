#!/usr/bin/env python3
"""Actual ELF slot/caller/selector ABI guards for one Final data-slot candidate. No source ELF execution."""
import hashlib,json,re,struct
from pathlib import Path
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT,elf_loads_and_id
S=ROOT/'src/leica-moment-nezha28';E=ROOT/'evidence/leica-moment-nezha28';P=E/'phone-integration'
source=S/'legend_pruner_vtable_trial.js';text=source.read_text()
paths={'engine':P/'target-libmialgoengine.so','target':P/'target-libmialgoengine_custom.so',
       'source':ROOT/'src/nezha28-native/odm/lib64/libmialgoengine_custom.so',
       'selector':E/'m9-native/libnezha28_legend_final_selector.so'}
ids={'engine':'4005a05d8f264351c50719b41e5ebb60','target':'588a1d0e6fb12c85b4965a9c6953bb72',
     'source':'30642adbe0c90d1e7786bf5ed493b1bc','selector':'a3cd2c6dc0cfafd3ffedb353ea4817ecfa5a858e'}
rows={k:elf(v) for k,v in paths.items() if k!='selector'}
selectorData=paths['selector'].read_bytes();selectorLoads,selectorId=elf_loads_and_id(selectorData)
def selectorRead(va,n):
    offset=next(o+va-v for o,v,z in selectorLoads if v<=va and va+n<=v+z)
    return selectorData[offset:offset+n]
rows['selector']=(selectorData,selectorId,[],{},selectorRead)
for k,row in rows.items():assert row[1]==ids[k],k
_,_,symbols,relocs,read=rows['target'];symbols=dict(symbols)
name=re.search(r"const resolvedFinal=dlsym\(targetHandle,legendPrunerText\('([^']+)'\)\)",text).group(1)
assert symbols[name]==0x5ba0c
assert symbols['_ZTVN7mialgo223QcomPrunerCustomizationE']==0x64008
r=relocs[0x64048];assert r==dict(type=257,symbol=name,value=0x5ba0c,addend=0)
got=relocs[0x644f0];assert got==dict(type=1025,symbol='_ZTVN7mialgo223QcomPrunerCustomizationE',value=0x64008,addend=0)
assert 0x64048==0x64008+16+0x30
assert symbols['_ZN7mialgo224CustomizationManagerImpl22GetPrunerCustomizationEv']==0x5fda4
# Factory uses its exact GLOB_DAT vtable, adds the Itanium two-word prefix and stores vptr.
assert read(0x5fdc8,20).hex()=='280000b0087942f9600600f908410091080000f9'
engine=rows['engine'][4]
assert engine(0x170b6c,40).hex()=='3b0340f9761b40f9e1430a91e2430791e3e30991e4c30891e5230991e00319aac0023fd6fbef40f9'
# blr x22 leaves LR=170b90; all six original ABI argument registers are set at the same call.
assert struct.unpack('<I',engine(0x170b8c,4))[0]==0xd63f02c0
checks=[]
for module,_id,off,head in re.findall(r"legendPrunerGuard\((engine|target|source|selector),(\w+),0x([0-9a-f]+),'([0-9a-f]+)'\)",text):
    va=int(off,16);assert rows[module][4](va,16).hex()==head,(module,off);checks.append(dict(module=module,va=hex(va),head=head))
assert len(checks)==14,len(checks)
assert hashlib.sha256(rows['selector'][0]).hexdigest()=='5148d2a54f9a48325a92bce461c777883344226e3b8f988cf04c89c14ac11a39'
ndk=Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/sysroot/usr/include/dlfcn.h').read_text()
assert re.search(r'#define RTLD_NOW\s+0x00002',ndk) and re.search(r'#define RTLD_NOLOAD\s+0x00004',ndk)
assert "load(legendPrunerText(target.path),6,ptr(0))" in text
assert 'setTarget(original)' in text and 'Interceptor.replaceFast' not in text
assert 'targetSlotRestored:false' in text and 'stopTargetReads:false,stopTargetWrites:false' in text
result=dict(passed=True,offlineOnly=True,nativeExecuted=False,candidateSha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    actualFiles={k:dict(path=str(paths[k]),buildId=ids[k],sha256=hashlib.sha256(rows[k][0]).hexdigest()) for k in paths},
    targetVtable=dict(symbol='_ZTVN7mialgo223QcomPrunerCustomizationE',va='0x64008',addressPoint='0x64018',methodOffset='0x30',slot='0x64048',relocation=r,factoryGot='0x644f0',factoryGotRelocation=got),
    caller=dict(va='0x170b8c',returnVa='0x170b90',indirectRegister='x22',vtableSlot='0x30',abi='void six pointer registers x0..x5 preserved'),
    guards=checks,originalSelectorArtifactUnchanged=True,requiresActualDeviceNOLOADHandleAndSlotProof=True,
    limits=['Static relocation proves this target vtable slot, not that a future device copy passes runtime checks.','Native NOLOAD pin must resolve the exact original Final pointer; another namespace/copy or inaccessible namespace is refused.','No Frida target trampoline is created; one pre-existing source Final observer still requires provider restart before script unload.','Exception-balanced active counters and concurrent install/module unload are not established by this check.'])
(E/'pruner-vtable-elf-check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
