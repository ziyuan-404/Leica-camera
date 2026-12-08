#!/usr/bin/env python3
"""Read-only source/target DSAC Legend storage category vs scene-type audit."""
import hashlib
import json
import struct
from pathlib import Path
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT

P=ROOT/'evidence/leica-moment-nezha28/phone-integration'
specs={
 'sourceDSAC':('src/nezha28-native/odm/lib64/libcom.xiaomi.dsac.so','8d4907f91caf30663bf5aa2fe6ee78a5cf404b41356cde14cb90eadc11111d28'),
 'targetDSAC':('evidence/leica-moment-nezha28/phone-integration/target-libcom.xiaomi.dsac.so','2119ec580b51ea3f300dbfc53eae4a29292bd99d3bf159f1f5deab8e3d075052'),
 'sourceCore':('src/nezha28-native/odm/lib64/libmicamera_hal_core.so','4d3f029f0e6244e838909e374e48ca867713c337c6ca291b008a000149196421'),
 'targetCore':('evidence/leica-moment-nezha28/phone-integration/target-libmicamera_hal_core.so','1113d84f36cf94f185ae6a20fe3188f1546483fa68473d065fe88960acd53056'),
 'sourcePolicy':('src/nezha28-native/odm/lib64/libmicamera_hal_policy.so','47e83ad82f3b9dae069488efed74f2625fa5e5f49f3c6dabcb51db91e0ca1147'),
 'targetPolicy':('evidence/leica-moment-nezha28/phone-integration/target-libmicamera_hal_policy.so','97c0a20c5c6317183ec67189b0f50b4da19bd308d205dc091cdb52d3df0d4e59'),
}
objects={};identities={};rows=[]
for label,(path,digest) in specs.items():
 obj=elf(ROOT/path);assert hashlib.sha256(obj[0]).hexdigest()==digest
 objects[label]=obj;identities[label]={'path':path,'sha256':digest,'buildId':obj[1]}

def guard(owner,va,word,meaning):
 actual=struct.unpack('<I',objects[owner][4](va,4))[0];assert actual==word,(owner,hex(va),hex(actual),hex(word))
 rows.append({'owner':owner,'va':hex(va),'word':f'{actual:08x}','meaning':meaning})

for owner,va,word,meaning in [
 ('sourceDSAC',0x1151dc,0x912cc421,'legendMode literal offset28b31'),
 ('sourceDSAC',0x115208,0x7100051f,'only legend byte1 selects source storage category4'),
 ('sourceDSAC',0x115210,0x531e7500,'storage category boolean shifted2, not SupportInfo scene type'),
 ('sourceDSAC',0x655a4,0xb900cac0,'getAlgoType result stored in StorageTask+c8'),
 ('sourceDSAC',0xf321c,0xb940ca31,'storage count reads task+c8'),
 ('sourceDSAC',0xf3224,0x6b14023f,'storage count compares real task category with argument'),
 ('sourceDSAC',0x118a60,0x52800081,'Legend QuickShot capacity asks count category4'),
 ('sourceDSAC',0x118a64,0xf9405108,'IForm category counter virtual slot+a0'),
 ('sourceDSAC',0x115664,0x3940b2e8,'source extra SupportInfo+2c flag in scene1 branch'),
 ('sourceDSAC',0x1156a4,0x52900148,'SupportInfo scene4 requires operation800a'),
 ('sourceDSAC',0x1156ac,0x5400b1e1,'other operation returns unchanged default mask'),
 ('sourcePolicy',0x674c4,0xb9404a68,'scene type source is policy session operation+48'),
 ('sourcePolicy',0x674e8,0x52900141,'800a session special case'),
 ('sourcePolicy',0x67728,0xb9027a69,'800a stores scene4 to policy+278'),
 ('sourcePolicy',0x67770,0xb9027a65,'ordinary default scene1 to policy+278'),
 ('sourcePolicy',0x1cc348,0xb9427a8b,'load policy scene classification'),
 ('sourcePolicy',0x1cc350,0xb900ce6b,'copy scene to PhgCreateInfo+cc'),
 ('targetPolicy',0x78a48,0x52900141,'target has same800a operation special case'),
 ('targetPolicy',0x78be4,0xb9026a69,'target800a stores scene4 to policy+268'),
 ('targetPolicy',0x78c2c,0xb9026a67,'target ordinary default scene1 to policy+268'),
 ('targetPolicy',0x1ece08,0xb9426a8b,'target load policy scene classification'),
 ('targetPolicy',0x1ece10,0xb900ce6b,'target copy scene to PhgCreateInfo+cc'),
 ('sourceCore',0x2b3e88,0xb940cec5,'source Photographer reads PhgCreateInfo+cc'),
 ('sourceCore',0x2b3e8c,0xb9041a65,'source scene copied to Photographer+418'),
 ('sourceCore',0x2c0134,0xb944180a,'source getDSACShotMode reads Photographer+418'),
 ('sourceCore',0x2c014c,0x2908afea,'source writes scene/op to SupportInfo+24/+28'),
 ('sourceCore',0x2c0174,0x390133e9,'source writes separate bool to SupportInfo+2c'),
 ('targetCore',0x29a7c8,0xb940cf03,'target Photographer reads PhgCreateInfo+cc'),
 ('targetCore',0x29a7cc,0xb903be63,'target scene copied to Photographer+3bc'),
 ('targetCore',0x2a6bc0,0xb943bc09,'target getDSACShotMode reads Photographer+3bc'),
 ('targetCore',0x2a6bd8,0x2904abe9,'target writes same SupportInfo+24/+28'),
]:guard(owner,va,word,meaning)

