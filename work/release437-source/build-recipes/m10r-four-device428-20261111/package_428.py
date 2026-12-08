#!/usr/bin/env python3
"""Seal the 428 guarded M10R candidate on the verified 427 package."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

from build_candidate428 import PREVIOUS, APP_CHANGES, TASK, VERSION, VERSION_NAME

sys.dont_write_bytecode = True
sys.path.insert(0, str(TASK.parent / 'series-abi425-20261111'))
from package_425 import assembly, finalizer
import verify_legacy_stock425 as legacy_stock
import verify_stock425 as stock

BASE = PREVIOUS / 'candidate-427/module'
MODULE = TASK / 'candidate-428/module'
OLD_APK = 'Leica-camera-0.427-build427.apk'
NEW_APK = 'Leica-camera-0.428-build428.apk'
DEST = TASK.parents[1] / 'zip/Leica-camera-0.428-build428-FourDevice-M10R-Test-KernelSU.zip'
PROFILES = {f'{device}-os{firmware}' for device in ('pudding', 'popsicle', 'myron')
            for firmware in ('4050', '4060')}


def verified_profiles():
    capture = json.loads((TASK / 'capture/receipt.json').read_text())
    assert capture['status'] == 'PASS_HOST_CAPTURE_PORT'
    assert capture['payloadSHA256'] == assembly.sha(BASE / 'payload.tar')
    awb_receipts = [json.loads(path.read_text()) for path in sorted(TASK.glob('awb-*-receipt.json'))]
    assert awb_receipts and all(receipt['status'] in ('PASS_HOST_ONLY', 'PASS_HOST_AWB_PORT')
                                for receipt in awb_receipts)
    capture_rows = {row['profile']: row for row in capture['rows']}
    awb_rows = {row['profile']: row for receipt in awb_receipts for row in receipt['rows']}
    assert set(capture_rows) == set(awb_rows) == PROFILES
    changed = []
    for profile in sorted(PROFILES):
        core = (BASE / 'profiles' / profile / 'core.sha256').read_text().strip()
        native = capture_rows[profile]
        awb = awb_rows[profile]
        assert native['coreSHA256'] == awb['coreSHA256'] == core
        for group, name, before, after in (
                ('capture', 'native.js', native['baseNativeSHA256'], native['candidateNativeSHA256']),
                ('awb', 'awb-live.js', awb['baselineSHA256'], awb['outputSHA256'])):
            relative = f'profiles/{profile}/scripts/{name}'
            candidate = TASK / group / profile / 'scripts' / name
            assert assembly.sha(BASE / relative) == before and assembly.sha(candidate) == after
            finalizer.run(['node', '--check', candidate])
            changed.append((relative, candidate, after))
    return changed


def main():
    staged_zip = TASK / DEST.name
    receipt = TASK / 'package-receipt-428.json'
    for path in (MODULE, staged_zip, DEST, receipt):
        if path.exists():
            raise FileExistsError(path)
    previous = json.loads((PREVIOUS / 'package-receipt-427.json').read_text())
    apk = json.loads((TASK / 'apk-candidate-receipt-428.json').read_text())
    assert (previous['status'], previous['version']) == ('PASS_TEST_ZIP', 427)
    assert (apk['status'], apk['versionCode'], apk['versionName']) == ('PASS_HOST_APK_CANDIDATE', VERSION, VERSION_NAME)
    assert apk['baseline427ApkSHA256'] == previous['apkSHA256']
    assert set(apk['sourceChangesFrom427']) == APP_CHANGES
    assert assembly.sha(Path(apk['apk'])) == apk['apkSHA256']
    assert assembly.sha(Path(previous['zip'])) == previous['sha256']
    old_rows = assembly.module_rows(BASE)
    assert assembly.tree_hash(old_rows) == previous['moduleTreeSHA256']
    candidates = verified_profiles()
    finalizer.run([sys.executable, TASK / 'check_admission428.py'])

    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK).unlink()
    os.link(apk['apk'], MODULE / NEW_APK)
    history = json.loads((BASE / 'source-scripts.json').read_text())
    for relative, candidate, _ in candidates:
        assembly.atomic_copy(candidate, MODULE / relative)
    assembly.atomic_copy(TASK / 'session.sh', MODULE / 'session.sh')
    history.append({'name': 'four-device-m10r-428', 'versionCode': VERSION,
                    'baseCandidateTreeSHA256': previous['moduleTreeSHA256'],
                    'appSourceTreeSHA256': apk['sourceTreeSHA256'], 'appChanges': sorted(APP_CHANGES),
                    'profileScripts': {relative: digest for relative, _, digest in candidates},
                    'targetDeviceVerified': False})
    assembly.atomic_text(MODULE / 'source-scripts.json', json.dumps(history, ensure_ascii=False, indent=2) + '\n')
    for name in ('customize.sh', 'service.sh', 'README.md'):
        source = ((TASK if name == 'service.sh' else BASE) / name).read_text()
        updated = source.replace('0.427', VERSION_NAME).replace('build427', f'build{VERSION}')
        if name == 'README.md':
            updated += ('\n四机 4.0.5.0 和 4.0.6.0 M10R 测试。新增三机型在当前相机进程的拍摄与白平衡桥均就绪后启用。\n')
        assembly.atomic_text(MODULE / name, updated)
    props = finalizer.parse_props(MODULE / 'module.prop')
    props.update(version=VERSION_NAME, versionCode=str(VERSION),
                 description='四机 16 套 Camera ABI 配置，四机 4.0.5.0 / 4.0.6.0 M10R 测试。')
    assembly.atomic_text(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    assembly.verify_runtime_signature(MODULE)
    assembly.verify_controls(MODULE)
    for name in ('install.sha256', 'runtime.sha256', 'payload.sha256'):
        assembly.verify_index(MODULE, name)
    for name in ('customize.sh', 'service.sh', 'session.sh'):
        finalizer.run(['/bin/sh', '-n', MODULE / name])
    finalizer.run([finalizer.JAVA, '-cp', TASK / 'build-output-428/428/classes', 'com.kobbin.leicaflavor.P', '--check', MODULE])

    rows = assembly.module_rows(MODULE)
    before = {row['path']: row['sha256'] for row in old_rows}
    after = {row['path']: row['sha256'] for row in rows}
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == {relative for relative, _, _ in candidates} | {
        'source-scripts.json', OLD_APK, NEW_APK, 'customize.sh', 'service.sh', 'session.sh',
        'README.md', 'module.prop', 'controls.zip', 'install.sha256', 'runtime.sha256', '.guard-proof'}, changed
    stock.TASK = legacy_stock.TASK = TASK
    stock.verify(MODULE)
    legacy_stock.verify(MODULE)
    for name in ('stock-matrix', 'legacy-stock'):
        (TASK / f'{name}-425.json').rename(TASK / f'{name}-428.json')

    shutil.copyfile(previous['zip'], staged_zip)
    subprocess.run(['/usr/bin/zip', '-qd', staged_zip, *sorted(changed & before.keys())], check=True)
    subprocess.run(['/usr/bin/zip', '-qX', staged_zip, *sorted(changed & after.keys())], cwd=MODULE, check=True)
    with zipfile.ZipFile(staged_zip) as archive:
        assert len(archive.infolist()) == len(rows) and set(archive.namelist()) == set(after)
        for row in rows:
            name = row['path']
            member = archive.getinfo(name)
            assert member.file_size == row['size']
            assert stat.S_IMODE(member.external_attr >> 16) == stat.S_IMODE((MODULE / name).stat().st_mode)
            digest = hashlib.sha256()
            with archive.open(member) as content:
                for block in iter(lambda: content.read(4 * 1024 * 1024), b''):
                    digest.update(block)
            assert digest.hexdigest() == row['sha256'], name
    os.link(staged_zip, DEST)
    staged_zip.unlink()
    result = {'status': 'PASS_TEST_ZIP', 'version': VERSION, 'zip': str(DEST), 'sha256': assembly.sha(DEST),
              'bytes': DEST.stat().st_size, 'entries': len(rows), 'apkSHA256': apk['apkSHA256'],
              'moduleTreeSHA256': assembly.tree_hash(rows), 'changed': sorted(changed),
              'stockViewsVerified': 16, 'newM10RProfiles': sorted(PROFILES), 'targetDeviceVerified': False}
    with receipt.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
