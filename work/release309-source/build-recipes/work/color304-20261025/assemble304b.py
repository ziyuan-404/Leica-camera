#!/usr/bin/env python3
"""Assemble candidate304b from immutable candidate304a plus the reviewed main-only policy trial."""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = Path(__file__).resolve().parent
ASSEMBLE_304 = TASK / "assemble304.py"
SPEC = importlib.util.spec_from_file_location("assemble304_helpers_for_b", ASSEMBLE_304)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Cannot import established 304 assembler: {ASSEMBLE_304}")
helpers = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helpers)

BASE_303 = helpers.BASE
BASE_A = TASK / "candidate304a/module"
RECEIPT_A = TASK / "assembly-receipt-304a.json"
BASE_A_OVERLAY = {
    f"profiles/{helpers.PROFILE}/payload-extra.tar",
    f"profiles/{helpers.PROFILE}/scripts/native.js",
    f"profiles/{helpers.PROFILE}/profile.json",
}
PROFILE = helpers.PROFILE
PREF_PATH = f"profiles/{PROFILE}/payload-extra.tar"
NATIVE_PATH = f"profiles/{PROFILE}/scripts/native.js"
PROFILE_PATH = f"profiles/{PROFILE}/profile.json"
B_CHANGED_PATHS = {PREF_PATH, PROFILE_PATH}
MODULE_B = TASK / "candidate304b/module"
CANDIDATE_B = TASK / "candidate304b"
RECEIPT_B = TASK / "assembly-receipt-304b.json"
SOURCE_INDEX = "source-scripts.json"


