#!/usr/bin/env python3
"""Build and host-verify APK 0.302 from an isolated byte copy of app-src301."""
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
TASK = ROOT / 'work/callerfix302-20261025'
BASE_TASK = ROOT / 'work/diagnostics301-20261025'
SOURCE_301 = BASE_TASK / 'app-src301'
SOURCE_FREEZE_301 = BASE_TASK / 'source-freeze-301.json'
APK_301 = BASE_TASK / 'build-output-301/301/leica-camera-0.301-build301.apk'
REPORT_301 = APK_301.parent / 'report.json'
STATE_301 = APK_301.parent / 'build-state.json'
BUILD_RECEIPT_301 = BASE_TASK / 'build-receipt-301.json'
HOST_VALIDATION_301 = BASE_TASK / 'host-validation-301.json'
BUILD_300_SCRIPT = ROOT / 'work/legacy300-20261024/build_300.py'
SOURCE_302 = TASK / 'app-src302'
OUTPUT = TASK / 'build-output-302'
APK_302 = OUTPUT / '302/leica-camera-0.302-build302.apk'
SOURCE_FREEZE_302 = TASK / 'source-freeze-302.json'
BUILD_RECEIPT_302 = TASK / 'build-receipt-302.json'
HOST_VALIDATION_302 = TASK / 'host-validation-302.json'
VERSION_OLD = b'build=301;'
VERSION_NEW = b'build=302;'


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


def validate_301(builder, build301) -> tuple[list[dict[str, object]], str, dict[str, object], dict[str, object]]:
    for path in (SOURCE_FREEZE_301, APK_301, REPORT_301, STATE_301,
                 BUILD_RECEIPT_301, HOST_VALIDATION_301):
        if not path.is_file():
            raise RuntimeError(f'Missing immutable 301 input: {path}')
    freeze = load_json(SOURCE_FREEZE_301)
    rows = build301.file_rows(SOURCE_301)
    digest = build301.tree_hash(rows)
    if (freeze.get('versionCode'), freeze.get('versionName')) != (301, '0.301'):
        raise RuntimeError('Source freeze is not version 301')
    if Path(str(freeze.get('sourceDir', ''))).resolve() != SOURCE_301.resolve():
        raise RuntimeError('Source freeze does not bind app-src301')
    if freeze.get('sourceTreeSHA256') != digest or freeze.get('sourceCopyExact') is not True:
        raise RuntimeError('app-src301 differs from its frozen source receipt')
    receipt = load_json(BUILD_RECEIPT_301)
    if Path(str(receipt.get('apk', ''))).resolve() != APK_301.resolve() or receipt.get('apkSHA256') != sha(APK_301):
        raise RuntimeError('Frozen 301 receipt APK path/SHA mismatch')
    if Path(str(receipt.get('sourceDir', ''))).resolve() != SOURCE_301.resolve() or receipt.get('sourceTreeSHA256') != digest:
        raise RuntimeError('Frozen 301 build receipt source mismatch')
    report, state = load_json(REPORT_301), load_json(STATE_301)
    for row in (report, state):
        if (row.get('versionCode'), row.get('versionName')) != (301, '0.301'):
            raise RuntimeError('Frozen 301 APK report/state version mismatch')
        if Path(str(row.get('apk', ''))).resolve() != APK_301.resolve() or row.get('sha256') != sha(APK_301):
            raise RuntimeError('Frozen 301 APK report/state path/SHA mismatch')
        if row.get('label') != 'Leica camera' or row.get('launcherLabel') != 'Leica camera':
            raise RuntimeError('Frozen 301 application/launcher labels mismatch')
        if row.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
            raise RuntimeError('Frozen 301 Xposed scope mismatch')
    host = load_json(HOST_VALIDATION_301)
    if host.get('status') != 'PASS':
        raise RuntimeError('Frozen 301 host validation did not pass')
    apk_check = builder.verify_apk(builder.load_279_builder(), APK_301, report, 301)
    return rows, digest, freeze, report


def app_source_snapshot(build301) -> dict[str, object]:
    return {'treeSHA256': build301.tree_hash(build301.file_rows(SOURCE_301)),
            'freezeSHA256': sha(SOURCE_FREEZE_301), 'apkSHA256': sha(APK_301),
            'reportSHA256': sha(REPORT_301), 'stateSHA256': sha(STATE_301),
            'buildReceiptSHA256': sha(BUILD_RECEIPT_301),
            'hostValidationSHA256': sha(HOST_VALIDATION_301)}


