#!/usr/bin/env python3
"""Check original WB copy ABI and actual combined-trial evidence, not color equality."""
import hashlib
import json
import re
from pathlib import Path
from check_legend_preview_original import elf

root=Path(__file__).resolve().parents[4]
base=root/'work/18pro-to-17pro-ksu'
evidence=base/'evidence/leica-moment-nezha28/resume-20261009/gamma-raw-fix'
_,_,_,_,read=elf(base/'src/nezha28-native/odm/lib64/libmetadataHelper.so')
for va in (0x3b818,0x3bb14):
    assert read(va,16).hex()=='3f2303d5ff4301d1fd7b02a9f65703a9'
assert read(0x3bac8,28).hex()=='e80b40f9000140fd010940bd080d40b9800200fd810a00bd880e00b9'
assert read(0x3bdc4,28).hex()=='e80b40f9090140b9004140fc010d40bd890200b9804200fc810e00bd'
for name in ('aec-tone-combined-trial2','snapshot-wb-observer'):
    s=json.loads((evidence/name/'session.json').read_text())
    assert str(s['provider_pid'])==s['provider_after'] and not s['cleanup_errors']
    assert s['policy_before']==s['policy_after'] and s['enforcing']=='Enforcing'
    if name.startswith('aec'):
        assert not s['result']['aec']['aec']['remaining']
        t=s['result']['tone'];assert t['repaired']==6 and not t['errors']
        counters={x['name']:x['value'] for x in t['cache']}
        assert counters['hits']==6 and not counters['misses'] and not counters['conflicts']
    else:
        assert s['result']['counts']['GetAWBFrameControl']>0 and not s['result']['errors']
for stamp in ('224530','224547','224618'):
    data=(evidence/f'IMG_20261009_{stamp}.jpg').read_bytes();found=[]
    for item in re.findall(rb'<MiContainer:Item\b[^>]*>',data):
        a={k.decode():v.decode() for k,v in re.findall(rb'MiItem:(\w+)="([^"]*)"',item)}
        if a.get('OffsetType')!='EOF':continue
        start=len(data)-int(a['Offset']);size=int(a['length']);n=int(a['SHA_length'])
        assert 0<=start<=start+size<=len(data) and 0<n<=size
        assert hashlib.sha256(data[start:start+n]).hexdigest()==a['SHA']
        found.append(a['name'])
    assert found==(['Legend.MONOPAN'] if stamp=='224618' else ['Legend.M9','Legend.M9.meta'])
print('PASS: native WB ABI, combined runtime/cleanup, three photo payloads. Visual match remains unaccepted.')
