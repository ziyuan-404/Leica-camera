#!/usr/bin/env python3
"""Assemble host-only candidate304a from frozen module303 and a reviewed policy overlay."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = Path(__file__).resolve().parent
BASE = ROOT / "work/pmfix303-20261025/candidate303/module"
BASE_BUILD = ROOT / "work/pmfix303-20261025/build-receipt-303.json"
BASE_HOST = ROOT / "work/pmfix303-20261025/host-validation-303.json"
BASE_PACKAGE = ROOT / "work/pmfix303-20261025/303-package-receipt.json"
APK = TASK / "build-output-304/304/leica-camera-0.304-build304.apk"
BASE_APK = ROOT / "work/pmfix303-20261025/build-output-303/303/leica-camera-0.303-build303.apk"
APK_REPORT = APK.parent / "report.json"
APK_STATE = APK.parent / "build-state.json"
BUILD_RECEIPT = TASK / "build-receipt-304.json"
HOST_VALIDATION = TASK / "host-validation-304.json"
SOURCE_304 = TASK / "app-src304"
SOURCE_FREEZE_304 = TASK / "source-freeze-304.json"
CANDIDATE = TASK / "candidate304a"
MODULE = CANDIDATE / "module"
ASSEMBLY_RECEIPT = TASK / "assembly-receipt-304a.json"
FINALIZER_PATH = ROOT / "work/ai-sdsr274-20261022/finalize_candidate_package.py"
OVERLAY_ROOT = "overlay"
PROFILE = "pandora-os4050"
OLD_APK_NAME = "Leica-camera-0.303-build303.apk"
NEW_APK_NAME = "Leica-camera-0.304-build304.apk"
EXPECTED_SCOPE = ["com.android.camera", "com.miui.mediaeditor"]
OVERLAY_PATHS = {
    f"profiles/{PROFILE}/payload-extra.tar",
    f"profiles/{PROFILE}/scripts/native.js",
    f"profiles/{PROFILE}/profile.json",
}
SOURCE_INDEX_NAME = "source-scripts.json"
SPEC = importlib.util.spec_from_file_location("finalizer304", FINALIZER_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Cannot import existing package finalizer: {FINALIZER_PATH}")
finalizer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(finalizer)


def sha(path: Path) -> str:
    return finalizer.sha(path)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> dict:
    if not path.is_file():
        raise RuntimeError(f"Missing required receipt or manifest: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def hashes(root: Path) -> dict[str, str]:
    return {name: sha(path) for name, path in sorted(finalizer.tree_files(root).items())}


def tree_hash(root: Path) -> str:
    if not root.is_dir():
        raise RuntimeError(f"Missing source tree: {root}")
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(f"Symlink in source tree: {path}")
        if path.is_file():
            rows.append({"path": path.relative_to(root).as_posix(),
                         "size": path.stat().st_size, "sha256": sha(path)})
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return sha_bytes(payload)


def safe_rel(value: str) -> PurePosixPath:
    rel = PurePosixPath(value)
    if not value or rel.is_absolute() or any(part in (".", "..") for part in rel.parts):
        raise RuntimeError(f"Unsafe relative path: {value!r}")
    return rel


def checked_child(root: Path, relative: str) -> Path:
    rel = safe_rel(relative)
    path = root.joinpath(*rel.parts)
    cursor = root
    for part in rel.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise RuntimeError(f"Symlink is not allowed: {cursor}")
    if path.resolve().parent != path.parent.resolve():
        raise RuntimeError(f"Path escapes its directory: {relative}")
    return path


def atomic_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    if temp.exists() or temp.is_symlink():
        raise RuntimeError(f"Temporary path exists: {temp}")
    mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else stat.S_IMODE(source.stat().st_mode)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with source.open("rb") as src, os.fdopen(fd, "wb") as dst:
            shutil.copyfileobj(src, dst, 4 * 1024 * 1024)
            dst.flush()
            os.fsync(dst.fileno())
        os.chmod(temp, mode)
        os.replace(temp, target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def atomic_text(path: Path, value: str) -> None:
    finalizer.atomic_write(path, value.encode("utf-8"))


def replace(path: Path, old: str, new: str, count: int) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != count:
        raise RuntimeError(f"Unexpected replacement anchor in {path.name}: {old!r}")
    atomic_text(path, text.replace(old, new))


def verify_index(module: Path, name: str) -> dict[str, str]:
    index = module / name
    if not index.is_file():
        raise RuntimeError(f"Missing {name}")
    verified: dict[str, str] = {}
    for line in index.read_text(encoding="utf-8").splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2 or len(fields[0]) != 64:
            raise RuntimeError(f"Malformed {name} row: {line!r}")
        digest, relative = fields[0].lower(), fields[1].strip()
        if any(c not in "0123456789abcdef" for c in digest):
            raise RuntimeError(f"Malformed SHA256 in {name}: {digest!r}")
        rel = safe_rel(relative)
        path = module.joinpath(*rel.parts)
        if path.is_symlink() or not path.is_file() or relative in verified:
            raise RuntimeError(f"Invalid or duplicate indexed path in {name}: {relative}")
        actual = sha(path)
        if actual != digest:
            raise RuntimeError(f"{name} mismatch for {relative}: {actual}")
        verified[relative] = digest
    if not verified:
        raise RuntimeError(f"Empty index: {name}")
    return verified


def verify_runtime_signature(module: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="leica304-guard-") as temp_dir:
        index = Path(temp_dir) / "guard-index"
        index.write_bytes(b"LCIDX1\n" + (module / "runtime.sha256").read_bytes())
        finalizer.run([
            "openssl", "dgst", "-sha256", "-verify", finalizer.PUBLIC_KEY,
            "-keyform", "DER", "-signature", module / ".guard-proof", index,
        ])


def tar_rows(path: Path, read_contents: bool) -> tuple[list[str], dict[str, tuple], dict[str, str]]:
    names: list[str] = []
    metadata: dict[str, tuple] = {}
    contents: dict[str, str] = {}
    with tarfile.open(path, mode="r:*") as archive:
        for item in archive.getmembers():
            safe_rel(item.name.rstrip("/") or item.name)
            if item.issym() or item.islnk() or item.isdev() or item.isfifo():
                raise RuntimeError(f"Unsupported link/device in payload tar {path}: {item.name}")
            if not (item.isfile() or item.isdir()):
                raise RuntimeError(f"Unsupported tar entry in {path}: {item.name}")
            if item.name in metadata:
                raise RuntimeError(f"Duplicate tar member in {path}: {item.name}")
            names.append(item.name)
            metadata[item.name] = (
                item.size, item.mode, item.mtime, item.uid, item.gid, item.uname,
                item.gname, item.type, item.linkname, dict(item.pax_headers),
            )
            if read_contents and item.isfile():
                stream = archive.extractfile(item)
                if stream is None:
                    raise RuntimeError(f"Cannot read payload tar member: {item.name}")
                digest = hashlib.sha256()
                bytes_read = 0
                with stream:
                    for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
                        bytes_read += len(block)
                        digest.update(block)
                if bytes_read != item.size:
                    raise RuntimeError(f"Truncated payload tar member: {item.name}")
                contents[item.name] = digest.hexdigest()
    if not names:
        raise RuntimeError(f"Empty payload tar: {path}")
    return names, metadata, contents


def validate_trial_tar(policy: dict, old_tar: Path, new_tar: Path) -> dict[str, object]:
    if policy.get("memberSetUnchanged") is not True or policy.get("tarMemberMetadataUnchanged") is not True:
        raise RuntimeError("Policy manifest does not attest an unchanged tar member set and metadata")
    if policy.get("tarDiffLimitedToSelectedM9Payloads") is not True:
        raise RuntimeError("Policy manifest does not limit changes to selected M9 payloads")
    if sha(old_tar) != policy.get("sourcePayloadExtraTarSHA256"):
        raise RuntimeError("Frozen P4050 payload-extra.tar differs from the policy baseline SHA")
    if sha(new_tar) != policy.get("newPayloadExtraTarSHA256"):
        raise RuntimeError("Policy payload-extra.tar differs from its manifest SHA")
    if new_tar.stat().st_size != policy.get("payloadExtraTarBytes"):
        raise RuntimeError("Policy payload-extra.tar byte count differs from its manifest")
    old_names, old_meta, old_members = tar_rows(old_tar, True)
    new_names, new_meta, new_members = tar_rows(new_tar, True)
    if old_names != new_names or old_meta != new_meta:
        raise RuntimeError("Policy payload tar changed member order or metadata")
    expected: dict[str, dict] = {}
    for row in policy.get("payloadMembers", []):
        name = str(row.get("member", ""))
        safe_rel(name)
        if name in expected:
            raise RuntimeError(f"Duplicate declared payload member: {name}")
        expected[name] = row
    changed = {name for name in old_members if old_members[name] != new_members.get(name)}
    if changed != set(expected):
        raise RuntimeError(f"Payload tar changed members outside the manifest: {sorted(changed ^ set(expected))}")
    for name, row in expected.items():
        if (old_members.get(name) != row.get("oldSHA256") or
                new_members.get(name) != row.get("newSHA256")):
            raise RuntimeError(f"Payload member hashes do not match the manifest: {name}")
    return {
        "memberCount": len(old_names), "memberOrderUnchanged": True,
        "metadataUnchanged": True, "changedMembers": sorted(changed),
        "onlyDeclaredM9MembersChanged": True,
    }


def policy_inputs(policy_dir: Path) -> tuple[dict, Path, Path, dict[str, Path]]:
    if policy_dir.is_symlink() or not policy_dir.is_dir():
        raise RuntimeError(f"Policy directory is missing or symlinked: {policy_dir}")
    policy_dir = policy_dir.resolve(strict=True)
    manifest_path = policy_dir / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise RuntimeError(f"Required policy manifest is missing: {manifest_path}")
    overlay_root = policy_dir / OVERLAY_ROOT
    if overlay_root.is_symlink() or not overlay_root.is_dir():
        raise RuntimeError(f"Policy overlay directory is missing: {overlay_root}")
    manifest = load_json(manifest_path)
    if manifest.get("name") != "color304-policy-trial-a":
        raise RuntimeError("Unexpected policy overlay name")
    if manifest.get("deviceTested") is not False or manifest.get("packageBuilt") is not False:
        raise RuntimeError("Policy manifest must remain host-only and un-packaged")
    expected_base = (BASE / "profiles" / PROFILE).relative_to(ROOT).as_posix()
    if manifest.get("base") != expected_base:
        raise RuntimeError("Policy manifest is not based on frozen 303 Pandora OS4.0.5.0")
    file_hashes = manifest.get("files")
    if not isinstance(file_hashes, dict) or set(file_hashes) != OVERLAY_PATHS:
        raise RuntimeError(f"Policy manifest must enumerate exactly {sorted(OVERLAY_PATHS)}")
    overlay_files: dict[str, Path] = {}
    for relative, expected_hash in file_hashes.items():
        source = checked_child(overlay_root, relative)
        if not source.is_file() or source.is_symlink() or sha(source) != expected_hash:
            raise RuntimeError(f"Overlay file is missing or differs from manifest: {relative}")
        overlay_files[relative] = source
    profile = json.loads(overlay_files[f"profiles/{PROFILE}/profile.json"].read_text(encoding="utf-8"))
    if (profile.get("device") != PROFILE or profile.get("experimental") is not True or
            profile.get("candidate") is not True or profile.get("deviceTested") is not False or
            profile.get("runtimeTested") is not False or profile.get("runtimeVerified") is not False or
            profile.get("imageVerified") is not False):
        raise RuntimeError("Policy profile must remain explicitly experimental and unverified")
    if sha(BASE / f"profiles/{PROFILE}/scripts/native.js") != manifest.get("nativeOverlay", {}).get("baseSHA256"):
        raise RuntimeError("Policy native overlay baseline is not frozen 303")
    native_rel = f"profiles/{PROFILE}/scripts/native.js"
    if manifest.get("nativeOverlay", {}).get("overlaySHA256") != file_hashes[native_rel]:
        raise RuntimeError("Policy native overlay receipt SHA mismatch")
    if manifest.get("nativeOverlay", {}).get("output") != (
            (policy_dir / OVERLAY_ROOT / native_rel).resolve().relative_to(ROOT).as_posix()):
        raise RuntimeError("Policy native overlay output path does not match --policy-dir")
    for key in ("sourceQueryModesUnchanged", "registryGuardsUnchanged",
                "ultraKeepsTargetLTM_TMC_CC", "teleKeepsTargetCC"):
        if manifest.get("nativeOverlay", {}).get(key) is not True:
            raise RuntimeError(f"Policy native overlay contract missing: {key}")
    checks = manifest.get("hostChecks", {})
    if (checks.get("cPredicateExhaustivePassed") is not True or
            checks.get("nodeSyntaxCheckPassed") is not True or
            checks.get("nodeSelfcheckPassed") is not True or
            checks.get("sourceQueryModesAndRegistryCodeUnchanged") is not True):
        raise RuntimeError("Policy overlay host checks did not pass")
    parameters = manifest.get("parameters", {})
    if (profile.get("m9MainGainFactors", {}).get("red") != parameters.get("main", {}).get("AWBFactors", {}).get("R") or
            profile.get("m9MainGainFactors", {}).get("blue") != parameters.get("main", {}).get("AWBFactors", {}).get("B") or
            profile.get("m9TeleGainFactors", {}).get("red") != parameters.get("tele", {}).get("AWBFactors", {}).get("R") or
            profile.get("m9TeleGainFactors", {}).get("blue") != parameters.get("tele", {}).get("AWBFactors", {}).get("B") or
            profile.get("m9NominalAEStops", {}).get("main") != parameters.get("main", {}).get("nominalAEStops") or
            profile.get("m9NominalAEStops", {}).get("tele") != parameters.get("tele", {}).get("nominalAEStops")):
        raise RuntimeError("Policy profile parameter summary disagrees with its manifest")
    return manifest, manifest_path, overlay_root, overlay_files


def verify_apk_inputs() -> tuple[dict, dict, dict, dict]:
    for path in (BASE_BUILD, BASE_HOST, BASE_PACKAGE, BASE_APK, APK, APK_REPORT, APK_STATE,
                 BUILD_RECEIPT, HOST_VALIDATION, SOURCE_FREEZE_304, SOURCE_304):
        if not path.exists():
            raise RuntimeError(f"Missing frozen APK/build input: {path}")
    build = load_json(BUILD_RECEIPT)
    host = load_json(HOST_VALIDATION)
    freeze = load_json(SOURCE_FREEZE_304)
    base_build = load_json(BASE_BUILD)
    base_host = load_json(BASE_HOST)
    base_package = load_json(BASE_PACKAGE)
    report, state = load_json(APK_REPORT), load_json(APK_STATE)
    if (build.get("versionCode"), build.get("versionName"), build.get("variant")) != (304, "0.304", "full"):
        raise RuntimeError("APK build receipt is not full version 304")
    if host.get("status") != "PASS" or host.get("phoneAccessed") is not False or host.get("zipBuilt") is not False:
        raise RuntimeError("APK304 host-only validation is missing or not clean")
    if (host.get("buildReceiptSHA256") != sha(BUILD_RECEIPT) or
            host.get("sourceReceiptSHA256") != sha(SOURCE_FREEZE_304) or
            host.get("normalizedDexCheckPassedForNoFunctionalSourceChanges") is not True):
        raise RuntimeError("APK304 host validation does not bind the exact-copy build receipts")
    if (freeze.get("sourceCopyExact") is not True or freeze.get("codeChanges") != [] or
            freeze.get("versionCode") != 304 or freeze.get("versionName") != "0.304" or
            Path(str(freeze.get("sourceDir", ""))).resolve() != SOURCE_304.resolve() or
            tree_hash(SOURCE_304) != freeze.get("sourceTreeSHA256")):
        raise RuntimeError("app-src304 does not match its no-source-change freeze")
    if (Path(str(build.get("apk", ""))).resolve() != APK.resolve() or
            build.get("apkSHA256") != sha(APK) or
            Path(str(build.get("sourceDir", ""))).resolve() != SOURCE_304.resolve() or
            build.get("sourceTreeSHA256") != freeze.get("sourceTreeSHA256")):
        raise RuntimeError("APK304 build receipt does not match the frozen source/APK")
    for row in (report, state):
        if ((row.get("versionCode"), row.get("versionName")) != (304, "0.304") or
                Path(str(row.get("apk", ""))).resolve() != APK.resolve() or
                row.get("sha256") != sha(APK) or
                row.get("label") != "Leica camera" or row.get("launcherLabel") != "Leica camera" or
                row.get("scope") != EXPECTED_SCOPE):
            raise RuntimeError("APK304 report/state mismatch")
    host_apk = host.get("apkVerification", {})
    if ((host_apk.get("versionCode"), host_apk.get("versionName")) != (304, "0.304") or
            host_apk.get("apkSHA256") != sha(APK) or
            host_apk.get("label") != "Leica camera" or
            host_apk.get("launcherLabel") != "Leica camera" or
            host_apk.get("scope") != EXPECTED_SCOPE):
        raise RuntimeError("APK304 host validation APK metadata mismatch")
    if (base_build.get("versionCode"), base_build.get("versionName")) != (303, "0.303"):
        raise RuntimeError("Frozen APK build receipt is not 303")
    if base_host.get("status") != "PASS" or base_package.get("versionCode") != 303:
        raise RuntimeError("Frozen 303 APK/host/package receipts are inconsistent")
    base_icon = base_build.get("apkMemberDeltaVs302", {}).get("iconResourceSHA256")
    new_icon = build.get("apkMemberDeltaVs303", {}).get("iconResourceSHA256")
    if not base_icon or new_icon != base_icon:
        raise RuntimeError("APK304 icon resources differ from frozen 303")
    verify_build = {
        "versionCode": 304, "versionName": "0.304", "variant": "full",
        "phoneVerified": False, "formalZipBuilt": False,
        "applicationLabel": build.get("applicationLabel"),
        "launcherLabel": build.get("launcherLabel"),
        "originalCameraApkModified": False,
        "signerCertificateSHA256": build.get("signerCertificateSHA256"),
        "iconResourceSHA256": new_icon, "scope": build.get("scope"),
        "apk": str(APK), "apkSHA256": build.get("apkSHA256"),
    }
    apk_check = finalizer.verify_apk(verify_build, 304, "full", APK, {"iconResourceSHA256": base_icon})
    verify_base_build = {
        "versionCode": 303, "versionName": "0.303", "variant": "full",
        "phoneVerified": False, "formalZipBuilt": False,
        "applicationLabel": base_build.get("applicationLabel"),
        "launcherLabel": base_build.get("launcherLabel"),
        "originalCameraApkModified": False,
        "signerCertificateSHA256": base_build.get("signerCertificateSHA256"),
        "iconResourceSHA256": base_icon, "scope": base_build.get("scope"),
        "apk": str(BASE_APK), "apkSHA256": base_build.get("apkSHA256"),
    }
    finalizer.verify_apk(verify_base_build, 303, "full", BASE_APK, {"iconResourceSHA256": base_icon})
    if (apk_check.get("sha256") != host.get("apkVerification", {}).get("apkSHA256") or
            apk_check.get("certificateSHA256") != build.get("signerCertificateSHA256")):
        raise RuntimeError("APK304 host receipt does not match independent APK verification")
    return build, host, base_package, apk_check


def verify_base_module(base_package: dict, base_build: dict) -> dict[str, str]:
    if not BASE.is_dir():
        raise RuntimeError(f"Frozen module303 missing: {BASE}")
    before = hashes(BASE)
    if sha(BASE / "runtime.sha256") != base_package.get("runtimeIndexSHA256"):
        raise RuntimeError("Frozen module303 runtime index differs from package receipt")
    if before.get(OLD_APK_NAME) != base_build.get("apkSHA256"):
        raise RuntimeError("Frozen module303 APK differs from build receipt")
    props = finalizer.parse_props(BASE / "module.prop")
    if (props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) != (
            "Leica camera", "0.303", "303", "酷安kobbin"):
        raise RuntimeError("Frozen module303 property version/name/author mismatch")
    for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
        verify_index(BASE, index)
    verify_runtime_signature(BASE)
    return before


def update_source_scripts(module: Path, original: list, manifest: dict,
                          manifest_path: Path, overlay_files: dict[str, Path],
                          base_hashes: dict[str, str]) -> dict:
    data = copy.deepcopy(original)
    entries = [row for row in data if row.get("name") == "profile-os4050-forward-port-300"]
    if len(entries) != 1:
        raise RuntimeError("Expected one historical OS4.0.5.0 profile source record")
    profile = entries[0].get("profiles", {}).get(PROFILE)
    if not isinstance(profile, dict) or profile.get("runtimeVerified") is not False or profile.get("imageVerified") is not False:
        raise RuntimeError("Historical Pandora4050 source profile record is malformed")
    before_index = copy.deepcopy(profile)
    updated = []
    for relative in sorted(OVERLAY_PATHS):
        rows = [row for row in profile.get("runtimeFiles", []) if row.get("path") == relative]
        if len(rows) != 1 or rows[0].get("sha256") != base_hashes[relative]:
            raise RuntimeError(f"Historical runtimeFiles entry differs from frozen module: {relative}")
        source = overlay_files[relative]
        rows[0]["bytes"] = source.stat().st_size
        rows[0]["sha256"] = sha(source)
        updated.append({
            "path": relative, "baseSHA256": base_hashes[relative],
            "sha256": sha(source), "bytes": source.stat().st_size,
        })
    appended = {
        "name": "color304-policy-trial-a",
        "versionCode": 304,
        "versionName": "0.304",
        "candidateNote": "Pandora OS4.0.5.0 M9 main/tele AWB and AE compensation experiment; not physical calibration. Pudding motion-photo Gallery-return hang remains unlocated and unfixed.",
        "profile": PROFILE,
        "base303ModulePath": str(BASE),
        "base303ModuleTreeSHA256": tree_hash(BASE),
        "base303PackageReceiptPath": str(BASE_PACKAGE),
        "base303PackageReceiptSHA256": sha(BASE_PACKAGE),
        "overlayManifestPath": str(manifest_path),
        "overlayManifestSHA256": sha(manifest_path),
        "overrides": updated,
        "runtimeVerified": False,
        "imageVerified": False,
        "physicalCalibrationVerified": False,
    }
    data.append(appended)
    atomic_text(module / SOURCE_INDEX_NAME, json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    result = json.loads((module / SOURCE_INDEX_NAME).read_text(encoding="utf-8"))
    expected = copy.deepcopy(original)
    old_profile = next(row for row in expected if row.get("name") == "profile-os4050-forward-port-300")["profiles"][PROFILE]
    for item in updated:
        row = next(row for row in old_profile["runtimeFiles"] if row.get("path") == item["path"])
        row["bytes"], row["sha256"] = item["bytes"], item["sha256"]
    if result[:-1] != expected or result[-1] != appended:
        raise RuntimeError("source-scripts.json changed beyond the three P4050 hashes and appended 304 provenance")
    if (before_index.get("sourceProfile") != old_profile.get("sourceProfile") or
            before_index.get("targetABI") != old_profile.get("targetABI") or
            before_index.get("receipt") != old_profile.get("receipt")):
        raise RuntimeError("Historical P4050 source/ABI/receipt lineage changed")
    return {"updatedRuntimeFiles": updated, "appended304Entry": appended}


def verify_trial_tar_against_base(manifest: dict, overlay_files: dict[str, Path]) -> dict:
    return validate_trial_tar(
        manifest,
        BASE / f"profiles/{PROFILE}/payload-extra.tar",
        overlay_files[f"profiles/{PROFILE}/payload-extra.tar"],
    )


def verify_controls(module: Path) -> None:
    scripts = sorted(p for p in module.glob("*.sh") if p.is_file())
    with zipfile.ZipFile(module / "controls.zip") as controls:
        expected = [p.name for p in scripts]
        if controls.namelist() != expected:
            raise RuntimeError("controls.zip inventory differs from root shell scripts")
        for path in scripts:
            if controls.read(path.name) != path.read_bytes():
                raise RuntimeError(f"controls.zip content mismatch: {path.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy-dir", type=Path, required=True,
                        help="Reviewed policy trial directory containing manifest.json and overlay/")
    parser.add_argument("--apply", action="store_true",
                        help="write candidate304a/module and its assembly receipt")
    args = parser.parse_args()
    manifest, manifest_path, overlay_root, overlay_files = policy_inputs(args.policy_dir)
    if not args.apply:
        print(json.dumps({
            "applyRequired": True,
            "baseModule": str(BASE),
            "candidateModule": str(MODULE),
            "policyDir": str(args.policy_dir.resolve()),
            "manifest": str(manifest_path),
            "manifestSHA256": sha(manifest_path),
            "overlayFiles": {name: sha(path) for name, path in sorted(overlay_files.items())},
            "zipBuilt": False,
        }, ensure_ascii=False, indent=2))
        return

    for path in (CANDIDATE, MODULE, ASSEMBLY_RECEIPT):
        if path.exists():
            raise RuntimeError(f"Refusing to overwrite existing 304a output: {path}")
    build, host, base_package, apk_check = verify_apk_inputs()
    base_build = load_json(BASE_BUILD)
    before = verify_base_module(base_package, base_build)
    base_before_digest = tree_hash(BASE)
    source_index_before = json.loads((BASE / SOURCE_INDEX_NAME).read_text(encoding="utf-8"))
    tar_delta = verify_trial_tar_against_base(manifest, overlay_files)

    candidate_before_inputs = {
        "base303ModuleTreeSHA256": base_before_digest,
        "base303PackageReceiptSHA256": sha(BASE_PACKAGE),
        "base303BuildReceiptSHA256": sha(BASE_BUILD),
        "base303HostValidationSHA256": sha(BASE_HOST),
        "build304APK_SHA256": sha(APK),
        "build304ReceiptSHA256": sha(BUILD_RECEIPT),
        "host304ReceiptSHA256": sha(HOST_VALIDATION),
        "sourceFreeze304SHA256": sha(SOURCE_FREEZE_304),
        "policyManifestSHA256": sha(manifest_path),
    }

    CANDIDATE.mkdir(parents=True)
    shutil.copytree(BASE, MODULE, copy_function=os.link)
    (MODULE / OLD_APK_NAME).unlink()
    atomic_copy(APK, MODULE / NEW_APK_NAME)
    for relative, source in overlay_files.items():
        atomic_copy(source, MODULE.joinpath(*safe_rel(relative).parts))

    replace(MODULE / "customize.sh", "0.303", "0.304", 3)
    replace(MODULE / "customize.sh", "build303.apk", "build304.apk", 2)
    replace(
        MODULE / "customize.sh",
        "17PM拍照测试版：保留调用修正，补齐相机闪退记录；未实机验收",
        "Pandora色彩补偿实验候选；小米17/pudding动图返回问题未定位",
        1,
    )
    replace(MODULE / "service.sh", "ready:$target:0.303", "ready:$target:0.304", 1)
    props = finalizer.parse_props(MODULE / "module.prop")
    if (props.get("versionCode"), props.get("author"), props.get("name")) != ("303", "酷安kobbin", "Leica camera"):
        raise RuntimeError("Frozen module303 prop baseline mismatch")
    props.update(
        version="0.304", versionCode="304",
        description="303基线；Pandora OS4.0.5.0主摄/长焦补偿实验。17U无法连接，参考图拟合不等同全部场景一致。小米17/pudding动图返回卡住未定位、未修复；实际验证见本轮记录。",
    )
    atomic_text(MODULE / "module.prop", "\n".join(f"{key}={value}" for key, value in props.items()) + "\n")
    readme = """# Leica camera 0.304 色彩策略实验候选

