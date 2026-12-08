#!/usr/bin/env python3
"""Read-only exact-target VideoExif publisher/registry query guards; stdlib only."""
import hashlib,json,struct
from check_snapshot_request_abi import ROOT,elf_loads_and_id
from check_real_cct_videoexif import SPECS,read_va
SITES=json.loads(r'''[
  {
    "va": 22394284,
    "bytes": "b1835df8022b89522200a0722fda48f9f169623831250034370a00f0f7e201915501805226008052864a00b916000014",
    "meaning": "settings14958 then set all10-tag enabled flag73648"
  },
  {
    "va": 22394536,
    "bytes": "9f4a00b9",
    "meaning": "tagquery failure disables group"
  },
  {
    "va": 22394748,
    "bytes": "9f4a00b9",
    "meaning": "tagquery failure disables group"
  },
  {
    "va": 22394960,
    "bytes": "9f4a00b9",
    "meaning": "tagquery failure disables group"
  },
  {
    "va": 22395172,
    "bytes": "9f4a00b9",
    "meaning": "tagquery failure disables group"
  },
  {
    "va": 22395384,
    "bytes": "9f4a00b9",
    "meaning": "tagquery failure disables group"
  },
  {
    "va": 22416584,
    "bytes": "4a73409149cf41915b610a91f41f06a934027fb2ab0303d1e2d30391a0d303d14c7340914d73409139211991",
    "meaning": "x25=this73648 publish flag"
  },
  {
    "va": 22417020,
    "bytes": "0169ffb02170019124008052e7031c2aff0b00b9ff0300f90f31bb97e89f40f9286500b40b0140b97f0d007181f7ff544edb48f9012b89522100a072cd696138edf6ff34",
    "meaning": "GetDataList encoded captureIntent then requires value3"
  },
  {
    "va": 22417216,
    "bytes": "2c0340b99f050071616e0054",
    "meaning": "requires enabled flag exactly1"
  },
  {
    "va": 2625628,
    "bytes": "0d000108",
    "meaning": "encoded captureIntent0801000d"
  },
  {
    "va": 4384796,
    "bytes": "0e790412",
    "meaning": "metadata pool removes flag08000000"
  }
]''')
def main():
    spec=SPECS['target_core'];data=(ROOT/spec['path']).read_bytes();assert hashlib.sha256(data).hexdigest()==spec['sha256']
    loads,bid=elf_loads_and_id(data);assert bid==spec['buildId']
    for s in SITES:assert read_va(data,loads,s['va'],len(s['bytes'])//2).hex()==s['bytes'],hex(s['va'])
    intent=struct.unpack('<I',read_va(data,loads,0x28105c,4))[0];assert intent==0x0801000d and (intent&0xf7ffffff)==0x1000d
    word=struct.unpack('<I',read_va(data,loads,0x1560e94,4))[0];imm=word&0x3ffffff
    if imm&0x2000000:imm-=0x4000000
    assert word&0xfc000000==0x94000000 and 0x1560e94+imm*4==0x42d2d0
    from check_m9_cct_contract import SPECS as META
    meta=META['target_metadata'];md=(ROOT/meta['path']).read_bytes();assert hashlib.sha256(md).hexdigest()==meta['sha256']
    ml,mid=elf_loads_and_id(md);assert mid==meta['buildId']
    assert read_va(md,ml,0xdfd0,16).hex()=='3f2303d5fd7bbca9f70b00f9f65702a9'
    result={'passed':True,'offlineOnly':True,'nativeExecuted':False,'metadataWritten':False,'targetCoreSha256':spec['sha256'],
      'guardedPublisherSites':len(SITES),'sites':SITES,'queryGuardAddress':'target metadatautils+dfd0',
      'standardTag':{'encodedPoolTag':intent,'poolFlag':0x08000000,'tag':0x1000d,'name':'android.control.captureIntent','requiredValue':3,'requiredEnum':'VIDEO_RECORD'},
      'publisherRequiresAllTenTagQueriesSuccessful':True,'stillCaptureValue2DoesNotEnterVideoExifPublisher':True,
      'actualV59CaptureIntentRead':False,'globalVideoTagRegistrationProven':False,'requestContainerPropagationProven':False,
      'officialEnumSource':'https://android.googlesource.com/platform/system/media/+/refs/heads/main/camera/include/system/camera_metadata_tags.h',
      'doNotInfer':['missing MiMetadata item is not proof of missing global ID','SAT debug publisher existing is not proof of still capture publication','do not spoof video intent or register a fake blob']}
    out=ROOT/'evidence/leica-moment-nezha28/phone-integration/videoexif-publish-gate-static-check.json';out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'passed':True,'sites':len(SITES),'output':str(out)}))
if __name__=='__main__':main()
