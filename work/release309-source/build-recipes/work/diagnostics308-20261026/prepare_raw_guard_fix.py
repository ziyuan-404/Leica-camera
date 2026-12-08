#!/usr/bin/env python3
"""Fix only the missed spaced BuildID in a frozen308-derived Myron profile."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
PREVIOUS = ROOT / 'work/myron4050-20261026'
BASE = PREVIOUS / 'candidate308/module/profiles/myron-os4050'
OUT = TASK / 'fixed-profile/myron-os4050'
OLD_CORE = ROOT / 'work/release231-20261018/myron/odm/lib64/hw/camera.qcom.core.so'
NEW_CORE = PREVIOUS / 'stock/odm/lib64/hw/camera.qcom.core.so'
PINS = {
    'old': ('85ffbc63c91b33121818f4fa9295ec02d503242f3608808248700257efd8398d',
            'ab980e142c68389da6ae0d9907870f96'),
    'new': ('036b42b5a9155fed51f841f9ce8c3e291063d3ca39081f7419786ee00ff81cec',
            'c2375cdf57bb93826dda597c6c1238b0'),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_id(path, label):
    blob = path.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == PINS[label][0]
    assert blob[:6] == b'\x7fELF\x02\x01'
    header = struct.unpack_from('<16sHHIQQQIHHHHHH', blob)
    assert header[9] == 56
    ids = []
    for i in range(header[10]):
        ph = struct.unpack_from('<IIQQQQQQ', blob, header[5] + i * 56)
        if ph[0] != 4:
            continue
        pos, stop = ph[2], ph[2] + ph[5]
        assert stop <= len(blob)
        while pos + 12 <= stop:
            namesz, descsz, kind = struct.unpack_from('<III', blob, pos)
            name_start = pos + 12
            desc = name_start + ((namesz + 3) & ~3)
            following = desc + ((descsz + 3) & ~3)
            assert following <= stop
            if kind == 3 and blob[name_start:name_start + namesz] == b'GNU\0':
                ids.append(blob[desc:desc + descsz].hex())
            pos = following
    assert ids == [PINS[label][1]], ids
    return ids[0]


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    package = json.loads((PREVIOUS / '308-package-receipt.json').read_text())
    assembly_path = PREVIOUS / 'assembly-receipt-308.json'
    assert sha(assembly_path) == package['assemblyReceiptSHA256']
    assembly = json.loads(assembly_path.read_text())
    prefix = 'profiles/myron-os4050/'
    before = {r['path'][len(prefix):]: r['sha256'] for r in assembly['files']
              if r['path'].startswith(prefix)}
    actual = {str(p.relative_to(BASE)): sha(p) for p in BASE.rglob('*') if p.is_file()}
    assert actual == before and len(before) == 18
    old_id, new_id = build_id(OLD_CORE, 'old'), build_id(NEW_CORE, 'new')
    source = (BASE / 'scripts/raw-cfa.js').read_text()
    match = re.search(r'^const coreIds=(\{.*?\});$', source, re.M)
    identities = json.loads(match[1])
    assert identities == {'myron': ' '.join(old_id[i:i + 2] for i in range(0, len(old_id), 2))}
    new_identities = {'myron': ' '.join(new_id[i:i + 2] for i in range(0, len(new_id), 2))}
    fixed = source[:match.start(1)] + json.dumps(new_identities) + source[match.end(1):]
    old_scope = "const scope=actualDevice+' OS4040 main/ultra/tele M9 trial';"
    new_scope = old_scope.replace('OS4040', 'OS4050')
    assert fixed.count(old_scope) == 1
    fixed = fixed.replace(old_scope, new_scope)
    assert fixed.replace(json.dumps(new_identities), match[1], 1).replace(new_scope, old_scope, 1) == source
    shutil.copytree(BASE, OUT)
    (OUT / 'scripts/raw-cfa.js').write_text(fixed)
    coverage = json.loads((OUT / 'cfa-coverage.json').read_text())
    assert coverage['coreSHA256'] == PINS['new'][0]
    assert coverage['scriptSHA256'] == before['scripts/raw-cfa.js']
    coverage['scriptSHA256'] = sha(OUT / 'scripts/raw-cfa.js')
    (OUT / 'cfa-coverage.json').write_text(json.dumps(coverage, indent=2) + '\n')
    assert not coverage['runtimeVerified'] and not coverage['imageVerified']
    assert coverage['savedOutputContracts'] == []
    subprocess.run(['node', '--check', str(OUT / 'scripts/raw-cfa.js')], check=True)
    subprocess.run(['node', str(TASK / 'test_raw_core_guard.js'),
                    str(BASE / 'scripts/raw-cfa.js'), str(OUT / 'scripts/raw-cfa.js'),
                    str(OLD_CORE), str(NEW_CORE), str(TASK / 'guard-regression.json')], check=True)
    after = {str(p.relative_to(OUT)): sha(p) for p in OUT.rglob('*') if p.is_file()}
    changed = sorted(n for n in before if before[n] != after[n])
    assert changed == ['cfa-coverage.json', 'scripts/raw-cfa.js'] and before.keys() == after.keys()
    assert {str(p.relative_to(BASE)): sha(p) for p in BASE.rglob('*') if p.is_file()} == before
    import difflib
    (TASK / 'raw-cfa-guard-fix.diff').write_text(''.join(difflib.unified_diff(
        source.splitlines(keepends=True), fixed.splitlines(keepends=True),
        fromfile='308/myron-os4050/raw-cfa.js', tofile='fixed/myron-os4050/raw-cfa.js')))
    receipt = {'status': 'PASS_OFFLINE_GUARD_REGRESSION_ONLY', 'baseProfile': str(BASE),
               'fixedProfile': str(OUT), 'oldCoreSHA256': PINS['old'][0], 'newCoreSHA256': PINS['new'][0],
               'oldCoreBuildID': old_id, 'newCoreBuildID': new_id,
               'changedFiles': changed, 'original308Unmodified': True,
               'rawImplementationAndTablesByteIdentical': True,
               'sdkGuardsUnchanged': True, 'devicePathScanBoundsAndUniqueHitGuardUnchanged': True,
               'files': [{'path': n, 'sha256': after[n]} for n in sorted(after)],
               'testReceiptSHA256': sha(TASK / 'guard-regression.json'),
               'phoneAccessed': False, 'runtimeVerified': False, 'imageVerified': False,
               'newBuildNumberAllocated': False, 'zipBuilt': False}
    (TASK / 'fix-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(receipt['status'], changed)


if __name__ == '__main__':
    main()
