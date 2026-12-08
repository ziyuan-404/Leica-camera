#!/usr/bin/env python3
"""Assemble and verify the explicitly requested host-only OS4050 test ZIP."""
from __future__ import annotations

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
BASE = TASK / 'integration/module'
MODULE = TASK / 'candidate308/module'
BUILD = TASK / 'build-receipt-308.json'
HOST = TASK / 'host-validation-308.json'
APK = TASK / 'build-output-308/308/leica-camera-0.308-build308.apk'
CLASSES = APK.parent / 'classes'
OLD_APK = 'Leica-camera-0.307-build307.apk'
NEW_APK = 'Leica-camera-0.308-build308.apk'
ZIP_NAME = 'Leica-camera-0.308-build308-K90PM-OS4050-Test-KernelSU.zip'
RELEASE = TASK / 'release308'
PUBLIC_ZIP = ROOT / 'zip' / ZIP_NAME
ASSEMBLY = TASK / 'assembly-receipt-308.json'
PACKAGE = TASK / '308-package-receipt.json'
SHARED_CHANGES = {'customize.sh', 'service.sh', 'module.prop', 'README.md',
                  'source-scripts.json', 'controls.zip', 'install.sha256',
                  'runtime.sha256', '.guard-proof'}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


helper = load_module('assembly307_helpers', ROOT / 'work/history306-20261025/assemble_307.py')
finalizer = helper.finalizer


def sha(path):
    return helper.sha(path)


def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f'Missing/unsafe receipt: {path}')
    return json.loads(path.read_text())


def save(path, row):
    finalizer.atomic_write(path, (json.dumps(row, ensure_ascii=False, indent=2) + '\n').encode())


def replace(path, old, new, count):
    text = path.read_text()
    if text.count(old) != count:
        raise RuntimeError(f'Unexpected version anchor count: {path} {old!r}')
    finalizer.atomic_write(path, text.replace(old, new).encode())


def verify_inputs():
    reservation = read_json(TASK / 'version308-reservation.json')
    if (reservation['versionCode'], reservation['versionName']) != (308, '0.308'):
        raise RuntimeError('Wrong build reservation')
    review = read_json(TASK / 'root-review.json')
    if review['status'] != 'OFFLINE_ADAPTATION_CANDIDATE_REVIEWED':
        raise RuntimeError('Offline adaptation has not been reviewed')
    for name, digest in review['receipts'].items():
        if sha(TASK / name) != digest:
            raise RuntimeError(f'Frozen offline receipt changed: {name}')
    helper.verify_runtime_signature(BASE)
    for name in ('runtime.sha256', 'install.sha256', 'payload.sha256'):
        helper.verify_index(BASE, name)
    helper.verify_controls(BASE)
    build, host = read_json(BUILD), read_json(HOST)
    if (build['versionCode'], build['versionName'], host['status']) != (308, '0.308', 'PASS_HOST_ONLY'):
        raise RuntimeError('Wrong build/host status')
    if Path(build['apk']).resolve() != APK or build['apkSHA256'] != sha(APK):
        raise RuntimeError('308 APK does not match its build receipt')
    freeze = read_json(TASK / 'source-freeze-308.json')
    if (host['buildReceiptSHA256'] != sha(BUILD) or
            host['sourceReceiptSHA256'] != sha(TASK / 'source-freeze-308.json') or
            build['sourceFreezeSHA256'] != sha(TASK / 'source-freeze-308.json') or
            not host['normalizedDexMatches307AfterVersionMarker'] or
            not host['launcherIconsByteIdenticalTo307'] or host['deviceVerified'] is not False):
        raise RuntimeError('308 host/build/source receipts are not correctly bound')
    if helper.module_rows(TASK / 'app-src308') != freeze['sourceRows']:
        raise RuntimeError('Frozen308 source changed after build')
    profile = read_json(TASK / 'profile-preparation.json')
    for row in profile['files']:
        if sha(BASE / 'profiles/myron-os4050' / row['path']) != row['sha256']:
            raise RuntimeError(f'Reviewed Myron profile changed: {row["path"]}')
    for path in (MODULE, ASSEMBLY, PACKAGE, RELEASE, PUBLIC_ZIP,
                 PUBLIC_ZIP.with_suffix('.zip.sha256')):
        if path.exists() or path.is_symlink():
            raise RuntimeError(f'Refusing to overwrite output: {path}')
    return helper.file_hashes(BASE), build


