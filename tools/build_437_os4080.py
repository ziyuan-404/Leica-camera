"""Add OS4.0.8.0 support to the published 0.437 package."""
import hashlib
import io
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from build_438_local import ADAPTER_SIGNER, FIRMWARE_SIGNER, TOOLS, run, verify_apk
from build_test import raw_copy
from prepare_popsicle_4080 import REPO, make_profile

ROOT = REPO.parent
BASE = ROOT / 'artifacts/ksu-tests/Leica-camera-0.437-build437-Color-Video-Diagnostics-Test-KernelSU.zip'
BASE_SHA = '0e1dd7a5bb9194307c2e87ac2d891a0f9b6605f5da9855a58e97e28494dbbf51'
VERSION = '0.437-os4080'
BUILD = 450
ORIGINAL_ADAPTER = 'Leica-camera-0.437-build437.apk'
ADAPTER = f'Leica-camera-0.437-build{BUILD}.apk'
WORK = REPO / 'build/437-os4080'
OUTPUT = REPO / f'dist/Leica-camera-{VERSION}-build{BUILD}-KernelSU.zip'


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def replace_once(data, old, new):
    if data.count(old) != 1:
        raise ValueError(f'Original context differs: {old!r}')
    return data.replace(old, new, 1)


def manifest_build_code(raw):
    manifest = bytearray(raw)
    ids = ()
    pos = 8
    while pos < len(manifest):
        kind, header, length = struct.unpack_from('<HHI', manifest, pos)
        if kind == 0x0180:
            ids = struct.unpack_from(f'<{(length-header)//4}I', manifest, pos + header)
        if kind == 0x0102:
            first, size, count = struct.unpack_from('<HHH', manifest, pos + header + 8)
            for index in range(count):
                attr = pos + header + first + index * size
                name = struct.unpack_from('<I', manifest, attr + 4)[0]
                if name < len(ids) and ids[name] == 0x0101021b:
                    if struct.unpack_from('<I', manifest, attr + 16)[0] != 437:
                        raise ValueError('Unexpected 0.437 adapter build code')
                    struct.pack_into('<I', manifest, attr + 16, BUILD)
                    return bytes(manifest)
            break
        pos += length
    raise ValueError('Adapter build code not found')


