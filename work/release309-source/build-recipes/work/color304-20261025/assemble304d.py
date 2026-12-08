#!/usr/bin/env python3
"""Prepare a host-only 304d module from frozen candidate304c and a guarded overlay."""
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
SPEC = importlib.util.spec_from_file_location("assemble304_helpers_for_d", TASK / "assemble304.py")
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Cannot import the existing 304 assembly helpers")
helpers = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helpers)

BASE_303 = helpers.BASE
BASE_300 = ROOT / "work/legacy300-20261024/candidate300/module"
BASE_C = TASK / "candidate304c/module"
RECEIPT_C = TASK / "assembly-receipt-304c.json"
BASE_B = TASK / "candidate304b/module"
RECEIPT_B = TASK / "assembly-receipt-304b.json"
POLICY = TASK / "policy-all-devices"
MANIFEST_PATH = POLICY / "manifest.json"
AUDIT_PATH = TASK / "color-all-devices-audit304.json"
POLICY_GENERATOR = TASK / "prepare_color_all304.py"
POLICY_GENERATOR_SHA256 = "2002348e52c364236d000c3b55247802fb754d7ad7ceeff92aa65bd4956a85aa"
CANDIDATE = TASK / "candidate304d"
MODULE = CANDIDATE / "module"
ASSEMBLY_RECEIPT = TASK / "assembly-receipt-304d.json"
SOURCE_INDEX = "source-scripts.json"
HISTORICAL_SOURCE = "profile-os4050-forward-port-300"
FINAL_SOURCE = "color304-all-devices"
HISTORICAL_300_NATIVE_PATHS = {
    f"profiles/{profile}/scripts/native.js"
    for profile in ("pudding-os4050", "popsicle-os4050")
}
PROFILES = ("pudding-os4050", "popsicle-os4050", "myron-os4040")
FILES_PER_PROFILE = ("payload-extra.tar", "scripts/native.js", "profile.json")
OUTPUT_PATHS = {
    f"profiles/{profile}/{relative}"
    for profile in PROFILES
    for relative in FILES_PER_PROFILE
}
PANDORA_PROFILE = "profiles/pandora-os4050"
PM_CFA_PATHS = {
    "profiles/popsicle-os4050/scripts/raw-cfa.js",
    "profiles/popsicle-os4050/cfa-coverage.json",
}
MODULE_METADATA_PATHS = {
    ".guard-proof", "README.md", "install.sha256", "module.prop", "runtime.sha256",
    SOURCE_INDEX,
}
ALLOWED_DELTA = OUTPUT_PATHS | MODULE_METADATA_PATHS
EXPECTED_APPLY_SEMANTICS = (
    "replace only the nine listed module-relative paths with overlay bytes after verifying "
    "their listed frozen303 source hashes; leave all other paths unchanged"
)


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


def verify_receipt_delta(receipt: dict, before: dict[str, str], after: dict[str, str], label: str,
                         rows_key: str, paths_key: str | None) -> None:
    rows = receipt.get(rows_key, [])
    by_path = {row.get("path"): row for row in rows}
    actual = changed_paths(before, after)
    if len(by_path) != len(rows) or set(by_path) != actual:
        raise RuntimeError(f"{label} delta does not match its assembly receipt")
    if paths_key is not None and set(receipt.get(paths_key, [])) != actual:
        raise RuntimeError(f"{label} changed paths do not match its assembly receipt")
    for name, row in by_path.items():
        if row.get("beforeSHA256") != before.get(name) or row.get("afterSHA256") != after.get(name):
            raise RuntimeError(f"{label} receipt hash mismatch: {name}")


def exact_output_paths() -> set[str]:
    return OUTPUT_PATHS


