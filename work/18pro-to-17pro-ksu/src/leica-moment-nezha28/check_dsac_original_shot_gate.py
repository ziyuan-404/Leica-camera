#!/usr/bin/env python3
"""Exact original source/target first-shot tripod delay gates. Local ELF reads only."""
import hashlib
import json
import struct
from pathlib import Path
from check_legend_preview_original import elf

ROOT = Path(__file__).resolve().parents[2]
P = ROOT/'evidence/leica-moment-nezha28/phone-integration'
paths = {'source':ROOT/'src/nezha28-native/odm/lib64/libcom.xiaomi.dsac.so',
         'target':P/'target-libcom.xiaomi.dsac.so'}
rows = {name:elf(path) for name,path in paths.items()}
assert rows['source'][1] == '4e6109adc5f21ab6f2128185658d42be'
assert rows['target'][1] == '40ab715c7206a88f670fd4fba06560d1'
checks=[]
def exact(owner, va, words, label):
    expected=struct.pack('<'+'I'*len(words),*words)
    actual=rows[owner][4](va,len(expected))
    assert actual == expected, (owner,hex(va),label)
    checks.append({'owner':owner,'va':hex(va),'bytes':actual.hex(),'label':label})
exact('source',0x114490,[0xf900201f],'open clears this+0x40')
exact('source',0x114530,[0xa903fc1f],'init clears this+0x38 and this+0x40')
exact('source',0x11aaa4,[0xf9402268,0x39443669,0xf100011f,0x1a9fd7e8,0x6a080136],
      'original tripod candidate requires snapshot times >0 and enableTripodDelay')
exact('target',0xfd5bc,[0xf9402268,0x39441669,0xf100011f,0x1a89d3f8],
      'target tripod candidate has the same >0 snapshot gate')
exact('source',0x11a508,[0xf9402268,0x381cc3bf,0x91000508,0xf9002268],
      'source decideStorageStatus increments this+0x40 after delay decision')
exact('target',0xfcee4,[0xf9402268,0x381cc3bf,0x91000508,0xf9002268],
      'target decideStorageStatus increments this+0x40 after delay decision')
exact('source',0x11a3b4,[0xaa1303e0,0x2a1803e1,0x9401c125],
      'source calls original isAlgoProcessDelay before increment')
exact('target',0xfcd90,[0xaa1303e0,0x2a1803e1,0x9401be1e],
      'target calls original isAlgoProcessDelay before increment')
assert rows['target'][4](0x2a5f4,230).split(b'\0')[0] == (
    b'delay:%d, newTemp:%d, DsacLite %d, snapShotTimes:%ld, algoDelayPolicyTimer:%ld, '
    b'tripodStatus:%d/%d,isSupAlgoDelay:%d, isSupHighTempDelay:%d, disableAlgoDelay:%d')
# Log ABI: variable args x6=delay,x7=newTemp,stack0=lite,stack8=this+40.
exact('target',0xfd650,[0xf9402268],'log loads the same this+0x40')
exact('target',0xfd6a4,[0xa900a7e8],'log places this+0x40 at vararg stack+8')
source_format=rows['source'][4](0x2d556,500).split(b'\0')[0]
assert b'snapShotTimes:%ld' in source_format,source_format
exact('source',0x11ac58,[0xf9402268],'source log loads the same snapshot-times field')
exact('source',0x11acc4,[0xa90127e8],'source log places snapshot-times at vararg stack+16')
result={'passed':True,'readOnly':True,'phoneAccess':False,'nativeExecuted':False,
        'files':{name:{'path':str(paths[name]),'sha256':hashlib.sha256(rows[name][0]).hexdigest(),
                       'buildId':rows[name][1]} for name in rows},
        'checks':checks,'field':{'offset':'0x40','originalLogName':'snapShotTimes','width':8},
        'sourceFormat':source_format.decode(),'targetFormatVA':'0x2a5f4','sourceFormatVA':'0x2d556',
        'sourceOrder':{'delayCall':'0x11a3bc','increment':'0x11a508..0x11a514'},
        'targetOrder':{'delayCall':'0xfcd98','increment':'0xfcee4..0xfcef0'},
        'interpretation':'Both original implementations test prior snapshot count >0 for the tripod delay candidate, then increment it in decideStorageStatus. This supports the observed first immediate/second delayed sequence.',
        'limits':['This is a statically verified original branch, not a source-device execution.',
                  'Other force/thermal/mask/config gates can affect the final result; snapshot count alone is not sufficient.',
                  'Current runtime count was not directly sampled; original v62 function returns false/true and timer duration were sampled.',
                  'No counter, tripod status, scheduler policy or metadata is changed.']}
(P/'dsac-original-shot-gate-audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'passed':True,'checks':len(checks),'field':result['field'],'phoneAccess':False}))
