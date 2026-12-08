#!/usr/bin/env python3
"""Read-only exact-entry/unchanged-clone guard. No ADB or native execution."""
from pathlib import Path
import hashlib,json,subprocess
import check_snapshot_request_abi as original
s=Path(__file__).resolve().parent;r=s.parents[1]
base=(s/'legend_offcam_preprocess_abi_observe_trial.js').read_text()
candidate=(s/'legend_offcam_preprocess_abi_jpeg_trial.js').read_text()
old="'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',preProcess:0x27b4c,request:0x2c20c}"
new="'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',preProcess:0x27b4c,request:0x20548,requestHead:'3f2303d5ffc304d1eb2b0b6de9230c6d'}"
assert candidate.count(new)==1 and base.count(old)==1
restored=candidate.replace(new,old).replace('hex(entry,16)!==(spec.requestHead||requestHead)','hex(entry,16)!==requestHead')
assert restored==base,'only JPEG entry and its dedicated guard may change'
assert "const caller=Process.findModuleByAddress(this.returnAddress);" in candidate
assert "if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}" in candidate
p=r/'src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamjpeg.so';data=p.read_bytes()
assert hashlib.sha256(data).hexdigest()=='470b1048aa51b6d75041f4c4b7dcd24c9f441dfed8e133112beebfff98f4eed2'
loads,identity=original.elf_loads_and_id(data);assert identity=='1c206649e8724e9a99ab17e63ec59c4a'
def read(va,n):
 off,base=next((off,base) for off,base,size in loads if base<=va and va+n<=base+size)
 return data[off+va-base:off+va-base+n]
sites={0x20548:'3f2303d5ffc304d1eb2b0b6de9230c6d',0x2057c:'f30301aa',
       0x20dd8:'e00314aae10313aa7cd60094f503002a',0x2d87c:'e1031caab8020094',
       0x2e404:'883a40f9683a00f9883e40f9683e00f9880000b401210091200080521c9f0094'}
for va,expected in sites.items():assert read(va,len(expected)//2).hex()==expected,hex(va)
original_result=original.check()
subprocess.run(['node','--check',str(s/'legend_offcam_preprocess_abi_jpeg_trial.js')],check=True)
subprocess.run(['node',str(s/'check_jpeg_request_caller_diagnostic.js')],check=True)
print(json.dumps({'passed':True,'jpegEntry':'0x20548','sourceBuildId':identity,'instructionSites':len(sites),
 'otherBridgeBytesUnchanged':True,'targetEngineFilterUnchanged':True,'baseInnerHookRemoved':True,
 'originalStaticGuards':original_result,'scope':'static/host guards only; pending real capture/ownership/cleanup'},indent=2))
