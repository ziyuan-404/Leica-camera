#!/usr/bin/env python3
"""Build and host-verify APK 0.307 from the isolated editor-history source copy."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/history306-20261025"
BASE_TASK = ROOT / "work/color304-20261025"
HELPER_TASK = ROOT / "work/diagnostics301-20261025"
FROZEN_INPUTS = TASK / "frozen-inputs-304d-306.json"
FROZEN_INPUTS_SHA256 = "b963309dd74fda85c14da22f92212354f276b917da71b59320cc0c1c3cb33ee5"
SOURCE_304 = BASE_TASK / "app-src304"
SOURCE_307 = TASK / "app-src307"
SOURCE_306 = TASK / "app-src306"
SOURCE_307_MANIFEST = TASK / "app-src307.SHA256SUMS"
SOURCE_307_MANIFEST_SHA256 = "9c6880c2a2d362e401aa50b13da05f6d8ff434328a33327e32a1c3e2092b82cc"
SOURCE_FREEZE_304 = BASE_TASK / "source-freeze-304.json"
SOURCE_FREEZE_306 = TASK / "source-freeze-306.json"
BUILD_RECEIPT_306 = TASK / "build-receipt-306.json"
HOST_VALIDATION_306 = TASK / "host-validation-306.json"
APK_304 = BASE_TASK / "build-output-304/304/leica-camera-0.304-build304.apk"
REPORT_304 = APK_304.parent / "report.json"
STATE_304 = APK_304.parent / "build-state.json"
BUILD_RECEIPT_304 = BASE_TASK / "build-receipt-304.json"
HOST_VALIDATION_304 = BASE_TASK / "host-validation-304.json"
ASSEMBLY_RECEIPT_304D = BASE_TASK / "assembly-receipt-304d.json"
MODULE_304D = BASE_TASK / "candidate304d/module"
BUILD_300_SCRIPT = ROOT / "work/legacy300-20261024/build_300.py"
HELPER_301_SCRIPT = HELPER_TASK / "build_301.py"
OUTPUT = TASK / "build-output-307"
APK_307 = OUTPUT / "307/leica-camera-0.307-build307.apk"
SOURCE_FREEZE_307 = TASK / "source-freeze-307.json"
BUILD_RECEIPT_307 = TASK / "build-receipt-307.json"
HOST_VALIDATION_307 = TASK / "host-validation-307.json"
VERSION_OLD = b"build=304;"
VERSION_NEW = b"build=307;"
SOURCE_DELTA = {"GalleryMomentEntry.java", "EditorTaskHistory.java"}
EXPECTED_CHANGED_CLASSES = {
    "com/kobbin/leicaflavor/GalleryMomentEntry.class",
    "com/kobbin/leicaflavor/GalleryMomentEntry$1.class",
    "com/kobbin/leicaflavor/GalleryMomentEntry$2.class",
    "com/kobbin/leicaflavor/LeicaFlavor.class",
}
ALLOWED_APK_MEMBERS = {
    "AndroidManifest.xml", "classes.dex", "META-INF/ANDROIDD.RSA",
    "META-INF/ANDROIDD.SF", "META-INF/MANIFEST.MF",
}
EXPECTED_SCOPE = ["com.android.camera", "com.miui.mediaeditor"]
ANDROID_JAR = Path("/Users/kobbin/.local/android-sdk/platforms/android-34/android.jar")
XPOSED_API = ROOT / "work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar"
MODERN_API = ROOT / "work/release231-20261018/api102/api-102.0.0-classes.jar"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Missing or unsafe JSON input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def import_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def file_rows(root: Path) -> list[dict]:
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError(f"Missing or unsafe source tree: {root}")
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(f"Symlink is not allowed: {path}")
        if path.is_file():
            rows.append({"path": path.relative_to(root).as_posix(),
                         "size": path.stat().st_size, "sha256": sha(path)})
    return rows


def tree_hash(rows: list[dict]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return sha_bytes(payload)


def verify_source_307_manifest() -> dict:
    if sha(SOURCE_307_MANIFEST) != SOURCE_307_MANIFEST_SHA256:
        raise RuntimeError("Pinned app-src307 source freeze manifest changed")
    expected = {}
    for line in SOURCE_307_MANIFEST.read_text(encoding="utf-8").splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2 or len(fields[0]) != 64:
            raise RuntimeError(f"Malformed app-src307 SHA256SUMS row: {line!r}")
        digest, relative = fields[0].lower(), fields[1].strip()
        relative = relative.removeprefix("./")
        if (any(char not in "0123456789abcdef" for char in digest) or
                not relative or relative.startswith("/") or ".." in Path(relative).parts or
                relative in expected):
            raise RuntimeError(f"Unsafe app-src307 SHA256SUMS row: {line!r}")
        expected[relative] = digest
    actual = {row["path"]: row["sha256"] for row in file_rows(SOURCE_307)}
    if actual != expected:
        raise RuntimeError("app-src307 files differ from the pinned source freeze manifest")
    return {"path": str(SOURCE_307_MANIFEST), "sha256": SOURCE_307_MANIFEST_SHA256,
            "fileCount": len(expected)}


def verify_frozen_304(helper, builder) -> tuple[dict, list[dict], dict]:
    if sha(FROZEN_INPUTS) != FROZEN_INPUTS_SHA256:
        raise RuntimeError("Pinned 304D hash snapshot changed")
    frozen = load_json(FROZEN_INPUTS)
    if frozen.get("schema") != "history306-frozen-304d-inputs/v1":
        raise RuntimeError("Unexpected frozen-input schema")
    source_rows = helper.file_rows(SOURCE_304)
    module_rows = helper.file_rows(MODULE_304D)
    if source_rows != frozen["source304"].get("rows") or tree_hash(source_rows) != frozen["source304"].get("treeSHA256"):
        raise RuntimeError("Frozen app-src304 differs from the 306 baseline snapshot")
    if module_rows != frozen["candidate304d"].get("rows") or tree_hash(module_rows) != frozen["candidate304d"].get("treeSHA256"):
        raise RuntimeError("Frozen candidate304d differs from the 306 baseline snapshot")
    for item in frozen.get("artifacts", {}).values():
        path = Path(item["path"])
        if path.is_symlink() or not path.is_file() or sha(path) != item.get("sha256"):
            raise RuntimeError(f"Frozen 304 receipt/input changed: {path}")

    source_freeze = load_json(SOURCE_FREEZE_304)
    build_receipt = load_json(BUILD_RECEIPT_304)
    host = load_json(HOST_VALIDATION_304)
    assembly = load_json(ASSEMBLY_RECEIPT_304D)
    if ((source_freeze.get("versionCode"), source_freeze.get("versionName"),
         source_freeze.get("sourceTreeSHA256")) != (304, "0.304", tree_hash(source_rows)) or
            source_freeze.get("sourceRows") != source_rows):
        raise RuntimeError("304 source freeze does not match app-src304")
    if (Path(str(build_receipt.get("apk", ""))).resolve() != APK_304.resolve() or
            build_receipt.get("apkSHA256") != sha(APK_304) or
            Path(str(build_receipt.get("sourceDir", ""))).resolve() != SOURCE_304.resolve() or
            build_receipt.get("sourceTreeSHA256") != tree_hash(source_rows)):
        raise RuntimeError("304 build receipt does not bind the frozen source and APK")
    for report in (load_json(REPORT_304), load_json(STATE_304)):
        if ((report.get("versionCode"), report.get("versionName")) != (304, "0.304") or
                Path(str(report.get("apk", ""))).resolve() != APK_304.resolve() or
                report.get("sha256") != sha(APK_304) or
                report.get("label") != "Leica camera" or
                report.get("launcherLabel") != "Leica camera" or
                report.get("scope") != EXPECTED_SCOPE):
            raise RuntimeError("Frozen 304 APK report/state identity mismatch")
    if (host.get("status") != "PASS" or
            host.get("buildReceiptSHA256") != sha(BUILD_RECEIPT_304) or
            host.get("sourceReceiptSHA256") != sha(SOURCE_FREEZE_304)):
        raise RuntimeError("Frozen 304 host validation does not bind its receipts")
    if (assembly.get("status") != "PASS_HOST_ONLY" or
            (assembly.get("versionCode"), assembly.get("versionName")) != (304, "0.304") or
            Path(str(assembly.get("candidateModule", ""))).resolve() != MODULE_304D.resolve() or
            assembly.get("candidateModuleTreeSHA256") != tree_hash(module_rows) or
            sha(MODULE_304D / "Leica-camera-0.304-build304.apk") != sha(APK_304)):
        raise RuntimeError("Frozen 304D assembly receipt/module mismatch")

    source_copy = builder.SOURCE_COPY
    try:
        builder.SOURCE_COPY = SOURCE_304
        base_304 = builder.load_279_builder()
        apk_check = builder.verify_apk(base_304, APK_304, load_json(REPORT_304), 304)
    finally:
        builder.SOURCE_COPY = source_copy
    if (build_receipt.get("signerCertificateSHA256") != apk_check.get("certificateSHA256") or
            build_receipt.get("signingPublicKeySHA256") != load_json(REPORT_304).get("signingPublicKeySha256")):
        raise RuntimeError("Frozen 304 APK signing receipt mismatch")
    return frozen, source_rows, {"build": build_receipt, "host": host,
                                 "assembly": assembly, "report": load_json(REPORT_304),
                                 "apkCheck": apk_check}


def verify_source_delta(source_rows_304: list[dict]) -> dict:
    rows_307 = file_rows(SOURCE_307)
    before = {row["path"]: row for row in source_rows_304}
    after = {row["path"]: row for row in rows_307}
    added, removed = after.keys() - before.keys(), before.keys() - after.keys()
    changed = {path for path in before.keys() & after.keys()
               if before[path]["sha256"] != after[path]["sha256"]}
    if added != {"EditorTaskHistory.java"} or removed or changed != {"GalleryMomentEntry.java"}:
        raise RuntimeError(f"app-src307 source delta is outside its two-file allowlist: added={sorted(added)} removed={sorted(removed)} changed={sorted(changed)}")
    for path in before:
        original, copy = SOURCE_304 / path, SOURCE_307 / path
        if original.stat().st_dev == copy.stat().st_dev and original.stat().st_ino == copy.stat().st_ino:
            raise RuntimeError(f"app-src307 shares a frozen 304 inode: {path}")
    gallery = (SOURCE_307 / "GalleryMomentEntry.java").read_text(encoding="utf-8")
    history = (SOURCE_307 / "EditorTaskHistory.java").read_text(encoding="utf-8")
    if gallery.count("EditorTaskHistory") != 1 or "static void install(ClassLoader loader)" not in gallery:
        raise RuntimeError("GalleryMomentEntry must make one EditorTaskHistory call from install(ClassLoader)")
    if ("package com.kobbin.leicaflavor;" not in history or
            "class EditorTaskHistory" not in history):
        raise RuntimeError("EditorTaskHistory.java package/class identity mismatch")
    delta = {"added": sorted(added), "changed": sorted(changed), "removed": sorted(removed),
             "sourceTreeSHA256": tree_hash(rows_307), "sourceRows": rows_307}
    return delta


def compare_classes(classes_307: Path, classes_304: Path) -> dict:
    rows_307, rows_304 = file_rows(classes_307), file_rows(classes_304)
    new = {row["path"]: classes_307 / row["path"] for row in rows_307}
    old = {row["path"]: classes_304 / row["path"] for row in rows_304}
    added, removed = new.keys() - old.keys(), old.keys() - new.keys()
    changed = {path for path in new.keys() & old.keys()
               if sha(new[path]) != sha(old[path])}
    history_classes = {path for path in added
                       if path.startswith("com/kobbin/leicaflavor/EditorTaskHistory") and path.endswith(".class")}
    if (removed or changed != EXPECTED_CHANGED_CLASSES or
            "com/kobbin/leicaflavor/EditorTaskHistory.class" not in history_classes or
            added != history_classes):
        raise RuntimeError(f"Pre-R8 class delta is outside editor-history scope: added={sorted(added)} removed={sorted(removed)} changed={sorted(changed)}")
    flavor = new["com/kobbin/leicaflavor/LeicaFlavor.class"].read_bytes()
    old_flavor = old["com/kobbin/leicaflavor/LeicaFlavor.class"].read_bytes()
    if flavor.count(VERSION_NEW) != 2 or flavor.replace(VERSION_NEW, VERSION_OLD) != old_flavor:
        raise RuntimeError("LeicaFlavor.class differs beyond the two 304→307 version markers")
    return {"addedClasses": sorted(added), "changedClasses": sorted(changed),
            "removedClasses": sorted(removed), "versionMarkerCount": 2,
            "onlyExpectedClassesChanged": True,
            "classes304TreeSHA256": tree_hash(rows_304),
            "classes307TreeSHA256": tree_hash(rows_307)}


def compare_apk(apk: Path, baseline_apk: Path) -> dict:
    import collections
    with zipfile.ZipFile(apk) as current, zipfile.ZipFile(baseline_apk) as baseline:
        if current.testzip() is not None or baseline.testzip() is not None:
            raise RuntimeError("APK ZIP integrity check failed")
        names, old_names = current.namelist(), baseline.namelist()
        if collections.Counter(names) != collections.Counter(old_names):
            raise RuntimeError("APK member inventory differs from frozen 304")
        changed = sorted(name for name in set(names) if current.read(name) != baseline.read(name))
        if not {"AndroidManifest.xml", "classes.dex"}.issubset(changed):
            raise RuntimeError("APK manifest/DEX did not both change for version 307")
        if set(changed) - ALLOWED_APK_MEMBERS:
            raise RuntimeError(f"Unexpected APK member changes: {sorted(set(changed) - ALLOWED_APK_MEMBERS)}")
        if not any(name.startswith("META-INF/") for name in changed):
            raise RuntimeError("APK signature members were not regenerated")
        icon_names = [name for name in names if name.startswith("res/") and "ic_launcher" in name]
        icon_hashes = {name: sha_bytes(current.read(name)) for name in icon_names}
        old_icon_hashes = {name: sha_bytes(baseline.read(name)) for name in icon_names}
        if not icon_names or icon_hashes != old_icon_hashes:
            raise RuntimeError("307 launcher icon resources differ from frozen 304")
        dex = current.read("classes.dex")
        if dex.count(VERSION_NEW) != 2:
            raise RuntimeError("classes.dex must contain exactly two build=307 markers")
        return {"sameMemberInventory": True, "changedMembers": changed,
                "iconResourceSHA256": icon_hashes, "launcherIconsByteIdentical": True,
                "versionMarkerCount": 2, "noUnexpectedAPKMembersChanged": True}


def run_editor_history_self_check(base, classes: Path) -> dict:
    for path in (ANDROID_JAR, XPOSED_API, MODERN_API):
        if not path.is_file():
            raise RuntimeError(f"Missing JVM host-check dependency: {path}")
    classpath = os.pathsep.join((str(classes), str(ANDROID_JAR), str(XPOSED_API), str(MODERN_API)))
    env = dict(os.environ, JAVA_HOME=str(base.JDK),
               PATH=str(base.JDK / "bin") + os.pathsep + os.environ.get("PATH", ""))
    result = subprocess.run(
        [str(base.JDK / "bin/java"), "-cp", classpath,
         "com.kobbin.leicaflavor.EditorTaskHistory"],
        check=False, capture_output=True, text=True, env=env,
    )
    output = result.stdout.strip()
    if result.returncode != 0 or not output.startswith("PASS:") or "editor task history" not in output.lower():
        raise RuntimeError(f"EditorTaskHistory.main host check failed: {result.stdout}{result.stderr}")
    return {"status": "PASS", "stdout": output,
            "returnCode": result.returncode,
            "checks": ["EditorTaskHistory.main source self-check"]}


def verify_source_307_vs_306() -> dict:
    base_rows = file_rows(SOURCE_306)
    current_rows = file_rows(SOURCE_307)
    freeze = load_json(SOURCE_FREEZE_306)
    build_receipt = load_json(BUILD_RECEIPT_306)
    host = load_json(HOST_VALIDATION_306)
    base_tree = tree_hash(base_rows)
    if ((freeze.get("versionCode"), freeze.get("versionName"), freeze.get("sourceTreeSHA256")) !=
            (306, "0.306", base_tree) or freeze.get("sourceRows") != base_rows or
            Path(str(build_receipt.get("sourceDir", ""))).resolve() != SOURCE_306.resolve() or
            build_receipt.get("sourceTreeSHA256") != base_tree or
            Path(str(build_receipt.get("sourceFreeze", ""))).resolve() != SOURCE_FREEZE_306.resolve() or
            build_receipt.get("sourceFreezeSHA256") != sha(SOURCE_FREEZE_306) or
            Path(str(build_receipt.get("apk", ""))).resolve() !=
            (TASK / "build-output-306/306/leica-camera-0.306-build306.apk").resolve() or
            build_receipt.get("apkSHA256") != sha(
                TASK / "build-output-306/306/leica-camera-0.306-build306.apk") or
            host.get("status") != "PASS_HOST_ONLY" or
            host.get("buildReceiptSHA256") != sha(BUILD_RECEIPT_306) or
            host.get("sourceReceiptSHA256") != sha(SOURCE_FREEZE_306)):
        raise RuntimeError("Frozen 306 source/build receipts do not bind app-src306")
    before = {row["path"]: row for row in base_rows}
    after = {row["path"]: row for row in current_rows}
    added, removed = after.keys() - before.keys(), before.keys() - after.keys()
    changed = {path for path in before.keys() & after.keys()
               if before[path]["sha256"] != after[path]["sha256"]}
    if added or removed or changed != {"EditorTaskHistory.java"}:
        raise RuntimeError(f"app-src307 must change only EditorTaskHistory.java from frozen 306: added={sorted(added)} removed={sorted(removed)} changed={sorted(changed)}")
    for name in before:
        old, new = SOURCE_306 / name, SOURCE_307 / name
        if old.stat().st_dev == new.stat().st_dev and old.stat().st_ino == new.stat().st_ino:
            raise RuntimeError(f"app-src307 shares an inode with frozen app-src306: {name}")
    source = (SOURCE_307 / "EditorTaskHistory.java").read_text(encoding="utf-8")
    if "ThreadLocal" not in source or "rt.a" not in source:
        raise RuntimeError("app-src307 is missing the registrar-frame ThreadLocal predicate gate")
    return {"changedFilesVs306": sorted(changed), "source306TreeSHA256": base_tree,
            "source306BuildReceiptSHA256": sha(BUILD_RECEIPT_306),
            "source307TreeSHA256": tree_hash(current_rows)}


def preflight() -> dict:
    helper = import_module("build301_helpers_for307", HELPER_301_SCRIPT)
    helper.VERSION_OLD, helper.VERSION_NEW = VERSION_OLD, VERSION_NEW
    builder = helper.import_build300()
    builder.SOURCE_COPY = SOURCE_307
    frozen, source_rows, receipts = verify_frozen_304(helper, builder)
    source_manifest = verify_source_307_manifest()
    delta = verify_source_delta(source_rows)
    source307_delta = verify_source_307_vs_306()
    builder.SOURCE_COPY = SOURCE_307
    base = builder.load_279_builder()
    if "EditorTaskHistory.java" in base.FULL_NAMES:
        raise RuntimeError("EditorTaskHistory.java is already in the pinned builder roster")
    base.FULL_NAMES = tuple(base.FULL_NAMES) + ("EditorTaskHistory.java",)
    generated = builder.generated_builder(base, 307, OUTPUT)
    compile(generated, str(BUILD_300_SCRIPT), "exec")
    if (f"SRC=Path({str(SOURCE_307)!r})" not in generated or
            f"OUT=Path({str(OUTPUT)!r})" not in generated or
            "EditorTaskHistory.java" not in generated or "version=307" not in generated):
        raise RuntimeError("Generated builder is not isolated to app-src307/build307")
    if any(path.exists() for path in (OUTPUT, SOURCE_FREEZE_307, BUILD_RECEIPT_307, HOST_VALIDATION_307)):
        raise RuntimeError("307 build output/receipt already exists")
    return {"status": "PREFLIGHT_PASS", "frozen304dSHA256": FROZEN_INPUTS_SHA256,
            "sourceDelta": {"added": delta["added"], "changed": delta["changed"]},
            "sourceTreeSHA256": delta["sourceTreeSHA256"],
            "sourceFreezeManifest": source_manifest,
            "sourceDeltaVs306": source307_delta,
            "304DModuleTreeSHA256": frozen["candidate304d"]["treeSHA256"],
            "304APKSHA256": receipts["build"]["apkSHA256"],
            "generatedBuilderSHA256": sha_bytes(generated.encode("utf-8")),
            "phoneAccessed": False, "buildExecuted": False, "zipBuilt": False}


def build() -> dict:
    result = preflight()
    helper = import_module("build301_helpers_for307_build", HELPER_301_SCRIPT)
    helper.VERSION_OLD, helper.VERSION_NEW = VERSION_OLD, VERSION_NEW
    builder = helper.import_build300()
    builder.SOURCE_COPY = SOURCE_307
    base = builder.load_279_builder()
    base.FULL_NAMES = tuple(base.FULL_NAMES) + ("EditorTaskHistory.java",)
    source_rows = file_rows(SOURCE_307)
    source_manifest = verify_source_307_manifest()
    source_delta = verify_source_delta(helper.file_rows(SOURCE_304))
    source307_delta = verify_source_307_vs_306()
    before304_module = file_rows(MODULE_304D)
    before306_source = file_rows(SOURCE_306)
    shared_before = {key: sha(Path(value["path"])) for key, value in load_json(FROZEN_INPUTS)["artifacts"].items()}
    if any(path.exists() for path in (OUTPUT, SOURCE_FREEZE_307, BUILD_RECEIPT_307, HOST_VALIDATION_307)):
        raise RuntimeError("Refusing to overwrite 307 build outputs")
    if not (ROOT / "work/18pro-to-17pro-ksu/runtime/lsposed/xposed-api-82.jar").is_file():
        raise RuntimeError("Existing Xposed compile jar missing")
    source_freeze = {
        "variant": "full", "versionCode": 307, "versionName": "0.307",
        "sourceDir": str(SOURCE_307), "sourceTreeSHA256": tree_hash(source_rows),
        "sourceRows": source_rows, "byteCopiedFrom": str(SOURCE_306),
        "sourceFreezeManifest": source_manifest["path"],
        "sourceFreezeManifestSHA256": source_manifest["sha256"],
        "source304Baseline": str(SOURCE_304),
        "source304TreeSHA256": tree_hash(helper.file_rows(SOURCE_304)),
        "source304FreezeSHA256": sha(SOURCE_FREEZE_304),
        "source306TreeSHA256": source307_delta["source306TreeSHA256"],
        "source306FreezeSHA256": sha(SOURCE_FREEZE_306),
        "source306BuildReceiptSHA256": source307_delta["source306BuildReceiptSHA256"],
        "sourceDeltaVs306": source307_delta["changedFilesVs306"],
        "sourceCopyIndependentInodes": True, "codeChanges": sorted(SOURCE_DELTA),
        "buildMarkerAppliedByExistingBuilder": "build=304; → build=307; in generated build input",
        "sourceFreezeCreatedBeforeBuild": True, "phoneVerified": False, "zipBuilt": False,
    }
    SOURCE_FREEZE_307.write_text(json.dumps(source_freeze, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    generated = builder.generated_builder(base, 307, OUTPUT)
    env_before, path_before = dict(os.environ), list(sys.path)
    try:
        apk, report, generated = builder.run_build(base, 307, OUTPUT)
    finally:
        os.environ.clear()
        os.environ.update(env_before)
        sys.path[:] = path_before
    if apk.resolve() != APK_307.resolve():
        raise RuntimeError(f"Builder emitted an unexpected APK path: {apk}")

    apk_check = builder.verify_apk(base, apk, report, 307)
    old_report = load_json(REPORT_304)
    if (report.get("signingPublicKeySha256") != old_report.get("signingPublicKeySha256") or
            report.get("label") != "Leica camera" or report.get("launcherLabel") != "Leica camera" or
            report.get("scope") != EXPECTED_SCOPE):
        raise RuntimeError("307 label, signing key, or Xposed scope differs from frozen 304")
    class_delta = compare_classes(OUTPUT / "307/classes", APK_304.parent / "classes")
    apk_delta = compare_apk(APK_307, APK_304)
    history_self_check = run_editor_history_self_check(base, OUTPUT / "307/classes")
    after_frozen = {key: sha(Path(value["path"])) for key, value in load_json(FROZEN_INPUTS)["artifacts"].items()}
    if shared_before != after_frozen or file_rows(MODULE_304D) != before304_module:
        raise RuntimeError("Frozen 304/304D input changed during the 307 build")
    if file_rows(SOURCE_307) != source_rows or file_rows(SOURCE_306) != before306_source:
        raise RuntimeError("app-src307 changed during the build")

    receipt = {
        "versionCode": 307, "versionName": "0.307", "variant": "full",
        "apk": str(APK_307), "apkSHA256": sha(APK_307), "apkBytes": APK_307.stat().st_size,
        "sourceDir": str(SOURCE_307), "sourceTreeSHA256": tree_hash(source_rows),
        "sourceFreezeManifest": source_manifest["path"],
        "sourceFreezeManifestSHA256": source_manifest["sha256"],
        "sourceFreeze": str(SOURCE_FREEZE_307), "sourceFreezeSHA256": sha(SOURCE_FREEZE_307),
        "frozen304dInputs": str(FROZEN_INPUTS), "frozen304dInputsSHA256": FROZEN_INPUTS_SHA256,
        "sourceDelta": {"added": source_delta["added"], "changed": source_delta["changed"]},
        "sourceDeltaVs306": source307_delta,
        "preR8ClassDeltaVs304": class_delta, "apkMemberDeltaVs304": apk_delta,
        "editorTaskHistoryMainSelfCheck": history_self_check,
        "signerCertificateSHA256": apk_check["certificateSHA256"],
        "signingPublicKeySHA256": report["signingPublicKeySha256"],
        "applicationLabel": report["label"], "launcherLabel": report["launcherLabel"],
        "scope": report["scope"], "phoneVerified": False, "zipBuilt": False,
    }
    BUILD_RECEIPT_307.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validation = {
        "status": "PASS_HOST_ONLY", "buildReceiptSHA256": sha(BUILD_RECEIPT_307),
        "sourceReceiptSHA256": sha(SOURCE_FREEZE_307), "apkVerification": apk_check,
        "preR8ClassDeltaPassed": True, "apkMemberDeltaPassed": True,
        "editorTaskHistoryMainSelfCheck": history_self_check,
        "labelAndLauncherVerified": True, "signerMatchesFrozen304": True,
        "scopeMatchesFrozen304": True, "frozen304dInputsUnchanged": True,
        "phoneAccessed": False, "deviceVerified": False, "zipBuilt": False,
    }
    HOST_VALIDATION_307.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result.update({"status": "BUILD_PASS_HOST_ONLY", "buildReceipt": str(BUILD_RECEIPT_307),
                   "apkSHA256": receipt["apkSHA256"], "classDelta": class_delta,
                   "apkDelta": apk_delta, "editorTaskHistoryMainSelfCheck": history_self_check,
                   "buildExecuted": True, "phoneAccessed": False, "zipBuilt": False})
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="execute the isolated APK build; default only runs preflight")
    args = parser.parse_args()
    print(json.dumps(build() if args.build else preflight(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
