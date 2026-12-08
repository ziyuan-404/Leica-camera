#!/usr/bin/env python3
"""Rebuild frozen308 Java sources with309 version markers only."""
import contextlib
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.dont_write_bytecode = True
TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
PREVIOUS = ROOT / 'work/myron4050-20261026'
SOURCE = TASK / 'app-src309'
OUTPUT = TASK / 'build-output-309'
APK = OUTPUT / '309/leica-camera-0.309-build309.apk'
OLD_APK = PREVIOUS / 'build-output-308/308/leica-camera-0.308-build308.apk'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


helper = load('previous308build', PREVIOUS / 'build_308.py')
sha = helper.sha


def save(name, row):
    (TASK / name).write_text(json.dumps(row, ensure_ascii=False, indent=2) + '\n')


def main():
    for p in (SOURCE, OUTPUT, TASK / 'source-freeze-309.json', TASK / 'build-receipt-309.json'):
        if p.exists():
            raise FileExistsError(p)
    baseline = json.loads((PREVIOUS / 'build-receipt-308.json').read_text())
    host = json.loads((PREVIOUS / 'host-validation-308.json').read_text())
    freeze = json.loads((PREVIOUS / 'source-freeze-308.json').read_text())
    assert baseline['apkSHA256'] == sha(OLD_APK)
    assert host['buildReceiptSHA256'] == sha(PREVIOUS / 'build-receipt-308.json')
    assert baseline['sourceFreezeSHA256'] == sha(PREVIOUS / 'source-freeze-308.json')
    b307 = load('history307for309', ROOT / 'work/history306-20261025/build_307.py')
    old_source = PREVIOUS / 'app-src308'
    assert b307.file_rows(old_source) == freeze['sourceRows']
    shutil.copytree(old_source, SOURCE, copy_function=shutil.copy2)
    rows = b307.file_rows(SOURCE)
    assert rows == freeze['sourceRows']
    assert all((SOURCE / r['path']).stat().st_ino != (old_source / r['path']).stat().st_ino for r in rows)
    save('source-freeze-309.json', {'versionCode': 309, 'versionName': '0.309',
         'sourceDir': str(SOURCE), 'copiedFrom': str(old_source), 'sourceRows': rows,
         'sourceTreeSHA256': b307.tree_hash(rows), 'independentInodes': True,
         'functionalJavaChanges': [], 'createdBeforeBuild': True})
    builder = load('builder300for309', ROOT / 'work/legacy300-20261024/build_300.py')
    builder.SOURCE_COPY = SOURCE
    builder.VERSION_OLD, builder.VERSION_NEW = b'build=308;', b'build=309;'
    base = builder.load_279_builder()
    assert 'EditorTaskHistory.java' not in base.FULL_NAMES
    base.FULL_NAMES = tuple(base.FULL_NAMES) + ('EditorTaskHistory.java',)
    with (TASK / 'build-stdout-309.log').open('x') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        apk, report, generated = builder.run_build(base, 309, OUTPUT)
        assert apk == APK
        verified = builder.verify_apk(base, apk, report, 309)
        classes = builder.compare_classes(APK.parent / 'classes', OLD_APK.parent / 'classes')
        delta = builder.archive_differences(APK, OLD_APK)
        assert builder.normalized_dex((APK.parent / 'dex/classes.dex').read_bytes()) == (OLD_APK.parent / 'dex/classes.dex').read_bytes()
        history = b307.run_editor_history_self_check(base, APK.parent / 'classes')
    assert b307.file_rows(SOURCE) == rows and b307.file_rows(old_source) == rows
    with zipfile.ZipFile(APK) as new, zipfile.ZipFile(OLD_APK) as old:
        icons = [n for n in new.namelist() if n.startswith('res/') and 'ic_launcher' in n]
        assert icons and all(new.read(n) == old.read(n) for n in icons)
    result = {'versionCode': 309, 'versionName': '0.309', 'apk': str(APK),
              'apkSHA256': sha(APK), 'apkBytes': APK.stat().st_size,
              'sourceDir': str(SOURCE), 'sourceFileCount': len(rows),
              'sourceFreezeSHA256': sha(TASK / 'source-freeze-309.json'),
              'baselineBuildReceiptSHA256': sha(PREVIOUS / 'build-receipt-308.json'),
              'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
              'scope': report['scope'], 'apkVerification': verified,
              'onlyVersionMarkerClassChanged': classes['onlyVersionMarkerClassChanged'],
              'classTree309SHA256': classes['version300ClassTreeSHA256'],
              'classTree308SHA256': classes['referenceClassTreeSHA256'],
              'normalizedDexMatches308AfterVersionMarker': True,
              'launcherIconsByteIdenticalTo308': True, 'apkMemberDeltaVs308': delta,
              'editorTaskHistoryMainSelfCheck': history, 'deviceVerified': False}
    save('build-receipt-309.json', result)
    save('host-validation-309.json', {'status': 'PASS_HOST_ONLY',
         'buildReceiptSHA256': sha(TASK / 'build-receipt-309.json'),
         'sourceFreezeSHA256': result['sourceFreezeSHA256'], 'apkSHA256': result['apkSHA256'],
         'versionCode': 309, 'versionName': '0.309', 'phoneAccessed': False, 'deviceVerified': False})
    print('PASS_HOST_ONLY', APK, result['apkSHA256'])


if __name__ == '__main__':
    main()
