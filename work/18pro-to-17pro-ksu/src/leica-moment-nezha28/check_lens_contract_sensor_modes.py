#!/usr/bin/env python3
"""Offline firmware/config/ABI evidence for the next independent source CV query."""
import hashlib
import json
import re
from pathlib import Path

from check_legend_preview_original import elf

ROOT = Path(__file__).resolve().parents[2]
PI = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
SOURCE = ROOT / 'src/nezha28-native/odm'
FILL = '_ZN8ChxUtils18FillTuningModeDataEP11ChiMetadata25ChiModeUsecaseSubModeTypejPjS3_S3_S3_P22ChiTuningModeParameter'
ADJUST = '_ZN8ChxUtils20AdjustTuningModeDataEP11ChiMetadataR22ChiTuningModeParameter'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def config(path):
    # Preserve quoted strings while removing the shipped JSON comments.
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*[\s\S]*?\*/',
                  lambda m: m.group(1) or '', path.read_text())
    rows = json.loads(text)['CameraIdList']['CameraId']
    assert len({row['PhysicalId'] for row in rows}) == len(rows)
    return {row['PhysicalId']: row for row in rows}


source_config = SOURCE / 'etc/camera/xiaomi/aispsensormodesettings.json'
target_config = PI / 'lens_contract-target41/aispsensormodesettings.json'
assert sha(source_config) == '79dc31095a5988dda9798e09020d3893acd033d9233ba4d926f871cd56690f69'
assert sha(target_config) == '70b220d113e474d08e6b0eac814448055aae0caff73891325efc7891964c4532'
configs = [config(source_config), config(target_config)]
rows = []
for lens, source_id, target_id, expected_source, expected_target in [
    ('ultra', 3, 3, [1, 4], [1, 4]),
    ('tele', 2, 5, [4, 15], [1, 8]),
]:
    row = dict(lens=lens, aispSensorMode=0)
    for role, settings, camera_id, expected in zip(
            ['source', 'target'], configs, [source_id, target_id], [expected_source, expected_target]):
        camera = settings[camera_id]
        modes = [r for r in camera['AispSensorModeInfoMap'] if r['aispSensorMode'] == 0]
        assert len(modes) == 1 and modes[0]['SensorModeList'] == expected
        row[role] = dict(physicalId=camera_id, bayerPattern=camera['BayerPattern'], **modes[0])
    rows.append(row)

# The exact source and target ABI stores arg3 w2 as tuning kind1, with no AISP enum conversion.
abi = []
for role, path, va, build_id, heads in [
    ('source', SOURCE / 'lib64/hw/com.qti.chi.override.so', 0x687c40,
     '71df0c9683e6e9adf626aac5bda624ab',
     {0x3c: 'f303022a', 0x7c: 'f36700b9', 0x318: '20008052',
      0x32c: 'fa6740b9', 0x34c: 'a0831bb8', 0x354: 'bac31b78'}),
    ('target', PI / 'target-com.qti.chi.override.so', 0x67b0a0,
     '7c18427160e73679b4e968f41b443036',
     {0x38: 'f303022a', 0x7c: 'f36700b9', 0x314: '20008052',
      0x328: 'f86740b9', 0x348: 'a0831bb8', 0x350: 'b8c31b78'}),
]:
    _, bid, symbols, relocs, read = elf(path)
    assert bid == build_id and dict(symbols)[FILL] == va
    assert read(va, 4).hex() == '3f2303d5'
    for delta, head in heads.items():
        assert read(va + delta, 4).hex() == head, (role, hex(va + delta))
    if role == 'target':
        # ExecuteCaptureRequest uses its current mode or SensorModeIndex vendor tag6.
        for address, head in {0x6beb88: '822240b9', 0x6beb90: 'c0008052',
                              0x6bebe8: '020040b9', 0x6bec30: '32f20194'}.items():
            assert read(address, 4).hex() == head
        assert relocs[0x75e768]['symbol'] == FILL
    # Later customization can replace that natural sensor index. Check both producers.
    adjust, branch, load, store, section, tag = {
        'source': (0x688460, 0x688884, '03004039', '63220079', 0x10bf3f, 0xcb0e4),
        'target': (0x67b8f0, 0x67bd14, '00004039', '60220079', 0x109d44, 0xc9b61),
    }[role]
    assert dict(symbols)[ADJUST] == adjust and read(adjust, 4).hex() == '3f2303d5'
    assert read(branch, 4).hex() == '75000836'  # tuning.control bit1
    assert read(branch + 4, 4).hex() == load and read(branch + 8, 4).hex() == store
    assert read(section, 64).split(b'\0')[0] == b'com.xiaomi.customization'
    assert read(tag, 64).split(b'\0')[0] == b'tuning.sensor'
    abi.append(dict(role=role, file=str(path), sha256=sha(path), buildId=bid,
                    entry=hex(va), arg3UInt32StoredAsKind1LowU16=True,
                    subsequentSensorOverride=dict(entry=hex(adjust), write=hex(branch + 8),
                        vendorSection='com.xiaomi.customization', tag='tuning.sensor',
                        controlBit=1, valueType='uint8', destination='kind1 low-U16')))

audit_path = PI / 'v68-original-lens-tone-audit.json'
audit = json.loads(audit_path.read_text())
assert audit['passed'] and audit['nativeErrors'] == []
tele = next(row for row in audit['lenses'] if row['lens'] == 'tele')
assert tele['queryKind1Always1'] and tele['teleKind1OneHasNoLegendBranch']
assert all(q['moduleIdFromHeader68'] == 8 for q in tele['cvQueries'])
leaf = next(row for row in tele['cvOriginalModules']
            if row['modesPath'] == [[0, 0], [1, 4], [2, 0], [3, 8], [4, 7]])
assert leaf['moduleId'] == 2130 and leaf['leafCount'] == 32
assert leaf['allChromaCoefficientSlots3Through11Zero'] is False

report = dict(
    passed=True, offlineOnly=True, phoneAccess=False, nativeExecuted=False,
    configs=[dict(file=str(path), sha256=sha(path)) for path in [source_config, target_config]],
    binningModeIndexes=rows, producerAbi=abi,
    priorNativeAudit=dict(file=str(audit_path), sha256=sha(audit_path),
                         sourceTeleMode1ReturnedOrdinaryModule8=True),
    sourceTeleMode4PreviewSerializedCv=dict(moduleId=leaf['moduleId'],
                                           modesPath=leaf['modesPath'], leafCount=leaf['leafCount'],
                                           allRawChromaZero=False),
    nextIndependentQuery=dict(name='cv122_ipe_v2', sourceSensorMode={'ultra': [1, 4], 'tele': [1, 4, 15]},
                              profiles=[7, 8], usecase=0, stages=[0, 7],
                              routingChanged=False, metadataWritten=False),
    limits=['AISP mode0 establishes binning class; source/target sensors and widths differ.',
            'Configuration does not prove the physical identity of any live target tree.',
            'Natural readout index can be overridden by tuning.control/tuning.sensor; final source Legend metadata is not observed here.',
            'Source tele mode4 is prepared for independent native querying; it has not been queried here.',
            'No per-lens redirect, hardware calibration transplant or visual acceptance is claimed.'])
out = PI / 'lens_contract-sensor-modes-check.json'
out.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(dict(passed=True, output=str(out), sha256=sha(out),
                      nextIndependentQuery=report['nextIndependentQuery'])))
