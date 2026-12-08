#!/usr/bin/env python3
"""Build the requested309 test package from frozen308 plus the two-file guard fix."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import zipfile

sys.dont_write_bytecode = True
TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
PREVIOUS = ROOT / 'work/myron4050-20261026'
FIX = ROOT / 'work/diagnostics308-20261026'
BASE = PREVIOUS / 'candidate308/module'
MODULE = TASK / 'candidate309/module'
APK = TASK / 'build-output-309/309/leica-camera-0.309-build309.apk'
OLD_APK, NEW_APK = 'Leica-camera-0.308-build308.apk', 'Leica-camera-0.309-build309.apk'
PREFIX = 'profiles/myron-os4050/'
PROFILE_CHANGES = {PREFIX + 'scripts/raw-cfa.js', PREFIX + 'cfa-coverage.json'}
SHARED_CHANGES = {'customize.sh', 'service.sh', 'module.prop', 'README.md',
                  'source-scripts.json', 'controls.zip', 'install.sha256', 'runtime.sha256', '.guard-proof'}
ZIP_NAME = 'Leica-camera-0.309-build309-K90PM-RAW-Guard-Test-KernelSU.zip'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


old = load('pack308helpersfor309', PREVIOUS / 'assemble_package_308.py')
helper, finalizer, sha = old.helper, old.finalizer, old.sha


def read(path):
    return old.read_json(path)


def save(path, row):
    finalizer.atomic_write(path, (json.dumps(row, ensure_ascii=False, indent=2) + '\n').encode())


def preflight():
    for path in (MODULE, TASK / 'release309', TASK / 'assembly-receipt-309.json',
                 TASK / '309-package-receipt.json', ROOT / 'zip' / ZIP_NAME,
                 ROOT / 'zip' / (ZIP_NAME + '.sha256')):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    assert read(TASK / 'version-reservation.json')['versionCode'] == 309
    build, host = read(TASK / 'build-receipt-309.json'), read(TASK / 'host-validation-309.json')
    assert (build['versionCode'], build['versionName'], host['status']) == (309, '0.309', 'PASS_HOST_ONLY')
    assert host['buildReceiptSHA256'] == sha(TASK / 'build-receipt-309.json')
    assert build['sourceFreezeSHA256'] == sha(TASK / 'source-freeze-309.json')
    assert sha(APK) == build['apkSHA256'] and Path(build['apk']) == APK
    assert helper.module_rows(TASK / 'app-src309') == read(TASK / 'source-freeze-309.json')['sourceRows']
    fix, review = read(FIX / 'fix-receipt.json'), read(FIX / 'root-review.json')
    assert review['fixReceiptSHA256'] == sha(FIX / 'fix-receipt.json')
    assert review['testReceiptSHA256'] == sha(FIX / 'guard-regression.json')
    assert fix['status'] == 'PASS_OFFLINE_GUARD_REGRESSION_ONLY'
    for row in fix['files']:
        assert sha(Path(fix['fixedProfile']) / row['path']) == row['sha256']
    assembly = PREVIOUS / 'assembly-receipt-308.json'
    assert sha(assembly) == read(PREVIOUS / '308-package-receipt.json')['assemblyReceiptSHA256']
    before = helper.file_hashes(BASE)
    assert before == {r['path']: r['sha256'] for r in read(assembly)['files']}
    helper.verify_runtime_signature(BASE)
    helper.verify_controls(BASE)
    return before, build, fix


def assemble(before, build, fix):
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK).unlink()
    shutil.copyfile(APK, MODULE / NEW_APK)
    for rel in PROFILE_CHANGES:
        finalizer.atomic_write(MODULE / rel, (Path(fix['fixedProfile']) / rel[len(PREFIX):]).read_bytes())
    old.replace(MODULE / 'customize.sh', 'Leica camera 0.308', 'Leica camera 0.309', 1)
    old.replace(MODULE / 'customize.sh', OLD_APK, NEW_APK, 2)
    old.replace(MODULE / 'service.sh', 'ready:$target:0.308', 'ready:$target:0.309', 1)
    props = finalizer.parse_props(MODULE / 'module.prop')
    assert (props['name'], props['version'], props['versionCode'], props['author']) == ('Leica camera', '0.308', '308', '酷安kobbin')
    props.update(version='0.309', versionCode='309',
                 description='309测试版：修正K90PM OS4.0.5.0 RAW脚本旧核心库指纹导致的加载拒绝；严格校验保留，完整运行与成片待本机验证。')
    finalizer.atomic_write(MODULE / 'module.prop', ''.join(f'{k}={v}\n' for k, v in props.items()).encode())
    readme = (BASE / 'README.md').read_text()
    title = '# Leica camera 0.308 K90PM OS4.0.5.0 测试版'
    assert readme.count(title) == 1
    readme = readme.replace(title, '# Leica camera 0.309 K90PM RAW守卫修正测试版')
    note = ('本次修正308的myron OS4050 RAW脚本独立核心库指纹遗漏，保留实际机型、库路径、扫描范围及唯一匹配要求；'
            '不是跳过RAW阶段或放宽固件检查。RAW/CFA算法、覆盖表、调色、原厂载荷和其他机型profile不变。'
            '主机已用真实固件头验证旧错误及新守卫，尚未完成修正后的本机运行、预览和最终成片验收。\n\n')
    readme = readme.replace('作者：酷安kobbin。\n\n', '作者：酷安kobbin。\n\n' + note, 1)
    finalizer.atomic_write(MODULE / 'README.md', readme.encode())
    for name in ('README.md', 'module.prop', 'customize.sh'):
        assert 'Codex' not in (MODULE / name).read_text()
    fixed_script = MODULE / PREFIX / 'scripts/raw-cfa.js'
    finalizer.run(['node', '--check', fixed_script])
    guard_test = TASK / 'guard-regression-309.json'
    finalizer.run(['node', FIX / 'test_raw_core_guard.js', BASE / PREFIX / 'scripts/raw-cfa.js',
                   fixed_script, ROOT / 'work/release231-20261018/myron/odm/lib64/hw/camera.qcom.core.so',
                   PREVIOUS / 'stock/odm/lib64/hw/camera.qcom.core.so', guard_test])
    assert read(guard_test)['status'] == 'PASS' and len(read(guard_test)['cases']) == 9
    provenance = read(MODULE / 'source-scripts.json')
    provenance.append({'name': 'full309-myron-raw-core-guard-fix', 'versionCode': 309,
                       'baseline': 'frozen full308', 'fixReceiptSHA256': sha(FIX / 'fix-receipt.json'),
                       'packagedGuardTestSHA256': sha(guard_test),
                       'buildReceiptSHA256': sha(TASK / 'build-receipt-309.json'),
                       'profileChange': 'myron-os4050 raw-cfa coreId/scope and coverage script hash only',
                       'deviceVerified': False, 'testPackageExplicitlyRequested': True})
    save(MODULE / 'source-scripts.json', provenance)
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    for path in sorted(MODULE.glob('*.sh')):
        finalizer.run(['sh', '-n', path])
    indexes = {n: len(helper.verify_index(MODULE, n)) for n in ('runtime.sha256', 'install.sha256', 'payload.sha256')}
    helper.verify_runtime_signature(MODULE)
    helper.verify_controls(MODULE)
    finalizer.run([finalizer.JAVA, '-cp', APK.parent / 'classes', 'com.kobbin.leicaflavor.P', '--check', MODULE])
    after = helper.file_hashes(MODULE)
    changed = {n for n in before.keys() & after.keys() if before[n] != after[n]}
    assert changed == SHARED_CHANGES | PROFILE_CHANGES
    assert after.keys() - before.keys() == {NEW_APK} and before.keys() - after.keys() == {OLD_APK}
    for name, digest in before.items():
        if (name.startswith('profiles/') and name not in PROFILE_CHANGES or
                name in ('payload.tar', 'payload.sha256', 'original-camera.apk', 'original-editor.apk')):
            assert after[name] == digest, name
    assert helper.file_hashes(BASE) == before
    assert len(list((MODULE / 'profiles').glob('*/core.sha256'))) == 12
    for row in fix['files']:
        assert after[PREFIX + row['path']] == row['sha256']
    rows = [{'path': n, 'size': (MODULE / n).stat().st_size, 'sha256': after[n]} for n in sorted(after)]
    receipt = {'status': 'PASS_HOST_ONLY', 'versionCode': 309, 'versionName': '0.309',
               'module': str(MODULE), 'files': rows, 'moduleTreeSHA256': helper.tree_hash(rows),
               'changedFilesVs308': sorted(changed), 'allOtherProfileAndImagingBytesUnchanged': True,
               'frozen308Unmodified': True, 'profileCount': 12, 'indexesVerified': indexes,
               'controlsVerified': True, 'runtimeSignatureVerified': True, 'pCheckExitCode': 0,
               'runtimeIndexSHA256': sha(MODULE / 'runtime.sha256'),
               'buildReceiptSHA256': sha(TASK / 'build-receipt-309.json'),
               'fixReceiptSHA256': sha(FIX / 'fix-receipt.json'), 'guardTestSHA256': sha(guard_test),
               'deviceVerified': False, 'phoneAccessed': False}
    save(TASK / 'assembly-receipt-309.json', receipt)
    return rows, receipt


def package(rows, assembly):
    release = TASK / 'release309'
    release.mkdir()
    evidence = release / ZIP_NAME
    temporary = release / (ZIP_NAME + '.tmp')
    with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for row in rows:
            path = MODULE / row['path']
            info = zipfile.ZipInfo(row['path'], (1980, 1, 1, 0, 0, 0))
            info.compress_type, info._compresslevel = zipfile.ZIP_DEFLATED, 3
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            with path.open('rb') as source, archive.open(info, 'w', force_zip64=True) as dest:
                shutil.copyfileobj(source, dest, 4 * 1024 * 1024)
    expected = {r['path']: r for r in rows}
    with zipfile.ZipFile(temporary) as archive:
        assert archive.namelist() == sorted(expected)
        for info in archive.infolist():
            assert info.file_size == expected[info.filename]['size']
            assert stat.S_IMODE(info.external_attr >> 16) == stat.S_IMODE((MODULE / info.filename).stat().st_mode)
            digest = hashlib.sha256()
            with archive.open(info) as member:
                for block in iter(lambda: member.read(4 * 1024 * 1024), b''):
                    digest.update(block)
            assert digest.hexdigest() == expected[info.filename]['sha256'], info.filename
    os.replace(temporary, evidence)
    digest = sha(evidence)
    sidecar = evidence.with_suffix('.zip.sha256')
    sidecar.write_text(f'{digest}  {ZIP_NAME}\n')
    public = ROOT / 'zip' / ZIP_NAME
    os.link(evidence, public)
    os.link(sidecar, public.with_suffix('.zip.sha256'))
    assert evidence.samefile(public)
    result = {'status': 'DELIVERED_HOST_ONLY_TEST', 'versionCode': 309, 'versionName': '0.309',
              'zip': str(public), 'zipSHA256': digest, 'zipBytes': evidence.stat().st_size,
              'zipMemberCount': len(rows), 'allMembersShaCrcSizeAndModesVerified': True,
              'zipHardlinkedToEvidence': True, 'profileCount': 12,
              'runtimeIndexSHA256': assembly['runtimeIndexSHA256'],
              'assemblyReceiptSHA256': sha(TASK / 'assembly-receipt-309.json'),
              'buildReceiptSHA256': sha(TASK / 'build-receipt-309.json'),
              'guardTestSHA256': sha(TASK / 'guard-regression-309.json'),
              'deviceVerified': False, 'phoneAccessed': False, 'cloudSubmissions': 0}
    save(TASK / '309-package-receipt.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    before, build, fix = preflight()
    rows, assembly = assemble(before, build, fix)
    package(rows, assembly)
