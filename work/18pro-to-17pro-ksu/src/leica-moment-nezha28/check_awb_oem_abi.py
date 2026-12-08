#!/usr/bin/env python3
"""Check original AWB OEM enums and added payload fields. No phone writes."""
import json, struct, hashlib
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT
P=ROOT/'evidence/leica-moment-nezha28'
def main():
 s=elf(P/'resume-20261008/official-awb-load/lib/com.xiaomi.stats.awb.so')
 t=elf(P/'phone-integration/target-awb-20261008/com.xiaomi.stats.awb.so')
 manifest=json.loads((P/'resume-20261009/awb-oem-source-target-contract.json').read_text())
 for original,key,table,base,count in [(s,'source',0x4c82,0xfb78,25),(t,'target',0x4370,0xe230,22)]:
  entries=[base+4*x for x in struct.unpack('<'+'H'*count,original[4](table,2*count))]
  assert entries==[int(r['va'],16) for r in manifest[key]]
 for r in manifest['target'][1:]:
  i=r['type'];j=i if i<13 else i+1 if i<19 else i+2
  q=manifest['source'][j+1]
  assert q['error']==r['error']
  assert q['expected']==({7:307256,8:140,9:140}.get(i,r['expected']))
 # Identical spectral prefix except allocation of the final temporary FP register.
 a=bytearray(s[4](0x11ba0,0x1bc));b=bytearray(t[4](0xfff0,0x1bc))
 assert a[0x1b0:0x1b8].hex()=='722440bd921800bd'
 assert b[0x1b0:0x1b8].hex()=='702440bd901800bd'
 a[0x1b0:0x1b8]=b[0x1b0:0x1b8];assert a==b
 assert t[4](0x101ac,12).hex()=='3fc007f83f4007f8087840b9' # original zero hardware extras + old mode
 assert s[4](0x11d5c,12).hex()=='0aa05029107840bd118040bd' # new fields at 78/80/84, mode88
 assert s[4](0x10cb8,8).hex()=='0c3040b98c1800b9' # QSeg added source flag
 chi=elf(ROOT/'src/nezha28-native/odm/lib64/hw/camera.qcom.core.so')
 assert chi[4](0x1594340,4).hex()=='bf1800b9' # original QSeg producer (not MIseg)
 # Source AWB queries this exact global pool with camera=-1; type-checked
 # locked copy uses precisely the original pool fields, retaining shared ownership.
 assert chi[4](0x1596bb0,4).hex()=='60220091'
 assert chi[4](0x1596bb8,4).hex()=='662640f9'
 assert chi[4](0x1596bc4,8).hex()=='6f1e40f9f4ed41a9'
 assert chi[4](0x1596bf0,4).hex()=='870240b9'
 assert chi[4](0x1596934,4).hex()=='01008012'
 assert chi[4](0x159a1fc,12).hex()=='080180520820a072ff02086b'
 assert chi[4](0xfa34f,6)==b'AIAWB\0'
 assert chi[4](0x1595a1c,20).hex()=='1f08007181000054f66740f937008052170300b9'
 o=P/'resume-20261009/original-asd'
 power=elf(o/'source/vendor/lib64/libcameraopt.so')
 assert power[0]==(o/'target-libcameraopt.so').read_bytes()
 assert hashlib.sha256(power[0]).hexdigest()=='a3c87f4b533a5a233bc8551116cd0c6f3c48d6138f371ecaf488da1f2cbc4b61'
 assert power[4](0xd58ac,4).hex()=='00458052' # original new AlgoController size0x228
 print(json.dumps({'source':s[1],'target':t[1],'oemIndexAndPayloadChecks':True,'sourceOnlyRuntimeInputs':{'13':'Original AIAWB controller getFlag()==2','20':'Original ASD global pool, camera=-1'}}))
if __name__=='__main__':main()
