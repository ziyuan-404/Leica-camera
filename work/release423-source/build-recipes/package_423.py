#!/usr/bin/env python3
"""Seal the 423 module and reuse unchanged compressed members from the 422 ZIP."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
BASE_TASK = TASK.parent / 'm10r-measured-warm422-20261111'
SPEC = importlib.util.spec_from_file_location('assembly307', ROOT / 'work/history306-20261025/assemble_307.py')
assembly = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(assembly)
finalizer = assembly.finalizer
BASE = BASE_TASK / 'candidate-422/module'
MODULE = TASK / 'candidate-423/module'
OLD_APK = 'Leica-camera-0.422-build422.apk'
NEW_APK = 'Leica-camera-0.423-build423.apk'
DEST = ROOT / 'zip/Leica-camera-0.423-build423-M10R-Editor-Label-Test-KernelSU.zip'


def main():
    staging = TASK / DEST.name
    receipt = TASK / 'package-receipt-423.json'
    for path in (MODULE, staging, DEST, receipt):
        if path.exists():
            raise FileExistsError(f'Refusing to replace existing package material: {path}')
    apk = json.loads((TASK / 'apk-candidate-receipt-423.json').read_text())
    assert apk['status'] == 'PASS_HOST_APK_CANDIDATE'
    assert (apk['versionCode'], apk['versionName']) == (423, '0.423')
    assert assembly.sha(Path(apk['apk'])) == apk['apkSHA256']
    old_zip = json.loads((BASE_TASK / 'package-receipt-422.json').read_text())
    assert (old_zip['status'], old_zip['version']) == ('PASS_TEST_ZIP', 422)
    assert old_zip['apkSHA256'] == apk['baseline422ApkSHA256']
    old_rows = assembly.module_rows(BASE)
    assert assembly.tree_hash(old_rows) == old_zip['moduleTreeSHA256']
    assert assembly.sha(Path(old_zip['zip'])) == old_zip['sha256']

    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK).unlink()
    os.link(apk['apk'], MODULE / NEW_APK)
    for name in ('customize.sh', 'service.sh', 'README.md'):
        text = (BASE / name).read_text().replace('0.422', '0.423').replace('build422', 'build423')
        if name == 'README.md':
            text += '\n带有 M10R 拍摄标记的照片在增强页显示 LEICA M10R。\n'
        assembly.atomic_text(MODULE / name, text)
    props = finalizer.parse_props(MODULE / 'module.prop')
    props.update(version='0.423', versionCode='423', description='四机 Camera ABI 与 OTA 适配、徕卡一瞬卡顿修复、M10R 增强校色与标题。')
    assembly.atomic_text(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    assembly.verify_runtime_signature(MODULE)
    assembly.verify_controls(MODULE)
    for name in ('install.sha256', 'runtime.sha256', 'payload.sha256'):
        assembly.verify_index(MODULE, name)
    for name in ('customize.sh', 'service.sh'):
        finalizer.run(['/bin/sh', '-n', MODULE / name])
    finalizer.run([finalizer.JAVA, '-cp', TASK / 'build-output-423/423/classes', 'com.kobbin.leicaflavor.P', '--check', MODULE])

    rows = assembly.module_rows(MODULE)
    before = {row['path']: row['sha256'] for row in old_rows}
    after = {row['path']: row['sha256'] for row in rows}
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == {OLD_APK, NEW_APK, 'customize.sh', 'service.sh', 'README.md', 'module.prop',
                       'controls.zip', 'install.sha256', 'runtime.sha256', '.guard-proof'}, changed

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
    result = {'status': 'PASS_TEST_ZIP', 'version': 423, 'zip': str(DEST), 'sha256': assembly.sha(DEST),
              'bytes': DEST.stat().st_size, 'entries': len(rows), 'apkSHA256': apk['apkSHA256'],
              'moduleTreeSHA256': assembly.tree_hash(rows), 'changed': sorted(changed)}
    with receipt.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
