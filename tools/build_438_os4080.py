"""Upgrade the camera and editor in the original 0.437 OS4.0.8.0 port."""

import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from build_437_os4080 import ADAPTER as OLD_ADAPTER, OUTPUT as BASE, replace_once
from build_438_local import (ADAPTER_SIGNER, ANDROID, APK_INPUTS, ARTIFACTS, FIRMWARE_SIGNER,
                             REPO, SOURCE, TOOLS, WORKSPACE, build_picker_resources, file_digest,
                             run, update_manifest, verify_apk)
from build_test import raw_copy


BASE_COMMIT = 'cb2505874f5172df40414aba494e048d501525a2'
VERSION = '0.438'
BUILD = 452
ADAPTER = f'Leica-camera-{VERSION}-build{BUILD}.apk'
OUTPUT = REPO / 'dist' / f'Leica-camera-{VERSION}-build{BUILD}-KernelSU.zip'
UPGRADED = {
    'original-camera.apk': ('a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0',
                            '0a107a3467f42428958b90b90dba792961b03e760d883c6b1ce28b7c6a527dc2'),
    'original-editor.apk': ('92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07',
                            '2d69d3d7c736d4fa7425ec6802d7c198148d257e286360c7a7a5839668c8a86e'),
}
UPDATED_JAVA = {'DisplayIdentity.java', 'EditorLeicaIdentity.java', 'EditorTaskHistory.java',
                'GalleryMomentEntry.java', 'LeicaFlavor.java', 'M10RDeviceSupport.java',
                'M10REditorLabel.java', 'M9NeutralPostprocess.java', 'P.java',
                'PortraitCompatibility.java'}
ADDED_JAVA = {'UltraCameraCompatibility.java', 'UltraCameraMenu.java', 'UltraPickerResources.java', 'RawPhotoExif.java'}


def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args])


def compile_adapter(work, legacy_api, modern_api):
    source_path = SOURCE.relative_to(REPO).as_posix()
    tracked = git('ls-tree', '-r', '--name-only', BASE_COMMIT, source_path).decode().splitlines()
    sources = {Path(path).relative_to(source_path).as_posix(): git('show', f'{BASE_COMMIT}:{path}')
               for path in tracked if path.endswith('.java') and Path(path).relative_to(source_path).parts[0] != 'tests'}
    if not UPDATED_JAVA <= sources.keys():
        raise ValueError('Patch list does not match the original sources')
    for name in UPDATED_JAVA | ADDED_JAVA:
        sources[name] = (SOURCE / name).read_bytes()
    license_source = SOURCE.parent.relative_to(REPO) / 'build-recipes/generated/MomentLicenseKey.java'
    sources[license_source.name] = git('show', f'{BASE_COMMIT}:{license_source.as_posix()}')
    ready = []
    for name, data in sources.items():
        path = work / 'src' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not name.startswith('compat/') and name not in {'LegacyEntry.java', 'ModernEntry.java'}:
            data = data.replace(b'de.robv.android.xposed.', b'com.kobbin.leicaflavor.compat.')
        path.write_bytes(data)
        ready.append(path)
    classes = work / 'classes'
    classes.mkdir()
    cp = os.pathsep.join(map(str, [ANDROID, legacy_api, modern_api]))
    run('javac', '--release', '17', '-encoding', 'UTF-8', '-cp', cp, '-d', classes, *sorted(ready))
    jar = work / 'classes.jar'
    run('jar', 'cf', jar, '-C', classes, '.')
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29',
        '--lib', ANDROID, '--classpath', legacy_api, '--classpath', modern_api, '--output', work, jar)