for owner,va in [('sourceDSAC',0x18e518),('targetDSAC',0x172208)]:
 obj=objects[owner];rel=obj[3][va]
 assert rel['type']==257 and rel['symbol']=='_ZN4dsac5IForm17getStorageAlgoNumEi' and rel['addend']==0
 assert rel['value']==dict(obj[2])[rel['symbol']]
 rows.append({'owner':owner,'va':hex(va),'slot':'0xa0','actualSymbol':rel})
# A direct BL reference audit distinguishes the uniquely connected storage category producer.
data,_,_,_,read=objects['sourceDSAC']
from elftools.elf.elffile import ELFFile
with (ROOT/specs['sourceDSAC'][0]).open('rb') as f:
 section=ELFFile(f).get_section_by_name('.text');textva=section['sh_addr'];text=section.data()
sites=[]
for i in range(0,len(text)-3,4):
 word=struct.unpack_from('<I',text,i)[0]
 if word&0xfc000000!=0x94000000:continue
 immediate=word&0x03ffffff
 if immediate&0x02000000:immediate-=0x04000000
 if textva+i+immediate*4==0x1888e8:sites.append(textva+i)
assert sites==[0x655a0],sites
rows.append({'owner':'sourceDSAC','getAlgoTypeDirectCallsites':[hex(x) for x in sites],'resultOwner':'StorageTask+c8','notProvenOwner':'SupportDSACInfo+24'})
result={'passed':True,'readOnly':True,'nativeExecuted':False,'identities':identities,'checks':rows,
 'conclusions':{'legendStorageCategory':'legend1 -> 4; legend2 -> 0 on that branch','supportSceneType':'policy session operation classification, ordinary default1, operation800a ->4','sourceLegendLimit9':'QuickShot admission capacity, not a proved foreground delay bypass','actualRuntimeValuesObserved':False},
 'limits':['Static ABI/control-flow audit; no source/target runtime SupportInfo values read','No claim that every possible indirect Legend-dependent scheduling path has been eliminated','No new policy/metadata values or code changes are proposed from this category distinction']}
out=P/'dsac-legend-scope-audit.json';out.write_text(json.dumps(result,indent=2)+'\n')
print(f'PASS {len(rows)} scope checks -> {out.relative_to(ROOT)}')
