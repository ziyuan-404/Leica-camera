#!/usr/bin/env python3
"""Map the private Nezha TELE strategy to Pandora's physical ULTRATELE role.

No scene/EV/color values are fitted. Hardware descriptions come from the phone.
Only the isolated M3/M9 ASD config directory may consume these files.
"""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/original-asd/config-source/odm/etc/camera'
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261010/tele-smartae-config'


def adapt(value, changes, path=()):
    if isinstance(value, dict):
        # A role alias, including source defaults that already name ULTRATELE:
        # the real rear lens uses the source TELE strategy consistently.
        if 'TELE' in value:
            value['ULTRATELE'] = copy.deepcopy(value['TELE'])
            changes.append('/'.join((*path, 'ULTRATELE')))
        for key, child in value.items():
            adapt(child, changes, (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            adapt(child, changes, (*path, str(index)))


def check_original(original, actual, path=()):
    if isinstance(original, dict):
        for key, child in original.items():
            if key == 'ULTRATELE' and 'TELE' in original:
                continue
            check_original(child, actual[key], (*path, key))
        if 'TELE' in original:
            assert actual['ULTRATELE'] == actual['TELE'], path
    else:
        assert original == actual, path


def main():
    target = json.loads((OUT.parent / 'target-smartae-hardware.json').read_text())
    hardware = target['SENSOR_CONFIG']['ULTRATELE']
    assert hardware['sensorZoomRatio'] == 5 and hardware['sensorType'] == 'ULTRATELE'
    OUT.mkdir(exist_ok=True)
    rows = []
    for source in sorted(SOURCE.glob('*.json')):
        if not (source.name.startswith('smartae') or source.name == 'xiaomismartaeconfig.json'):
            continue
        original = json.loads(source.read_text())
        result = copy.deepcopy(original)
        changes = []
        adapt(result, changes)
        check_original(original, result)
        if not changes:
            continue
        if source.name == 'smartae_hardware_config.json':
            result['SENSOR_CONFIG']['ULTRATELE'] = copy.deepcopy(hardware)
            result['FULLSIZE_QUAD']['ULTRATELE'] = copy.deepcopy(target['FULLSIZE_QUAD']['ULTRATELE'])
        data = (json.dumps(result, indent=2, ensure_ascii=False) + '\n').encode()
        (OUT / source.name).write_bytes(data)
        rows.append(dict(file=source.name, sourceSha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                         sha256=hashlib.sha256(data).hexdigest(), aliases=changes))
    assert rows and any(r['file'] == 'smartae_AlgoType_SR_evlist.json' for r in rows)
    (OUT / 'manifest.json').write_text(json.dumps(rows, indent=2) + '\n')
    print(json.dumps(dict(files=len(rows), role='TELE -> ULTRATELE', physicalZoom=5,
                          originalStrategyValuesUnchanged=True)))


if __name__ == '__main__':
    main()
