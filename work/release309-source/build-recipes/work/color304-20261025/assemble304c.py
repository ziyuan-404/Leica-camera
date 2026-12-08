#!/usr/bin/env python3
"""Assemble the host-only 304c candidate from an explicitly selected 304a/304b baseline."""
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
SPEC = importlib.util.spec_from_file_location("assemble304_helpers_for_c", TASK / "assemble304.py")
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Cannot import the existing 304 assembly helpers")
helpers = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helpers)

PROFILE = "popsicle-os4050"
PREF = f"profiles/{PROFILE}"
RAW_PATH = f"{PREF}/scripts/raw-cfa.js"
COVERAGE_PATH = f"{PREF}/cfa-coverage.json"
PROFILE_JSON = f"{PREF}/profile.json"
MODULE_OVERLAYS = {RAW_PATH, COVERAGE_PATH}
PANDA_A_OVERLAYS = {
    "profiles/pandora-os4050/payload-extra.tar",
    "profiles/pandora-os4050/profile.json",
    "profiles/pandora-os4050/scripts/native.js",
}
EXPECTED_B_DELTA = {
    ".guard-proof", "README.md", "install.sha256", "module.prop", "runtime.sha256",
    "source-scripts.json",
    "profiles/pandora-os4050/payload-extra.tar", "profiles/pandora-os4050/profile.json",
}
INPUT_PATHS = {"scripts/raw-cfa.js", "cfa-coverage.json", "profile.json"}
TEST_PATH = "tests/check_pm304_contract.js"
BASES = {
    "a": TASK / "candidate304a/module",
    "b": TASK / "candidate304b/module",
}
RECEIPTS = {
    "a": TASK / "assembly-receipt-304a.json",
    "b": TASK / "assembly-receipt-304b.json",
}
BASE_A_RECEIPT = RECEIPTS["a"]
BASE_303 = helpers.BASE
POLICY_DEFAULT = TASK / "pm-policy-overlay"
PM_DIAGNOSTIC = TASK / "pm304-mode2-xy-submit.json"
PM_DIAGNOSTIC_OUTPUT = TASK / "pm304-mode2-xy-result.jpg"
CANDIDATE = TASK / "candidate304c"
MODULE = CANDIDATE / "module"
ASSEMBLY_RECEIPT = TASK / "assembly-receipt-304c.json"
SOURCE_INDEX = "source-scripts.json"
PROVENANCE_NAME = "color304-pm-mode2-cfa-candidate"


def load_json(path: Path) -> dict | list:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Missing or symlinked JSON input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def changed_paths(before: dict[str, str], after: dict[str, str]) -> set[str]:
    return {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}


def delta_rows(before_root: Path, after_root: Path,
               before: dict[str, str], after: dict[str, str]) -> list[dict]:
    rows = []
    for name in sorted(changed_paths(before, after)):
        old_path, new_path = before_root / name, after_root / name
        rows.append({
            "path": name,
            "beforeSHA256": before.get(name),
            "afterSHA256": after.get(name),
            "beforeBytes": old_path.stat().st_size if old_path.is_file() else None,
            "afterBytes": new_path.stat().st_size if new_path.is_file() else None,
        })
    return rows


def verify_receipt_delta(receipt: dict, before: dict[str, str], after: dict[str, str]) -> None:
    rows = receipt.get("changedModuleFiles", [])
    by_path = {row.get("path"): row for row in rows}
    actual = changed_paths(before, after)
    if len(by_path) != len(rows) or set(by_path) != actual:
        raise RuntimeError("Base candidate module delta does not match its assembly receipt")
    for name, row in by_path.items():
        if row.get("beforeSHA256") != before.get(name) or row.get("afterSHA256") != after.get(name):
            raise RuntimeError(f"Base candidate receipt SHA mismatch: {name}")


def verify_apk_and_host() -> tuple[dict, dict, dict, dict]:
    return helpers.verify_apk_inputs()


