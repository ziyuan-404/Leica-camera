#!/usr/bin/env python3
"""Build APK 0.304 from an isolated byte copy of frozen app-src303."""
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
TASK = ROOT / 'work/color304-20261025'
INPUT_TASK = ROOT / 'work/pmfix303-20261025'
HELPER_TASK = ROOT / 'work/diagnostics301-20261025'
SOURCE_303 = INPUT_TASK / 'app-src303'
SOURCE_FREEZE_303 = INPUT_TASK / 'source-freeze-303.json'
APK_303 = INPUT_TASK / 'build-output-303/303/leica-camera-0.303-build303.apk'
REPORT_303 = APK_303.parent / 'report.json'
STATE_303 = APK_303.parent / 'build-state.json'
BUILD_RECEIPT_303 = INPUT_TASK / 'build-receipt-303.json'
HOST_VALIDATION_303 = INPUT_TASK / 'host-validation-303.json'
PACKAGE_RECEIPT_303 = INPUT_TASK / '303-package-receipt.json'
DIAGNOSTICS_CHANGE_303 = INPUT_TASK / 'diagnostics-change303.json'
DIAGNOSTICS_TEST_303 = INPUT_TASK / 'diagnostics-test303.json'
DIAGNOSTICS_SCRIPT_303 = INPUT_TASK / 'diagnostics303.sh'
BUILD_300_SCRIPT = ROOT / 'work/legacy300-20261024/build_300.py'
HELPER_301_SCRIPT = HELPER_TASK / 'build_301.py'
SOURCE_304 = TASK / 'app-src304'
OUTPUT = TASK / 'build-output-304'
APK_304 = OUTPUT / '304/leica-camera-0.304-build304.apk'
SOURCE_FREEZE_304 = TASK / 'source-freeze-304.json'
BUILD_RECEIPT_304 = TASK / 'build-receipt-304.json'
HOST_VALIDATION_304 = TASK / 'host-validation-304.json'
VERSION_OLD = b'build=303;'
VERSION_NEW = b'build=304;'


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


