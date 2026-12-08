#!/usr/bin/env python3
"""Create a text/source snapshot of frozen Leica camera build 303."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
import tarfile


SOURCE_ROOT = Path('/Volumes/d/18pm_camera')
DEST_REPO = Path('/Volumes/d/m17-camera-port')
DEST = DEST_REPO / 'work/release303-source'
TASK = SOURCE_ROOT / 'work/pmfix303-20261025'
MODULE = TASK / 'candidate303/module'
APP_SOURCE = TASK / 'app-src303'
MIGRATION_SCRIPT = SOURCE_ROOT / 'work/migrate303-20261025/migrate_full303.py'
TEXT_SUFFIXES = {'.sh', '.js', '.json', '.prop', '.md', '.sha256'}
EXPECTED_PROFILES = {
    'myron-os4040', 'pandora', 'pandora-os4020', 'pandora-os4050',
    'popsicle', 'popsicle-os4020', 'popsicle-os4050', 'pudding',
    'pudding-os4020', 'pudding-os4040', 'pudding-os4050',
}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def file_rows(root: Path) -> list[dict[str, object]]:
    if not root.is_dir():
        raise RuntimeError(f'Missing source directory: {root}')
    rows = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise RuntimeError(f'Symlink is not allowed in frozen input: {path}')
        if path.is_file():
            rows.append({'path': path.relative_to(root).as_posix(),
                         'size': path.stat().st_size, 'sha256': sha(path)})
    return rows


def tree_hash(rows: list[dict[str, object]]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding='utf-8'))


def module_text_file(path: Path) -> bool:
    return path.name == 'skip_mount' or path.suffix.lower() in TEXT_SUFFIXES


def excluded_reason(path: Path) -> str:
    suffix = path.suffix.lower()
    if path.name == '.guard-proof':
        return 'generated integrity seal'
    if suffix == '.apk':
        return 'compiled or proprietary APK binary'
    if suffix == '.zip':
        return 'generated ZIP packaging artifact'
    if suffix == '.so':
        return 'compiled native shared library'
    if suffix == '.tar':
        return 'opaque proprietary camera payload archive'
    if suffix == '.minn':
        return 'proprietary neural model binary'
    if path.parent.name == 'bin' or not suffix:
        return 'compiled runtime executable or binary asset'
    return 'non-source binary asset'


README = '''# Leica camera 0.303 full source snapshot

This is the complete authored 0.303 source snapshot: the exact frozen `app-src303` tree (including branding assets), all authored module scripts and text configuration for all 11 profiles, the 300–303 module assembly/package/diagnostic transforms and checks, the 303 packaging and diagnostics code, its imported APK builder chain, the active native loader/M9 shim/Final selector C sources and builders, release notes for 0.300–0.303, and the shared camera RAW contracts. `SOURCE_MANIFEST.json` records each included file's original source path, destination path, byte count, and SHA-256. `EXCLUDED_MODULE_ASSETS.json` accounts for every omitted file in the frozen 303 module, with its source path, size, SHA-256, and exclusion reason; it also records the hashes of the two project-built shared objects inside the omitted payload archive.

This snapshot is **not a self-contained or independently buildable binary distribution**. Proprietary profile libraries and payload archives, models, loader executables, APKs, generated ZIPs and integrity seals are omitted. `EXTERNAL_DEPENDENCIES.json` lists the external build inputs and host environment that remain necessary. The migrated recipes retain their original repository-relative paths and source-root assumptions for provenance; they have not been rewritten to run from this repository. No phone test, binary rebuild, commit, or push is represented by this snapshot.

The native C sources and builders are limited to the loader and the two project-built libraries present in the 303 runtime payload. The offline `native_null_private_abi` and bootstrap experiments are not staged by this module and are intentionally outside this migration.

The 0.303 release remains a host-validated remote-capture diagnostics test build. The included 0.300–0.303 notes preserve the device-validation boundary for each release.
'''


def main() -> int:
    if not SOURCE_ROOT.is_dir() or not DEST_REPO.is_dir():
        raise RuntimeError('Expected source and destination repositories are unavailable')
    if DEST.exists():
        raise RuntimeError(f'Refusing to overwrite existing snapshot: {DEST}')
    if not APP_SOURCE.is_dir() or not MODULE.is_dir():
        raise RuntimeError('Frozen 303 source or module directory is missing')

    freeze_path = TASK / 'source-freeze-303.json'
    freeze = read_json(freeze_path)
    app_rows = file_rows(APP_SOURCE)
    app_tree_sha = tree_hash(app_rows)
    if (freeze.get('versionCode'), freeze.get('versionName')) != (303, '0.303'):
        raise RuntimeError('303 source freeze has the wrong version')
    if freeze.get('sourceRows') != app_rows or freeze.get('sourceTreeSHA256') != app_tree_sha:
        raise RuntimeError('app-src303 no longer matches its frozen source receipt')
    if Path(str(freeze.get('sourceDir', ''))).resolve() != APP_SOURCE.resolve():
        raise RuntimeError('303 source freeze points to a different app source tree')

    profile_dirs = {p.name for p in (MODULE / 'profiles').iterdir() if p.is_dir()}
    if profile_dirs != EXPECTED_PROFILES:
        raise RuntimeError(f'Unexpected profile inventory: {sorted(profile_dirs)}')

    DEST.mkdir(parents=True)
    manifest_rows: list[dict[str, object]] = []
    copied_module_sources: set[str] = set()

    def add_copy(source: Path, target_rel: str, category: str) -> None:
        if source.is_symlink() or not source.is_file():
            raise RuntimeError(f'Expected regular source file: {source}')
        target = DEST / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise RuntimeError(f'Duplicate snapshot target: {target_rel}')
        shutil.copy2(source, target)
        copied_sha = sha(target)
        source_sha = sha(source)
        if copied_sha != source_sha or target.stat().st_size != source.stat().st_size:
            raise RuntimeError(f'Copy verification failed: {source}')
        manifest_rows.append({
            'category': category, 'source': str(source), 'target': target_rel,
            'size': source.stat().st_size, 'sha256': source_sha,
        })

    # Copy the frozen app tree byte-for-byte, including its raster branding source.
    for source in sorted(APP_SOURCE.rglob('*')):
        if source.is_file():
            add_copy(source, 'app-src303/' + source.relative_to(APP_SOURCE).as_posix(),
                     'frozen-app-source')

    # Carry every authored module text/config/checksum file; list all other files below.
    all_module_files = file_rows(MODULE)
    excluded_rows = []
    for row in all_module_files:
        rel = str(row['path'])
        source = MODULE / rel
        if module_text_file(source):
            target = 'module-source/full303/' + rel
            add_copy(source, target, 'frozen-module-source')
            copied_module_sources.add(rel)
        else:
            excluded_rows.append({
                'source': str(source), 'path': rel, 'size': row['size'],
                'sha256': row['sha256'], 'reason': excluded_reason(source),
            })

    # Keep the exact recipes imported by the 303 build/package chain at their old paths.
    recipe_paths = [
        'work/pmfix303-20261025/build_303.py',
        'work/pmfix303-20261025/package_303.py',
        'work/pmfix303-20261025/diagnostics303.sh',
        'work/pmfix303-20261025/prepare_diagnostics303.py',
        'work/pmfix303-20261025/test_diagnostics303.py',
        'work/diagnostics301-20261025/build_301.py',
        'work/diagnostics301-20261025/package_301.py',
        'work/diagnostics301-20261025/test_process_log_state.py',
        'work/legacy301-debug-20261024/diagnostics301-candidate.sh',
        'work/legacy300-20261024/build_300.py',
        'work/legacy300-20261024/assemble_module300.py',
        'work/startup279-20261023/build_release_279.py',
        'work/compat234-20261019/build237.py',
        'work/compat234-20261019/local_only_variant.py',
        'work/callerfix302-20261025/build_302.py',
        'work/callerfix302-20261025/package_302.py',
        'work/callerfix302-20261025/prepare_overlays302.py',
        'work/callerfix302-20261025/run_host_dispatch_302.py',
        'work/callerfix302-20261025/host_dispatch_302.c',
        'work/ai-sdsr274-20261022/finalize_candidate_package.py',
    ]
    for rel in recipe_paths:
        add_copy(SOURCE_ROOT / rel, 'build-recipes/' + rel, 'build-recipe')
    overlay_paths = [
        'work/callerfix302-20261025/overlay/profiles/pudding-os4050/scripts/native.js',
        'work/callerfix302-20261025/overlay/profiles/popsicle-os4050/scripts/native.js',
    ]
    for rel in overlay_paths:
        add_copy(SOURCE_ROOT / rel, 'build-recipes/' + rel, '302-native-source-overlay')
    add_copy(MIGRATION_SCRIPT,
             'build-recipes/work/migrate303-20261025/migrate_full303.py',
             'migration-recipe')

    # The runtime's small native helpers are the only stand-alone C build sources
    # associated with binaries shipped by the module. The Frida/NDK inputs stay external.
    native_paths = [
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/build_ksu_loader.py',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/check_trace_summary.py',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/check_loader_wait.py',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/ksu_loader.c',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/ksu_socket_label.c',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/build_m9_dlopen_shim.py',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/m9_dlopen_shim.c',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/nezha28_m9_namespace_load.js',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/build_legend_final_selector.py',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/legend_final_selector.c',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/legend_pruner_custom_trial.js',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/check_customizer_abi.py',
        'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/check_snapshot_request_abi.py',
    ]
    for rel in native_paths:
        add_copy(SOURCE_ROOT / rel, 'native-source/' + rel, 'native-loader-source')

    release_docs = [
        'RELEASE_0300_LEGACY_OS4050_20261024.md',
        'RELEASE_0301_DIAGNOSTICS_TEST_20261025.md',
        'RELEASE_0302_FINAL_CALLER_TEST_20261025.md',
        'RELEASE_0303_PM_CAPTURE_TEST_20261025.md',
    ]
    for rel in release_docs:
        add_copy(SOURCE_ROOT / rel, 'docs/' + rel, 'release-notes')
    add_copy(TASK / 'README303.md', 'docs/README303-original.md', 'release-notes')
    add_copy(TASK / 'PM_REVIEW303.md', 'docs/PM_REVIEW303.md', 'release-review')
    add_copy(SOURCE_ROOT / 'records/enhancement/CAMERA_RAW_CONTRACTS.md',
             'raw-contracts/CAMERA_RAW_CONTRACTS.md', 'raw-contracts')

    receipt_paths = [
        'source-freeze-303.json', 'build-receipt-303.json',
        'host-validation-303.json', '303-package-receipt.json',
        'diagnostics-change303.json', 'diagnostics-test303.json',
    ]
    for rel in receipt_paths:
        add_copy(TASK / rel, 'receipts/' + rel, 'host-receipt')
    lineage_receipts = [
        'work/callerfix302-20261025/source-freeze-302.json',
        'work/callerfix302-20261025/build-receipt-302.json',
        'work/callerfix302-20261025/host-validation-302.json',
        'work/callerfix302-20261025/302-package-receipt.json',
        'work/callerfix302-20261025/overlay-receipt302.json',
        'work/callerfix302-20261025/root-overlay-review302.json',
        'work/diagnostics301-20261025/build-receipt-301.json',
        'work/diagnostics301-20261025/host-validation-301.json',
        'work/diagnostics301-20261025/301-package-receipt.json',
        'work/diagnostics301-20261025/process-log-state-test.json',
        'work/legacy300-20261024/full300-zoomfix-source-freeze.json',
        'work/legacy300-20261024/full300-zoomfix-build-result.json',
        'work/legacy300-20261024/host-validation-300-zoomfix.json',
        'work/legacy300-20261024/candidate300-module-receipt.json',
        'work/diagnostics301-return-20261025/caller-guard-audit.json',
    ]
    for rel in lineage_receipts:
        add_copy(SOURCE_ROOT / rel, 'receipts/lineage/' + rel, 'lineage-receipt')
    add_copy(SOURCE_ROOT / 'work/callerfix302-20261025/README302.md',
             'docs/README302-original.md', 'release-notes')
    add_copy(SOURCE_ROOT / 'work/diagnostics301-20261025/HANDOFF.md',
             'docs/DIAGNOSTICS301_HANDOFF.md', 'release-notes')

    (DEST / 'README303.md').write_text(README, encoding='utf-8')
    manifest_rows.append({
        'category': 'snapshot-readme', 'source': 'generated by migrate_full303.py',
        'target': 'README303.md', 'size': (DEST / 'README303.md').stat().st_size,
        'sha256': sha(DEST / 'README303.md'),
    })

    source_module_names = {str(row['path']) for row in all_module_files}
    if copied_module_sources | {str(row['path']) for row in excluded_rows} != source_module_names:
        raise RuntimeError('Module source and excluded-asset lists do not cover the frozen module')
    if len(excluded_rows) + len(copied_module_sources) != len(all_module_files):
        raise RuntimeError('Module source/exclusion rows contain duplicates')

    manifest_rows.sort(key=lambda row: str(row['target']))
    manifest = {
        'schemaVersion': 1,
        'release': 'Leica camera 0.303 full source snapshot',
        'status': 'complete authored source snapshot; not a standalone binary distribution',
        'frozenAppSource': str(APP_SOURCE),
        'frozenAppTreeSHA256': app_tree_sha,
        'frozenModuleSource': str(MODULE),
        'frozenModuleTreeSHA256': tree_hash(all_module_files),
        'profileNames': sorted(profile_dirs),
        'includedFileCount': len(manifest_rows),
        'includedBytes': sum(int(row['size']) for row in manifest_rows),
        'moduleTextFileCount': len(copied_module_sources),
        'moduleTextBytes': sum(int(row['size']) for row in all_module_files
                               if str(row['path']) in copied_module_sources),
        'fileRows': manifest_rows,
    }
    write_json(DEST / 'SOURCE_MANIFEST.json', manifest)
    nested_payload_members = payload_member_hashes()
    write_json(DEST / 'EXCLUDED_MODULE_ASSETS.json', {
        'schemaVersion': 1,
        'sourceModule': str(MODULE),
        'sourceModuleTreeSHA256': tree_hash(all_module_files),
        'excludedFileCount': len(excluded_rows),
        'excludedBytes': sum(int(row['size']) for row in excluded_rows),
        'exclusions': sorted(excluded_rows, key=lambda row: str(row['path'])),
        'nestedProjectBuiltNativeAssets': nested_payload_members,
    })
    write_json(DEST / 'EXTERNAL_DEPENDENCIES.json', external_dependencies())

    # Verify every manifested target and confirm the frozen app source stayed exact.
    for row in manifest_rows:
        target = DEST / str(row['target'])
        if not target.is_file() or target.stat().st_size != row['size'] or sha(target) != row['sha256']:
            raise RuntimeError(f'Snapshot manifest verification failed: {row["target"]}')
    copied_app_rows = file_rows(DEST / 'app-src303')
    if copied_app_rows != app_rows or tree_hash(copied_app_rows) != app_tree_sha:
        raise RuntimeError('Copied app-src303 differs from its frozen source')
    for row in excluded_rows:
        source = MODULE / str(row['path'])
        if source.stat().st_size != row['size'] or sha(source) != row['sha256']:
            raise RuntimeError(f'Excluded asset changed while snapshotting: {row["path"]}')

    receipt = {
        'status': 'PASS_SOURCE_MIGRATION', 'sourceRoot': str(SOURCE_ROOT),
        'destination': str(DEST), 'sourceManifestSHA256': sha(DEST / 'SOURCE_MANIFEST.json'),
        'excludedAssetManifestSHA256': sha(DEST / 'EXCLUDED_MODULE_ASSETS.json'),
        'externalDependenciesSHA256': sha(DEST / 'EXTERNAL_DEPENDENCIES.json'),
        'manifestedSourceFileCount': len(manifest_rows),
        'includedBytes': sum(int(row['size']) for row in manifest_rows),
        'appSourceFileCount': len(app_rows), 'appSourceBytes': sum(int(row['size']) for row in app_rows),
        'moduleSourceFileCount': len(copied_module_sources),
        'moduleSourceBytes': manifest['moduleTextBytes'],
        'excludedModuleAssetCount': len(excluded_rows),
        'excludedModuleAssetBytes': sum(int(row['size']) for row in excluded_rows),
        'nestedProjectBuiltNativeAssetCount': len(nested_payload_members),
        'profileCount': len(profile_dirs), 'phoneAccessed': False,
        'networkAccessed': False, 'binaryRebuilt': False,
        'destinationGitMutated': False,
    }
    write_json(DEST / 'MIGRATION_RECEIPT.json', receipt)
    receipt['totalSnapshotFileCount'] = sum(1 for path in DEST.rglob('*') if path.is_file())
    receipt['totalSnapshotBytes'] = sum(path.stat().st_size for path in DEST.rglob('*') if path.is_file())
    write_json(DEST / 'MIGRATION_RECEIPT.json', receipt)
    # The receipt contains its own final size/count (the first write adds its file).
    receipt['totalSnapshotBytes'] = sum(path.stat().st_size for path in DEST.rglob('*') if path.is_file())
    write_json(DEST / 'MIGRATION_RECEIPT.json', receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def external_dependencies() -> dict[str, object]:
    # Hash existing public/non-secret files for reproducible identification. No
    # key material, SDKs, firmware, photos, APKs, archives, or binary dependencies
    # are copied into the snapshot.
    paths = [
        ('303 parent app source', 'work/callerfix302-20261025/app-src302', 'source-tree'),
        ('303 parent source freeze', 'work/callerfix302-20261025/source-freeze-302.json', 'receipt'),
        ('303 parent build receipt', 'work/callerfix302-20261025/build-receipt-302.json', 'receipt'),
        ('303 parent host validation', 'work/callerfix302-20261025/host-validation-302.json', 'receipt'),
        ('303 parent APK', 'work/callerfix302-20261025/build-output-302/302/leica-camera-0.302-build302.apk', 'APK'),
        ('303 parent APK report', 'work/callerfix302-20261025/build-output-302/302/report.json', 'receipt'),
        ('303 parent APK state', 'work/callerfix302-20261025/build-output-302/302/build-state.json', 'receipt'),
        ('303 parent pre-R8 classes', 'work/callerfix302-20261025/build-output-302/302/classes', 'class-tree'),
        ('302 module source baseline', 'work/callerfix302-20261025/candidate302/module', 'module-tree'),
        ('302 overlay review input', 'work/callerfix302-20261025/root-overlay-review302.json', 'receipt'),
        ('301 profile caller audit', 'work/diagnostics301-return-20261025/caller-guard-audit.json', 'receipt'),
        ('300 module assembly baseline', 'work/ai-sdsr280-20261023/package280-final/module', 'proprietary-module-tree'),
        ('280 runtime build state', 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261008/lsposed/build-state.json', 'receipt'),
        ('activation issuer build state', 'work/18pro-to-17pro-ksu/evidence/activation-issuer/build-state.json', 'receipt'),
        ('279 build receipt', 'work/startup279-20261023/full279-build-result.json', 'receipt'),
        ('280 build receipt', 'work/ai-sdsr280-20261023/full280-build-result.json', 'receipt'),
        ('LSPosed API 82 JAR', 'work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar', 'JAR'),
        ('Modern API 102 JAR', 'work/release231-20261018/api102/api-102.0.0-classes.jar', 'JAR'),
        ('public signing identity', 'sh/.leica-signing/public.der', 'public-key'),
        ('Frida Android header', 'work/18pro-to-17pro-ksu/runtime/frida-core-android/frida-core.h', 'header'),
        ('Frida Android static library', 'work/18pro-to-17pro-ksu/runtime/frida-core-android/libfrida-core.a', 'static-library'),
        ('Frida devkit archive', 'work/18pro-to-17pro-ksu/runtime/frida-core-android/devkit.tar.xz', 'archive'),
        ('300 M9 payload container', 'work/pmfix303-20261025/candidate303/module/payload.tar', 'archive'),
        ('Nezha target ELF evidence', 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration', 'firmware-elf-directory'),
        ('Nezha source ELF evidence', 'work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64', 'firmware-elf-directory'),
        ('303 module loader runtime', 'work/pmfix303-20261025/candidate303/module/bin/leica-loader', 'executable'),
        ('303 module Frida runtime', 'work/pmfix303-20261025/candidate303/module/bin/frida-server', 'executable'),
    ]
    rows = []
    for label, rel, kind in paths:
        path = SOURCE_ROOT / rel
        row: dict[str, object] = {
            'label': label, 'source': str(path), 'kind': kind,
            'included': False, 'exists': path.exists(),
        }
        if path.is_file():
            row.update(size=path.stat().st_size, sha256=sha(path))
        elif path.is_dir() and kind == 'source-tree':
            source_rows = file_rows(path)
            row.update(fileCount=len(source_rows), treeSHA256=tree_hash(source_rows))
        elif path.is_dir() and kind == 'module-tree':
            # The frozen 302 package receipt supplies the inventory boundary;
            # module binaries are intentionally not duplicated here.
            receipt = SOURCE_ROOT / 'work/callerfix302-20261025/302-package-receipt.json'
            row.update(receipt=str(receipt), receiptSHA256=sha(receipt) if receipt.is_file() else None)
        elif path.is_dir() and kind == 'class-tree':
            rows_for_tree = file_rows(path)
            row.update(fileCount=len(rows_for_tree), treeSHA256=tree_hash(rows_for_tree))
        rows.append(row)
    rows.extend([
        {'label': 'JDK 17 host installation', 'source': '/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home', 'kind': 'host-toolchain', 'included': False, 'exists': Path('/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home').exists(), 'sha256': None},
        {'label': 'Android SDK build-tools 34.0.0', 'source': '/Users/kobbin/.local/android-sdk/build-tools/34.0.0', 'kind': 'host-toolchain', 'included': False, 'exists': Path('/Users/kobbin/.local/android-sdk/build-tools/34.0.0').exists(), 'sha256': None},
        {'label': 'Android NDK r27d', 'source': '/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d', 'kind': 'host-toolchain', 'included': False, 'exists': Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d').exists(), 'sha256': None},
        {'label': 'Frida SDK/devkit and compiled runtime libraries', 'source': 'work/18pro-to-17pro-ksu/runtime/frida-core-android', 'kind': 'external-native-dependency', 'included': False, 'sha256': None},
        {'label': 'Private signing material', 'source': 'withheld', 'kind': 'secret', 'included': False, 'sha256': None, 'note': 'Not copied or hashed; no key contents are present in this snapshot.'},
        {'label': 'Debug signing keystore', 'source': 'withheld', 'kind': 'secret', 'included': False, 'sha256': None, 'note': 'Not copied or hashed.'},
        {'label': 'OEM camera firmware/profile payloads/photos', 'source': 'external user/device inputs', 'kind': 'proprietary-assets', 'included': False, 'sha256': None, 'note': 'Not part of the source snapshot; 303 host validation does not establish device acceptance.'},
    ])
    return {
        'schemaVersion': 1,
        'scope': 'external inputs referenced by the 303 recipe chain and native-loader source',
        'note': 'Metadata only. These dependencies are not copied. Hashes are recorded only for available non-secret files; omitted module binary hashes are in EXCLUDED_MODULE_ASSETS.json.',
        'dependencies': rows,
    }


def payload_member_hashes() -> list[dict[str, object]]:
    archive = MODULE / 'payload.tar'
    names = {
        'data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libnezha28_legend_final_selector.so',
        'data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libnezha28_m9_dlopen_shim.so',
    }
    found = []
    with tarfile.open(archive, 'r:*') as tar:
        members = {member.name: member for member in tar.getmembers() if member.name in names}
        if set(members) != names:
            raise RuntimeError(f'Active project native payload members missing: {sorted(names - set(members))}')
        for name in sorted(names):
            member = members[name]
            stream = tar.extractfile(member)
            if stream is None:
                raise RuntimeError(f'Cannot read nested payload member: {name}')
            digest = hashlib.sha256()
            size = 0
            with stream:
                for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
                    digest.update(block)
                    size += len(block)
            if size != member.size:
                raise RuntimeError(f'Nested payload member size mismatch: {name}')
            found.append({
                'source': f'{archive}::{name}', 'path': name, 'size': size,
                'sha256': digest.hexdigest(), 'reason': 'compiled native library; archived binary intentionally omitted',
                'sourceCode': [
                    'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/legend_final_selector.c',
                    'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/m9_dlopen_shim.c',
                ][0 if 'legend_final_selector' in name else 1],
            })
    return found


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f'migrate_full303: {error}', file=sys.stderr)
        raise
