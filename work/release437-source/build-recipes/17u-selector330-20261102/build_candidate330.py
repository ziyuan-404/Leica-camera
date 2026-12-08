#!/usr/bin/env python3
"""Build and verify the isolated 17U selector 0.330 host APK; never use a device or build a release ZIP."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = Path('/Volumes/d/18pm_camera')
TASK = ROOT / 'work/17u-selector330-20261102'
SOURCE = TASK / 'app-src'
ADAPTER = ROOT / 'work/test-merge-20261029/build_adapter.py'
RESOURCES_R = TASK / 'resources-src/R.java'
BASELINE_TASK = ROOT / 'work/m10r-ui327-20261101'
BASELINE_SOURCE = BASELINE_TASK / 'app-src'
BASELINE_RECEIPT = BASELINE_TASK / 'apk-candidate-receipt-327.json'
VERSION = 330
EXPECTED_CERT = 'f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
EXPECTED_SCOPE = ['com.android.camera', 'com.miui.mediaeditor']
ASSET_NAME = 'assets/m10r-legendary/r4-bottom-resource-container.zip'
ASSET_SHA = 'ad227a08ac54737652257a47c250de539b728fb26062ad096dec9be9b862ce53'
ASSET_SIZE = 96460666
BASELINE_ASSET_SHA = '90934e62bc9fb8d95c94b23630f0d101939767fd95dc29dcdd40cdae64e678de'
BASELINE_ASSET_SIZE = 86565853
GATES = {
    'M10RLegendStylePanel.java': {
        'CANDIDATE_INTEGRATION_ENABLED': True,
        'BOTTOM_CONTROL_HOOK_GATE': True,
        'BOTTOM_CONTROL_CALLSITE_GATE': True,
        'M10R_CAPTURE_GATE': True,
    },
    'M10RComponent256Byte3Producer.java': {'CANDIDATE_INTEGRATION_ENABLED': True},
    'LegendaryBottomControlCandidate.java': {'GATE_ENABLED': True},
    'M10RStyleMarkerPreserver.java': {
        'CANDIDATE_INTEGRATION_ENABLED': True,
        'STYLE_MARKER_INTEGRATION_ENABLED': True,
    },
    'M10RStyleExifNoteMerge.java': {'CANDIDATE_ENABLED': True},
}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load existing build helper: {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_file_hashes(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in root.rglob('*'):
        if path.is_file():
            result[path.relative_to(root).as_posix()] = sha(path)
    return result


def verify_resource_asset(apk_path: Path, expected_size: int, expected_sha: str) -> None:
    with zipfile.ZipFile(apk_path, 'r') as archive:
        entries = [entry for entry in archive.infolist() if entry.filename == ASSET_NAME]
        if (len(entries) != 1 or entries[0].compress_type != zipfile.ZIP_STORED
                or entries[0].file_size != expected_size):
            raise RuntimeError(f'{apk_path.name} does not contain exactly one pinned STORED resource asset')
        digest = hashlib.sha256()
        with archive.open(entries[0]) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
        if digest.hexdigest() != expected_sha:
            raise RuntimeError(f'{apk_path.name} resource asset SHA differs from its pinned receipt')


def gate_state() -> dict[str, bool]:
    result: dict[str, bool] = {}
    for filename, fields in GATES.items():
        text = (SOURCE / filename).read_text(encoding='utf-8')
        for field, expected in fields.items():
            match = re.search(r'\b' + re.escape(field) + r'\s*=\s*(true|false)\s*;', text)
            if not match or (match.group(1) == 'true') is not expected:
                raise RuntimeError(f'explicit integration gate is not {expected}: {filename}:{field}')
            result[f'{filename}:{field}'] = expected
    selection = (SOURCE / 'M10RSelectionState.java').read_text(encoding='utf-8')
    if not re.search(r'\bM10R_ROUTE_READY\s*=\s*true\s*;', selection):
        raise RuntimeError('M10R route readiness remains closed in the candidate copy')
    result['M10R_ROUTE_READY'] = True
    if len(result) != 10 or not all(result.values()):
        raise RuntimeError('not all nine integration gates and route readiness are explicitly enabled')
    return result


def occupied_versions(root: Path) -> set[int]:
    found: set[int] = set()
    for path in (root / 'zip').glob('*'):
        found.update(int(value) for value in re.findall(r'(?i)build(\d+)', path.name))
    for path in (root / 'work').glob('*/version-reservation.json'):
        if path == TASK / 'version-reservation.json':
            continue
        try:
            value = json.loads(path.read_text(encoding='utf-8')).get('versionCode')
            if isinstance(value, int):
                found.add(value)
        except Exception:
            continue
    for path in (root / 'work').glob('*/build-output-*/*'):
        if path.is_dir() and path.name.isdecimal():
            found.add(int(path.name))
    return found


def main() -> None:
    reservation = json.loads((TASK / 'version-reservation.json').read_text(encoding='utf-8'))
    if reservation.get('versionCode') != VERSION or reservation.get('versionName') != '0.330':
        raise RuntimeError('task-local version reservation does not match 330')
    occupied = occupied_versions(ROOT)
    if VERSION in occupied or max(occupied, default=0) >= VERSION:
        raise RuntimeError('version 330 became occupied before APK build')
    gates = gate_state()
    ui_check = load('selector_contracts_330', TASK / 'verify_selector_contracts_330.py')
    ui_check.main()

    expected_source_changes = {
        'InplaceResourcesContract.java',
        'LegendaryBottomControlCandidate.java',
        'M10RLegendStylePanel.java',
        'M10RResourceArchiveBootstrap.java',
        'M10RResourceCarrier.java',
        'M10RPickerOpenRequests.java',
        'M10RPickerBaselineRebind.java',
        'M10RLegacyPickerPolicy.java',
        ASSET_NAME,
    }
    baseline_source_hashes = source_file_hashes(BASELINE_SOURCE)
    source_hashes = source_file_hashes(SOURCE)
    source_changes = sorted(path for path in baseline_source_hashes.keys() | source_hashes.keys()
                            if baseline_source_hashes.get(path) != source_hashes.get(path))
    if set(source_changes) != expected_source_changes or len(source_hashes) != 62:
        raise RuntimeError(f'330 isolated source differs outside reviewed legacy-entry UI scope: {source_changes}')

    baseline_receipt = json.loads(BASELINE_RECEIPT.read_text(encoding='utf-8'))
    baseline_apk = Path(baseline_receipt['apk'])
    if (baseline_receipt.get('versionCode') != 327
            or baseline_receipt.get('versionName') != '0.327'
            or baseline_receipt.get('applicationLabel') != 'Leica camera'
            or baseline_receipt.get('launcherLabel') != 'Leica camera'
            or baseline_receipt.get('signerCertificateSHA256') != EXPECTED_CERT
            or baseline_receipt.get('scope') != EXPECTED_SCOPE
            or baseline_receipt.get('resourceAsset') != {
                'entry': ASSET_NAME, 'method': 'STORED',
                'size': BASELINE_ASSET_SIZE, 'sha256': BASELINE_ASSET_SHA
            }
            or sha(baseline_apk) != baseline_receipt.get('apkSHA256')):
        raise RuntimeError('frozen 327 APK receipt/pins do not match the required baseline')
    verify_resource_asset(baseline_apk, BASELINE_ASSET_SIZE, BASELINE_ASSET_SHA)

    resource_receipt = json.loads((TASK / 'resource-receipt.json').read_text(encoding='utf-8'))
    if (resource_receipt.get('stockApkSHA256') != '4637b77d5b365260f8089318179206d42d0ba842fb08109f203f1ea9d3908f63'
            or resource_receipt.get('assetSHA256') != ASSET_SHA
            or resource_receipt.get('assetSize') != ASSET_SIZE
            or resource_receipt.get('carrierMembers') != 5470
            or resource_receipt.get('executableIncluded') is not False
            or resource_receipt.get('bottomSidecarUnchanged327') is not True):
        raise RuntimeError('17U carrier receipt does not match the reviewed resource-only input')
    helper = load('selector_resource_asset_packager_330', TASK / 'package_resource_assets.py')
    if helper.SOURCE_SHA256 != ASSET_SHA or helper.SOURCE_SIZE != ASSET_SIZE:
        raise RuntimeError('candidate asset pins differ between the receipt and package helper')
    helper.verify_source()
    local_work = TASK / 'local-build-work'
    if local_work.is_symlink() or not local_work.is_dir() or any(local_work.iterdir()):
        raise RuntimeError('R4 candidate archive workspace is missing, unsafe, or not empty')

    # The reviewed resource R table is separate from the named Java sources used by the existing builder.
    generated_r = SOURCE / 'R.java'
    if not RESOURCES_R.is_file():
        raise RuntimeError('R table input is missing')
    if generated_r.exists():
        if sha(generated_r) != sha(RESOURCES_R):
            raise RuntimeError('existing isolated R.java differs from the reviewed 330 resource table')
    else:
        shutil.copy2(RESOURCES_R, generated_r)

    adapter = load('build_adapter_319_for_t76_330', ADAPTER)
    history, builder, base, baseline_rows = adapter.prepare()
    if builder.sha(ROOT / 'work/test-merge-20261029/build-output-319/319/leica-camera-0.319-build319.apk') != \
            '19a45904d814fc95045e2491895879f4554ba5c485ca3fe377a303a34bc66254':
        raise RuntimeError('frozen 319 APK pin changed')
    builder.SOURCE_COPY = SOURCE
    base.FULL_SOURCE = SOURCE
    generated = sorted(path.name for path in SOURCE.glob('*.java')
                       if path.name not in {'LeicaFlavor.java', 'LegacyEntry.java', 'ModernEntry.java'})
    base.FULL_NAMES = tuple(dict.fromkeys((*base.FULL_NAMES, *generated)))
    for name in base.FULL_NAMES:
        if not (SOURCE / name).is_file():
            raise RuntimeError(f'Java roster entry is missing from the isolated source: {name}')

    source_rows = history.file_rows(SOURCE)
    source_digest = history.tree_hash(source_rows)
    output = TASK / f'build-output-{VERSION}'
    build_dir = output / str(VERSION)
    if output.exists():
        raise RuntimeError('refusing to overwrite an existing build output')
    log_path = TASK / f'build-{VERSION}.log'
    if log_path.exists():
        raise RuntimeError('refusing to overwrite an existing build log')
    with log_path.open('x', encoding='utf-8') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        apk, report, _ = builder.run_build(base, VERSION, output)
        builder.verify_apk(base, apk, report, VERSION)

    # Append the verified 17U resource carrier as a STORED asset, then align and sign the APK candidate.
    marker = local_work / helper.WORKSPACE_MARKER
    with marker.open('x', encoding='utf-8') as stream:
        stream.write(helper.WORKSPACE_VALUE)
    unsigned_copy = local_work / 'unsigned.apk'
    if unsigned_copy.exists():
        raise RuntimeError('refusing to overwrite unsigned workspace archive')
    shutil.copyfile(build_dir / 'unsigned.apk', unsigned_copy)
    packaged_unsigned = helper.append_resource_package(unsigned_copy)
    aligned = build_dir / 'aligned-r4.apk'
    final_apk = build_dir / f'leica-camera-0.{VERSION}-build{VERSION}-17U-selector-T76-enabled.apk'
    env = dict(os.environ, JAVA_HOME=str(base.JDK),
               PATH=str(base.JDK / 'bin') + os.pathsep + os.environ.get('PATH', ''))
    for command in (
        [base.BT / 'zipalign', '-f', '4', packaged_unsigned, aligned],
        [base.BT / 'apksigner', 'sign', '--ks', '/Users/kobbin/.android/debug.keystore',
         '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', final_apk, aligned],
        [base.BT / 'apksigner', 'verify', '--print-certs', final_apk],
    ):
        done = subprocess.run([str(part) for part in command], env=env, capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(f"candidate APK command failed ({done.returncode}): {done.stdout}{done.stderr}")
        if command[0] == base.BT / 'apksigner' and 'verify' in command:
            cert_match = re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)', done.stdout)
            if not cert_match or cert_match.group(1).lower() != EXPECTED_CERT:
                raise RuntimeError('final resource-bearing candidate signature differs from frozen 319 signer')

    final_verification = builder.verify_apk(base, final_apk, report, VERSION)
    baseline319_apk = ROOT / 'work/test-merge-20261029/build-output-319/319/leica-camera-0.319-build319.apk'
    icon_hashes = base.launcher_icon_hashes(final_apk)
    if icon_hashes != base.launcher_icon_hashes(baseline319_apk):
        raise RuntimeError('candidate launcher icon resource bytes differ from frozen 319')
    if icon_hashes != base.launcher_icon_hashes(baseline_apk):
        raise RuntimeError('candidate launcher icon resource bytes differ from frozen 327')
    if (final_verification.get('label') != baseline_receipt['applicationLabel']
            or final_verification.get('launcherLabel') != baseline_receipt['launcherLabel']
            or final_verification.get('certificateSHA256') != baseline_receipt['signerCertificateSHA256']):
        raise RuntimeError('candidate label/launcher/certificate differs from frozen 327')
    verify_resource_asset(final_apk, ASSET_SIZE, ASSET_SHA)

    apk_sha = sha(final_apk)
    receipt = {
        'status': 'PASS_HOST_APK_CANDIDATE', 'versionCode': VERSION, 'versionName': '0.330',
        'apk': str(final_apk), 'apkSHA256': apk_sha, 'apkBytes': final_apk.stat().st_size,
        'sourceDir': str(SOURCE), 'sourceTreeSHA256': source_digest, 'sourceFileCount': len(source_rows),
        'sourceChanges': source_changes,
        'buildLog': str(log_path), 'buildLogSHA256': sha(log_path),
        'baseline319ApkSHA256': sha(baseline319_apk),
        'baseline327ApkSHA256': sha(baseline_apk),
        'baseline327Receipt': str(BASELINE_RECEIPT),
        'baseline327ResourceAsset': {
            'entry': ASSET_NAME, 'method': 'STORED',
            'size': BASELINE_ASSET_SIZE, 'sha256': BASELINE_ASSET_SHA
        },
        'builderIntermediateApkSHA256': sha(apk), 'iconResourcesMatchBaseline327': True,
        'gates': gates, 'applicationLabel': 'Leica camera', 'launcherLabel': 'Leica camera',
        'iconResourceSHA256': icon_hashes, 'scope': EXPECTED_SCOPE,
        'signerCertificateSHA256': EXPECTED_CERT,
        'resourceAsset': {'entry': ASSET_NAME, 'method': 'STORED', 'size': ASSET_SIZE, 'sha256': ASSET_SHA},
        'resourceReceipt': str(TASK / 'resource-receipt.json'),
        'resourceReceiptSHA256': sha(TASK / 'resource-receipt.json'),
        'uiContractCheck': 'PASS',
        'uiAndPolicyChecks': 'PASS production pending/baseline tests, exact legacy target policy tests, and 17U selector contract checks',
        'legacyPickerEntryGuard': {
            'methods': ['Activity.startActivity(Intent)',
                        'Activity.startActivityForResult(Intent,int,Bundle)'],
            'scope': 'exact com.android.camera caller package and defining loader plus exact legacy Activity ComponentName',
            'oemActivityPhysicallyRemoved': False,
        },
        'apkVerification': final_verification,
        'phoneVerified': False, 'adbUsed': False, 'providerOrStillCapture': False,
        'releaseZipBuilt': False,
    }
    receipt_path = TASK / 'apk-candidate-receipt-330.json'
    if receipt_path.exists() or (TASK / 'REPORT-330.md').exists():
        raise RuntimeError('refusing to overwrite the 330 receipt or report')
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    (TASK / 'REPORT-330.md').write_text(
        '# 17U selector UI APK candidate 0.330\n\n'
        'Built from the isolated 329 source and frozen 327 install baseline. Exact tagged d3 picker calls are consumed before owner/resource checks; only an exact mode-256 owner opens the 17U selector. The retained stock d3 smali invokes Context.startActivity(Intent); the standard Activity implementation routes that through startActivityForResult, and both Activity entry methods carry the same exact caller/component guard. Unrelated callers are left alone. Labels read M3/M10R/M9; M10R support, producer and shutter guards are unchanged. Pending preparation remains weakly owned, deduplicated per Activity and capped at 30 seconds.\n\n'
        'No phone or ADB was used, and no release ZIP was built; this is a host APK candidate only. The OEM APK remains untouched and signed as before; this candidate blocks the known runtime launch path rather than physically deleting the OEM Activity class. M10R remains a M9-derived local experiment, not native M10-R algorithm equivalence.\n\n'
        f'- APK: `{final_apk}`\n- SHA-256: `{apk_sha}`\n'
        f'- Isolated source SHA-256: `{source_digest}`\n'
        f'- Label / launcher: `Leica camera` / `Leica camera`\n'
        f'- Version: `0.330` / build 330; signing certificate: `{EXPECTED_CERT}`\n'
        f'- Source changes from frozen 327: `{", ".join(source_changes)}`\n'
        f'- Exact launch policy, M10R label/support gates, pending/baseline behavior, protected readback/shutter and stock-resource checks: `passed`.\n'
        f'- Icon resource hashes match frozen 327: `true`; 327 baseline asset pin verified separately as `{BASELINE_ASSET_SHA}` ({BASELINE_ASSET_SIZE} bytes).\n'
        f'- Candidate asset: exactly one STORED entry, {ASSET_SIZE} bytes, SHA-256 `{ASSET_SHA}`\n'
        f'- Nine gates and route readiness: all enabled in this candidate only.\n'
        f'- Receipt: `{receipt_path}`\n- Release ZIP built: `false`; device verified: `false`.\n',
        encoding='utf-8')
    print('PASS_HOST_APK_CANDIDATE')
    print('APK', final_apk)
    print('SHA256', apk_sha)
    print('RECEIPT', receipt_path)


if __name__ == '__main__':
    main()