def assemble(before, build):
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK).unlink()
    shutil.copyfile(APK, MODULE / NEW_APK)
    replace(MODULE / 'customize.sh', 'Leica camera 0.307', 'Leica camera 0.308', 1)
    replace(MODULE / 'customize.sh', OLD_APK, NEW_APK, 2)
    replace(MODULE / 'service.sh', 'ready:$target:0.307', 'ready:$target:0.308', 1)
    props = finalizer.parse_props(MODULE / 'module.prop')
    if (props['version'], props['versionCode'], props['author']) != ('0.307', '307', '酷安kobbin'):
        raise RuntimeError('Wrong baseline identity')
    props.update(version='0.308', versionCode='308',
                 description='308测试版：完整307基础新增K90PM OS4.0.5.0精确适配；保留原厂标定与既有策略，主机核验通过，本机实拍待验证。')
    finalizer.atomic_write(MODULE / 'module.prop', ''.join(f'{k}={v}\n' for k, v in props.items()).encode())
    readme = '''# Leica camera 0.308 K90PM OS4.0.5.0 测试版

作者：酷安kobbin。

在完整307基础上新增REDMI K90 Pro Max / myron OS4.0.5.0.XPMCNXM精确适配。保留专业、徕卡一瞬M3/M9及原厂编辑任务历史兼容，不合入Lite裁剪。旧固件和其他机型profile保留。

新固件采用其自身硬件标定记录，继承307的原厂M3/M9策略及既有M9色彩补偿，不增加新的调色数值。补偿是多机共享实验值，不是K90独立传感器标定或全场景颜色验收；RAW/CFA既有合同不变。

安装平台为小米HyperOS 4及以上，实际成像兼容仍以底层库及配置完整指纹核验；不匹配的设备显示待适配，不代表所有机型均可拍摄。

本版仅完成主机构建、签名、封装、指纹和路由核验，尚未完成K90PM OS4050安装、预览、各实际镜头最终JPEG/RAW及编辑增强验收。原厂引擎内部动态数据仍有静态无法证明的边界，不宣称全算法等价；旧版缺RAW附件问题未据此记为已修复。

保留307编辑任务历史兼容及账户、地区、有效期、删除和增强授权规则。本轮没有操作手机或提交云任务。既有Pudding实况相册返回等未解决问题保留，其他机型不借用K90或17Pro的验收结论。
'''
    finalizer.atomic_write(MODULE / 'README.md', readme.encode())
    for name in ('README.md', 'module.prop', 'customize.sh'):
        if 'Codex' in (MODULE / name).read_text():
            raise RuntimeError(f'Unexpected visible package attribution: {name}')
    provenance = read_json(MODULE / 'source-scripts.json')
    provenance.append({'name': 'full308-myron-os4050-test', 'versionCode': 308,
                       'base': 'reviewed full307-derived OS4050 integration',
                       'offlineReviewSHA256': sha(TASK / 'root-review.json'),
                       'buildReceiptSHA256': sha(BUILD), 'hostValidationSHA256': sha(HOST),
                       'allProfilesPreserved': True, 'deviceVerified': False,
                       'testPackageExplicitlyRequested': True})
    save(MODULE / 'source-scripts.json', provenance)
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    for path in sorted(MODULE.glob('*.sh')):
        finalizer.run(['sh', '-n', path])
    indexes = {name: helper.verify_index(MODULE, name)
               for name in ('runtime.sha256', 'install.sha256', 'payload.sha256')}
    helper.verify_runtime_signature(MODULE)
    helper.verify_controls(MODULE)
    pcheck = finalizer.run([finalizer.JAVA, '-cp', CLASSES,
                            'com.kobbin.leicaflavor.P', '--check', MODULE]).strip()
    after = helper.file_hashes(MODULE)
    added, removed = after.keys() - before.keys(), before.keys() - after.keys()
    changed = {n for n in before.keys() & after.keys() if before[n] != after[n]}
    if added != {NEW_APK} or removed != {OLD_APK} or changed != SHARED_CHANGES:
        raise RuntimeError(f'Unexpected package delta: {sorted(added)}, {sorted(removed)}, {sorted(changed)}')
    for name, digest in before.items():
        if name.startswith('profiles/') or name in ('payload.tar', 'payload.sha256', 'original-camera.apk', 'original-editor.apk'):
            if after[name] != digest:
                raise RuntimeError(f'Frozen imaging/original-app input changed: {name}')
    if helper.file_hashes(BASE) != before:
        raise RuntimeError('Frozen engineering integration changed')
    core_files = sorted((MODULE / 'profiles').glob('*/core.sha256'))
    if len(core_files) != 12 or len({p.read_text().strip() for p in core_files}) != 12:
        raise RuntimeError('Ambiguous or incomplete profile set')
    rows = helper.module_rows(MODULE)
    receipt = {'status': 'PASS_HOST_ONLY', 'versionCode': 308, 'versionName': '0.308',
               'module': str(MODULE), 'moduleTreeSHA256': helper.tree_hash(rows), 'files': rows,
               'apkSHA256': build['apkSHA256'], 'buildReceiptSHA256': sha(BUILD),
               'offlineReviewSHA256': sha(TASK / 'root-review.json'),
               'sharedFilesChanged': sorted(changed), 'profileCount': 12,
               'allProfilesByteIdenticalToReviewedIntegration': True, 'frozenIntegrationUnchanged': True,
               'indexesVerified': {name: len(entries) for name, entries in indexes.items()},
               'runtimeIndexSHA256': sha(MODULE / 'runtime.sha256'),
               'runtimeSignatureVerified': True, 'controlsVerified': True, 'pCheck': pcheck,
               'deviceVerified': False, 'phoneAccessed': False, 'testPackageExplicitlyRequested': True}
    save(ASSEMBLY, receipt)
    return rows, receipt


