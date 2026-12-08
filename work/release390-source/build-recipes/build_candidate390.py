#!/usr/bin/env python3
"""Build only the 0.390 APK from the byte-identical 389 App source tree."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True

ROOT = Path('/Volumes/d/18pm_camera')
TASK = Path(__file__).resolve().parent
SOURCE_389 = ROOT / 'work/series4060-build389-20261104/app-src'
SOURCE = TASK / 'app-src'
BASELINE_RECEIPT_PATH = ROOT / 'work/series4060-build389-20261104/apk-candidate-receipt-389.json'
BASELINE_MODULE_RECEIPT_PATH = ROOT / 'work/series4060-build389-20261104/module-receipt389.json'
RESERVATION_PATH = TASK / 'reservation.json'
VERSION = 390
VERSION_NAME = '0.390'
BASELINE_VERSION = 389
BASELINE_VERSION_NAME = '0.389'
EXPECTED_CERT = 'f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
UI_ASSET_REL = 'assets/legend-bokeh/bokeh-ui.ap_'
UI_ASSET_SHA = '97cf740e3391a146d824c8b225236936e9afcaa1e1f94b8e4312e97c33e2b0c3'


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load helper: {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f'missing or unsafe file: {path}')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def tree_rows(root: Path, original) -> list[dict]:
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError(f'missing or unsafe source tree: {root}')
    rows = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise RuntimeError(f'symlink in source tree: {path}')
        if path.is_file():
            rows.append({'path': path.relative_to(root).as_posix(),
                         'size': path.stat().st_size, 'sha256': sha(path)})
    return rows


def source_tree_hash(rows: list[dict]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()


def main() -> None:
    reservation = json.loads(RESERVATION_PATH.read_text(encoding='utf-8'))
    if (reservation.get('version') != VERSION or reservation.get('baseline') != 389):
        raise RuntimeError('390 reservation does not match the failed-389 recovery plan')
    if (TASK / 'apk-candidate-receipt-390.json').exists() or (TASK / 'apk-candidate-receipt-390.json').is_symlink():
        raise FileExistsError('refusing to overwrite apk-candidate-receipt-390.json')
    for path in (TASK / 'build-output-390', TASK / 'local-build-work',
                 TASK / 'build-390.log', TASK / 'verify_selector_contracts390.py'):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f'refusing to overwrite build material: {path}')

    baseline = json.loads(BASELINE_RECEIPT_PATH.read_text(encoding='utf-8'))
    module = json.loads(BASELINE_MODULE_RECEIPT_PATH.read_text(encoding='utf-8'))
    if (baseline.get('status') != 'PASS_HOST_APK_VERSION_ONLY' or
            baseline.get('versionCode') != BASELINE_VERSION or baseline.get('versionName') != BASELINE_VERSION_NAME or
            baseline.get('deviceVerified') is not False or baseline.get('releaseZipBuilt') is not False):
        raise RuntimeError('389 APK receipt is not the expected isolated host baseline')
    if (module.get('status') != 'PASS_HOST_FOUR4060_389_MODULE' or
            module.get('candidateVersion') != 389 or module.get('apkSHA256') != baseline.get('apkSHA256') or
            module.get('phoneVerified') is not False):
        # The 389 candidate module receipt must be the matching four-device source assembly.
        raise RuntimeError('389 module receipt does not match the source baseline')
    baseline_apk = Path(baseline['apk'])
    if sha(baseline_apk) != baseline['apkSHA256']:
        raise RuntimeError('389 baseline APK SHA mismatch')

    # Copy, rather than hard-link, so the local build cannot mutate the frozen 389 source.
    if not SOURCE.exists():
        shutil.copytree(SOURCE_389, SOURCE)
    original = load('builder_helpers390', ROOT / 'work/17u-selector330-20261102/build_candidate330.py')
    original.TASK = TASK
    original.SOURCE = SOURCE
    rows = tree_rows(SOURCE, original)
    recorded_rows = baseline.get('sourceRows')
    if [r for r in rows if r['path'] != 'M10RResourceArchiveBootstrap.java'] != [r for r in recorded_rows if r['path'] != 'M10RResourceArchiveBootstrap.java']:
        raise RuntimeError('390 source changes exceed the camera UID fix')
    if next(r for r in rows if r['path'] == 'M10RResourceArchiveBootstrap.java') == next(r for r in recorded_rows if r['path'] == 'M10RResourceArchiveBootstrap.java'):
        raise RuntimeError('390 camera UID fix missing')
    if not all(original.gate_state().values()):
        raise RuntimeError('389 admission gate state changed in the source copy')

    adapter = load('build_adapter390', ROOT / 'work/test-merge-20261029/build_adapter.py')
    history, builder, base, _ = adapter.prepare()
    builder.SOURCE_COPY = SOURCE
    base.FULL_SOURCE = SOURCE
    excluded = {'LeicaFlavor.java', 'LegacyEntry.java', 'ModernEntry.java'}
    base.FULL_NAMES = tuple(dict.fromkeys((*base.FULL_NAMES, *sorted(
        path.name for path in SOURCE.glob('*.java') if path.name not in excluded
    ))))
    build_rows = history.file_rows(SOURCE)
    if ([{'path': row['path'], 'size': row['size'], 'sha256': row['sha256']} for row in build_rows]
            != rows):
        raise RuntimeError('390 build source rows differ from the candidate source')
    occupied = original.occupied_versions(ROOT)
    if VERSION in occupied or max(occupied, default=0) >= VERSION:
        raise RuntimeError(f'version 390 is occupied or no longer highest: {sorted(occupied)}')

    output = TASK / 'build-output-390'
    log_path = TASK / 'build-390.log'
    with log_path.open('x', encoding='utf-8') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        apk, report, _ = builder.run_build(base, VERSION, output)
        builder.verify_apk(base, apk, report, VERSION)

    packager_source = ROOT / 'work/series4060-build389-20261104/package_resource_assets389.py'
    packager_path = TASK / 'package_resource_assets390.py'
    if not packager_path.exists():
        shutil.copy2(packager_source, packager_path)
    elif packager_path.is_symlink() or sha(packager_path) != sha(packager_source):
        raise RuntimeError('existing local 390 resource packager differs from the frozen 389 packager')
    packager = load('resource_packager390', packager_path)
    packager.verify_source()
    if sha(SOURCE / UI_ASSET_REL) != UI_ASSET_SHA:
        raise RuntimeError('pinned 389 bokeh UI asset changed in the inherited source tree')
    with zipfile.ZipFile(SOURCE / UI_ASSET_REL) as ui:
        if ui.testzip() or set(ui.namelist()) != {
            'res/Gj9.xml', 'res/bWF1.xml', 'res/szJ.xml', 'res/-Vp.xml', 'res/VgG.xml',
            'res/IQC.xml', 'res/v0W.xml', 'resources.arsc', 'res/p55.webp', 'res/g7o.webp', 'res/Omv.xml'
        }:
            raise RuntimeError('inherited bokeh UI asset member set changed')

    workspace = TASK / 'local-build-work'
    workspace.mkdir()
    (workspace / packager.WORKSPACE_MARKER).write_text(packager.WORKSPACE_VALUE, encoding='utf-8')
    unsigned = workspace / 'unsigned.apk'
    shutil.copy2(apk.parent / 'unsigned.apk', unsigned)
    packaged = packager.append_resource_package(unsigned)
    with zipfile.ZipFile(packaged, 'a') as archive:
        if UI_ASSET_REL in archive.namelist():
            raise RuntimeError('bokeh UI resource asset already exists in the packaged archive')
        archive.write(SOURCE / UI_ASSET_REL, UI_ASSET_REL, compress_type=zipfile.ZIP_STORED)
    final = apk.parent / 'Leica-camera-0.390-build390-Four-Device-M10R-Offline.apk'
    aligned = apk.parent / 'aligned-390.apk'
    env = dict(os.environ, JAVA_HOME=str(base.JDK), PATH=str(base.JDK / 'bin') + os.pathsep + os.environ.get('PATH', ''))
    for command in (
        [base.BT / 'zipalign', '-f', '4', packaged, aligned],
        [base.BT / 'apksigner', 'sign', '--ks', '/Users/kobbin/.android/debug.keystore',
         '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', final, aligned],
        [base.BT / 'apksigner', 'verify', '--print-certs', final],
    ):
        subprocess.run(list(map(str, command)), env=env, check=True, capture_output=True, text=True)

    if sha(final) == baseline['apkSHA256']:
        raise RuntimeError('390 APK unexpectedly equals the 389 APK')
    original.verify_resource_asset(final, original.ASSET_SIZE, original.ASSET_SHA)
    with zipfile.ZipFile(final) as archive:
        entry = archive.getinfo(UI_ASSET_REL)
        if (entry.compress_type != zipfile.ZIP_STORED or
                entry.file_size != (SOURCE / UI_ASSET_REL).stat().st_size or
                hashlib.sha256(archive.read(UI_ASSET_REL)).hexdigest() != UI_ASSET_SHA):
            raise RuntimeError('390 APK bokeh UI resource asset SHA mismatch')
    verified = builder.verify_apk(base, final, report, VERSION)
    if (verified.get('versionCode') != VERSION or verified.get('versionName') != VERSION_NAME or
            verified.get('certificateSHA256') != EXPECTED_CERT or
            verified.get('label') != 'Leica camera' or verified.get('launcherLabel') != 'Leica camera'):
        raise RuntimeError(f'390 APK metadata failed: {verified}')
    icons = base.launcher_icon_hashes(final)
    if icons != baseline.get('iconResourceSHA256'):
        raise RuntimeError('390 launcher icon resource hashes differ from the frozen 389 APK')
    if history.file_rows(SOURCE) != build_rows:
        raise RuntimeError('390 source tree changed during compilation')

    receipt = {
        'status': 'PASS_HOST_APK_UID_FIX',
        'versionCode': VERSION, 'versionName': VERSION_NAME,
        'apk': str(final), 'apkSHA256': sha(final), 'apkBytes': final.stat().st_size,
        'sourceDir': str(SOURCE), 'sourceRows': rows,
        'sourceChangesFrom389': ['M10RResourceArchiveBootstrap.java'], 'sourceTreeSHA256': history.tree_hash(build_rows),
        'baseline389ApkSHA256': baseline['apkSHA256'],
        'baseline389SourceTreeSHA256': baseline['sourceTreeSHA256'],
        'baseline389ApkReceiptSHA256': sha(BASELINE_RECEIPT_PATH),
        'reservationSHA256': sha(RESERVATION_PATH),
        'apkVerification': verified, 'signerCertificateSHA256': verified['certificateSHA256'],
        'applicationLabel': verified['label'], 'launcherLabel': verified['launcherLabel'],
        'iconResourceSHA256': icons, 'iconMatches389': True,
        'inheritedBokehUiAssetSHA256': UI_ASSET_SHA,
        'inheritedM10RResourceAssetSHA256': original.ASSET_SHA,
        'localResourcePackager': str(packager_path.relative_to(ROOT)),
        'localResourcePackagerSHA256': sha(packager_path),
        'deviceVerified': False, 'moduleStaged': False, 'releaseZipBuilt': False,
    }
    receipt_path = TASK / 'apk-candidate-receipt-390.json'
    with receipt_path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    print('PASS_HOST_APK_UID_FIX', final, receipt['apkSHA256'])


if __name__ == '__main__':
    main()