def load_json(path: Path) -> dict:
    if not path.is_file():
        raise RuntimeError(f"Missing required input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def expected_overlay(policy_dir: Path) -> tuple[dict, Path, dict[str, Path]]:
    if policy_dir.is_symlink() or not policy_dir.is_dir():
        raise RuntimeError(f"Policy directory is missing or symlinked: {policy_dir}")
    policy_dir = policy_dir.resolve(strict=True)
    manifest_path = policy_dir / "manifest.json"
    overlay_root = policy_dir / "overlay"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise RuntimeError(f"Required complete policy manifest is missing: {manifest_path}")
    if overlay_root.is_symlink() or not overlay_root.is_dir():
        raise RuntimeError(f"Policy overlay directory is missing: {overlay_root}")
    manifest = load_json(manifest_path)
    if manifest.get("name") != "color304-policy-trial-b":
        raise RuntimeError("Unexpected policy trial name")
    expected_base = (BASE_303 / "profiles" / PROFILE).relative_to(ROOT).as_posix()
    if manifest.get("base") != expected_base:
        raise RuntimeError("Policy trial B must retain the frozen303 source profile as its lineage base")
    if manifest.get("deviceTested") is not False or manifest.get("packageBuilt") is not False:
        raise RuntimeError("Policy trial B must remain untested and un-packaged")
    files = manifest.get("files")
    if not isinstance(files, dict) or set(files) != helpers.OVERLAY_PATHS:
        raise RuntimeError(f"Policy trial B must enumerate exactly {sorted(helpers.OVERLAY_PATHS)}")
    overlay_files: dict[str, Path] = {}
    for relative, expected_sha in files.items():
        path = helpers.checked_child(overlay_root, relative)
        if path.is_symlink() or not path.is_file() or helpers.sha(path) != expected_sha:
            raise RuntimeError(f"Policy trial B overlay SHA/path mismatch: {relative}")
        overlay_files[relative] = path
    return manifest, manifest_path, overlay_files


def verify_profile_trial_a() -> tuple[dict, dict[str, str], list]:
    receipt = load_json(RECEIPT_A)
    if (receipt.get("status") != "PASS_HOST_ONLY" or
            (receipt.get("versionCode"), receipt.get("versionName")) != (304, "0.304")):
        raise RuntimeError("Candidate304a receipt is not a passing 0.304 host assembly")
    if Path(str(receipt.get("candidateModule", ""))).resolve() != BASE_A.resolve():
        raise RuntimeError("Candidate304a receipt points to a different module")
    if receipt.get("zipBuilt") is not False or receipt.get("phoneAccessed") is not False:
        raise RuntimeError("Candidate304a receipt has an unexpected package/device claim")
    a_hashes = helpers.hashes(BASE_A)
    base_hashes = helpers.hashes(BASE_303)
    receipt_rows = receipt.get("changedModuleFiles", [])
    receipt_by_path = {row.get("path"): row for row in receipt_rows}
    if len(receipt_by_path) != len(receipt_rows):
        raise RuntimeError("Candidate304a receipt contains duplicate module deltas")
    actual_delta = {
        name for name in base_hashes.keys() | a_hashes.keys()
        if base_hashes.get(name) != a_hashes.get(name)
    }
    if actual_delta != set(receipt_by_path):
        raise RuntimeError("Candidate304a module no longer matches its per-file receipt")
    for name, row in receipt_by_path.items():
        if row.get("beforeSHA256") != base_hashes.get(name) or row.get("afterSHA256") != a_hashes.get(name):
            raise RuntimeError(f"Candidate304a receipt hash mismatch: {name}")
    if (a_hashes.get(helpers.NEW_APK_NAME) != helpers.sha(helpers.APK) or
            a_hashes.get("diagnostics.sh") != base_hashes.get("diagnostics.sh")):
        raise RuntimeError("Candidate304a APK or diagnostics contract mismatch")
    if not receipt.get("allOtherProfilesSHA256Identical") or not receipt.get("diagnosticsByteIdenticalTo303"):
        raise RuntimeError("Candidate304a profile/diagnostics checks were not recorded")
    changed_profiles = {name for name in actual_delta if name.startswith("profiles/")}
    if changed_profiles != BASE_A_OVERLAY:
        raise RuntimeError(f"Candidate304a profile delta is outside trial A: {sorted(changed_profiles ^ BASE_A_OVERLAY)}")
    if any(name.startswith("profiles/") and name not in BASE_A_OVERLAY and
           a_hashes.get(name) != base_hashes.get(name)
           for name in base_hashes.keys() | a_hashes.keys()):
        raise RuntimeError("A profile other than Pandora4050 changed in candidate304a")
    props = helpers.finalizer.parse_props(BASE_A / "module.prop")
    if (props.get("version"), props.get("versionCode"), props.get("name"), props.get("author")) != (
            "0.304", "304", "Leica camera", "酷安kobbin"):
        raise RuntimeError("Candidate304a module property mismatch")
    for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
        helpers.verify_index(BASE_A, index)
    helpers.verify_runtime_signature(BASE_A)
    helpers.verify_controls(BASE_A)
    p_check = helpers.finalizer.run([
        helpers.finalizer.JAVA, "-cp", helpers.APK.parent / "classes",
        "com.kobbin.leicaflavor.P", "--check", BASE_A,
    ]).strip()
    if receipt.get("pCheckSucceeded") is not True:
        raise RuntimeError("Candidate304a receipt lacks a passing P --check")
    source_scripts = load_json(BASE_A / SOURCE_INDEX)
    entries = [row for row in source_scripts if row.get("name") == "profile-os4050-forward-port-300"]
    if len(entries) != 1:
        raise RuntimeError("Candidate304a source index lost the historical P4050 record")
    p4050 = entries[0].get("profiles", {}).get(PROFILE, {})
    for relative in BASE_A_OVERLAY:
        rows = [row for row in p4050.get("runtimeFiles", []) if row.get("path") == relative]
        if len(rows) != 1 or rows[0].get("sha256") != a_hashes.get(relative):
            raise RuntimeError(f"Candidate304a source index does not describe {relative}")
    a_entries = [row for row in source_scripts if row.get("name") == "color304-policy-trial-a"]
    if len(a_entries) != 1:
        raise RuntimeError("Candidate304a source index is missing its trial A entry")
    return receipt, a_hashes, source_scripts


def validate_policy_b(policy_dir: Path, manifest: dict, manifest_path: Path,
                      overlay_files: dict[str, Path], profile_a: dict,
                      hashes_a: dict[str, str], hashes_303: dict[str, str]) -> dict:
    profile_b = load_json(overlay_files[PROFILE_PATH])
    if (profile_b.get("device") != PROFILE or profile_b.get("experimental") is not True or
            profile_b.get("candidate") is not True or profile_b.get("deviceTested") is not False or
            profile_b.get("runtimeTested") is not False or profile_b.get("runtimeVerified") is not False or
            profile_b.get("imageVerified") is not False):
        raise RuntimeError("Trial B profile must remain marked experimental and unverified")
    parameters = manifest.get("parameters", {})
    main, tele = parameters.get("main", {}), parameters.get("tele", {})
    if (main.get("AWBFactors", {}).get("R") != 0.95 or
            main.get("AWBFactors", {}).get("B") != 1.10 or
            main.get("nominalAEStops") != -0.55):
        raise RuntimeError("Trial B manifest does not contain the approved main R0.95/B1.10, AE -0.55 values")
    if (profile_b.get("m9MainGainFactors", {}).get("red") != 0.95 or
            profile_b.get("m9MainGainFactors", {}).get("blue") != 1.10 or
            profile_b.get("m9NominalAEStops", {}).get("main") != -0.55):
        raise RuntimeError("Trial B profile metadata does not match the approved main values")
    if profile_b.get("calibration") != (
            "304 policy trial-b: main M9 AWB R0.95/B1.10, nominal AE -0.55EV; "
            "tele M9 AWB R0.95/B1.05, nominal AE -0.20EV; experimental only, not physical calibration"):
        raise RuntimeError("Trial B calibration metadata does not identify the approved unverified experiment")
    if (profile_b.get("m9TeleGainFactors") != profile_a.get("m9TeleGainFactors") or
            profile_b.get("m9NominalAEStops", {}).get("tele") != profile_a.get("m9NominalAEStops", {}).get("tele") or
            tele.get("AWBFactors", {}).get("R") != profile_a.get("m9TeleGainFactors", {}).get("red") or
            tele.get("AWBFactors", {}).get("B") != profile_a.get("m9TeleGainFactors", {}).get("blue") or
            tele.get("nominalAEStops") != profile_a.get("m9NominalAEStops", {}).get("tele")):
        raise RuntimeError("Trial B changed a tele parameter from trial A")
    expected_profile = copy.deepcopy(profile_a)
    expected_profile["m9MainGainFactors"]["red"] = 0.95
    expected_profile["m9NominalAEStops"]["main"] = -0.55
    expected_profile["calibration"] = profile_b.get("calibration")
    if profile_b != expected_profile:
        raise RuntimeError("Trial B profile.json contains changes outside main calibration metadata")

    native = overlay_files[NATIVE_PATH]
    a_native_sha = hashes_a[NATIVE_PATH]
    if (helpers.sha(native) != a_native_sha or
            manifest.get("nativeOverlay", {}).get("baseSHA256") != hashes_303.get(NATIVE_PATH) or
            manifest.get("nativeOverlay", {}).get("overlaySHA256") != a_native_sha):
        raise RuntimeError("Trial B native.js is not byte-identical to trial A")
    expected_native_output = (policy_dir.resolve() / "overlay" / NATIVE_PATH).resolve().relative_to(ROOT).as_posix()
    if manifest.get("nativeOverlay", {}).get("output") != expected_native_output:
        raise RuntimeError("Trial B native overlay path does not match --policy-dir")
    native_contract = manifest.get("nativeOverlay", {})
    for key in ("sourceQueryModesUnchanged", "registryGuardsUnchanged",
                "ultraKeepsTargetLTM_TMC_CC", "teleKeepsTargetCC"):
        if native_contract.get(key) is not True:
            raise RuntimeError(f"Trial B native contract missing: {key}")
    if not manifest.get("trialAComparison", {}).get("nativeOverlayByteIdenticalToA"):
        raise RuntimeError("Trial B manifest does not attest native inheritance from trial A")
    checks = manifest.get("hostChecks", {})
    if (checks.get("cPredicateExhaustivePassed") is not True or
            checks.get("nodeSyntaxCheckPassed") is not True or
            checks.get("nodeSelfcheckPassed") is not True or
            checks.get("sourceQueryModesAndRegistryCodeUnchanged") is not True):
        raise RuntimeError("Trial B policy host checks did not pass")

    tar_a = BASE_A / PREF_PATH
    tar_303 = BASE_303 / PREF_PATH
    tar_b = overlay_files[PREF_PATH]
    if helpers.sha(tar_a) != hashes_a[PREF_PATH] or helpers.sha(tar_303) != manifest.get("sourcePayloadExtraTarSHA256"):
        raise RuntimeError("Trial B payload baseline does not bind 303 and 304a")
    tar_from_303 = helpers.validate_trial_tar(manifest, tar_303, tar_b)
    names_a, meta_a, members_a = helpers.tar_rows(tar_a, True)
    names_b, meta_b, members_b = helpers.tar_rows(tar_b, True)
    if names_a != names_b or meta_a != meta_b:
        raise RuntimeError("Trial B changed the trial-A payload member list/order/metadata")
    changed_a_to_b = {name for name in members_a if members_a[name] != members_b.get(name)}
    expected_main = {str(row["member"]) for row in manifest.get("payloadMembers", [])
                     if row.get("role") == "main"}
    if changed_a_to_b != expected_main:
        raise RuntimeError(f"Trial A→B payload delta is not main-only: {sorted(changed_a_to_b ^ expected_main)}")
    tele_rows = [row for row in manifest.get("payloadMembers", []) if row.get("role") == "tele"]
    if not tele_rows or any(members_a.get(str(row["member"])) != members_b.get(str(row["member"]))
                            for row in tele_rows):
        raise RuntimeError("Trial B changed tele payloads from trial A")
    comparison = manifest.get("trialAComparison", {})
    if (comparison.get("allNonMainTarMembersByteIdenticalToA") is not True or
            comparison.get("allTeleBinFilesByteIdenticalToA") is not True or
            comparison.get("onlyMainM9AwbAndAecRecordsDiffer") is not True or
            comparison.get("changedTarMembers") != sorted(expected_main) or
            comparison.get("teleParametersUnchanged") is not True or
            comparison.get("mainAWBBlueValuesUnchanged", {}).get("A") !=
            comparison.get("mainAWBBlueValuesUnchanged", {}).get("B")):
        raise RuntimeError("Trial B manifest's A/B comparison is inconsistent")
    if helpers.sha(tar_b) != manifest.get("newPayloadExtraTarSHA256") or tar_b.stat().st_size != manifest.get("payloadExtraTarBytes"):
        raise RuntimeError("Trial B payload-extra.tar does not match its manifest")
    return {"frozen303TarDelta": tar_from_303, "changedFrom304a": sorted(changed_a_to_b)}


def update_source_index(module: Path, original: list, manifest: dict,
                        manifest_path: Path, overlay_files: dict[str, Path],
                        hashes_a: dict[str, str], tree_a: str,
                        receipt_a_sha: str) -> dict:
    data = copy.deepcopy(original)
    entries = [row for row in data if row.get("name") == "profile-os4050-forward-port-300"]
    if len(entries) != 1:
        raise RuntimeError("Expected one historical P4050 source-scripts entry")
    profile = entries[0].get("profiles", {}).get(PROFILE)
    if not isinstance(profile, dict):
        raise RuntimeError("Historical P4050 source record is malformed")
    unchanged_history = copy.deepcopy(profile)
    updated = []
    for relative in sorted(B_CHANGED_PATHS):
        rows = [row for row in profile.get("runtimeFiles", []) if row.get("path") == relative]
        source = overlay_files[relative]
        if len(rows) != 1 or rows[0].get("sha256") != hashes_a[relative]:
            raise RuntimeError(f"Candidate304a runtime file index mismatch: {relative}")
        rows[0]["bytes"] = source.stat().st_size
        rows[0]["sha256"] = helpers.sha(source)
        updated.append({
            "path": relative, "baseSHA256": hashes_a[relative],
            "sha256": helpers.sha(source), "bytes": source.stat().st_size,
        })
    native_rows = [row for row in profile.get("runtimeFiles", []) if row.get("path") == NATIVE_PATH]
    if len(native_rows) != 1 or native_rows[0].get("sha256") != hashes_a[NATIVE_PATH]:
        raise RuntimeError("Candidate304a native runtime index is not preserved")
    appended = {
        "name": "color304-policy-trial-b",
        "versionCode": 304,
        "versionName": "0.304",
        "candidateNote": "Main-only follow-up to trial A: P4050 main M9 AWB R0.95/B1.10 and nominal AE -0.55; tele and native.js are inherited unchanged from A. This remains an experiment, not physical calibration. Xiaomi 17/Pudding motion-photo Gallery-return hang is unresolved.",
        "profile": PROFILE,
        "base304aModulePath": str(BASE_A),
        "base304aModuleTreeSHA256": tree_a,
        "base304aAssemblyReceiptPath": str(RECEIPT_A),
        "base304aAssemblyReceiptSHA256": receipt_a_sha,
        "base303ModulePath": str(BASE_303),
        "base303ModuleTreeSHA256": helpers.tree_hash(BASE_303),
        "base303PackageReceiptPath": str(helpers.BASE_PACKAGE),
        "base303PackageReceiptSHA256": helpers.sha(helpers.BASE_PACKAGE),
        "overlayManifestPath": str(manifest_path),
        "overlayManifestSHA256": helpers.sha(manifest_path),
        "overrides": updated,
        "unchangedNativePath": NATIVE_PATH,
        "unchangedNativeSHA256": hashes_a[NATIVE_PATH],
        "runtimeVerified": False,
        "imageVerified": False,
        "physicalCalibrationVerified": False,
    }
    data.append(appended)
    helpers.atomic_text(module / SOURCE_INDEX, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    result = load_json(module / SOURCE_INDEX)
    expected = copy.deepcopy(original)
    old_profile = next(row for row in expected if row.get("name") == "profile-os4050-forward-port-300")["profiles"][PROFILE]
    for item in updated:
        row = next(row for row in old_profile["runtimeFiles"] if row.get("path") == item["path"])
        row["bytes"], row["sha256"] = item["bytes"], item["sha256"]
    if result[:-1] != expected or result[-1] != appended:
        raise RuntimeError("source-scripts.json changed beyond the two P4050 runtime rows and trial-B entry")
    updated_profile = next(row for row in result[:-1] if row.get("name") == "profile-os4050-forward-port-300")["profiles"][PROFILE]
    if (updated_profile.get("sourceProfile") != unchanged_history.get("sourceProfile") or
            updated_profile.get("targetABI") != unchanged_history.get("targetABI") or
            updated_profile.get("receipt") != unchanged_history.get("receipt")):
        raise RuntimeError("P4050 frozen303 source/ABI/receipt lineage changed")
    return {"updatedRuntimeFiles": updated, "unchangedNative": native_rows[0], "appended304bEntry": appended}


def run(policy_dir: Path) -> dict:
    manifest, manifest_path, overlay_files = expected_overlay(policy_dir)
    build, host, base_package, apk_check = helpers.verify_apk_inputs()
    base_build = load_json(helpers.BASE_BUILD)
    hashes_303 = helpers.verify_base_module(base_package, base_build)
    receipt_a, hashes_a, source_scripts_a = verify_profile_trial_a()
    profile_a = load_json(BASE_A / PROFILE_PATH)
    policy_delta = validate_policy_b(policy_dir, manifest, manifest_path, overlay_files,
                                     profile_a, hashes_a, hashes_303)
    return {"manifest": manifest, "manifestPath": manifest_path, "overlayFiles": overlay_files,
            "build": build, "host": host, "basePackage": base_package,
            "apkCheck": apk_check, "base303Hashes": hashes_303,
            "receiptA": receipt_a, "hashesA": hashes_a, "sourceScriptsA": source_scripts_a,
            "profileA": profile_a, "policyDelta": policy_delta}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy-dir", type=Path, required=True,
                        help="Complete policy-trial-b directory with manifest.json and overlay/")
    parser.add_argument("--apply", action="store_true", help="write candidate304b/module and its receipt")
    args = parser.parse_args()
    if not args.apply:
        data = run(args.policy_dir)
        print(json.dumps({
            "applyRequired": True,
            "candidate304aModule": str(BASE_A), "candidate304bModule": str(MODULE_B),
            "manifest": str(data["manifestPath"]),
            "manifestSHA256": helpers.sha(data["manifestPath"]),
            "overlayFiles": {name: helpers.sha(path) for name, path in sorted(data["overlayFiles"].items())},
            "zipBuilt": False,
        }, ensure_ascii=False, indent=2))
    else:
        for output in (CANDIDATE_B, MODULE_B, RECEIPT_B):
            if output.exists():
                raise RuntimeError(f"Refusing to overwrite candidate304b output: {output}")
        data = run(args.policy_dir)
        manifest, manifest_path, overlay_files = data["manifest"], data["manifestPath"], data["overlayFiles"]
        receipt_a, hashes_a = data["receiptA"], data["hashesA"]
        hashes_303 = data["base303Hashes"]
        policy_delta = data["policyDelta"]
        base_build = load_json(helpers.BASE_BUILD)
        base_package = data["basePackage"]
        build, host, apk_check = data["build"], data["host"], data["apkCheck"]
        tree_a = helpers.tree_hash(BASE_A)
        module_a_before = helpers.hashes(BASE_A)
        source_scripts_a = data["sourceScriptsA"]
        # Record detailed inputs before the hardlink copy.
        input_before = {
            "base303ModuleTreeSHA256": helpers.tree_hash(BASE_303),
            "base303PackageReceiptSHA256": helpers.sha(helpers.BASE_PACKAGE),
            "base304aModuleTreeSHA256": tree_a,
            "base304aAssemblyReceiptSHA256": helpers.sha(RECEIPT_A),
            "build304APK_SHA256": helpers.sha(helpers.APK),
            "build304ReceiptSHA256": helpers.sha(helpers.BUILD_RECEIPT),
            "host304ReceiptSHA256": helpers.sha(helpers.HOST_VALIDATION),
            "sourceFreeze304SHA256": helpers.sha(helpers.SOURCE_FREEZE_304),
            "policyManifestSHA256": helpers.sha(manifest_path),
        }
        CANDIDATE_B.mkdir(parents=True)
        shutil.copytree(BASE_A, MODULE_B, copy_function=os.link)
        helpers.atomic_copy(overlay_files[PREF_PATH], MODULE_B / PREF_PATH)
        helpers.atomic_copy(overlay_files[PROFILE_PATH], MODULE_B / PROFILE_PATH)
        props = helpers.finalizer.parse_props(MODULE_B / "module.prop")
        if (props.get("version"), props.get("versionCode"), props.get("name"), props.get("author")) != (
                "0.304", "304", "Leica camera", "酷安kobbin"):
            raise RuntimeError("Candidate304a module property baseline mismatch")
        props.update(description="304b主摄试验：Pandora OS4.0.5.0 M9 main R0.95/B1.10、AE -0.55；长焦和native沿用304a。17U无法连接，参考图拟合不等同全部场景一致；小米17/pudding动图返回问题未定位。")
        helpers.atomic_text(MODULE_B / "module.prop", "\n".join(f"{key}={value}" for key, value in props.items()) + "\n")
        helpers.atomic_text(MODULE_B / "README.md", """# Leica camera 0.304b 主摄补偿实验候选

作者：酷安kobbin。

本候选从304a延续，只调整Pandora OS4.0.5.0的M9主摄补偿：AWB R0.95/B1.10，名义AE -0.55EV。长焦参数及profile native.js字节沿用304a；其他profile保持冻结303内容。该调整仍是实验，不代表独立物理传感器校准。

304a实拍完成了完整RAW与最终保存验证，但主摄仍偏亮并有色差。17U当前无法连接；参考图拟合不等同全部场景一致，实际验证见本轮记录。304b尚无本机新拍或成片验收。

小米17/pudding动图照片返回相册卡住的问题仍未定位，本候选未修复该问题，也不宣称已修复。
""")
        source_index_delta = update_source_index(
            MODULE_B, source_scripts_a, manifest, manifest_path, overlay_files,
            hashes_a, tree_a, helpers.sha(RECEIPT_A),
        )
        helpers.finalizer.seal(MODULE_B)

        for path in MODULE_B.glob("*.sh"):
            helpers.finalizer.run(["sh", "-n", path])
        js_files = sorted(MODULE_B.rglob("*.js"))
        for path in js_files:
            helpers.finalizer.run(["node", "--check", path])
        for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
            helpers.verify_index(MODULE_B, index)
        helpers.verify_runtime_signature(MODULE_B)
        helpers.verify_controls(MODULE_B)
        p_check = helpers.finalizer.run([
            helpers.finalizer.JAVA, "-cp", helpers.APK.parent / "classes",
            "com.kobbin.leicaflavor.P", "--check", MODULE_B,
        ]).strip()

        hashes_b = helpers.hashes(MODULE_B)
        if set(hashes_b) != set(hashes_a):
            raise RuntimeError("Candidate304b module inventory differs from trial A")
        changed = {name for name in hashes_a if hashes_a[name] != hashes_b[name]}
        allowed = {".guard-proof", "README.md", "install.sha256", "module.prop", "runtime.sha256",
                   SOURCE_INDEX, PREF_PATH, PROFILE_PATH}
        if changed != allowed:
            raise RuntimeError(f"Candidate304b delta is outside main policy/metadata: {sorted(changed ^ allowed)}")
        if hashes_b.get(NATIVE_PATH) != hashes_a.get(NATIVE_PATH):
            raise RuntimeError("Candidate304b native.js does not remain byte-identical to trial A")
        if hashes_b.get(helpers.NEW_APK_NAME) != helpers.sha(helpers.APK):
            raise RuntimeError("Candidate304b altered the signed APK304")
        if hashes_b.get("diagnostics.sh") != hashes_303.get("diagnostics.sh"):
            raise RuntimeError("Candidate304b diagnostics.sh differs from frozen303")
        if any(name.startswith("profiles/") and name not in B_CHANGED_PATHS and
               hashes_b.get(name) != hashes_a.get(name)
               for name in hashes_a.keys() | hashes_b.keys()):
            raise RuntimeError("Candidate304b changed a profile outside the two main policy files")
        changed_profiles = {name for name in changed if name.startswith("profiles/")}
        if changed_profiles != B_CHANGED_PATHS:
            raise RuntimeError(f"Candidate304b profile delta is not exactly payload/profile: {sorted(changed_profiles)}")
        for name in (hashes_a.keys() & hashes_b.keys()) - changed:
            if (BASE_A / name).stat().st_ino != (MODULE_B / name).stat().st_ino:
                raise RuntimeError(f"Unchanged candidate304a file was not hardlinked: {name}")
        for name in changed:
            if (BASE_A / name).stat().st_ino == (MODULE_B / name).stat().st_ino:
                raise RuntimeError(f"Changed candidate304b file still aliases candidate304a: {name}")
        profile_b = load_json(MODULE_B / PROFILE_PATH)
        profile_a = data["profileA"]
        if (profile_b.get("m9MainGainFactors", {}).get("red") != 0.95 or
                profile_b.get("m9MainGainFactors", {}).get("blue") != profile_a.get("m9MainGainFactors", {}).get("blue") or
                profile_b.get("m9TeleGainFactors") != profile_a.get("m9TeleGainFactors") or
                profile_b.get("m9NominalAEStops", {}).get("main") != -0.55 or
                profile_b.get("m9NominalAEStops", {}).get("tele") != profile_a.get("m9NominalAEStops", {}).get("tele")):
            raise RuntimeError("Candidate304b profile parameters differ from the approved main-only trial")
        base_a_after = helpers.hashes(BASE_A)
        base_303_after = helpers.hashes(BASE_303)
        if base_a_after != module_a_before or base_303_after != hashes_303:
            raise RuntimeError("Frozen candidate304a or candidate303 changed during 304b assembly")
        input_after = {
            "base303ModuleTreeSHA256": helpers.tree_hash(BASE_303),
            "base303PackageReceiptSHA256": helpers.sha(helpers.BASE_PACKAGE),
            "base304aModuleTreeSHA256": helpers.tree_hash(BASE_A),
            "base304aAssemblyReceiptSHA256": helpers.sha(RECEIPT_A),
            "build304APK_SHA256": helpers.sha(helpers.APK),
            "build304ReceiptSHA256": helpers.sha(helpers.BUILD_RECEIPT),
            "host304ReceiptSHA256": helpers.sha(helpers.HOST_VALIDATION),
            "sourceFreeze304SHA256": helpers.sha(helpers.SOURCE_FREEZE_304),
            "policyManifestSHA256": helpers.sha(manifest_path),
        }
        if input_before != input_after:
            raise RuntimeError("Frozen 303/304a build input or policy manifest changed during assembly")

        delta_rows = []
        for name in sorted(hashes_a):
            if hashes_a[name] != hashes_b[name]:
                delta_rows.append({"path": name, "beforeSHA256": hashes_a[name],
                                   "afterSHA256": hashes_b[name],
                                   "beforeBytes": (BASE_A / name).stat().st_size,
                                   "afterBytes": (MODULE_B / name).stat().st_size})
        receipt = {
            "status": "PASS_HOST_ONLY", "versionCode": 304, "versionName": "0.304",
            "candidateModule": str(MODULE_B), "base304aModule": str(BASE_A),
            "base304aModuleTreeSHA256": tree_a,
            "base304aAssemblyReceipt": str(RECEIPT_A),
            "base304aAssemblyReceiptSHA256": helpers.sha(RECEIPT_A),
            "base303Module": str(BASE_303), "base303ModuleTreeSHA256": helpers.tree_hash(BASE_303),
            "base303PackageReceipt": str(helpers.BASE_PACKAGE),
            "base303PackageReceiptSHA256": helpers.sha(helpers.BASE_PACKAGE),
            "signedAPK304": str(helpers.APK), "signedAPK304SHA256": helpers.sha(helpers.APK),
        "build304Receipt": str(helpers.BUILD_RECEIPT),
        "build304ReceiptSHA256": helpers.sha(helpers.BUILD_RECEIPT),
        "host304Validation": str(helpers.HOST_VALIDATION),
        "host304ValidationSHA256": helpers.sha(helpers.HOST_VALIDATION),
        "sourceFreeze304": str(helpers.SOURCE_FREEZE_304),
        "sourceFreeze304SHA256": helpers.sha(helpers.SOURCE_FREEZE_304),
        "apkVerification": apk_check,
            "policyManifest": str(manifest_path), "policyManifestSHA256": helpers.sha(manifest_path),
            "overlayFiles": [{"path": name, "sha256": helpers.sha(path), "bytes": path.stat().st_size}
                             for name, path in sorted(overlay_files.items())],
            "payloadTarDelta": policy_delta, "sourceScriptsDelta": source_index_delta,
            "changedModuleFiles": delta_rows, "changedModulePaths": sorted(changed),
            "mainOnlyPolicyDelta": True,
            "mainAWB": {"red": 0.95, "blue": 1.10}, "mainNominalAEStops": -0.55,
            "teleParametersUnchangedFrom304a": True, "nativeUnchangedFrom304a": True,
            "nativeSHA256": hashes_b[NATIVE_PATH],
            "diagnosticsByteIdenticalTo303": True,
            "otherProfilesSHA256IdenticalTo304a": True,
            "signedAPK304UnchangedFrom304a": True,
            "hardlinkedUnchangedFiles": True, "atomicPolicyAndMetadataReplacements": True,
            "runtimeIndexSHA256": helpers.sha(MODULE_B / "runtime.sha256"),
            "installIndexSHA256": helpers.sha(MODULE_B / "install.sha256"),
            "payloadIndexSHA256": helpers.sha(MODULE_B / "payload.sha256"),
            "runtimeIndexEntries": len(helpers.verify_index(MODULE_B, "runtime.sha256")),
            "installIndexEntries": len(helpers.verify_index(MODULE_B, "install.sha256")),
            "payloadIndexEntries": len(helpers.verify_index(MODULE_B, "payload.sha256")),
            "runtimeSignatureVerified": True, "controlsZipVerified": True,
            "shellSyntaxFiles": len(list(MODULE_B.glob("*.sh"))),
            "javascriptSyntaxFiles": len(js_files), "pCheck": p_check, "pCheckSucceeded": True,
            "phoneAccessed": False, "deviceVerified": False, "zipBuilt": False,
            "galleryReturnBugFixed": False,
            "galleryReturnBugStatus": "Xiaomi 17/Pudding motion-photo Gallery-return hang remains unlocated; no fix claim",
        }
        helpers.finalizer.atomic_write(RECEIPT_B, (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode())
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