def package(rows, assembly):
    RELEASE.mkdir()
    evidence = RELEASE / ZIP_NAME
    temp = RELEASE / (ZIP_NAME + '.tmp')
    expected = {row['path']: row for row in rows}
    with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for name, row in sorted(expected.items()):
            path = MODULE / name
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info._compresslevel = 3
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            with path.open('rb') as source, archive.open(info, 'w', force_zip64=True) as dest:
                shutil.copyfileobj(source, dest, 4 * 1024 * 1024)
    with zipfile.ZipFile(temp) as archive:
        if archive.namelist() != sorted(expected):
            raise RuntimeError('ZIP inventory mismatch')
        for info in archive.infolist():
            path = MODULE / info.filename
            if (info.file_size != expected[info.filename]['size'] or
                    stat.S_IMODE(info.external_attr >> 16) != stat.S_IMODE(path.stat().st_mode)):
                raise RuntimeError(f'ZIP size/mode mismatch: {info.filename}')
            digest = hashlib.sha256()
            with archive.open(info) as member:
                for block in iter(lambda: member.read(4 * 1024 * 1024), b''):
                    digest.update(block)
            if digest.hexdigest() != expected[info.filename]['sha256']:
                raise RuntimeError(f'ZIP member SHA mismatch: {info.filename}')
    os.replace(temp, evidence)
    digest = sha(evidence)
    sidecar = evidence.with_suffix('.zip.sha256')
    sidecar.write_text(f'{digest}  {ZIP_NAME}\n')
    os.link(evidence, PUBLIC_ZIP)
    os.link(sidecar, PUBLIC_ZIP.with_suffix('.zip.sha256'))
    if not evidence.samefile(PUBLIC_ZIP):
        raise RuntimeError('ZIP delivery must hardlink evidence')
    receipt = {'status': 'DELIVERED_HOST_ONLY_TEST', 'versionCode': 308, 'versionName': '0.308',
               'zip': str(PUBLIC_ZIP), 'zipSHA256': digest, 'zipBytes': evidence.stat().st_size,
               'zipMemberCount': len(rows), 'allMembersShaAndCrcVerified': True,
               'fileModesPreserved': True, 'zipHardlinkedToEvidence': True,
               'assemblyReceiptSHA256': sha(ASSEMBLY), 'buildReceiptSHA256': sha(BUILD),
               'moduleTreeSHA256': assembly['moduleTreeSHA256'],
               'runtimeIndexSHA256': assembly['runtimeIndexSHA256'],
               'profileCount': 12, 'deviceVerified': False, 'phoneAccessed': False,
               'cloudSubmissions': 0, 'testPackageExplicitlyRequested': True}
    save(PACKAGE, receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    baseline, build = verify_inputs()
    rows, receipt = assemble(baseline, build)
    package(rows, receipt)
