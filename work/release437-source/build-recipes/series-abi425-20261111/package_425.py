#!/usr/bin/env python3
"""Seal the 425 module and reuse unchanged compressed members from the 424 ZIP."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile

sys.dont_write_bytecode = True
TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
BASE_TASK = TASK.parent / 'pudding4060-424-20261111'
SPEC = importlib.util.spec_from_file_location('assembly307', ROOT / 'work/history306-20261025/assemble_307.py')
assembly = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(assembly)
finalizer = assembly.finalizer
BASE = BASE_TASK / 'candidate-424/module'
MODULE = TASK / 'candidate-425/module'
OLD_APK = 'Leica-camera-0.424-build424.apk'
NEW_APK = 'Leica-camera-0.425-build425.apk'
DEST = ROOT / 'zip/Leica-camera-0.425-build425-FourDevice-ABI-Test-KernelSU.zip'
PROFILE_SOURCE = TASK.parent / 'series4060-20261103/candidate384/module/profiles'
RESTORED = {
    'popsicle-os4060': ('11f170d193de85c7c122dcd4ecf9bf2961e9c8974a79fccb77ce5c3162dc2aa7',
                        '7509c13f0da6171efbbc7fddaa04e065aff173e12d8432ae3da3df25e02b3641'),
    'myron-os4060': ('821f643b84d3a37e102de68905dc29ca2fe099bfaf73b2e9c1a7573f7117a497',
                     'a6d9184f0c3c0c5b8a1401d03fa4ce574c7e8bb6b3443dfc9b812793332e4f4f'),
}


def add_profile(name, core, payload_sha):
    source = PROFILE_SOURCE / name
    assert (source / 'core.sha256').read_text().strip() == core
    assert json.loads((source / 'profile.json').read_text())['offlineReadyForModule'] is True
    assert 'm10rBokehPolicy' not in (source / 'scripts/native.js').read_text()
    assert not any('bokeh' in path.name.lower() for path in source.rglob('*'))
    assert assembly.sha(source / 'payload-extra.tar') == payload_sha
    payload_roots = ('data/vendor/camera/leica-moment-nezha28', 'data/vendor/camera/lcasdmodels',
                     'data/vendor/lc', 'data/vendor/lcaec', 'data/vendor/lcpref', 'data/vendor/lcawb')
    with tarfile.open(source / 'payload-extra.tar') as archive:
        for member in archive:
            assert member.isfile() or member.isdir()
            assert any(member.name == root or member.name.startswith(root + '/') for root in payload_roots)
            assert '..' not in Path(member.name).parts
    for script in sorted((source / 'scripts').glob('*.js')):
        finalizer.run(['node', '--check', script])
    shutil.copytree(source, MODULE / 'profiles' / name, copy_function=os.link)
    return {f'profiles/{name}/' + p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}


def main():
    staging = TASK / DEST.name
    receipt = TASK / 'package-receipt-425.json'
    for path in (MODULE, staging, DEST, receipt):
        if path.exists():
            raise FileExistsError(f'Refusing to replace existing package material: {path}')
    apk = json.loads((TASK / 'apk-candidate-receipt-425.json').read_text())
    assert apk['status'] == 'PASS_HOST_APK_CANDIDATE'
    assert (apk['versionCode'], apk['versionName']) == (425, '0.425')
    assert assembly.sha(Path(apk['apk'])) == apk['apkSHA256']
    old_zip = json.loads((BASE_TASK / 'package-receipt-424.json').read_text())
    assert (old_zip['status'], old_zip['version']) == ('PASS_TEST_ZIP', 424)
    assert old_zip['apkSHA256'] == apk['baseline424ApkSHA256']
    old_rows = assembly.module_rows(BASE)
    assert assembly.tree_hash(old_rows) == old_zip['moduleTreeSHA256']
    assert assembly.sha(Path(old_zip['zip'])) == old_zip['sha256']

    shutil.copytree(BASE, MODULE, copy_function=os.link)
    profile_files = set()
    for name, (core, payload_sha) in RESTORED.items():
        profile_files.update(add_profile(name, core, payload_sha))
    (MODULE / OLD_APK).unlink()
    os.link(apk['apk'], MODULE / NEW_APK)
    profile_paths = [f'"$MODDIR/profiles/{name}"' for name in RESTORED]
    for name in ('customize.sh', 'service.sh', 'session.sh', 'README.md'):
        text = (BASE / name).read_text().replace('0.424', '0.425').replace('build424', 'build425')
        if name in ('service.sh', 'session.sh'):
            anchor = '"$MODDIR/profiles/pudding-os4060"'
            assert text.count(anchor + ')') == 1
            text = text.replace(anchor + ')', '|'.join([anchor, *profile_paths]) + ')')
        if name == 'session.sh':
            anchor = '[ "$PROFILE_DIR" = "$MODDIR/profiles/pudding-os4060" ]'
            assert text.count(anchor + '; then') == 1
            new_conditions = [f'[ "$PROFILE_DIR" = {path} ]' for path in profile_paths]
            text = text.replace(anchor + '; then', ' || '.join([anchor, *new_conditions]) + '; then')
        if name == 'README.md':
            text += '\n补回 17 Pro Max 和 K90 Pro Max OS4.0.6.0 的普通 M3/M9 配置。四机型共 16 套 ABI 配置。\n'
        assembly.atomic_text(MODULE / name, text)
    props = finalizer.parse_props(MODULE / 'module.prop')
    props.update(version='0.425', versionCode='425', description='四机 16 套 Camera ABI 配置，补回 17 Pro Max 与 K90 Pro Max 4.0.6.0。')
    assembly.atomic_text(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    assembly.verify_runtime_signature(MODULE)
    assembly.verify_controls(MODULE)
    for name in ('install.sha256', 'runtime.sha256', 'payload.sha256'):
        assembly.verify_index(MODULE, name)
    for name in ('customize.sh', 'service.sh', 'session.sh'):
        finalizer.run(['/bin/sh', '-n', MODULE / name])
    finalizer.run([finalizer.JAVA, '-cp', TASK / 'build-output-425/425/classes', 'com.kobbin.leicaflavor.P', '--check', MODULE])

    rows = assembly.module_rows(MODULE)
    before = {row['path']: row['sha256'] for row in old_rows}
    after = {row['path']: row['sha256'] for row in rows}
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == profile_files | {OLD_APK, NEW_APK, 'customize.sh', 'service.sh', 'session.sh',
                                       'README.md', 'module.prop', 'controls.zip', 'install.sha256',
                                       'runtime.sha256', '.guard-proof'}, changed
    subprocess.run([sys.executable, str(TASK / 'verify_stock425.py'), str(MODULE)], check=True)

    shutil.copyfile(old_zip['zip'], staging)
    subprocess.run(['/usr/bin/zip', '-qd', staging, *sorted(changed & before.keys())], check=True)
    subprocess.run(['/usr/bin/zip', '-qX', staging, *sorted(changed & after.keys())], cwd=MODULE, check=True)
    with zipfile.ZipFile(staging) as archive:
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
    os.link(staging, DEST)
    staging.unlink()
    result = {'status': 'PASS_TEST_ZIP', 'version': 425, 'zip': str(DEST), 'sha256': assembly.sha(DEST),
              'bytes': DEST.stat().st_size, 'entries': len(rows), 'apkSHA256': apk['apkSHA256'],
              'moduleTreeSHA256': assembly.tree_hash(rows), 'changed': sorted(changed),
              'profiles': 16, 'fullStockViewsVerified': 15, 'deviceVerified': False}
    with receipt.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
