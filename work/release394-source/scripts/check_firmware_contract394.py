#!/usr/bin/env python3
"""Read-only ELF identity and guard checks for each target snapshot route."""
from pathlib import Path
from elftools.elf.elffile import ELFFile
import hashlib,json,re
R=Path('/Volumes/d/18pm_camera'); D=Path(__file__).resolve().parent
roots={'pudding-os4050':R/'work/os4050-20261023/pudding','pudding-os4060':R/'work/series4060-20261103/pudding/stock','popsicle-os4060':R/'work/series4060-20261103/popsicle/stock','myron-os4060':R/'work/series4060-20261103/myron/stock'}
def inspect(p,symbol,va,head,expected_id=None):
 with p.open('rb') as f:
  elf=ELFFile(f);assert elf['e_machine']=='EM_AARCH64'; notes=elf.get_section_by_name('.note.gnu.build-id');bid=next(n['n_desc'] for n in notes.iter_notes() if n['n_type']=='NT_GNU_BUILD_ID')
  if expected_id is not None:assert bid==expected_id,(p,bid,expected_id)
  if symbol:
   hits=[x for x in elf.get_section_by_name('.dynsym').iter_symbols() if x.name==symbol and x['st_value']]
   assert len(hits)==1 and hits[0]['st_value']==va,(p,symbol,hex(va),len(hits))
  segs=[x for x in elf.iter_segments() if x['p_type']=='PT_LOAD' and x['p_vaddr']<=va and va+len(head)//2<=x['p_vaddr']+x['p_filesz']]
  assert len(segs)==1,(p,hex(va));seg=segs[0];f.seek(seg['p_offset']+va-seg['p_vaddr']);assert f.read(len(head)//2).hex()==head,(p,hex(va))
 return {'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'buildId':bid,'entry':hex(va)}
def main():
 src=R/'work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so'
 source=inspect(src,'ASD_GetSnapShotDecide',0x82808,'3f2303d5ff8301d1fd7b02a9f85f03a9','8085dd2a77246b371f2c457983fb2fcc')
 rows=[]
 for name,root in roots.items():
  text=(D/'profiles'/name/'scripts/awb-live.js').read_text()
  spec=json.loads(re.search(r'const snapshotRouteSpec=(\{[^\n]+\});',text).group(1))
  target_va=int(re.search(r'privateFactoryGuard\(target,\{va:(0x[0-9a-f]+),head:snapshotRouteSpec.targetHead\}\)',text).group(1),16)
  target=inspect(root/'odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so','ASD_GetSnapShotDecide',target_va,spec['targetHead'],spec['targetId'])
  adapter=inspect(root/'odm/lib64/libmicamera_adapter.so',None,0x7c1e8,'e0023fd6b5835ef8', 'd93718a2902f26da56e12c9f8b7c81d3')
  assert 'this.returnAddress.equals(adapter.base.add(0x7c1ec))' in text and spec['sourceId']==source['buildId']
  rows.append({'profile':name,'target':target,'adapter':adapter})
 (D/'firmware-contract394.json').write_text(json.dumps({'status':'PASS_STATIC_ELF_GUARDS','source':source,'rows':rows,'runtimeTested':False},indent=2)+'\n')
 print('PASS original ASD exports/heads and exact adapter return guard for',len(rows),'profiles')
if __name__=='__main__':main()