def build() -> tuple[dict[str, object], dict[str, object]]:
    for path in (SOURCE_302, OUTPUT, SOURCE_FREEZE_302, BUILD_RECEIPT_302, HOST_VALIDATION_302):
        if path.exists():
            raise RuntimeError(f'Refusing to overwrite existing 302 output: {path}')
    if not BUILD_300_SCRIPT.is_file():
        raise RuntimeError(f'Missing existing builder: {BUILD_300_SCRIPT}')
    helper = import_module('build_301_helpers_for_302', BASE_TASK / 'build_301.py')
    helper.VERSION_OLD, helper.VERSION_NEW = VERSION_OLD, VERSION_NEW
    builder = helper.import_build300()
    builder.SOURCE_COPY = SOURCE_301
    rows301, digest301, freeze301, report301 = validate_301(builder, helper)
    original301 = app_source_snapshot(helper)
    if not (ROOT / 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar').is_file():
        raise RuntimeError('Existing Xposed compile jar missing; refusing builder side-effect copy')

    shutil.copytree(SOURCE_301, SOURCE_302, copy_function=shutil.copyfile)
    rows302 = helper.file_rows(SOURCE_302)
    digest302 = helper.tree_hash(rows302)
    if rows302 != rows301 or digest302 != digest301:
        raise RuntimeError('app-src302 is not a byte-identical copy of frozen app-src301')
    for row in rows302:
        new = SOURCE_302 / str(row['path'])
        old = SOURCE_301 / str(row['path'])
        if new.stat().st_dev == old.stat().st_dev and new.stat().st_ino == old.stat().st_ino:
            raise RuntimeError(f'app-src302 shares a source inode with frozen app-src301: {row["path"]}')

    source_freeze = {
        'variant': 'full', 'versionCode': 302, 'versionName': '0.302',
        'sourceDir': str(SOURCE_302), 'sourceTreeSHA256': digest302, 'sourceRows': rows302,
        'byteCopiedFrom': str(SOURCE_301), 'source301TreeSHA256': digest301,
        'source301Freeze': str(SOURCE_FREEZE_301), 'source301FreezeSHA256': sha(SOURCE_FREEZE_301),
        'sourceCopyExact': True, 'sourceCopyIndependentInodes': True,
        'codeChanges': [], 'buildMarkerAppliedByExistingBuilder': 'build=301; → build=302; in generated build input',
        'sourceFreezeCreatedBeforeBuild': True, 'phoneVerified': False, 'zipBuilt': False,
    }
    SOURCE_FREEZE_302.write_text(json.dumps(source_freeze, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    builder.SOURCE_COPY = SOURCE_302
    base = builder.load_279_builder()
    if Path(str(base.FULL_SOURCE)).resolve() != SOURCE_302.resolve():
        raise RuntimeError('Existing builder did not bind app-src302')
    generated = builder.generated_builder(base, 302, OUTPUT)
    if f'SRC=Path({str(SOURCE_302)!r})' not in generated or f'OUT=Path({str(OUTPUT)!r})' not in generated:
        raise RuntimeError('Generated builder source/output is not isolated under task 302')
    if 'OUT=TASK/' in generated or 'issuer_state.read_text()["versionCode"]+1' in generated:
        raise RuntimeError('Generated builder retains shared output/auto-version paths')

    shared_before = helper.shared_state_snapshot()
    shared_before.update({f'301:{k}': str(v) for k, v in app_source_snapshot(helper).items()})
    env_before, path_before = dict(os.environ), list(sys.path)
    try:
        apk, report, generated = builder.run_build(base, 302, OUTPUT)
    finally:
        os.environ.clear()
        os.environ.update(env_before)
        sys.path[:] = path_before
    shared_after = helper.shared_state_snapshot()
    shared_after.update({f'301:{k}': str(v) for k, v in app_source_snapshot(helper).items()})
    if shared_after != shared_before:
        changed = [key for key in shared_before if shared_before[key] != shared_after.get(key)]
        raise RuntimeError(f'Shared 301/build/signing state changed: {changed}')
    if helper.tree_hash(helper.file_rows(SOURCE_301)) != digest301:
        raise RuntimeError('Frozen app-src301 changed during APK302 build')
    if apk.resolve() != APK_302.resolve():
        raise RuntimeError(f'Builder emitted an unexpected APK path: {apk}')

    apk_check = builder.verify_apk(base, apk, report, 302)
    if report.get('signingPublicKeySha256') != report301.get('signingPublicKeySha256'):
        raise RuntimeError('APK302 signing public key differs from frozen 301')
    if report.get('label') != 'Leica camera' or report.get('launcherLabel') != 'Leica camera':
        raise RuntimeError('APK302 label or launcher label mismatch')
    if report.get('scope') != ['com.android.camera', 'com.miui.mediaeditor']:
        raise RuntimeError('APK302 LSPosed scope mismatch')
    class_delta = helper.compare_pre_r8_classes(OUTPUT / '302/classes', APK_301.parent / 'classes')
    archive_delta = helper.archive_compare(APK_302, APK_301)
    archive_delta['baselineDexSHA256'] = archive_delta.pop('dex300SHA256')
    archive_delta['builtDexSHA256'] = archive_delta.pop('dex301SHA256')
    archive_delta.pop('normalizedDexSHA256', None)
    archive_delta['normalizedDexEqualsBaseline'] = archive_delta.pop('normalizedDexEquals300')
    archive_delta['buildMarkerCount'] = archive_delta.pop('dexMarkerCount')
    build_input = OUTPUT / '302/LeicaFlavor.java'
    input_text = build_input.read_text(encoding='utf-8')
    if input_text.count('build=302;') != 2 or 'build=301;' in input_text:
        raise RuntimeError('Generated compile input does not contain exactly two build=302 markers')
    if class_delta.get('changedClasses') != ['com/kobbin/leicaflavor/LeicaFlavor.class'] or class_delta.get('changedMarkerCount') != 2:
        raise RuntimeError('Pre-R8 class delta is not limited to the two version markers')
    if not archive_delta.get('normalizedDexEqualsBaseline') or not archive_delta.get('launcherIconsByteIdentical'):
        raise RuntimeError('APK302 dex/icon comparison against 301 failed')

    receipt = {
        'versionCode': 302, 'versionName': '0.302', 'variant': 'full',
        'apk': str(APK_302), 'apkSHA256': sha(APK_302), 'apkBytes': APK_302.stat().st_size,
        'sourceDir': str(SOURCE_302), 'sourceTreeSHA256': digest302,
        'sourceFreeze': str(SOURCE_FREEZE_302), 'sourceFreezeSHA256': sha(SOURCE_FREEZE_302),
        'source301APK': str(APK_301), 'source301APK_SHA256': sha(APK_301),
        'source301Freeze': str(SOURCE_FREEZE_301), 'source301FreezeSHA256': sha(SOURCE_FREEZE_301),
        'builder': str(Path(__file__).resolve()), 'builderSHA256': sha(Path(__file__)),
        'generatedBuilderSHA256': sha_bytes(generated.encode('utf-8')),
        'preR8ClassDeltaVs301': class_delta, 'apkMemberDeltaVs301': archive_delta,
        'signerCertificateSHA256': apk_check['certificateSHA256'],
        'signingPublicKeySHA256': report['signingPublicKeySha256'],
        'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
        'scope': report['scope'], 'phoneVerified': False, 'zipBuilt': False,
    }
    BUILD_RECEIPT_302.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    validation = {
        'status': 'PASS', 'buildReceiptSHA256': sha(BUILD_RECEIPT_302),
        'sourceReceiptSHA256': sha(SOURCE_FREEZE_302), 'apkVerification': apk_check,
        'versionMarker302Count': 2, 'preR8OnlyLeicaFlavorMarkersChanged': True,
        'apkMemberDeltaVs301': archive_delta,
        'signerMatchesFrozen301': True, 'labelAndLauncherVerified': True,
        'scopeMatchesFrozen301': True, 'sharedBuildAndSigningStateUnchanged': True,
        'processEnvironmentRestored': True, 'source301Unchanged': True,
        'source301InputsSHA256Before': original301, 'source301InputsSHA256After': app_source_snapshot(helper),
        'phoneAccessed': False, 'zipBuilt': False,
    }
    HOST_VALIDATION_302.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt, validation


def main() -> int:
    receipt, validation = build()
    print(json.dumps({'receipt': receipt, 'validation': validation}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