def build_adapter(data, work):
    old = work / ORIGINAL_ADAPTER
    old.write_bytes(data)
    verify_apk(old, 'com.kobbin.leicaflavor', 437, ADAPTER_SIGNER)
    cp = WORK / 'smali-tools/*'
    baksmali = ('java', '-cp', cp, 'org.jf.baksmali.Main', 'disassemble', '-a', '34')
    old_dex = work / 'old-dex'
    run(*baksmali, '-o', old_dex, old)
    gate, = (p for p in old_dex.rglob('*.smali')
             if 'sys.leica_camera.m10r_ready' in p.read_text(encoding='utf-8'))
    before = gate.read_text(encoding='utf-8')
    # M10RDeviceSupport.detect() is inlined in the published adapter. Insert the
    # new profile after the original device/identity and older profile checks.
    after = replace_once(before, '    if-eqz v3, :cond_76\n\n    :cond_74',
        '''    if-nez v3, :cond_74

    const-string v3, "popsicle"

    invoke-virtual {v3, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v3

    if-eqz v3, :cond_76

    const-string v3, "popsicle-os4080"

    invoke-virtual {v3, v6}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v3

    if-eqz v3, :cond_76

    :cond_74''')
    gate.write_text(after, encoding='utf-8', newline='\n')
    dex = work / 'classes.dex'
    run('java', '-cp', cp, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', dex, old_dex)
    rebuilt = work / 'roundtrip-dex'
    run(*baksmali, '-o', rebuilt, dex)
    def classes(directory):
        return {p.read_text(encoding='utf-8').splitlines()[0]: p.read_text(encoding='utf-8')
                for p in directory.rglob('*.smali')}
    expected = classes(old_dex)
    actual = classes(rebuilt)
    owner = before.splitlines()[0]
    if actual.keys() != expected.keys() or any(actual[name] != spec
            for name, spec in expected.items() if name != owner):
        raise ValueError('Round trip changed a 0.437 class outside the M10R device gate')
    if actual[owner].count('const-string v3, "popsicle-os4080"') != 1:
        raise ValueError('Rebuilt adapter is missing the new M10R profile')

    unsigned = work / 'adapter-unsigned.apk'
    with zipfile.ZipFile(old) as original, zipfile.ZipFile(unsigned, 'w') as apk:
        for entry in original.infolist():
            name = entry.filename
            if name.startswith('META-INF/ANDROIDD.') or name == 'META-INF/MANIFEST.MF':
                continue
            content = original.read(entry)
            if name == 'AndroidManifest.xml':
                content = manifest_build_code(content)
            elif name == 'classes.dex':
                content = dex.read_bytes()
            apk.writestr(entry, content)
    aligned = work / 'adapter-aligned.apk'
    run(TOOLS / 'zipalign.exe', '-f', '4', unsigned, aligned)
    signed = work / ADAPTER
    run('java', '-jar', TOOLS / 'lib/apksigner.jar', 'sign', '--ks', ROOT / 'signing/debug.keystore',
        '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', signed, aligned)
    verify_apk(signed, 'com.kobbin.leicaflavor', BUILD, ADAPTER_SIGNER)
    with zipfile.ZipFile(old) as original, zipfile.ZipFile(signed) as final:
        for name in original.namelist():
            if (name not in ('classes.dex', 'AndroidManifest.xml', 'META-INF/MANIFEST.MF')
                    and not name.startswith('META-INF/ANDROIDD.')
                    and original.read(name) != final.read(name)):
                raise ValueError(f'0.437 adapter member changed: {name}')
    return signed.read_bytes()


def package(base, work, profiles):
    key = serialization.load_pem_private_key((ROOT / 'signing/private.pem').read_bytes(), None)
    original_index = base.read('runtime.sha256')
    key.public_key().verify(base.read('.guard-proof'), b'LCIDX1\n' + original_index, ec.ECDSA(hashes.SHA256()))
    updates = {ADAPTER: build_adapter(base.read(ORIGINAL_ADAPTER), work)}
    for name, app, code in (('original-camera.apk', 'com.android.camera', 660005705),
                            ('original-editor.apk', 'com.miui.mediaeditor', 210994048)):
        apk = work / name
        apk.write_bytes(base.read(name))
        verify_apk(apk, app, code, FIRMWARE_SIGNER)
    for name in ('service.sh', 'session.sh'):
        data = base.read(name)
        old = b'"$MODDIR/profiles/popsicle-os4060"|'
        prefix = b'"$MODDIR/profiles/popsicle-os4080"|'
        data = replace_once(data, old, old + prefix)
        if name == 'session.sh':
            data = replace_once(data, b'popsicle-os4060|myron-os4050', b'popsicle-os4060|popsicle-os4080|myron-os4050')
            needle = b'[ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os4060" ] || '
            data = replace_once(data, needle, needle + needle.replace(b'4060', b'4080'))
        else:
            data = replace_once(data, b'ready:$target:0.437', f'ready:$target:{VERSION}'.encode())
        updates[name] = data
    updates['customize.sh'] = base.read('customize.sh').replace(ORIGINAL_ADAPTER.encode(), ADAPTER.encode())
    updates['module.prop'] = (base.read('module.prop')
        .replace(b'version=0.437\n', f'version={VERSION}\n'.encode())
        .replace(b'versionCode=437\n', f'versionCode={BUILD}\n'.encode()))
    updates['README.md'] = base.read('README.md') + (
        '\n0.437 OS4.0.8.0 兼容版。保留原配相机和编辑器及已有配置，新增小米 17 Pro Max 的 '
        'OS4.0.8.0.XPBCNXM 配置。适配器仍显示 0.437，安装序号用于覆盖后续测试包。\n').encode()

    controls = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base.read('controls.zip'))) as old, zipfile.ZipFile(controls, 'w') as new:
        for member in old.infolist():
            new.writestr(member, updates.get(member.filename, old.read(member)))
    updates['controls.zip'] = controls.getvalue()
    additions = {}
    for profile in profiles:
        additions.update({f'profiles/{profile.name}/{p.relative_to(profile).as_posix()}': p.read_bytes()
                          for p in sorted(profile.rglob('*')) if p.is_file()})
    checks = {name: digest(content) for name, content in (updates | additions).items()}
    for name in ('install.sha256', 'runtime.sha256'):
        rows = []
        for row in base.read(name).decode().splitlines():
            original, member = row.split('  ', 1)
            member = ADAPTER if member == ORIGINAL_ADAPTER else member
            rows.append(f'{checks.get(member, original)}  {member}\n')
        if name == 'runtime.sha256':
            rows.extend(f'{checks[member]}  {member}\n' for member in additions)
        updates[name] = ''.join(rows).encode()
    updates['.guard-proof'] = key.sign(b'LCIDX1\n' + updates['runtime.sha256'], ec.ECDSA(hashes.SHA256()))
    draft = work / OUTPUT.name
    with zipfile.ZipFile(draft, 'w') as archive:
        for member in base.infolist():
            name = ADAPTER if member.filename == ORIGINAL_ADAPTER else member.filename
            if name in updates:
                archive.writestr(name if name == ADAPTER else member, updates[name],
                                 compress_type=member.compress_type)
            else:
                raw_copy(base, archive, member)
        for name, content in additions.items():
            archive.writestr(name, content, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(draft) as archive:
        key.public_key().verify(archive.read('.guard-proof'), b'LCIDX1\n' + archive.read('runtime.sha256'),
                                ec.ECDSA(hashes.SHA256()))
        for name in ('install.sha256', 'runtime.sha256', 'payload.sha256'):
            for row in archive.read(name).decode().splitlines():
                expected, member = row.split('  ', 1)
                with archive.open(member) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                        raise ValueError(f'Invalid {name} member: {member}')
        for member in archive.infolist():
            if member.filename in updates or member.filename in additions:
                continue
            old = base.getinfo(member.filename)
            if (member.CRC, member.file_size) != (old.CRC, old.file_size):
                raise ValueError(f'Untouched 0.437 member differs: {member.filename}')
    draft.replace(OUTPUT)


def main():
    subprocess.run(['java', '-version'], check=True, capture_output=True)
    with BASE.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != BASE_SHA:
            raise ValueError('Input is not the published 0.437 package')
    profile = WORK / 'profiles/popsicle-os4080'
    make_profile(BASE, profile)
    OUTPUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='bundle-', dir=WORK) as stage, zipfile.ZipFile(BASE) as base:
        package(base, Path(stage), [profile])
    print(OUTPUT)


if __name__ == '__main__':
    main()
