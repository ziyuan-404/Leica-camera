#!/usr/bin/env python3
"""Prepare an isolated OS4050 profile, retaining the frozen307 feature overlays."""
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
BASE = ROOT / 'work/history306-20261025/candidate307/module/profiles/myron-os4040'
STOCK = TASK / 'stock/odm'
OUT = TASK / 'profiles/myron-os4050'


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    if OUT.exists():
        raise FileExistsError(OUT)
    spec = importlib.util.spec_from_file_location(
        'profile_preparation', ROOT / 'work/nezha4050-port-20261023/prepare_target_profiles.py')
    updater = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(updater)
    updater.FROZEN = BASE.parent
    updater.run_self_checks()
    audit = load(TASK / 'engine-audit.json')
    assert all(r['resolved'] for r in audit['directHooks'] + audit['hiddenHelpers'])
    assert all(r['exact'] for r in audit['callerWindows'])
    assert audit['customizeFinalBodyCheck']['exactNormalizedBody']
    assert audit['customizeFinalBodyCheck']['directCallTargets']['directCallTargetsVerified']
    core = load(TASK / 'core-section-comparison.json')
    core_row = dict(oldBuildID=core['buildIds'][0][0], newBuildID=core['buildIds'][1][0],
                    oldSHA256=core['oldSha256'], newSHA256=core['newSha256'])
    assert sha(STOCK / 'lib64/hw/camera.qcom.core.so') == core_row['newSHA256']
    assert (BASE / 'core.sha256').read_text().strip() == core_row['oldSHA256']
    # The complete body review is retained separately; no guard is relaxed here.
    shutil.copytree(BASE, OUT)
    changed = [updater.update_native('myron', BASE.name, OUT / 'scripts/native.js', audit, core_row)]
    for name in ('field.js', 'awb-live.js'):
        p = OUT / 'scripts' / name
        text = p.read_text()
        count = text.count(core_row['oldBuildID'])
        assert count == {'field.js': 2, 'awb-live.js': 1}[name]
        p.write_text(text.replace(core_row['oldBuildID'], core_row['newBuildID']))
        changed.append({'path': str(p.relative_to(ROOT)), 'coreBuildIdOccurrences': count})
    for group, folder in [('native', STOCK), ('config', STOCK / 'etc/camera')]:
        text, count = updater.manifest_from_target(BASE / f'stock-{group}.sha256', folder)
        assert count == {'native': 858, 'config': 564}[group]
        (OUT / f'stock-{group}.sha256').write_text(text)
    (OUT / 'core.sha256').write_text(core_row['newSHA256'] + '\n')
    chi = load(TASK / 'stock/adapted/chi-legend-ei-tags.json')
    assert chi['old_sections'] == 291 and chi['new_sections'] == 293
    assert chi['old_session_tags'] == 23 and chi['new_session_tags'] == 24
    assert chi['executable_code_unchanged'] and not chi['runtime_tested']
    assert sha(STOCK / 'lib64/hw/com.qti.chi.override.so') == chi['target_sha256']
    assert sha(TASK / 'stock/adapted/chi-legend-ei-tags.so') == chi['patched_sha256']
    shutil.copyfile(TASK / 'stock/adapted/chi-legend-ei-tags.so', OUT / 'chi-override.so')
    shutil.copyfile(TASK / 'payload-extra.tar', OUT / 'payload-extra.tar')
    coverage = load(OUT / 'cfa-coverage.json')
    assert coverage['coreSHA256'] == core_row['oldSHA256']
    coverage['coreSHA256'] = core_row['newSHA256']
    assert not coverage['savedOutputContracts']
    (OUT / 'cfa-coverage.json').write_text(json.dumps(coverage, indent=2) + '\n')
    profile = load(OUT / 'profile.json')
    profile.update(device='myron-os4050', firmware='OS4.0.5.0.XPMCNXM',
                   compatibilitySource='myron4050-20261026; frozen full307 features and policies; new firmware calibration',
                   sourceOtaSha256=load(TASK / 'source-identity.json')['sha256'])
    for key in ('deviceTested', 'phoneVerified', 'runtimeTested', 'runtimeVerified',
                'imageVerified', 'savedOutputContractsVerified'):
        profile[key] = False
    (OUT / 'profile.json').write_text(json.dumps(profile, indent=2) + '\n')
    for path in sorted((OUT / 'scripts').glob('*.js')):
        subprocess.run(['node', '--check', str(path)], check=True, capture_output=True)
    rows = [{'path': str(p.relative_to(OUT)), 'sha256': sha(p)}
            for p in sorted(OUT.rglob('*')) if p.is_file()]
    baseline = {str(p.relative_to(BASE)): sha(p) for p in BASE.rglob('*') if p.is_file()}
    differences = [r['path'] for r in rows if baseline.get(r['path']) != r['sha256']]
    expected = {'core.sha256', 'stock-native.sha256', 'stock-config.sha256',
                'chi-override.so', 'payload-extra.tar', 'profile.json', 'cfa-coverage.json',
                'scripts/native.js', 'scripts/field.js', 'scripts/awb-live.js'}
    assert set(differences) == expected, differences
    receipt = {'status': 'PREPARED_PENDING_FINAL_ABI_REVIEW', 'profile': str(OUT),
               'core': core_row, 'changedFiles': differences, 'scriptTransforms': changed,
               'files': rows, 'runtimeTested': False, 'imageVerified': False}
    (TASK / 'profile-preparation.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'profile': str(OUT), 'changedFiles': differences}, indent=2))


if __name__ == '__main__':
    prepare()
