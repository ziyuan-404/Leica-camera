#!/usr/bin/env python3
"""Audit recorded v73 native CV IDs against immutable source module/path tables."""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PI = ROOT / 'evidence/leica-moment-nezha28/phone-integration'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


script = ROOT / 'src/leica-moment-nezha28/probe_lens_contract_source_modes_v73.js'
session_path = PI / 'source-modes-v73/session.json'
session = json.loads(session_path.read_text())
assert sha(script) == session['script_sha256'] == 'c9a26d2bfc3d59a50443ddfee8055b3931c9dc3c7df48736a868cf0b9180e835'
assert sha(PI / 'source-modes-v73/probe.js') == sha(script)
assert session['provider_restarted_for_cleanup'] and session['cleanup_errors'] == []
assert session['policy_before'] == session['policy_after'] and session['enforcing'] == 'Enforcing'
assert session['provider_pid'] == 29281 and session['provider_after'] == '30030'
result = session['result']
assert result['queries'] == len(result['results']) == 20 and result['errors'] == []
assert all(result[key] is False for key in ['pipelineChanged', 'sensorTreeChanged', 'metadataWritten', 'stopNativeReads', 'stopNativeCalls'])
assert result['requiresProviderRestartBeforeScriptUnload'] and result['release'] == 'owned-provider-restart'
device_path = PI / 'v73-source-device-verification.json'
device = json.loads(device_path.read_text())
prior = json.loads((PI / 'v68-original-lens-tone-audit.json').read_text())


def serialized(lens):
    previous = next(row for row in prior['lenses'] if row['lens'] == lens)
    path = Path(previous['file'])
    assert sha(path) == previous['sha256'] == device[lens]
    data = path.read_bytes()
    sections = {kind: (start, size) for kind, start, size in
                (struct.unpack_from('<3I', data, pos) for pos in range(0xa8, 0xd8, 12))}
    symbols, size = sections[0]
    modes, mode_size = sections[2]
    assert size % 32 == 0 and (mode_size - 32) % 528 == 0
    records = [struct.unpack_from('<IHH4I', data, modes + 32 + i * 24)
               for i in range((mode_size - 32) // 24)]
    paths = {}

    def mode_path(index, seen=()):
        if index in paths:
            return paths[index]
        assert index % 22 == 0 and index not in seen and len(seen) < 16
        row = records[index]
        assert row[0] == index
        parent = [] if index == 0 else mode_path(row[4], seen + (index,))
        paths[index] = parent + [[row[1], row[2]]]
        return paths[index]

    modules = []
    for i in range(size // 32):
        name, version, kind, parameter, offset, length, canonical = struct.unpack_from('<Q6I', data, symbols + i * 32)
        if name == 0xe8f2705c30757ff4:
            assert version == 0x20001 and kind == 2 and parameter % 22 == 4
            modules.append(dict(symbolIndex=i, moduleId=canonical, modesPath=mode_path(parameter - 4)))
    return previous, modules


rows = []
for lens in ['ultra', 'tele']:
    previous, modules = serialized(lens)
    queries = [row for row in result['results'] if row['lens'] == lens]
    assert len(queries) == (8 if lens == 'ultra' else 12)
    for row in queries:
        assert row['module'] != '0x0' and row['module'] == row['secondModule']
        assert row['crossLibraryMatch'] and row['expectedVtableMatches'] and row['name'] == 'cv122_ipe_v2'
        assert row['moduleId'] == struct.unpack_from('<I', bytes.fromhex(row['header68']))[0]
        requested = dict(row['modes'])
        assert requested[1] == row['sensorMode'] and requested[3] == row['profile'] and requested[2] == 0
        expected = (1345 if row['profile'] == 7 else 519 if requested[4] == 7 else 510) if lens == 'ultra' else (
            8 if row['sensorMode'] == 1 else 2402 if row['profile'] == 7 else 2130 if requested[4] == 7 else 1199)
        assert row['moduleId'] == expected
        aliases = [module for module in modules if module['moduleId'] == row['moduleId']]
        assert aliases
        raw = [module for module in previous['cvOriginalModules'] if module['moduleId'] == row['moduleId']]
        rows.append(dict(lens=lens, sensorMode=row['sensorMode'], profile=row['profile'], stage=requested[4],
                         moduleId=row['moduleId'], serializedAliases=aliases,
                         priorRawLeafFacts=[dict(modesPath=m['modesPath'], leafCount=m['leafCount'],
                            allChromaSlotsZero=m['allChromaCoefficientSlots3Through11Zero']) for m in raw]))

inventory = {row['lens']: row for row in result['inventories']}
assert not any('1:15' in row['path'] for row in inventory['tele']['legend'])
assert all(row['moduleNames'] == [] for row in inventory['ultra']['legend'] if '1:4' in row['path'])
for profile in [7, 8]:
    for stage in [0, 7]:
        matches = [row['moduleId'] for row in rows if row['lens'] == 'tele' and row['sensorMode'] in [4, 15]
                   and row['profile'] == profile and row['stage'] == stage]
        assert len(matches) == 2 and matches[0] == matches[1]

report = dict(passed=True, offlineAudit=True, nativeExecutionPerformedByRoot=True,
              session=dict(file=str(session_path), sha256=sha(session_path), provider=29281, providerAfter=30030),
              deviceSourceVerification=dict(file=str(device_path), sha256=sha(device_path)),
              scriptSha256=sha(script), nativePairs=20, allCrossLibraryAndTypeMatches=True, rows=rows,
              tele15NativeSelectionEquals4DespiteNoLegendInventoryRoot=True,
              ultra4NativeSelectionEquals1DespiteEmptyLegendModuleMaps=True,
              routingChanged=False, sensorTreeChanged=False, metadataWritten=False,
              limits=['Observed native IDs are authoritative; empty inventory roots do not prove ordinary fallback.',
                      'Serialized aliases locate stored modules but do not reconstruct every native branch/alias rule.',
                      'No final source-camera customization metadata or target lens request association is observed.',
                      'No photo, preview appearance, route or user acceptance is tested by this independent query.'])
out = PI / 'lens_contract-source-modes-v73-audit.json'
out.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(dict(passed=True, output=str(out), sha256=sha(out), nativePairs=20,
    matrix=[{k: row[k] for k in ['lens', 'sensorMode', 'profile', 'stage', 'moduleId']} for row in rows])))