def build_adapter(base, work, legacy_api, modern_api):
    compile_adapter(work, legacy_api, modern_api)
    unsigned = work / 'unsigned.apk'
    picker = build_picker_resources(work)
    with zipfile.ZipFile(io.BytesIO(base.read(OLD_ADAPTER))) as original, zipfile.ZipFile(unsigned, 'w') as apk:
        for info in original.infolist():
            name = info.filename
            if name == 'classes.dex' or name.startswith('META-INF/ANDROIDD.') or name == 'META-INF/MANIFEST.MF':
                continue
            content = original.read(info)
            if name == 'AndroidManifest.xml':
                content = update_manifest(content, version_name=VERSION, build=BUILD, previous_build=450)
            apk.writestr(info, content)
        apk.write(work / 'classes.dex', 'classes.dex', compress_type=zipfile.ZIP_DEFLATED)
        apk.write(picker, 'assets/leica-picker/m10r.apk', compress_type=zipfile.ZIP_STORED)
    aligned = work / 'aligned.apk'
    run(TOOLS / 'zipalign.exe', '-f', '4', unsigned, aligned)
    signed = work / ADAPTER
    run('java', '-jar', TOOLS / 'lib/apksigner.jar', 'sign', '--ks', WORKSPACE / 'signing/debug.keystore',
        '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', signed, aligned)
    verify_apk(signed, 'com.kobbin.leicaflavor', BUILD, ADAPTER_SIGNER)
    run(TOOLS / 'zipalign.exe', '-c', '4', signed)
    return signed


