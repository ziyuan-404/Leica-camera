#!/usr/bin/env python3
"""Build and host-verify Leica adapter 0.300 from frozen 0.280 plus audited zoom fix."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / 'work/legacy300-20261024'
SOURCE = ROOT / 'work/k90-capacity-278-20261023/full-src'
SOURCE_COPY = TASK / 'app-src300'
FREEZE_279 = ROOT / 'work/startup279-20261023/full279-source-freeze.json'
FREEZE_280 = ROOT / 'work/ai-sdsr280-20261023/full280-source-freeze.json'
RESULT_279 = ROOT / 'work/startup279-20261023/full279-build-result.json'
RESULT_280 = ROOT / 'work/ai-sdsr280-20261023/full280-build-result.json'
APK_280 = ROOT / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261008/lsposed/280/leica-camera-0.280-build280.apk'
BASE_SCRIPT = ROOT / 'work/startup279-20261023/build_release_279.py'
OUTPUT = TASK / 'build-output-zoomfix'
REFERENCE_OUTPUT = TASK / 'build-output-zoomfix-reference280'
APK = OUTPUT / '300/leica-camera-0.300-build300.apk'
APK_REFERENCE = REFERENCE_OUTPUT / '280/leica-camera-0.280-build280.apk'
BUILD_RESULT = TASK / 'full300-zoomfix-build-result.json'
SOURCE_RECEIPT = TASK / 'full300-zoomfix-source-freeze.json'
HOST_VALIDATION = TASK / 'host-validation-300-zoomfix.json'
ZOOM_REVIEW = ROOT / 'work/m9-reference292-20261024/root-source-review292.json'
ZOOM_TABLE_RECEIPT = ROOT / 'work/m9-reference292-20261024/zoom-table-host-test292/receipt.json'
ZOOM_DONOR = ROOT / 'work/m9-reference292-20261024/app-src292'
ZOOM_DIFF = TASK / 'leica-flavor-zoomfix.diff'
ZOOM_TEST_DIR = TASK / 'zoom-table-host-test'
EXPECTED_CERT = 'f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
EXPECTED_PUBLIC_KEY = '93e0a6dea6fcf461c8fd3255198d7179b47cc64a9565a4a0235291fb2c2b318e'
EXPECTED_SCOPE = ['com.android.camera', 'com.miui.mediaeditor']
VERSION_OLD = b'build=280;'
VERSION_NEW = b'build=300;'


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def file_rows(root: Path) -> list[dict[str, object]]:
    if not root.is_dir():
        raise RuntimeError(f'Missing directory: {root}')
    rows = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise RuntimeError(f'Symlink is not allowed: {path}')
        if path.is_file():
            rows.append({'path': path.relative_to(root).as_posix(),
                         'size': path.stat().st_size, 'sha256': sha(path)})
    return rows


def tree_hash(rows: list[dict[str, object]]) -> str:
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return sha_bytes(encoded)


def load_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise RuntimeError(f'Missing receipt: {path}')
    return json.loads(path.read_text(encoding='utf-8'))


def verify_source_freezes() -> tuple[list[dict[str, object]], str, dict[str, object]]:
    rows = file_rows(SOURCE)
    digest = tree_hash(rows)
    freeze279, freeze280 = load_json(FREEZE_279), load_json(FREEZE_280)
    for version, freeze in ((279, freeze279), (280, freeze280)):
        if (freeze.get('variant'), freeze.get('versionCode'), freeze.get('versionName')) != (
                'full', version, f'0.{version}'):
            raise RuntimeError(f'Frozen {version} source receipt has the wrong version/variant')
        if freeze.get('sourceDir') != str(SOURCE):
            raise RuntimeError(f'Frozen {version} receipt names a different source tree')
        if freeze.get('sourceRows') != rows or freeze.get('sourceTreeSHA256') != digest:
            raise RuntimeError(f'Old source no longer matches immutable {version} freeze; stop')
    if freeze279.get('sourceTreeSHA256') != freeze280.get('sourceTreeSHA256'):
        raise RuntimeError('279/280 source freeze hashes differ; stop')

    results = []
    for version, path in ((279, RESULT_279), (280, RESULT_280)):
        result = load_json(path)
        if (result.get('versionCode'), result.get('versionName'), result.get('variant')) != (
                version, f'0.{version}', 'full'):
            raise RuntimeError(f'Frozen {version} build result has wrong version/variant')
        if result.get('sourceTreeSHA256') != digest:
            raise RuntimeError(f'Frozen {version} build used a different source tree')
        if result.get('signerCertificateSHA256') != EXPECTED_CERT:
            raise RuntimeError(f'Frozen {version} build has a different signing certificate')
        if result.get('signingPublicKeySHA256') != EXPECTED_PUBLIC_KEY:
            raise RuntimeError(f'Frozen {version} build has a different signing public key')
        if result.get('applicationLabel') != 'Leica camera' or result.get('scope') != EXPECTED_SCOPE:
            raise RuntimeError(f'Frozen {version} build does not match the Full app contract')
        old_apk = Path(str(result['apk']))
        if not old_apk.is_file() or sha(old_apk) != result.get('apkSHA256'):
            raise RuntimeError(f'Frozen {version} APK does not match its build receipt')
        results.append(result)
    if Path(str(results[1]['apk'])).resolve() != APK_280.resolve():
        raise RuntimeError('Frozen 0.280 result points at an unexpected APK')
    return rows, digest, {'279': freeze279, '280': freeze280,
                          'build279': results[0], 'build280': results[1]}


def verify_zoom_donor() -> dict[str, object]:
    review, test = load_json(ZOOM_REVIEW), load_json(ZOOM_TABLE_RECEIPT)
    if review.get('status') != 'root-approved-292-functional-zoom-source' or review.get('deviceTested') is not False:
        raise RuntimeError('292 zoom donor lacks the reviewed host-only source receipt')
    if (test.get('status') != 'passed-host-table-copy-check'
            or test.get('checkedMethods', {}).get('fallbackZoomStops') is not True
            or test.get('checkedMethods', {}).get('applyZoomFallback') is not True
            or test.get('checkedMethods', {}).get('normalizeTeleScale') is not True):
        raise RuntimeError('292 zoom helper donor has no passing table self-check')
    donor_rows = file_rows(ZOOM_DONOR)
    donor_hash = tree_hash(donor_rows)
    if donor_hash != review.get('sourceTreeSHA256'):
        raise RuntimeError('Audited 292 zoom donor source tree changed')
    donor = (ZOOM_DONOR / 'LeicaFlavor.java').read_text(encoding='utf-8')
    for marker in ('nativeTeleScale(String device)', 'normalizeTeleScale(String device,float reported)',
                   'fallbackZoomStops(String device,int mode,int cameraId,Object currentValue)',
                   'Only exact source 3.2 HAL tele scale is normalized'):
        if marker not in donor:
            raise RuntimeError(f'292 donor source is missing approved zoom marker: {marker}')
    return {'reviewPath': str(ZOOM_REVIEW), 'reviewSHA256': sha(ZOOM_REVIEW),
            'tableTestReceiptPath': str(ZOOM_TABLE_RECEIPT),
            'tableTestReceiptSHA256': sha(ZOOM_TABLE_RECEIPT),
            'sourceTreeSHA256': donor_hash, 'changedFiles': review.get('changedFiles'),
            'deviceTested': False}


def ensure_independent_copy(source_rows: list[dict[str, object]]) -> tuple[list[dict[str, object]], str]:
    copy_rows = file_rows(SOURCE_COPY)
    old_map = {str(row['path']): row for row in source_rows}
    new_map = {str(row['path']): row for row in copy_rows}
    if old_map.keys() != new_map.keys():
        raise RuntimeError('app-src300 inventory differs from the frozen 0.280 source')
    changed = {name for name in old_map if old_map[name] != new_map[name]}
    if changed != {'LeicaFlavor.java'}:
        raise RuntimeError(f'app-src300 must differ only in LeicaFlavor.java; got {sorted(changed)}')
    flavor = (SOURCE_COPY / 'LeicaFlavor.java').read_text(encoding='utf-8')
    for marker in ('installNezhaLensScale(loader,physicalDevice);', 'nativeTeleScale(String device)',
                   'normalizeTeleScale(String device,float reported)',
                   'fallbackZoomStops(String device,int mode,int cameraId,Object currentValue)',
                   'applyZoomFallback(String device,String method,SparseArray<Object> table)',
                   'Only exact source 3.2 HAL tele scale is normalized for '):
        if marker not in flavor:
            raise RuntimeError(f'app-src300 zoom compatibility delta is missing: {marker}')
    if ('installNezhaLensScale(ClassLoader loader) {' in flavor
            or 'installNezhaLensScale(ClassLoader loader,final String device)' not in flavor):
        raise RuntimeError('app-src300 fix is not bound to the pre-spoof physical device')
    for rel in old_map:
        original, copied = SOURCE / rel, SOURCE_COPY / rel
        if original.stat().st_dev == copied.stat().st_dev and original.stat().st_ino == copied.stat().st_ino:
            raise RuntimeError(f'app-src300 shares a file inode with frozen source: {rel}')
    return copy_rows, tree_hash(copy_rows)


def load_279_builder():
    spec = importlib.util.spec_from_file_location('build_release_279_for_300', BASE_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError('Could not load established 279 build pattern')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FULL_SOURCE = SOURCE_COPY
    return module


def generated_builder(base, version: int, output: Path) -> str:
    text = base.generated_builder('full')
    expected_source = f'SRC=Path({str(SOURCE_COPY)!r})'
    if text.count(expected_source) != 1:
        raise RuntimeError('Established builder source anchor changed; stop and review')
    old_out = "OUT=TASK/'evidence/leica-moment-nezha28/resume-20261008/lsposed'"
    if text.count(old_out) != 1:
        raise RuntimeError('Established builder output anchor changed; stop and review')
    text = text.replace(old_out, f'OUT=Path({str(output)!r})', 1)
    auto = "    version=max([86]+[int(p.name) for p in independent.iterdir() if p.is_dir() and p.name.isdigit()]+[json.loads(state.read_text())['versionCode'] if state.exists() else 86]+[int(p.name) for p in OUT.iterdir() if p.is_dir() and p.name.isdigit()])+1"
    issuer = '    if issuer_state.exists(): version=max(version,json.loads(issuer_state.read_text())["versionCode"]+1)'
    if text.count(auto) != 1 or text.count(issuer) != 1:
        raise RuntimeError('Established builder version-selection block changed; stop and review')
    text = text.replace(auto, f'    version={version}', 1).replace(issuer, '    if issuer_state.exists(): pass', 1)
    compile(text, str(BASE_SCRIPT), 'exec')
    if str(SOURCE_COPY) not in text or str(output) not in text or f'version={version}' not in text:
        raise RuntimeError('Generated builder did not retain pinned source/output/version')
    if "OUT=TASK/'evidence/leica-moment-nezha28/resume-20261008/lsposed'" in text:
        raise RuntimeError('Generated builder could write into the shared APK output tree')
    return text


def run_build(base, version: int, output: Path) -> tuple[Path, dict[str, object], str]:
    if output.exists():
        raise RuntimeError(f'Refusing to overwrite build directory: {output}')
    builder = generated_builder(base, version, output)
    output.mkdir(parents=True)
    env = dict(os.environ, LEICA_LOCAL_ONLY='0')
    env.pop('LEICA_LOCAL_ONLY_BASE_VERSION', None)
    os.environ.update(env)
    build237_parent = ROOT / 'work/compat234-20261019'
    if str(build237_parent) not in sys.path:
        sys.path.insert(0, str(build237_parent))
    exec(compile(builder, str(BASE_SCRIPT), 'exec'), {'__name__': '__main__'})
    build_dir = output / str(version)
    apk = build_dir / f'leica-camera-0.{version}-build{version}.apk'
    report_path, state_path = build_dir / 'report.json', build_dir / 'build-state.json'
    if not apk.is_file() or not report_path.is_file() or not state_path.is_file():
        raise RuntimeError(f'Builder {version} did not emit APK, report, and state')
    report, state = load_json(report_path), load_json(state_path)
    for row in (report, state):
        if (row.get('versionCode'), row.get('versionName')) != (version, f'0.{version}'):
            raise RuntimeError(f'Generated builder {version} state has a wrong version')
        if Path(str(row.get('apk', ''))).resolve() != apk.resolve() or row.get('sha256') != sha(apk):
            raise RuntimeError(f'Generated builder {version} APK path/SHA does not match state')
        if row.get('label') != 'Leica camera' or row.get('launcherLabel') != 'Leica camera':
            raise RuntimeError(f'Generated builder {version} label changed')
        if row.get('scope') != EXPECTED_SCOPE or row.get('originalCameraApkModified') is not False:
            raise RuntimeError(f'Generated builder {version} scope/original Camera claim changed')
        if row.get('signingPublicKeySha256') != EXPECTED_PUBLIC_KEY:
            raise RuntimeError(f'Generated builder {version} signing key differs from baseline')
    return apk, report, builder


def normalized_dex(data: bytes) -> bytes:
    if not data.startswith(b'dex\n'):
        raise RuntimeError('classes.dex has an invalid DEX header')
    if len(VERSION_OLD) != len(VERSION_NEW):
        raise RuntimeError('Version marker lengths differ; normalization unavailable')
    if data.count(VERSION_NEW) != 2:
        raise RuntimeError('Expected exactly two build=300 strings in DEX')
    import struct
    import zlib
    normalized = bytearray(data.replace(VERSION_NEW, VERSION_OLD))
    normalized[12:32] = hashlib.sha1(normalized[32:]).digest()
    struct.pack_into('<I', normalized, 8, zlib.adler32(normalized[12:]) & 0xffffffff)
    return bytes(normalized)


def compare_classes(path_new: Path, path_old: Path) -> dict[str, object]:
    new_rows, old_rows = file_rows(path_new), file_rows(path_old)
    new_map = {str(row['path']): path_new / str(row['path']) for row in new_rows}
    old_map = {str(row['path']): path_old / str(row['path']) for row in old_rows}
    if new_map.keys() != old_map.keys():
        raise RuntimeError('Version 300/reference 280 pre-R8 class inventories differ')
    changed = []
    for rel in sorted(new_map):
        current, previous = new_map[rel].read_bytes(), old_map[rel].read_bytes()
        if current == previous:
            continue
        if rel != 'com/kobbin/leicaflavor/LeicaFlavor.class':
            raise RuntimeError(f'Unexpected version 300/reference 280 class differs: {rel}')
        if current.count(VERSION_NEW) != 2 or current.replace(VERSION_NEW, VERSION_OLD) != previous:
            raise RuntimeError('LeicaFlavor.class differs beyond the two build marker strings')
        changed.append(rel)
    if changed != ['com/kobbin/leicaflavor/LeicaFlavor.class']:
        raise RuntimeError(f'Expected only version marker class difference, got {changed}')
    return {'referenceClassTreeSHA256': tree_hash(old_rows),
            'version300ClassTreeSHA256': tree_hash(new_rows),
            'onlyVersionMarkerClassChanged': changed}


def archive_differences(new_apk: Path, old_apk: Path) -> dict[str, object]:
    allowed = {'AndroidManifest.xml', 'classes.dex', 'META-INF/ANDROIDD.RSA',
               'META-INF/ANDROIDD.SF', 'META-INF/MANIFEST.MF'}
    with zipfile.ZipFile(new_apk) as new, zipfile.ZipFile(old_apk) as old:
        if new.testzip() is not None or old.testzip() is not None:
            raise RuntimeError('APK ZIP integrity failed')
        new_names, old_names = set(new.namelist()), set(old.namelist())
        if new_names != old_names:
            raise RuntimeError('APK resource member inventory changed')
        changed = sorted(name for name in new_names if new.read(name) != old.read(name))
        unexpected = [name for name in changed if name not in allowed]
        if unexpected:
            raise RuntimeError(f'Unexpected APK member byte changes: {unexpected}')
        return {'sameMemberInventory': True, 'changedMembers': changed,
                'nonRuntimeAndSignatureMembersByteIdentical': True}


def host_table_check(base, output: Path) -> dict[str, object]:
    classes = output / '300/classes'
    shim = ZOOM_TEST_DIR / 'android/util/SparseArray.java'
    test = ZOOM_TEST_DIR / 'com/kobbin/leicaflavor/ZoomTableHostTest.java'
    for path in (shim, test):
        if not path.is_file():
            raise RuntimeError(f'Missing host zoom test input: {path}')
    test_text = test.read_text(encoding='utf-8')
    if 'actual compiled 300 fallback' not in test_text:
        test.write_text(test_text.replace('actual compiled 292 fallback', 'actual compiled 300 fallback'), encoding='utf-8')
    host_classes = TASK / 'zoom-table-host-test' / 'classes300'
    if host_classes.exists():
        raise RuntimeError(f'Refusing to overwrite host test classes: {host_classes}')
    host_classes.mkdir(parents=True)
    jdk = base.JDK
    bt = base.BT
    api = ROOT / 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar'
    modern_api = ROOT / 'work/release231-20261018/api102/api-102.0.0-classes.jar'
    android = Path('/Users/kobbin/.local/android-sdk/platforms/android-34/android.jar')
    env = dict(os.environ, JAVA_HOME=str(jdk), PATH=str(jdk / 'bin') + os.pathsep + os.environ.get('PATH', ''))
    cp = os.pathsep.join(map(str, (shim.parent.parent, classes, android, api, modern_api)))
    subprocess.run([str(jdk / 'bin/javac'), '--release', '8', '-proc:none', '-cp', cp,
                    '-d', str(host_classes), str(shim), str(test)], check=True, capture_output=True, text=True, env=env)
    runtime_cp = os.pathsep.join(map(str, (host_classes, shim.parent.parent, classes, android, api, modern_api)))
    run = subprocess.run([str(jdk / 'bin/java',), '-cp', runtime_cp,
                          'com.kobbin.leicaflavor.ZoomTableHostTest'],
                         check=True, capture_output=True, text=True, env=env)
    if 'PASS:' not in run.stdout:
        raise RuntimeError(f'Zoom table host check did not report PASS: {run.stdout}{run.stderr}')
    return {'status': 'passed-host-table-copy-check', 'stdout': run.stdout.strip(),
            'hostTestSource': str(test), 'hostTestSHA256': sha(test),
            'testShimSHA256': sha(shim), 'compiledClassesTreeSHA256': tree_hash(file_rows(host_classes)),
            'checkedMethods': ['fallbackZoomStops', 'applyZoomFallback', 'nativeTeleScale', 'normalizeTeleScale'],
            'phoneVerified': False}


def verify_apk(base, apk: Path, report: dict[str, object], version: int) -> dict[str, object]:
    env = dict(os.environ, JAVA_HOME=str(base.JDK), PATH=str(base.JDK / 'bin') + os.pathsep + os.environ.get('PATH', ''))
    badging = subprocess.run([str(base.BT / 'aapt'), 'dump', 'badging', str(apk)],
                             check=True, capture_output=True, text=True, env=env).stdout
    for expected in (f"versionCode='{version}' versionName='0.{version}'", "application-label:'Leica camera'"):
        if expected not in badging:
            raise RuntimeError(f'aapt badging missing expected field for {version}: {expected}')
    if not re.search(r"launchable-activity:.*label='Leica camera'", badging):
        raise RuntimeError(f'APK {version} launcher label is not Leica camera')
    if not re.search(r"application:.*icon='res/mipmap-anydpi-v26/ic_launcher.xml'", badging):
        raise RuntimeError(f'APK {version} application icon mapping changed')
    signature = subprocess.run([str(base.BT / 'apksigner'), 'verify', '--print-certs', str(apk)],
                               check=True, capture_output=True, text=True, env=env).stdout
    match = re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)', signature)
    if not match or match.group(1).lower() != EXPECTED_CERT:
        raise RuntimeError(f'APK {version} signer differs from frozen 279/280 certificate')
    with zipfile.ZipFile(apk) as archive:
        if archive.testzip() is not None:
            raise RuntimeError(f'APK {version} ZIP integrity failure')
        if archive.read('META-INF/xposed/scope.list').decode().splitlines() != EXPECTED_SCOPE:
            raise RuntimeError(f'APK {version} Xposed scope list changed')
        if any(item.startswith('de/robv/') for item in archive.namelist()):
            raise RuntimeError(f'APK {version} contains unrelocated legacy Xposed classes')
    return {'versionCode': version, 'versionName': f'0.{version}', 'apkSHA256': sha(apk),
            'apkBytes': apk.stat().st_size, 'certificateSHA256': match.group(1).lower(),
            'label': report['label'], 'launcherLabel': report['launcherLabel'],
            'scope': EXPECTED_SCOPE, 'badgingVersionLabelVerified': True}


def self_check() -> dict[str, object]:
    rows, digest, prior = verify_source_freezes()
    copy_rows, copy_digest = ensure_independent_copy(rows)
    donor = verify_zoom_donor()
    base = load_279_builder()
    b280 = generated_builder(base, 280, REFERENCE_OUTPUT)
    b300 = generated_builder(base, 300, OUTPUT)
    diff = subprocess.run(['diff', '-u', str(SOURCE / 'LeicaFlavor.java'),
                           str(SOURCE_COPY / 'LeicaFlavor.java')], capture_output=True, text=True).stdout
    if not diff:
        raise RuntimeError('Expected audited LeicaFlavor zoom delta is empty')
    return {'status': 'PASS', 'sourceTreeSHA256': digest, 'sourceCopyTreeSHA256': copy_digest,
            'sourceRows': len(rows), 'onlyChangedSourceFile': 'LeicaFlavor.java',
            'independentInodes': True, 'zoomDonor': donor,
            'freezes279and280Agree': True, 'reference280BuilderCompiles': True,
            'builder300Compiles': True, 'isolatedOutputs': [str(REFERENCE_OUTPUT), str(OUTPUT)],
            'prior279ApkSHA256': prior['build279']['apkSHA256'],
            'prior280ApkSHA256': prior['build280']['apkSHA256'],
            'built300Exists': APK.is_file(), 'phoneAccessed': False, 'zipBuilt': False}


def build() -> dict[str, object]:
    if any(path.exists() for path in (OUTPUT, REFERENCE_OUTPUT, BUILD_RESULT, HOST_VALIDATION)):
        raise RuntimeError('Refusing to overwrite zoomfix build output or receipt')
    source_rows, source_hash, previous = verify_source_freezes()
    copy_rows, copy_hash = ensure_independent_copy(source_rows)
    donor = verify_zoom_donor()
    diff_run = subprocess.run(['diff', '-u', str(SOURCE / 'LeicaFlavor.java'),
                               str(SOURCE_COPY / 'LeicaFlavor.java')], check=False, capture_output=True, text=True)
    if diff_run.returncode not in (0, 1) or not diff_run.stdout:
        raise RuntimeError('Could not create the one-file zoom fix source diff')
    ZOOM_DIFF.write_text(diff_run.stdout, encoding='utf-8')
    diff_hash = sha(ZOOM_DIFF)
    base = load_279_builder()
    source_receipt = {
        'variant': 'full', 'versionCode': 300, 'versionName': '0.300',
        'sourceDir': str(SOURCE), 'sourceTreeSHA256': source_hash, 'sourceRows': source_rows,
        'sourceCopy': str(SOURCE_COPY), 'sourceCopyTreeSHA256': copy_hash,
        'sourceCopyIndependentInodes': True, 'changedFiles': ['LeicaFlavor.java'],
        'changeSummary': 'Root-approved 292 zoom compatibility fix adapted to old 280 callback ABI; no 291/292 color source included',
        'sourceDiffPath': str(ZOOM_DIFF), 'sourceDiffSHA256': diff_hash,
        'zoomDonor': donor, 'previousVersions': [279, 280],
        'sourceFreezeCreatedBeforeBuild': True, 'phoneVerified': False, 'formalZipBuilt': False,
    }
    if SOURCE_RECEIPT.exists():
        prior_receipt = load_json(SOURCE_RECEIPT)
        for key in ('sourceTreeSHA256', 'sourceCopyTreeSHA256', 'sourceDiffSHA256', 'zoomDonor', 'changedFiles'):
            if prior_receipt.get(key) != source_receipt.get(key):
                raise RuntimeError(f'Existing pre-build source receipt does not match current source: {key}')
    else:
        SOURCE_RECEIPT.write_text(json.dumps(source_receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    reference_apk, reference_report, reference_builder = run_build(base, 280, REFERENCE_OUTPUT)
    apk, report, builder = run_build(base, 300, OUTPUT)
    ref_check = verify_apk(base, reference_apk, reference_report, 280)
    apk_check = verify_apk(base, apk, report, 300)
    class_delta = compare_classes(OUTPUT / '300/classes', REFERENCE_OUTPUT / '280/classes')
    current_dex = (OUTPUT / '300/dex/classes.dex').read_bytes()
    ref_dex = (REFERENCE_OUTPUT / '280/dex/classes.dex').read_bytes()
    normalized = normalized_dex(current_dex)
    if normalized != ref_dex:
        raise RuntimeError('Version 300 DEX differs from same zoom source built at 280 beyond marker strings')
    byte_delta_vs_old = archive_differences(apk, APK_280)
    # Retain only launcher resources and compare their bytes with the frozen 280 receipt.
    with zipfile.ZipFile(apk) as archive:
        icon_hashes = {name: sha_bytes(archive.read(name)) for name in archive.namelist()
                       if name.startswith('res/') and ('ic_launcher' in name or 'ic_launcher_round' in name)}
    if not icon_hashes or icon_hashes != previous['build280'].get('iconResourceSHA256'):
        raise RuntimeError('0.300 Leica red icon resources differ from frozen 0.280')
    table_result = host_table_check(base, OUTPUT)
    build_result = {
        'versionCode': 300, 'versionName': '0.300', 'variant': 'full',
        'apk': str(apk), 'apkSHA256': sha(apk), 'apkBytes': apk.stat().st_size,
        'sourceDir': str(SOURCE), 'sourceTreeSHA256': source_hash,
        'sourceCopy': str(SOURCE_COPY), 'sourceCopyTreeSHA256': copy_hash,
        'sourceCopyIndependentInodes': True, 'sourceFreeze300': str(SOURCE_RECEIPT),
        'sourceFreeze300SHA256': sha(SOURCE_RECEIPT), 'sourceDiffPath': str(ZOOM_DIFF),
        'sourceDiffSHA256': diff_hash, 'changedFiles': ['LeicaFlavor.java'],
        'changeSummary': 'Audited per-device zoom ratio compatibility only',
        'referenceZoomfix280APK': str(reference_apk), 'referenceZoomfix280APKCheck': ref_check,
        'generatedBuilderSHA256': sha_bytes(builder.encode()),
        'generatedBuilderReference280SHA256': sha_bytes(reference_builder.encode()),
        'preR8ClassDeltaVsSameSource280': class_delta,
        'dex': {'reference280SHA256': sha_bytes(ref_dex), 'version300SHA256': sha_bytes(current_dex),
                'normalized300EqualsSameSource280': True, 'normalizedSHA256': sha_bytes(normalized),
                'changedStrings': 2},
        'frozen280ArchiveByteEvidence': byte_delta_vs_old,
        'signerCertificateSHA256': apk_check['certificateSHA256'],
        'signingPublicKeySHA256': EXPECTED_PUBLIC_KEY,
        'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
        'iconResourceSHA256': icon_hashes, 'scope': EXPECTED_SCOPE,
        'originalCameraApkModified': False, 'phoneVerified': False, 'formalZipBuilt': False,
    }
    BUILD_RESULT.write_text(json.dumps(build_result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    HOST_VALIDATION.write_text(json.dumps({
        'status': 'PASS', 'buildResultSHA256': sha(BUILD_RESULT),
        'sourceReceiptSHA256': sha(SOURCE_RECEIPT), 'zoomTableHostTest': table_result,
        'apkVerification': apk_check, 'normalizedDexMatchesSameSource280': True,
        'nonManifestNonDexNonSignatureAPKMembersIdenticalToFrozen280': True,
        'phoneAccessed': False, 'zipBuilt': False,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return build_result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--self-check', action='store_true')
    actions.add_argument('--build', action='store_true')
    args = parser.parse_args()
    result = self_check() if args.self_check else build()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