def validate_303(builder, helper) -> tuple[list[dict[str, object]], str, dict[str, object]]:
    for path in (SOURCE_FREEZE_303, APK_303, REPORT_303, STATE_303,
                 BUILD_RECEIPT_303, HOST_VALIDATION_303, PACKAGE_RECEIPT_303,
                 DIAGNOSTICS_CHANGE_303, DIAGNOSTICS_TEST_303, DIAGNOSTICS_SCRIPT_303):
        if not path.is_file():
            raise RuntimeError(f'Missing immutable 303 input: {path}')
    freeze = load_json(SOURCE_FREEZE_303)
    rows = helper.file_rows(SOURCE_303)
    digest = helper.tree_hash(rows)
    if (freeze.get('versionCode'), freeze.get('versionName')) != (303, '0.303'):
        raise RuntimeError('Source freeze is not version 303')
    if Path(str(freeze.get('sourceDir', ''))).resolve() != SOURCE_303.resolve():
        raise RuntimeError('Source freeze does not bind app-src303')
    if (freeze.get('sourceTreeSHA256') != digest or freeze.get('sourceRows') != rows or
            freeze.get('sourceCopyExact') is not True):
        raise RuntimeError('app-src303 differs from its frozen source receipt')
    receipt = load_json(BUILD_RECEIPT_303)
    if (Path(str(receipt.get('apk', ''))).resolve() != APK_303.resolve() or
            receipt.get('apkSHA256') != sha(APK_303)):
        raise RuntimeError('Frozen 303 receipt APK path/SHA mismatch')
    if (Path(str(receipt.get('sourceDir', ''))).resolve() != SOURCE_303.resolve() or
            receipt.get('sourceTreeSHA256') != digest):
        raise RuntimeError('Frozen 303 build receipt source mismatch')
    report, state = load_json(REPORT_303), load_json(STATE_303)
    for row in (report, state):
        if (row.get('versionCode'), row.get('versionName')) != (303, '0.303'):
            raise RuntimeError('Frozen 303 APK report/state version mismatch')
        if (Path(str(row.get('apk', ''))).resolve() != APK_303.resolve() or
                row.get('sha256') != sha(APK_303)):
            raise RuntimeError('Frozen 303 APK report/state path/SHA mismatch')
        if row.get('label') != 'Leica camera' or row.get('launcherLabel') != 'Leica camera':
            raise RuntimeError('Frozen 303 application/launcher labels mismatch')
        if row.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
            raise RuntimeError('Frozen 303 Xposed scope mismatch')
    host = load_json(HOST_VALIDATION_303)
    if host.get('status') != 'PASS':
        raise RuntimeError('Frozen 303 host validation did not pass')
    if (host.get('buildReceiptSHA256') != sha(BUILD_RECEIPT_303) or
            host.get('sourceReceiptSHA256') != sha(SOURCE_FREEZE_303) or
            host.get('phoneAccessed') is not False or host.get('zipBuilt') is not False):
        raise RuntimeError('Frozen 303 host validation does not bind its build/source receipts')
    package = load_json(PACKAGE_RECEIPT_303)
    if (package.get('status') != 'PASS_HOST_ONLY' or
            (package.get('versionCode'), package.get('versionName')) != (303, '0.303') or
            package.get('diagnosticsReceiptSHA256') != sha(DIAGNOSTICS_TEST_303)):
        raise RuntimeError('Frozen 303 package receipt does not bind the host diagnostics receipt')
    change, test = load_json(DIAGNOSTICS_CHANGE_303), load_json(DIAGNOSTICS_TEST_303)
    if (change.get('candidateSHA256') != sha(DIAGNOSTICS_SCRIPT_303) or
            test.get('candidateSHA256') != change.get('candidateSHA256') or
            test.get('status') != 'PASS_HOST_ONLY' or test.get('phoneAccessed') is not False):
        raise RuntimeError('Frozen 303 diagnostics receipts are inconsistent')
    builder.SOURCE_COPY = SOURCE_303
    apk_check = builder.verify_apk(builder.load_279_builder(), APK_303, report, 303)
    if (receipt.get('signerCertificateSHA256') != apk_check.get('certificateSHA256') or
            receipt.get('signingPublicKeySHA256') != report.get('signingPublicKeySha256')):
        raise RuntimeError('Frozen 303 build receipt signer metadata mismatch')
    return rows, digest, report


def snapshot_303(helper) -> dict[str, object]:
    return {
        'treeSHA256': helper.tree_hash(helper.file_rows(SOURCE_303)),
        'freezeSHA256': sha(SOURCE_FREEZE_303),
        'apkSHA256': sha(APK_303), 'reportSHA256': sha(REPORT_303),
        'stateSHA256': sha(STATE_303),
        'buildReceiptSHA256': sha(BUILD_RECEIPT_303),
        'hostValidationSHA256': sha(HOST_VALIDATION_303),
        'packageReceiptSHA256': sha(PACKAGE_RECEIPT_303),
        'diagnosticsChangeReceiptSHA256': sha(DIAGNOSTICS_CHANGE_303),
        'diagnosticsTestReceiptSHA256': sha(DIAGNOSTICS_TEST_303),
        'diagnosticsScriptSHA256': sha(DIAGNOSTICS_SCRIPT_303),
    }


