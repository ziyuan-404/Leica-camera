#!/usr/bin/env python3
"""Seal a logging-only test build from immutable module300; never access phones."""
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
BASE = ROOT / 'work/legacy300-20261024/candidate300/module'
MODULE = TASK / 'candidate301/module'
APK = TASK / 'build-output-301/301/leica-camera-0.301-build301.apk'
DIAGNOSTICS = ROOT / 'work/legacy301-debug-20261024/diagnostics301-candidate.sh'
ARCHIVE = TASK / 'release301/Leica-camera-0.301-build301-Diagnostics-Test-KernelSU.zip'
PUBLISHED = ROOT / 'zip' / ARCHIVE.name
SPEC = importlib.util.spec_from_file_location('finalizer301', ROOT / 'work/ai-sdsr274-20261022/finalize_candidate_package.py')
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
    for path in (MODULE, ARCHIVE, PUBLISHED, TASK / '301-package-receipt.json'):
        if path.exists():
            raise RuntimeError(f'Refusing overwrite: {path}')
    host = json.loads((TASK / 'host-validation-301.json').read_text())
    if host.get('status') != 'PASS':
        raise RuntimeError('APK301 host validation missing')
    before = hashes(BASE)
    baseline = json.loads((ROOT / 'work/legacy300-20261024/candidate300-module-receipt.json').read_text())
    assert sha(BASE / 'runtime.sha256') == baseline['runtimeIndexSHA256']
    assert before['Leica-camera-0.300-build300.apk'] == baseline['adapter']['apkSHA256']
    for line in (BASE / 'runtime.sha256').read_text().splitlines():
        digest, name = line.split(None, 1)
        assert sha(BASE / name.strip()) == digest, name
    # Unchanged large payloads share inodes; every mutation below replaces atomically.
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / 'Leica-camera-0.300-build300.apk').unlink()
    shutil.copy2(APK, MODULE / 'Leica-camera-0.301-build301.apk')
    finalizer.atomic_write(MODULE / 'diagnostics.sh', DIAGNOSTICS.read_bytes())
    replace(MODULE / 'customize.sh', '0.300', '0.301', 3)
    replace(MODULE / 'customize.sh', 'build300.apk', 'build301.apk', 2)
    replace(MODULE / 'customize.sh', "ui_print '- 正在解压 Leica camera 0.301'", "ui_print '- 正在解压 Leica camera 0.301'\nui_print '- 日志采集测试版：未修复动态照片乱码/闪退，等待复现取证'", 1)
    replace(MODULE / 'service.sh', 'ready:$target:0.300', 'ready:$target:0.301', 1)
    props = finalizer.parse_props(MODULE / 'module.prop')
    assert props['versionCode'] == '300' and props['author'] == '酷安kobbin'
    props.update(version='0.301', versionCode='301', description='日志采集测试版；保留300成像代码，动态/实况照片闪退尚未修复。')
    write(MODULE / 'module.prop', '\n'.join(f'{key}={value}' for key, value in props.items()) + '\n')
    write(MODULE / 'README.md', '''# Leica camera 0.301 日志采集测试版

作者：酷安kobbin。

本版以300为基线，仅更新适配器版本和诊断采集。保留17 Ultra OS4.0.0.28原厂来源、全部成像代码、设备profile与RAW/CFA配置。不是动态/实况照片乱码或闪退的修复版，没有本版装机或成片验收。

使用：通过KernelSU/APatch安装并重启，确认Leica camera版本0.301。先关闭动态/实况照片拍一张作对照，再打开相同开关复现一次，记录拍摄时间、M3/M9和倍率。若已闪退，不必反复拍摄。等待约20秒后，在Root管理器打开本模块的“操作”按钮导出，将下载目录的 Leica-camera-diagnostics-latest.tar.gz 发回。若界面没有操作按钮，同一路径也会定期自动导出；取文件后尽快发送，避免后续日志轮转覆盖。

新增采集：完整路径相机进程名匹配、先选择崩溃块再限大小、最多两份相机文本tombstone（每份最多512KiB），项目事件即时快照，以及当前/上一provider与相机App的近期进程日志（每份最多2MiB）。上一provider快照在自动恢复后保留到下次provider变化。记录可能包含较早开机的崩溃，需按时间与boot信息区分；已被系统轮转的日志无法恢复。只采相机相关日志，不读取照片、不自动上传。仍需实机确认系统是否允许读取和logcat选项是否可用；不能保证获得所有历史数据。

小米17/pudding OS4.0.5.0已收到开启动/实况照片后乱码闪退反馈，最新五份栈指向GainMap输入为空。17PM/popsicle OS4.0.5.0有独立provider闪退记录，不能以小米17栈归因。17 Pro/Pandora的300结果仅属于300和该机，不能当作301或其他机型验收。K90PM及其他精确profile仍保留原有验收边界。M10R/K100/独立AI开发不恢复。

安装条件仍为小米HyperOS4及以上、既有Root/LSPosed依赖；底层仍按精确库与配置指纹检查，未知目标显示待适配。刷入不会把未实测机型变成已验收兼容。
''')
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)
    after = hashes(MODULE)
    allowed = {'diagnostics.sh', 'module.prop', 'README.md', 'customize.sh', 'service.sh', 'controls.zip', 'runtime.sha256', 'install.sha256', '.guard-proof'}
    shared = before.keys() & after.keys()
    changed = {name for name in shared if before[name] != after[name]}
    if changed != allowed:
        raise RuntimeError(f'Unexpected module delta: {sorted(changed ^ allowed)}')
    assert before.keys() - after.keys() == {'Leica-camera-0.300-build300.apk'}
    assert after.keys() - before.keys() == {'Leica-camera-0.301-build301.apk'}
    assert hashes(BASE) == before, 'Frozen300 mutated'
    for name, digest in before.items():
        if name.startswith('profiles/') or name in ('payload.tar', 'payload.sha256', 'original-camera.apk', 'original-editor.apk', 'chi-override.so'):
            assert after[name] == digest, name
    for path in MODULE.glob('*.sh'):
        finalizer.run(['sh', '-n', path])
    for index in ('runtime.sha256', 'install.sha256', 'payload.sha256'):
        for line in (MODULE / index).read_text().splitlines():
            digest, name = line.split(None, 1)
            assert sha(MODULE / name.strip()) == digest, (index, name)
    pcheck = finalizer.run([finalizer.JAVA, '-cp', TASK / 'build-output-301/301/classes', 'com.kobbin.leicaflavor.P', '--check', MODULE]).strip()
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
    result = dict(status='PASS_HOST_ONLY', versionCode=301, versionName='0.301', zip=str(PUBLISHED), zipSHA256=digest, zipBytes=ARCHIVE.stat().st_size, zipMemberCount=len(after), zipHardlinkedToEvidence=True, changedModuleFiles=sorted(changed), imagingFilesPreserved=True, frozen300Unchanged=True, runtimeIndexSHA256=sha(MODULE / 'runtime.sha256'), pCheck=pcheck, diagnosticsSHA256=sha(DIAGNOSTICS), phoneAccessed=False, deviceVerified=False, nativeCrashFixed=False)
    (TASK / '301-package-receipt.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
