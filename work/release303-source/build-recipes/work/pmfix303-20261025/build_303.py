#!/usr/bin/env python3
"""Build APK 0.303 from an isolated byte copy of frozen app-src302."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / 'work/pmfix303-20261025'
INPUT_TASK = ROOT / 'work/callerfix302-20261025'
HELPER_TASK = ROOT / 'work/diagnostics301-20261025'
SOURCE_302 = INPUT_TASK / 'app-src302'
SOURCE_FREEZE_302 = INPUT_TASK / 'source-freeze-302.json'
APK_302 = INPUT_TASK / 'build-output-302/302/leica-camera-0.302-build302.apk'
REPORT_302 = APK_302.parent / 'report.json'
STATE_302 = APK_302.parent / 'build-state.json'
BUILD_RECEIPT_302 = INPUT_TASK / 'build-receipt-302.json'
HOST_VALIDATION_302 = INPUT_TASK / 'host-validation-302.json'
BUILD_300_SCRIPT = ROOT / 'work/legacy300-20261024/build_300.py'
HELPER_301_SCRIPT = HELPER_TASK / 'build_301.py'
SOURCE_303 = TASK / 'app-src303'
OUTPUT = TASK / 'build-output-303'
APK_303 = OUTPUT / '303/leica-camera-0.303-build303.apk'
SOURCE_FREEZE_303 = TASK / 'source-freeze-303.json'
BUILD_RECEIPT_303 = TASK / 'build-receipt-303.json'
HOST_VALIDATION_303 = TASK / 'host-validation-303.json'
VERSION_OLD = b'build=302;'
VERSION_NEW = b'build=303;'


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding='utf-8'))


def import_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_302(builder, helper) -> tuple[list[dict[str, object]], str, dict[str, object]]:
    for path in (SOURCE_FREEZE_302, APK_302, REPORT_302, STATE_302,
                 BUILD_RECEIPT_302, HOST_VALIDATION_302):
        if not path.is_file():
            raise RuntimeError(f'Missing immutable 302 input: {path}')
    freeze = load_json(SOURCE_FREEZE_302)
    rows = helper.file_rows(SOURCE_302)
    digest = helper.tree_hash(rows)
    if (freeze.get('versionCode'), freeze.get('versionName')) != (302, '0.302'):
        raise RuntimeError('Source freeze is not version 302')
    if Path(str(freeze.get('sourceDir', ''))).resolve() != SOURCE_302.resolve():
        raise RuntimeError('Source freeze does not bind app-src302')
    if freeze.get('sourceTreeSHA256') != digest or freeze.get('sourceCopyExact') is not True:
        raise RuntimeError('app-src302 differs from its frozen source receipt')
    receipt = load_json(BUILD_RECEIPT_302)
    if (Path(str(receipt.get('apk', ''))).resolve() != APK_302.resolve() or
            receipt.get('apkSHA256') != sha(APK_302)):
        raise RuntimeError('Frozen 302 receipt APK path/SHA mismatch')
    if (Path(str(receipt.get('sourceDir', ''))).resolve() != SOURCE_302.resolve() or
            receipt.get('sourceTreeSHA256') != digest):
        raise RuntimeError('Frozen 302 build receipt source mismatch')
    report, state = load_json(REPORT_302), load_json(STATE_302)
    for row in (report, state):
        if (row.get('versionCode'), row.get('versionName')) != (302, '0.302'):
            raise RuntimeError('Frozen 302 APK report/state version mismatch')
        if (Path(str(row.get('apk', ''))).resolve() != APK_302.resolve() or
                row.get('sha256') != sha(APK_302)):
            raise RuntimeError('Frozen 302 APK report/state path/SHA mismatch')
        if row.get('label') != 'Leica camera' or row.get('launcherLabel') != 'Leica camera':
            raise RuntimeError('Frozen 302 application/launcher labels mismatch')
        if row.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
            raise RuntimeError('Frozen 302 Xposed scope mismatch')
    host = load_json(HOST_VALIDATION_302)
    if host.get('status') != 'PASS':
        raise RuntimeError('Frozen 302 host validation did not pass')
    builder.verify_apk(builder.load_279_builder(), APK_302, report, 302)
    return rows, digest, report


def snapshot_302(helper) -> dict[str, object]:
    return {
        'treeSHA256': helper.tree_hash(helper.file_rows(SOURCE_302)),
        'freezeSHA256': sha(SOURCE_FREEZE_302),
        'apkSHA256': sha(APK_302), 'reportSHA256': sha(REPORT_302),
        'stateSHA256': sha(STATE_302),
        'buildReceiptSHA256': sha(BUILD_RECEIPT_302),
        'hostValidationSHA256': sha(HOST_VALIDATION_302),
    }


def build() -> tuple[dict[str, object], dict[str, object]]:
    for path in (SOURCE_303, OUTPUT, SOURCE_FREEZE_303,
                 BUILD_RECEIPT_303, HOST_VALIDATION_303):
        if path.exists():
            raise RuntimeError(f'Refusing to overwrite existing 303 output: {path}')
    for path in (BUILD_300_SCRIPT, HELPER_301_SCRIPT):
        if not path.is_file():
            raise RuntimeError(f'Missing existing build input: {path}')

    # The 301 helper supplies the established immutable-input, DEX and APK
    # comparison routines. Its marker globals are set explicitly for 302→303.
    helper = import_module('build_301_helpers_for_303', HELPER_301_SCRIPT)
    helper.VERSION_OLD, helper.VERSION_NEW = VERSION_OLD, VERSION_NEW
    builder = helper.import_build300()
    builder.SOURCE_COPY = SOURCE_302
    rows302, digest302, report302 = validate_302(builder, helper)
    input_snapshot = snapshot_302(helper)
    shared_before = helper.shared_state_snapshot()
    shared_before.update({f'302:{key}': str(value) for key, value in input_snapshot.items()})

    if not (ROOT / 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar').is_file():
        raise RuntimeError('Existing Xposed compile jar missing; refusing builder side-effect copy')
    shutil.copytree(SOURCE_302, SOURCE_303, copy_function=shutil.copyfile)
    rows303 = helper.file_rows(SOURCE_303)
    digest303 = helper.tree_hash(rows303)
    if rows303 != rows302 or digest303 != digest302:
        raise RuntimeError('app-src303 is not a byte-identical copy of frozen app-src302')
    for row in rows303:
        new = SOURCE_303 / str(row['path'])
        old = SOURCE_302 / str(row['path'])
        if new.stat().st_dev == old.stat().st_dev and new.stat().st_ino == old.stat().st_ino:
            raise RuntimeError(f'app-src303 shares an inode with frozen app-src302: {row["path"]}')

    source_freeze = {
        'variant': 'full', 'versionCode': 303, 'versionName': '0.303',
        'sourceDir': str(SOURCE_303), 'sourceTreeSHA256': digest303, 'sourceRows': rows303,
        'byteCopiedFrom': str(SOURCE_302), 'source302TreeSHA256': digest302,
        'source302Freeze': str(SOURCE_FREEZE_302),
        'source302FreezeSHA256': sha(SOURCE_FREEZE_302),
        'sourceCopyExact': True, 'sourceCopyIndependentInodes': True,
        'codeChanges': [],
        'buildMarkerAppliedByExistingBuilder': 'build=302; → build=303; in generated build input',
        'sourceFreezeCreatedBeforeBuild': True, 'phoneVerified': False, 'zipBuilt': False,
    }
    SOURCE_FREEZE_303.write_text(json.dumps(source_freeze, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    builder.SOURCE_COPY = SOURCE_303
    base = builder.load_279_builder()
    if Path(str(base.FULL_SOURCE)).resolve() != SOURCE_303.resolve():
        raise RuntimeError('Existing builder did not bind app-src303')
    generated = builder.generated_builder(base, 303, OUTPUT)
    if f'SRC=Path({str(SOURCE_303)!r})' not in generated or f'OUT=Path({str(OUTPUT)!r})' not in generated:
        raise RuntimeError('Generated builder source/output is not isolated under task 303')
    if 'OUT=TASK/' in generated or 'issuer_state.read_text()["versionCode"]+1' in generated:
        raise RuntimeError('Generated builder retains shared output/auto-version paths')

    env_before, path_before = dict(os.environ), list(sys.path)
    try:
        apk, report, generated = builder.run_build(base, 303, OUTPUT)
    finally:
        os.environ.clear()
        os.environ.update(env_before)
        sys.path[:] = path_before

    shared_after = helper.shared_state_snapshot()
    input_after = snapshot_302(helper)
    shared_after.update({f'302:{key}': str(value) for key, value in input_after.items()})
    if shared_after != shared_before:
        changed = [key for key in shared_before if shared_before[key] != shared_after.get(key)]
        raise RuntimeError(f'Shared/frozen 302 build state changed: {changed}')
    if helper.tree_hash(helper.file_rows(SOURCE_302)) != digest302:
        raise RuntimeError('Frozen app-src302 changed during APK303 build')
    if apk.resolve() != APK_303.resolve():
        raise RuntimeError(f'Builder emitted an unexpected APK path: {apk}')

    apk_check = builder.verify_apk(base, apk, report, 303)
    if report.get('signingPublicKeySha256') != report302.get('signingPublicKeySha256'):
        raise RuntimeError('APK303 signing public key differs from frozen 302')
    if report.get('label') != 'Leica camera' or report.get('launcherLabel') != 'Leica camera':
        raise RuntimeError('APK303 label or launcher label mismatch')
    if report.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
        raise RuntimeError('APK303 LSPosed scope mismatch')

    class_delta = helper.compare_pre_r8_classes(OUTPUT / '303/classes', APK_302.parent / 'classes')
    archive_delta = helper.archive_compare(APK_303, APK_302)
    archive_delta['baselineDexSHA256'] = archive_delta.pop('dex300SHA256')
    archive_delta['builtDexSHA256'] = archive_delta.pop('dex301SHA256')
    archive_delta.pop('normalizedDexSHA256', None)
    archive_delta['normalizedDexEqualsBaseline'] = archive_delta.pop('normalizedDexEquals300')
    archive_delta['buildMarkerCount'] = archive_delta.pop('dexMarkerCount')
    build_input = OUTPUT / '303/LeicaFlavor.java'
    input_text = build_input.read_text(encoding='utf-8')
    if input_text.count('build=303;') != 2 or 'build=302;' in input_text:
        raise RuntimeError('Generated compile input does not contain exactly two build=303 markers')
    if class_delta.get('changedClasses') != ['com/kobbin/leicaflavor/LeicaFlavor.class'] or class_delta.get('changedMarkerCount') != 2:
        raise RuntimeError('Pre-R8 class delta is not limited to the two version markers')
    if not archive_delta.get('normalizedDexEqualsBaseline') or not archive_delta.get('launcherIconsByteIdentical'):
        raise RuntimeError('APK303 dex/icon comparison against 302 failed')

    receipt = {
        'versionCode': 303, 'versionName': '0.303', 'variant': 'full',
        'apk': str(APK_303), 'apkSHA256': sha(APK_303), 'apkBytes': APK_303.stat().st_size,
        'sourceDir': str(SOURCE_303), 'sourceTreeSHA256': digest303,
        'sourceFreeze': str(SOURCE_FREEZE_303), 'sourceFreezeSHA256': sha(SOURCE_FREEZE_303),
        'source302APK': str(APK_302), 'source302APK_SHA256': sha(APK_302),
        'source302Freeze': str(SOURCE_FREEZE_302), 'source302FreezeSHA256': sha(SOURCE_FREEZE_302),
        'builder': str(Path(__file__).resolve()), 'builderSHA256': sha(Path(__file__)),
        'generatedBuilderSHA256': sha_bytes(generated.encode('utf-8')),
        'preR8ClassDeltaVs302': class_delta, 'apkMemberDeltaVs302': archive_delta,
        'signerCertificateSHA256': apk_check['certificateSHA256'],
        'signingPublicKeySHA256': report['signingPublicKeySha256'],
        'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
        'scope': report['scope'], 'phoneVerified': False, 'zipBuilt': False,
    }
    BUILD_RECEIPT_303.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    validation = {
        'status': 'PASS', 'buildReceiptSHA256': sha(BUILD_RECEIPT_303),
        'sourceReceiptSHA256': sha(SOURCE_FREEZE_303), 'apkVerification': apk_check,
        'versionMarker303Count': 2, 'preR8OnlyLeicaFlavorMarkersChanged': True,
        'apkMemberDeltaVs302': archive_delta,
        'signerMatchesFrozen302': True, 'labelAndLauncherVerified': True,
        'scopeMatchesFrozen302': True, 'sharedBuildAndSigningStateUnchanged': True,
        'processEnvironmentRestored': True, 'source302Unchanged': True,
        'source302InputsSHA256Before': input_snapshot,
        'source302InputsSHA256After': input_after,
        'phoneAccessed': False, 'zipBuilt': False,
    }
    HOST_VALIDATION_303.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt, validation


def main() -> int:
    receipt, validation = build()
    print(json.dumps({'receipt': receipt, 'validation': validation}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
