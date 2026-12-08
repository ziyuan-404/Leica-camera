"""Build the local KernelSU APK upgrade on the signed 437 runtime."""
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from build_test import raw_copy


REPO = Path(__file__).resolve().parents[1]
WORKSPACE = REPO.parent
ARTIFACTS = WORKSPACE / 'artifacts'
BASE = ARTIFACTS / 'ksu-tests/Leica-camera-0.437-build437-Stock-Preview-Switch-Fix-KernelSU.zip'
VERSION = 449
OUTPUT = REPO / f'dist/Leica-camera-0.{VERSION}-build{VERSION}-Compatibility-KernelSU.zip'
SOURCE = REPO / 'work/release437-source/app-src'
SDK = Path(os.environ.get('ANDROID_SDK_ROOT', WORKSPACE.parent / 'rear screen/android-sdk'))
TOOLS = SDK / 'build-tools/37.0.0'
ANDROID = SDK / 'platforms/android-37.0/android.jar'
BUILT = REPO / 'work/lens-switch437/build'
OLD_ADAPTER = 'Leica-camera-0.437-build437.apk'
ADAPTER = f'Leica-camera-0.{VERSION}-build{VERSION}.apk'
FIRMWARE_SIGNER = 'c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025'
ADAPTER_SIGNER = 'f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
APK_INPUTS = {
    'original-camera.apk': ('*17Ultra_6.7.000500.0.apk', 'com.android.camera', 670005000),
    'original-editor.apk': ('*210994314.apk', 'com.miui.mediaeditor', 210994314),
    'original-gallery.apk': ('*5.4.3.10*cn17u.apk', 'com.miui.gallery', 5040310),
}


def run(*args, capture=False):
    return subprocess.run(list(map(str, args)), check=True, text=True, capture_output=capture,
                          encoding='utf-8', errors='replace').stdout


def file_digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_apk(path, package, code, signer):
    badges = run(TOOLS / 'aapt2.exe', 'dump', 'badging', path, capture=True)
    if f"name='{package}' versionCode='{code}'" not in badges:
        raise ValueError(f'Unexpected APK package or version: {path.name}')
    result = run('java', '-jar', TOOLS / 'lib/apksigner.jar', 'verify', '--print-certs', path, capture=True)
    if f'certificate SHA-256 digest: {signer}' not in result:
        raise ValueError(f'Unexpected APK signer: {path.name}')


def update_manifest(original, *, version_name=f'0.{VERSION}', build=VERSION, previous_build=437,
                    previous_version='0.437'):
    manifest = bytearray(original)
    if manifest.count(previous_version.encode()) == 1:
        manifest = manifest.replace(previous_version.encode(), version_name.encode())
    elif manifest.count(previous_version.encode('utf-16le')) == 1:
        manifest = manifest.replace(previous_version.encode('utf-16le'), version_name.encode('utf-16le'))
    else:
        raise ValueError('Adapter versionName not found')
    resource_ids = []
    cursor = 8
    while cursor < len(manifest):
        kind, header, length = struct.unpack_from('<HHI', manifest, cursor)
        if kind == 0x0180:
            resource_ids = list(struct.unpack_from(f'<{(length - header) // 4}I', manifest, cursor + header))
        if kind == 0x0102:
            first, size, count = struct.unpack_from('<HHH', manifest, cursor + header + 8)
            offset = cursor + header + first
            for index in range(count):
                attribute = offset + index * size
                name = struct.unpack_from('<I', manifest, attribute + 4)[0]
                if name < len(resource_ids) and resource_ids[name] == 0x0101021b:
                    if struct.unpack_from('<I', manifest, attribute + 16)[0] != previous_build:
                        raise ValueError('Unexpected adapter versionCode')
                    struct.pack_into('<I', manifest, attribute + 16, build)
                    return bytes(manifest)
            break
        cursor += length
    raise ValueError('Adapter versionCode not found')