作者：酷安kobbin。

本候选以冻结303为基线，仅对Pandora OS4.0.5.0的M9主摄和长焦加入AWB/AE补偿实验。该补偿不是独立的物理传感器校准。17U当前无法连接；参考图拟合不等同全部场景一致，实际验证见本轮记录。

小米17/pudding动图照片返回相册时卡住的问题仍未定位，本候选没有修复该问题的依据，也不宣称已修复。其他机型和profile按冻结303保留。

主机校验不等同实机或成片验收。色彩实验参数、适用profile与验证边界见policy-trial-a manifest及本轮记录。
"""
    atomic_text(MODULE / "README.md", readme)
    source_scripts_delta = update_source_scripts(
        MODULE, source_index_before, manifest, manifest_path, overlay_files, before,
    )
    finalizer.write_controls(MODULE, lite=False)
    finalizer.seal(MODULE)

    for path in MODULE.glob("*.sh"):
        finalizer.run(["sh", "-n", path])
    js_files = sorted(MODULE.rglob("*.js"))
    for path in js_files:
        finalizer.run(["node", "--check", path])
    for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
        verify_index(MODULE, index)
    verify_runtime_signature(MODULE)
    verify_controls(MODULE)
    p_check = finalizer.run([
        finalizer.JAVA, "-cp", APK.parent / "classes",
        "com.kobbin.leicaflavor.P", "--check", MODULE,
    ]).strip()

    module_after = hashes(MODULE)
    if module_after.get(NEW_APK_NAME) != build.get("apkSHA256"):
        raise RuntimeError("Candidate module APK differs from validated APK304")
    if module_after.get("diagnostics.sh") != before.get("diagnostics.sh"):
        raise RuntimeError("diagnostics.sh changed from frozen module303")
    removed = set(before) - set(module_after)
    added = set(module_after) - set(before)
    if removed != {OLD_APK_NAME} or added != {NEW_APK_NAME}:
        raise RuntimeError(f"Unexpected candidate module additions/removals: removed={sorted(removed)} added={sorted(added)}")
    changed = {name for name in before.keys() & module_after.keys() if before[name] != module_after[name]}
    allowed_changed = {
        "README.md", "controls.zip", "customize.sh", "install.sha256", "module.prop",
        "runtime.sha256", "service.sh", ".guard-proof", SOURCE_INDEX_NAME,
    } | OVERLAY_PATHS
    if changed != allowed_changed:
        raise RuntimeError(f"Unexpected module delta: {sorted(changed ^ allowed_changed)}")
    if hashes(BASE) != before:
        raise RuntimeError("Frozen candidate303 changed during 304a assembly")
    profile_changes = {name for name in changed if name.startswith("profiles/")}
    if profile_changes != OVERLAY_PATHS:
        raise RuntimeError(f"Profile changes are not limited to the three Pandora4050 overlay files: {sorted(profile_changes)}")
    if any(name.startswith("profiles/") and name not in OVERLAY_PATHS and before.get(name) != module_after.get(name)
           for name in before.keys() | module_after.keys()):
        raise RuntimeError("A non-Pandora4050 profile file changed")
    for name in (before.keys() & module_after.keys()) - changed:
        if (BASE / name).stat().st_ino != (MODULE / name).stat().st_ino:
            raise RuntimeError(f"Unchanged module file was not hardlinked: {name}")
    for name in changed:
        if (BASE / name).exists() and os.stat(BASE / name).st_ino == os.stat(MODULE / name).st_ino:
            raise RuntimeError(f"Changed module file still aliases frozen303: {name}")

    candidate_props = finalizer.parse_props(MODULE / "module.prop")
    if (candidate_props.get("version"), candidate_props.get("versionCode"),
            candidate_props.get("name"), candidate_props.get("author")) != (
            "0.304", "304", "Leica camera", "酷安kobbin"):
        raise RuntimeError("Candidate module version/name/author mismatch")
    profile_json = load_json(MODULE / f"profiles/{PROFILE}/profile.json")
    if (profile_json.get("deviceTested") is not False or profile_json.get("runtimeVerified") is not False or
            profile_json.get("imageVerified") is not False or profile_json.get("experimental") is not True):
        raise RuntimeError("P4050 policy experiment lost its unverified status")

    input_after = {
        "base303ModuleTreeSHA256": tree_hash(BASE),
        "base303PackageReceiptSHA256": sha(BASE_PACKAGE),
        "base303BuildReceiptSHA256": sha(BASE_BUILD),
        "base303HostValidationSHA256": sha(BASE_HOST),
        "build304APK_SHA256": sha(APK),
        "build304ReceiptSHA256": sha(BUILD_RECEIPT),
        "host304ReceiptSHA256": sha(HOST_VALIDATION),
        "sourceFreeze304SHA256": sha(SOURCE_FREEZE_304),
        "policyManifestSHA256": sha(manifest_path),
    }
    if input_after != candidate_before_inputs:
        raise RuntimeError("A frozen 303/304 build input or policy manifest changed during assembly")

    delta_rows = []
    for name in sorted(set(before) | set(module_after)):
        old_hash, new_hash = before.get(name), module_after.get(name)
        if old_hash != new_hash:
            delta_rows.append({
                "path": name, "change": "added" if old_hash is None else "removed" if new_hash is None else "changed",
                "beforeSHA256": old_hash, "afterSHA256": new_hash,
                "beforeBytes": (BASE / name).stat().st_size if old_hash is not None else None,
                "afterBytes": (MODULE / name).stat().st_size if new_hash is not None else None,
            })
    receipt = {
        "status": "PASS_HOST_ONLY",
        "versionCode": 304, "versionName": "0.304",
        "candidateModule": str(MODULE),
        "base303Module": str(BASE), "base303ModuleTreeSHA256": base_before_digest,
        "base303PackageReceipt": str(BASE_PACKAGE), "base303PackageReceiptSHA256": sha(BASE_PACKAGE),
        "policyManifest": str(manifest_path), "policyManifestSHA256": sha(manifest_path),
        "overlayFiles": [
            {"path": path, "sha256": sha(source), "bytes": source.stat().st_size}
            for path, source in sorted(overlay_files.items())
        ],
        "payloadTarDelta": tar_delta,
        "sourceScriptsDelta": source_scripts_delta,
        "changedModuleFiles": delta_rows,
        "diagnosticsByteIdenticalTo303": True,
        "allOtherProfilesSHA256Identical": True,
        "hardlinkedUnchangedFiles": True,
        "atomicOverlayAndVersionReplacements": True,
        "apkVerification": apk_check,
        "hostValidationSHA256": sha(HOST_VALIDATION),
        "runtimeIndexSHA256": sha(MODULE / "runtime.sha256"),
        "installIndexSHA256": sha(MODULE / "install.sha256"),
        "payloadIndexSHA256": sha(MODULE / "payload.sha256"),
        "runtimeIndexEntries": len(verify_index(MODULE, "runtime.sha256")),
        "installIndexEntries": len(verify_index(MODULE, "install.sha256")),
        "payloadIndexEntries": len(verify_index(MODULE, "payload.sha256")),
        "runtimeSignatureVerified": True,
        "controlsZipVerified": True,
        "shellSyntaxFiles": len(list(MODULE.glob("*.sh"))),
        "javascriptSyntaxFiles": len(js_files),
        "pCheck": p_check,
        "pCheckSucceeded": True,
        "phoneAccessed": False,
        "deviceVerified": False,
        "zipBuilt": False,
        "galleryReturnBugFixed": False,
        "galleryReturnBugStatus": "Pudding motion-photo return hang remains unlocated; no fix claim",
    }
    finalizer.atomic_write(ASSEMBLY_RECEIPT, (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode())
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
