#!/usr/bin/env python3
"""Create a LocalOnly module from a frozen full-version module tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
BASE = REPO / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261010'
LSPOSED = REPO / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261008/lsposed'
DEFAULT_APK = LSPOSED / '224/leica-camera-0.224-build224.apk'
DEFAULT_STATE = LSPOSED / '224/report.json'
FULL225_NATIVE_SHA256 = '52d31a31e1df11a8a3e0c7bae77b1680e4b8365ade219b2a981192442bd1ee6d'
FULL229_RUNTIME_SHA256 = 'fe2b17e5d9b659678d60b014b2bc82cdd159469e503b58c76726f6972882cd2a'
FULL229_INSTALL_SHA256 = 'ceee1624b74598a364ad9595e2ecc356a5fa5736951a44ae4e12445359c160b5'
FULL229_NATIVE_SHA256 = '52d31a31e1df11a8a3e0c7bae77b1680e4b8365ade219b2a981192442bd1ee6d'
FULL229_PAYLOAD_SHA256 = '401f09c7e0719317ed9f2d0a42010c8378841e38cce8613ec06276ae897e488b'
FULL229_PAYLOAD_INDEX_SHA256 = 'b3d9b443a1c2faa7b716eca3847162546e18627ebf6cf66a03a92ef28cb6e3e6'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_full229_baseline(root):
    assert digest(root / 'runtime.sha256') == FULL229_RUNTIME_SHA256, 'frozen full229 runtime index changed'
    assert digest(root / 'install.sha256') == FULL229_INSTALL_SHA256, 'frozen full229 install index changed'
    assert digest(root / 'profiles/pandora-os4020/scripts/native.js') == FULL229_NATIVE_SHA256
    assert digest(root / 'payload.tar') == FULL229_PAYLOAD_SHA256, 'frozen full229 payload changed'
    assert digest(root / 'payload.sha256') == FULL229_PAYLOAD_INDEX_SHA256

    indexed = set()
    for row in (root / 'runtime.sha256').read_text().splitlines():
        expected, rel = row.split('  ', 1)
        path = root / rel
        assert len(expected) == 64 and path.is_file() and digest(path) == expected, f'frozen full229 file changed: {rel}'
        indexed.add(rel)
    excluded = {'.guard-proof', 'README.md', 'install.sha256', 'payload.sha256', 'payload.tar', 'runtime.sha256'}
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    assert actual == indexed | excluded, 'frozen full229 file inventory changed'
    for row in (root / 'install.sha256').read_text().splitlines():
        expected, rel = row.split('  ', 1)
        path = root / rel
        assert len(expected) == 64 and path.is_file() and digest(path) == expected, f'frozen full229 install file changed: {rel}'


def transform(name, source, from_version, version):
    s = source
    old_apk_name = f'Leica-camera-0.{from_version}-build{from_version}.apk'
    apk_name = f'Leica-camera-0.{version}-build{version}.apk'
    if name == 'service.sh':
        s = s.replace("echo 'pending:boot-owner' > \"$RUNDIR/gallery-status\"\n", '')
        a, b = s.index('holder_pid=\n'), s.index('controller_exit() {')
        s = s[:a] + s[b:]
        s = s.replace('  holder_stop_owned\n  echo \'pending:provider-owner-stopped\' > "$RUNDIR/gallery-status"\n', '')
        s = s.replace('# Refresh only Gallery\'s regenerable capability cache; the holder below owns\n# provider readiness and keeps the editor process bound while Gallery reopens.\n', '')
        a = s.index('. "$MODDIR/editor-install.sh"\n')
        b = s.index('# Mounts are private to this module', a)
        s = s[:a] + s[b:]
        s = s.replace('  gallery_holder_monitor\n', '')
        s = s.replace(f'ready:$target:0.{from_version}', f'ready:$target:0.{version}')
        assert 'holder_' not in s and 'gallery-status' not in s and 'editor-install' not in s
    elif name == 'customize.sh':
        s = s.replace(f'Leica camera 0.{from_version} 精简版', f'Leica camera 0.{version} LocalOnly')
        s = s.replace(old_apk_name, apk_name)
        unzip = 'unzip -o "$ZIPFILE" -d "$MODPATH" >&2 || abort \'ZIP extraction failed\'\n'
        stale = [f'"$MODPATH/{old_apk_name}"'] if old_apk_name != apk_name else []
        stale.extend(('"$MODPATH/original-editor.apk"', '"$MODPATH/editor-install.sh"',
                      '"$MODPATH/editor-state.log"', '"$MODPATH/editor-install.log"',
                      '"$MODPATH/gallery-status"'))
        cleanup = ('# Remove only module-owned files left by the previous full variant.\n'
                   'rm -f ' + ' '.join(stale) + '\n')
        assert unzip in s
        s = s.replace(unzip, unzip + cleanup, 1)
        a = s.index('. "$MODPATH/editor-install.sh"\n')
        b = s.index('touch "$MODPATH/app-installed"', a)
        s = s[:a] + s[b:]
        s = s.replace('相机 com.android.camera 和小米相册-编辑 com.miui.mediaeditor', '相机 com.android.camera')
        assert 'editor_prepare' not in s and 'mediaeditor' not in s
    elif name == 'action.sh':
        a = s.index('. "$MODDIR/editor-install.sh"\n')
        b = s.index('if [ "$(getprop sys.leica_camera.runtime)"', a)
        s = s[:a] + s[b:]
        assert 'editor' not in s and 'gallery-status' not in s
    elif name == 'camera-install.sh':
        old = 'for package in com.android.camera com.miui.mediaeditor com.kobbin.leicaflavor; do'
        assert old in s
        s = s.replace(old, 'for package in com.android.camera com.kobbin.leicaflavor; do')
        assert 'mediaeditor' not in s
    elif name == 'diagnostics.sh':
        marker = ' # Only this exporter\'s copies; missing sources must not leave old evidence.\n'
        cleanup = (' # Clear known Gallery/editor exports left by the previous full variant.\n'
                   ' rm -f "$RUNDIR/gallery-entry-events.log" "$RUNDIR/gallery-entry-events.tmp" '
                   '"$RUNDIR/gallery-status" "$folder/gallery-entry-diagnostics.txt" '
                   '"$folder/gallery-photo-classification.txt" "$folder/gallery-status" '
                   '"$folder/editor-state.log" "$folder/editor-install.log"\n')
        assert marker in s
        s = s.replace(marker, cleanup + marker, 1)
        a = s.index(' for path in "$MODDIR/editor-state.log"')
        b = s.index(' for name in camera-preload.log', a)
        s = s[:a] + s[b:]
        s = s.replace('com.miui.gallery ', '').replace(' com.miui.gallery', '')
        s = s.replace('com.miui.mediaeditor ', '').replace(' com.miui.mediaeditor', '')
        s = s.replace('LeicaGalleryEntry:I ', '').replace('LeicaGalleryEntry:I', '')
        s = s.replace("echo '偏色诊断：新拍M9/M3的1倍、2倍、5倍，再复现一次增强；约20秒后发送本诊断包及增强前后原图。'",
                      "echo '偏色诊断：按机型留存M3/M9新拍原图与本地诊断记录。'")
        assert 'P --gallery' not in s and 'LeicaGalleryEntry' not in s and 'mediaeditor' not in s
        assert 'com.miui.gallery' not in s and '增强' not in s
    return s


def write_unlink(path, data):
    path = Path(path)
    if path.exists() or path.is_symlink():
        path.unlink()
    path.write_bytes(data)


def make_manifest(path, paths, root):
    rows = [f'{digest(p)}  {p.relative_to(root).as_posix()}\n' for p in sorted(paths)]
    write_unlink(path, ''.join(rows).encode())


def make_readme(version):
    if version == 224:
        status = ('223 中尚未完成对应机型新拍验收的成像项目在本版仍未验收；'
                  '本版 224 仅完成离线构建检查，尚未安装到手机。')
    elif version == 225:
        status = ('全量 0.225 的 M9 长焦预览已获用户通过；该结果不代表本 LocalOnly 变体已通过设备验收。'
                  '本版 LocalOnly 仅完成离线核验，尚未安装到手机。RAW/CFA 与其他未决成像项目仍待验收。')
    elif version == 229:
        status = ('本版基于冻结的全量 0.229 模块，保留该版背屏修复和现有本地成像合同；'
                  '本版 LocalOnly 仅完成离线静态核验，尚未安装到手机，需另行完成本机验收。')
    else:
        raise ValueError(f'unsupported LocalOnly README version: {version}')
    return f'''# Leica camera 0.{version} LocalOnly / build{version}

作者：酷安kobbin

## 安装

适用于小米 HyperOS 4 及以上。需要 KernelSU、ZygiskNext（zygisksu）和 LSPosed（zygisk_lsposed）。在 KernelSU 模块页安装 ZIP；在 LSPosed 启用 Leica camera，并只勾选相机 `com.android.camera`，然后重启。

启动时按实际机型、相机 ABI、原厂配置及签名摘要校验兼容性；不匹配时停止底层加载并显示待适配。保持 SELinux Enforcing。

## LocalOnly 范围

本版保留本地 M3/M9 相机链路及原厂 camera、native、profile、payload 与回退校验；不包含本模块提供的二次增强入口、编辑器适配、Provider holder 或 Gallery 诊断。模块不会卸载、升级或清除用户的系统编辑器及其数据，也不全局禁用系统相册原有功能。升级时旧模块服务按原生命周期退出。

{status}

## 停用与卸载

在 KernelSU 停用或卸载后重启。停用会撤回运行时适配，但不会自动恢复应用版本；卸载脚本只处理仍与本包摘要匹配的相机更新与适配 APK。不要清除相机、相册或编辑器数据。保留上一版本以便回退。
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--from-version', type=int, default=223)
    parser.add_argument('--version', type=int, default=224)
    parser.add_argument('--output-name')
    parser.add_argument('--apk', type=Path)
    parser.add_argument('--state', type=Path)
    parser.add_argument('--check-only', action='store_true', help='validate transformations without creating the module')
    args = parser.parse_args()
    output_names = {(223, 224): 'ksu224', (225, 225): 'ksu225-localonly', (229, 229): 'ksu229-localonly'}
    transition = (args.from_version, args.version)
    if transition not in output_names:
        parser.error('only 223->224, paired full225->LocalOnly225, and paired full229->LocalOnly229 are supported')
    expected_output_name = output_names[transition]
    if args.output_name is not None and args.output_name != expected_output_name:
        parser.error(f'{transition[0]}->{transition[1]} output name must be {expected_output_name}')
    output_name = args.output_name or expected_output_name
    old = BASE / f'ksu{args.from_version}/module'
    out = BASE / output_name / 'module'
    apk_name = f'Leica-camera-0.{args.version}-build{args.version}.apk'
    paired_version = args.from_version if transition in ((225, 225), (229, 229)) else None
    default_apk = (DEFAULT_APK if transition == (223, 224) else
                   LSPOSED / 'local-only' / str(paired_version) / f'leica-camera-0.{paired_version}-build{paired_version}.apk')
    default_state = (DEFAULT_STATE if transition == (223, 224) else
                     LSPOSED / 'local-only' / str(paired_version) / 'build-state.json')
    apk = args.apk or default_apk
    state_path = args.state or default_state
    if (args.apk is None) != (args.state is None):
        parser.error('--apk and --state must be supplied together')

    assert old.is_dir(), f'missing frozen full baseline: {old}'
    source_prop = (old / 'module.prop').read_text()
    assert f'version=0.{args.from_version}\n' in source_prop
    assert f'versionCode={args.from_version}\n' in source_prop
    if transition == (225, 225):
        source_native = old / 'profiles/pandora-os4020/scripts/native.js'
        assert digest(source_native) == FULL225_NATIVE_SHA256, 'full225 native profile identity changed'
    elif transition == (229, 229):
        verify_full229_baseline(old)

    artifact_check_skipped = (
        args.check_only and args.apk is None and args.state is None
        and transition == (225, 225) and not (apk.is_file() and state_path.is_file())
    )
    if not artifact_check_skipped:
        state = json.loads(state_path.read_text())
        assert state['versionCode'] == args.version and state['versionName'] == f'0.{args.version}'
        assert state['apk'] == str(apk.resolve()) and state['sha256'] == digest(apk)
        assert state['label'] == state['launcherLabel'] == 'Leica camera'
        assert state['scope'] == ['com.android.camera'] and not state['originalCameraApkModified']
        assert state.get('variant') == 'local-only'
        assert state['signingPublicKeySha256'] == '93e0a6dea6fcf461c8fd3255198d7179b47cc64a9565a4a0235291fb2c2b318e'
    elif args.apk is not None:
        parser.error('explicit --apk/--state files must exist and pass LocalOnly identity checks')

    transformed = {}
    for name in ('service.sh', 'customize.sh', 'action.sh', 'diagnostics.sh', 'camera-install.sh'):
        transformed[name] = transform(name, (old / name).read_text(), args.from_version, args.version)
        subprocess.run(['sh', '-n'], input=transformed[name].encode(), check=True)
    if args.check_only:
        suffix = '; LocalOnly APK/state checks deferred until available' if artifact_check_skipped else ''
        print(f'TRANSFORM_CHECK=PASS; {output_name} not created{suffix}')
        return
    assert not out.parent.exists(), f'refusing to overwrite existing output directory {out.parent}'
    out.mkdir(parents=True)
    for src in old.rglob('*'):
        rel = src.relative_to(old)
        if src.is_dir():
            (out / rel).mkdir(parents=True, exist_ok=True)
        elif src.is_file():
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, target)
    old_apk_name = f'Leica-camera-0.{args.from_version}-build{args.from_version}.apk'
    stale = ([old_apk_name] if old_apk_name != apk_name else []) + ['original-editor.apk', 'editor-install.sh']
    for name in stale:
        (out / name).unlink()
    (out / apk_name).unlink(missing_ok=True)
    os.link(apk, out / apk_name)
    for name, content in transformed.items():
        write_unlink(out / name, content.encode())
    prop = (out / 'module.prop').read_text()
    old_version = f'version=0.{args.from_version}'
    old_version_code = f'versionCode={args.from_version}'
    assert prop.count(old_version) == 1 and prop.count(old_version_code) == 1
    prop = prop.replace(old_version, f'version=0.{args.version}').replace(old_version_code, f'versionCode={args.version}')
    description = '精简版；原厂 M3/M9；实况运镜已移除；底层不匹配时待适配；自动相机诊断日志位于Download。'
    assert prop.count(description) == 1
    prop = prop.replace(description, 'LocalOnly 本地成像版；原厂 M3/M9；不含二次增强适配；底层不匹配时待适配。')
    write_unlink(out / 'module.prop', prop.encode())
    write_unlink(out / 'README.md', make_readme(args.version).encode())
    (out / 'controls.zip').unlink()
    with zipfile.ZipFile(out / 'controls.zip', 'w', compression=zipfile.ZIP_DEFLATED) as controls:
        for path in sorted(out.glob('*.sh')):
            controls.write(path, path.name)
    make_manifest(out / 'install.sha256', [out / 'customize.sh', out / 'README.md'], out)
    excluded = {'runtime.sha256', 'install.sha256', 'README.md', 'payload.tar', 'payload.sha256'}
    make_manifest(out / 'runtime.sha256',
                  [p for p in out.rglob('*') if p.is_file() and p.name not in excluded and p.name != '.guard-proof'], out)
    proof_input = out.parent / '.local-only-guard-input'
    proof_input.write_bytes(b'LCIDX1\n' + (out / 'runtime.sha256').read_bytes())
    write_unlink(out / '.guard-proof', b'')
    subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(REPO / 'sh/.leica-signing/private.pem'),
                    '-out', str(out / '.guard-proof'), str(proof_input)], check=True)
    subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(REPO / 'sh/.leica-signing/public.der'),
                    '-keyform', 'DER', '-signature', str(out / '.guard-proof'), str(proof_input)], check=True)
    proof_input.unlink()
    assert digest(out / 'payload.tar') == digest(old / 'payload.tar')
    assert (out / 'payload.sha256').read_bytes() == (old / 'payload.sha256').read_bytes()
    if transition == (225, 225):
        assert digest(out / 'profiles/pandora-os4020/scripts/native.js') == FULL225_NATIVE_SHA256
    print(out)


if __name__ == '__main__':
    main()
