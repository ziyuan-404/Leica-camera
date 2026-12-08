"""Rebuild the 0.438 menu fix from the exact Build 452 module."""

import io
from pathlib import Path
import tempfile
from zipfile import ZipFile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from build_437_os4080 import digest, replace_once
from build_438_local import ADAPTER_SIGNER, ANDROID, REPO, SOURCE, TOOLS, WORKSPACE, run, update_manifest, verify_apk
from build_test import raw_copy


BASE = REPO / 'dist/Leica-camera-0.438-build452-KernelSU.zip'
OUTPUT = BASE.with_name('Leica-camera-0.438-build453-KernelSU.zip')
OLD_ADAPTER = 'Leica-camera-0.438-build452.apk'
ADAPTER = 'Leica-camera-0.438-build453.apk'
CLASS = 'UltraCameraMenu'
SMALI_TOOLS = REPO / 'build/437-os4080/smali-tools/*'
BAKSMALI = ('java', '-cp', SMALI_TOOLS, 'org.jf.baksmali.Main', 'disassemble', '-a', '34')


def build_adapter(blob, work):
    original = work / OLD_ADAPTER
    original.write_bytes(blob)
    verify_apk(original, 'com.kobbin.leicaflavor', 452, ADAPTER_SIGNER)

    classes = work / 'classes'
    classes.mkdir()
    api = REPO / 'build/438/api-82.jar'
    run('javac', '--release', '17', '-cp', f'{ANDROID};{api}', '-d', classes, SOURCE / f'{CLASS}.java')
    jar = work / 'menu.jar'
    run('jar', 'cf', jar, '-C', classes, '.')
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29',
        '--lib', ANDROID, '--classpath', api, '--output', work, jar)
    updated = work / 'menu'
    baseline = work / 'baseline'
    run(*BAKSMALI, '-o', updated, work / 'classes.dex')
    run(*BAKSMALI, '-o', baseline, original)
    package_path = Path('com/kobbin/leicaflavor')
    for path in (baseline / package_path).glob(f'{CLASS}*.smali'):
        path.unlink()
    for path in (updated / package_path).glob(f'{CLASS}*.smali'):
        # Build 452 routes the legacy hook API through the adapter's compatibility bridge.
        source = path.read_text(encoding='utf-8').replace('Lde/robv/android/xposed/',
                                                           'Lcom/kobbin/leicaflavor/compat/')
        (baseline / package_path / path.name).write_text(source, encoding='utf-8', newline='\n')
    dex = work / 'patched.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', dex, baseline)

    unsigned = work / 'unsigned.apk'
    with ZipFile(original) as old, ZipFile(unsigned, 'w') as new:
        for member in old.infolist():
            name = member.filename
            if name.startswith('META-INF/ANDROIDD.') or name == 'META-INF/MANIFEST.MF':
                continue
            data = old.read(member)
            if name == 'AndroidManifest.xml':
                data = update_manifest(data, version_name='0.438', build=453, previous_build=452,
                                       previous_version='0.438')
            elif name == 'classes.dex':
                data = dex.read_bytes()
            new.writestr(member, data)
    aligned = work / 'aligned.apk'
    signed = work / ADAPTER
    run(TOOLS / 'zipalign.exe', '-f', '4', unsigned, aligned)
    run('java', '-jar', TOOLS / 'lib/apksigner.jar', 'sign', '--ks', WORKSPACE / 'signing/debug.keystore',
        '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', signed, aligned)
    verify_apk(signed, 'com.kobbin.leicaflavor', 453, ADAPTER_SIGNER)
    return signed.read_bytes()


def package(base, work):
    key = serialization.load_pem_private_key((WORKSPACE / 'signing/private.pem').read_bytes(), None)
    signature_prefix = b'LCIDX1\n'
    key.public_key().verify(base.read('.guard-proof'), signature_prefix + base.read('runtime.sha256'),
                            ec.ECDSA(hashes.SHA256()))
    original_adapter = base.read(OLD_ADAPTER)
    if f'{digest(original_adapter)}  {OLD_ADAPTER}\n'.encode() not in base.read('runtime.sha256'):
        raise ValueError('Build 452 adapter differs from its signed index')
    changes = {
        ADAPTER: build_adapter(original_adapter, work),
        'module.prop': replace_once(base.read('module.prop'), b'versionCode=452\n', b'versionCode=453\n'),
        'customize.sh': base.read('customize.sh').replace(OLD_ADAPTER.encode(), ADAPTER.encode()),
        'README.md': base.read('README.md') + '\nBuild 453 移除移植层额外插入的录像万物追焦项，修复下拉菜单闪退。\n'.encode(),
    }
    controls = io.BytesIO()
    with ZipFile(io.BytesIO(base.read('controls.zip'))) as old, ZipFile(controls, 'w') as new:
        for member in old.infolist():
            new.writestr(member, changes.get(member.filename, old.read(member)))
    changes['controls.zip'] = controls.getvalue()
    checks = {name: digest(data) for name, data in changes.items()}
    for name in ('install.sha256', 'runtime.sha256'):
        rows = []
        for row in base.read(name).decode().splitlines():
            original, member = row.split('  ', 1)
            member = ADAPTER if member == OLD_ADAPTER else member
            rows.append(f'{checks.get(member, original)}  {member}\n')
        changes[name] = ''.join(rows).encode()
    changes['.guard-proof'] = key.sign(signature_prefix + changes['runtime.sha256'], ec.ECDSA(hashes.SHA256()))

    draft = work / OUTPUT.name
    with ZipFile(draft, 'w') as result:
        for member in base.infolist():
            name = ADAPTER if member.filename == OLD_ADAPTER else member.filename
            if name in changes:
                result.writestr(name if name == ADAPTER else member, changes[name], compress_type=member.compress_type)
            else:
                raw_copy(base, result, member)
    draft.replace(OUTPUT)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='438-menu-fix-', dir=REPO / 'build') as directory, ZipFile(BASE) as base:
        package(base, Path(directory))
    print(OUTPUT)