def verify_policy() -> tuple[dict, dict[str, Path], dict[str, Path], str, str]:
    manifest = load_json(MANIFEST_PATH)
    if (manifest.get("schema") != "color304-all-devices-policy-overlay/v1" or
            manifest.get("name") != "304-all-supported-device-offline-color-experiment" or
            manifest.get("base") != BASE_303.relative_to(ROOT).as_posix() or
            manifest.get("targetProfiles") != list(PROFILES)):
        raise RuntimeError("All-device policy manifest identity/base/targets mismatch")
    overlay_root = helpers.checked_child(ROOT, str(manifest.get("outputOverlayRoot", "")))
    if overlay_root != (POLICY / "overlay").resolve() or overlay_root.is_symlink() or not overlay_root.is_dir():
        raise RuntimeError("All-device policy overlay root is unexpected")

    source_audit = manifest.get("sourceAudit", {})
    if (source_audit.get("path") != AUDIT_PATH.relative_to(ROOT).as_posix() or
            source_audit.get("hostOnly") is not True):
        raise RuntimeError("All-device policy source audit path/status mismatch")
    audit_path = helpers.checked_child(ROOT, source_audit["path"])
    audit_sha = helpers.sha(audit_path)
    if audit_sha != source_audit.get("sha256"):
        raise RuntimeError("All-device policy source audit SHA mismatch")
    audit = load_json(audit_path)
    if (audit.get("schema") != "color-all-devices-audit304/v2" or
            audit.get("scope", {}).get("phoneAccessed") is not False or
            audit.get("scope", {}).get("productionCandidateChanged") is not False or
            audit.get("scope", {}).get("moduleAssembled") is not False or
            audit.get("scope", {}).get("zipBuilt") is not False):
        raise RuntimeError("Source audit does not attest the reviewed host-only scope")

    input_hashes = manifest.get("sourceInputsSHA256")
    expected_inputs = {
        profile: {f"profiles/{profile}/{relative}" for relative in FILES_PER_PROFILE}
        for profile in PROFILES
    }
    if not isinstance(input_hashes, dict) or set(input_hashes) != set(PROFILES):
        raise RuntimeError("All-device policy source inputs are incomplete or expanded")
    input_files: dict[str, Path] = {}
    for profile in PROFILES:
        rows = input_hashes[profile]
        if not isinstance(rows, dict) or set(rows) != expected_inputs[profile]:
            raise RuntimeError(f"All-device source input list is not exact for {profile}")
        for relative, expected_sha in rows.items():
            source = helpers.checked_child(BASE_303, relative)
            base_c = helpers.checked_child(BASE_C, relative)
            if (not source.is_file() or not base_c.is_file() or
                    helpers.sha(source) != expected_sha or helpers.sha(base_c) != expected_sha):
                raise RuntimeError(f"Policy source input differs from frozen303/candidate304c: {relative}")
            input_files[relative] = source

    output_hashes = manifest.get("outputsSHA256")
    if not isinstance(output_hashes, dict) or set(output_hashes) != exact_output_paths():
        raise RuntimeError(f"All-device policy must enumerate exactly nine profile files: {sorted(exact_output_paths())}")
    output_files: dict[str, Path] = {}
    for relative, expected_sha in output_hashes.items():
        source = helpers.checked_child(overlay_root, relative)
        if not source.is_file() or helpers.sha(source) != expected_sha:
            raise RuntimeError(f"All-device overlay output SHA/path mismatch: {relative}")
        output_files[relative] = source

    guard = manifest.get("manifestGuard", {})
    if (guard.get("baseModule") != manifest["base"] or
            guard.get("sourceAuditSHA256") != audit_sha or
            guard.get("targets") != manifest["targetProfiles"] or
            guard.get("sourceInputsSHA256") != input_hashes or
            guard.get("outputsSHA256") != output_hashes or
            guard.get("applySemantics") != EXPECTED_APPLY_SEMANTICS):
        raise RuntimeError("All-device manifestGuard does not bind the exact input/output maps and apply semantics")

    params = manifest.get("parameters", {})
    main, tele, native = params.get("main", {}), params.get("tele", {}), params.get("native", {})
    if (main.get("awbModule"), main.get("awbMode"), main.get("feature"),
            main.get("awbFactors"), main.get("aecModule"), main.get("aecFeature"),
            main.get("nominalAEStops")) != (22, 1, 7, {"R": 0.95, "B": 1.10}, 550, 7, -0.55):
        raise RuntimeError("Manifest main policy differs from the reviewed shared WB/main-AE experiment")
    if (tele.get("awbModule"), tele.get("awbMode"), tele.get("feature"),
            tele.get("awbFactors"), tele.get("teleAEStops"), tele.get("teleAEC")) != (
            22, 4, 7, {"R": 0.95, "B": 1.05}, None,
            "unchanged original; no M9 EV leaf inferred or added"):
        raise RuntimeError("Manifest tele policy differs from the reviewed curve-only experiment")
    if (native.get("function"), native.get("M3UltraAndCCUnchanged"),
            params.get("CFA")) != ("keep_m9_ltm", True, "unchanged per device and lens contract"):
        raise RuntimeError("Manifest native/CFA scope differs from the reviewed profile-bound change")

    scope = manifest.get("scopeAssertions", {})
    required_scope = {
        "frozen303InputsOnly": True, "pandoraAndOtherProfilesUnchanged": True,
        "noCFAOrRawPixelChanges": True, "noTeleAECChanges": True,
        "noPhoneAccess": True, "noAssemblyOrPackage": True,
    }
    if scope != required_scope:
        raise RuntimeError("All-device scope assertions are incomplete or changed")
    generation = manifest.get("generation", {})
    if generation != {
        "overlayGenerated": True, "preparedOnly": True, "moduleAssembled": False,
        "zipBuilt": False, "phoneAccessed": False,
    }:
        raise RuntimeError("All-device overlay is not marked prepared-only")

    host = manifest.get("hostChecks", {})
    if (host.get("predicateCases") != 660 or
            host.get("oldAndNewCFunctionsCompiledAndCompared") is not True or
            host.get("changedTuplesOnly") != [[7, 1, 4], [7, 1, 6]] or
            host.get("newFunctionReturnsZeroForAllDomainCases") is not True or
            host.get("nodeSyntaxCheckedForAllSixSourceAndOverlayScripts") is not True):
        raise RuntimeError("All-device native/syntax host checks are not recorded as passing")

    profile_rows = manifest.get("profiles", {})
    if set(profile_rows) != set(PROFILES):
        raise RuntimeError("All-device manifest profile results are incomplete")
    for profile in PROFILES:
        result = profile_rows[profile]
        if (result.get("inputSHA256") != input_hashes[profile] or
                result.get("outputSHA256") != {
                    relative: output_hashes[relative] for relative in expected_inputs[profile]
                } or result.get("metadataDelta", {}).get("preservedAllOtherProfileFields") is not True or
                result.get("metadataDelta", {}).get("verificationFlags") != {
                    "deviceTested": False, "runtimeTested": False,
                    "runtimeVerified": False, "imageVerified": False,
                } or result.get("tarDelta", {}).get("memberSetUnchanged") is not True or
                result.get("tarDelta", {}).get("memberMetadataUnchanged") is not True or
                result.get("tarDelta", {}).get("changedMemberCount") != 6 or
                result.get("nativeDelta", {}).get("sourceGuardAbiRegistryAndAllOtherCBytesUnchanged") is not True or
                result.get("nativeDelta", {}).get("allOtherJavaScriptBytesUnchanged") is not True):
            raise RuntimeError(f"Manifest profile binding/claims are incomplete: {profile}")

    return manifest, input_files, output_files, helpers.sha(MANIFEST_PATH), audit_sha


