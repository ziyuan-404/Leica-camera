#!/usr/bin/env python3
"""Prepare original scene-policy records on each collected sensor's own tuning."""
import hashlib
import json
import struct
from prepare_m9_calibration import calibrate, tuning_records
from pathlib import Path
from prepare_original_awb_preferences import chunks

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/etc/camera/mi_tuning'
ROLES = {'wide': 'nezha_ofilm_ovx10500u_wide_ii.bin',
         'ultra': 'nezha_ofilm_s5kjn5_ultra_i.bin',
         'tele': 'nezha_semco_s5khpe_tele_i.bin',
         'front': 'nezha_sunny_ov50m_front_i.bin'}


def prepare(device, bundle=None, calibrate_main=True):
    bundle = Path(bundle) if bundle is not None else ROOT/'evidence/install-20261011/device-bundles'/device
    paths = sorted((bundle/'odm/etc/camera/mi_tuning').glob('*.bin'))
    assert paths and all(p.name == 'default.bin' or p.name.startswith(device+'_') for p in paths)
    result = []
    for path in paths:
        roles = [r for r in ROLES if '_'+r+'_' in path.name]
        assert len(roles) == (0 if path.name == 'default.bin' else 1)
        reference = SOURCE/(ROLES[roles[0]] if roles else 'default.bin')
        header, target = chunks(path)
        original = chunks(reference)[1]
        for directory, modules in [('lcpref', (22, 23)), ('lcaec', (514, 515, 520, 521, 550, 551))]:
            keep = [c for label,c in target if label.get(1,[-1])[0] not in modules]
            policy = [c for label,c in original if label.get(1,[-1])[0] in modules]
            assert policy, (path, directory)
            out = bundle/'adapted'/directory/path.name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(header+b''.join(keep+policy))
            h, check = chunks(out)
            assert h == header
            assert [c for l,c in check if l.get(1,[-1])[0] not in modules] == keep
            assert [c for l,c in check if l.get(1,[-1])[0] in modules] == policy
            calibration = None
            if calibrate_main and directory == 'lcpref' and roles == ['wide']:
                data = out.read_bytes()
                records = tuning_records(out)[1]
                selected = [r for r in records if r[1].get(1) == [22] and r[1].get(2) == [1] and r[1].get(4) == [7]]
                assert len(selected) == 1
                offset, label, payload = selected[0]
                new, counts = calibrate(payload, {1: .99, 2: 1.06})
                start = offset + 4 + struct.unpack_from('<I', data, offset)[0] + 4
                assert data[start:start+len(payload)] == payload
                out.write_bytes(data[:start] + new + data[start+len(payload):])
                after = tuning_records(out)[1]
                changed = [(a,b) for a,b in zip(records, after) if a != b]
                assert len(after) == len(records) and len(changed) == 1
                assert changed[0][0][1] == changed[0][1][1] == label
                calibration = dict(red=.99, blue=1.06, changedRecords=1, gridValueCounts=counts)
            result.append(dict(calibration=calibration,file=str(out.relative_to(bundle/'adapted')), source=reference.name,
                               targetSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                               outputSha256=hashlib.sha256(out.read_bytes()).hexdigest(),
                               retainedRecords=len(keep), originalPolicyRecords=len(policy)))
    report = dict(device=device, files=result, runtimeTested=False,
                  sensorCalibrationRetained=True, proManualCalibrationCopied=calibrate_main)
    (bundle/'adapted/tuning-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(device, len(result), 'private tuning files verified')


if __name__ == '__main__':
    for device in ('pudding','popsicle'): prepare(device)
