#!/usr/bin/env python3
"""Assemble and host-validate the isolated legacy-source 0.300 module."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path("/Volumes/d/18pm_camera")
TASK = ROOT / "work/legacy300-20261024"
BASE = ROOT / "work/ai-sdsr280-20261023/package280-final/module"
MODULE = TASK / "candidate300/module"
ABI_PROFILES = TASK / "candidate300/profiles"
APK = TASK / "build-output-zoomfix/300/leica-camera-0.300-build300.apk"
BUILD = TASK / "full300-zoomfix-build-result.json"
HOST = TASK / "host-validation-300-zoomfix.json"
FREEZE = TASK / "full300-zoomfix-source-freeze.json"
SOURCE_DIFF = TASK / "leica-flavor-zoomfix.diff"
PHONE_SUMMARY = TASK / "phone300-final-summary.json"
TARGET_PROFILES = {"pandora-os4050", "popsicle-os4050", "pudding-os4050"}
LEGACY_PROFILES = {
    "myron-os4040", "pandora", "pandora-os4020", "popsicle",
    "popsicle-os4020", "pudding", "pudding-os4020", "pudding-os4040",
}
EXPECTED_PROFILES = LEGACY_PROFILES | TARGET_PROFILES
OLD_APK = "Leica-camera-0.280-build280.apk"
NEW_APK = "Leica-camera-0.300-build300.apk"
EXPECTED = {
    "original-camera.apk": "a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0",
    "original-editor.apk": "92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07",
    "payload.tar": "67aec412080074befdb6e1318bc24d22cd2855cd268429a94d69b30cf5d4df66",
    "chi-override.so": "c34b98c3e3477912a1d3facf9d8ee670afe897d29e189e3694bfbe40089a3161",
}
OUTPUT = TASK / "candidate300-module-receipt.json"
ARCHIVE = TASK / "release300/Leica-camera-0.300-build300-KernelSU.zip"
PUBLISHED = ROOT / "zip/Leica-camera-0.300-build300-KernelSU.zip"
FINALIZER = ROOT / "work/ai-sdsr274-20261022/finalize_candidate_package.py"


def load_finalizer():
    spec = importlib.util.spec_from_file_location("finalizer300", FINALIZER)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load packaging helpers: {FINALIZER}")
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def files(root: Path) -> dict[str, Path]:
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise RuntimeError(f"Symlink is not allowed: {path.relative_to(root)}")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = path
    return result


def tree_digest(root: Path) -> str:
    rows = []
    for name, path in sorted(files(root).items()):
        rows.append(f"{name}\0{path.stat().st_size}\0{sha(path)}\n")
    return hashlib.sha256("".join(rows).encode()).hexdigest()


def readme_text() -> str:
    return '''# Leica camera 0.300

作者：酷安kobbin。

本版使用17 Ultra OS4.0.0.28原厂相机与相册编辑来源：Camera APK SHA-256 `a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0`，Editor APK SHA-256 `92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07`。共享Nezha成像来源保留冻结280字节；版本切换没有合入291/292的手动AWB、AEC、LTM或亮度补偿实验。

本模块保留280的八个精确设备profile，并增加pandora-os4050、popsicle-os4050、pudding-os4050三个按实际目标固件建立的离线profile。共11个profile：`myron-os4040`、`pandora`、`pandora-os4020`、`pandora-os4050`、`popsicle`、`popsicle-os4020`、`popsicle-os4050`、`pudding`、`pudding-os4020`、`pudding-os4040`、`pudding-os4050`。Myron OS4.0.4.0继续使用冻结280 profile。安装器继续按实际相机核心库与配置指纹做精确匹配；未知目标保持待适配。

三个OS4.0.5.0 profile经过主机ABI与脚本审计。17 Pro/pandora OS4.0.5.0本版实机验收状态以正式发布记录为准；上一版的设备结果不自动代表本版通过。Pudding/Popsicle OS4.0.5.0仍只有离线候选，尚无本版预览、RAW和最终保存实测。其他旧profile沿用各自原有证据边界。

280中已有的HDSR候选内容按原样保留；本版不宣称AI超级长焦20倍以上处理已修复或通过最终成片验收。M10R不接入，K100停止。
'''


def verify_profile(profile: str, directory: Path) -> dict:
    profile_json = json.loads((directory / "profile.json").read_text())
    if profile_json.get("device") != profile:
        raise RuntimeError(f"{profile}: profile.json device identity mismatch")
    if profile_json.get("newFirmware") != "OS4.0.5.0":
        raise RuntimeError(f"{profile}: expected exact OS4.0.5.0 target")
    source = " ".join(str(profile_json.get(k, "")) for k in ("sourceFirmware", "sourceStrategy"))
    if "OS4.0.0.28" not in source and "4.0.0.28" not in source:
        raise RuntimeError(f"{profile}: source strategy does not identify OS4.0.0.28")
    if profile_json.get("deviceTested") is True or profile_json.get("runtimeTested") is True:
        raise RuntimeError(f"{profile}: host-only candidate incorrectly claims device verification")
    factors = profile_json.get("m9MainGainFactors")
    if factors not in (None, {}):
        raise RuntimeError(f"{profile}: manual M9 AWB calibration is not allowed")
    if profile_json.get("m9CalibrationExperiment"):
        raise RuntimeError(f"{profile}: 291/292 calibration experiment is not allowed")
    return {
        "directory": str(directory),
        "device": profile,
        "newFirmware": profile_json["newFirmware"],
        "sourceStrategy": source.strip(),
        "profileTreeSHA256": tree_digest(directory),
        "files": {name: {"bytes": path.stat().st_size, "sha256": sha(path)}
                  for name, path in sorted(files(directory).items())},
    }


def profile_sets() -> tuple[dict, dict]:
    base_profiles = {p.name for p in (BASE / "profiles").iterdir() if p.is_dir()}
    output_profiles = {p.name for p in (MODULE / "profiles").iterdir() if p.is_dir()}
    if base_profiles != LEGACY_PROFILES:
        raise RuntimeError(f"Frozen280 profile set differs: {sorted(base_profiles ^ LEGACY_PROFILES)}")
    if output_profiles != EXPECTED_PROFILES:
        raise RuntimeError(f"Final profile set differs: {sorted(output_profiles ^ EXPECTED_PROFILES)}")
    for name in sorted(LEGACY_PROFILES):
        base_files = files(BASE / "profiles" / name)
        output_files = files(MODULE / "profiles" / name)
        if set(base_files) != set(output_files) or any(sha(base_files[x]) != sha(output_files[x]) for x in base_files):
            raise RuntimeError(f"Frozen280 profile changed: {name}")
    return {}, {}


def integrate_profiles() -> dict[str, dict]:
    if {p.name for p in ABI_PROFILES.iterdir() if p.is_dir()} != TARGET_PROFILES:
        raise RuntimeError("ABI candidate profile directory set is not the exact three-profile set")
    receipts = {name: json.loads((ABI_PROFILES / name / "receipt.json").read_text())
                for name in TARGET_PROFILES}
    manifest_paths = set()
    for name, receipt in receipts.items():
        candidates = [p for p in receipt.get("evidenceFiles", []) if isinstance(p, str) and p.endswith("profile-manifest.json")]
        if len(candidates) != 1:
            raise RuntimeError(f"{name}: profile receipt must name one top-level manifest")
        manifest_paths.add((ABI_PROFILES / name / candidates[0]).resolve())
    if len(manifest_paths) != 1:
        raise RuntimeError("ABI profiles do not point to the same top-level manifest")
    manifest_path = next(iter(manifest_paths))
    if not manifest_path.is_file():
        raise RuntimeError("ABI candidate profile manifest is missing")
    manifest = json.loads(manifest_path.read_text())
    raw_rows = manifest.get("profiles", {})
    if isinstance(raw_rows, list):
        rows = {row.get("profile", row.get("name")): row for row in raw_rows}
    else:
        rows = raw_rows
    scope = manifest.get("scope", {})
    verification = manifest.get("verification", {})
    if (manifest.get("schema") != "legacy300-profile-manifest-v1"
            or set(rows) != TARGET_PROFILES
            or manifest.get("status") != "PASS_STATIC_AUDIT"
            or scope.get("sourceVersion") != "frozen280 / Nezha OS4.0.0.28"
            or set(scope.get("newTargetProfileNames", [])) != TARGET_PROFILES
            or scope.get("expectedRuntimeProfileCount") != 11
            or verification.get("hostOnly") is not True
            or verification.get("phoneAccessed") is not False
            or verification.get("runtimeInstallOrCapture") is not False):
        raise RuntimeError("ABI manifest does not pass the exact host-only 3-profile scope")
    result = {}
    for name in sorted(TARGET_PROFILES):
        source = ABI_PROFILES / name
        target = MODULE / "profiles" / name
        if target.exists():
            raise RuntimeError(f"Refusing to overwrite target profile: {target}")
        receipt_path = source / "receipt.json"
        receipt = receipts[name]
        receipt_hash = sha(receipt_path) if receipt_path.is_file() else ""
        manifest_row = rows[name]
        if (not receipt_hash or receipt_hash != manifest_row.get("receiptSHA256")
                or manifest_row.get("auditStatus") != "PASS_STATIC_AUDIT_UNVERIFIED_RUNTIME"
                or manifest_row.get("runtimeVerified") is not False
                or manifest_row.get("imageVerified") is not False
                or manifest_row.get("runtimeFileCount") != len(receipt.get("runtimeFiles", []))):
            raise RuntimeError(f"{name}: profile receipt differs from the top manifest")
        proof = verify_profile(name, source)
        runtime_rows = receipt.get("runtimeFiles", [])
        evidence_rows = receipt.get("evidenceFiles", [])
        runtime_names = {row["path"] for row in runtime_rows}
        source_names = {path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()}
        if "receipt.json" in runtime_names or source_names != runtime_names | {"receipt.json"}:
            raise RuntimeError(f"{name}: runtime file allowlist does not cover the staged profile")
        if ({row["path"]: row["sha256"] for row in runtime_rows}
                != {row["path"]: row["sha256"] for row in manifest_row.get("runtimeFiles", [])}):
            raise RuntimeError(f"{name}: manifest runtime file list differs from its signed receipt")
        if (manifest_row.get("targetCore", {}).get("sha256") != receipt.get("target", {}).get("coreSha256")
                or manifest_row.get("targetEngineBuildId") != receipt.get("target", {}).get("engineBuildId")
                or manifest_row.get("targetCustomBuildId") != receipt.get("target", {}).get("targetCustomEngineBuildId")
                or manifest_row.get("targetPayloadExtraSHA256") != receipt.get("target", {}).get("payloadExtraSha256")):
            raise RuntimeError(f"{name}: ABI manifest target IDs or payload hash differ from its receipt")
        target.mkdir()
        for row in runtime_rows:
            src = source / row["path"]
            if not src.is_file() or sha(src) != row["sha256"]:
                raise RuntimeError(f"{name}: runtime file hash differs from its profile receipt: {row['path']}")
            dest = target / row["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        if receipt.get("calibrationIncluded") is not False or receipt.get("phoneAccessed") is not False:
            raise RuntimeError(f"{name}: profile receipt includes calibration or phone access")
        proof["sourceProfileTreeSHA256"] = tree_digest(source)
        proof["runtimeFiles"] = runtime_rows
        proof["evidenceFiles"] = evidence_rows
        proof["integratedProfileTreeSHA256"] = tree_digest(target)
        proof["auditStatus"] = receipt.get("auditStatus")
        proof["sourceProfile"] = receipt.get("source")
        proof["targetABI"] = receipt.get("target")
        proof["externalReceipt"] = {"path": str(receipt_path), "sha256": receipt_hash}
        proof["externalProfileManifest"] = {"path": str(manifest_path), "sha256": sha(manifest_path)}
        result[name] = proof
    return result


def append_profile_source_provenance(profile_receipts: dict[str, dict], finalizer) -> dict:
    catalog_path = MODULE / "source-scripts.json"
    baseline_path = BASE / "source-scripts.json"
    current = json.loads(catalog_path.read_text())
    baseline = json.loads(baseline_path.read_text())
    if current != baseline or not isinstance(current, list):
        raise RuntimeError("Frozen280 source-scripts catalog changed before the 300 forward-port entry")
    if any(row.get("name") == "profile-os4050-forward-port-300" for row in current):
        raise RuntimeError("Source-scripts catalog already contains a build300 forward-port entry")
    manifest_path = ABI_PROFILES.parent / "profile-manifest.json"
    manifest_sha = sha(manifest_path)
    profile_rows = {}
    module_paths = []
    for name in sorted(TARGET_PROFILES):
        proof = profile_receipts[name]
        runtime_files = []
        for row in proof["runtimeFiles"]:
            module_path = f"profiles/{name}/{row['path']}"
            installed = MODULE / module_path
            if sha(installed) != row["sha256"]:
                raise RuntimeError(f"{name}: installed provenance path does not match receipt: {module_path}")
            runtime_files.append({"path": module_path, "bytes": installed.stat().st_size, "sha256": sha(installed)})
            module_paths.append(module_path)
        profile_rows[name] = {
            "sourceProfile": proof["sourceProfile"],
            "targetABI": proof["targetABI"],
            "auditStatus": proof["auditStatus"],
            "receipt": proof["externalReceipt"],
            "runtimeFiles": runtime_files,
            "runtimeVerified": False,
            "imageVerified": False,
            "calibrationIncluded": False,
        }
    entry = {
        "name": "profile-os4050-forward-port-300",
        "candidateNote": "Host-only OS4.0.5.0 profile forward-ports generated from frozen280 Nezha OS4.0.0.28 behavior; 17Pro/Pandora device status is recorded in the final release receipt. Pudding inherits its frozen280 OS4.0.0.40 compatibility profile. Other devices remain offline candidates until independently installed and captured.",
        "sourceBaseline": {
            "module": str(BASE),
            "moduleTreeSHA256": tree_digest(BASE),
            "firmware": "Nezha OS4.0.0.28",
        },
        "targetManifest": {"path": str(manifest_path), "sha256": manifest_sha},
        "profiles": profile_rows,
        "modulePaths": sorted(module_paths),
        "evidenceOnly": True,
    }
    current.append(entry)
    finalizer.atomic_write(catalog_path, (json.dumps(current, ensure_ascii=False, indent=2) + "\n").encode())
    return {"path": str(catalog_path), "sha256": sha(catalog_path),
            "appendedEntry": entry["name"], "preservedFrozen280Entries": len(baseline),
            "sourceProfileManifest": {"path": str(manifest_path), "sha256": manifest_sha},
            "newProfileNames": sorted(profile_rows), "modulePaths": sorted(module_paths)}


def update_profile_dispatch(finalizer) -> dict:
    session = MODULE / "session.sh"
    session_text = session.read_text()
    session_allow_old = '"$MODDIR/profiles/songyuan-os4040") ;; *) exit 1;; esac'
    session_allow_new = ('"$MODDIR/profiles/songyuan-os4040"|"$MODDIR/profiles/pandora-os4050"'
                         '|"$MODDIR/profiles/popsicle-os4050"|"$MODDIR/profiles/pudding-os4050") ;; *) exit 1;; esac')
    if session_text.count(session_allow_old) != 1:
        raise RuntimeError("Frozen280 session profile allowlist anchor changed")
    session_text = session_text.replace(session_allow_old, session_allow_new, 1)
    raw_old = '|| [ "$PROFILE_DIR" = "$MODDIR/profiles/songyuan-os4040" ]; then'
    raw_new = ('|| [ "$PROFILE_DIR" = "$MODDIR/profiles/songyuan-os4040" ]'
               ' || [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora-os4050" ]'
               ' || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os4050" ]'
               ' || [ "$PROFILE_DIR" = "$MODDIR/profiles/pudding-os4050" ]; then')
    if session_text.count(raw_old) != 1:
        raise RuntimeError("Frozen280 raw-CFA dispatch anchor changed")
    session_text = session_text.replace(raw_old, raw_new, 1)
    finalizer.atomic_write(session, session_text.encode())

    service = MODULE / "service.sh"
    service_text = service.read_text()
    service_old = '"$MODDIR/profiles/pudding-os4040") return 0;;'
    service_new = ('"$MODDIR/profiles/pudding-os4040"|"$MODDIR/profiles/pandora-os4050"'
                   '|"$MODDIR/profiles/popsicle-os4050"|"$MODDIR/profiles/pudding-os4050") return 0;;')
    if service_text.count(service_old) != 1:
        raise RuntimeError("Frozen280 private-Harbo profile dispatch anchor changed")
    service_text = service_text.replace(service_old, service_new, 1)
    finalizer.atomic_write(service, service_text.encode())

    allowed_case = next((line for line in session_text.splitlines() if line.startswith("case \"$PROFILE_DIR\" in")), None)
    if not allowed_case:
        raise RuntimeError("Session profile case statement is missing")
    for profile in sorted(EXPECTED_PROFILES):
        result = subprocess.run(["/bin/sh", "-c", allowed_case],
                                env=dict(os.environ, MODDIR="/module", PROFILE_DIR=f"/module/profiles/{profile}"),
                                capture_output=True)
        if result.returncode != 0:
            raise RuntimeError(f"session.sh rejects profile {profile}")
    unknown = subprocess.run(["/bin/sh", "-c", allowed_case],
                             env=dict(os.environ, MODDIR="/module", PROFILE_DIR="/module/profiles/unknown"),
                             capture_output=True)
    if unknown.returncode == 0:
        raise RuntimeError("session.sh accepts an unknown profile")

    raw_gate = next((line for line in session_text.splitlines() if line.strip().startswith("if [ \"$PROFILE_DIR\"")), None)
    if not raw_gate or any(f'"$MODDIR/profiles/{p}"' not in raw_gate for p in TARGET_PROFILES):
        raise RuntimeError("session.sh RAW/CFA gate does not include all OS4.0.5.0 target profiles")
    private_start = service_text.find("private_harbo_split_profile() {")
    private_end = service_text.find("\nstage_private_harbo_json()", private_start)
    if private_start < 0 or private_end < 0:
        raise RuntimeError("Private-Harbo profile function is missing")
    private_function = service_text[private_start:private_end]
    for profile in sorted(EXPECTED_PROFILES):
        code = private_function + "\nprivate_harbo_split_profile"
        result = subprocess.run(["/bin/sh", "-c", code],
                                env=dict(os.environ, MODDIR="/module", PROFILE_DIR=f"/module/profiles/{profile}"),
                                capture_output=True)
        if result.returncode != 0:
            raise RuntimeError(f"service.sh rejects private-Harbo routing for {profile}")
    code = private_function + "\nprivate_harbo_split_profile"
    result = subprocess.run(["/bin/sh", "-c", code],
                            env=dict(os.environ, MODDIR="/module", PROFILE_DIR="/module/profiles/unknown"),
                            capture_output=True)
    if result.returncode == 0:
        raise RuntimeError("service.sh accepts unknown private-Harbo profile")
    return {"sessionAllowedProfiles": sorted(EXPECTED_PROFILES),
            "rawCfaProfiles": sorted(TARGET_PROFILES),
            "privateHarboProfiles": sorted(EXPECTED_PROFILES),
            "unknownRejected": True}


def verify_myron_legacy_profile() -> dict:
    current = ROOT / "work/m9-reference292-20261024/candidate292/module/profiles/myron-os4040"
    profile = MODULE / "profiles/myron-os4040"
    names = ("core.sha256", "stock-native.sha256", "stock-config.sha256", "chi-override.so")
    hashes = {}
    for name in names:
        old_sha, current_sha = sha(profile / name), sha(current / name)
        if old_sha != current_sha:
            raise RuntimeError(f"Frozen280 Myron {name} differs from current292")
        hashes[name] = {"frozen280SHA256": old_sha, "current292SHA256": current_sha, "match": True}
    old_extra = sha(profile / "payload-extra.tar")
    current_extra = sha(current / "payload-extra.tar")
    if old_extra == current_extra:
        raise RuntimeError("Expected 292 Myron payload-extra to contain the excluded calibration overlay")
    return {"profile": "myron-os4040", "matchingTargetFiles": hashes,
            "frozen280PayloadExtraSHA256": old_extra,
            "current292PayloadExtraSHA256": current_extra,
            "calibrationPayloadExcluded": True}


def validate_app() -> dict:
    build = json.loads(BUILD.read_text())
    host = json.loads(HOST.read_text())
    if host.get("status") != "PASS" or host.get("phoneAccessed") is not False:
        raise RuntimeError("App300 host receipt is missing or records phone access")
    if host.get("buildResultSHA256") != sha(BUILD):
        raise RuntimeError("App300 host receipt is not bound to the final zoom-fix build receipt")
    if build.get("versionCode") != 300 or build.get("versionName") != "0.300":
        raise RuntimeError("App build receipt is not version 300")
    if build.get("phoneVerified") is not False:
        raise RuntimeError("App build receipt unexpectedly claims device verification")
    if build.get("changedFiles") != ["LeicaFlavor.java"]:
        raise RuntimeError("App300 source change must be limited to the audited zoom compatibility helper")
    if not SOURCE_DIFF.is_file() or sha(SOURCE_DIFF) != build.get("sourceDiffSHA256"):
        raise RuntimeError("App300 source delta differs from its build receipt")
    freeze = json.loads(FREEZE.read_text())
    if (sha(FREEZE) != build.get("sourceFreeze300SHA256")
            or freeze.get("sourceCopyTreeSHA256") != build.get("sourceCopyTreeSHA256")
            or freeze.get("changedFiles") != ["LeicaFlavor.java"]
            or freeze.get("phoneVerified") is not False):
        raise RuntimeError("App300 source freeze does not match the final zoom-fix build")
    if not APK.is_file() or sha(APK) != build.get("apkSHA256"):
        raise RuntimeError("App300 APK SHA-256 differs from its build receipt")
    result = host.get("apkVerification", {})
    for key, expected in (("versionCode", 300), ("versionName", "0.300"),
                          ("label", "Leica camera"), ("launcherLabel", "Leica camera")):
        if result.get(key) != expected:
            raise RuntimeError(f"Host APK receipt mismatch: {key}")
    if result.get("apkSHA256") != build.get("apkSHA256") or APK.stat().st_size != result.get("apkBytes"):
        raise RuntimeError("Host APK SHA/size differs from the build result")
    expected_cert = "f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5"
    if result.get("certificateSHA256") != expected_cert:
        raise RuntimeError("App300 signer certificate does not match the project signer")
    return {"build": str(BUILD), "buildSHA256": sha(BUILD), "hostValidation": str(HOST),
            "hostValidationSHA256": sha(HOST), "sourceFreeze": str(FREEZE),
            "sourceFreezeSHA256": sha(FREEZE), "sourceDiff": str(SOURCE_DIFF),
            "sourceDiffSHA256": sha(SOURCE_DIFF), "sourceCopyTreeSHA256": build["sourceCopyTreeSHA256"],
            "apk": str(APK), "apkSHA256": sha(APK),
            "apkBytes": APK.stat().st_size, "versionCode": 300, "versionName": "0.300",
            "applicationLabel": "Leica camera", "launcherLabel": "Leica camera",
            "signerCertificateSHA256": result.get("certificateSHA256"),
            "changedFiles": build["changedFiles"],
            "changeSummary": freeze.get("changeSummary")}


def assemble(finalizer) -> dict:
    if OUTPUT.exists():
        raise RuntimeError(f"Refusing to overwrite existing receipt: {OUTPUT}")
    if not MODULE.is_dir() or not BASE.is_dir():
        raise RuntimeError("Frozen280 source module or isolated clone is missing")
    base_files, module_files = files(BASE), files(MODULE)
    if set(base_files) != set(module_files) or any(sha(base_files[n]) != sha(module_files[n]) for n in base_files):
        raise RuntimeError("Candidate module is not an exact content clone of frozen280")
    for name, expected in EXPECTED.items():
        if sha(MODULE / name) != expected:
            raise RuntimeError(f"Frozen280 component changed: {name}")
    app = validate_app()
    profile_receipts = integrate_profiles()
    source_catalog_receipt = append_profile_source_provenance(profile_receipts, finalizer)
    dispatch_receipt = update_profile_dispatch(finalizer)
    myron_receipt = verify_myron_legacy_profile()

    old_apk = MODULE / OLD_APK
    new_apk = MODULE / NEW_APK
    old_apk.unlink()
    shutil.copy2(APK, new_apk)

    service = MODULE / "service.sh"
    text = service.read_text()
    old_marker = 'echo "ready:$target:0.280" > "$RUNDIR/status"'
    if text.count(old_marker) != 1:
        raise RuntimeError("Expected one frozen280 runtime status marker")
    finalizer.atomic_write(service, text.replace(old_marker, old_marker.replace("0.280", "0.300"), 1).encode())

    installer = MODULE / "customize.sh"
    text = installer.read_text()
    if text.count("Leica camera 0.280") != 1 or text.count(OLD_APK) != 2:
        raise RuntimeError("Frozen280 installer version anchors differ from the expected contract")
    text = text.replace("Leica camera 0.280", "Leica camera 0.300", 1).replace(OLD_APK, NEW_APK)
    finalizer.atomic_write(installer, text.encode())

    prop_file = MODULE / "module.prop"
    props = finalizer.parse_props(prop_file)
    if (props.get("id"), props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) != (
            "leica_camera_nezha28", "Leica camera", "0.280", "280", "酷安kobbin"):
        raise RuntimeError("Frozen280 module identity differs from the expected baseline")
    props["version"] = "0.300"
    props["versionCode"] = "300"
    props["description"] = "17 Ultra OS4.0.0.28来源；新增三款OS4.0.5.0离线目标profile。"
    finalizer.atomic_write(prop_file, ("\n".join(f"{k}={v}" for k, v in props.items()) + "\n").encode())
    finalizer.atomic_write(MODULE / "README.md", readme_text().encode())
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)

    shell_files = sorted(MODULE.glob("*.sh"))
    js_files = sorted(MODULE.rglob("*.js"))
    for path in shell_files:
        finalizer.run(["sh", "-n", path])
    for path in js_files:
        finalizer.run(["node", "--check", path])
    classes = TASK / "build-output-zoomfix/300/classes"
    p_check = finalizer.run([finalizer.JAVA, "-cp", classes,
                             "com.kobbin.leicaflavor.P", "--check", MODULE]).strip()
    proof_input = MODULE.parent / ".guard-input300"
    proof_input.write_bytes(b"LCIDX1\n" + (MODULE / "runtime.sha256").read_bytes())
    try:
        finalizer.run(["openssl", "dgst", "-sha256", "-verify", finalizer.PUBLIC_KEY,
                       "-keyform", "DER", "-signature", MODULE / ".guard-proof", proof_input])
    finally:
        proof_input.unlink(missing_ok=True)

    profile_sets()
    if sha(new_apk) != app["apkSHA256"]:
        raise RuntimeError("Integrated adapter APK does not match app300 receipt")
    with zipfile.ZipFile(MODULE / "controls.zip") as controls:
        expected_controls = [path.name for path in sorted(MODULE.glob("*.sh"))]
        if controls.namelist() != expected_controls or any(controls.read(name) != (MODULE / name).read_bytes() for name in expected_controls):
            raise RuntimeError("controls.zip does not exactly match the versioned root shell scripts")
    for name, expected in EXPECTED.items():
        if sha(MODULE / name) != expected:
            raise RuntimeError(f"Frozen280 source component changed during assembly: {name}")

    payload_transition = TASK / "payload_transition300.py"
    profile_transition = TASK / "profile_payload_transition300.py"
    finalizer.run([sys.executable, payload_transition])
    finalizer.run([sys.executable, profile_transition])
    payload_receipt = TASK / "payload-transition300.json"
    profile_receipt = TASK / "profile-payload-transition300.json"

    receipt = {
        "status": "PASS",
        "versionCode": 300,
        "versionName": "0.300",
        "module": str(MODULE),
        "moduleTreeSHA256": tree_digest(MODULE),
        "moduleFileCount": len(files(MODULE)),
        "sourceBaseline": str(BASE),
        "sourceBaselineModuleTreeSHA256": tree_digest(BASE),
        "sourceComponentsPreserved": {name: {"path": str(MODULE / name), "sha256": sha(MODULE / name)} for name in EXPECTED},
        "adapter": app,
        "profileNames": sorted(EXPECTED_PROFILES),
        "profileReceipts": profile_receipts,
        "sourceScriptsForwardPortCatalog": source_catalog_receipt,
        "profileDispatch": dispatch_receipt,
        "myronLegacyProfileComparison": myron_receipt,
        "payloadTransitionReceipt": {"path": str(payload_receipt), "sha256": sha(payload_receipt)},
        "profilePayloadTransitionReceipt": {"path": str(profile_receipt), "sha256": sha(profile_receipt)},
        "myronOs4040Frozen280ProfilePreserved": True,
        "runtimeIndexSHA256": sha(MODULE / "runtime.sha256"),
        "installIndexSHA256": sha(MODULE / "install.sha256"),
        "guardProofSHA256": sha(MODULE / ".guard-proof"),
        "controlsSHA256": sha(MODULE / "controls.zip"),
        "shellSyntaxFiles": len(shell_files),
        "javascriptSyntaxFiles": len(js_files),
        "pCheck": p_check,
        "opensslRuntimeSignatureVerified": True,
        "phoneAccessed": False,
        "phoneVerified": False,
        "zipBuilt": False,
        "evidenceBoundary": "Host assembly and integrity gates only. The 17 Pro OS4.0.5.0 target profile has not been installed or captured under the OS4.0.0.28 source bundle.",
    }
    OUTPUT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    return receipt


def package(finalizer) -> dict:
    if not OUTPUT.is_file():
        raise RuntimeError("Assemble and validate the module before packaging")
    if ARCHIVE.exists() or PUBLISHED.exists() or PUBLISHED.with_suffix(".zip.sha256").exists():
        raise RuntimeError("Refusing to overwrite an existing build300 archive")
    module_receipt = json.loads(OUTPUT.read_text())
    if module_receipt.get("status") != "PASS" or tree_digest(MODULE) != module_receipt.get("moduleTreeSHA256"):
        raise RuntimeError("Candidate module no longer matches its host validation receipt")
    phone = validate_phone_summary(module_receipt)
    member_files = files(MODULE)
    names = sorted(member_files)
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    PUBLISHED.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for name in names:
            path = MODULE / name
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info._compresslevel = 3
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                shutil.copyfileobj(source, target, 4 * 1024 * 1024)
    archive_hashes = {}
    with zipfile.ZipFile(ARCHIVE) as archive:
        if archive.namelist() != names:
            raise RuntimeError("ZIP member order or file set differs from the candidate module")
        for name in names:
            digest = hashlib.sha256()
            with archive.open(name) as source:
                for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
                    digest.update(block)
            archive_hashes[name] = digest.hexdigest()
            if archive_hashes[name] != sha(MODULE / name):
                raise RuntimeError(f"ZIP member SHA mismatch: {name}")
    zip_sha = sha(ARCHIVE)
    os.link(ARCHIVE, PUBLISHED)
    sidecar = ARCHIVE.with_suffix(".zip.sha256")
    sidecar.write_text(f"{zip_sha}  {ARCHIVE.name}\n")
    os.link(sidecar, PUBLISHED.with_suffix(".zip.sha256"))
    if not ARCHIVE.samefile(PUBLISHED) or not sidecar.samefile(PUBLISHED.with_suffix(".zip.sha256")):
        raise RuntimeError("Release ZIP evidence and published artifact must be hardlinks")
    receipt = {
        "status": "PASS",
        "zip": str(PUBLISHED),
        "zipSHA256": zip_sha,
        "zipBytes": ARCHIVE.stat().st_size,
        "zipMemberCount": len(names),
        "zipMemberSHA256": archive_hashes,
        "zipHardlinkedToEvidence": ARCHIVE.samefile(PUBLISHED),
        "moduleReceipt": str(OUTPUT),
        "moduleReceiptSHA256": sha(OUTPUT),
        "phoneSummary": str(PHONE_SUMMARY),
        "phoneSummarySHA256": phone["summarySHA256"],
        "candidateModuleTreeSHA256": module_receipt["moduleTreeSHA256"],
        "moduleRuntimeIndexSHA256": module_receipt["runtimeIndexSHA256"],
        "device": phone["device"],
        "profile": phone["profile"],
        "firmware": phone["firmware"],
        "runtimeStatus": phone["runtimeStatus"],
        "finalPhotoHashes": phone["finalPhotoHashes"],
        "finalPhoneState": phone["finalPhoneState"],
        "phoneAccessed": True,
        "packageProcessPhoneAccessed": False,
        "deviceVerified": True,
        "deviceVerifiedScope": "17 Pro / Pandora OS4.0.5.0 only",
        "photoVerified": True,
    }
    release_receipt = ARCHIVE.with_name("300-package-receipt.json")
    release_receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    return receipt


def validate_phone_summary(module_receipt: dict) -> dict:
    if not PHONE_SUMMARY.is_file():
        raise RuntimeError(f"Root phone evidence is required before packaging: {PHONE_SUMMARY}")
    summary = json.loads(PHONE_SUMMARY.read_text())
    if summary.get("status") != "PASS":
        raise RuntimeError("phone300-final-summary.json status must be PASS")
    if summary.get("candidateModuleTreeSHA256") != module_receipt.get("moduleTreeSHA256"):
        raise RuntimeError("Phone evidence is not bound to this exact assembled module tree")
    if summary.get("moduleRuntimeIndexSHA256") != module_receipt.get("runtimeIndexSHA256"):
        raise RuntimeError("Phone evidence runtime index does not match the assembled module")
    if summary.get("finalSavedPhotosVerified") is not True:
        raise RuntimeError("Phone evidence must verify saved final photos")
    if summary.get("device") != "pandora" or summary.get("profile") != "pandora-os4050":
        raise RuntimeError("Only the exact Pandora / 17 Pro profile is in scope for this phone receipt")
    firmware = str(summary.get("firmware", ""))
    if "OS4.0.5.0" not in firmware:
        raise RuntimeError("Phone evidence firmware must identify Pandora OS4.0.5.0")
    runtime_status = str(summary.get("runtimeStatus", ""))
    if not re.fullmatch(r"ready:[^:]+:0\.300", runtime_status):
        raise RuntimeError("Phone evidence must show active ready:<pid>:0.300 runtime")

    final_state = summary.get("finalPhoneState")
    if not isinstance(final_state, dict) or final_state.get("lockedVerified") is not True:
        raise RuntimeError("Phone evidence must verify the device is locked at the end")
    if final_state.get("keyguardShowing") is not True or final_state.get("screenOn") is not False:
        raise RuntimeError("Phone evidence final state must show keyguard up and screen off")

    rows = summary.get("captures")
    if rows is not None:
        if not isinstance(rows, list) or not rows:
            raise RuntimeError("Phone evidence captures must be a nonempty list")
        photo_hashes = {}
        for row in rows:
            if not isinstance(row, dict) or row.get("finalSaved") is not True:
                raise RuntimeError("Each phone capture must be explicitly marked finalSaved")
            digest = row.get("sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise RuntimeError("Each final capture must include a lowercase SHA-256")
            if row.get("phoneSha256", digest) != digest:
                raise RuntimeError("Final photo local and phone hashes differ")
            key = row.get("path") or row.get("filename")
            if not isinstance(key, str) or not key:
                raise RuntimeError("Each final capture must identify its path or filename")
            photo_hashes[key] = digest
    else:
        raw_hashes = summary.get("finalPhotoHashes")
        if isinstance(raw_hashes, dict):
            photo_hashes = raw_hashes
        elif isinstance(raw_hashes, list):
            photo_hashes = {row.get("path", row.get("filename")): row.get("sha256")
                            for row in raw_hashes if isinstance(row, dict)}
        else:
            raise RuntimeError("Phone evidence must include final photo hashes")
        if not photo_hashes:
            raise RuntimeError("Phone evidence final photo hash set is empty")
        if any(not isinstance(k, str) or not k or not isinstance(v, str)
               or not re.fullmatch(r"[0-9a-f]{64}", v) for k, v in photo_hashes.items()):
            raise RuntimeError("Phone evidence final photo hash set is malformed")

    return {
        "summarySHA256": sha(PHONE_SUMMARY),
        "device": summary["device"],
        "profile": summary["profile"],
        "firmware": firmware,
        "runtimeStatus": runtime_status,
        "finalPhotoHashes": photo_hashes,
        "finalPhoneState": final_state,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--assemble", action="store_true", help="Integrate audited profiles and seal module300")
    parser.add_argument("--package", action="store_true", help="Build ZIP after device evidence is ready")
    args = parser.parse_args()
    if args.assemble == args.package:
        parser.error("choose exactly one of --assemble or --package")
    finalizer = load_finalizer()
    result = assemble(finalizer) if args.assemble else package(finalizer)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
