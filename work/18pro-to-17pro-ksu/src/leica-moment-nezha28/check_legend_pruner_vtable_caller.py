#!/usr/bin/env python3
"""Caller-bound NOLOAD ABI/identity proof from actual target libdl; no device calls."""
import hashlib,json,re,subprocess,sys
from pathlib import Path
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT,elf_loads_and_id
S=ROOT/'src/leica-moment-nezha28';E=ROOT/'evidence/leica-moment-nezha28';source=S/'legend_pruner_vtable_caller_trial.js';text=source.read_text()
subprocess.run([sys.executable,str(S/'check_legend_pruner_vtable.py')],check=True,stdout=subprocess.DEVNULL)
base=json.loads((E/'pruner-vtable-elf-check.json').read_text());assert base['passed'] and base['candidateSha256']=='b909888a805fddb8a5a246fb6f392defd353d57f421f187bc94069aea16ca004'
libdl=ROOT/'evidence/gallery-v2-research/namespace/target-libdl.so';data=libdl.read_bytes();loads,bid=elf_loads_and_id(data);assert bid=='43bc85b43a74828fb4551ddc0b85d870'
def read(va,n):
    off=next(o+va-v for o,v,z in loads if v<=va and va+n<=v+z);return data[off:off+n]
assert read(0x401c,16).hex()=='3f2303d5fd7bbfa9fd030091ff2003d5'
assert read(0x402c,16).hex()=='e2031eaaa2000094fd7bc1a8bf2303d5'
assert read(0x4028,4).hex()=='ff2003d5' and read(0x402c,4).hex()=='e2031eaa' # xpaclri; x2=callerLR
assert int.from_bytes(read(0x4030,4),'little')==0x940000a2 and 0x4030+0xa2*4==0x42b8
assert read(0x42b8,16).hex()=='3000009011a240f91002059120021fd6'
llvm=Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin/llvm-readelf')
relocs=subprocess.check_output([str(llvm),'-rW',str(libdl)],text=True)
assert re.search(r'^0000000000008140\s+\S+\s+R_AARCH64_JUMP_SLOT\s+\S+\s+__loader_dlopen \+ 0$',relocs,re.M)
assert "new NativeFunction(callerLoader,'pointer',['pointer','int','pointer'])" in text and "callerLoad(legendPrunerText(target.path),6,finalAddress)" in text
assert "namespaceAnchor:{path:target.path,base:target.base.toString(),va:'0x5ba0c',address:finalAddress.toString()}" in text
assert "platformDl.base.add(0x8140).readPointer().equals(callerLoader)" in text
assert "return p.isNull()?'no dlerror':p.readCString()" in text
result=dict(passed=True,offlineOnly=True,nativeExecuted=False,candidateSha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    inheritedTargetSourceSelectorABI=base,platformLibdl=dict(path=str(libdl),sha256=hashlib.sha256(data).hexdigest(),buildId=bid,dlopen='0x401c',callerMove='0x402c',call='0x4030',plt='0x42b8',got='0x8140',symbol='__loader_dlopen',abi='pointer(path, int flags, pointer caller)'),
    noLoadFlags=6,namespaceAnchor='exact target custom BuildID588a1d0e6fb12c85b4965a9c6953bb72 originalFinal+0x5ba0c',
    handleMustResolveExactSameFinal=True,newCopyFallback=False,diagnosticChange='lastError readCString() stops at NUL',
    limits=['Caller-bound NOLOAD is verified statically; actual existing-copy namespace visibility and returned handle still need device proof.','Runtime platform libdl export/BuildID/GOT guards reject interposition or a different platform ABI.','All original Final publication, strong-owner stop and concurrency/exception limits remain unchanged.'])
(E/'pruner-vtable-caller-elf-check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='inheritedTargetSourceSelectorABI'}))