def verify_base(choice: str, hashes_303: dict[str, str]) -> tuple[Path, Path, dict, dict[str, str], dict[str, str]]:
    module = BASES[choice]
    receipt_path = RECEIPTS[choice]
    receipt = load_json(receipt_path)
    props = helpers.finalizer.parse_props(module / "module.prop")
    if (receipt.get("status") != "PASS_HOST_ONLY" or
            (receipt.get("versionCode"), receipt.get("versionName")) != (304, "0.304") or
            Path(str(receipt.get("candidateModule", ""))).resolve() != module.resolve() or
            receipt.get("zipBuilt") is not False or receipt.get("phoneAccessed") is not False):
        raise RuntimeError(f"Selected 304{choice} base does not have a passing host-only receipt")
    if (props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) != (
            "Leica camera", "0.304", "304", "酷安kobbin"):
        raise RuntimeError(f"Selected 304{choice} module identity/version mismatch")
    module_hashes = helpers.hashes(module)
    if module_hashes.get(helpers.NEW_APK_NAME) != helpers.sha(helpers.APK):
        raise RuntimeError(f"Selected 304{choice} module does not contain the validated APK304")
    if module_hashes.get("diagnostics.sh") != hashes_303.get("diagnostics.sh"):
        raise RuntimeError(f"Selected 304{choice} diagnostics.sh differs from frozen303")
    for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
        helpers.verify_index(module, index)
    helpers.verify_runtime_signature(module)
    helpers.verify_controls(module)

    if choice == "a":
        if (Path(str(receipt.get("base303Module", ""))).resolve() != BASE_303.resolve() or
                receipt.get("base303ModuleTreeSHA256") != helpers.tree_hash(BASE_303)):
            raise RuntimeError("304a receipt does not bind frozen303")
        verify_receipt_delta(receipt, hashes_303, module_hashes)
        if {name for name in changed_paths(hashes_303, module_hashes) if name.startswith("profiles/")} != PANDA_A_OVERLAYS:
            raise RuntimeError("304a baseline profile delta differs from its three Pandora4050 overlay files")
        baseline_hashes = hashes_303
    else:
        a_receipt = load_json(BASE_A_RECEIPT)
        hashes_a = helpers.hashes(BASES["a"])
        if (a_receipt.get("status") != "PASS_HOST_ONLY" or
                Path(str(a_receipt.get("candidateModule", ""))).resolve() != BASES["a"].resolve() or
                receipt.get("base304aAssemblyReceiptSHA256") != helpers.sha(BASE_A_RECEIPT) or
                Path(str(receipt.get("base304aModule", ""))).resolve() != BASES["a"].resolve() or
                receipt.get("base304aModuleTreeSHA256") != helpers.tree_hash(BASES["a"]) or
                Path(str(receipt.get("base303Module", ""))).resolve() != BASE_303.resolve() or
                receipt.get("base303ModuleTreeSHA256") != helpers.tree_hash(BASE_303)):
            raise RuntimeError("304b receipt does not bind the frozen 304a/303 inputs")
        verify_receipt_delta(receipt, hashes_a, module_hashes)
        changed_303_a = changed_paths(hashes_303, hashes_a)
        changed_a_b = changed_paths(hashes_a, module_hashes)
        if changed_a_b != EXPECTED_B_DELTA:
            raise RuntimeError(f"304b baseline delta differs from the reviewed color experiment: {sorted(changed_a_b ^ EXPECTED_B_DELTA)}")
        if changed_paths(hashes_303, module_hashes) != changed_303_a | changed_a_b:
            raise RuntimeError("304b full module delta is not the exact 303→304a plus 304a→304b union")
        if (receipt.get("nativeUnchangedFrom304a") is not True or
                receipt.get("otherProfilesSHA256IdenticalTo304a") is not True):
            raise RuntimeError("304b receipt lacks native/profile preservation checks")
        baseline_hashes = hashes_a

    p_check = helpers.finalizer.run([
        helpers.finalizer.JAVA, "-cp", helpers.APK.parent / "classes",
        "com.kobbin.leicaflavor.P", "--check", module,
    ])
    return module, receipt_path, receipt, module_hashes, baseline_hashes


