#!/usr/bin/env python3
"""Locate the exact overstrict single-range guard using saved provider mappings."""
import hashlib
import json
import struct
from pathlib import Path
from check_v55_heap_stop import ROOT, EV, PI, load_maps


def main():
    plugin = ROOT/'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
    maps_path = PI/'snapshot-v60-provider-preview-install-failure.maps'
    message_path = PI/'snapshot-run-v60/messages.jsonl'
    blob = plugin.read_bytes()
    rows = load_maps(maps_path)
    path = '/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
    mapped = [r for r in rows if r['path'] == path]
    base = min(r['low'] for r in mapped)
    assert base == 0x6e6958f000
    spans = [('ELF header',0,64)]
    phoff = struct.unpack_from('<Q',blob,32)[0]
    phsize, count = struct.unpack_from('<HH',blob,54)
    found = False
    for i in range(count):
        off = phoff+i*phsize
        spans.append((f'program header {i}',off,phsize))
        typ,_,_,va,_,_,size,_ = struct.unpack_from('<IIQQQQQQ',blob,off)
        if typ != 4:
            continue
        spans.append((f'PT_NOTE {i}',va,size))
        pos = 0
        while pos+12 <= size:
            namesz,descsz,note_type = struct.unpack_from('<III',blob,va+pos)
            step = 12+((namesz+3)&~3)+((descsz+3)&~3)
            assert 12 <= step <= size-pos
            if note_type == 3 and namesz == 4 and blob[va+pos+12:va+pos+16] == b'GNU\0':
                assert blob[va+pos+16:va+pos+16+descsz].hex() == '60ccc9ca97a4613ab439501e5c67698f'
                spans.append(('GNU Build ID',va+pos+16,descsz))
                found = True
                break
            pos += step
        if found:
            break
    assert found
    spans += [('isEnabled head',0xd714,16),('V1 head',0xdafc,16),('candy head',0x10180,16),
              ('V2 full unchanged log-only stub',0x10f28,364),('V2 return tail',0x1107c,24),
              ('createFilter GOT (after V2 guard)',0x20ed8,8)]
    def covers(start,size):
        cursor = start
        used = []
        for _ in range(8):
            r = next((r for r in mapped if r['low'] <= cursor < r['high']),None)
            assert r and 'r' in r['protection']
            used.append(r)
            if start+size <= r['high']:
                return used
            cursor = r['high']
        raise AssertionError('Range bound')
    records = []
    for label,va,size in spans:
        used = covers(base+va,size)
        records.append(dict(label=label,va=hex(va),size=size,start=hex(base+va),end=hex(base+va+size),
                            oldSingleRangeWouldAccept=len(used)==1,contiguousReadableCoverage=True,ranges=used))
    failed = [r for r in records if not r['oldSingleRangeWouldAccept']]
    assert len(failed) == 1 and failed[0]['va'] == '0x10f28'
    assert [r['protection'] for r in failed[0]['ranges']] == ['r-xp','r-xp']
    events = [dict(line=i+1,**r['payload']) for i,l in enumerate(message_path.read_text().split('\n'))
              if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
    error = next(r for r in events if r.get('event') == 'legend-preview-observer-error')
    assert error['line'] == 69 and error['stage'] == 'install' and error['error'] == 'Error: Unreadable span'
    assert not any(r.get('event') == 'legend-preview-original-ready' for r in events)
    result = dict(passed=True,hostOnly=True,phoneMutated=False,pluginBase=hex(base),spans=records,installError=error,
                  sources=[dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [plugin,maps_path,message_path]],
                  conclusion='Only full V2 hash read crosses a current adjacent readable range boundary; original single-range guard is overstrict.',
                  limits=['Saved maps were collected after the install rejection, not atomically at each read.',
                          'No preview entry was installed; no original preview processing or algorithm binding is claimed.',
                          'Contiguous readable coverage retains all exact source guards and cannot eliminate concurrent unmapping.'])
    out = EV/'v60-preview-readable-ranges-audit.json'
    out.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS: all header/note/head/tail/GOT spans covered; only V2 full364B crosses adjacent RX ranges')
    print(hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
