#!/usr/bin/env python3
"""Prepare/build the Full 277 app APK from an isolated frozen source tree.

No APK is built unless --build is supplied. This wrapper deliberately emits no
KSU ZIP; the module/package transaction is owned by the release coordinator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[2]
TASK_DIR = ROOT / 'work/startup279-20261023'
FULL_SOURCE = ROOT / 'work/k90-capacity-278-20261023/full-src'
LITE_SOURCE = ROOT / 'work/ai-sdsr274-20261022/lite-src'
LITE_PREPARATION = ROOT / 'work/ai-sdsr274-20261022/lite-preparation.json'
BASELINE_267 = ROOT / 'work/repair267-m9-lens-match-20261022/app-src267'
BUILD237 = ROOT / 'work/compat234-20261019/build237.py'
APK_ROOT = ROOT / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261008/lsposed'
TASK = ROOT / 'work/18pro-to-17pro-ksu'
INDEPENDENT = TASK / 'evidence/leica-moment-nezha28/resume-20261009/independent-app'
ISSUER_STATE = TASK / 'evidence/activation-issuer/build-state.json'
PRIOR_RESULT = ROOT / 'work/k90-capacity-278-20261023/full278-build-result.json'
EXPECTED_CERT = 'f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
JDK = Path('/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home')
BT = Path('/Users/kobbin/.local/android-sdk/build-tools/34.0.0')
MODERN_API = ROOT / 'work/release231-20261018/api102/api-102.0.0-classes.jar'
MODERN_API_SHA = 'a515dd7a53cd7a47c05e101dff77d61acb3091a97b20a885b9ea3494412db985'
SIGNING = ROOT / 'sh/.leica-signing'
KEYSTORE = Path('/Users/kobbin/.android/debug.keystore')

FULL_NAMES = (
    'MomentLicense.java', 'MomentActivation.java', 'MomentTrial.java', 'P.java',
    'CameraStartup.java', 'RearMenu.java', 'RearDevice.java', 'NativeControls.java',
    'EditorLeicaIdentity.java', 'PortraitCompatibility.java', 'GalleryMomentEntry.java',
    'GalleryDiagnostics.java', 'M9NeutralCorrection.java', 'M9NeutralPostprocess.java',
)
LITE_NAMES = ('P.java', 'CameraStartup.java', 'RearMenu.java', 'RearDevice.java', 'NativeControls.java')
LITE_FORBIDDEN = (
    'com.miui.mediaeditor', 'GalleryMomentEntry', 'GalleryDiagnostics', 'MomentActivation',
    'MomentTrial', 'MomentLicense(', 'EditorLeicaIdentity', 'M9NeutralPostprocess',
    'M9NeutralCorrection', 'PortraitCompatibility', 'EditorSnapshot', 'MomentLicense.java',
    '--editor', '--restore-editor-scope', '--gallery', '--hold-editor-provider',
    'original-editor.apk', 'installGalleryMomentEntry',
)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def file_rows(root: Path) -> list[dict[str, object]]:
    if not root.is_dir():
        raise RuntimeError(f'Source tree is missing: {root}')
    rows = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise RuntimeError(f'Symlink source is unsupported: {path}')
        if path.is_file():
            rows.append({'path': path.relative_to(root).as_posix(),
                         'size': path.stat().st_size, 'sha256': sha(path)})
    return rows


def tree_hash(rows: list[dict[str, object]]) -> str:
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return sha_bytes(encoded)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f'{label}: expected one exact builder anchor, found {count}')
    return text.replace(old, new, 1)


def generated_builder(variant: str) -> str:
    text = BUILD237.read_text(encoding='utf-8')
    old_src = "SRC=Path('/Volumes/d/18pm_camera/work/compat234-20261019/app-src233')"
    source = FULL_SOURCE if variant == 'full' else LITE_SOURCE
    text = replace_once(text, old_src, f"SRC=Path('{source}')", 'source root')
    old_full = "source_names=('MomentLicense.java','MomentActivation.java','MomentTrial.java','P.java','CameraStartup.java','RearMenu.java','GalleryMomentEntry.java','GalleryDiagnostics.java')"
    new_full = 'source_names=' + repr(FULL_NAMES)
    text = replace_once(text, old_full, new_full, 'Full Java roster')
    text = replace_once(text, 'output_state=state', "output_state=build/'build-state.json'",
                        'version-local state path')

    if variant == 'lite':
        text = replace_once(text, 'from local_only_variant import apply_local_only_variant\n',
                            '# Lite source is already transformed; never replay the legacy patcher.\n',
                            'legacy Lite patcher import')
        old_transform = "if LOCAL_ONLY:\n    flavor_source,program_source=apply_local_only_variant(flavor_source,program_source)\n    shutil.copyfile(SRC/'local_only_variant.py',build/'local_only_variant.py')\n"
        text = replace_once(text, old_transform,
                            "assert LOCAL_ONLY and not (SRC/'local_only_variant.py').exists(),'Lite source must be pre-transformed'\n",
                            'legacy Lite patch application')
        old_lite_names = "if LOCAL_ONLY:\n    source_names=('MomentLicense.java','MomentTrial.java','P.java','CameraStartup.java','RearMenu.java')\n"
        new_lite_names = 'if LOCAL_ONLY:\n    source_names=' + repr(LITE_NAMES) + '\n'
        text = replace_once(text, old_lite_names, new_lite_names, 'Lite Java roster')
        old_pair = (
            "    full_report_path=OUT/str(version)/'report.json'\n"
            "    assert state.is_file() and full_report_path.is_file(),'paired full build state/report missing'\n"
            "    full_state=json.loads(state.read_text())\n"
        )
        new_pair = (
            "    full_state_path=OUT/str(version)/'build-state.json'\n"
            "    full_report_path=OUT/str(version)/'report.json'\n"
            "    assert full_state_path.is_file() and full_report_path.is_file(),'paired full build state/report missing'\n"
            "    full_state=json.loads(full_state_path.read_text())\n"
        )
        text = replace_once(text, old_pair, new_pair, 'paired Full receipt validation')
        text = replace_once(text,
            'paired_full_hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (state,full_report_path,full_apk)}',
            'paired_full_hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (full_state_path,full_report_path,full_apk)}',
            'paired Full immutable inputs')
        text = replace_once(text, "    build=OUT/'local-only'/str(version)\n",
                            "    version=int(local_only_base_value)+1\n    assert version==276,'Lite release must be version 276'\n    build=OUT/str(version)\n",
                            'Lite version increment')
        old_trial_checks = (
            "print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentTrial').strip(),flush=True)\n"
            "code=run(TASK.parents[1]/'sh/generate_activation_key.sh').strip()\n"
            "print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentLicense',code,public).strip(),flush=True)\n"
        )
        text = replace_once(text, old_trial_checks,
            "if not LOCAL_ONLY:\n"
            "    print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentTrial').strip(),flush=True)\n"
            "    code=run(TASK.parents[1]/'sh/generate_activation_key.sh').strip()\n"
            "    print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentLicense',code,public).strip(),flush=True)\n",
            'removed Lite trial/license tests')
        old_forbidden = (
            "    for forbidden in ('com.miui.mediaeditor','com.miui.mediaeditor.api','GalleryMomentEntry','GalleryDiagnostics',\n"
            "                      'MomentActivation','EditorSnapshot','original-editor.apk','--gallery','--restore-editor-scope',\n"
            "                      '--hold-editor-provider'):\n"
        )
        new_forbidden = '    for forbidden in ' + repr(LITE_FORBIDDEN) + ':\n'
        text = replace_once(text, old_forbidden, new_forbidden, 'Lite DEX exclusion set')
    else:
        # The Full 275 tree is frozen 267 plus the GalleryMomentEntry fix only.
        pass

    old_row_variant = "if LOCAL_ONLY: row['variant']='local-only'\n"
    new_row_variant = (
        "if LOCAL_ONLY:\n"
        "    row['variant']='lite'\n"
        "    for key in ('trialFreeUses','trialModes','trialCharge','activationSeconds','activationUse'):\n"
        "        row.pop(key,None)\n"
        "    row['features']={'gallerySecondEnhancement':False,'trialActivation':False}\n"
        "else:\n"
        "    row['variant']='full'\n"
    )
    text = replace_once(text, old_row_variant, new_row_variant, 'variant-accurate report fields')
    return text


def validate_full_source() -> tuple[list[dict[str, object]], set[str]]:
    baseline = file_rows(BASELINE_267)
    source = file_rows(FULL_SOURCE)
    baseline_map = {row['path']: row for row in baseline}
    source_map = {row['path']: row for row in source}
    if baseline_map.keys() != source_map.keys():
        raise RuntimeError('Full 275 source file roster differs from frozen 267')
    changed = {name for name in baseline_map if baseline_map[name] != source_map[name]}
    if changed != {'GalleryMomentEntry.java', 'compat/XposedHelpers.java'}:
        raise RuntimeError(f'Full 277 must differ from frozen 267 only at GalleryMomentEntry.java and compat/XposedHelpers.java; got {sorted(changed)}')
    for name in FULL_NAMES:
        if name not in source_map:
            raise RuntimeError(f'Full 275 source is missing required class {name}')
    java_text = '\n'.join(path.read_text(encoding='utf-8') for path in FULL_SOURCE.rglob('*.java'))
    if re.search(r'M10R|m10r', java_text, re.I):
        raise RuntimeError('Full 275 source contains M10R')
    if 'build=87;' not in (FULL_SOURCE / 'LeicaFlavor.java').read_text(encoding='utf-8'):
        raise RuntimeError('Full 275 LeicaFlavor build marker no longer matches audited builder')
    return source, changed


def validate_lite_source() -> tuple[list[dict[str, object]], dict[str, object]]:
    rows = file_rows(LITE_SOURCE)
    prep = json.loads(LITE_PREPARATION.read_text(encoding='utf-8'))
    if Path(prep['sourceOutput']).resolve() != LITE_SOURCE.resolve():
        raise RuntimeError('Lite preparation receipt names a different source tree')
    if prep.get('liteScope') != ['com.android.camera']:
        raise RuntimeError('Lite preparation receipt does not specify camera-only scope')
    if (LITE_SOURCE / 'local_only_variant.py').exists():
        raise RuntimeError('Lite tree contains the obsolete Full-to-Lite patcher')
    for name in ('LeicaFlavor.java', *LITE_NAMES):
        if not (LITE_SOURCE / name).is_file():
            raise RuntimeError(f'Lite source is missing required class {name}')
    p_source = (LITE_SOURCE / 'P.java').read_text(encoding='utf-8')
    if 'MomentLicenseKey.VALUE' not in p_source or 'stock-editor.sha256' not in p_source:
        raise RuntimeError('Lite P signed-index key/legacy safety guard was lost')
    for removed in ('MomentLicense.java', 'MomentTrial.java', 'MomentActivation.java',
                    'GalleryMomentEntry.java', 'GalleryDiagnostics.java',
                    'EditorLeicaIdentity.java', 'M9NeutralPostprocess.java',
                    'M9NeutralCorrection.java', 'PortraitCompatibility.java'):
        if (LITE_SOURCE / removed).exists():
            raise RuntimeError(f'Lite source unexpectedly contains removed class {removed}')
    flavor = (LITE_SOURCE / 'LeicaFlavor.java').read_text(encoding='utf-8')
    if 'handleLoadPackage' not in flavor or 'installMomentReadiness' not in flavor:
        raise RuntimeError('Lite source lost its LeicaFlavor camera entry/guards')
    if prep.get('status', '').find('candidate') < 0:
        raise RuntimeError('Lite preparation receipt is not the reviewed source candidate')
    return rows, prep


def numeric_dirs(path: Path) -> list[int]:
    return [int(item.name) for item in path.iterdir()
            if item.is_dir() and item.name.isdecimal()] if path.is_dir() else []


def tracked_versions() -> list[int]:
    values = [86, *numeric_dirs(APK_ROOT), *numeric_dirs(INDEPENDENT)]
    state = APK_ROOT / 'build-state.json'
    if state.is_file():
        values.append(int(json.loads(state.read_text())['versionCode']))
    if ISSUER_STATE.is_file():
        values.append(int(json.loads(ISSUER_STATE.read_text())['versionCode']))
    return values


def paths_for(variant: str) -> tuple[int, Path, Path, Path]:
    version = 279 if variant == 'full' else 280
    apk_dir = APK_ROOT / str(version)
    stem = 'full279' if variant == 'full' else 'lite280'
    freeze = TASK_DIR / f'{stem}-source-freeze.json'
    result = TASK_DIR / f'{stem}-build-result.json'
    return version, apk_dir, freeze, result


def prior_full_result() -> dict[str, object]:
    freeze_path = TASK_DIR / 'full275-source-freeze.json'
    result_path = TASK_DIR / 'full275-build-result.json'
    if not freeze_path.is_file() or not result_path.is_file():
        raise RuntimeError('Lite 276 requires the reviewed Full 275 freeze and build result')
    result = json.loads(result_path.read_text())
    apk_dir = APK_ROOT / '275'
    report_path = apk_dir / 'report.json'
    state_path = apk_dir / 'build-state.json'
    if not report_path.is_file() or not state_path.is_file():
        raise RuntimeError('Full 275 report/build-state receipts are missing')
    report, state = json.loads(report_path.read_text()), json.loads(state_path.read_text())
    apk = apk_dir / 'leica-camera-0.275-build275.apk'
    if not apk.is_file() or result.get('versionCode') != 275 or result.get('apkSHA256') != sha(apk):
        raise RuntimeError('Full 275 receipt does not match its APK')
    if report.get('versionCode') != 275 or state.get('versionCode') != 275:
        raise RuntimeError('Full 275 report/build-state version mismatch')
    return result


def preflight(variant: str) -> dict[str, object]:
    version, apk_dir, freeze_path, result_path = paths_for(variant)
    if freeze_path.exists() or result_path.exists():
        raise RuntimeError(f'Refusing to overwrite prior freeze/result: {freeze_path} or {result_path}')
    if apk_dir.exists():
        raise RuntimeError(f'Refusing to overwrite build output: {apk_dir}')
    latest = max(tracked_versions())
    if latest != 278:
        raise RuntimeError(f'Full 279 expects latest source APK version 278, found {latest}')
    if not PRIOR_RESULT.is_file():
        raise RuntimeError('274 build result receipt is missing')
    prior = json.loads(PRIOR_RESULT.read_text())
    if int(prior.get('versionCode', -1)) != 278 or prior.get('versionName') != '0.278':
        raise RuntimeError('Full 278 build result does not match expected previous Full version')
    if prior.get('signerCertificateSHA256') != EXPECTED_CERT:
        raise RuntimeError('274 signer certificate no longer matches the release key contract')
    if not (SIGNING / 'public.der').is_file() or not KEYSTORE.is_file():
        raise RuntimeError('Existing signing key/keystore input is missing')
    if sha(SIGNING / 'public.der') != prior.get('signingPublicKeySHA256'):
        raise RuntimeError('Signing public key differs from 274')
    if not MODERN_API.is_file() or sha(MODERN_API) != MODERN_API_SHA:
        raise RuntimeError('Compile-only API 102 dependency is missing or changed')
    if not BUILD237.is_file():
        raise RuntimeError('Audited build237 entry point is missing')

    if variant == 'full':
        rows, changed = validate_full_source()
        frozen_path = ROOT / 'work/k90-capacity-278-20261023/full278-source-freeze.json'
        frozen = json.loads(frozen_path.read_text())
        if rows != frozen.get('sourceRows') or tree_hash(rows) != frozen.get('sourceTreeSHA256'):
            raise RuntimeError('Full 279 input differs from the frozen 0.278 source tree')
        previous_version = 278
        previous_apk = APK_ROOT / '278/leica-camera-0.278-build278.apk'
        if not previous_apk.is_file() or sha(previous_apk) != prior.get('apkSHA256'):
            raise RuntimeError('Previous Full 275 APK does not match its build receipt')
        prep = None
    else:
        rows, prep = validate_lite_source()
        changed = set(prep.get('changedFiles', {}).keys())
        previous_version = 275
        previous = prior_full_result()
        previous_apk = Path(previous['apk'])
        if max(tracked_versions()) != 275:
            raise RuntimeError('Lite 276 can only follow the completed Full 275 build')
    return {
        'variant': variant, 'versionCode': version, 'versionName': f'0.{version}',
        'sourceDir': str(FULL_SOURCE if variant == 'full' else LITE_SOURCE),
        'sourceTreeSHA256': tree_hash(rows), 'changedFiles': sorted(changed),
        'previousVersion': previous_version, 'previousApk': str(previous_apk),
        'previousApkSHA256': sha(previous_apk), 'outputDir': str(apk_dir),
        'sourceFreeze': str(freeze_path), 'buildResult': str(result_path),
        'expectedSignerCertificateSHA256': EXPECTED_CERT,
        'appLabel': 'Leica camera',
        'scope': ['com.android.camera'] if variant == 'lite' else ['com.android.camera', 'com.miui.mediaeditor'],
        'apkBuildWillRun': False,
    }


def launcher_icon_hashes(apk: Path) -> dict[str, str]:
    with zipfile.ZipFile(apk) as archive:
        names = [name for name in archive.namelist()
                 if name.startswith('res/') and ('ic_launcher' in name or 'ic_launcher_round' in name)]
        if not names:
            raise RuntimeError(f'Launcher icon resources missing: {apk}')
        return {name: sha_bytes(archive.read(name)) for name in names}


def execute_build(variant: str, plan: dict[str, object]) -> dict[str, object]:
    version, apk_dir, freeze_path, result_path = paths_for(variant)
    # Recheck all no-overwrite boundaries immediately before creating the freeze.
    if freeze_path.exists() or result_path.exists() or apk_dir.exists():
        raise RuntimeError('Refusing to overwrite an existing release artifact')
    rows = file_rows(Path(plan['sourceDir']))
    freeze = dict(plan, sourceRows=rows,
                  sourceFreezeCreatedBeforeBuild=True,
                  phoneVerified=False, formalZipBuilt=False)
    freeze_path.write_text(json.dumps(freeze, ensure_ascii=False, indent=2) + '\n')
    builder = generated_builder(variant)
    compile(builder, str(BUILD237), 'exec')
    if variant == 'full':
        os.environ['LEICA_LOCAL_ONLY'] = '0'
        os.environ.pop('LEICA_LOCAL_ONLY_BASE_VERSION', None)
    else:
        os.environ['LEICA_LOCAL_ONLY'] = '1'
        os.environ['LEICA_LOCAL_ONLY_BASE_VERSION'] = '275'
    sys.path.insert(0, str(BUILD237.parent))
    exec(compile(builder, str(BUILD237), 'exec'), {'__name__': '__main__'})

    report_path = apk_dir / 'report.json'
    state_path = apk_dir / 'build-state.json'
    if not report_path.is_file() or not state_path.is_file():
        raise RuntimeError('Build did not emit version-local state and report')
    report = json.loads(report_path.read_text())
    state = json.loads(state_path.read_text())
    apk = apk_dir / f'leica-camera-0.{version}-build{version}.apk'
    if report.get('versionCode') != version or state.get('versionCode') != version:
        raise RuntimeError('APK report/build-state versionCode mismatch')
    if report.get('versionName') != f'0.{version}' or state.get('versionName') != f'0.{version}':
        raise RuntimeError('APK report/build-state versionName mismatch')
    if Path(report.get('apk', '')) != apk or not apk.is_file() or report.get('sha256') != sha(apk):
        raise RuntimeError('APK output path/SHA differs from build report')
    if report.get('label') != 'Leica camera' or report.get('launcherLabel') != 'Leica camera':
        raise RuntimeError('APK label contract failed')
    if report.get('scope') != plan['scope']:
        raise RuntimeError('APK scope contract failed')
    if variant == 'lite':
        if report.get('variant') != 'lite' or any(key in report for key in
                ('trialFreeUses', 'trialModes', 'trialCharge', 'activationSeconds', 'activationUse')):
            raise RuntimeError('Lite report falsely includes Full trial/activation claims')
    elif report.get('variant') != 'full':
        raise RuntimeError('Full report variant marker missing')

    env = dict(os.environ, JAVA_HOME=str(JDK), PATH=str(JDK / 'bin') + os.pathsep + os.environ['PATH'])
    badging = subprocess.run([str(BT / 'aapt'), 'dump', 'badging', str(apk)],
                             check=True, capture_output=True, text=True, env=env).stdout
    if f"versionCode='{version}' versionName='0.{version}'" not in badging:
        raise RuntimeError('aapt version check failed')
    if "application-label:'Leica camera'" not in badging or not re.search(r"launchable-activity:.*label='Leica camera'", badging):
        raise RuntimeError('aapt application/launcher label check failed')
    signature = subprocess.run([str(BT / 'apksigner'), 'verify', '--print-certs', str(apk)],
                               check=True, capture_output=True, text=True, env=env).stdout
    cert = re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)', signature)
    if not cert or cert.group(1).lower() != EXPECTED_CERT:
        raise RuntimeError('APK certificate fingerprint changed')
    prior = json.loads(PRIOR_RESULT.read_text()) if variant == 'full' else prior_full_result()
    if report.get('signingPublicKeySha256') != prior.get('signingPublicKeySHA256'):
        raise RuntimeError('APK signing public key changed from previous variant')
    previous_apk = Path(plan['previousApk'])
    icons = launcher_icon_hashes(apk)
    previous_icons = launcher_icon_hashes(previous_apk)
    if icons != previous_icons:
        raise RuntimeError('Launcher icon resources differ from previous release APK')
    with zipfile.ZipFile(apk) as archive:
        scope = archive.read('META-INF/xposed/scope.list').decode().splitlines()
        if scope != plan['scope']:
            raise RuntimeError('Xposed static scope list differs from variant contract')
        if any(name.startswith('de/robv/') for name in archive.namelist()):
            raise RuntimeError('APK contains unrelocated legacy Xposed classes')
        dex = archive.read('classes.dex')
        if variant == 'lite':
            found = [marker for marker in LITE_FORBIDDEN if marker.encode() in dex]
            if found:
                raise RuntimeError(f'Lite DEX contains removed integration symbols: {found}')
        else:
            classes = apk_dir / 'classes'
            for class_file in ('GalleryMomentEntry.class', 'GalleryDiagnostics.class'):
                if not (classes / 'com/kobbin/leicaflavor' / class_file).is_file():
                    raise RuntimeError(f'Full pre-R8 class output is missing {class_file}')
            for marker in (b'leica_camera_gallery_ready_v1', b'provider_hook_installed', b'GALLERY_DB_DIAGNOSTIC'):
                if marker not in dex:
                    raise RuntimeError(f'Full DEX is missing retained Gallery behavior marker {marker!r}')
    if report.get('originalCameraApkModified') is not False:
        raise RuntimeError('APK build must not modify/re-sign the original camera APK')

    result = {
        'versionCode': version, 'versionName': f'0.{version}', 'variant': variant,
        'apk': str(apk), 'apkSHA256': sha(apk), 'apkBytes': apk.stat().st_size,
        'sourceDir': plan['sourceDir'], 'sourceTreeSHA256': plan['sourceTreeSHA256'],
        'sourceFreeze': str(freeze_path), 'previousVersion': plan['previousVersion'],
        'previousApkSHA256': plan['previousApkSHA256'], 'changedFiles': plan['changedFiles'],
        'signerCertificateSHA256': cert.group(1).lower(),
        'signingPublicKeySHA256': report['signingPublicKeySha256'],
        'applicationLabel': report['label'], 'launcherLabel': report['launcherLabel'],
        'iconResourceSHA256': icons, 'scope': report['scope'],
        'phoneVerified': False, 'formalZipBuilt': False,
        'originalCameraApkModified': False,
    }
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


def self_check() -> dict[str, object]:
    full = generated_builder('full')
    lite = generated_builder('lite')
    compile(full, str(BUILD237), 'exec')
    compile(lite, str(BUILD237), 'exec')
    if 'apply_local_only_variant(' in lite or 'from local_only_variant import' in lite:
        raise RuntimeError('Lite builder can replay the old source transformation')
    if "if not LOCAL_ONLY:" not in lite or "com.kobbin.leicaflavor.LeicaFlavor" not in lite:
        raise RuntimeError('Lite self-check/LeicaFlavor checks were removed')
    if "com.kobbin.leicaflavor.P',option" not in lite:
        raise RuntimeError('Lite P invalid-option guard tests were removed')
    if 'version==276' not in lite or "build=OUT/str(version)" not in lite or "OUT/'local-only'/str(version)" in lite:
        raise RuntimeError('Lite does not use the distinct standard version-276 output directory')
    if repr(FULL_NAMES) not in full or repr(LITE_NAMES) not in lite:
        raise RuntimeError('Full/Lite Java class rosters do not match the reviewed source contract')
    if "row.pop(key,None)" not in lite or "row['variant']='full'" not in full:
        raise RuntimeError('Variant-specific build report handling is incomplete')
    lite_rows, prep = validate_lite_source()
    baseline_rows = file_rows(BASELINE_267)
    if not {'GalleryMomentEntry.java', *FULL_NAMES}.issubset({r['path'] for r in baseline_rows}):
        raise RuntimeError('Frozen 267 baseline is missing expected Full source classes')
    return {
        'status': 'PASS', 'builder': str(BUILD237),
        'fullGeneratorCompiles': True, 'liteGeneratorCompiles': True,
        'legacyLiteTransformAbsent': True, 'leicaFlavorSelfCheckRetained': True,
        'litePInvalidOptionChecksRetained': True,
        'liteSourceTreeSHA256': tree_hash(lite_rows),
        'litePreparationStatus': prep.get('status'),
        'apkBuilt': False, 'zipBuilt': False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=('full', 'lite'), help='Full 275 or Lite 276')
    parser.add_argument('--preflight', action='store_true', help='run host-only checks without writing/building')
    parser.add_argument('--build', action='store_true', help='execute the approved APK build; never creates a ZIP')
    parser.add_argument('--self-check', action='store_true', help='validate exact builder rewrites without source freeze/build')
    args = parser.parse_args()
    if args.self_check:
        print(json.dumps(self_check(), ensure_ascii=False, indent=2))
        return 0
    if not args.variant or args.preflight == args.build:
        parser.error('choose --variant and exactly one of --preflight or --build')
    plan = preflight(args.variant)
    if args.preflight:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(execute_build(args.variant, plan), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
