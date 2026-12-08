#!/usr/bin/env python3
"""Prepare a host-only, reversible 387 <-> 389 switch kit."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = Path('/Volumes/d/18pm_camera')
D = Path(__file__).resolve().parent
BASE = ROOT / 'work/series4060-build387-20261103/candidate-r1/module'
BASE_RECEIPT_PATH = ROOT / 'work/series4060-build387-20261103/module-receipt-387-r1.json'
BASE_APK_RECEIPT_PATH = ROOT / 'work/series4060-build387-20261103/apk-candidate-receipt-387.json'
TARGET = D / 'candidate/module'
MODULE_RECEIPT_PATH = D / 'module-receipt389.json'
APK_RECEIPT_PATH = D / 'apk-candidate-receipt-389.json'
OUT = D / 'deploy-kit'
RECEIPT_OUT = D / 'kit-receipt389.json'
TEMPLATE = ROOT / 'work/series4060-build387-20261103/deploy-kit-r1/387-switch.sh'
HELPER_PATH = ROOT / 'work/m10r-auto-awb-release326-20261101/hotdeploy/prepare_hotdeploy326.py'

OLD_TREE = '9ba93e63cbec752bc47f4edb0ead1ca435207908b13bd294ce594351b8fc1b95'
NEW_TREE = json.loads((D/'module-receipt389.json').read_text())['candidateTreeSHA256']
OLD_VERSION, NEW_VERSION = 387, 389
OLD_APK = 'Leica-camera-0.387-build387.apk'
NEW_APK = 'Leica-camera-0.389-build389.apk'
OLD_APK_SHA = 'b67f3277be308a6c6629b78416313c254b5e84fd3d4e32221608d742e3f673e6'
NEW_APK_SHA = json.loads((D/'apk-candidate-receipt-389.json').read_text())['apkSHA256']
RECOVERY = '/data/adb/leica-389-recovery'
UPLOAD = '/data/local/tmp/leica-389'
ADDED_PROFILES = {'myron-os4060', 'popsicle-os4060', 'pudding-os4060'}
PROFILE_DONOR_PREFIX = {
    'myron-os4060': 'myron-os4050',
    'popsicle-os4060': 'popsicle-os4050',
    'pudding-os4060': 'pudding-os4050',
}

spec = importlib.util.spec_from_file_location('hotdeploy_helpers_389', HELPER_PATH)
helper = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(helper)
a, _ = helper.load_helper()


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    assert path.is_file() and not path.is_symlink(), f'missing or unsafe receipt: {path}'
    value = json.loads(path.read_text(encoding='utf-8'))
    assert isinstance(value, dict), f'receipt is not an object: {path}'
    return value


def safe_shell_path(value: str) -> bool:
    return bool(re.fullmatch(r'[A-Za-z0-9._/-]+', value)) and '/..' not in value and '//' not in value


def shell_list(values: list[str]) -> str:
    assert all(safe_shell_path(value) for value in values), values
    return ' '.join(values)


def profile_dirs(module: Path) -> list[str]:
    root = module / 'profiles'
    return sorted(path.relative_to(root).as_posix() for path in root.rglob('*')
                  if path.is_dir() and not path.is_symlink())


def profile_names(module: Path) -> set[str]:
    return {path.name for path in (module / 'profiles').iterdir() if path.is_dir()}


def set_line(text: str, key: str, value: str) -> str:
    text, count = re.subn(r'^' + re.escape(key) + r'=.*$', key + '=' + value, text, flags=re.M)
    assert count == 1, (key, count)
    return text


def insert_after(text: str, anchor: str, insertion: str, label: str) -> str:
    assert text.count(anchor) == 1, (label, text.count(anchor))
    return text.replace(anchor, anchor + insertion, 1)


def donor_for_new_profile_path(rel: str) -> str:
    for new_name, old_name in PROFILE_DONOR_PREFIX.items():
        prefix = f'profiles/{new_name}/'
        if not rel.startswith(prefix):
            continue
        suffix = rel[len(prefix):]
        if suffix in {'legendbokehsnapshot.json', 'monopanbokehsnapshot.json'}:
            return f'profiles/pandora-os4060/{suffix}'
        if suffix == 'NOT_DEPLOYABLE.txt':
            return f'profiles/{old_name}/profile.json'
        return f'profiles/{old_name}/{suffix}'
    raise AssertionError(f'no explicit metadata donor for added profile file: {rel}')


def directory_donor_for_new_profile_path(rel: str) -> str:
    for new_name, old_name in PROFILE_DONOR_PREFIX.items():
        prefix = f'{new_name}'
        if rel == prefix:
            return old_name
        if rel.startswith(prefix + '/'):
            return old_name + rel[len(prefix):]
    raise AssertionError(f'no explicit metadata donor for added profile directory: {rel}')


def controlflow_normalize(script: str, *, output: bool = True) -> str:
    protected_shas: list[str] = []

    def protect_sha(match: re.Match[str]) -> str:
        protected_shas.append(match.group(0))
        return f'__CONTROL_SHA_{len(protected_shas)-1}__'

    script = re.sub(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])', protect_sha, script)
    versions = {'387': '<OLD>', '389': '<NEW>'} if output else {'386': '<OLD>', '387': '<NEW>'}
    script = re.sub(r'(?<!\d)(386|387|389)(?!\d)', lambda m: versions.get(m.group(1), m.group(1)), script)
    for index, _ in enumerate(protected_shas):
        script = script.replace(f'__CONTROL_SHA_{index}__', '<SHA256>')
    script = re.sub(r'(?m)^RECOVERY=.*$', 'RECOVERY=<RECOVERY>', script)
    script = re.sub(r'(?m)^UPLOAD=.*$', 'UPLOAD=<UPLOAD>', script)
    for key in ('DELTA_MEMBERS', 'RESTORE_MEMBERS', 'FILES', 'OLD_PROFILE_DIRS',
                'NEW_PROFILE_DIRS', 'ADDED_PROFILE_NAMES'):
        script = re.sub(r'(?m)^' + key + r'=.*$', key + '=<DYNAMIC>', script)
    script = re.sub(r'old_sha\(\) \{.*?new_sha\(\) \{.*?\n  \*\) return 1;; esac; \}\n',
                    'HASH_TABLES\n', script, flags=re.S)
    script = re.sub(r'profile_metadata_source\(\) \{.*?\n\}', 'PROFILE_METADATA_DONORS', script, flags=re.S)
    script = re.sub(r'profile_directory_source\(\) \{.*?\n\}', 'PROFILE_DIRECTORY_DONORS', script, flags=re.S)
    script = re.sub(r'(?m)^check_indexes (?:old|new) ".*$', 'INDEX_GUARD', script)
    return script


def extract_shell_function(script: str, name: str) -> str:
    matches = list(re.finditer(r'(?m)^([A-Za-z_][A-Za-z0-9_]*)\(\) \{', script))
    for index, match in enumerate(matches):
        if match.group(1) == name:
            line_end = script.find('\n', match.start())
            if line_end < 0:
                line_end = len(script)
            if '}' in script[match.end():line_end]:
                return script[match.start():line_end].rstrip()
            closing = re.search(r'(?m)^\}', script[match.end():])
            end = match.end() + closing.end() if closing else (
                matches[index + 1].start() if index + 1 < len(matches) else len(script)
            )
            return script[match.start():end].rstrip()
    raise AssertionError(f'missing shell function: {name}')


def shell_function_names(script: str) -> set[str]:
    return {match.group(1) for match in re.finditer(r'(?m)^([A-Za-z_][A-Za-z0-9_]*)\(\) \{', script)}


def test_profile_directory_shell(script: str, old_dirs: list[str], new_dirs: list[str],
                                  added_profiles: list[str]) -> str:
    with tempfile.TemporaryDirectory(prefix='kit389-profile-test-') as temporary:
        root = Path(temporary)
        module = root / 'module'
        stage = root / 'stage'
        (module / 'profiles').mkdir(parents=True)
        stage.mkdir()
        for rel in old_dirs:
            (module / 'profiles' / rel).mkdir(parents=True, exist_ok=True)
        functions = '\n'.join(extract_shell_function(script, name) for name in (
            'profile_metadata_source', 'profile_directory_source', 'profile_dir_list',
            'check_profile_dir_union', 'check_profile_dir_set', 'ensure_parent_dirs',
            'prune_added_profile_dirs',
        ))
        harness = '''#!/bin/sh
set -eu
umask 077
M=__MODULE__
STAGE=__STAGE__
OLD_PROFILE_DIRS='__OLD_DIRS__'
NEW_PROFILE_DIRS='__NEW_DIRS__'
ADDED_PROFILE_NAMES='__ADDED_PROFILES__'
STAT_LOG=__STAT_LOG__
ensure_stopped() { return 0; }
__FUNCTIONS__
selinux_context() { printf '%s\\n' 'u:object_r:system_file:s0'; }
stat() {
  [ "$1" = '-c' ] || return 2
  fmt=$2; target=$3
  printf '%s|%s\\n' "$fmt" "$target" >> "$STAT_LOG"
  case "$fmt" in %a) printf '%s\\n' 755;; %u|%g) printf '%s\\n' 0;; *) return 2;; esac
}
chown() { return 0; }
chcon() { return 0; }
check_profile_dir_set old
[ "$(profile_metadata_source profiles/myron-os4060/legendbokehsnapshot.json)" = profiles/pandora-os4060/legendbokehsnapshot.json ]
[ "$(profile_metadata_source profiles/popsicle-os4060/NOT_DEPLOYABLE.txt)" = profiles/popsicle-os4050/profile.json ]
[ "$(profile_metadata_source profiles/pudding-os4060/core.sha256)" = profiles/pudding-os4050/core.sha256 ]
[ "$(profile_directory_source profiles/myron-os4060/scripts)" = profiles/myron-os4050/scripts ]
for name in $ADDED_PROFILE_NAMES; do
  ensure_parent_dirs "profiles/$name/candidate.dat"
  : > "$M/profiles/$name/candidate.dat"
  ensure_parent_dirs "profiles/$name/scripts/candidate.js"
  : > "$M/profiles/$name/scripts/candidate.js"
done
check_profile_dir_union
check_profile_dir_set new
grep -F '__MYRON_DONOR__' "$STAT_LOG" >/dev/null
grep -F '__MYRON_SCRIPTS_DONOR__' "$STAT_LOG" >/dev/null
for name in $ADDED_PROFILE_NAMES; do
  rm -f "$M/profiles/$name/candidate.dat" "$M/profiles/$name/scripts/candidate.js"
  prune_added_profile_dirs "profiles/$name/scripts/candidate.js"
  [ ! -e "$M/profiles/$name" ]
done
check_profile_dir_set old
mkdir "$M/profiles/unexpected"
if check_profile_dir_union; then exit 91; fi
rmdir "$M/profiles/unexpected"
check_profile_dir_union
'''
        substitutions = {
            '__MODULE__': shlex.quote(str(module)),
            '__STAGE__': shlex.quote(str(stage)),
            '__OLD_DIRS__': shell_list(old_dirs),
            '__NEW_DIRS__': shell_list(new_dirs),
            '__ADDED_PROFILES__': shell_list(added_profiles),
            '__STAT_LOG__': shlex.quote(str(root / 'stat.log')),
            '__FUNCTIONS__': functions,
            '__MYRON_DONOR__': str(module / 'profiles/myron-os4050'),
            '__MYRON_SCRIPTS_DONOR__': str(module / 'profiles/myron-os4050/scripts'),
        }
        for key, value in substitutions.items():
            harness = harness.replace(key, value)
        harness_path = root / 'profile_dirs_test.sh'
        harness_path.write_text(harness, encoding='utf-8')
        result = subprocess.run(['/bin/sh', '-x', str(harness_path)], check=False,
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stderr[-5000:]
        return result.stdout.strip() or 'PASS'


def main() -> None:
    assert not OUT.exists() and not OUT.is_symlink(), f'refusing to overwrite {OUT}'
    assert not RECEIPT_OUT.exists() and not RECEIPT_OUT.is_symlink(), f'refusing to overwrite {RECEIPT_OUT}'

    base_receipt = read_json(BASE_RECEIPT_PATH)
    base_apk_receipt = read_json(BASE_APK_RECEIPT_PATH)
    module = read_json(MODULE_RECEIPT_PATH)
    apk = read_json(APK_RECEIPT_PATH)
    assert base_receipt['status'] == 'PASS_HOST_PANDORA4060_387_R1_MODULE'
    assert base_receipt['candidateVersion'] == OLD_VERSION
    assert base_receipt['candidateTreeSHA256'] == OLD_TREE
    assert base_apk_receipt['status'] == 'PASS_HOST_APK_EXPERIMENT'
    assert base_apk_receipt['versionCode'] == OLD_VERSION and base_apk_receipt['versionName'] == '0.387'
    assert base_apk_receipt['apkSHA256'] == OLD_APK_SHA
    assert module['status'] == 'PASS_HOST_FOUR4060_389_MODULE'
    assert module['candidateVersion'] == NEW_VERSION and module['baselineVersion'] == 388
    assert Path(module['candidateModule']) == TARGET
    assert module['candidateTreeSHA256'] == NEW_TREE and module['profileCount'] == 16
    assert module['apkSHA256'] == NEW_APK_SHA
    assert module['phoneVerified'] is False and module['releaseZipBuilt'] is False
    assert apk['status'] == 'PASS_HOST_APK_VERSION_ONLY' and apk['sourceChangesFrom388'] == []
    assert apk['versionCode'] == NEW_VERSION and apk['versionName'] == '0.389'
    assert apk['apkSHA256'] == NEW_APK_SHA and sha(Path(apk['apk'])) == NEW_APK_SHA
    assert apk['apkVerification']['certificateSHA256'] == base_apk_receipt['apkVerification']['certificateSHA256']
    base_rows = a.module_rows(BASE)
    target_rows = a.module_rows(TARGET)
    assert a.tree_hash(base_rows) == OLD_TREE
    assert a.tree_hash(target_rows) == NEW_TREE
    base_files = {row['path']: row['sha256'] for row in base_rows}
    target_files = {row['path']: row['sha256'] for row in target_rows}
    assert base_files[OLD_APK] == OLD_APK_SHA and target_files[NEW_APK] == NEW_APK_SHA

    old_profiles = profile_names(BASE)
    new_profiles = profile_names(TARGET)
    assert new_profiles - old_profiles == ADDED_PROFILES
    assert old_profiles - new_profiles == set()
    old_dirs = profile_dirs(BASE)
    new_dirs = profile_dirs(TARGET)
    added_dirs = sorted(set(new_dirs) - set(old_dirs))
    assert not set(old_dirs) - set(new_dirs)
    assert set(added_dirs) == {
        f'{profile}' for profile in ADDED_PROFILES
    } | {f'{profile}/scripts' for profile in ADDED_PROFILES}

    old = {path: digest for path, digest in base_files.items() if path not in {'payload.tar', 'payload.sha256'}}
    new = {path: digest for path, digest in target_files.items() if path not in {'payload.tar', 'payload.sha256'}}
    changed = sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    assert removed == [OLD_APK]
    assert set(added) - {NEW_APK} == {
        path for path in new if any(path.startswith(f'profiles/{name}/') for name in ADDED_PROFILES)
    }
    assert set(added) == {NEW_APK} | {
        path for name in ADDED_PROFILES for path in new if path.startswith(f'profiles/{name}/')
    }
    assert len(old) == 284

    metadata_donors: dict[str, str] = {}
    for rel in added:
        if rel == NEW_APK:
            continue
        donor = donor_for_new_profile_path(rel)
        assert donor in old, (rel, donor)
        assert old[donor] == new[donor] or donor.startswith('profiles/pandora-os4060/'), (rel, donor)
        metadata_donors[rel] = donor
    for rel in (path for path in added if path != NEW_APK):
        assert rel in metadata_donors

    directory_donors: dict[str, str] = {}
    for rel in added_dirs:
        profile, _, suffix = rel.partition('/')
        donor = directory_donor_for_new_profile_path(rel)
        donor_rel = f'profiles/{donor}'
        assert (BASE / donor_rel).is_dir(), (rel, donor_rel)
        directory_donors[rel] = donor_rel
    assert set(directory_donors) == set(added_dirs)
    assert all(path in new and path in changed for path in added)

    stable = {path: digest for path, digest in old.items() if new.get(path) == digest}
    manifest_files = {
        name + '-installed.sha256': helper.manifest_bytes(rows)
        for name, rows in [('old', old), ('new', new), ('stable', stable)]
    }
    bundle_manifest = {
        'schema': 'LEICA_387_TO_389_SWITCH_BUNDLE_V1',
        'baselineVersion': OLD_VERSION, 'candidateVersion': NEW_VERSION,
        'baselineModuleTreeSHA256': OLD_TREE, 'candidateModuleTreeSHA256': NEW_TREE,
        'baselineModuleReceiptSHA256': sha(BASE_RECEIPT_PATH),
        'candidateModuleReceiptSHA256': sha(MODULE_RECEIPT_PATH),
        'candidateApkReceiptSHA256': sha(APK_RECEIPT_PATH),
        'changedPaths': changed, 'addedPaths': added, 'removedPaths': removed,
        'addedProfiles': sorted(ADDED_PROFILES), 'addedProfileDirectories': added_dirs,
        'profileMetadataDonors': [
            {'path': path, 'donor': donor, 'donorSHA256': old[donor]}
            for path, donor in sorted(metadata_donors.items())
        ],
        'profileDirectoryDonors': directory_donors,
        'oldProfileDirectories': old_dirs, 'newProfileDirectories': new_dirs,
        'device': {'serial': '16a133e', 'product': 'pandora', 'firmware': 'OS4.0.6.0.XBLCNXM'},
        'deploymentStatus': 'host-prepared-only; not uploaded or applied'
    }
    manifest_files['389-BUNDLE-MANIFEST.json'] = (
        json.dumps(bundle_manifest, ensure_ascii=False, indent=2) + '\n'
    ).encode()

    stage = D / f'.deploy-kit-stage-{os.getpid()}'
    assert not stage.exists() and not stage.is_symlink()
    stage.mkdir(mode=0o700)
    try:
        bundles: dict[str, dict[str, Path | bytes]] = {}
        for kind, rows, tree in [('delta', new, TARGET), ('restore', old, BASE)]:
            members: dict[str, Path | bytes] = dict(manifest_files)
            members.update({path: tree / path for path in changed if path in rows})
            bundles[kind] = members
            archive = stage / f'389-{kind}.tar'
            helper.write_tar(archive, members)
            helper.verify_archive(archive, members)
        delta_profile_paths = {p for p in added if p.startswith('profiles/')}
        assert delta_profile_paths <= set(bundles['delta'])
        assert all(any(path.startswith(f'profiles/{directory}/') for path in added)
                   for directory in added_dirs)

        old_manifest_sha = hashlib.sha256(manifest_files['old-installed.sha256']).hexdigest()
        new_manifest_sha = hashlib.sha256(manifest_files['new-installed.sha256']).hexdigest()
        stable_manifest_sha = hashlib.sha256(manifest_files['stable-installed.sha256']).hexdigest()
        template = TEMPLATE.read_text(encoding='utf-8')
        sha_tokens: list[str] = []

        def protect_sha(match: re.Match[str]) -> str:
            sha_tokens.append(match.group(0))
            return f'__KEEP_SHA_{len(sha_tokens)-1}__'

        script = re.sub(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])', protect_sha, template)
        version_tokens = {'386': '__BASELINE_386__', '387': '__CANDIDATE_387__'}
        script = re.sub(r'(?<!\d)(386|387)(?!\d)', lambda m: version_tokens[m.group(1)], script)
        script = script.replace('__BASELINE_386__', '387').replace('__CANDIDATE_387__', '389')
        for index, token in enumerate(sha_tokens):
            script = script.replace(f'__KEEP_SHA_{index}__', token)
        assert '__KEEP_SHA_' not in script

        script = set_line(script, 'RECOVERY', RECOVERY)
        script = set_line(script, 'UPLOAD', UPLOAD)
        old_profile_dirs = shell_list(old_dirs)
        new_profile_dirs = shell_list(new_dirs)
        added_profile_names = shell_list(sorted(ADDED_PROFILES))
        script = insert_after(
            script,
            re.search(r'(?m)^FILES=.*$', script).group(0),
            f"\nOLD_PROFILE_DIRS='{old_profile_dirs}'\nNEW_PROFILE_DIRS='{new_profile_dirs}'"
            f"\nADDED_PROFILE_NAMES='{added_profile_names}'",
            'profile directory constants'
        )

        for key, value in {
            'OLD_VERSION': '0.387', 'NEW_VERSION': '0.389', 'OLD_CODE': '387', 'NEW_CODE': '389',
            'OLD_APK': OLD_APK, 'NEW_APK': NEW_APK,
            'OLD_APK_SHA': old[OLD_APK], 'NEW_APK_SHA': new[NEW_APK],
            'OLD_MANIFEST_SHA': old_manifest_sha, 'NEW_MANIFEST_SHA': new_manifest_sha,
            'STABLE_MANIFEST_SHA': stable_manifest_sha,
            'DELTA_SHA': sha(stage / '389-delta.tar'), 'RESTORE_SHA': sha(stage / '389-restore.tar'),
            'DELTA_MEMBERS': "'" + ' '.join(sorted(bundles['delta'])) + "'",
            'RESTORE_MEMBERS': "'" + ' '.join(sorted(bundles['restore'])) + "'",
            'FILES': "'" + ' '.join(changed) + "'",
        }.items():
            script = set_line(script, key, value)

        old_cases = '\n'.join(f"    {path}) printf '%s\\n' '{old[path]}';;" for path in changed if path in old)
        new_cases = '\n'.join(f"    {path}) printf '%s\\n' '{new[path]}';;" for path in changed if path in new)
        old_block = f'old_sha() {{ case "$1" in\n{old_cases}\n  *) return 1;; esac; }}\n'
        new_block = f'new_sha() {{ case "$1" in\n{new_cases}\n  *) return 1;; esac; }}\n'
        script, count = re.subn(r'old_sha\(\) \{.*?\n(?=new_sha\(\))', lambda _: old_block, script, flags=re.S)
        assert count == 1
        script, count = re.subn(r'new_sha\(\) \{.*?\n(?=file_sha\(\))', lambda _: new_block, script, flags=re.S)
        assert count == 1

        donor_cases = []
        for path, donor in sorted(metadata_donors.items()):
            donor_cases.append(f"    {path}) printf '%s\\n' '{donor}';;")
        donor_function = 'profile_metadata_source() { case "$1" in\n' + '\n'.join(donor_cases) + '\n  *) return 1;; esac; }\n'
        directory_cases = []
        for path, donor in sorted(directory_donors.items()):
            directory_cases.append(f"    profiles/{path}) printf '%s\\n' '{donor}';;")
        directory_function = 'profile_directory_source() { case "$1" in\n' + '\n'.join(directory_cases) + '\n  *) return 1;; esac; }\n'
        anchor = 'file_sha() {'
        assert script.count(anchor) == 1
        script = script.replace(anchor, donor_function + directory_function + '\n' + anchor, 1)

        old_runtime, old_install = old['runtime.sha256'], old['install.sha256']
        new_runtime, new_install = new['runtime.sha256'], new['install.sha256']
        for name, runtime, install, expected_count in [
            ('old', old_runtime, old_install, 2), ('new', new_runtime, new_install, 1)
        ]:
            pat = re.compile(r'(check_indexes ' + name + r') "[0-9a-f]{64}" "[0-9a-f]{64}"')
            script, count = pat.subn(r'\1 "' + runtime + '" "' + install + '"', script)
            assert count == expected_count, (name, count)

        directory_support = r'''
profile_dir_list() {
  (cd "$M" && find profiles -type d -print | sed -n 's#^profiles/##p' | LC_ALL=C sort)
}
check_profile_dir_union() {
  expected="$STAGE/profile-dir-union.expected"; actual="$STAGE/profile-dir-union.actual"
  { printf '%s\n' $OLD_PROFILE_DIRS $NEW_PROFILE_DIRS; } | LC_ALL=C sort -u > "$expected" || return 1
  profile_dir_list > "$actual" || return 1
  while IFS= read -r dir; do grep -Fx "$dir" "$expected" >/dev/null || return 1; done < "$actual"
}
check_profile_dir_set() {
  expected="$STAGE/profile-dir-target.expected"; actual="$STAGE/profile-dir-target.actual"
  case "$1" in old) dirs=$OLD_PROFILE_DIRS;; new) dirs=$NEW_PROFILE_DIRS;; *) return 1;; esac
  { printf '%s\n' $dirs; } | LC_ALL=C sort -u > "$expected" || return 1
  profile_dir_list > "$actual" || return 1
  cmp -s "$expected" "$actual"
}
ensure_parent_dirs() {
  rel=$1
  case "$rel" in profiles/*) ;; *) return 0;; esac
  parent=${rel%/*}; walk=$parent; missing=
  while [ "$walk" != profiles ]; do
    case "$walk" in profiles/*) ;; *) return 1;; esac
    if [ -e "$M/$walk" ] || [ -L "$M/$walk" ]; then
      [ -d "$M/$walk" ] && [ ! -L "$M/$walk" ] || return 1
      break
    fi
    missing="$walk${missing:+ $missing}"
    walk=${walk%/*}
  done
  [ "$walk" = profiles ] || [ -d "$M/$walk" ] && [ ! -L "$M/$walk" ] || return 1
  for dir_rel in $missing; do
    donor_rel=$(profile_directory_source "$dir_rel") || return 1
    donor="$M/$donor_rel"
    [ -d "$donor" ] && [ ! -L "$donor" ] || return 1
    mode=$(stat -c '%a' "$donor") || return 1
    uid=$(stat -c '%u' "$donor") || return 1
    gid=$(stat -c '%g' "$donor") || return 1
    context=$(selinux_context "$donor")
    [ -n "$context" ] || return 1
    mkdir "$M/$dir_rel" || return 1
    chown "$uid:$gid" "$M/$dir_rel" && chmod "$mode" "$M/$dir_rel" && chcon "$context" "$M/$dir_rel" || return 1
    [ -d "$M/$dir_rel" ] && [ ! -L "$M/$dir_rel" ] &&
      [ "$(stat -c '%a' "$M/$dir_rel")" = "$mode" ] &&
      [ "$(stat -c '%u' "$M/$dir_rel")" = "$uid" ] &&
      [ "$(stat -c '%g' "$M/$dir_rel")" = "$gid" ] &&
      [ "$(selinux_context "$M/$dir_rel")" = "$context" ] || return 1
  done
}
prune_added_profile_dirs() {
  rel=$1
  case "$rel" in profiles/*) ;; *) return 0;; esac
  dir_rel=${rel%/*}; profile_root=
  for name in $ADDED_PROFILE_NAMES; do
    case "$dir_rel" in "profiles/$name"|"profiles/$name"/*) profile_root="profiles/$name"; break;; esac
  done
  [ -n "$profile_root" ] || return 0
  while :; do
    dir="$M/$dir_rel"
    if [ -e "$dir" ] || [ -L "$dir" ]; then
      [ -d "$dir" ] && [ ! -L "$dir" ] || return 1
      ensure_stopped || return 1
      rmdir "$dir" 2>/dev/null || break
    fi
    [ "$dir_rel" = "$profile_root" ] && break
    dir_rel=${dir_rel%/*}
  done
}
'''
        script = insert_after(script, 'count_files() { find "$M" -type f | wc -l | tr -d \' \'; }\n', directory_support,
                              'profile directory lifecycle')

        script = script.replace('  cmp -s "$expected" "$actual"\n}\nrestore_target_count()',
                                '  cmp -s "$expected" "$actual" && check_profile_dir_union\n}\nrestore_target_count()', 1)
        assert 'cmp -s "$expected" "$actual" && check_profile_dir_union' in script
        script = script.replace("  check_restore_file_set || { echo 'apply_module_file_set_not_exact_387_baseline' >&2; exit 1; }",
                                "  check_restore_file_set && check_profile_dir_set old || { echo 'apply_module_file_set_not_exact_387_baseline' >&2; exit 1; }", 1)
        assert script.count('check_profile_dir_set old') == 1

        metadata_capture = r'''  for rel in $FILES; do
    prior=$(old_sha "$rel" 2>/dev/null || true)
    meta_rel=$rel
    if [ -z "$prior" ]; then
      meta_rel=$(profile_metadata_source "$rel" 2>/dev/null || true)
      [ -n "$meta_rel" ] || continue
    fi
    donor_expected=$(awk -v n="$meta_rel" '$2==n {print $1}' "$STAGE/old-installed.sha256")
    [ -n "$donor_expected" ] && check "$M/$meta_rel" "$donor_expected" || { echo "metadata_donor_mismatch:$rel" >&2; exit 1; }
    mode=$(stat -c '%a' "$M/$meta_rel") || exit 1
    uid=$(stat -c '%u' "$M/$meta_rel") || exit 1
    gid=$(stat -c '%g' "$M/$meta_rel") || exit 1
    context=$(selinux_context "$M/$meta_rel")
    [ -n "$context" ] || { echo "missing_selinux_context:$meta_rel" >&2; exit 1; }
    printf '%s|%s|%s|%s|%s\n' "$rel" "$mode" "$uid" "$gid" "$context" >> "$STAGE/metadata.tsv"
  done
'''
        script, count = re.subn(r'  for rel in \$FILES; do\n    prior=\$\(old_sha.*?\n  done\n  chown 0:0 "\$STAGE/metadata.tsv"',
                                metadata_capture + '  chown 0:0 "$STAGE/metadata.tsv"', script, count=1, flags=re.S)
        assert count == 1, count

        script = script.replace('    meta=$(meta_for "$rel") || { echo "metadata_missing:$rel" >&2; exit 1; }',
                                '    ensure_parent_dirs "$rel" || { echo "profile_parent_create_failed:$rel" >&2; exit 1; }\n'
                                '    meta=$(meta_for "$rel") || { echo "metadata_missing:$rel" >&2; exit 1; }', 1)
        assert script.count('ensure_parent_dirs "$rel"') == 1
        script = script.replace('      rm -f "$dest" || { echo "remove_failed:$rel" >&2; exit 1; }\n    fi\n  fi\n  printf \'committed=%s\\n\' "$rel"',
                                '      rm -f "$dest" || { echo "remove_failed:$rel" >&2; exit 1; }\n    fi\n'
                                '    prune_added_profile_dirs "$rel" || { echo "profile_parent_prune_failed:$rel" >&2; exit 1; }\n'
                                '  fi\n  printf \'committed=%s\\n\' "$rel"', 1)
        assert script.count('prune_added_profile_dirs "$rel"') == 1

        script = script.replace('[ "$(count_files)" = "$target_count" ] || { echo \'final_full_module_manifest_failed\' >&2; exit 1; }',
                                '[ "$(count_files)" = "$target_count" ] && check_profile_dir_set "$TARGET" || { echo \'final_full_module_manifest_failed\' >&2; exit 1; }', 1)
        assert script.count('check_profile_dir_set "$TARGET"') == 1

        # Every transaction function remains byte-equivalent after version/hash normalization,
        # except the exact profile-directory guard added to file-set validation.
        base_functions = shell_function_names(template)
        new_functions = shell_function_names(script)
        added_functions = {
            'profile_metadata_source', 'profile_directory_source', 'profile_dir_list',
            'check_profile_dir_union', 'check_profile_dir_set', 'ensure_parent_dirs',
            'prune_added_profile_dirs',
        }
        assert new_functions - base_functions == added_functions
        assert base_functions <= new_functions
        for name in sorted(base_functions - {'old_sha', 'new_sha', 'check_restore_file_set'}):
            assert controlflow_normalize(extract_shell_function(template, name), output=False) == \
                   controlflow_normalize(extract_shell_function(script, name)), name
        restored_file_set_function = extract_shell_function(script, 'check_restore_file_set').replace(
            ' && check_profile_dir_union', '')
        assert controlflow_normalize(restored_file_set_function) == \
               controlflow_normalize(extract_shell_function(template, 'check_restore_file_set'), output=False)
        assert all(token in script for token in (
            'check_device()', '[ "$(getenforce)" = Enforcing ]', 'camera_quiesce_previous ||',
            'stop_camera_stack ||', 'ensure_stopped ||', 'check_indexes old', 'check_indexes new',
            'run_p_check', 'check_generated_runtime_extras', 'check_restore_file_set',
            'HOLD_STOP=1', 'RESTORE=$UPLOAD/389-restore.tar', 'RUNTIME_GENERATED_EXTRAS='
        ))
        version_scan = re.sub(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])', '<SHA256>', script)
        assert all(token not in version_scan for token in ('pm uninstall', 'rm -rf "$M"', '384', '386'))
        assert f'RECOVERY={RECOVERY}' in script and f'UPLOAD={UPLOAD}' in script
        assert 'OLD_VERSION=0.387\nNEW_VERSION=0.389\nOLD_CODE=387\nNEW_CODE=389' in script
        assert 'OLD_APK=' + OLD_APK in script and 'NEW_APK=' + NEW_APK in script
        assert "RUNTIME_GENERATED_EXTRAS='editor-installed editor-scope-preserve editor-scope-reboot'" in script
        assert 'profiles/myron-os4060/legendbokehsnapshot.json' in script
        assert 'profiles/popsicle-os4060/monopanbokehsnapshot.json' in script
        assert 'profiles/pudding-os4060/scripts/native.js' in script

        switch = stage / '389-switch.sh'
        switch.write_text(script, encoding='utf-8')
        switch.chmod(0o755)
        subprocess.run(['/bin/sh', '-n', str(switch)], check=True)
        directory_test = test_profile_directory_shell(script, old_dirs, new_dirs, sorted(ADDED_PROFILES))

        # Compare command/control-flow sequences after dropping only data tables and version/hash values.
        normalized = controlflow_normalize(script)
        assert 'profile_parent_create_failed' in normalized and 'profile_parent_prune_failed' in normalized
        assert normalized.count('check_profile_dir_set') == 3
        assert normalized.count('check_restore_file_set') == controlflow_normalize(template, output=False).count('check_restore_file_set')

        kit_receipt = {
            'status': 'PASS_HOST_KIT389_PREPARED',
            'baselineVersion': OLD_VERSION, 'candidateVersion': NEW_VERSION,
            'baselineModuleTreeSHA256': OLD_TREE, 'candidateModuleTreeSHA256': NEW_TREE,
            'baselineModuleReceiptSHA256': sha(BASE_RECEIPT_PATH),
            'candidateModuleReceiptSHA256': sha(MODULE_RECEIPT_PATH),
            'candidateApkReceiptSHA256': sha(APK_RECEIPT_PATH),
            'changed': changed, 'addedFiles': added, 'removedFiles': removed,
            'oldManifestCount': len(old), 'newManifestCount': len(new),
            'oldInstalledFileCount': len(old) + 7, 'newInstalledFileCount': len(new) + 7,
            'oldApkSHA256': old[OLD_APK], 'newApkSHA256': new[NEW_APK],
            'oldRuntimeIndexSHA256': old['runtime.sha256'], 'newRuntimeIndexSHA256': new['runtime.sha256'],
            'oldInstallIndexSHA256': old['install.sha256'], 'newInstallIndexSHA256': new['install.sha256'],
            'addedProfiles': sorted(ADDED_PROFILES), 'profileCountOld': len(old_profiles), 'profileCountNew': len(new_profiles),
            'oldProfileDirectories': old_dirs, 'newProfileDirectories': new_dirs,
            'addedProfileDirectories': added_dirs,
            'profileMetadataDonors': [
                {'path': path, 'donor': donor, 'donorSHA256': old[donor]}
                for path, donor in sorted(metadata_donors.items())
            ],
            'profileDirectoryDonors': directory_donors,
            'directoryLifecycle': 'Only three added profile trees are created after camera stop, with exact counterpart 4050 directory mode/uid/gid/SELinux context and readback; rollback removes only empty directories in those trees under ensure_stopped and verifies exact old profile-directory set.',
            'profileDirectoryHostTest': directory_test,
            'actualRecoveryDirectory': RECOVERY, 'uploadDirectory': UPLOAD,
            'device': {'serial': '16a133e', 'product': 'pandora', 'firmware': 'OS4.0.6.0.XBLCNXM'},
            'baselineRuntimeGuard': 'ready:*:0.387',
            'runtimeGeneratedExtras': ['editor-installed', 'editor-scope-preserve', 'editor-scope-reboot'],
            'generatedExtrasPolicy': 'Inherited from frozen 387 switch unchanged; optional markers, partial old/new union and post-stop snapshot guards retained.',
            'transactionControlFlowTemplate': str(TEMPLATE.relative_to(ROOT)),
            'transactionControlFlowTemplateSHA256': sha(TEMPLATE),
            'controlFlowInherited': True,
            'controlFlowChanges': ['exact added-profile directory creation, safe empty-directory rollback, and old/new profile-directory set checks'],
            'pCheckBoundToModuleReceipt': module.get('pCheck') == '',
            'moduleCandidatePCheckStatus': 'PASS per module receipt',
            'payloadBytesChanged': False,
            'protected64HexTokensBeforeVersionRewrite': len(sha_tokens),
            'files': {path.name: sha(path) for path in stage.iterdir()},
            'switchScriptSHA256': sha(switch),
            'moduleReceipt': str(MODULE_RECEIPT_PATH.relative_to(ROOT)),
            'apkReceipt': str(APK_RECEIPT_PATH.relative_to(ROOT)),
            'phoneUsed': False, 'releaseZipBuilt': False,
        }
        assert kit_receipt['pCheckBoundToModuleReceipt']
        assert kit_receipt['files']['389-switch.sh'] == kit_receipt['switchScriptSHA256']
        receipt_tmp = D / f'.kit-receipt389-{os.getpid()}.tmp'
        receipt_tmp.write_text(json.dumps(kit_receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.rename(stage, OUT)
        os.replace(receipt_tmp, RECEIPT_OUT)
        print(kit_receipt['status'], kit_receipt['switchScriptSHA256'])
    except BaseException:
        if stage.exists():
            import shutil
            shutil.rmtree(stage)
        raise


if __name__ == '__main__':
    main()