def build_picker_resources(temp):
    donor, = (ARTIFACTS / 'apk-inputs').glob('*18Pro_6.8.002230.0.apk')
    tool = TOOLS / 'aapt2.exe'
    resources = run(tool, 'dump', 'resources', donor, capture=True)
    # r2.B uses the native M10R description and Y6.m supplies the original photo.
    names = {'0x7f140923': 'm10r_name'}
    values = {}
    name = None
    for line in resources.splitlines():
        header = re.match(r'\s*resource (0x[0-9a-f]+) ', line)
        if header:
            name = names.get(header.group(1))
        elif name:
            entry = re.fullmatch(r'\s*\(([A-Za-z0-9+\-]*)\) "(.*)"', line)
            if entry:
                values.setdefault(entry.group(1), {})[name] = entry.group(2)
    if values.get('', {}).keys() != set(names.values()) or values.get('zh-rCN', {}).keys() != set(names.values()):
        raise ValueError('Missing original M10R picker translations')
    root = temp / 'picker'
    for locale, strings in values.items():
        folder = root / 'res' / (f'values-{locale}' if locale else 'values')
        folder.mkdir(parents=True)
        document = ET.Element('resources')
        for key, value in strings.items():
            escaped = value.replace('\\', '\\\\').replace('"', '\\"')
            ET.SubElement(document, 'string', name=key).text = f'"{escaped}"'
        ET.ElementTree(document).write(folder / 'strings.xml', encoding='utf-8')
    drawable = root / 'res/drawable-xhdpi'
    drawable.mkdir()
    with zipfile.ZipFile(donor) as original:
        assets = {
            'm10r_photo': 'Ch_',
            'm10r_icon': 'ZO3', 'm10r_example': 'rtc', 'm10r_label_icon': 'U1E',
            'm3_icon': 'Pnb', 'm3_example': '-Jb', 'm3_label_icon': 'NT3',
            'm9_icon': '2q5', 'm9_example': 'UEi', 'm9_label_icon': 'Cf9',
        }
        for asset, entry in assets.items():
            (drawable / f'{asset}.webp').write_bytes(original.read(f'res/{entry}.webp'))
    manifest = root / 'AndroidManifest.xml'
    manifest.write_text('<manifest package="com.kobbin.leica.picker"><application/></manifest>', encoding='utf-8')
    flat = root / 'compiled.zip'
    run(tool, 'compile', '--dir', root / 'res', '-o', flat)
    apk = root / 'm10r.apk'
    run(tool, 'link', '-I', ANDROID, '--manifest', manifest, '--package-id', '0x6e',
        '--allow-reserved-package-id', '--min-sdk-version', '30', '-o', apk, flat)
    return apk


def build_adapter(base, temp):
    changed = ('LeicaFlavor', 'P', 'DisplayIdentity', 'EditorLeicaIdentity', 'CameraStartup', 'M10RDeviceSupport',
               'UltraCameraCompatibility', 'UltraPickerResources')
    classes = temp / 'classes'
    shutil.copytree(BUILT / 'classes', classes)
    package = classes / 'com/kobbin/leicaflavor'
    for name in changed:
        for path in package.glob(name + '*.class'):
            if path.stem == name or path.stem.startswith(name + '$'):
                path.unlink()
    sources = []
    for name in changed:
        source = temp / (name + '.java')
        source.write_text((SOURCE / source.name).read_text(encoding='utf-8').replace(
            'de.robv.android.xposed.', 'com.kobbin.leicaflavor.compat.'), encoding='utf-8')
        sources.append(source)
    cp = os.pathsep.join(map(str, [ANDROID, classes, BUILT / 'modern-api.jar']))
    run('javac', '--release', '17', '-encoding', 'UTF-8', '-cp', cp, '-d', classes, *sources)
    jar = temp / 'classes.jar'
    run('jar', 'cf', jar, '-C', classes, '.')
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29',
        '--lib', ANDROID, '--classpath', BUILT / 'modern-api.jar', '--output', temp, jar)
    supplied = temp / OLD_ADAPTER
    supplied.write_bytes(base.read(OLD_ADAPTER))
    unsigned = temp / 'unsigned.apk'
    with zipfile.ZipFile(supplied) as original, zipfile.ZipFile(unsigned, 'w') as apk:
        for member in original.infolist():
            if member.filename == 'classes.dex' or member.filename.startswith('META-INF/ANDROIDD.') \
                    or member.filename == 'META-INF/MANIFEST.MF':
                continue
            content = original.read(member)
            if member.filename == 'AndroidManifest.xml':
                content = update_manifest(content)
            apk.writestr(member, content)
        apk.write(temp / 'classes.dex', 'classes.dex', compress_type=zipfile.ZIP_DEFLATED)
        apk.write(build_picker_resources(temp), 'assets/leica-picker/m10r.apk', compress_type=zipfile.ZIP_STORED)
    aligned = temp / 'aligned.apk'
    run(TOOLS / 'zipalign.exe', '-f', '4', unsigned, aligned)
    signed = temp / ADAPTER
    run('java', '-jar', TOOLS / 'lib/apksigner.jar', 'sign', '--ks', WORKSPACE / 'signing/debug.keystore',
        '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', signed, aligned)
    verify_apk(signed, 'com.kobbin.leicaflavor', VERSION, ADAPTER_SIGNER)
    run(TOOLS / 'zipalign.exe', '-c', '4', signed)
    return signed


def apk_inputs():
    payloads = {}
    for name, (pattern, package, version) in APK_INPUTS.items():
        path, = (ARTIFACTS / 'apk-inputs').glob(pattern)
        verify_apk(path, package, version, FIRMWARE_SIGNER)
        payloads[name] = path
    return payloads


