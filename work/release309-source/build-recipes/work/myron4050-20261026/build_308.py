#!/usr/bin/env python3
"""Build the host-only 0.308 APK from the pinned full307 source."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/myron4050-20261026"
HISTORY = ROOT / "work/history306-20261025"
BUILD_300_SCRIPT = ROOT / "work/legacy300-20261024/build_300.py"
BUILD_307_SCRIPT = HISTORY / "build_307.py"
SOURCE_307 = HISTORY / "app-src307"
SOURCE_308 = TASK / "app-src308"
SOURCE_MANIFEST = HISTORY / "app-src307.SHA256SUMS"
SOURCE_MANIFEST_SHA256 = "9c6880c2a2d362e401aa50b13da05f6d8ff434328a33327e32a1c3e2092b82cc"
OUTPUT = TASK / "build-output-308"
APK_307 = HISTORY / "build-output-307/307/leica-camera-0.307-build307.apk"
CLASSES_307 = HISTORY / "build-output-307/307/classes"
DEX_307 = HISTORY / "build-output-307/307/dex/classes.dex"
APK_308 = OUTPUT / "308/leica-camera-0.308-build308.apk"
CLASSES_308 = OUTPUT / "308/classes"
DEX_308 = OUTPUT / "308/dex/classes.dex"
SOURCE_FREEZE = TASK / "source-freeze-308.json"
BUILD_RECEIPT = TASK / "build-receipt-308.json"
HOST_VALIDATION = TASK / "host-validation-308.json"
BUILD_LOG = TASK / "build-stdout-308.log"
EXPECTED_SCOPE = ["com.android.camera", "com.miui.mediaeditor"]
VERSION_OLD = b"build=307;"
VERSION_NEW = b"build=308;"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_hash(rows: list[dict]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_json(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Missing or unsafe receipt: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def verify_baseline(build307) -> dict:
    old_source = build307.SOURCE_307
    try:
        build307.SOURCE_307 = SOURCE_307
        manifest = build307.verify_source_307_manifest()
    finally:
        build307.SOURCE_307 = old_source
    if manifest.get("sha256") != SOURCE_MANIFEST_SHA256:
        raise RuntimeError("The pinned 307 source manifest is unexpected")

    receipt = load_json(HISTORY / "build-receipt-307.json")
    report = load_json(APK_307.parent / "report.json")
    baseline_source_hash = tree_hash(build307.file_rows(SOURCE_307))
    if (Path(str(receipt.get("apk", ""))).resolve() != APK_307.resolve() or
            receipt.get("apkSHA256") != sha(APK_307) or
            receipt.get("sourceFreezeManifestSHA256") != SOURCE_MANIFEST_SHA256 or
            receipt.get("sourceTreeSHA256") != baseline_source_hash or
            receipt.get("versionCode") != 307 or receipt.get("versionName") != "0.307" or
            report.get("versionCode") != 307 or report.get("versionName") != "0.307" or
            report.get("sha256") != sha(APK_307) or report.get("label") != "Leica camera" or
            report.get("launcherLabel") != "Leica camera" or report.get("scope") != EXPECTED_SCOPE):
        raise RuntimeError("Frozen 307 APK receipt/report does not bind the expected baseline")
    return {"manifest": manifest, "buildReceiptSHA256": sha(HISTORY / "build-receipt-307.json"),
            "apkSHA256": sha(APK_307), "sourceTreeSHA256": baseline_source_hash}


def make_source_copy(build307) -> tuple[list[dict], str, dict]:
    baseline_rows = build307.file_rows(SOURCE_307)
    build307.SOURCE_307 = SOURCE_307
    baseline_manifest = build307.verify_source_307_manifest()
    if baseline_manifest.get("sha256") != SOURCE_MANIFEST_SHA256:
        raise RuntimeError("Pinned source manifest SHA changed")
    if SOURCE_308.exists():
        raise RuntimeError(f"Refusing to overwrite source copy: {SOURCE_308}")
    shutil.copytree(SOURCE_307, SOURCE_308, copy_function=shutil.copy2)
    rows = build307.file_rows(SOURCE_308)
    if rows != baseline_rows:
        raise RuntimeError("app-src308 is not an exact byte copy of frozen app-src307")

    original_source = build307.SOURCE_307
    try:
        build307.SOURCE_307 = SOURCE_308
        copy_manifest = build307.verify_source_307_manifest()
    finally:
        build307.SOURCE_307 = original_source
    if copy_manifest.get("sha256") != SOURCE_MANIFEST_SHA256:
        raise RuntimeError("app-src308 does not match the pinned 307 manifest")
    for row in rows:
        original = SOURCE_307 / row["path"]
        copied = SOURCE_308 / row["path"]
        if original.stat().st_dev == copied.stat().st_dev and original.stat().st_ino == copied.stat().st_ino:
            raise RuntimeError(f"app-src308 shares a file inode with app-src307: {row['path']}")
    return rows, tree_hash(rows), copy_manifest


def main() -> int:
    if any(path.exists() for path in (OUTPUT, SOURCE_FREEZE, BUILD_RECEIPT,
                                      HOST_VALIDATION, BUILD_LOG)):
        raise RuntimeError("Refusing to overwrite an existing 308 build or receipt")

    build307 = load_module("build_307_manifest_for_308", BUILD_307_SCRIPT)
    baseline = verify_baseline(build307)
    rows, source_digest, manifest = make_source_copy(build307)
    source_freeze = {
        "variant": "full", "versionCode": 308, "versionName": "0.308",
        "sourceDir": str(SOURCE_308), "sourceTreeSHA256": source_digest,
        "sourceRows": rows, "sourceCopiedFrom": str(SOURCE_307),
        "sourceFreezeManifest": str(SOURCE_MANIFEST),
        "sourceFreezeManifestSHA256": manifest["sha256"],
        "sourceCopyByteIdenticalTo307": True, "sourceCopyIndependentInodes": True,
        "sourceDeltaFrom307": [], "baseline307ApkSHA256": baseline["apkSHA256"],
        "createdAtUTC": datetime.now(timezone.utc).isoformat(),
        "sourceFreezeCreatedBeforeBuild": True, "phoneVerified": False, "zipBuilt": False,
    }
    SOURCE_FREEZE.write_text(json.dumps(source_freeze, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")

    builder300 = load_module("build_300_for_308", BUILD_300_SCRIPT)
    builder300.SOURCE_COPY = SOURCE_308
    builder300.VERSION_OLD, builder300.VERSION_NEW = VERSION_OLD, VERSION_NEW
    base = builder300.load_279_builder()
    if "EditorTaskHistory.java" in base.FULL_NAMES:
        raise RuntimeError("Pinned 279 builder unexpectedly already includes EditorTaskHistory.java")
    base.FULL_NAMES = tuple(base.FULL_NAMES) + ("EditorTaskHistory.java",)

    with BUILD_LOG.open("x", encoding="utf-8") as log, \
            contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        apk, report, generated = builder300.run_build(base, 308, OUTPUT)
        if apk.resolve() != APK_308.resolve():
            raise RuntimeError(f"Builder emitted an unexpected APK path: {apk}")
        apk_check = builder300.verify_apk(base, apk, report, 308)
        class_delta_raw = builder300.compare_classes(CLASSES_308, CLASSES_307)
        class_delta = {
            "classes307TreeSHA256": class_delta_raw["referenceClassTreeSHA256"],
            "classes308TreeSHA256": class_delta_raw["version300ClassTreeSHA256"],
            "onlyVersionMarkerClassChanged": class_delta_raw["onlyVersionMarkerClassChanged"],
        }
        dex_equal = builder300.normalized_dex(DEX_308.read_bytes()) == DEX_307.read_bytes()
        if not dex_equal:
            raise RuntimeError("Normalized 308 DEX differs from frozen 307 DEX")
        apk_delta = builder300.archive_differences(APK_308, APK_307)
        if not apk_delta.get("nonRuntimeAndSignatureMembersByteIdentical"):
            raise RuntimeError("308 APK resources differ from frozen 307")

        # The resource archive is required to match 307 byte-for-byte; explicitly bind the launcher assets.
        import zipfile
        with zipfile.ZipFile(APK_308) as current, zipfile.ZipFile(APK_307) as old:
            icon_names = [name for name in current.namelist()
                          if name.startswith("res/") and "ic_launcher" in name]
            if not icon_names or any(current.read(name) != old.read(name) for name in icon_names):
                raise RuntimeError("308 launcher icon resources differ from frozen 307")

        build307.VERSION_OLD, build307.VERSION_NEW = VERSION_OLD, VERSION_NEW
        history_check = build307.run_editor_history_self_check(base, CLASSES_308)

    if report.get("versionCode") != 308 or report.get("versionName") != "0.308":
        raise RuntimeError("Generated APK report version differs from 308")
    if report.get("label") != "Leica camera" or report.get("launcherLabel") != "Leica camera":
        raise RuntimeError("Generated APK application or launcher label changed")
    if report.get("scope") != EXPECTED_SCOPE or report.get("originalCameraApkModified") is not False:
        raise RuntimeError("Generated APK scope or original Camera contract changed")

    source_freeze_sha = sha(SOURCE_FREEZE)
    receipt = {
        "versionCode": 308, "versionName": "0.308", "variant": "full",
        "apk": str(APK_308), "apkSHA256": sha(APK_308), "apkBytes": APK_308.stat().st_size,
        "sourceDir": str(SOURCE_308), "sourceTreeSHA256": source_digest,
        "sourceFileCount": len(rows),
        "sourceFreeze": str(SOURCE_FREEZE), "sourceFreezeSHA256": source_freeze_sha,
        "sourceFreezeManifest": str(SOURCE_MANIFEST),
        "sourceFreezeManifestSHA256": manifest["sha256"],
        "baselineVersionCode": 307, "baselineVersionName": "0.307",
        "baselineApk": str(APK_307), "baselineApkSHA256": baseline["apkSHA256"],
        "baselineBuildReceiptSHA256": baseline["buildReceiptSHA256"],
        "preR8ClassDeltaVs307": class_delta,
        "normalizedDexMatches307AfterVersionMarker": dex_equal,
        "apkMemberDeltaVs307": apk_delta,
        "launcherIconsByteIdenticalTo307": True,
        "generatedBuilderSHA256": hashlib.sha256(generated.encode("utf-8")).hexdigest(),
        "buildStdoutLog": str(BUILD_LOG), "buildStdoutLogSHA256": sha(BUILD_LOG),
        "signerCertificateSHA256": apk_check["certificateSHA256"],
        "signingPublicKeySHA256": report["signingPublicKeySha256"],
        "applicationLabel": report["label"], "launcherLabel": report["launcherLabel"],
        "scope": report["scope"], "editorTaskHistoryMainSelfCheck": history_check,
        "phoneVerified": False, "zipBuilt": False,
    }
    BUILD_RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    host_validation = {
        "status": "PASS_HOST_ONLY", "buildReceiptSHA256": sha(BUILD_RECEIPT),
        "sourceReceiptSHA256": source_freeze_sha,
        "sourceDir": str(SOURCE_308), "sourceTreeSHA256": source_digest,
        "sourceFileCount": len(rows), "sourceFreezeManifest": str(SOURCE_MANIFEST),
        "sourceFreezeManifestSHA256": manifest["sha256"],
        "apk": str(APK_308), "apkSHA256": receipt["apkSHA256"],
        "apkBytes": APK_308.stat().st_size,
        "baselineApk": str(APK_307), "baselineApkSHA256": baseline["apkSHA256"],
        "preR8ClassDeltaVs307": class_delta,
        "apkMemberDeltaVs307": apk_delta,
        "versionCode": 308, "versionName": "0.308",
        "applicationLabel": report["label"], "launcherLabel": report["launcherLabel"],
        "scope": report["scope"], "signerCertificateSHA256": apk_check["certificateSHA256"],
        "apkVerification": apk_check, "preR8ClassDeltaPassed": True,
        "normalizedDexMatches307AfterVersionMarker": True,
        "apkMemberDeltaPassed": True, "launcherIconsByteIdenticalTo307": True,
        "editorTaskHistoryMainSelfCheck": history_check,
        "phoneAccessed": False, "deviceVerified": False,
        "phoneVerified": False, "zipBuilt": False,
    }
    HOST_VALIDATION.write_text(json.dumps(host_validation, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    print(json.dumps({"status": "PASS_HOST_ONLY", "apk": str(APK_308),
                      "apkSHA256": receipt["apkSHA256"],
                      "sourceFreeze": str(SOURCE_FREEZE),
                      "buildReceipt": str(BUILD_RECEIPT),
                      "hostValidation": str(HOST_VALIDATION),
                      "phoneVerified": False, "zipBuilt": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
