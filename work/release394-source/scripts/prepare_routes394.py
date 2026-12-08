#!/usr/bin/env python3
"""Extend the existing guarded source-ASD snapshot gate to the M10R style."""
from pathlib import Path
import hashlib,json,shutil
R=Path('/Volumes/d/18pm_camera');D=Path(__file__).resolve().parent
BASE=R/'work/pudding4050-393-20261104/candidate/module/profiles';OUT=D/'profiles'
PROFILES=('pudding-os4050','pudding-os4060','popsicle-os4060','myron-os4060')
EXPECTED={'pudding-os4050':'5c69df3d12a9b4e2d5428b843b85c9df6682e942f54b331ee4728c8d1c50ba02','pudding-os4060':'6abbd2cd8bae38b7d258f4a609dc495816acf315b4231588de2a9bb3f882afb9','popsicle-os4060':'95be340a3236e6c4cbe69ac64dd7d789f45c4e7caeccb660a72e71a1fd729141','myron-os4060':'04b16b678580c998f7d088b449d75a5c6448f1bf6af5b0b1a8551bef2310a1db'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,old,new):
 if s.count(old)!=1:raise ValueError('Expected exact single change: '+old)
 return s.replace(old,new,1)
def main():
 if OUT.exists():raise FileExistsError(OUT)
 rows=[]
 for name in PROFILES:
  src=BASE/name/'scripts/awb-live.js'; assert sha(src)==EXPECTED[name];s=src.read_text()
  s=once(s,'function routeSourceSnapshot(module,legend,caller){return module===256&&(legend===1||legend===2)&&caller;}','function routeSourceSnapshot(module,legend,caller){return module===256&&(legend===1||legend===2||legend===3)&&caller;}')
  s=once(s,"assert(routeSourceSnapshot(256,1,true));assert(routeSourceSnapshot(256,2,true));","assert(routeSourceSnapshot(256,1,true));assert(routeSourceSnapshot(256,2,true));assert(routeSourceSnapshot(256,3,true));")
  s=once(s,'[[163,1,true],[167,2,true],[256,0,true],[256,1,false],[256,null,true]]','[[163,1,true],[167,2,true],[163,3,true],[256,0,true],[256,4,true],[256,1,false],[256,3,false],[256,null,true]]')
  s=once(s,"module:256,legends:[1,2],previewMetadataUnchanged:true", "module:256,legends:[1,2,3],previewMetadataUnchanged:true")
  path=OUT/name/'scripts/awb-live.js';path.parent.mkdir(parents=True);path.write_text(s)
  rows.append({'profile':name,'inputSHA256':sha(src),'outputSHA256':sha(path)})
 (D/'route-receipt394.json').write_text(json.dumps({'status':'OFFLINE_CANDIDATE','baseline':393,'rows':rows,'deviceRuntimeTested':False},indent=2)+'\n')
 print('Prepared four scoped source-ASD routes')
if __name__=='__main__':main()