def package(base, payloads, temp):
    key = serialization.load_pem_private_key((WORKSPACE / 'signing/private.pem').read_bytes(), None)
    index = base.read('runtime.sha256')
    key.public_key().verify(base.read('.guard-proof'), b'LCIDX1\n' + index, ec.ECDSA(hashes.SHA256()))
    changes = {}
    update_text = {
        'camera-install.sh': [('a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0',
                               file_digest(payloads['original-camera.apk'])),
                              ('  APK_INSTALL_OUTPUT=\n', '  local downgrade=-d\n  [ "${2:-}" != upgrade-only ] || downgrade=\n  APK_INSTALL_OUTPUT=\n'),
                              ('pm install -r -d --user 0', 'pm install -r $downgrade --user 0')],
        'editor-install.sh': [('92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07',
                               file_digest(payloads['original-editor.apk'])), ('210994048', '210994314')],
        'customize.sh': [(OLD_ADAPTER, ADAPTER), ('解压 Leica camera 0.437', f'解压 Leica camera 0.{VERSION}'),
                         ('. "$MODPATH/editor-install.sh"',
                          'if ! install_apk "$MODPATH/original-gallery.apk" upgrade-only; then\n'
                          '  case "$APK_INSTALL_OUTPUT" in\n'
                          '    *INSTALL_FAILED_VERSION_DOWNGRADE*) ui_print \'- 保留已安装的更高版本相册\';;\n'
                          '    *) abort \'Gallery installation failed\';;\n  esac\nfi\n'
                          '. "$MODPATH/editor-install.sh"')],
        'service.sh': [('ready:$target:0.437', f'ready:$target:0.{VERSION}')],
        'module.prop': [('version=0.437', f'version=0.{VERSION}'), ('versionCode=437', f'versionCode={VERSION}'),
                        ('description=四机 16 套 Camera ABI 配置，长焦颜色和安装诊断测试。',
                         'description=小米 17 Pro Max OS4.0.8.0 徕卡一瞬与 M10R 适配。')],
    }
    module_source = SOURCE.parent / 'module-source'
    for name in set(update_text) | {'platform.sh', 'session.sh'}:
        content = ((module_source / name).read_text(encoding='utf-8')
                   if name in {'customize.sh', 'platform.sh', 'service.sh', 'session.sh'}
                   else base.read(name).decode('utf-8'))
        replacements = update_text.get(name, ())
        for before, after in replacements:
            if before not in content:
                raise ValueError(f'Base package does not contain expected text in {name}: {before}')
            content = content.replace(before, after)
        changes[name] = content.encode('utf-8')

    controls = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base.read('controls.zip'))) as source, zipfile.ZipFile(controls, 'w') as output:
        for member in source.infolist():
            content = changes[member.filename] if member.filename in changes else source.read(member)
            output.writestr(member, content)
    changes['controls.zip'] = controls.getvalue()

    profile = REPO / 'build/449/popsicle-os4080'
    if not (profile / 'core.sha256').is_file():
        raise ValueError('Run prepare_popsicle_4080.py before packaging the OS4.0.8.0 profile')
    profile_files = {
        f'profiles/{profile.name}/{path.relative_to(profile).as_posix()}': path
        for path in sorted(profile.rglob('*')) if path.is_file()
    }
    digests = {name: file_digest(path) for name, path in payloads.items()}
    digests.update({name: hashlib.sha256(content).hexdigest() for name, content in changes.items()})
    for name in ('runtime.sha256', 'install.sha256'):
        rows = []
        for line in base.read(name).decode().splitlines():
            digest, path = line.split('  ', 1)
            path = ADAPTER if path == OLD_ADAPTER else path
            rows.append(f'{digests.get(path, digest)}  {path}\n')
        if name == 'runtime.sha256':
            rows.append(f'{digests["original-gallery.apk"]}  original-gallery.apk\n')
            rows.extend(f'{file_digest(path)}  {relative}\n' for relative, path in profile_files.items())
        changes[name] = ''.join(rows).encode()
    changes['.guard-proof'] = key.sign(b'LCIDX1\n' + changes['runtime.sha256'], ec.ECDSA(hashes.SHA256()))

    draft = temp / OUTPUT.name
    with zipfile.ZipFile(draft, 'w', compression=zipfile.ZIP_STORED) as output:
        for member in base.infolist():
            name = ADAPTER if member.filename == OLD_ADAPTER else member.filename
            if name in payloads:
                output.write(payloads[name], name)
            elif name in changes:
                output.writestr(member, changes[name])
            else:
                raw_copy(base, output, member)
        output.write(payloads['original-gallery.apk'], 'original-gallery.apk')
        for name, path in profile_files.items():
            output.write(path, name, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(draft) as check:
        for name in ('runtime.sha256', 'install.sha256', 'payload.sha256'):
            for row in check.read(name).decode().splitlines():
                expected, path = row.split('  ', 1)
                with check.open(path) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                        raise ValueError(f'Module member differs from {name}: {path}')
    draft.replace(OUTPUT)


def main():
    payloads = apk_inputs()
    OUTPUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f'build{VERSION}-', dir=REPO / 'build') as staging, zipfile.ZipFile(BASE) as base:
        temp = Path(staging)
        payloads[ADAPTER] = build_adapter(base, temp)
        package(base, payloads, temp)
    print(OUTPUT)


if __name__ == '__main__':
    main()
