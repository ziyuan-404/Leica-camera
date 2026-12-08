#!/usr/bin/env python3
"""Stage the reviewed profile in a sealed engineering module; never package/install."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
BASE = ROOT / 'work/history306-20261025/candidate307/module'
PROFILE = TASK / 'profiles/myron-os4050'
MODULE = TASK / 'integration/module'


def sha(p):
    digest = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def hashes(folder):
    return {str(p.relative_to(folder)): sha(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def main():
    if MODULE.exists():
        raise FileExistsError(MODULE)
    spec = importlib.util.spec_from_file_location(
        'finalizer', ROOT / 'work/ai-sdsr274-20261022/finalize_candidate_package.py')
    finalizer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(finalizer)
    before = hashes(BASE)
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    shutil.copytree(PROFILE, MODULE / 'profiles/myron-os4050', copy_function=os.link)
    for name, count in [('session.sh', 2), ('service.sh', 1)]:
        path = MODULE / name
        text = path.read_text()
        if name == 'session.sh':
            old = '"$MODDIR/profiles/myron-os4040"'
            assert text.count(old) == 2
            # One case list and one boolean route have different shell syntax.
            text = text.replace(old + '|', old + '|"$MODDIR/profiles/myron-os4050"|', 1)
            marker = '[ "$PROFILE_DIR" = "$MODDIR/profiles/myron-os4040" ]'
            assert text.count(marker) == 1
            text = text.replace(marker, marker + ' || [ "$PROFILE_DIR" = "$MODDIR/profiles/myron-os4050" ]', 1)
        else:
            old = '"$MODDIR/profiles/myron-os4040"|'
            assert text.count(old) == count
            text = text.replace(old, old + '"$MODDIR/profiles/myron-os4050"|', count)
        finalizer.atomic_write(path, text.encode())
    rows = json.loads((MODULE / 'source-scripts.json').read_text())
    rows.append({'name': 'myron-os4050-offline-adaptation',
                 'source': str(PROFILE.relative_to(ROOT)),
                 'sourceOtaSha256': json.loads((TASK / 'source-identity.json').read_text())['sha256'],
                 'profileReceiptSha256': sha(TASK / 'profile-preparation.json'),
                 'firmware': 'OS4.0.5.0.XPMCNXM', 'runtimeTested': False,
                 'note': 'Engineering integration only; reused307 APK, no new build number or release ZIP.'})
    finalizer.atomic_write(MODULE / 'source-scripts.json', (json.dumps(rows, indent=2, ensure_ascii=False) + '\n').encode())
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    for name in ('session.sh', 'service.sh'):
        subprocess.run(['sh', '-n', str(MODULE / name)], check=True)
    after = hashes(MODULE)
    changed = {name for name in before if before[name] != after[name]}
    expected = {'session.sh', 'service.sh', 'source-scripts.json', 'controls.zip', 'runtime.sha256', '.guard-proof'}
    assert changed == expected, changed
    assert hashes(BASE) == before, 'Frozen307 changed'
    assert {name: after['profiles/myron-os4050/' + name] for name in hashes(PROFILE)} == hashes(PROFILE)
    all_cores = [(p.parent.name, p.read_text().strip()) for p in (MODULE / 'profiles').glob('*/core.sha256')]
    assert len(all_cores) == 12 and len({x[1] for x in all_cores}) == 12
    for path in (MODULE / 'profiles').glob('*/profile.json'):
        if path.parent.name != 'myron-os4050':
            assert sha(path) == before[str(path.relative_to(MODULE))]
    receipt = {'status': 'SEALED_ENGINEERING_INTEGRATION', 'module': str(MODULE),
               'baseline': str(BASE), 'sharedFilesChanged': sorted(changed), 'profiles': all_cores,
               'newProfile': 'myron-os4050', 'baselineUnmodified': True,
               'newBuildCreated': False, 'releaseZipCreated': False, 'installTested': False,
               'apkVersion': 307, 'runtimeTested': False,
               'limitation': 'Engineering candidate only; a distributable next release must increment APK/module version and revalidate.'}
    (TASK / 'integration-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