def package(base, work, legacy_api, modern_api, pandora_profile):
    key = serialization.load_pem_private_key((WORKSPACE / 'signing/private.pem').read_bytes(), None)
    key.public_key().verify(base.read('.guard-proof'), b'LCIDX1\n' + base.read('runtime.sha256'),
                            ec.ECDSA(hashes.SHA256()))
    payloads = {}
    for name, (before, after) in UPGRADED.items():
        pattern, app, version = APK_INPUTS[name]
        apk, = (ARTIFACTS / 'apk-inputs').glob(pattern)
        verify_apk(apk, app, version, FIRMWARE_SIGNER)
        if hashlib.sha256(base.read(name)).hexdigest() != before or file_digest(apk) != after:
            raise ValueError(f'Unexpected APK content: {name}')
        payloads[name] = apk
    payloads[ADAPTER] = build_adapter(base, work, legacy_api, modern_api)
    replacements = {
        'camera-install.sh': [(UPGRADED['original-camera.apk'][0], UPGRADED['original-camera.apk'][1])],
        'editor-install.sh': [UPGRADED['original-editor.apk']],
        'customize.sh': [('解压 Leica camera 0.437', '解压 Leica camera 0.438')],
        'service.sh': [('ready:$target:0.437-os4080', 'ready:$target:0.438')],
        'module.prop': [('version=0.437-os4080\n', f'version={VERSION}\n'),
                        ('versionCode=450\n', f'versionCode={BUILD}\n')],
    }
    changes = {name: (SOURCE.parent / 'module-source' / name).read_bytes().replace(b'\r\n', b'\n')
               for name in ('camera-install.sh', 'uninstall.sh')}
    for name, edits in replacements.items():
        content = changes.get(name, base.read(name)).replace(b'\r\n', b'\n')
        for before, after in edits:
            content = replace_once(content, before.encode(), after.encode())
        changes[name] = content
    for name, before, after in (('editor-install.sh', b'210994048', b'210994314'),
                                ('customize.sh', OLD_ADAPTER.encode(), ADAPTER.encode())):
        if changes[name].count(before) != 2:
            raise ValueError(f'Expected both installation paths in {name}')
        changes[name] = changes[name].replace(before, after)
    customize = changes['customize.sh'].decode()
    start = customize.index('if ! camera_abi_supported; then\n')
    stop = customize.index('ui_print "- 已验证的相机底层配置', start)
    changes['customize.sh'] = (customize[:start] + '''if ! camera_abi_supported; then
  ui_print "- 机型：$(getprop ro.product.device) / $(getprop ro.build.version.incremental)"
  [ -z "$CAMERA_CORE_SHA" ] || ui_print "- 原厂相机核心 SHA-256：$CAMERA_CORE_SHA"
  tail -n 20 "$ABI_REPORT" >&2
  abort "相机适配检查失败：$ABI_REASON。现有相机保留，请保存完整安装日志"
fi
''' + customize[stop:]).encode()
    platform = base.read('platform.sh')
    changes['platform.sh'] = replace_once(platform,
        b'  view=$MODDIR/.stock-odm-view\n  echo \'STAGE: stock-view mkdir\' >> "$ABI_REPORT"\n'
        b'  if ! mkdir -p "$view" 2>> "$ABI_REPORT"; then',
        b'  echo \'STAGE: stock-view mkdir\' >> "$ABI_REPORT"\n'
        b'  if ! view=$(mktemp -d "$MODDIR/.stock-odm-view.XXXXXX" 2>> "$ABI_REPORT"); then')
    changes['post-fs-data.sh'] = replace_once(base.read('post-fs-data.sh'),
        b'camera_clear_preload_cache || exit 1',
        b'camera_clear_preload_cache || { umount "$target"; exit 1; }')
    changes['service.sh'] = replace_once(changes['service.sh'],
        b'. "$MODDIR/editor-install.sh"\nif editor_prepare; then',
        b'. "$MODDIR/editor-install.sh"\nrm -f "$MODDIR/editor-state.log"\nif editor_prepare; then')
    changes['service.sh'] = replace_once(changes['service.sh'],
        b'private_harbo_split_profile() {',
        '''if [ -f "$MODDIR/editor-state.log" ] && grep -Eq '^LSPOSED_(MODULE_ENABLED=[0-]|CAMERA_SCOPE=false)' "$MODDIR/editor-state.log" &&
   ! grep -q '^LSPOSED_SCOPE_QUERY_UNAVAILABLE=' "$MODDIR/editor-state.log"; then
  echo 'pending:lsposed-camera-scope' > "$RUNDIR/status"
  echo '相机作用域未启用；在 LSPosed 启用本模块和 com.android.camera 后重启'
  exit 0
fi
private_harbo_split_profile() {'''.encode())
    profile_files = {}
    if pandora_profile:
        if pandora_profile.name != 'pandora-os4080':
            raise ValueError('Expected the reviewed pandora-os4080 profile')
        core = (pandora_profile / 'core.sha256').read_text(encoding='utf-8').strip()
        if core != '546416f8e174d09d8f3309b3c599d81b78926bde7958686f26b04d69af7d37c3':
            raise ValueError('17 Pro profile does not match the diagnosed camera core')
        profile_files = {f'profiles/{pandora_profile.name}/{path.relative_to(pandora_profile).as_posix()}': path
                         for path in sorted(pandora_profile.rglob('*')) if path.is_file()}
        for name in ('service.sh', 'session.sh'):
            marker = b'"$MODDIR/profiles/pandora-os4060"|'
            changes[name] = replace_once(changes.get(name, base.read(name)), marker,
                                        marker + marker.replace(b'4060', b'4080'))
        marker = b'[ "$PROFILE_DIR" = "$MODDIR/profiles/pandora-os4060" ] || '
        changes['session.sh'] = replace_once(changes['session.sh'], marker, marker + marker.replace(b'4060', b'4080'))
    changes['README.md'] = base.read('README.md') + (
        '\n0.438 更新相机至 6.7.000500.0，更新相册编辑至 2.10.43.1.4。沿用 0.437 的 16 套配置'
        '和已验证的小米 17 Pro Max OS4.0.8.0.XPBCNXM 配置。'
        + ('新增小米 17 Pro OS4.0.8.0.XBLCNXM 固件候选，实机待测。' if pandora_profile else '')
        + '\n录像下拉菜单使用原生杜比视界及万物追焦动作，徕卡一瞬默认放到拍照右侧。'
          'ABI 检查失败会停止安装，卸载按实际生效的相机包恢复。\n').encode()
    controls = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base.read('controls.zip'))) as original, zipfile.ZipFile(controls, 'w') as result:
        for info in original.infolist():
            result.writestr(info, changes.get(info.filename, original.read(info)))
    changes['controls.zip'] = controls.getvalue()
    payloads.update(profile_files)
    digests = {name: file_digest(path) for name, path in payloads.items()}
    digests.update({name: hashlib.sha256(content).hexdigest() for name, content in changes.items()})
    for name in ('runtime.sha256', 'install.sha256'):
        rows = []
        for row in base.read(name).decode().splitlines():
            original, member = row.split('  ', 1)
            member = ADAPTER if member == OLD_ADAPTER else member
            rows.append(f'{digests.get(member, original)}  {member}\n')
        if name == 'runtime.sha256':
            rows.extend(f'{digests[member]}  {member}\n' for member in profile_files)
        changes[name] = ''.join(rows).encode()
    changes['.guard-proof'] = key.sign(b'LCIDX1\n' + changes['runtime.sha256'], ec.ECDSA(hashes.SHA256()))
    draft = work / OUTPUT.name
    with zipfile.ZipFile(draft, 'w') as result:
        for info in result.infolist():
            if info.filename.endswith(('.sh', '.prop', '.sha256', '.js', '.json', '.md')):
                if b'\r' in result.read(info.filename):
                    raise ValueError(f'CRLF line endings found in {info.filename}')
        with zipfile.ZipFile(io.BytesIO(result.read('controls.zip'))) as ctrl:
            for info in ctrl.infolist():
                if b'\r' in ctrl.read(info.filename):
                    raise ValueError(f'CRLF line endings found in controls.zip/{info.filename}')
        for info in base.infolist():
            name = ADAPTER if info.filename == OLD_ADAPTER else info.filename
            if name in payloads:
                result.write(payloads[name], name, compress_type=info.compress_type)
            elif name in changes:
                result.writestr(info, changes[name])
            else:
                raw_copy(base, result, info)
        for name, path in profile_files.items():
            result.write(path, name, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(draft) as result:
        key.public_key().verify(result.read('.guard-proof'), b'LCIDX1\n' + result.read('runtime.sha256'),
                                ec.ECDSA(hashes.SHA256()))
        for name in ('runtime.sha256', 'install.sha256', 'payload.sha256'):
            for row in result.read(name).decode().splitlines():
                expected, member = row.split('  ', 1)
                with result.open(member) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                        raise ValueError(f'Invalid {name} member: {member}')
        for info in result.infolist():
            if info.filename.endswith(('.sh', '.prop', '.sha256', '.js', '.json', '.md')):
                if b'\r' in result.read(info.filename):
                    raise ValueError(f'CRLF line endings found in {info.filename}')
        with zipfile.ZipFile(io.BytesIO(result.read('controls.zip'))) as ctrl:
            for info in ctrl.infolist():
                if b'\r' in ctrl.read(info.filename):
                    raise ValueError(f'CRLF line endings found in controls.zip/{info.filename}')
        for info in base.infolist():
            if info.filename != OLD_ADAPTER and info.filename not in changes and info.filename not in payloads:
                final = result.getinfo(info.filename)
                if (info.CRC, info.file_size) != (final.CRC, final.file_size):
                    raise ValueError(f'Original module member differs: {info.filename}')
    draft.replace(OUTPUT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-api', type=Path, required=True)
    parser.add_argument('--modern-api', type=Path, required=True)
    parser.add_argument('--pandora-profile', type=Path)
    args = parser.parse_args()
    if file_digest(BASE) != '67fd75ea513daa324b0f512617626cd53e5a1632d9357b3ca4e04bc5219eeaf6':
        raise ValueError('Expected the verified 0.437 OS4.0.8.0 compatibility package')
    with tempfile.TemporaryDirectory(prefix='438-os4080-', dir=REPO / 'build') as stage, zipfile.ZipFile(BASE) as base:
        package(base, Path(stage), args.legacy_api.resolve(), args.modern_api.resolve(), args.pandora_profile)
    print(OUTPUT)


if __name__ == '__main__':
    main()
