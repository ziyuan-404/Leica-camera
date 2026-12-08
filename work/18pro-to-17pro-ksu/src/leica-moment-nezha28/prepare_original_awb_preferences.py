#!/usr/bin/env python3
"""Carry complete original preference/link-key records into private sensor bins.

The original datacenter keeps all scene selection logic. No color numbers or
labels are synthesized. Sensor statistics, OTP-related tuning and every other
module remain byte-identical to the actual phone's records.
"""
from pathlib import Path
import hashlib
import json
import struct
from inspect_official_awb_tuning import tuning_records, wire
from check_legend_preview_original import ROOT, elf

BASE = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/original-preferences'
MAPPING = {
    'pandora_sunny_stx9500u_wide_ii.bin': 'nezha_ofilm_ovx10500u_wide_ii.bin',
    'pandora_ofilm_stx9500u_wide_i.bin': 'nezha_semco_ovx10500u_wide_i.bin',
    'pandora_sunny_ov50m_ultra_i.bin': 'nezha_ofilm_s5kjn5_ultra_i.bin',
    'pandora_ofilm_s5kjn5_tele_ii.bin': 'nezha_semco_s5khpe_tele_i.bin',
    'pandora_sunny_s5kjn5_tele_i.bin': 'nezha_semco_s5khpe_tele_i.bin',
}


def chunks(path):
    data = path.read_bytes()
    records = tuning_records(path)[1]
    starts = [r[0] for r in records] + [len(data)]
    return data[:starts[0]], [(r[1], data[a:b]) for r, a, b in zip(records, starts, starts[1:])]


def selected(label):
    return label.get(1) in ([22], [23])


def main():
    OUT.mkdir(exist_ok=True)
    dest = OUT / 'mi_tuning'
    dest.mkdir(exist_ok=True)
    manifest = []
    source = BASE / 'official-strategy-source/odm/etc/camera/mi_tuning'
    target = BASE / 'target-awb-20261008/mi_tuning'
    for path in sorted(target.glob('*.bin')):
        header, rows = chunks(path)
        source_path = source / MAPPING[path.name] if path.name in MAPPING else None
        original_rows = chunks(source_path)[1] if source_path else rows
        preferences = [chunk for label, chunk in original_rows if selected(label)]
        retained = [chunk for label, chunk in rows if not selected(label)]
        merged = header + b''.join(retained + preferences)
        out = dest / path.name
        out.write_bytes(merged)
        new_header, new_rows = chunks(out)
        assert new_header == header
        assert [c for l, c in new_rows if not selected(l)] == retained
        assert [c for l, c in new_rows if selected(l)] == preferences
        # Preserve whole source field payloads and all source scene/link labels.
        assert len(preferences) > 0
        manifest.append({'target': path.name, 'source': source_path.name if source_path else path.name,
                         'preferenceRecords': len(preferences), 'otherRecords': len(retained),
                         'sourceSha256': hashlib.sha256(source_path.read_bytes()).hexdigest() if source_path else None,
                         'targetSha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                         'outputSha256': hashlib.sha256(merged).hexdigest()})
    lib = BASE / 'official-strategy-source/odm/lib64/libmituning_datacenter.so'
    data, bid, _, _, read = elf(lib)
    old = b'/odm/etc/camera/mi_tuning\0'
    assert data.count(old) == 1
    offset = data.index(old)
    # Convert the unique file offset through ELF PT_LOAD, not an assumed VA.
    eh = struct.unpack_from('<16sHHIQQQIHHHHHH', data)
    loads = [struct.unpack_from('<IIQQQQQQ', data, eh[5] + i * eh[9]) for i in range(eh[10])]
    va = next(p[3] + offset - p[2] for p in loads if p[0] == 1 and p[2] <= offset < p[2] + p[5])
    assert read(va, len(old)) == old
    (OUT / 'manifest.json').write_text(json.dumps({'files': manifest, 'privateRoot': '/data/vendor/lcpref',
        'datacenterBuildId': bid, 'rootVa': va, 'rootBytes': len(old),
        'manualColorValues': False, 'sensorCalibrationRecordsChanged': False}, indent=2) + '\n')
    print(json.dumps({'files': len(manifest), 'rootVa': hex(va), 'output': str(OUT)}))


if __name__ == '__main__':
    main()
