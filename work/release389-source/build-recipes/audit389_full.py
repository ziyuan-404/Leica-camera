#!/usr/bin/env python3
"""Bind the 389 kit to the frozen 387 baseline and compare its control flow to 388."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import tarfile

ROOT = Path('/Volumes/d/18pm_camera')
D388 = ROOT / 'work/series4060-build388-20261104'
D = ROOT / 'work/series4060-build389-20261104'
BASE = ROOT / 'work/series4060-build387-20261103/candidate-r1/module'
TARGET = D / 'candidate/module'
RECOVERY = '/data/adb/leica-389-recovery'
UPLOAD = '/data/local/tmp/leica-389'
OUT = D / 'audit389-full.json'


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def json_file(path):
    assert path.is_file() and not path.is_symlink(), path
    return json.loads(path.read_text())


def module_rows(path):
    result = {}
    for item in path.rglob('*'):
        if item.is_symlink():
            raise AssertionError(f'symlink in module tree: {item}')
        if item.is_file():
            result[item.relative_to(path).as_posix()] = sha(item)
    return result


def manifest(data):
    result = {}
    for line in data.decode().splitlines():
        value, name = line.split('  ', 1)
        assert re.fullmatch(r'[0-9a-f]{64}', value) and name not in result
        result[name] = value
    return result


def value(script, key):
    match = re.search(r'(?m)^' + re.escape(key) + r'=(.*)$', script)
    assert match, key
    return match.group(1)


def list_value(script, key):
    raw = value(script, key)
    words = shlex.split(raw)
    assert len(words) == 1, (key, words)
    return words[0].split()


def shell_hash_table(script, name):
    start = script.index(name + '() {')
    end = script.index('\n  *) return 1;; esac; }', start) + len('\n  *) return 1;; esac; }')
    table = {}
    for line in script[start:end].splitlines():
        match = re.match(r"\s*(.+?)\) printf '%s\\n' '([0-9a-f]{64})';;", line)
        if match:
            key = match.group(1)
            assert key not in table, key
            table[key] = match.group(2)
    return table


def normalize_controlflow(script):
    # Shield full SHA tokens before replacing candidate version numbers.
    script = re.sub(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])', '<SHA256>', script)
    script = re.sub(r'(?<!\d)(388|389)(?!\d)', '<CANDIDATE>', script)
    script = re.sub(r'(?m)^RECOVERY=.*$', 'RECOVERY=<RECOVERY>', script)
    script = re.sub(r'(?m)^UPLOAD=.*$', 'UPLOAD=<UPLOAD>', script)
    return script


def check_tar(path, switch, expected_manifest_name, target_manifest, is_new):
    expected_members = set(list_value(switch, 'DELTA_MEMBERS' if is_new else 'RESTORE_MEMBERS'))
    with tarfile.open(path) as archive:
        members = archive.getmembers()
        actual_members = {member.name for member in members}
        assert len(members) == len(actual_members), 'duplicate tar path'
        assert actual_members == expected_members, (actual_members ^ expected_members)
        assert all(member.isfile() and not member.issym() and not member.islnk() for member in members)
        assert expected_manifest_name in actual_members
        for member in members:
            if member.name in target_manifest:
                payload = archive.extractfile(member).read()
                assert sha_bytes(payload) == target_manifest[member.name], member.name
        bundle = json.loads(archive.extractfile(expected_manifest_name).read())
    return bundle, sorted(actual_members)


def main():
    old_switch_path = D388 / 'deploy-kit/388-switch.sh'
    switch_path = D / 'deploy-kit/389-switch.sh'
    delta_path = D / 'deploy-kit/389-delta.tar'
    restore_path = D / 'deploy-kit/389-restore.tar'
    old_script, script = old_switch_path.read_text(), switch_path.read_text()
    old_receipt = json_file(D388 / 'kit-receipt388.json')
    inherited = json_file(D388 / 'audit388-full.json')
    receipt = json_file(D / 'kit-receipt389.json')
    module_receipt = json_file(D / 'module-receipt389.json')
    apk_receipt = json_file(D / 'apk-candidate-receipt-389.json')

    assert inherited['status'] == 'PASS_FULL_TRANSACTION_CONTROLFLOW'
    assert inherited['baseline'] == 387 and inherited['candidate'] == 388
    assert old_receipt['switchScriptSHA256'] == sha(old_switch_path)
    assert receipt['status'] == 'PASS_HOST_KIT389_PREPARED'
    assert (receipt['baselineVersion'], receipt['candidateVersion']) == (387, 389)
    assert receipt['actualRecoveryDirectory'] == RECOVERY and receipt['uploadDirectory'] == UPLOAD
    assert receipt['files']['389-switch.sh'] == receipt['switchScriptSHA256'] == sha(switch_path)
    assert receipt['files']['389-delta.tar'] == sha(delta_path)
    assert receipt['files']['389-restore.tar'] == sha(restore_path)
    assert receipt['baselineModuleTreeSHA256'] == old_receipt['baselineModuleTreeSHA256']
    assert receipt['baselineModuleReceiptSHA256'] == old_receipt['baselineModuleReceiptSHA256']
    assert receipt['candidateModuleReceiptSHA256'] == sha(D / 'module-receipt389.json')
    assert receipt['candidateApkReceiptSHA256'] == sha(D / 'apk-candidate-receipt-389.json')
    assert module_receipt['status'] == 'PASS_HOST_FOUR4060_389_MODULE'
    assert module_receipt['candidateVersion'] == 389 and module_receipt['baselineVersion'] == 388
    assert module_receipt['candidateTreeSHA256'] == receipt['candidateModuleTreeSHA256'] == 'bf0ca80cc4c23b3d85fc43b313d8f25a19bc83a5320094dd713323c8cd39181d'
    assert apk_receipt['versionCode'] == 389 and apk_receipt['versionName'] == '0.389'
    assert apk_receipt['apkSHA256'] == receipt['newApkSHA256'] == module_receipt['apkSHA256']

    # Control flow is byte-identical after only candidate version, path and digest normalization.
    assert normalize_controlflow(old_script) == normalize_controlflow(script), '388/389 switch control-flow diff'
    assert value(script, 'OLD_VERSION') == '0.387' and value(script, 'NEW_VERSION') == '0.389'
    assert value(script, 'OLD_CODE') == '387' and value(script, 'NEW_CODE') == '389'
    assert value(script, 'RECOVERY') == RECOVERY and value(script, 'UPLOAD') == UPLOAD
    assert value(script, 'DEVICE') == '16a133e' and value(script, 'PRODUCT') == 'pandora'
    assert value(script, 'FIRMWARE') == 'OS4.0.6.0.XBLCNXM'
    assert value(script, 'OLD_MANIFEST_SHA') == value(old_script, 'OLD_MANIFEST_SHA')
    assert value(script, 'STABLE_MANIFEST_SHA') == value(old_script, 'STABLE_MANIFEST_SHA')
    assert value(script, 'OLD_APK_SHA') == receipt['oldApkSHA256'] == old_receipt['oldApkSHA256']
    assert value(script, 'DELTA_SHA') == sha(delta_path)
    assert value(script, 'RESTORE_SHA') == sha(restore_path)

    old_sha_table = shell_hash_table(old_script, 'old_sha')
    new_sha_table = shell_hash_table(script, 'old_sha')
    assert old_sha_table == new_sha_table, 'frozen 387 file hashes changed'
    old_new_table = shell_hash_table(old_script, 'new_sha')
    new_new_table = shell_hash_table(script, 'new_sha')
    normalize_name = lambda path: re.sub(r'(?<!\d)(388|389)(?!\d)', '<CANDIDATE>', path)
    assert {normalize_name(k) for k in old_new_table} == {normalize_name(k) for k in new_new_table}

    delta_members = list_value(script, 'DELTA_MEMBERS')
    restore_members = list_value(script, 'RESTORE_MEMBERS')
    assert list_value(old_script, 'OLD_PROFILE_DIRS') == list_value(script, 'OLD_PROFILE_DIRS')
    assert list_value(old_script, 'NEW_PROFILE_DIRS') == list_value(script, 'NEW_PROFILE_DIRS')
    assert list_value(old_script, 'ADDED_PROFILE_NAMES') == list_value(script, 'ADDED_PROFILE_NAMES')
    assert [normalize_name(x) for x in list_value(old_script, 'FILES')] == [normalize_name(x) for x in list_value(script, 'FILES')]
    assert [normalize_name(x) for x in list_value(old_script, 'DELTA_MEMBERS')] == [normalize_name(x) for x in delta_members]
    assert [normalize_name(x) for x in list_value(old_script, 'RESTORE_MEMBERS')] == [normalize_name(x) for x in restore_members]

    with tarfile.open(delta_path) as archive:
        old_manifest = manifest(archive.extractfile('old-installed.sha256').read())
        new_manifest = manifest(archive.extractfile('new-installed.sha256').read())
        stable_manifest = manifest(archive.extractfile('stable-installed.sha256').read())
        old_manifest_bytes = archive.extractfile('old-installed.sha256').read()
        new_manifest_bytes = archive.extractfile('new-installed.sha256').read()
        stable_manifest_bytes = archive.extractfile('stable-installed.sha256').read()
    actual_old = module_rows(BASE)
    actual_new = module_rows(TARGET)
    assert old_manifest == {k: v for k, v in actual_old.items() if k not in {'payload.tar', 'payload.sha256'}}
    assert new_manifest == {k: v for k, v in actual_new.items() if k not in {'payload.tar', 'payload.sha256'}}
    assert actual_old['payload.tar'] == actual_new['payload.tar']
    assert actual_old['payload.sha256'] == actual_new['payload.sha256']
    assert len(old_manifest) == receipt['oldManifestCount'] == 284
    assert len(new_manifest) == receipt['newManifestCount'] == 346
    assert value(script, 'OLD_APK') in old_manifest and value(script, 'NEW_APK') in new_manifest
    assert value(script, 'OLD_APK_SHA') == old_manifest[value(script, 'OLD_APK')]
    assert value(script, 'NEW_APK_SHA') == new_manifest[value(script, 'NEW_APK')]
    assert value(script, 'OLD_MANIFEST_SHA') == sha_bytes(old_manifest_bytes)
    assert value(script, 'NEW_MANIFEST_SHA') == sha_bytes(new_manifest_bytes)
    assert value(script, 'STABLE_MANIFEST_SHA') == sha_bytes(stable_manifest_bytes)
    assert stable_manifest == {k: v for k, v in old_manifest.items() if new_manifest.get(k) == v}
    for archive_path in (delta_path, restore_path):
        with tarfile.open(archive_path) as archive:
            assert manifest(archive.extractfile('old-installed.sha256').read()) == old_manifest
            assert manifest(archive.extractfile('new-installed.sha256').read()) == new_manifest
            assert manifest(archive.extractfile('stable-installed.sha256').read()) == stable_manifest

    old_sha_expected = {k: v for k, v in old_manifest.items() if k in old_sha_table}
    new_sha_expected = {k: v for k, v in new_manifest.items() if k in new_new_table}
    assert old_sha_table == old_sha_expected
    assert new_new_table == new_sha_expected
    assert set(list_value(script, 'FILES')) == set(old_sha_table) | set(new_new_table)
    assert value(script, 'NEW_APK_SHA') == apk_receipt['apkSHA256']

    old_runtime, old_install = old_manifest['runtime.sha256'], old_manifest['install.sha256']
    new_runtime, new_install = new_manifest['runtime.sha256'], new_manifest['install.sha256']
    index_calls = re.findall(r'check_indexes (old|new) "([0-9a-f]{64})" "([0-9a-f]{64})"', script)
    assert len(index_calls) == 3
    assert all((runtime, install) == (old_runtime, old_install) for side, runtime, install in index_calls if side == 'old')
    assert all((runtime, install) == (new_runtime, new_install) for side, runtime, install in index_calls if side == 'new')
    assert sum(1 for side, *_ in index_calls if side == 'old') == 2
    assert sum(1 for side, *_ in index_calls if side == 'new') == 1

    delta_bundle, delta_actual_members = check_tar(
        delta_path, script, '389-BUNDLE-MANIFEST.json', new_manifest, True)
    restore_bundle, restore_actual_members = check_tar(
        restore_path, script, '389-BUNDLE-MANIFEST.json', old_manifest, False)
    for bundle in (delta_bundle, restore_bundle):
        assert bundle['baselineVersion'] == 387 and bundle['candidateVersion'] == 389
        assert bundle['baselineModuleTreeSHA256'] == receipt['baselineModuleTreeSHA256']
        assert bundle['candidateModuleTreeSHA256'] == receipt['candidateModuleTreeSHA256']
        assert bundle['candidateModuleReceiptSHA256'] == receipt['candidateModuleReceiptSHA256']
        assert bundle['candidateApkReceiptSHA256'] == receipt['candidateApkReceiptSHA256']
        assert bundle['deploymentStatus'] == 'host-prepared-only; not uploaded or applied'
    assert delta_bundle['schema'] == 'LEICA_387_TO_389_SWITCH_BUNDLE_V1'
    assert delta_bundle['changedPaths'] == receipt['changed']
    assert delta_bundle['addedPaths'] == receipt['addedFiles']
    assert delta_bundle['removedPaths'] == receipt['removedFiles']
    assert receipt['payloadBytesChanged'] is False
    assert receipt['profileCountOld'] == 13 and receipt['profileCountNew'] == 16

    result = {
        'status': 'PASS_FULL_TRANSACTION_CONTROLFLOW',
        'baseline': 387,
        'candidate': 389,
        'scriptSHA256': sha(switch_path),
        'deltaSHA256': sha(delta_path),
        'restoreSHA256': sha(restore_path),
        'baselineModuleTreeSHA256': receipt['baselineModuleTreeSHA256'],
        'candidateModuleTreeSHA256': receipt['candidateModuleTreeSHA256'],
        'oldManifestCount': len(old_manifest),
        'newManifestCount': len(new_manifest),
        'addedProfileCount': receipt['profileCountNew'] - receipt['profileCountOld'],
        'controlFlowComparison': '388 switch equals 389 after shielding SHA-256 tokens, normalizing candidate version and the two deployment paths; 387 baseline guards and all transaction functions remain bound or identical.',
        'newControlFlowChanges': [],
        'immutableBaselineSHAValuesUnchanged': True,
        'newHashTablesBoundTo389Manifest': True,
        'indexesBoundToOldAndNewManifests': True,
        'tarMembersAndPayloadsBoundToManifests': True,
        'actualRecoveryDirectory': RECOVERY,
        'uploadDirectory': UPLOAD,
        'kitReceiptSHA256': sha(D / 'kit-receipt389.json'),
        'moduleReceiptSHA256': sha(D / 'module-receipt389.json'),
        'apkReceiptSHA256': sha(D / 'apk-candidate-receipt-389.json'),
        'inherited388AuditSHA256': sha(D388 / 'audit388-full.json'),
        'deltaMemberCount': len(delta_actual_members),
        'restoreMemberCount': len(restore_actual_members),
        'phoneUsed': False,
        'deviceVerified': False,
        'releaseZipBuilt': False,
        'limitations': ['Offline transaction comparison only; no install or capture validation.',
                        'Existing 388 full transaction behavior tests are inherited without rerun.']
    }
    temp = OUT.with_suffix('.json.tmp')
    temp.write_text(json.dumps(result, indent=2) + '\n')
    os.replace(temp, OUT)
    print(result['status'], result['scriptSHA256'])


if __name__ == '__main__':
    main()
