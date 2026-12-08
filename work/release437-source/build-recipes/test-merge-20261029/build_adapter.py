#!/usr/bin/env python3
"""Validate or build the TEST-merged adapter; never package a module ZIP."""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path('/Volumes/d/18pm_camera')
TASK = ROOT / 'work/test-merge-20261029'
SOURCE = TASK / 'app-src'
BASELINE = ROOT / 'work/release318-20261029/app-src318'
EXTRA = ('EditorTaskHistory.java', 'StartupProperties.java', 'PhysicalIdentity.java',
         'DisplayIdentity.java', 'RearNativeMenu.java')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    history = load('merge_history', ROOT / 'work/history306-20261025/build_307.py')
    builder = load('merge_builder', ROOT / 'work/legacy300-20261024/build_300.py')
    receipt = json.loads((TASK / 'merge-receipt.json').read_text())
    assert receipt['upstreamCommit'] == 'fdd9071387d0c1653d7e14a98e2bda9c3e58eacb'
    original = {r['path']: r['sha256'] for r in history.file_rows(BASELINE)}
    rows = history.file_rows(SOURCE)
    current = {r['path']: r['sha256'] for r in rows}
    recorded = {r['path']: r for r in receipt['appChanges']}
    assert current.keys() - original.keys() == {k for k, v in recorded.items() if v['baseSHA256'] is None}
    assert not original.keys() - current.keys()
    changed = {k for k in original.keys() & current.keys() if original[k] != current[k]}
    assert changed == {k for k, v in recorded.items() if v['baseSHA256'] is not None}
    for name, row in recorded.items():
        assert original.get(name) == row['baseSHA256'] and current[name] == row['candidateSHA256'], name
    builder.SOURCE_COPY = SOURCE
    base = builder.load_279_builder()
    assert not set(EXTRA) & set(base.FULL_NAMES)
    base.FULL_NAMES = tuple(base.FULL_NAMES) + EXTRA
    for name in base.FULL_NAMES:
        assert (SOURCE / name).is_file(), name
    return history, builder, base, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='build only after a version has been reserved')
    args = parser.parse_args()
    history, builder, base, rows = prepare()
    if not args.build:
        generated = builder.generated_builder(base, 999, TASK / 'never-created-build-check')
        assert all(repr(name) in generated for name in EXTRA)
        print('PASS: merged source, complete Java roster and isolated builder; no APK or version created')
        return
    reservation_path = TASK / 'version-reservation.json'
    reservation = json.loads(reservation_path.read_text())
    version = reservation['versionCode']
    if not isinstance(version, int) or version <= 318 or reservation.get('versionName') != f'0.{version}':
        raise ValueError('Reserve and verify an unused version above 318 before building')
    occupied = set(base.tracked_versions())
    for path in (ROOT / 'zip').glob('*'):
        occupied.update(int(n) for n in re.findall(r'(?i)build(\d+)', path.name))
    for path in (ROOT / 'work').glob('*/version-reservation.json'):
        if path == reservation_path:
            continue
        data = json.loads(path.read_text())
        if isinstance(data.get('versionCode'), int):
            occupied.add(data['versionCode'])
    if version <= max(occupied):
        raise ValueError(f'Version {version} is not above occupied version {max(occupied)}')
    output = TASK / f'build-output-{version}'
    result = TASK / f'build-receipt-{version}.json'
    log_path = TASK / f'build-{version}.log'
    if output.exists() or result.exists() or log_path.exists():
        raise RuntimeError('Refusing to overwrite an existing build')
    with log_path.open('x') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        apk, report, _ = builder.run_build(base, version, output)
        verified = builder.verify_apk(base, apk, report, version)
        editor = history.run_editor_history_self_check(base, apk.parent / 'classes')
        cp = os.pathsep.join(map(str, (apk.parent / 'classes', history.ANDROID_JAR,
                                       history.XPOSED_API, history.MODERN_API)))
        trial = subprocess.run([str(base.JDK / 'bin/java'), '-cp', cp,
                                'com.kobbin.leicaflavor.MomentTrial'],
                               capture_output=True, text=True, check=True)
    assert history.file_rows(SOURCE) == rows
    out = {'status': 'PASS_HOST_ONLY', 'versionCode': version, 'versionName': f'0.{version}',
           'apk': str(apk), 'apkSHA256': sha(apk), 'sourceRows': rows,
           'sourceTreeSHA256': history.tree_hash(rows), 'apkVerification': verified,
           'editorHistory': editor, 'momentTrialOutput': trial.stdout.strip(),
           'deviceVerified': False, 'zipBuilt': False}
    result.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print('PASS_HOST_ONLY', apk, out['apkSHA256'])


if __name__ == '__main__':
    main()
