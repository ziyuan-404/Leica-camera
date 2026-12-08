#!/usr/bin/env python3
"""Check real firmware templates and entry guards; never execute vendor ELF."""
import hashlib,json,re,struct,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
R=H.parents[1]
O=R/'evidence/leica-moment-nezha28/resume-20261009/original-asd'
S=R/'src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so'
T=O.parent/'original-aec/target-com.xiaomi.plugin.asd.so'
A=R/'evidence/leica-moment-nezha28/phone-integration/target-adapter.so'
def read(path,va,n):
 b=path.read_bytes();off=struct.unpack_from('<Q',b,32)[0];size,count=struct.unpack_from('<HH',b,54)
 for i in range(count):
  typ,_,start,base,_,files,_,_=struct.unpack_from('<IIQQQQQQ',b,off+i*size)
  if typ==1 and base<=va and va+n<=base+files:return b[start+va-base:start+va-base+n]
 raise ValueError(hex(va))
def main():
 code=(H/'smartae_output_abi.js').read_text()
 for owner,va,head in re.findall(r'privateFactoryGuard\((source|adapter),\{va:(0x[0-9a-f]+),head:\'([0-9a-f]+)\'',code):
  assert read(S if owner=='source' else A,int(va,16),16).hex()==head,(owner,va)
 templates=[]
 for sa,ta in [(0x2428c,0x23284),(0x25018,0x2400c)]:
  s,t=read(S,sa,3468),read(T,ta,3464)
  assert s[0x494:0x498]==bytes(4)
  assert s[:0x494]+s[0x498:]==t
  templates.append(dict(source=sa,target=ta,mappedSha256=hashlib.sha256(t).hexdigest()))
 # Actual metadata copy sizes and source-only field store in original algorithms.
 assert read(S,0x7c814,4).hex()=='83b18152'
 assert read(O/'source/odm/lib64/libmismartae.so',0x72890,4).hex()=='689604b9'
 subprocess.run(['node',str(H/'smartae_output_abi.js')],check=True)
 prefix=(H/'isolated_plugin_factory_trial.js').read_text().split('function privateFactoryLoad(){')[0]
 script=O/'smartae-output-abi.js';script.write_text(prefix+code)
 subprocess.run(['node','--check',str(script)],check=True)
 report=dict(sourceBytes=3468,targetBytes=3464,insertedAt=0x494,templates=templates,
  sourceSha256=hashlib.sha256(S.read_bytes()).hexdigest(),targetSha256=hashlib.sha256(T.read_bytes()).hexdigest(),scriptSha256=hashlib.sha256(script.read_bytes()).hexdigest())
 (O/'smartae-output-abi-contract.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
