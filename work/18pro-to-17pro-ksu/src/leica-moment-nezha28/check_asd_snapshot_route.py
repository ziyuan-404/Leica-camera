#!/usr/bin/env python3
"""Verify the source/target C entry wrappers and existing output conversion."""
import json,subprocess
from check_smartae_output_abi import H,O,S,T,read,main as check_output

def main():
 check_output()
 # The C wrappers are ABI-identical outside relocated branches.
 a,b=read(S,0x82808,0xf4),read(T,0x7e138,0xf4)
 for i in range(0,len(a),4):
  x,y=int.from_bytes(a[i:i+4],'little'),int.from_bytes(b[i:i+4],'little')
  if x>>26==0b100101 and y>>26==0b100101:continue
  assert x==y,hex(i)
 subprocess.run(['node',str(H/'route_asd_snapshot.js')],check=True)
 spec=dict(sourceId='8085dd2a77246b371f2c457983fb2fcc',targetId='' ,sourceHead=a[:16].hex(),targetHead=b[:16].hex())
 # Read the target's actual GNU build ID from its ELF note.
 import struct
 data=T.read_bytes();off=struct.unpack_from('<Q',data,32)[0];size,count=struct.unpack_from('<HH',data,54)
 for i in range(count):
  typ,_,pos,_,_,n,_,_=struct.unpack_from('<IIQQQQQQ',data,off+i*size)
  if typ!=4:continue
  j=pos
  while j+12<=pos+n:
   ns,ds,nt=struct.unpack_from('<III',data,j);start=j+12;desc=start+((ns+3)&~3)
   if nt==3 and data[start:start+ns]==b'GNU\0':spec['targetId']=data[desc:desc+ds].hex()
   j=desc+((ds+3)&~3)
 assert len(spec['targetId'])>=16
 prefix=(H/'isolated_plugin_factory_trial.js').read_text().split('function privateFactoryLoad(){')[0]
 pack=(H/'smartae_output_abi.js').read_text().split("if(typeof Process==='undefined')")[0]
 code=prefix+'\n'+pack+'\nconst snapshotRouteSpec='+json.dumps(spec)+';\n'+(H/'route_asd_snapshot.js').read_text()
 out=O/'route-asd-snapshot.js';out.write_text(code);subprocess.run(['node','--check',str(out)],check=True)
 (O/'snapshot-route-contract.json').write_text(json.dumps(spec,indent=2)+'\n');print(out)
if __name__=='__main__':main()