def verify_base_c(hashes_303: dict[str, str], base_b_hashes: dict[str, str]) -> tuple[dict, dict[str, str], str]:
    receipt = load_json(RECEIPT_C)
    module_hashes = helpers.hashes(BASE_C)
    if (receipt.get("status") != "PASS_HOST_ONLY" or
            (receipt.get("versionCode"), receipt.get("versionName")) != (304, "0.304") or
            Path(str(receipt.get("candidateModule", ""))).resolve() != BASE_C.resolve() or
            receipt.get("candidateModuleTreeSHA256") != helpers.tree_hash(BASE_C) or
            receipt.get("baseChoice") != "b" or
            Path(str(receipt.get("baseModule", ""))).resolve() != BASE_B.resolve() or
            receipt.get("zipBuilt") is not False or receipt.get("phoneAccessed") is not False):
        raise RuntimeError("Frozen candidate304c is not a passing host-only 0.304 assembly")
    if (Path(str(receipt.get("base303Module", ""))).resolve() != BASE_303.resolve() or
            receipt.get("base303ModuleTreeSHA256") != helpers.tree_hash(BASE_303) or
            receipt.get("baseAssemblyReceiptSHA256") != helpers.sha(RECEIPT_B) or
            receipt.get("baseModuleTreeSHA256") != helpers.tree_hash(BASE_B)):
        raise RuntimeError("Candidate304c receipt does not bind frozen303 and candidate304b")
    verify_receipt_delta(receipt, base_b_hashes, module_hashes, "candidate304c-vs304b",
                         "changedModuleFiles", "changedModulePaths")
    verify_receipt_delta(receipt, hashes_303, module_hashes, "candidate304c-vs303",
                         "changedModuleFilesVs303", None)
    if receipt.get("fullDeltaCompositionWith303Verified") is not True:
        raise RuntimeError("Candidate304c receipt does not attest its 303 lineage")
    if (module_hashes.get(helpers.NEW_APK_NAME) != helpers.sha(helpers.APK) or
            module_hashes.get("diagnostics.sh") != hashes_303.get("diagnostics.sh")):
        raise RuntimeError("Candidate304c APK/diagnostics differ from the reviewed shared inputs")

    pm_outputs = receipt.get("policyOutputsSHA256", {})
    for relative in PM_CFA_PATHS:
        if (module_hashes.get(relative) != pm_outputs.get(relative) or
                module_hashes.get(relative) == hashes_303.get(relative)):
            raise RuntimeError(f"Candidate304c is missing its separate PM CFA candidate file: {relative}")
    index_rows = load_json(BASE_C / SOURCE_INDEX)
    pm_rows = [row for row in index_rows if row.get("name") == "color304-pm-mode2-cfa-candidate"]
    if (len(pm_rows) != 1 or pm_rows[0].get("pmNewShot") is not False or
            pm_rows[0].get("runtimeVerified") is not False or
            pm_rows[0].get("oemCloudDiagnosticAccepted") is not True):
        raise RuntimeError("Candidate304c PM provenance is missing or overstates device validation")
    return receipt, module_hashes, helpers.tree_hash(BASE_C)


