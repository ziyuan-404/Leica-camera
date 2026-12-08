#!/usr/bin/env python3
"""Build the local TEST adapter and reuse the untouched 229 runtime ZIP entries.

Private keys stay in local-signing/ (ignored by Git). No device changes are made.
Requires Python cryptography, a JDK, and Android build tools (cached or via SDK).
"""
import argparse
import base64
import copy
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import zipfile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'archive/TEST-309/work/18pro-to-17pro-ksu/src/system-app-integration/lsposed'
BUILD = ROOT / 'build/test4'
DIST = ROOT / 'dist'
KEYS = ROOT / 'local-signing'
VERSION = '0.229-test4'
CODE = 233
APK_NAME = f'Leica-camera-{VERSION}-build{CODE}.apk'
OLD_APK = 'Leica-camera-0.229-build229.apk'
OLD_PUBLIC = 'MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEi6NMhO6JS8euCWifPgFRFnSMJdVv9n1/JGLvfluihpqSMyCKuLNHLN3s7Hl5jK/zxwr/dgWL3N/kVh9qsej5pA=='
CACHE = Path.home() / '.gradle/caches/modules-2/files-2.1'
JAVA = Path(shutil.which('java')).resolve().parent
EXE = '.exe' if os.name == 'nt' else ''


