#!/usr/bin/env python3
"""Build the 437 ZIP from the sealed 436 module and the reviewed patches."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
from build_candidate437 import APP_CHANGES, PREVIOUS, ROOT, TASK, VERSION, VERSION_NAME

sys.path.insert(0, str(TASK.parent / 'series-abi425-20261111'))
from package_425 import assembly, finalizer
import verify_legacy_stock425 as legacy_stock
import verify_stock425 as stock

BASE = PREVIOUS / 'candidate-436/module'
MODULE = TASK / 'candidate-437/module'
PATCHES = TASK / 'patches'
OLD_APK = 'Leica-camera-0.436-build436.apk'
NEW_APK = 'Leica-camera-0.437-build437.apk'
DEST = ROOT / 'zip/Leica-camera-0.437-build437-Color-Video-Diagnostics-Test-KernelSU.zip'
VERSIONED_FILES = {'customize.sh', 'service.sh', 'README.md'}
GENERATED_FILES = {'source-scripts.json', OLD_APK, NEW_APK, 'module.prop', 'controls.zip',
                   'install.sha256', 'runtime.sha256', 'payload.sha256', '.guard-proof'}
def read_patches(baseline):
    patches = {row['path']: row['sha256'] for row in assembly.module_rows(PATCHES)}
    if not patches and not APP_CHANGES:
        raise ValueError('No reviewed App or module changes')
    for relative, digest in patches.items():
        if relative not in baseline or relative in GENERATED_FILES:
            raise ValueError(f'Patch does not correspond to a baseline input: {relative}')
        if digest == baseline[relative]:
            raise ValueError(f'Patch has no changes: {relative}')
    return patches


def verify_adapter_dex(apk):
    retired = ('leica_moment_grant', 'leica_moment_trial_v1', 'MOMENT_TRIAL', 'MOMENT_GRANT_REQUIRED',
               '激活码', '免费增强任务', '免费额度记录不可用')
    retained = ('COLOR_ENHANCE_QUEUE', 'LeicaGalleryEntry', 'LCIDX1', 'SHA256withECDSA',
                'GALLERY_ENHANCEMENT_HOOKS_READY', 'GALLERY_ENHANCEMENT_BLOCKED module integrity')
    with zipfile.ZipFile(apk) as candidate:
        current = candidate.read('classes.dex')
    for marker in retired:
        assert marker.encode() not in current, marker
    for marker in retained:
        assert marker.encode() in current, marker
    return {'retiredActivationMarkers': list(retired), 'retainedIntegrityAndDiagnosticMarkers': list(retained)}


def verify_zip(path, rows):
    with zipfile.ZipFile(path) as archive:
        assert len(archive.infolist()) == len(rows)
        assert set(archive.namelist()) == {row['path'] for row in rows}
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


def main():
    staged_zip = TASK / DEST.name
    receipt = TASK / 'package-receipt-437.json'
    for path in (MODULE, staged_zip, DEST, receipt):
        if path.exists():
            raise FileExistsError(path)
    previous = json.loads((PREVIOUS / 'package-receipt-436.json').read_text())
    apk = json.loads((TASK / 'apk-candidate-receipt-437.json').read_text())
    assert (previous['status'], previous['version']) == ('PASS_TEST_ZIP', 436)
    assert (apk['status'], apk['versionCode'], apk['versionName']) == ('PASS_HOST_APK_CANDIDATE', VERSION, VERSION_NAME)
    assert apk['baseline436ApkSHA256'] == previous['apkSHA256']
    assert set(apk['sourceChangesFrom436']) == APP_CHANGES
    assert assembly.sha(Path(apk['apk'])) == apk['apkSHA256']
    dex = verify_adapter_dex(apk['apk'])
    assert assembly.sha(Path(previous['zip'])) == previous['sha256']
    old_rows = assembly.module_rows(BASE)
    assert assembly.tree_hash(old_rows) == previous['moduleTreeSHA256']
    before = {row['path']: row['sha256'] for row in old_rows}
    patches = read_patches(before)
    assert patches.keys() == {'README.md', 'platform.sh', 'diagnostics.sh', 'profiles/pudding-os4060/payload-extra.tar', 'profiles/pudding-os4060/profile.json'}, patches.keys()
    pinned = {
        'platform.sh': 'bd18052f7afdaf0f9f5da6f9477336184d314fac5983b9129941a7b011dbc14b',
        'diagnostics.sh': '16b695333425d984de69dfade08dd801f18b6ecf7b904cba248471dd32cfb007',
        'profiles/pudding-os4060/payload-extra.tar': '43508bcf85155740507b14e4f1d7a4702e8be2c7f8fd7ec5aa558b4feb0081e5',
        'profiles/pudding-os4060/profile.json': 'a707e43d131b5b739e5bca4ae42695d165911d2f9abcde37729a1e16c09d71ca',
    }
    assert all(patches[name] == digest for name, digest in pinned.items())

    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK).unlink()
    assembly.atomic_copy(Path(apk['apk']), MODULE / NEW_APK)
    for relative, digest in patches.items():
        assembly.atomic_copy(PATCHES / relative, MODULE / relative)
        assert assembly.sha(MODULE / relative) == digest, relative
    for name in sorted(VERSIONED_FILES):
        path = MODULE / name
        text = path.read_text().replace('0.436', VERSION_NAME).replace('build436', f'build{VERSION}')
        assembly.atomic_text(path, text)

    history = json.loads((BASE / 'source-scripts.json').read_text())
    history.append({'name': 'color-video-diagnostics-437', 'versionCode': VERSION,
                    'baseCandidateTreeSHA256': previous['moduleTreeSHA256'],
                    'appSourceTreeSHA256': apk['sourceTreeSHA256'], 'appChanges': sorted(APP_CHANGES),
                    'patches': {relative: assembly.sha(MODULE / relative) for relative in patches},
                    'pudding4060TeleAwbExperiment': {
                        'label': 'module22/mode4/feature7',
                        'donor': 'original main preference e72b6d1f083b4a2ec71c0e8847a97f7c6c12e2bbdbf0fa602fe31247d6f86ff0',
                        'status': 'offline candidate; selector and imaging not proven',
                    },
                    'targetDeviceVerified': False})
    assembly.atomic_text(MODULE / 'source-scripts.json', json.dumps(history, ensure_ascii=False, indent=2) + '\n')
    props = finalizer.parse_props(MODULE / 'module.prop')
    props.update(version=VERSION_NAME, versionCode=str(VERSION),
                 description='四机 16 套 Camera ABI 配置，长焦颜色和安装诊断测试。')
    assembly.atomic_text(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    assembly.verify_runtime_signature(MODULE)
    assembly.verify_controls(MODULE)
    for index in ('install.sha256', 'runtime.sha256', 'payload.sha256'):
        assembly.verify_index(MODULE, index)
    # The installer consumes only the matched profile tar and checks the signed runtime index.
    profile_tar = 'profiles/pudding-os4060/payload-extra.tar'
    assert assembly.verify_index(MODULE, 'runtime.sha256')[profile_tar] == pinned[profile_tar]
    installer = (MODULE / 'customize.sh').read_text()
    assert 'sha256sum -c runtime.sha256' in installer
    assert 'for payload in payload.tar "$PROFILE_DIR/payload-extra.tar"; do' in installer
    assert 'tar -xpf "$payload" -C /' in installer
    for name in sorted(VERSIONED_FILES | patches.keys()):
        if name.endswith('.js'):
            finalizer.run(['node', '--check', MODULE / name])
        elif name.endswith('.sh'):
            finalizer.run(['/bin/sh', '-n', MODULE / name])
    classes = TASK / f'build-output-{VERSION}/{VERSION}/classes'
    finalizer.run([finalizer.JAVA, '-cp', classes, 'com.kobbin.leicaflavor.P', '--check', MODULE])

    rows = assembly.module_rows(MODULE)
    after = {row['path']: row['sha256'] for row in rows}
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == VERSIONED_FILES | patches.keys() | (GENERATED_FILES - {'payload.sha256'}), changed
    # Every other profile keeps its exact bytes, length and file mode.
    affected_profile = {'profiles/pudding-os4060/payload-extra.tar', 'profiles/pudding-os4060/profile.json'}
    old_profiles = {row['path']: row for row in old_rows if row['path'].startswith('profiles/') and row['path'] not in affected_profile}
    new_profiles = {row['path']: row for row in rows if row['path'].startswith('profiles/') and row['path'] not in affected_profile}
    assert old_profiles == new_profiles
    for relative in old_profiles:
        assert stat.S_IMODE((BASE / relative).stat().st_mode) == stat.S_IMODE((MODULE / relative).stat().st_mode), relative
    stock.TASK = legacy_stock.TASK = TASK
    stock.verify(MODULE)
    legacy_stock.verify(MODULE)
    for name in ('stock-matrix', 'legacy-stock'):
        (TASK / f'{name}-425.json').rename(TASK / f'{name}-437.json')

    shutil.copyfile(previous['zip'], staged_zip)
    subprocess.run(['/usr/bin/zip', '-qd', staged_zip, *sorted(changed & before.keys())], check=True)
    subprocess.run(['/usr/bin/zip', '-qX', staged_zip, *sorted(changed & after.keys())], cwd=MODULE, check=True)
    verify_zip(staged_zip, rows)
    result = {'status': 'PASS_TEST_ZIP', 'version': VERSION, 'zip': str(DEST), 'sha256': assembly.sha(staged_zip),
              'bytes': staged_zip.stat().st_size, 'entries': len(rows), 'apkSHA256': apk['apkSHA256'],
              'moduleTreeSHA256': assembly.tree_hash(rows), 'changed': sorted(changed),
              'stockViewsVerified': 16, 'adapterDexVerification': dex,
              'targetDeviceVerified': False}
    os.link(staged_zip, DEST)
    with receipt.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    staged_zip.unlink()
    print(json.dumps(result))


if __name__ == '__main__':
    main()
