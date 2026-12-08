#!/usr/bin/env python3
"""Build and host-verify APK 0.301 from a byte copy of frozen app-src300."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import zipfile
import zlib
from collections import Counter

# Builder imports are read-only; do not leave __pycache__ beside frozen inputs.
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / 'work/diagnostics301-20261025'
SOURCE_300 = ROOT / 'work/legacy300-20261024/app-src300'
SOURCE_301 = TASK / 'app-src301'
FREEZE_300 = ROOT / 'work/legacy300-20261024/full300-zoomfix-source-freeze.json'
APK_300 = ROOT / 'work/legacy300-20261024/build-output-zoomfix/300/leica-camera-0.300-build300.apk'
REPORT_300 = APK_300.parent / 'report.json'
STATE_300 = APK_300.parent / 'build-state.json'
BUILD_300_SCRIPT = ROOT / 'work/legacy300-20261024/build_300.py'
OUTPUT = TASK / 'build-output-301'
APK_301 = OUTPUT / '301/leica-camera-0.301-build301.apk'
SOURCE_FREEZE = TASK / 'source-freeze-301.json'
BUILD_RECEIPT = TASK / 'build-receipt-301.json'
HOST_VALIDATION = TASK / 'host-validation-301.json'
VERSION_OLD = b'build=300;'
VERSION_NEW = b'build=301;'
ALLOWED_APK_CHANGES = {
    'AndroidManifest.xml', 'classes.dex', 'META-INF/ANDROIDD.RSA',
    'META-INF/ANDROIDD.SF', 'META-INF/MANIFEST.MF',
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def file_rows(root: Path) -> list[dict[str, object]]:
    if not root.is_dir():
        raise RuntimeError(f'Missing source directory: {root}')
    rows = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise RuntimeError(f'Symlink is not allowed in source: {path}')
        if path.is_file():
            rows.append({'path': path.relative_to(root).as_posix(),
                         'size': path.stat().st_size, 'sha256': sha(path)})
    return rows


def tree_hash(rows: list[dict[str, object]]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return sha_bytes(payload)


def load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding='utf-8'))


def import_build300():
    spec = importlib.util.spec_from_file_location('build_300_for_301', BUILD_300_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Could not load existing builder: {BUILD_300_SCRIPT}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shared_state_snapshot() -> dict[str, str]:
    paths = [
        ROOT / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261008/lsposed/build-state.json',
        ROOT / 'work/18pro-to-17pro-ksu/evidence/activation-issuer/build-state.json',
        ROOT / 'work/startup279-20261023/full279-build-result.json',
        ROOT / 'work/ai-sdsr280-20261023/full280-build-result.json',
        ROOT / 'sh/.leica-signing/private.pem',
        ROOT / 'sh/.leica-signing/public.der',
        ROOT / 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar',
        FREEZE_300, APK_300, REPORT_300, STATE_300,
    ]
    return {str(path): sha(path) if path.is_file() else 'MISSING' for path in paths}


def validate_frozen_300(builder300) -> tuple[list[dict[str, object]], str, dict[str, object], dict[str, object]]:
    for path in (FREEZE_300, APK_300, REPORT_300, STATE_300):
        if not path.is_file():
            raise RuntimeError(f'Missing frozen 300 input: {path}')
    freeze = load_json(FREEZE_300)
    rows = file_rows(SOURCE_300)
    digest = tree_hash(rows)
    if (freeze.get('versionCode'), freeze.get('versionName')) != (300, '0.300'):
        raise RuntimeError('Frozen 300 receipt has an unexpected version')
    if Path(str(freeze.get('sourceCopy', ''))).resolve() != SOURCE_300.resolve():
        raise RuntimeError('Frozen 300 receipt does not name app-src300')
    if freeze.get('sourceCopyTreeSHA256') != digest or not freeze.get('sourceCopyIndependentInodes'):
        raise RuntimeError('app-src300 no longer matches its frozen source receipt')
    report, state = load_json(REPORT_300), load_json(STATE_300)
    apk_hash = sha(APK_300)
    for row in (report, state):
        if (row.get('versionCode'), row.get('versionName')) != (300, '0.300'):
            raise RuntimeError('Frozen 300 APK report/state version mismatch')
        if Path(str(row.get('apk', ''))).resolve() != APK_300.resolve() or row.get('sha256') != apk_hash:
            raise RuntimeError('Frozen 300 APK path/SHA does not match its receipt')
        if row.get('label') != 'Leica camera' or row.get('launcherLabel') != 'Leica camera':
            raise RuntimeError('Frozen 300 label contract mismatch')
        if row.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
            raise RuntimeError('Frozen 300 Xposed scope mismatch')
    builder300.verify_apk(builder300.load_279_builder(), APK_300, report, 300)
    return rows, digest, freeze, report


def normalize_dex_301(data: bytes) -> bytes:
    if not data.startswith(b'dex\n') or data.count(VERSION_NEW) != 2:
        raise RuntimeError('Expected DEX with exactly two build=301 markers')
    if len(VERSION_OLD) != len(VERSION_NEW):
        raise RuntimeError('Build marker sizes differ')
    normalized = bytearray(data.replace(VERSION_NEW, VERSION_OLD))
    normalized[12:32] = hashlib.sha1(normalized[32:]).digest()
    struct.pack_into('<I', normalized, 8, zlib.adler32(normalized[12:]) & 0xffffffff)
    return bytes(normalized)


def compare_pre_r8_classes(classes301: Path, classes300: Path) -> dict[str, object]:
    rows301, rows300 = file_rows(classes301), file_rows(classes300)
    map301 = {str(row['path']): classes301 / str(row['path']) for row in rows301}
    map300 = {str(row['path']): classes300 / str(row['path']) for row in rows300}
    if map301.keys() != map300.keys():
        raise RuntimeError('Pre-R8 class inventories differ')
    changed = []
    expected = 'com/kobbin/leicaflavor/LeicaFlavor.class'
    for rel in sorted(map301):
        current, previous = map301[rel].read_bytes(), map300[rel].read_bytes()
        if current == previous:
            continue
        if rel != expected:
            raise RuntimeError(f'Unexpected pre-R8 class change: {rel}')
        if current.count(VERSION_NEW) != 2 or current.replace(VERSION_NEW, VERSION_OLD) != previous:
            raise RuntimeError('LeicaFlavor.class differs beyond the two 300→301 markers')
        changed.append(rel)
    if changed != [expected]:
        raise RuntimeError(f'Expected only LeicaFlavor.class to change, found {changed}')
    return {'changedClasses': changed, 'changedMarkerCount': 2,
            'onlyVersionMarkerChanges': True,
            'classes300TreeSHA256': tree_hash(rows300),
            'classes301TreeSHA256': tree_hash(rows301)}


def archive_compare(apk301: Path, apk300: Path) -> dict[str, object]:
    with zipfile.ZipFile(apk301) as new, zipfile.ZipFile(apk300) as old:
        if new.testzip() is not None or old.testzip() is not None:
            raise RuntimeError('APK ZIP integrity check failed')
        names_new, names_old = new.namelist(), old.namelist()
        if Counter(names_new) != Counter(names_old):
            raise RuntimeError('APK member inventory changed')
        changed = sorted(name for name in set(names_new) if new.read(name) != old.read(name))
        unexpected = [name for name in changed if name not in ALLOWED_APK_CHANGES]
        if unexpected:
            raise RuntimeError(f'Unexpected APK member changes: {unexpected}')
        icon_names = [name for name in names_new if name.startswith('res/') and
                      ('ic_launcher' in name or 'ic_launcher_round' in name)]
        if not icon_names:
            raise RuntimeError('Launcher icon resources are missing')
        icon_hashes_new = {name: sha_bytes(new.read(name)) for name in icon_names}
        icon_hashes_old = {name: sha_bytes(old.read(name)) for name in icon_names}
        if icon_hashes_new != icon_hashes_old:
            raise RuntimeError('Launcher icon bytes changed')
        dex_new, dex_old = new.read('classes.dex'), old.read('classes.dex')
        normalized = normalize_dex_301(dex_new)
        if normalized != dex_old:
            raise RuntimeError('classes.dex differs beyond build=300→301 markers')
        return {'sameMemberInventory': True, 'changedMembers': changed,
                'onlyManifestDexAndSignatureChanged': all(name in ALLOWED_APK_CHANGES for name in changed),
                'allOtherMembersByteIdentical': True, 'iconResourceSHA256': icon_hashes_new,
                'launcherIconsByteIdentical': True, 'dexMarkerCount': 2,
                'normalizedDexEquals300': True,
                'dex300SHA256': sha_bytes(dex_old), 'dex301SHA256': sha_bytes(dex_new),
                'normalizedDexSHA256': sha_bytes(normalized)}


def build() -> tuple[dict[str, object], dict[str, object]]:
    if any(path.exists() for path in (SOURCE_301, OUTPUT, SOURCE_FREEZE, BUILD_RECEIPT, HOST_VALIDATION)):
        raise RuntimeError('Refusing to overwrite an existing 301 source, build output, or receipt')
    if not BUILD_300_SCRIPT.is_file():
        raise RuntimeError(f'Missing existing 300 build helper: {BUILD_300_SCRIPT}')

    build300 = import_build300()
    build300.SOURCE_COPY = SOURCE_301
    rows300, digest300, freeze300, report300 = validate_frozen_300(build300)
    if not (ROOT / 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar').is_file():
        raise RuntimeError('Existing Xposed API compile jar is missing; refusing builder side-effect copy')

    original300_before = tree_hash(file_rows(SOURCE_300))
    shutil.copytree(SOURCE_300, SOURCE_301, copy_function=shutil.copyfile)
    rows301 = file_rows(SOURCE_301)
    digest301 = tree_hash(rows301)
    if rows301 != rows300 or digest301 != digest300:
        raise RuntimeError('app-src301 is not an exact byte copy of app-src300')
    for row in rows301:
        copied = SOURCE_301 / str(row['path'])
        original = SOURCE_300 / str(row['path'])
        if copied.stat().st_dev == original.stat().st_dev and copied.stat().st_ino == original.stat().st_ino:
            raise RuntimeError(f'app-src301 shares an inode with frozen app-src300: {row["path"]}')

    source_receipt = {
        'variant': 'full', 'versionCode': 301, 'versionName': '0.301',
        'sourceDir': str(SOURCE_301), 'sourceTreeSHA256': digest301, 'sourceRows': rows301,
        'byteCopiedFrom': str(SOURCE_300), 'source300TreeSHA256': digest300,
        'source300Freeze': str(FREEZE_300), 'source300FreezeSHA256': sha(FREEZE_300),
        'sourceCopyExact': True, 'sourceCopyIndependentInodes': True,
        'codeChanges': [], 'buildMarkerAppliedByExistingBuilder': 'build=87; → build=301; in generated build input',
        'sourceFreezeCreatedBeforeBuild': True, 'phoneVerified': False, 'zipBuilt': False,
    }
    SOURCE_FREEZE.write_text(json.dumps(source_receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    base = build300.load_279_builder()
    if Path(str(base.FULL_SOURCE)).resolve() != SOURCE_301.resolve():
        raise RuntimeError('Existing builder did not bind the 301 byte copy as its source')
    generated = build300.generated_builder(base, 301, OUTPUT)
    if f'SRC=Path({str(SOURCE_301)!r})' not in generated or f'OUT=Path({str(OUTPUT)!r})' not in generated:
        raise RuntimeError('Generated builder source/output are not pinned to the 301 task directory')
    if 'OUT=TASK/' in generated or "issuer_state.read_text()[\"versionCode\"]+1" in generated:
        raise RuntimeError('Generated builder retains a shared output or auto-version path')

    shared_before = shared_state_snapshot()
    env_before, path_before = dict(os.environ), list(sys.path)
    try:
        apk, report, generated = build300.run_build(base, 301, OUTPUT)
    finally:
        os.environ.clear()
        os.environ.update(env_before)
        sys.path[:] = path_before
    shared_after = shared_state_snapshot()
    if shared_after != shared_before:
        changed = [name for name in shared_before if shared_before[name] != shared_after.get(name)]
        raise RuntimeError(f'Shared build/signing state changed: {changed}')
    if original300_before != tree_hash(file_rows(SOURCE_300)):
        raise RuntimeError('Frozen app-src300 changed during 301 build')
    if apk.resolve() != APK_301.resolve():
        raise RuntimeError(f'Builder emitted an unexpected APK path: {apk}')

    apk_check = build300.verify_apk(base, apk, report, 301)
    if report.get('signingPublicKeySha256') != report300.get('signingPublicKeySha256'):
        raise RuntimeError('APK signing public key differs from frozen 300')
    class_delta = compare_pre_r8_classes(OUTPUT / '301/classes', APK_300.parent / 'classes')
    archive_delta = archive_compare(APK_301, APK_300)
    build_input = OUTPUT / '301/LeicaFlavor.java'
    input_text = build_input.read_text(encoding='utf-8')
    if input_text.count('build=301;') != 2 or 'build=300;' in input_text:
        raise RuntimeError('Generated compilation input does not contain exactly two build=301 markers')

    receipt = {
        'versionCode': 301, 'versionName': '0.301', 'variant': 'full',
        'apk': str(APK_301), 'apkSHA256': sha(APK_301), 'apkBytes': APK_301.stat().st_size,
        'sourceDir': str(SOURCE_301), 'sourceTreeSHA256': digest301,
        'sourceFreeze': str(SOURCE_FREEZE), 'sourceFreezeSHA256': sha(SOURCE_FREEZE),
        'source300APK': str(APK_300), 'source300APK_SHA256': sha(APK_300),
        'source300Freeze': str(FREEZE_300), 'source300FreezeSHA256': sha(FREEZE_300),
        'builder': str(Path(__file__).resolve()), 'builderSHA256': sha(Path(__file__)),
        'generatedBuilderSHA256': sha_bytes(generated.encode('utf-8')),
        'preR8ClassDeltaVs300': class_delta, 'apkMemberDeltaVs300': archive_delta,
        'signerCertificateSHA256': apk_check['certificateSHA256'],
        'signingPublicKeySHA256': report['signingPublicKeySha256'],
        'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
        'scope': report['scope'], 'iconResourceSHA256': archive_delta['iconResourceSHA256'],
        'originalCameraApkModified': False, 'phoneVerified': False, 'zipBuilt': False,
    }
    BUILD_RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    validation = {
        'status': 'PASS', 'buildReceiptSHA256': sha(BUILD_RECEIPT),
        'sourceReceiptSHA256': sha(SOURCE_FREEZE), 'apkVerification': apk_check,
        'versionMarker301Count': 2, 'preR8OnlyLeicaFlavorMarkersChanged': True,
        'apkMemberDelta': archive_delta, 'signerMatchesFrozen300': True,
        'labelAndLauncherVerified': True, 'scopeMatchesFrozen300': True,
        'sharedBuildAndSigningStateUnchanged': True, 'processEnvironmentRestored': True,
        'source300Unchanged': True, 'phoneAccessed': False, 'zipBuilt': False,
    }
    HOST_VALIDATION.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt, validation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='build APK 0.301 and host-verify it')
    args = parser.parse_args()
    if not args.build:
        parser.error('pass --build to create the isolated 301 APK')
    receipt, validation = build()
    print(json.dumps({'receipt': receipt, 'validation': validation}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
