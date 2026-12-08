#!/usr/bin/env python3
"""Copy frozen 309 authored sources, preserving provenance and binary exclusions."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path('/Volumes/d/18pm_camera')
REPO = Path('/Volumes/d/m17-camera-port')
DEST = REPO / 'work/release309-source'
TASK = ROOT / 'work/rawguard309-20261026'
MODULE = TASK / 'candidate309/module'


def sha(path):
    with path.open('rb') as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
        return digest.hexdigest()


def rows(root):
    result = []
    for path in sorted(root.rglob('*')):
        assert not path.is_symlink(), path
        if path.is_file():
            result.append(dict(path=path.relative_to(root).as_posix(), size=path.stat().st_size, sha256=sha(path)))
    return result


def main():
    assert not DEST.exists(), DEST
    freeze = json.loads((TASK / 'source-freeze-309.json').read_text())
    assert (freeze['versionCode'], freeze['versionName']) == (309, '0.309')
    assert rows(TASK / 'app-src309') == freeze['sourceRows']
    assembly = json.loads((TASK / 'assembly-receipt-309.json').read_text())
    module_rows = rows(MODULE)
    assert sorted(module_rows, key=lambda r: r['path']) == assembly['files']
    profiles = sorted(p.name for p in (MODULE / 'profiles').iterdir() if p.is_dir())
    assert len(profiles) == 12
    manifest = []

    def copy(source, target, category):
        assert source.is_file() and not source.is_symlink(), source
        out = DEST / target
        assert not out.exists(), out
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, out)
        assert sha(source) == sha(out)
        manifest.append(dict(source=str(source), target=target, category=category,
                             size=out.stat().st_size, sha256=sha(out)))

    for row in freeze['sourceRows']:
        copy(TASK / 'app-src309' / row['path'], 'app-src309/' + row['path'], 'frozen-app-source')
    excluded = []
    for row in module_rows:
        path = MODULE / row['path']
        if path.suffix.lower() in {'.sh', '.js', '.json', '.prop', '.md', '.sha256'} or path.name == 'skip_mount':
            copy(path, 'module-source/full309/' + row['path'], 'frozen-module-source')
        else:
            excluded.append(dict(row, reason='binary payload, compiled artifact, or generated integrity seal; not source'))

    # Reuse the previously reviewed native sources and inherited build recipes.
    old = json.loads((REPO / 'work/release303-source/SOURCE_MANIFEST.json').read_text())
    for row in old['fileRows']:
        if row['target'].startswith(('build-recipes/', 'native-source/')):
            source = Path(row['source'])
            assert sha(source) == row['sha256'], source
            copy(source, row['target'], 'inherited-303-source')

    recipe_dirs = ['work/rawguard309-20261026', 'work/myron4050-20261026',
                   'work/diagnostics308-20261026']
    for directory in recipe_dirs:
        for path in sorted((ROOT / directory).iterdir()):
            if path.is_file() and path.suffix in {'.py', '.js'}:
                copy(path, 'build-recipes/' + path.relative_to(ROOT).as_posix(), '309-build-chain')
    names = ['build_306.py', 'build_306b.py', 'build_307.py', 'assemble_306.py', 'assemble_307.py', 'package_306.py', 'package_307.py']
    for name in names:
        rel = 'work/history306-20261025/' + name
        copy(ROOT / rel, 'build-recipes/' + rel, '307-build-chain')
    for name in ['build_304.py', 'assemble304.py', 'assemble304b.py', 'assemble304c.py', 'assemble304d.py',
                 'package304.py', 'prepare_color304.py', 'prepare_color304b.py', 'prepare_color_all304.py', 'prepare_pm304.py']:
        rel = 'work/color304-20261025/' + name
        copy(ROOT / rel, 'build-recipes/' + rel, '304-build-chain')
    for name in ['source-freeze-309.json', 'build-receipt-309.json', 'host-validation-309.json',
                 'assembly-receipt-309.json', 'guard-regression-309.json', '309-package-receipt.json']:
        copy(TASK / name, 'receipts/' + name, '309-host-receipt')
    for directory, names in {
        'work/diagnostics308-20261026': ['fix-receipt.json', 'guard-regression.json', 'root-review.json'],
        'work/myron4050-20261026': ['source-freeze-308.json', 'build-receipt-308.json', 'host-validation-308.json', 'assembly-receipt-308.json', '308-package-receipt.json', 'integration-receipt.json', 'root-review.json'],
        'work/history306-20261025': ['source-freeze-307.json', 'build-receipt-307.json', 'host-validation-307.json', 'assembly-receipt-307.json', '307-package-receipt.json', 'frozen-inputs-304d-306.json'],
    }.items():
        for name in names:
            rel = directory + '/' + name
            copy(ROOT / rel, 'receipts/lineage/' + rel, 'lineage-receipt')
    for name in ['RELEASE_0304_COLOR_PM_CFA_20261025.md', 'RELEASE_0307_TASK_HISTORY_20261025.md',
                 'ADAPT_MYRON_OS4050_20261026.md', 'RELEASE_0308_K90PM_OS4050_TEST_20261026.md',
                 'DIAGNOSIS_0308_MYRON_RAW_GUARD_20261026.md', 'RELEASE_0309_RAW_CORE_GUARD_TEST_20261026.md']:
        copy(ROOT / name, 'docs/' + name, 'release-notes')
    copy(ROOT / 'records/enhancement/CAMERA_RAW_CONTRACTS.md', 'raw-contracts/CAMERA_RAW_CONTRACTS.md', 'raw-contracts')
    for rel in ['sh/generate_activation_key.sh', 'sh/.leica-signing/public.der']:
        copy(ROOT / rel, 'build-recipes/' + rel, 'signing-source-or-public-key')
    copy(Path(__file__).resolve(), 'build-recipes/work/migrate309-20261028/migrate_full309.py', 'migration-recipe')
    (DEST / 'EXCLUDED_MODULE_ASSETS.json').write_text(json.dumps(dict(files=excluded), ensure_ascii=False, indent=2) + '\n')
    (DEST / 'SOURCE_MANIFEST.json').write_text(json.dumps(dict(
        release='Leica camera 0.309 full source snapshot', frozenAppSource=str(TASK / 'app-src309'),
        frozenAppTreeSHA256=freeze['sourceTreeSHA256'], frozenModuleSource=str(MODULE),
        frozenModuleTreeSHA256=assembly['moduleTreeSHA256'], profileNames=profiles,
        files=sorted(manifest, key=lambda r: r['target'])), ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(dict(copiedFiles=len(manifest), excludedModuleAssets=len(excluded), profiles=len(profiles))))


if __name__ == '__main__':
    main()