def run(*args):
    result = subprocess.run([str(x) for x in args], cwd=ROOT, capture_output=True,
                            encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    if result.stdout.strip():
        print(result.stdout.strip(), flush=True)


def cached(relative):
    return next((CACHE / relative).rglob('*.jar'))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw_copy(source, target, item):
    """Copy an existing local ZIP record without recompressing its large payload."""
    original = item.header_offset
    source.fp.seek(original)
    header = source.fp.read(30)
    if header[:4] != b'PK\x03\x04' or item.flag_bits & 8:
        raise ValueError('Unsupported input ZIP local record: ' + item.filename)
    name_length, extra_length = struct.unpack_from('<HH', header, 26)
    size = 30 + name_length + extra_length + item.compress_size
    info = copy.copy(item)
    info.header_offset = target.fp.tell()
    source.fp.seek(original)
    while size:
        block = source.fp.read(min(size, 4 * 1024 * 1024))
        if not block:
            raise EOFError(item.filename)
        target.fp.write(block)
        size -= len(block)
    target.filelist.append(info)
    target.NameToInfo[info.filename] = info
    target.start_dir = target.fp.tell()
    target._didModify = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--android-jar', type=Path, required=True)
    parser.add_argument('--aapt2', type=Path, required=True)
    parser.add_argument('--framework-res', type=Path, required=True)
    args = parser.parse_args()
    if subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT).strip() != b'TEST':
        raise RuntimeError('This build must run on the TEST branch')
    for p in (BUILD, DIST, KEYS):
        p.mkdir(parents=True, exist_ok=True)
    for name in ('classes', 'dex', 'generated'):
        p = BUILD / name
        if p.exists() and any(p.iterdir()):
            raise RuntimeError('Use a fresh build directory; output already exists: ' + str(p))
        p.mkdir(exist_ok=True)
    api = cached('de.robv.android.xposed/api/82')
    d8 = cached('com.android.tools.build/builder/8.12.1')
    apksig = cached('com.android.tools.build/apksig/8.12.1')

    guard_path = KEYS / 'test-module-guard.pem'
    if not guard_path.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        guard_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    guard = serialization.load_pem_private_key(guard_path.read_bytes(), password=None)
    public = base64.b64encode(guard.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    for name, value in (('MomentLicenseKey', OLD_PUBLIC), ('ModuleGuardKey', public)):
        (BUILD / 'generated' / (name + '.java')).write_text(
            f'package com.kobbin.leicaflavor; final class {name} {{ static final String VALUE="{value}"; }}\n',
            encoding='utf-8')

    sources = sorted(SRC.glob('*.java')) + sorted((BUILD / 'generated').glob('*.java'))
    run(JAVA / ('javac' + EXE), '--release', '8', '-proc:none', '-encoding', 'UTF-8',
        '-cp', os.pathsep.join(map(str, (args.android_jar, api))), '-d', BUILD / 'classes', *sources)
    run(JAVA / ('java' + EXE), '-cp', os.pathsep.join(map(str, (BUILD / 'classes', args.android_jar, api))),
        'com.kobbin.leicaflavor.LeicaFlavor')
    run(JAVA / ('jar' + EXE), 'cf', BUILD / 'classes.jar', '-C', BUILD / 'classes', '.')
    run(JAVA / ('java' + EXE), '-cp', d8, 'com.android.tools.r8.D8', '--min-api', '29',
        '--lib', args.android_jar, '--classpath', api, '--output', BUILD / 'dex', BUILD / 'classes.jar')

    shutil.copytree(SRC / 'branding/res', BUILD / 'res', dirs_exist_ok=True)
    values = BUILD / 'res/values'
    values.mkdir(exist_ok=True)
    (values / 'scope.xml').write_text('<resources><string-array name="xposed_scope"><item>com.android.camera</item><item>com.miui.mediaeditor</item></string-array></resources>', encoding='utf-8')
    manifest = BUILD / 'AndroidManifest.xml'
    manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.kobbin.leicaflavor" android:versionCode="{CODE}" android:versionName="{VERSION}">
<uses-sdk android:minSdkVersion="29" android:targetSdkVersion="34"/>
<application android:icon="@mipmap/ic_launcher" android:roundIcon="@mipmap/ic_launcher" android:label="Leica camera TEST4" android:allowBackup="false">
<meta-data android:name="miui.rear.policy" android:value="1"/>
<meta-data android:name="xposedmodule" android:value="true"/>
<meta-data android:name="xposeddescription" android:value="Local TEST: integrated native repair 1.2.1; independent signing"/>
<meta-data android:name="xposedminversion" android:value="82"/>
<meta-data android:name="xposedscope" android:resource="@array/xposed_scope"/>
<activity android:icon="@mipmap/ic_launcher" android:name="com.kobbin.leicaflavor.LeicaFlavor$Launch" android:label="Leica camera TEST4" android:exported="true" android:theme="@android:style/Theme.Material.NoActionBar">
<intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
</activity></application></manifest>''', encoding='utf-8')
    run(args.aapt2, 'compile', '--dir', BUILD / 'res', '-o', BUILD / 'res.zip')
    run(args.aapt2, 'link', '-I', args.framework_res, '--manifest', manifest,
        '-o', BUILD / 'resources.apk', BUILD / 'res.zip')
    with zipfile.ZipFile(BUILD / 'resources.apk') as resources, zipfile.ZipFile(BUILD / 'unsigned.apk', 'w', zipfile.ZIP_DEFLATED) as apk:
        for item in resources.infolist():
            info = zipfile.ZipInfo(item.filename)
            info.compress_type = zipfile.ZIP_STORED if item.filename == 'resources.arsc' else item.compress_type
            if info.compress_type == zipfile.ZIP_STORED:
                padding = (-(apk.fp.tell() + 30 + len(info.filename.encode()))) % 4
                if padding:
                    info.extra = struct.pack('<HH', 0xd935, padding) + bytes(padding)
            apk.writestr(info, resources.read(item))
        apk.writestr('classes.dex', (BUILD / 'dex/classes.dex').read_bytes())
        apk.writestr('assets/xposed_init', 'com.kobbin.leicaflavor.LeicaFlavor\n')

    keystore = KEYS / 'test-adapter.p12'
    password_path = KEYS / 'apk-password.txt'
    if not password_path.exists():
        import secrets
        password_path.write_text(secrets.token_urlsafe(32), encoding='utf-8')
    password = password_path.read_text(encoding='utf-8').strip()
    if not keystore.exists():
        run(JAVA / ('keytool' + EXE), '-genkeypair', '-keystore', keystore, '-storetype', 'PKCS12',
            '-storepass', password, '-keypass', password, '-alias', 'test', '-keyalg', 'RSA',
            '-keysize', '2048', '-validity', '3650', '-dname', 'CN=Local Leica TEST Adapter')
    signer = BUILD / 'generated/SignApk.java'
    signer.write_text('''import com.android.apksig.*;
import java.io.*;import java.security.*;import java.security.cert.X509Certificate;import java.util.*;
public class SignApk { public static void main(String[] a)throws Exception {
KeyStore k=KeyStore.getInstance("PKCS12");char[] pass=new String(java.nio.file.Files.readAllBytes(java.nio.file.Paths.get(a[1])),java.nio.charset.StandardCharsets.UTF_8).trim().toCharArray();
try(InputStream i=new FileInputStream(a[0])){k.load(i,pass);}
List<X509Certificate> certs=new ArrayList<>();for(java.security.cert.Certificate c:k.getCertificateChain("test"))certs.add((X509Certificate)c);
ApkSigner.SignerConfig s=new ApkSigner.SignerConfig.Builder("test",(PrivateKey)k.getKey("test",pass),certs).build();
new ApkSigner.Builder(Collections.singletonList(s)).setInputApk(new File(a[2])).setOutputApk(new File(a[3])).setMinSdkVersion(29).setV1SigningEnabled(true).setV2SigningEnabled(true).setV3SigningEnabled(true).setV4SigningEnabled(false).build().sign();
ApkVerifier.Result r=new ApkVerifier.Builder(new File(a[3])).build().verify();if(!r.isVerified())throw new Exception("APK signing failed: "+r.getErrors());
System.out.println("APK signature verified: v2="+r.isVerifiedUsingV2Scheme()+" v3="+r.isVerifiedUsingV3Scheme());
}}''', encoding='utf-8')
    run(JAVA / ('javac' + EXE), '-cp', apksig, '-d', BUILD, signer)
    apk_path = DIST / APK_NAME
    run(JAVA / ('java' + EXE), '-cp', os.pathsep.join(map(str, (apksig, BUILD))),
        'SignApk', keystore, password_path, BUILD / 'unsigned.apk', apk_path)

    with zipfile.ZipFile(args.base) as base:
        original_index = base.read('runtime.sha256')
        old_key = serialization.load_der_public_key(base64.b64decode(OLD_PUBLIC))
        old_key.verify(base.read('.guard-proof'), b'LCIDX1\n' + original_index, ec.ECDSA(hashes.SHA256()))
        changes = {APK_NAME: apk_path.read_bytes()}
        for name in ('service.sh', 'customize.sh', 'README.md'):
            changes[name] = base.read(name).replace(b'0.229', VERSION.encode()).replace(b'build229', f'build{CODE}'.encode())
        changes['module.prop'] = base.read('module.prop').replace(b'name=Leica camera', b'name=Leica camera TEST4 - native fix 1.2.1 + native metadata + physical refocus').replace(b'version=0.229', ('version='+VERSION).encode()).replace(b'versionCode=229', f'versionCode={CODE}'.encode())
        apk_digest = sha(changes[APK_NAME])
        preflight = f'''# Abort before payload changes when an adapter with another signing identity is installed.
existing_adapter=$(/system/bin/pm path com.kobbin.leicaflavor 2>/dev/null | sed -n 's/^package://p' | head -n 1)
if [ -n "$existing_adapter" ] && [ -f "$existing_adapter" ]; then
  existing_hash=$(sha256sum "$existing_adapter" | cut -d' ' -f1)
  [ "$existing_hash" = "{apk_digest}" ] || abort 'TEST4 uses an independent signature. Uninstall ONLY the Leica camera adapter (com.kobbin.leicaflavor), then reinstall this ZIP. Do not uninstall the original Camera or Editor.'
fi
ui_print '- LOCAL TEST4: native 1.2.1 repair + native metadata + physical refocus'
'''.encode()
        anchor = b'. "$MODPATH/platform.sh"'
        if changes['customize.sh'].count(anchor) != 1:
            raise ValueError('Unexpected 229 installer layout')
        changes['customize.sh'] = changes['customize.sh'].replace(anchor, preflight + anchor)
        changes['README.md'] = (b'LOCAL TEST4 / native repair 1.2.1 + native metadata + physical refocus\nNot the original author signed release.\n'
            b'Disable local.leica.watermarkfix in LSPosed before testing.\n'
            b'First installation: uninstall ONLY com.kobbin.leicaflavor, flash this ZIP, enable the TEST4 module in LSPosed, reboot.\n'
            b'Keep camera and editor data. Device behavior has not yet been tested.\n\n' + changes['README.md'])
        controls = io.BytesIO()
        with zipfile.ZipFile(controls, 'w', zipfile.ZIP_DEFLATED) as bundle:
            for item in base.infolist():
                if '/' not in item.filename and item.filename.endswith('.sh'):
                    bundle.writestr(item.filename, changes.get(item.filename, base.read(item)))
        changes['controls.zip'] = controls.getvalue()
        changes['install.sha256'] = ''.join(sha(changes[n]) + '  ' + n + '\n' for n in ('customize.sh', 'README.md')).encode()
        rows = []
        for row in original_index.decode().splitlines():
            digest, name = row.split('  ', 1)
            if name == OLD_APK:
                name = APK_NAME
            if name in changes:
                digest = sha(changes[name])
            rows.append((name, digest))
        changes['runtime.sha256'] = ''.join(digest + '  ' + name + '\n' for name, digest in sorted(rows)).encode()
        changes['.guard-proof'] = guard.sign(b'LCIDX1\n' + changes['runtime.sha256'], ec.ECDSA(hashes.SHA256()))
        guard.public_key().verify(changes['.guard-proof'], b'LCIDX1\n' + changes['runtime.sha256'], ec.ECDSA(hashes.SHA256()))
        archive_path = DIST / f'Leica-camera-{VERSION}-build{CODE}-KernelSU.zip'
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as output:
            for item in base.infolist():
                if item.filename == OLD_APK:
                    continue
                if item.filename in changes:
                    output.writestr(item, changes[item.filename])
                else:
                    raw_copy(base, output, item)
            output.writestr(APK_NAME, changes[APK_NAME])
    print('Adapter: ' + str(apk_path), flush=True)
    print('Module: ' + str(archive_path), flush=True)
    print('Local keys: ' + str(KEYS) + ' (not packaged or tracked)', flush=True)


if __name__ == '__main__':
    main()
