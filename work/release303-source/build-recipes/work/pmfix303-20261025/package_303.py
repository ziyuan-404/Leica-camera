#!/usr/bin/env python3
"""Seal bounded Final caller-route fix from immutable module303; no phone access."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
TASK = Path(__file__).resolve().parent
BASE = ROOT / 'work/callerfix302-20261025/candidate302/module'
MODULE = TASK / 'candidate303/module'
APK = TASK / 'build-output-303/303/leica-camera-0.303-build303.apk'
DIAGNOSTIC_RECEIPT = TASK / 'diagnostics-test303.json'
ARCHIVE = TASK / 'release303/Leica-camera-0.303-build303-PM-Capture-Test-KernelSU.zip'
PUBLISHED = ROOT / 'zip' / ARCHIVE.name
SPEC = importlib.util.spec_from_file_location('finalizer302', ROOT / 'work/ai-sdsr274-20261022/finalize_candidate_package.py')
finalizer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(finalizer)
sha = finalizer.sha


def files(root):
    return finalizer.tree_files(root)


def hashes(root):
    return {name: sha(path) for name, path in sorted(files(root).items())}


def write(path, text):
    finalizer.atomic_write(path, text.encode())


def replace(path, old, new, count):
    text = path.read_text()
    if text.count(old) != count:
        raise RuntimeError(f'Unexpected replacement anchor in {path.name}')
    write(path, text.replace(old, new))


def main():
    for path in (MODULE, ARCHIVE, PUBLISHED, TASK / '303-package-receipt.json'):
        if path.exists():
            raise RuntimeError(f'Refusing overwrite: {path}')
    host = json.loads((TASK / 'host-validation-303.json').read_text())
    if host.get('status') != 'PASS':
        raise RuntimeError('APK303 host validation missing')
    before = hashes(BASE)
    baseline = json.loads((ROOT / 'work/callerfix302-20261025/302-package-receipt.json').read_text())
    assert sha(BASE / 'runtime.sha256') == baseline['runtimeIndexSHA256']
    assert before['Leica-camera-0.302-build302.apk'] == json.loads((ROOT / 'work/callerfix302-20261025/host-validation-302.json').read_text())['apkVerification']['apkSHA256']
    for line in (BASE / 'runtime.sha256').read_text().splitlines():
        digest, name = line.split(None, 1)
        assert sha(BASE / name.strip()) == digest, name
    # Unchanged large payloads share inodes; every mutation below replaces atomically.
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / 'Leica-camera-0.302-build302.apk').unlink()
    shutil.copy2(APK, MODULE / 'Leica-camera-0.303-build303.apk')
    diagnostics = json.loads(DIAGNOSTIC_RECEIPT.read_text())
    assert diagnostics['status'] == 'PASS_HOST_ONLY'
    assert sha(TASK / 'diagnostics303.sh') == diagnostics['candidateSHA256']
    finalizer.atomic_write(MODULE / 'diagnostics.sh', (TASK / 'diagnostics303.sh').read_bytes())
    replace(MODULE / 'customize.sh', '0.302', '0.303', 3)
    replace(MODULE / 'customize.sh', 'build302.apk', 'build303.apk', 2)
    replace(MODULE / 'customize.sh', '原厂Final路由修正测试版：302未实机验收，请复拍后提供诊断', '17PM拍照测试版：保留调用修正，补齐相机闪退记录；未实机验收', 1)
    replace(MODULE / 'service.sh', 'ready:$target:0.302', 'ready:$target:0.303', 1)
    props = finalizer.parse_props(MODULE / 'module.prop')
    assert props['versionCode'] == '302' and props['author'] == '酷安kobbin'
    props.update(version='0.303', versionCode='303', description='保留17/17PM原厂Final调用修正，补齐相机App/服务闪退记录；303成片与相册标识待实测。')
    write(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    write(MODULE / 'README.md', (TASK / 'README303.md').read_text())
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    after = hashes(MODULE)
    allowed = {'diagnostics.sh', 'module.prop', 'README.md', 'customize.sh', 'service.sh', 'controls.zip', 'runtime.sha256', 'install.sha256', '.guard-proof'}
    shared = before.keys() & after.keys()
    changed = {name for name in shared if before[name] != after[name]}
    if changed != allowed:
        raise RuntimeError(f'Unexpected module delta: {sorted(changed ^ allowed)}')
    assert before.keys() - after.keys() == {'Leica-camera-0.302-build302.apk'}
    assert after.keys() - before.keys() == {'Leica-camera-0.303-build303.apk'}
    assert hashes(BASE) == before, 'Frozen302 mutated'
    for name, digest in before.items():
        if name.startswith('profiles/') or name in ('payload.tar', 'payload.sha256', 'original-camera.apk', 'original-editor.apk', 'chi-override.so'):
            assert after[name] == digest, name
    for path in MODULE.glob('*.sh'):
        finalizer.run(['sh', '-n', path])
    for index in ('runtime.sha256', 'install.sha256', 'payload.sha256'):
        for line in (MODULE / index).read_text().splitlines():
            digest, name = line.split(None, 1)
            assert sha(MODULE / name.strip()) == digest, (index, name)
    pcheck = finalizer.run([finalizer.JAVA, '-cp', TASK / 'build-output-303/303/classes', 'com.kobbin.leicaflavor.P', '--check', MODULE]).strip()
    with zipfile.ZipFile(MODULE / 'controls.zip') as controls:
        assert controls.namelist() == [p.name for p in sorted(MODULE.glob('*.sh'))]
        assert all(controls.read(name) == (MODULE / name).read_bytes() for name in controls.namelist())
    ARCHIVE.parent.mkdir(parents=True)
    with zipfile.ZipFile(ARCHIVE, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for name, path in sorted(files(MODULE).items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info._compresslevel = 3
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            with path.open('rb') as source, archive.open(info, 'w', force_zip64=True) as target:
                shutil.copyfileobj(source, target, 4 * 1024 * 1024)
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.namelist() == sorted(after)
        for name in archive.namelist():
            h = hashlib.sha256()
            with archive.open(name) as stream:
                for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
                    h.update(block)
            assert h.hexdigest() == after[name], name
    digest = sha(ARCHIVE)
    os.link(ARCHIVE, PUBLISHED)
    sidecar = ARCHIVE.with_suffix('.zip.sha256')
    sidecar.write_text(f'{digest}  {ARCHIVE.name}\n')
    os.link(sidecar, PUBLISHED.with_suffix('.zip.sha256'))
    assert ARCHIVE.samefile(PUBLISHED)
    result = dict(status='PASS_HOST_ONLY', versionCode=303, versionName='0.303', zip=str(PUBLISHED), zipSHA256=digest, zipBytes=ARCHIVE.stat().st_size, zipMemberCount=len(after), zipHardlinkedToEvidence=True, changedModuleFiles=sorted(changed), sourceAlgorithmPayloadsPreserved=True, frozen302Unchanged=True, allNativeProfilesPreserved=True, runtimeIndexSHA256=sha(MODULE / 'runtime.sha256'), pCheck=pcheck, diagnosticsReceiptSHA256=sha(DIAGNOSTIC_RECEIPT), inherited302CallerFix=True, additionalNativeFix=False, phoneAccessed=False, deviceVerified=False, nativeCrashFixed=False)
    (TASK / '303-package-receipt.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
