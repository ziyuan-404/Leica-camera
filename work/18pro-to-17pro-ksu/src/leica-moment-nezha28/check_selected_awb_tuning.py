#!/usr/bin/env python3
"""Validate original import ABI and match observed complete payload fingerprints."""
import hashlib
import json
import struct
import sys
from pathlib import Path
from check_legend_preview_original import elf, ROOT
from inspect_official_awb_tuning import tuning_records


def fingerprint(data):
    value = 14695981039346656037
    for byte in data:
        value = ((value ^ byte) * 1099511628211) & ((1 << 64) - 1)
    return format(value, 'x')


def main():
    assert fingerprint(b'') == 'cbf29ce484222325'
    assert fingerprint(b'hello') == 'a430d84680aabd0b'
    base = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
    lib = base / 'official-strategy-source/odm/lib64/libmituning_datacenter_base.so'
    data, bid, symbols, relocs, read = elf(lib)
    assert hashlib.sha256(data).hexdigest() == '43461244ae4e2ae9a1ce1727cc2cfcdf4f71bda9b08d26d8f49c49055a54ead6'
    assert read(0x34afc, 16).hex() == 'ff4301d1f85f01a9f65702a9f44f03a9'
    assert relocs[0x835a8]['symbol'] == '_ZN6google8protobuf11MessageLite14ParseFromArrayEPKvi'
    assert relocs[0x835a8]['type'] == 1026
    if len(sys.argv) == 1:
        print('Original parse import and fingerprint checks passed')
        return
    session = Path(sys.argv[1])
    result = json.loads(session.read_text())['result']
    rows = result.get('tuning', result)['rows']
    known = {}
    for origin, folder in [('source', 'official-strategy-source/odm/etc/camera/mi_tuning'),
                           ('target', 'target-awb-20261008/mi_tuning')]:
        for path in (base / folder).glob('*.bin'):
            for _, label, payload in tuning_records(path)[1]:
                key = (len(payload), fingerprint(payload), payload[:128].hex())
                known.setdefault(key, []).append({'origin': origin, 'file': path.name, 'label': label,
                                                  'sha256': hashlib.sha256(payload).hexdigest()})
    result = []
    for row in rows:
        key = (row['bytes'], row['hash'], row['prefix'][:min(128, row['bytes']) * 2])
        result.append({**row, 'key': list(struct.unpack('<7i', bytes.fromhex(row['key']))),
                       'matches': known.get(key, [])})
    out = session.parent / 'selected-payload-matches.json'
    out.write_text(json.dumps(result, indent=2) + '\n')
    for row in result:
        if row['module'] in ('AWBPreference', 'AWBExtend', 'AWBCCM'):
            print(row['module'], row['bytes'], [(m['origin'], m['file']) for m in row['matches']])
    print(json.dumps({'records': len(rows), 'matched': sum(bool(r['matches']) for r in result), 'output': str(out)}))


if __name__ == '__main__':
    main()