def verify_pm_diagnostic() -> tuple[dict, str]:
    diagnostic = load_json(PM_DIAGNOSTIC)
    expected = {
        "diagnosticOnly": True,
        "processingDevice": "pandora",
        "processingModule": 304,
        "sourceDevice": PROFILE,
        "submitTapCount": 1,
        "completed": True,
        "successfulCompletions": 1,
        "newCaptureAcceptance": False,
        "outputSize": [6144, 8192],
        "outputSHA256": "96298a8401d42a6fa4453adca321def2c2ddb14027f83795424dd1e517e9d252",
    }
    if any(diagnostic.get(key) != value for key, value in expected.items()):
        raise RuntimeError("PM cross-device diagnostic receipt is not the reviewed one-shot completion")
    if (not PM_DIAGNOSTIC_OUTPUT.is_file() or
            helpers.sha(PM_DIAGNOSTIC_OUTPUT) != diagnostic.get("outputSHA256") or
            PM_DIAGNOSTIC_OUTPUT.stat().st_size != diagnostic.get("outputBytes")):
        raise RuntimeError("PM cross-device diagnostic output does not match its receipt")
    return diagnostic, helpers.sha(PM_DIAGNOSTIC)


def policy_inputs(policy_dir: Path) -> tuple[dict, Path, dict[str, Path], dict[str, Path]]:
    if policy_dir.is_symlink() or not policy_dir.is_dir():
        raise RuntimeError(f"Policy directory is missing or symlinked: {policy_dir}")
    policy_dir = policy_dir.resolve(strict=True)
    manifest_path = policy_dir / "manifest.json"
    manifest = load_json(manifest_path)
    if (manifest.get("candidate") != "PM OS4.0.5.0 saved-output CFA policy overlay" or
            manifest.get("status") != "isolated_candidate_only_not_merged" or
            manifest.get("source") != "frozen303" or manifest.get("device") != PROFILE):
        raise RuntimeError("PM policy manifest identity/source is unexpected")
    expected_tuple = {
        "sensorType": 1, "sensorMode": 2, "rawType": 0,
        "width": 4096, "height": 3072, "savedOutputBayer": 2,
        "transform": "phase-shift",
    }
    if manifest.get("tuple") != expected_tuple:
        raise RuntimeError("PM policy manifest does not bind the exact mode2 XY→BGGR contract")
    validation = manifest.get("validation", {})
    if any(validation.get(key) is not False for key in (
            "pmNewShot", "oemCloudDiagnosticAccepted", "runtimeVerified", "imageVerified")):
        raise RuntimeError("PM overlay manifest must retain its unverified PM-local status")

    input_hashes = manifest.get("inputsSHA256")
    if not isinstance(input_hashes, dict) or set(input_hashes) != INPUT_PATHS:
        raise RuntimeError("PM policy manifest input list is incomplete or expanded")
    input_files: dict[str, Path] = {}
    frozen_profile = BASE_303 / "profiles" / PROFILE
    for relative, expected_sha in input_hashes.items():
        safe = helpers.checked_child(frozen_profile, relative)
        if not safe.is_file() or helpers.sha(safe) != expected_sha:
            raise RuntimeError(f"PM policy frozen303 input SHA mismatch: {relative}")
        input_files[relative] = safe

    expected_outputs = MODULE_OVERLAYS | {TEST_PATH}
    output_hashes = manifest.get("outputsSHA256")
    if not isinstance(output_hashes, dict) or set(output_hashes) != expected_outputs:
        raise RuntimeError(f"PM policy outputs must list exactly the two module files plus host test: {sorted(expected_outputs)}")
    module_files: dict[str, Path] = {}
    support_files: dict[str, Path] = {}
    for relative, expected_sha in output_hashes.items():
        source = helpers.checked_child(policy_dir, relative)
        if not source.is_file() or helpers.sha(source) != expected_sha:
            raise RuntimeError(f"PM policy output SHA mismatch: {relative}")
        (module_files if relative in MODULE_OVERLAYS else support_files)[relative] = source
    return manifest, manifest_path, input_files, {**module_files, **support_files}