def build() -> tuple[dict[str, object], dict[str, object]]:
    for path in (SOURCE_304, OUTPUT, SOURCE_FREEZE_304,
                 BUILD_RECEIPT_304, HOST_VALIDATION_304):
        if path.exists():
            raise RuntimeError(f'Refusing to overwrite existing 304 output: {path}')
    for path in (BUILD_300_SCRIPT, HELPER_301_SCRIPT):
        if not path.is_file():
            raise RuntimeError(f'Missing existing build input: {path}')

    # The 301 helper supplies the established immutable-input, DEX and APK
    # comparison routines. Its marker globals are set explicitly for 303→304.
    helper = import_module('build_301_helpers_for_304', HELPER_301_SCRIPT)
    helper.VERSION_OLD, helper.VERSION_NEW = VERSION_OLD, VERSION_NEW
    builder = helper.import_build300()
    builder.SOURCE_COPY = SOURCE_303
    rows303, digest303, report303 = validate_303(builder, helper)
    input_snapshot = snapshot_303(helper)
    shared_before = helper.shared_state_snapshot()
    shared_before.update({f'303:{key}': str(value) for key, value in input_snapshot.items()})

    if not (ROOT / 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar').is_file():
        raise RuntimeError('Existing Xposed compile jar missing; refusing builder side-effect copy')
    shutil.copytree(SOURCE_303, SOURCE_304, copy_function=shutil.copyfile)
    rows304 = helper.file_rows(SOURCE_304)
    digest304 = helper.tree_hash(rows304)
    if rows304 != rows303 or digest304 != digest303:
        raise RuntimeError('app-src304 is not a byte-identical copy of frozen app-src303')
    for row in rows304:
        new = SOURCE_304 / str(row['path'])
        old = SOURCE_303 / str(row['path'])
        if new.stat().st_dev == old.stat().st_dev and new.stat().st_ino == old.stat().st_ino:
            raise RuntimeError(f'app-src304 shares an inode with frozen app-src303: {row["path"]}')

    source_freeze = {
        'variant': 'full', 'versionCode': 304, 'versionName': '0.304',
        'sourceDir': str(SOURCE_304), 'sourceTreeSHA256': digest304, 'sourceRows': rows304,
        'byteCopiedFrom': str(SOURCE_303), 'source303TreeSHA256': digest303,
        'source303Freeze': str(SOURCE_FREEZE_303),
        'source303FreezeSHA256': sha(SOURCE_FREEZE_303),
        'sourceCopyExact': True, 'sourceCopyIndependentInodes': True,
        'codeChanges': [],
        'normalizedDexCheckPolicy': 'When codeChanges is empty, normalize build=304 to build=303 and require identical DEX',
        'buildMarkerAppliedByExistingBuilder': 'build=303; → build=304; in generated build input',
        'sourceFreezeCreatedBeforeBuild': True, 'phoneVerified': False, 'zipBuilt': False,
    }
    SOURCE_FREEZE_304.write_text(json.dumps(source_freeze, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    builder.SOURCE_COPY = SOURCE_304
    base = builder.load_279_builder()
    if Path(str(base.FULL_SOURCE)).resolve() != SOURCE_304.resolve():
        raise RuntimeError('Existing builder did not bind app-src304')
    generated = builder.generated_builder(base, 304, OUTPUT)
    if f'SRC=Path({str(SOURCE_304)!r})' not in generated or f'OUT=Path({str(OUTPUT)!r})' not in generated:
        raise RuntimeError('Generated builder source/output is not isolated under task 304')
    if 'OUT=TASK/' in generated or 'issuer_state.read_text()["versionCode"]+1' in generated:
        raise RuntimeError('Generated builder retains shared output/auto-version paths')

    env_before, path_before = dict(os.environ), list(sys.path)
    try:
        apk, report, generated = builder.run_build(base, 304, OUTPUT)
    finally:
        os.environ.clear()
        os.environ.update(env_before)
        sys.path[:] = path_before

    shared_after = helper.shared_state_snapshot()
    input_after = snapshot_303(helper)
    shared_after.update({f'303:{key}': str(value) for key, value in input_after.items()})
    if shared_after != shared_before:
        changed = [key for key in shared_before if shared_before[key] != shared_after.get(key)]
        raise RuntimeError(f'Shared/frozen 303 build state changed: {changed}')
    if helper.tree_hash(helper.file_rows(SOURCE_303)) != digest303:
        raise RuntimeError('Frozen app-src303 changed during APK304 build')
    if apk.resolve() != APK_304.resolve():
        raise RuntimeError(f'Builder emitted an unexpected APK path: {apk}')

    apk_check = builder.verify_apk(base, apk, report, 304)
    if report.get('signingPublicKeySha256') != report303.get('signingPublicKeySha256'):
        raise RuntimeError('APK304 signing public key differs from frozen 303')
    if report.get('label') != 'Leica camera' or report.get('launcherLabel') != 'Leica camera':
        raise RuntimeError('APK304 label or launcher label mismatch')
    if report.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
        raise RuntimeError('APK304 LSPosed scope mismatch')

    class_delta = helper.compare_pre_r8_classes(OUTPUT / '304/classes', APK_303.parent / 'classes')
    class_delta['classes303TreeSHA256'] = class_delta.pop('classes300TreeSHA256')
    class_delta['classes304TreeSHA256'] = class_delta.pop('classes301TreeSHA256')
    archive_delta = helper.archive_compare(APK_304, APK_303)
    archive_delta['baselineDexSHA256'] = archive_delta.pop('dex300SHA256')
    archive_delta['builtDexSHA256'] = archive_delta.pop('dex301SHA256')
    archive_delta.pop('normalizedDexSHA256', None)
    archive_delta['normalizedDexEqualsBaseline'] = archive_delta.pop('normalizedDexEquals300')
    archive_delta['buildMarkerCount'] = archive_delta.pop('dexMarkerCount')
    build_input = OUTPUT / '304/LeicaFlavor.java'
    input_text = build_input.read_text(encoding='utf-8')
    if input_text.count('build=304;') != 2 or 'build=303;' in input_text:
        raise RuntimeError('Generated compile input does not contain exactly two build=304 markers')
    if class_delta.get('changedClasses') != ['com/kobbin/leicaflavor/LeicaFlavor.class'] or class_delta.get('changedMarkerCount') != 2:
        raise RuntimeError('Pre-R8 class delta is not limited to the two version markers')
    if not archive_delta.get('normalizedDexEqualsBaseline') or not archive_delta.get('launcherIconsByteIdentical'):
        raise RuntimeError('APK304 dex/icon comparison against 303 failed')

    receipt = {
        'versionCode': 304, 'versionName': '0.304', 'variant': 'full',
        'apk': str(APK_304), 'apkSHA256': sha(APK_304), 'apkBytes': APK_304.stat().st_size,
        'sourceDir': str(SOURCE_304), 'sourceTreeSHA256': digest304,
        'sourceFreeze': str(SOURCE_FREEZE_304), 'sourceFreezeSHA256': sha(SOURCE_FREEZE_304),
        'source303APK': str(APK_303), 'source303APK_SHA256': sha(APK_303),
        'source303Freeze': str(SOURCE_FREEZE_303), 'source303FreezeSHA256': sha(SOURCE_FREEZE_303),
        'builder': str(Path(__file__).resolve()), 'builderSHA256': sha(Path(__file__)),
        'generatedBuilderSHA256': sha_bytes(generated.encode('utf-8')),
        'preR8ClassDeltaVs303': class_delta, 'apkMemberDeltaVs303': archive_delta,
        'signerCertificateSHA256': apk_check['certificateSHA256'],
        'signingPublicKeySHA256': report['signingPublicKeySha256'],
        'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
        'scope': report['scope'], 'phoneVerified': False, 'zipBuilt': False,
    }
    BUILD_RECEIPT_304.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    validation = {
        'status': 'PASS', 'buildReceiptSHA256': sha(BUILD_RECEIPT_304),
        'sourceReceiptSHA256': sha(SOURCE_FREEZE_304), 'apkVerification': apk_check,
        'versionMarker304Count': 2, 'preR8OnlyLeicaFlavorMarkersChanged': True,
        'normalizedDexCheckPassedForNoFunctionalSourceChanges': True,
        'apkMemberDeltaVs303': archive_delta,
        'signerMatchesFrozen303': True, 'labelAndLauncherVerified': True,
        'scopeMatchesFrozen303': True, 'sharedBuildAndSigningStateUnchanged': True,
        'processEnvironmentRestored': True, 'source303Unchanged': True,
        'source303InputsSHA256Before': input_snapshot,
        'source303InputsSHA256After': input_after,
        'phoneAccessed': False, 'zipBuilt': False,
    }
    HOST_VALIDATION_304.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt, validation


def main() -> int:
    receipt, validation = build()
    print(json.dumps({'receipt': receipt, 'validation': validation}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