def update_source_index(module: Path, original: list, hashes_303: dict[str, str],
                        base_c_hashes: dict[str, str], manifest: dict,
                        manifest_sha: str, audit_sha: str, output_files: dict[str, Path],
                        base_c_tree: str) -> dict:
    data = copy.deepcopy(original)
    historical = [row for row in data if row.get("name") == HISTORICAL_SOURCE]
    if len(historical) != 1:
        raise RuntimeError("Expected one historical profile-os4050-forward-port-300 source entry")
    historical_profiles = historical[0].get("profiles", {})
    updated_rows = []
    native_300_lineage = []
    for profile in ("pudding-os4050", "popsicle-os4050"):
        profile_data = historical_profiles.get(profile)
        if not isinstance(profile_data, dict):
            raise RuntimeError(f"Historical 300 source entry lacks {profile}")
        for relative in FILES_PER_PROFILE:
            path = f"profiles/{profile}/{relative}"
            rows = [row for row in profile_data.get("runtimeFiles", []) if row.get("path") == path]
            if len(rows) != 1 or base_c_hashes.get(path) != hashes_303.get(path):
                raise RuntimeError(f"Historical 300 runtime file does not match the frozen303/C baseline: {path}")
            source = output_files[path]
            old_bytes = rows[0].get("bytes")
            if path in HISTORICAL_300_NATIVE_PATHS:
                original_300 = helpers.checked_child(BASE_300, path)
                original_300_sha = helpers.sha(original_300) if original_300.is_file() else None
                if (not original_300.is_file() or original_300.is_symlink() or
                        rows[0].get("sha256") != original_300_sha or
                        old_bytes != original_300.stat().st_size):
                    raise RuntimeError(f"Historical native row is not the exact frozen300 source for this one allowed path: {path}")
                native_300_lineage.append({
                    "profile": profile,
                    "path": path,
                    "original300Module": str(BASE_300),
                    "original300SHA256": original_300_sha,
                    "original300Bytes": original_300.stat().st_size,
                    "inherited302Frozen303SHA256": hashes_303[path],
                    "inherited302Frozen303Bytes": (BASE_303 / path).stat().st_size,
                    "candidate304cInputSHA256": base_c_hashes[path],
                    "candidate304cInputBytes": (BASE_C / path).stat().st_size,
                    "finalOutputSHA256": helpers.sha(source),
                    "finalOutputBytes": source.stat().st_size,
                    "lineageNote": "Original 300 runtime row retained for provenance; current 303/C input includes the preserved 302 Final caller fix.",
                })
            elif (rows[0].get("sha256") != hashes_303.get(path) or
                    old_bytes != (BASE_303 / path).stat().st_size):
                raise RuntimeError(f"Historical 300 non-native runtime row differs from frozen303: {path}")
            rows[0]["bytes"] = source.stat().st_size
            rows[0]["sha256"] = helpers.sha(source)
            updated_rows.append({
                "profile": profile,
                "path": path, "base303SHA256": hashes_303[path],
                "base304cSHA256": base_c_hashes[path],
                "sha256": helpers.sha(source), "bytes": source.stat().st_size,
            })

    supersedes = []
    for profile in PROFILES:
        for relative in FILES_PER_PROFILE:
            path = f"profiles/{profile}/{relative}"
            source = output_files[path]
            supersedes.append({
                "profile": profile, "path": path,
                "base303SHA256": hashes_303[path],
                "base304cSHA256": base_c_hashes[path],
                "sha256": helpers.sha(source), "bytes": source.stat().st_size,
            })
    provenance = {
        "name": FINAL_SOURCE,
        "versionCode": 304,
        "versionName": "0.304",
        "candidateNote": "Four-profile M9 WB/main-AE compensation experiment; Pandora captures were validated during 304A/B, Pudding/Popsicle/Myron changes remain offline; PM mode2 CFA is a separate cross-device diagnostic candidate, not a PM new capture; motion-photo Gallery return remains unresolved.",
        "baseCandidate": "candidate304c",
        "baseCandidatePath": str(BASE_C),
        "baseCandidateTreeSHA256": base_c_tree,
        "baseAssemblyReceiptPath": str(RECEIPT_C),
        "baseAssemblyReceiptSHA256": helpers.sha(RECEIPT_C),
        "base303ModulePath": str(BASE_303),
        "base303ModuleTreeSHA256": helpers.tree_hash(BASE_303),
        "overlayManifestPath": str(MANIFEST_PATH),
        "overlayManifestSHA256": manifest_sha,
        "sourceAuditPath": str(AUDIT_PATH),
        "sourceAuditSHA256": audit_sha,
        "policyGeneratorPath": str(POLICY_GENERATOR),
        "policyGeneratorSHA256": POLICY_GENERATOR_SHA256,
        "targets": list(PROFILES),
        "parameters": manifest["parameters"],
        "supersedesRuntimeFiles": supersedes,
        "historical300RuntimeFilesUpdated": updated_rows,
        "native300LineageReconciled": native_300_lineage,
        "myronHistorical280SourcePreserved": True,
        "finalCaller302HistoryPreserved": True,
        "pandoraProfileUnchanged": True,
        "pmCfaCandidatePreserved": True,
        "pandoraFreshM9CaptureScope": "candidate304a/304b main and tele saves; this 304d assembly is host-only",
        "otherThreeProfilesOfflineOnly": True,
        "pmCrossDeviceDiagnosticAccepted": True,
        "pmNewShotAccepted": False,
        "runtimeVerified": False,
        "imageVerified": False,
        "motionPhotoGalleryReturnFixed": False,
    }
    if any(row.get("name") == FINAL_SOURCE for row in data):
        raise RuntimeError("Final all-device provenance entry already exists in candidate304c")
    data.append(provenance)
    helpers.atomic_text(module / SOURCE_INDEX, json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    result = load_json(module / SOURCE_INDEX)
    expected = copy.deepcopy(original)
    expected_profiles = next(row for row in expected if row.get("name") == HISTORICAL_SOURCE)["profiles"]
    for update in updated_rows:
        row = next(row for row in expected_profiles[update["profile"]]["runtimeFiles"]
                   if row.get("path") == update["path"])
        row["bytes"], row["sha256"] = update["bytes"], update["sha256"]
    if result[:-1] != expected or result[-1] != provenance:
        raise RuntimeError("source-scripts.json changed beyond six historical hashes and the final 304 entry")
    if not any(row.get("name") == "native-harbo-private-json-split-280" for row in result[:-1]):
        raise RuntimeError("Historical Myron 280 source record was lost")
    if not any(row.get("name") == "final-caller-route-302" for row in result[:-1]):
        raise RuntimeError("Historical 302 caller record was lost")
    return {"historical300RuntimeFilesUpdated": updated_rows,
            "native300LineageReconciled": native_300_lineage,
            "appended304dEntry": provenance}


def make_readme() -> str:
    return """# Leica camera 0.304 四机 M9 色彩实验版

作者：酷安kobbin。

四个最新固件 profile 的主摄 M9 共用 AWB R0.95/B1.10 与 module 550 主摄 AEC 名义 −0.55 EV 实验。它不是逐机传感器标定或全场景色彩验收。17 Pro/Pandora 的主摄和实际长焦保存回归已在304A/B阶段完成；本次 Pudding、Popsicle、Myron 参数只做离线适配，尚无对应新拍验收。

Pudding/Popsicle/Myron 的长焦 M9 保留各自原厂AWB曲线，对原有CCT节点逐值应用 R0.95/B1.05乘法补偿，保持曲线形状。官方数据没有可用的 M9 module 550 长焦曝光叶，因此长焦AEC与module 514/515保持原样；不从Pandora导入长焦AEC。Pandora原有304B长焦策略保持不变。

17 PM/Popsicle OS4.0.5.0的主摄 mode2 CFA候选保留为精确 `sensor1/mode2/raw0/4096×3072` RGGB→BGGR XY合同。颜色恢复证据来自PM303原片的派生诊断图在17Pro上的一次原厂增强，不是PM本机新拍或安装后验证；PM仍待本机复拍。

原报告的普通实况照片进入相册后返回卡住的问题仍未定位；17 Pro/Pandora在303实测中未复现，本版没有相关改动，也不宣称已修复。模块与封签完成主机校验不等于本版在四台设备上实拍通过。
"""


def verify_inputs_and_baselines() -> tuple[dict, dict[str, str], dict, dict[str, str], str]:
    build, host, base_package, apk_check = helpers.verify_apk_inputs()
    base_build = load_json(helpers.BASE_BUILD)
    hashes_303 = helpers.verify_base_module(base_package, base_build)
    manifest, input_files, output_files, manifest_sha, audit_sha = verify_policy()
    _receipt_c, hashes_c, tree_c = verify_base_c(hashes_303, helpers.hashes(BASE_B))
    if (not POLICY_GENERATOR.is_file() or POLICY_GENERATOR.is_symlink() or
            helpers.sha(POLICY_GENERATOR) != POLICY_GENERATOR_SHA256):
        raise RuntimeError("Frozen all-device policy generator SHA mismatch")
    tree_303 = helpers.tree_hash(BASE_303)
    tree_b = helpers.tree_hash(BASE_B)
    for relative, source in output_files.items():
        if helpers.sha(source) != manifest["outputsSHA256"][relative]:
            raise RuntimeError(f"Policy output changed during preflight: {relative}")
    if (helpers.hashes(BASE_303) != hashes_303 or helpers.tree_hash(BASE_303) != tree_303 or
            helpers.tree_hash(BASE_B) != tree_b or helpers.tree_hash(BASE_C) != tree_c):
        raise RuntimeError("Frozen 303/304c input changed during preflight")
    if helpers.sha(helpers.APK) != apk_check.get("sha256") or build.get("versionName") != "0.304":
        raise RuntimeError("Validated APK304 changed during preflight")
    return manifest, input_files, output_files, hashes_303, tree_c


def assemble(apply: bool) -> dict:
    if CANDIDATE.exists() or CANDIDATE.is_symlink() or ASSEMBLY_RECEIPT.exists() or ASSEMBLY_RECEIPT.is_symlink():
        raise RuntimeError("Refusing to overwrite an existing candidate304d or receipt")
    manifest, input_files, output_files, hashes_303, tree_c = verify_inputs_and_baselines()
    hashes_c = helpers.hashes(BASE_C)
    input_before = {
        "base303TreeSHA256": helpers.tree_hash(BASE_303),
        "base304cTreeSHA256": tree_c,
        "base304cAssemblyReceiptSHA256": helpers.sha(RECEIPT_C),
        "policyManifestSHA256": helpers.sha(MANIFEST_PATH),
        "sourceAuditSHA256": helpers.sha(AUDIT_PATH),
        "policyGeneratorSHA256": helpers.sha(POLICY_GENERATOR),
        "apk304SHA256": helpers.sha(helpers.APK),
        "candidate304bModuleTreeSHA256": helpers.tree_hash(BASE_B),
    }
    if not apply:
        return {
            "applyRequired": True,
            "baseCandidateModule": str(BASE_C),
            "baseCandidateTreeSHA256": tree_c,
            "policyManifest": str(MANIFEST_PATH),
            "policyManifestSHA256": input_before["policyManifestSHA256"],
            "targetCount": len(PROFILES),
            "outputFileCount": len(output_files),
            "expectedChangedModulePaths": sorted(ALLOWED_DELTA),
            "zipBuilt": False,
            "phoneAccessed": False,
        }

    stage = TASK / f".candidate304d-stage-{os.getpid()}"
    if stage.exists() or stage.is_symlink():
        raise RuntimeError(f"Refusing to overwrite staging path: {stage}")
    stage_created = False
    committed = False
    try:
        stage.mkdir()
        stage_created = True
        module = stage / "module"
        shutil.copytree(BASE_C, module, copy_function=os.link)
        for relative in sorted(OUTPUT_PATHS):
            helpers.atomic_copy(output_files[relative], helpers.checked_child(module, relative))

        source_before = load_json(BASE_C / SOURCE_INDEX)
        source_delta = update_source_index(
            module, source_before, hashes_303, hashes_c, manifest,
            input_before["policyManifestSHA256"], input_before["sourceAuditSHA256"],
            output_files, tree_c,
        )
        props_path = module / "module.prop"
        props = helpers.finalizer.parse_props(props_path)
        if (props.get("id"), props.get("name"), props.get("version"),
                props.get("versionCode"), props.get("author")) != (
                "leica_camera_nezha28", "Leica camera", "0.304", "304", "酷安kobbin"):
            raise RuntimeError("Candidate304c module identity/version mismatch")
        props["description"] = (
            "304测试版：四机M9主摄WB/名义AE实验；三机长焦WB曲线实验；"
            "PM mode2 CFA待本机复拍；动图返回未修。"
        )
        helpers.atomic_text(props_path, "\n".join(f"{key}={value}" for key, value in props.items()) + "\n")
        helpers.atomic_text(module / "README.md", make_readme())

        controls_before = helpers.sha(BASE_C / "controls.zip")
        helpers.finalizer.write_controls(module, lite=False)
        if helpers.sha(module / "controls.zip") != controls_before:
            raise RuntimeError("controls.zip changed although no root shell script changed")
        helpers.finalizer.seal(module)

        shell_files = sorted(module.glob("*.sh"))
        for path in shell_files:
            helpers.finalizer.run(["sh", "-n", path])
        js_files = sorted(module.rglob("*.js"))
        for path in js_files:
            helpers.finalizer.run(["node", "--check", path])
        for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
            helpers.verify_index(module, index)
        helpers.verify_runtime_signature(module)
        helpers.verify_controls(module)
        p_check = helpers.finalizer.run([
            helpers.finalizer.JAVA, "-cp", helpers.APK.parent / "classes",
            "com.kobbin.leicaflavor.P", "--check", module,
        ]).strip()

        hashes_d = helpers.hashes(module)
        if set(hashes_d) != set(hashes_c):
            raise RuntimeError("Candidate304d module inventory differs from candidate304c")
        changed = changed_paths(hashes_c, hashes_d)
        if changed != ALLOWED_DELTA:
            raise RuntimeError(f"Candidate304d delta exceeds nine profiles and sealed metadata: {sorted(changed ^ ALLOWED_DELTA)}")
        if any((module / path).is_symlink() for path in hashes_d):
            raise RuntimeError("Candidate304d contains a symlink")
        if any(helpers.sha(module / relative) != manifest["outputsSHA256"][relative]
               for relative in OUTPUT_PATHS):
            raise RuntimeError("Candidate304d profile output bytes differ from the manifest")
        if any(hashes_d.get(path) != hashes_c.get(path) for path in PM_CFA_PATHS):
            raise RuntimeError("Candidate304d did not preserve both Popsicle PM CFA files from candidate304c")
        if (hashes_d.get(helpers.NEW_APK_NAME) != helpers.sha(helpers.APK) or
                hashes_d.get("diagnostics.sh") != hashes_c.get("diagnostics.sh")):
            raise RuntimeError("Candidate304d changed APK304 or frozen diagnostics")
        if hashes_d.get("controls.zip") != hashes_c.get("controls.zip"):
            raise RuntimeError("Candidate304d controls.zip is not byte-identical to candidate304c")
        for name in (set(hashes_c) & set(hashes_d)) - changed - {"controls.zip"}:
            if (BASE_C / name).stat().st_ino != (module / name).stat().st_ino:
                raise RuntimeError(f"Unchanged candidate304c file was not hardlinked: {name}")
        for name in changed & set(hashes_c) & set(hashes_d):
            if (BASE_C / name).stat().st_ino == (module / name).stat().st_ino:
                raise RuntimeError(f"Changed candidate304d file still aliases candidate304c: {name}")

        # Profile and module-level restrictions are checked by an exact module hash delta.
        for profile in sorted(p.name for p in (BASE_C / "profiles").iterdir() if p.is_dir()):
            if profile == "pandora-os4050":
                prefix = f"profiles/{profile}/"
                if any(hashes_d[name] != hashes_c[name] for name in hashes_c if name.startswith(prefix)):
                    raise RuntimeError("Pandora profile bytes changed from candidate304c")
            elif profile not in PROFILES:
                prefix = f"profiles/{profile}/"
                if any(hashes_d[name] != hashes_c[name] for name in hashes_c if name.startswith(prefix)):
                    raise RuntimeError(f"Frozen non-target profile changed: {profile}")

        hashes_303_after = helpers.hashes(BASE_303)
        hashes_c_after = helpers.hashes(BASE_C)
        if hashes_303_after != hashes_303 or hashes_c_after != hashes_c:
            raise RuntimeError("Frozen candidate304c or candidate303 changed during assembly")
        if input_before != {
            "base303TreeSHA256": helpers.tree_hash(BASE_303),
            "base304cTreeSHA256": helpers.tree_hash(BASE_C),
            "base304cAssemblyReceiptSHA256": helpers.sha(RECEIPT_C),
            "policyManifestSHA256": helpers.sha(MANIFEST_PATH),
            "sourceAuditSHA256": helpers.sha(AUDIT_PATH),
            "policyGeneratorSHA256": helpers.sha(POLICY_GENERATOR),
            "apk304SHA256": helpers.sha(helpers.APK),
            "candidate304bModuleTreeSHA256": helpers.tree_hash(BASE_B),
        }:
            raise RuntimeError("A frozen 303/304c policy/build input changed during assembly")
        for relative, source in output_files.items():
            if helpers.sha(source) != manifest["outputsSHA256"][relative]:
                raise RuntimeError(f"Overlay output changed during assembly: {relative}")

        module_props = helpers.finalizer.parse_props(module / "module.prop")
        if (module_props.get("name"), module_props.get("version"), module_props.get("versionCode"),
                module_props.get("author")) != ("Leica camera", "0.304", "304", "酷安kobbin"):
            raise RuntimeError("Candidate304d identity/version metadata mismatch")

        # Commit only the complete host-validated module tree; no ZIP or phone operation occurs here.
        os.replace(stage, CANDIDATE)
        committed = True
        final_module = CANDIDATE / "module"
        hashes_final = helpers.hashes(final_module)
        receipt = {
            "status": "PASS_HOST_ONLY",
            "versionCode": 304,
            "versionName": "0.304",
            "candidateModule": str(final_module),
            "candidateModuleTreeSHA256": helpers.tree_hash(final_module),
            "base304cModule": str(BASE_C),
            "base304cModuleTreeSHA256": tree_c,
            "base304cAssemblyReceipt": str(RECEIPT_C),
            "base304cAssemblyReceiptSHA256": helpers.sha(RECEIPT_C),
            "base304bModuleTreeSHA256": input_before["candidate304bModuleTreeSHA256"],
            "base303Module": str(BASE_303),
            "base303ModuleTreeSHA256": input_before["base303TreeSHA256"],
            "policyManifest": str(MANIFEST_PATH),
            "policyManifestSHA256": input_before["policyManifestSHA256"],
            "sourceAudit": str(AUDIT_PATH),
            "sourceAuditSHA256": input_before["sourceAuditSHA256"],
            "policyGenerator": str(POLICY_GENERATOR),
            "policyGeneratorSHA256": input_before["policyGeneratorSHA256"],
            "sourceInputsSHA256": manifest["sourceInputsSHA256"],
            "policyOutputsSHA256": manifest["outputsSHA256"],
            "changedModulePaths": sorted(changed),
            "changedModuleFiles": delta_rows(BASE_C, final_module, hashes_c, hashes_final),
            "changedModulePathsVs303": sorted(changed_paths(hashes_303, hashes_final)),
            "changedModuleFilesVs303": delta_rows(BASE_303, final_module, hashes_303, hashes_final),
            "supersededRuntimeFiles": source_delta["appended304dEntry"]["supersedesRuntimeFiles"],
            "sourceScriptsDelta": source_delta,
            "priorAssemblyAttempt": {
                "attempt": 1,
                "status": "ABORTED_BEFORE_COMMIT",
                "falsePositiveGuard": "The first D attempt required the two historical 300 native.js rows to equal frozen303/C, although both rows exactly matched their frozen candidate300 originals and 303/C contain the preserved 302 caller edits.",
                "mismatchedHistoricalRows": source_delta["appended304dEntry"]["native300LineageReconciled"],
                "stagingRemoved": True,
                "candidate304dCreated": False,
                "assemblyReceipt304dCreated": False,
                "phoneAccessed": False,
                "zipBuilt": False,
            },
            "runtimeIndexSHA256": helpers.sha(final_module / "runtime.sha256"),
            "installIndexSHA256": helpers.sha(final_module / "install.sha256"),
            "payloadIndexSHA256": helpers.sha(final_module / "payload.sha256"),
            "runtimeIndexEntries": len(helpers.verify_index(final_module, "runtime.sha256")),
            "installIndexEntries": len(helpers.verify_index(final_module, "install.sha256")),
            "payloadIndexEntries": len(helpers.verify_index(final_module, "payload.sha256")),
            "runtimeSignatureVerified": True,
            "controlsZipVerified": True,
            "controlsZipByteIdenticalTo304c": True,
            "hardlinkedUnchangedFiles": True,
            "atomicOverlayReplacements": True,
            "atomicCandidateCommit": True,
            "shellSyntaxFiles": len(shell_files),
            "javascriptSyntaxFiles": len(js_files),
            "pCheck": p_check,
            "pCheckSucceeded": True,
            "pandoraProfileByteIdenticalTo304c": True,
            "pmCfaFilesByteIdenticalTo304c": True,
            "apk304Unchanged": True,
            "diagnosticsByteIdenticalTo304c": True,
            "otherNonTargetProfilesByteIdenticalTo304c": True,
            "pandoraRuntimeAcceptanceInheritedFrom304a304b": True,
            "otherThreeTargetsOfflineOnly": True,
            "pmCrossDeviceDiagnosticOnlyNotNewCaptureAcceptance": True,
            "motionPhotoGalleryReturnFixed": False,
            "motionPhotoGalleryReturnStatus": "Original ordinary LivePhoto return issue unlocated; not reproduced in Pandora 303 test; this candidate makes no fix claim.",
            "phoneAccessed": False,
            "deviceVerified": False,
            "zipBuilt": False,
        }
        helpers.finalizer.atomic_write(
            ASSEMBLY_RECEIPT,
            (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        )
        return receipt
    finally:
        if stage_created and not committed and stage.exists() and not stage.is_symlink():
            shutil.rmtree(stage)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true",
                        help="write the sealed candidate304d module and PASS_HOST_ONLY receipt")
    args = parser.parse_args()
    receipt = assemble(apply=args.apply)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