def update_source_index(module: Path, original: list, baseline_module: Path,
                        baseline_receipt_path: Path, baseline_tree: str,
                        baseline_hashes: dict[str, str], manifest: dict, manifest_path: Path,
                        output_files: dict[str, Path], diagnostic: dict,
                        diagnostic_sha: str) -> dict:
    data = copy.deepcopy(original)
    entries = [row for row in data if row.get("name") == "profile-os4050-forward-port-300"]
    if len(entries) != 1:
        raise RuntimeError("Expected one historical Popsicle4050 source-scripts entry")
    profile = entries[0].get("profiles", {}).get(PROFILE)
    if not isinstance(profile, dict):
        raise RuntimeError("Historical Popsicle4050 source record is missing")
    original_profile = copy.deepcopy(profile)
    updated = []
    for relative in sorted(MODULE_OVERLAYS):
        rows = [row for row in profile.get("runtimeFiles", []) if row.get("path") == relative]
        source = output_files[relative]
        if len(rows) != 1 or rows[0].get("sha256") != baseline_hashes.get(relative):
            raise RuntimeError(f"Current P4050 runtimeFiles entry differs from selected base: {relative}")
        rows[0]["bytes"] = source.stat().st_size
        rows[0]["sha256"] = helpers.sha(source)
        updated.append({
            "path": relative, "baseSHA256": baseline_hashes[relative],
            "sha256": helpers.sha(source), "bytes": source.stat().st_size,
        })
    provenance = {
        "name": PROVENANCE_NAME,
        "versionCode": 304,
        "versionName": "0.304",
        "candidateNote": "Popsicle OS4.0.5.0 exact mode2 saved-output CFA candidate: original RAW favors RGGB; saved output uses XY→BGGR. One cross-device OEM cloud diagnostic passed; PM-local new capture is still required; motion-photo Gallery return is unresolved.",
        "profile": PROFILE,
        "baseCandidate": baseline_module.parent.name,
        "baseCandidatePath": str(baseline_module),
        "baseCandidateTreeSHA256": baseline_tree,
        "baseAssemblyReceiptPath": str(baseline_receipt_path),
        "baseAssemblyReceiptSHA256": helpers.sha(baseline_receipt_path),
        "base303ModulePath": str(BASE_303),
        "base303ModuleTreeSHA256": helpers.tree_hash(BASE_303),
        "overlayManifestPath": str(manifest_path),
        "overlayManifestSHA256": helpers.sha(manifest_path),
        "inputsSHA256": manifest["inputsSHA256"],
        "overrides": updated,
        "hostTestPath": str(next(p for name, p in output_files.items() if name == TEST_PATH)),
        "hostTestSHA256": manifest["outputsSHA256"][TEST_PATH],
        "pmDiagnosticReceiptPath": str(PM_DIAGNOSTIC),
        "pmDiagnosticReceiptSHA256": diagnostic_sha,
        "pmDiagnosticOutputSHA256": diagnostic["outputSHA256"],
        "oemCloudDiagnosticScope": "one PM-derived diagnostic copy processed by the 17 Pro OEM enhancement; not a PM installed-app new capture",
        "pmNewShot": False,
        "oemCloudDiagnosticAccepted": True,
        "runtimeVerified": False,
        "imageVerified": False,
        "physicalCfaVerified": False,
    }
    if any(row.get("name") == PROVENANCE_NAME for row in data):
        raise RuntimeError("304c PM provenance is already present in the selected base")
    data.append(provenance)
    helpers.atomic_text(module / SOURCE_INDEX, json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    result = load_json(module / SOURCE_INDEX)
    expected = copy.deepcopy(original)
    expected_profile = next(row for row in expected if row.get("name") == "profile-os4050-forward-port-300")["profiles"][PROFILE]
    for item in updated:
        row = next(row for row in expected_profile["runtimeFiles"] if row.get("path") == item["path"])
        row["bytes"], row["sha256"] = item["bytes"], item["sha256"]
    if result[:-1] != expected or result[-1] != provenance:
        raise RuntimeError("source-scripts.json changed beyond two P4050 runtime hashes and the 304c provenance row")
    result_profile = next(row for row in result[:-1] if row.get("name") == "profile-os4050-forward-port-300")["profiles"][PROFILE]
    for key in ("sourceProfile", "targetABI", "receipt", "auditStatus"):
        if result_profile.get(key) != original_profile.get(key):
            raise RuntimeError(f"Historical P4050 lineage field changed: {key}")
    return {"updatedRuntimeFiles": updated, "appended304cEntry": provenance}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", choices=("a", "b"), required=True,
                        help="explicitly select candidate304a or candidate304b as the module baseline")
    parser.add_argument("--policy-dir", type=Path, default=POLICY_DEFAULT)
    parser.add_argument("--apply", action="store_true", help="write candidate304c and its host assembly receipt")
    args = parser.parse_args()

    manifest, manifest_path, input_files, output_files = policy_inputs(args.policy_dir)
    diagnostic, diagnostic_sha = verify_pm_diagnostic()
    build, host, base_package, apk_check = verify_apk_and_host()
    base_build = load_json(helpers.BASE_BUILD)
    hashes_303 = helpers.verify_base_module(base_package, base_build)
    base_module, base_receipt_path, base_receipt, base_hashes, lineage_hashes = verify_base(args.base, hashes_303)
    base_tree = helpers.tree_hash(base_module)
    if not args.apply:
        print(json.dumps({
            "applyRequired": True, "baseChoice": args.base,
            "baseModule": str(base_module), "baseTreeSHA256": base_tree,
            "policyManifest": str(manifest_path), "policyManifestSHA256": helpers.sha(manifest_path),
            "pmDiagnosticReceiptSHA256": diagnostic_sha,
            "moduleOverlaySHA256": {name: helpers.sha(path) for name, path in output_files.items() if name in MODULE_OVERLAYS},
            "zipBuilt": False,
        }, ensure_ascii=False, indent=2))
        return

    for path in (CANDIDATE, MODULE, ASSEMBLY_RECEIPT):
        if path.exists() or path.is_symlink():
            raise RuntimeError(f"Refusing to overwrite existing 304c output: {path}")
    base_before = base_hashes
    base_tree_before = helpers.tree_hash(base_module)
    frozen303_before = hashes_303
    frozen303_tree_before = helpers.tree_hash(BASE_303)
    a_hashes_before = lineage_hashes if args.base == "b" else None
    a_tree_before = helpers.tree_hash(BASES["a"]) if args.base == "b" else None
    manifest_sha_before = helpers.sha(manifest_path)
    diagnostic_sha_before = helpers.sha(PM_DIAGNOSTIC)
    source_before = load_json(base_module / SOURCE_INDEX)
    base_json = load_json(base_module / PROFILE_JSON)
    if base_json != load_json(BASE_303 / PROFILE_JSON):
        raise RuntimeError("Selected base profile.json differs from frozen303; refusing to hide unreviewed metadata")
    for relative, source in input_files.items():
        module_path = base_module / PREF / relative
        if helpers.sha(module_path) != helpers.sha(source):
            raise RuntimeError(f"Selected base changed a manifest-bound PM input: {relative}")

    CANDIDATE.mkdir(parents=True)
    shutil.copytree(base_module, MODULE, copy_function=os.link)
    for relative in sorted(MODULE_OVERLAYS):
        helpers.atomic_copy(output_files[relative], MODULE / relative)

    props = helpers.finalizer.parse_props(MODULE / "module.prop")
    if (props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) != (
            "Leica camera", "0.304", "304", "酷安kobbin"):
        raise RuntimeError("Selected base module property identity/version mismatch")
    base_color = load_json(base_module / "profiles/pandora-os4050/profile.json")
    main_gain = base_color.get("m9MainGainFactors") or {}
    main_ae = (base_color.get("m9NominalAEStops") or {}).get("main")
    base_label = f"304{args.base}"
    props["description"] = (
        f"304测试版：17 Pro色彩明暗实验{base_label} + 17 PM4050主摄mode2 RGGB→BGGR CFA候选；"
        "PM本机复拍待验，实况返回未定位。"
    )
    helpers.atomic_text(MODULE / "module.prop", "\n".join(f"{key}={value}" for key, value in props.items()) + "\n")

    color_result = (
        f"17 Pro/Pandora OS4.0.5.0色彩明暗沿用{base_label}：主摄AWB R={main_gain.get('red')}、"
        f"B={main_gain.get('blue')}，名义AE {main_ae} EV。"
    )
    if args.base == "b":
        color_result += (
            "304b主摄IMG141016完整RAW/JPEG及保存通过；参考墙面差距从303约+0.25EV/ΔE10"
            "降至B约+0.04EV/ΔE1.36，地板仍约+0.91EV。构图与光照非严格配对，不代表全部场景一致。"
        )
    else:
        color_result += (
            "304a主摄完整RAW/JPEG及保存通过但仍偏亮且有色差；304b的墙面/地板指标是单独对照，"
            "不代表本A基线效果。构图与光照非严格配对，不代表全部场景一致。"
        )
    readme = f"""# Leica camera 0.304 颜色与 CFA 实验版

作者：酷安kobbin。

{color_result}17 Pro长焦IMG141059完整RAW保存验证已通过，具体范围见独立记录；不据此宣称全部镜头与场景一致。

17 PM/Popsicle OS4.0.5.0仅增加主摄 sensorType=1、sensorMode=2、rawType=0、4096×3072 的保存输出 CFA 合同：原始 RAW 参考 RGGB，经 XY→BGGR。单次跨机诊断副本已通过17 Pro原厂增强检查；根记录确认红色店招恢复、云层/楼体黄污染消除。诊断输入并非 PM 安装后新拍，PM仍需本机复拍。policy manifest保留原始PM本机新拍、runtime和image未验证标志；跨机云诊断通过由独立收据记录。

小米17/Pudding实况照片返回相册卡住的问题仍未定位，本候选不宣称修复。其他机型未因此扩展验收。本轮记录见 RELEASE_0304_COLOR_PM_CFA_20261025.md。测试脚本只用于host检查，不包含在module。
"""
    helpers.atomic_text(MODULE / "README.md", readme)

    source_delta = update_source_index(
        MODULE, source_before, base_module, base_receipt_path, base_tree,
        base_before, manifest, manifest_path, output_files, diagnostic, diagnostic_sha,
    )
    controls_before = helpers.sha(MODULE / "controls.zip")
    helpers.finalizer.write_controls(MODULE, lite=False)
    if helpers.sha(MODULE / "controls.zip") != controls_before:
        raise RuntimeError("controls.zip changed although no root shell script changed")
    helpers.finalizer.seal(MODULE)

    shell_files = sorted(MODULE.glob("*.sh"))
    for path in shell_files:
        helpers.finalizer.run(["sh", "-n", path])
    js_files = sorted(MODULE.rglob("*.js"))
    for path in js_files:
        helpers.finalizer.run(["node", "--check", path])
    host_test = output_files[TEST_PATH]
    helpers.finalizer.run(["node", "--check", host_test])
    contract_test_output = helpers.finalizer.run(["node", host_test]).strip()
    contract_test = json.loads(contract_test_output)
    if contract_test.get("result") != "PASS" or contract_test.get("exactMode2Hit") is not True:
        raise RuntimeError("PM mode2 host contract test did not pass")
    for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
        helpers.verify_index(MODULE, index)
    helpers.verify_runtime_signature(MODULE)
    helpers.verify_controls(MODULE)
    p_check = helpers.finalizer.run([
        helpers.finalizer.JAVA, "-cp", helpers.APK.parent / "classes",
        "com.kobbin.leicaflavor.P", "--check", MODULE,
    ]).strip()

    candidate_hashes = helpers.hashes(MODULE)
    changed = changed_paths(base_before, candidate_hashes)
    allowed = {
        ".guard-proof", "README.md", "install.sha256", "module.prop", "runtime.sha256",
        SOURCE_INDEX, RAW_PATH, COVERAGE_PATH,
    }
    if set(candidate_hashes) != set(base_before) or changed != allowed:
        raise RuntimeError(f"304c module delta exceeded the two-file Popsicle overlay/metadata: {sorted(changed ^ allowed)}")
    if any(name.startswith("profiles/") and name not in MODULE_OVERLAYS
           for name in changed):
        raise RuntimeError("304c changed a profile file outside Popsicle4050 raw-cfa.js and cfa-coverage.json")
    if candidate_hashes.get(PROFILE_JSON) != base_before.get(PROFILE_JSON):
        raise RuntimeError("304c changed Popsicle4050 profile.json")
    for relative in MODULE_OVERLAYS:
        if (candidate_hashes.get(relative) != manifest["outputsSHA256"].get(relative) or
                candidate_hashes.get(relative) != helpers.sha(output_files[relative])):
            raise RuntimeError(f"304c overlay file does not match the manifest: {relative}")
    if candidate_hashes.get("diagnostics.sh") != frozen303_before.get("diagnostics.sh"):
        raise RuntimeError("304c diagnostics.sh differs from frozen303")
    if candidate_hashes.get(helpers.NEW_APK_NAME) != helpers.sha(helpers.APK):
        raise RuntimeError("304c changed the shared signed APK304")
    if candidate_hashes.get("controls.zip") != base_before.get("controls.zip"):
        raise RuntimeError("304c changed controls.zip")
    if any((base_module / name).stat().st_ino != (MODULE / name).stat().st_ino
           for name in set(base_before) - changed - {"controls.zip"}):
        raise RuntimeError("An unchanged 304c file is not hardlinked from the selected base")
    if any((base_module / name).stat().st_ino == (MODULE / name).stat().st_ino
           for name in changed if name in base_before and name in candidate_hashes):
        raise RuntimeError("A changed 304c file still aliases the selected base")

    hashes_303 = helpers.hashes(BASE_303)
    changed_base_303 = changed_paths(hashes_303, base_before)
    changed_303_c = changed_paths(hashes_303, candidate_hashes)
    if changed_303_c != changed_base_303 | changed:
        raise RuntimeError("304c full delta does not equal frozen303→base plus selected-base→304c")
    if helpers.hashes(base_module) != base_before or helpers.tree_hash(base_module) != base_tree_before:
        raise RuntimeError("Selected frozen 304a/304b baseline changed during assembly")
    if args.base == "b" and (
            helpers.hashes(BASES["a"]) != a_hashes_before or
            helpers.tree_hash(BASES["a"]) != a_tree_before):
        raise RuntimeError("Frozen candidate304a changed during 304c assembly")
    if helpers.hashes(BASE_303) != frozen303_before or helpers.tree_hash(BASE_303) != frozen303_tree_before:
        raise RuntimeError("Frozen303 changed during 304c assembly")
    if helpers.sha(manifest_path) != manifest_sha_before or helpers.sha(PM_DIAGNOSTIC) != diagnostic_sha_before:
        raise RuntimeError("PM manifest or separate diagnostic receipt changed during assembly")
    if helpers.sha(PM_DIAGNOSTIC_OUTPUT) != diagnostic["outputSHA256"]:
        raise RuntimeError("PM diagnostic output changed during assembly")

    module_props = helpers.finalizer.parse_props(MODULE / "module.prop")
    if (module_props.get("name"), module_props.get("version"), module_props.get("versionCode"),
            module_props.get("author")) != ("Leica camera", "0.304", "304", "酷安kobbin"):
        raise RuntimeError("304c module identity/version changed")
    receipt = {
        "status": "PASS_HOST_ONLY",
        "versionCode": 304, "versionName": "0.304",
        "candidateModule": str(MODULE), "candidateModuleTreeSHA256": helpers.tree_hash(MODULE),
        "baseChoice": args.base, "baseModule": str(base_module), "baseModuleTreeSHA256": base_tree,
        "baseAssemblyReceipt": str(base_receipt_path), "baseAssemblyReceiptSHA256": helpers.sha(base_receipt_path),
        "base303Module": str(BASE_303), "base303ModuleTreeSHA256": frozen303_tree_before,
        "base304ModuleChangedFiles": delta_rows(
            BASE_303 if args.base == "a" else BASES["a"], base_module,
            lineage_hashes, base_before),
        "changedModuleFiles": delta_rows(base_module, MODULE, base_before, candidate_hashes),
        "changedModuleFilesVs303": delta_rows(BASE_303, MODULE, hashes_303, candidate_hashes),
        "changedModulePaths": sorted(changed),
        "fullDeltaCompositionWith303Verified": True,
        "signedAPK304": str(helpers.APK), "signedAPK304SHA256": helpers.sha(helpers.APK),
        "build304ReceiptSHA256": helpers.sha(helpers.BUILD_RECEIPT),
        "host304ValidationSHA256": helpers.sha(helpers.HOST_VALIDATION),
        "policyManifest": str(manifest_path), "policyManifestSHA256": manifest_sha_before,
        "policyInputsSHA256": manifest["inputsSHA256"],
        "policyOutputsSHA256": manifest["outputsSHA256"],
        "policyValidationAtGeneration": manifest["validation"],
        "policyTuple": manifest["tuple"],
        "pmDiagnosticReceipt": str(PM_DIAGNOSTIC), "pmDiagnosticReceiptSHA256": diagnostic_sha,
        "pmDiagnosticOutputSHA256": diagnostic["outputSHA256"],
        "pmDiagnosticOnlyNotNewCaptureAcceptance": diagnostic["newCaptureAcceptance"] is False,
        "oemCloudDiagnosticAccepted": True,
        "oemCloudDiagnosticScope": "one PM-derived diagnostic copy processed by 17 Pro OEM enhancement; not PM installed-app new capture",
        "pmNewShotAccepted": False,
        "runtimeVerified": False,
        "imageVerified": False,
        "manifestPmLocalValidationUnverified": True,
        "sourceScriptsDelta": source_delta,
        "pmHostContractTest": contract_test,
        "runtimeIndexSHA256": helpers.sha(MODULE / "runtime.sha256"),
        "installIndexSHA256": helpers.sha(MODULE / "install.sha256"),
        "payloadIndexSHA256": helpers.sha(MODULE / "payload.sha256"),
        "runtimeIndexEntries": len(helpers.verify_index(MODULE, "runtime.sha256")),
        "installIndexEntries": len(helpers.verify_index(MODULE, "install.sha256")),
        "payloadIndexEntries": len(helpers.verify_index(MODULE, "payload.sha256")),
        "runtimeSignatureVerified": True, "controlsZipVerified": True,
        "controlsZipByteIdenticalToBase": True,
        "shellSyntaxFiles": len(shell_files), "javascriptSyntaxFiles": len(js_files),
        "pCheck": p_check, "pCheckSucceeded": True,
        "diagnosticsByteIdenticalTo303": True,
        "otherProfilesByteIdenticalToBase": True,
        "profileJsonUnchanged": True, "apk304Unchanged": True,
        "phoneAccessed": False, "deviceVerified": False, "zipBuilt": False,
        "motionPhotoGalleryReturnFixed": False,
        "motionPhotoGalleryReturnStatus": "Unlocated; this candidate makes no fix claim.",
    }
    helpers.finalizer.atomic_write(
        ASSEMBLY_RECEIPT,
        (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
