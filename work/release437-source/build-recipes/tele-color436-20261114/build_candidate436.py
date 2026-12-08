#!/usr/bin/env python3
"""Build and verify 0.436 against the frozen 0.434 app source and signer."""
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
SOURCE = TASK / 'app-src'
PREVIOUS = TASK.parent / 'camera-fix434-20261114'
VERSION = 436
VERSION_NAME = f'0.{VERSION}'
REMOVED_APP_SOURCES = {'MomentActivation.java', 'MomentTrial.java', 'MomentLicense.java'}
APP_CHANGES = {'M9NeutralCorrection.java', 'M9NeutralPostprocess.java'}


def without_local_activation(generator, base, version, output):
    text = generator(base, version, output)
    old_checks = (
        "print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentTrial').strip(),flush=True)\n"
        "code=run(TASK.parents[1]/'sh/generate_activation_key.sh').strip()\n"
        "print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentLicense',code,public).strip(),flush=True)\n"
    )
    old_report = (
        "trialFreeUses=3,trialModes=['M3','M9'],trialCharge='official-processing-complete; shared; persistent task IDs',"
        "activationSeconds=600,activationUse='first-redemption; permanent local grant',"
    )
    text = base.replace_once(text, old_checks, '', 'removed local activation self-tests and issuer')
    return base.replace_once(text, old_report, '', 'removed local activation report fields')


def main():
    spec = importlib.util.spec_from_file_location(
        'build_helpers', ROOT / 'work/17u-selector330-20261102/build_candidate330.py')
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    helpers.TASK = TASK
    reservation = json.loads((TASK / 'version-reservation.json').read_text())
    if reservation != {'versionCode': VERSION, 'versionName': VERSION_NAME}:
        raise ValueError('Incorrect local version reservation')
    workspace = TASK / 'local-build-work'
    output = TASK / f'build-output-{VERSION}'
    log_path = TASK / f'build-{VERSION}.log'
    receipt_path = TASK / f'apk-candidate-receipt-{VERSION}.json'
    for path in (workspace, output, log_path, receipt_path):
        if path.exists():
            raise FileExistsError(f'Refusing to replace existing build material: {path}')
    occupied = helpers.occupied_versions(ROOT)
    if VERSION <= max(occupied, default=0):
        raise ValueError(f'{VERSION} is not above occupied versions: {sorted(occupied)}')

    adapter = helpers.load('adapter', ROOT / 'work/test-merge-20261029/build_adapter.py')
    history, builder, base, _ = adapter.prepare()
    previous_receipt = json.loads((PREVIOUS / 'apk-candidate-receipt-434.json').read_text())
    previous_apk = Path(previous_receipt['apk'])
    previous_rows = history.file_rows(PREVIOUS / 'app-src')
    if ((previous_receipt['versionCode'], previous_receipt['versionName']) != (434, '0.434')
            or history.tree_hash(previous_rows) != previous_receipt['sourceTreeSHA256']
            or helpers.sha(previous_apk) != previous_receipt['apkSHA256']):
        raise ValueError('Frozen 434 source or APK does not match its receipt')
    rows = history.file_rows(SOURCE)
    before = {row['path']: row['sha256'] for row in previous_rows}
    after = {row['path']: row['sha256'] for row in rows}
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    if not APP_CHANGES:
        raise ValueError('Set APP_CHANGES to the reviewed color source delta before building')
    if changed != APP_CHANGES:
        raise ValueError(f'Unexpected source delta from 434: {sorted(changed)}')
    if REMOVED_APP_SOURCES & after.keys():
        raise ValueError('Local activation source classes must stay absent')

    builder.SOURCE_COPY = SOURCE
    base.FULL_SOURCE = SOURCE
    base.FULL_NAMES = tuple(dict.fromkeys(
        (*(name for name in base.FULL_NAMES if (SOURCE / name).is_file()),
         *sorted(path.name for path in SOURCE.glob('*.java')
                 if path.name not in {'LeicaFlavor.java', 'LegacyEntry.java', 'ModernEntry.java'}))))
    generator = builder.generated_builder
    builder.generated_builder = lambda base, version, output: without_local_activation(generator, base, version, output)
    with log_path.open('x') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        apk, report, _ = builder.run_build(base, VERSION, output)
        builder.verify_apk(base, apk, report, VERSION)

    packager = helpers.load('resource_packager', TASK.parent / 'pudding-ultra426-20261111/package_resource_assets.py')
    packager.SOURCE = SOURCE / packager.ENTRY_NAME
    packager.BUILD_ROOT = workspace
    workspace.mkdir()
    (workspace / packager.WORKSPACE_MARKER).write_text(packager.WORKSPACE_VALUE)
    unsigned = workspace / 'unsigned.apk'
    shutil.copy2(apk.parent / 'unsigned.apk', unsigned)
    packaged = packager.append_resource_package(unsigned)
    aligned = apk.parent / 'aligned-r4.apk'
    final = apk.parent / f'leica-camera-{VERSION_NAME}-build{VERSION}-Telephoto-Color-Test.apk'
    env = dict(os.environ, JAVA_HOME=str(base.JDK),
               PATH=str(base.JDK / 'bin') + os.pathsep + os.environ.get('PATH', ''))
    for command in (
        [base.BT / 'zipalign', '-f', '4', packaged, aligned],
        [base.BT / 'apksigner', 'sign', '--ks', '/Users/kobbin/.android/debug.keystore',
         '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--out', final, aligned],
        [base.BT / 'apksigner', 'verify', '--print-certs', final],
    ):
        subprocess.run(list(map(str, command)), env=env, check=True, capture_output=True, text=True)
    verified = builder.verify_apk(base, final, report, VERSION)
    if verified['certificateSHA256'] != helpers.EXPECTED_CERT:
        raise ValueError('Candidate certificate differs from the established signing certificate')
    if base.launcher_icon_hashes(final) != base.launcher_icon_hashes(previous_apk):
        raise ValueError('Candidate launcher icon differs from 434')
    helpers.verify_resource_asset(final, helpers.ASSET_SIZE, helpers.ASSET_SHA)
    if history.file_rows(SOURCE) != rows:
        raise ValueError('Source changed during build')
    receipt = {
        'status': 'PASS_HOST_APK_CANDIDATE', 'versionCode': VERSION, 'versionName': VERSION_NAME,
        'apk': str(final), 'apkSHA256': helpers.sha(final), 'apkBytes': final.stat().st_size,
        'sourceDir': str(SOURCE), 'sourceRows': rows, 'sourceChangesFrom434': sorted(changed),
        'baseline434ApkSHA256': previous_receipt['apkSHA256'], 'sourceTreeSHA256': history.tree_hash(rows),
        'apkVerification': verified, 'deviceVerified': False, 'releaseZipBuilt': False,
    }
    with receipt_path.open('x') as stream:
        stream.write(json.dumps(receipt, indent=2) + '\n')
    print(receipt['status'], final, receipt['apkSHA256'])


if __name__ == '__main__':
    main()
