#!/usr/bin/env python3
"""Seal the narrow 426 CFA fix on the verified four-device 425 package."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

from prepare_ultra_cfa import CONTRACT, FIRMWARE, TASK, prepare

sys.dont_write_bytecode = True
BASE_TASK = TASK.parent / 'series-abi425-20261111'
sys.path.insert(0, str(BASE_TASK))
from package_425 import assembly, finalizer
import verify_legacy_stock425 as legacy_stock
import verify_stock425 as stock

BASE = BASE_TASK / 'candidate-425/module'
MODULE = TASK / 'candidate-426/module'
OLD_APK = 'Leica-camera-0.425-build425.apk'
NEW_APK = 'Leica-camera-0.426-build426.apk'
DEST = TASK.parents[1] / 'zip/Leica-camera-0.426-build426-Pudding-Ultra-CFA-Test-KernelSU.zip'


def main():
    staged_zip = TASK / DEST.name
    receipt = TASK / 'package-receipt-426.json'
    for path in (MODULE, staged_zip, DEST, receipt):
        if path.exists():
            raise FileExistsError(path)
    previous = json.loads((BASE_TASK / 'package-receipt-425.json').read_text())
    apk = json.loads((TASK / 'apk-candidate-receipt-426.json').read_text())
    assert (previous['status'], previous['version']) == ('PASS_TEST_ZIP', 425)
    assert (apk['status'], apk['versionCode'], apk['versionName']) == ('PASS_HOST_APK_CANDIDATE', 426, '0.426')
    assert assembly.sha(Path(apk['apk'])) == apk['apkSHA256']
    assert assembly.sha(Path(previous['zip'])) == previous['sha256']
    old_rows = assembly.module_rows(BASE)
    assert assembly.tree_hash(old_rows) == previous['moduleTreeSHA256']
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK).unlink()
    os.link(apk['apk'], MODULE / NEW_APK)

    profile_files = set()
    for version in FIRMWARE:
        profile = f'pudding-os{version}'
        script, coverage = prepare(BASE, version)
        assert script == (TASK / profile / 'raw-cfa.js').read_text()
        assert coverage == (TASK / profile / 'cfa-coverage.json').read_text()
        script_path = f'profiles/{profile}/scripts/raw-cfa.js'
        coverage_path = f'profiles/{profile}/cfa-coverage.json'
        assembly.atomic_text(MODULE / script_path, script)
        assembly.atomic_text(MODULE / coverage_path, coverage)
        finalizer.run(['node', '--check', MODULE / script_path])
        profile_files.update({script_path, coverage_path})
    history = json.loads((BASE / 'source-scripts.json').read_text())
    history.append({'name': 'pudding-ultrawide-cfa-426', 'versionCode': 426,
                    'baseCandidateTreeSHA256': previous['moduleTreeSHA256'],
                    'coreSHA256': {f'pudding-os{version}': core for version, (core, _) in FIRMWARE.items()},
                    'savedOutputContract': CONTRACT,
                    'changedFiles': [{'path': name, 'size': (MODULE / name).stat().st_size,
                                      'sha256': assembly.sha(MODULE / name)} for name in sorted(profile_files)],
                    'targetDeviceVerified': False})
    assembly.atomic_text(MODULE / 'source-scripts.json', json.dumps(history, ensure_ascii=False, indent=2) + '\n')
    for name in ('customize.sh', 'service.sh', 'README.md'):
        source = (BASE / name).read_text()
        updated = source.replace('0.425', '0.426').replace('build425', 'build426')
        if name == 'README.md':
            updated += '\n小米 17 OS4.0.5.0 / OS4.0.6.0 的 M9 0.7× RAW 保存时将 BGGR 转为 GRBG。\n'
        assembly.atomic_text(MODULE / name, updated)
    props = finalizer.parse_props(MODULE / 'module.prop')
    props.update(version='0.426', versionCode='426', description='四机 16 套 Camera ABI 配置，小米 17 M9 超广角二次增强偏紫修复。')
    assembly.atomic_text(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    assembly.verify_runtime_signature(MODULE)
    assembly.verify_controls(MODULE)
    for name in ('install.sha256', 'runtime.sha256', 'payload.sha256'):
        assembly.verify_index(MODULE, name)
    for name in ('customize.sh', 'service.sh', 'session.sh'):
        finalizer.run(['/bin/sh', '-n', MODULE / name])
    finalizer.run([finalizer.JAVA, '-cp', TASK / 'build-output-426/426/classes', 'com.kobbin.leicaflavor.P', '--check', MODULE])

    rows = assembly.module_rows(MODULE)
    before = {row['path']: row['sha256'] for row in old_rows}
    after = {row['path']: row['sha256'] for row in rows}
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == profile_files | {'source-scripts.json', OLD_APK, NEW_APK, 'customize.sh',
                                      'service.sh', 'README.md', 'module.prop', 'controls.zip',
                                      'install.sha256', 'runtime.sha256', '.guard-proof'}, changed
    stock.TASK = legacy_stock.TASK = TASK
    stock.verify(MODULE)
    legacy_stock.verify(MODULE)
    for name in ('stock-matrix', 'legacy-stock'):
        (TASK / f'{name}-425.json').rename(TASK / f'{name}-426.json')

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
    result = {'status': 'PASS_TEST_ZIP', 'version': 426, 'zip': str(DEST), 'sha256': assembly.sha(DEST),
              'bytes': DEST.stat().st_size, 'entries': len(rows), 'apkSHA256': apk['apkSHA256'],
              'moduleTreeSHA256': assembly.tree_hash(rows), 'changed': sorted(changed),
              'stockViewsVerified': 16, 'targetDeviceVerified': False}
    with receipt.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
