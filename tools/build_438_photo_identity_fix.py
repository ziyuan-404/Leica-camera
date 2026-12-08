"""Apply the current camera's JPEG and DNG EXIF fixes to Build 454."""

import argparse
import io
from pathlib import Path
import tempfile
from zipfile import ZipFile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from build_437_os4080 import digest, replace_once
from build_438_local import ADAPTER_SIGNER, REPO, TOOLS, WORKSPACE, run, update_manifest, verify_apk
from build_438_menu_fix import BAKSMALI, SMALI_TOOLS
from build_438_os4080 import compile_adapter
from build_test import raw_copy


BASE = REPO / 'dist/Leica-camera-0.438-build454-KernelSU.zip'
BUILD = 456
OUTPUT = BASE.with_name(f'Leica-camera-0.438-build{BUILD}-KernelSU.zip')
OLD_ADAPTER = 'Leica-camera-0.438-build453.apk'
ADAPTER = f'Leica-camera-0.438-build{BUILD}.apk'
PACKAGE_PATH = Path('com/kobbin/leicaflavor')
PACKAGE_NAME = 'com.kobbin.leicaflavor'


def patch_dex(original, work):
    api = REPO / 'build/438'
    compile_adapter(work, api / 'api-82.jar', api / 'api.jar')
    updated = work / 'updated'
    baseline = work / 'baseline'
    run(*BAKSMALI, '-o', updated, work / 'classes.dex')
    run(*BAKSMALI, '-o', baseline, original)
    for path in (baseline / PACKAGE_PATH).glob('DisplayIdentity*.smali'):
        path.unlink()
    for name in ('DisplayIdentity', 'RawPhotoExif'):
        for path in (updated / PACKAGE_PATH).glob(f'{name}*.smali'):
            (baseline / PACKAGE_PATH / path.name).write_bytes(path.read_bytes())
    entry = baseline / PACKAGE_PATH / 'UltraCameraCompatibility.smali'
    marker = (b'    invoke-static {p0}, Lcom/kobbin/leicaflavor/UltraCameraCompatibility;'
              b'->installWatermarkIdentity(Ljava/lang/ClassLoader;)V')
    photo_hook = (b'    invoke-static {p0}, Lcom/kobbin/leicaflavor/DisplayIdentity;'
                  b'->installCurrentPhotoIdentity(Ljava/lang/ClassLoader;)V')
    raw_hook = (b'    invoke-static {p0}, Lcom/kobbin/leicaflavor/RawPhotoExif;'
                b'->install(Ljava/lang/ClassLoader;)V')
    entry.write_bytes(replace_once(entry.read_bytes(), marker, b'\n\n'.join((marker, photo_hook, raw_hook))))
    dex = work / 'patched.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', dex, baseline)
    return dex.read_bytes()


def sign_adapter(original, work, build, updates):
    unsigned, aligned, signed = [work / f'{name}-{build}.apk' for name in ('unsigned', 'aligned', 'signed')]
    with ZipFile(original) as old, ZipFile(unsigned, 'w') as new:
        for member in old.infolist():
            name = member.filename
            if name.startswith('META-INF/ANDROIDD.') or name == 'META-INF/MANIFEST.MF':
                continue
            data = updates[name] if name in updates else old.read(member)
            new.writestr(member, data)
    run(TOOLS / 'zipalign.exe', '-f', '4', unsigned, aligned)
    run('java', '-jar', TOOLS / 'lib/apksigner.jar', 'sign', '--ks', WORKSPACE / 'signing/debug.keystore',
        '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', signed, aligned)
    verify_apk(signed, PACKAGE_NAME, build, ADAPTER_SIGNER)
    return signed.read_bytes()


def verified_base(base, adapter, work, build):
    key = serialization.load_pem_private_key((WORKSPACE / 'signing/private.pem').read_bytes(), None)
    prefix = b'LCIDX1\n'
    runtime_index = base.read('runtime.sha256')
    key.public_key().verify(base.read('.guard-proof'), prefix + runtime_index, ec.ECDSA(hashes.SHA256()))
    original = work / adapter
    original.write_bytes(base.read(adapter))
    if f'{digest(original.read_bytes())}  {adapter}\n'.encode() not in runtime_index:
        raise ValueError(f'Unexpected base adapter: {adapter}')
    verify_apk(original, PACKAGE_NAME, build, ADAPTER_SIGNER)
    return original, key


def write_module_update(base, work, key, changes, previous_adapter, adapter, output):
    controls = io.BytesIO()
    with ZipFile(io.BytesIO(base.read('controls.zip'))) as old, ZipFile(controls, 'w') as new:
        for member in old.infolist():
            new.writestr(member, changes.get(member.filename, old.read(member)))
    changes['controls.zip'] = controls.getvalue()
    digests = {name: digest(data) for name, data in changes.items()}
    for index in ('install.sha256', 'runtime.sha256'):
        rows = []
        for row in base.read(index).decode().splitlines():
            original_digest, name = row.split('  ', 1)
            name = adapter if name == previous_adapter else name
            rows.append(f'{digests.get(name, original_digest)}  {name}\n')
        changes[index] = ''.join(rows).encode()
    changes['.guard-proof'] = key.sign(b'LCIDX1\n' + changes['runtime.sha256'], ec.ECDSA(hashes.SHA256()))
    draft = work / output.name
    with ZipFile(draft, 'w') as result:
        for member in base.infolist():
            name = adapter if member.filename == previous_adapter else member.filename
            if name in changes:
                result.writestr(name, changes[name], compress_type=member.compress_type)
            else:
                raw_copy(base, result, member)
    draft.replace(output)


def package(base, work, test_adapter):
    original, key = verified_base(base, OLD_ADAPTER, work, 453)
    dex = patch_dex(original, work)
    with ZipFile(original) as apk:
        manifest = update_manifest(apk.read('AndroidManifest.xml'), version_name='0.438', build=BUILD,
                                   previous_build=453, previous_version='0.438')
    changes = {
        ADAPTER: sign_adapter(original, work, BUILD, {'classes.dex': dex, 'AndroidManifest.xml': manifest}),
        'module.prop': replace_once(base.read('module.prop'), b'versionCode=454\n', f'versionCode={BUILD}\n'.encode()),
        'customize.sh': base.read('customize.sh').replace(OLD_ADAPTER.encode(), ADAPTER.encode()),
        'README.md': base.read('README.md') + (
            f'\nBuild {BUILD} 同步 JPEG 的显示机型，为 RAW 和 Ultra RAW 补充 EXIF 拍摄参数目录。\n'
        ).encode(),
    }
    write_module_update(base, work, key, changes, OLD_ADAPTER, ADAPTER, OUTPUT)
    if test_adapter is not None:
        # Use the release dex with the baseline version for a reversible device test.
        test_adapter.write_bytes(sign_adapter(original, work, 453, {'classes.dex': dex}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--test-adapter', type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='438-photo-identity-', dir=REPO / 'build') as directory:
        with ZipFile(BASE) as base:
            package(base, Path(directory), options.test_adapter)
    print(OUTPUT)
