#!/usr/bin/env python3
"""Prepare an offline, byte-bounded 304 color overlay for three profiles."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/color304-20261025"
SOURCE_MODULE = ROOT / "work/pmfix303-20261025/candidate303/module"
AUDIT = TASK / "color-all-devices-audit304.json"
OUTPUT = TASK / "policy-all-devices"
TUNING_HELPER = TASK / "prepare_color304b.py"
AUDIT_SHA256 = "03835028681b29af44baaa7f23a5384b3ad9703c9b30ed1ee0c8acaf192c1a60"

AWB_ROW_SHA256 = "e72b6d1f083b4a2ec71c0e8847a97f7c6c12e2bbdbf0fa602fe31247d6f86ff0"
TELE_AWB_ROW_SHA256 = "1babe32fcc5a687f0c155b6c54cd6df63c598e8f22185412a07cbbc1c3c5aba2"
AEC_ROW_SHA256 = "3e279a13e5e3be4ddfdb9b8809a40cfda3fb8cb89a3d29ecb931aca872317440"
MAIN_AWB_FACTORS = {1: 0.95, 2: 1.10}
TELE_AWB_FACTORS = {1: 0.95, 2: 1.05}
MAIN_AE_STOPS = -0.55
MAIN_AE_FACTOR = 2**MAIN_AE_STOPS

PROFILES = {
    "pudding-os4050": {
        "tar": "d8f92f0e94b4b13fe5e1acd4c259e8577f5f33fae519ac04c13da3a791c01f84",
        "native": "67120a352f877d8316f4e1c57ea1defab635747c2b37aad2ee25a88705d88d56",
        "profile": "4d29aeb45923fc200ebf6ba28de4eac417a6d46a868bba7b7610b55ac63a132f",
        "main": (
            "pudding_ofilm_ovx9500_wide_ii",
            "pudding_sunny_ovx9500_wide_i",
        ),
        "tele": (
            "pudding_ofilm_s5kjn5_tele_ii",
            "pudding_sunny_s5kjn5_tele_i",
        ),
    },
    "popsicle-os4050": {
        "tar": "a0d2281cdecae91df093412f7fa7e3723c48be7ed6578133107002638f5bec2b",
        "native": "aef23a0adfad45a822328b83d222010d4d2adbd7b8951bfec0c412ccf939a672",
        "profile": "0b9a9e913c317448625d529ad44061a8b48a2f00294769d98eeb802121f9cad2",
        "main": (
            "popsicle_ofilm_stx9500u_wide_i",
            "popsicle_semco_stx9500u_wide_ii",
        ),
        "tele": (
            "popsicle_ofilm_s5kgn8_tele_i",
            "popsicle_semco_s5kgn8_tele_ii",
        ),
    },
    "myron-os4040": {
        "tar": "91ed9610e99b568f3b259688182ebbf03919cabb4ed4fa59a7fef5b58f5a290d",
        "native": "8d65378740cb2c225afb17c3349ec68f8dcd040407064441ad3c3488954a8626",
        "profile": "16a0492ddd100728ed154b130f564d15eefd6e9f6d9be72d651ad0c9fe99645a",
        "main": (
            "myron_aac_ovx9500_wide_ii",
            "myron_sunny_ovx9500_wide_i",
        ),
        "tele": (
            "myron_aac_s5kjn5_tele_ii",
            "myron_semco_s5kjn5_tele_i",
        ),
    },
}

OLD_KEEP_M9_LTM = (
    "int keep_m9_ltm(unsigned profile,unsigned lens,unsigned name) "
    "{ return profile == 7 && lens == 1 && (name == 4 || name == 6); }"
)
NEW_KEEP_M9_LTM = (
    "int keep_m9_ltm(unsigned profile,unsigned lens,unsigned name) "
    "{ (void)profile; (void)lens; (void)name; return 0; }"
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def awb_label(mode: int) -> dict[int, list[int]]:
    maximum = (1 << 64) - 1
    return {1: [22], 2: [mode], 4: [7], 5: [maximum], 6: [maximum], 7: [maximum], 8: [maximum]}


def parse_fields(data: bytes, helper):
    readvar = helper.transform.__globals__["readvar"]
    pos = 0
    while pos < len(data):
        key, pos = readvar(data, pos)
        number, kind = key >> 3, key & 7
        if kind == 2:
            size, pos = readvar(data, pos)
            start, end = pos, pos + size
            if end > len(data):
                raise ValueError("truncated length-delimited protobuf field")
            yield number, kind, start, end
            pos = end
        elif kind == 0:
            _, pos = readvar(data, pos)
        elif kind in (1, 5):
            pos += 8 if kind == 1 else 4
            if pos > len(data):
                raise ValueError("truncated fixed-width protobuf field")
        else:
            raise ValueError(f"unsupported protobuf wire type {kind}")


def path_value_ranges(data: bytes, path: list[int], helper, base: int = 0) -> list[tuple[int, int]]:
    wanted = path[0]
    ranges = []
    for number, kind, start, end in parse_fields(data, helper):
        if number != wanted:
            continue
        if kind != 2:
            raise ValueError(f"target protobuf field {number} is not length-delimited")
        if len(path) == 1:
            ranges.append((base + start, base + end))
        else:
            ranges.extend(path_value_ranges(data[start:end], path[1:], helper, base + start))
    if not ranges:
        raise ValueError(f"target protobuf path not found: {path}")
    return ranges


def assert_equal_outside_ranges(before: bytes, after: bytes, ranges: list[tuple[int, int]], description: str) -> None:
    if len(before) != len(after):
        raise RuntimeError(f"{description}: size changed")
    cursor = 0
    for start, end in sorted(ranges):
        if start < cursor or end > len(before):
            raise RuntimeError(f"{description}: target ranges overlap or exceed input")
        if before[cursor:start] != after[cursor:start]:
            raise RuntimeError(f"{description}: a byte outside selected protobuf leaves changed")
        cursor = end
    if before[cursor:] != after[cursor:]:
        raise RuntimeError(f"{description}: a byte after selected protobuf leaves changed")


def awb_values(payload: bytes, helper, grid: int, channel: int) -> list[int]:
    values: list[int] = []
    readvar = helper.transform.__globals__["readvar"]

    def read_leaf(blob: bytes):
        pos, leaf_values = 0, []
        while pos < len(blob):
            value, pos = readvar(blob, pos)
            leaf_values.append(value)
        values.extend(leaf_values)
        return blob, len(leaf_values)

    _, hits = helper.transform(payload, [grid, 2, 1, channel, 2], read_leaf)
    if hits != 528 or len(values) != 528:
        raise RuntimeError(f"AWB grid {grid}, channel {channel}: expected 528 values, got {hits}/{len(values)}")
    return values


def check_awb_payload(payload: bytes, helper, role: str) -> tuple[bytes, dict, list[tuple[int, int]]]:
    expected_sha = AWB_ROW_SHA256 if role == "main" else TELE_AWB_ROW_SHA256
    if sha(payload) != expected_sha:
        raise RuntimeError(f"{role} AWB M9 row differs from the pinned frozen303 neutral row")
    factors = MAIN_AWB_FACTORS if role == "main" else TELE_AWB_FACTORS
    original_grid_values = {}
    expected_grid_values = {}
    for grid in (8, 10, 12):
        for channel, factor in factors.items():
            before = awb_values(payload, helper, grid, channel)
            if role == "main" and set(before) != {10000}:
                raise RuntimeError(f"main AWB grid {grid}/{channel} is not neutral 10000")
            if role == "tele" and not set(before).issubset({9600, 9800, 10000}):
                raise RuntimeError(f"tele AWB grid {grid}/{channel} contains an unaudited curve value")
            if role == "tele" and set(before) != {9600, 9800, 10000}:
                raise RuntimeError(f"tele AWB grid {grid}/{channel} does not contain all three audited knots")
            original_grid_values[f"{grid}:{channel}"] = sorted(set(before))
            expected_grid_values[f"{grid}:{channel}"] = [round(value / factor) for value in before]

    result, counts = helper.calibrate_awb(payload, factors)
    if len(result) != len(payload) or result == payload:
        raise RuntimeError(f"{role} AWB transform did not make a size-preserving edit")
    grid_report = {}
    for grid in (8, 10, 12):
        for channel, factor in factors.items():
            before = awb_values(payload, helper, grid, channel)
            after = awb_values(result, helper, grid, channel)
            expected = [round(value / factor) for value in before]
            if after != expected or len(after) != 528:
                raise RuntimeError(f"{role} AWB curve transform mismatch at grid {grid}/{channel}")
            if role == "tele" and sorted(set(after)) != sorted(round(value / factor) for value in (9600, 9800, 10000)):
                raise RuntimeError(f"tele AWB grid {grid}/{channel} lost an audited curve knot")
            grid_report[f"{grid}:{channel}"] = {
                "count": len(after),
                "factor": factor,
                "originalUnique": original_grid_values[f"{grid}:{channel}"],
                "outputUnique": sorted(set(after)),
                "roundedOriginalOverFactor": True,
            }
    ranges = []
    for grid in (8, 10, 12):
        for channel in factors:
            ranges.extend(path_value_ranges(payload, [grid, 2, 1, channel, 2], helper))
    assert_equal_outside_ranges(payload, result, ranges, f"{role} AWB row")
    return result, {"gridValueCounts": counts, "gridTransforms": grid_report}, ranges


def aec_leaf_values(payload: bytes, helper) -> tuple[bytes, tuple[float, ...]]:
    leaves: list[bytes] = []

    def collect(blob: bytes):
        leaves.append(blob)
        return blob, 9

    _, hits = helper.transform(payload, helper.AEC_PATH, collect)
    if hits != 9 or len(leaves) != 1 or len(leaves[0]) != 36:
        raise RuntimeError("main AEC M9 record must contain one 9-float leaf")
    return leaves[0], struct.unpack("<9f", leaves[0])


def check_aec_payload(payload: bytes, helper) -> tuple[bytes, dict, list[tuple[int, int]]]:
    if sha(payload) != AEC_ROW_SHA256:
        raise RuntimeError("main AEC module550/feature7 payload differs from pinned frozen303 row")
    old_leaf, old_values = aec_leaf_values(payload, helper)
    expected_input = (0.6, 0.6, 0.65, 0.7, 0.7, 0.7, 0.6, 0.6, 0.6)
    if any(abs(got - want) > 1e-6 for got, want in zip(old_values, expected_input)):
        raise RuntimeError(f"main AEC nine-float input differs from audited neutral values: {old_values!r}")
    result, hits = helper.transform(payload, helper.AEC_PATH, lambda blob: helper.aec_leaf(blob, MAIN_AE_FACTOR))
    if hits != 9 or len(result) != len(payload) or result == payload:
        raise RuntimeError("main AEC transform did not change exactly nine floats in place")
    helper.assert_only_path_changed(payload, result, helper.AEC_PATH)
    new_leaf, new_values = aec_leaf_values(result, helper)
    expected_bytes = struct.pack("<9f", *(value * MAIN_AE_FACTOR for value in old_values))
    if new_leaf != expected_bytes or new_values != struct.unpack("<9f", expected_bytes):
        raise RuntimeError("main AEC output values differ from the exact -0.55 EV leaf scaling")
    ranges = path_value_ranges(payload, helper.AEC_PATH, helper)
    assert_equal_outside_ranges(payload, result, ranges, "main AEC row")
    return result, {
        "changedFloatCount": 9,
        "inputLeafValues": list(old_values),
        "outputLeafValues": list(new_values),
        "nominalStops": MAIN_AE_STOPS,
        "leafFactor": MAIN_AE_FACTOR,
        "allOtherProtobufBytesUnchanged": True,
    }, ranges


def transform_member(data: bytes, helper, role: str, directory: str):
    _versions, rows = helper.parse_tuning_bin(data)
    changed_rows, reports, ranges = set(), [], []
    updated = bytearray(data)
    if directory == "lcpref":
        mode = 1 if role == "main" else 4
        selected = [row for row in rows if row["label"] == awb_label(mode)]
        if len(selected) != 1:
            raise RuntimeError(f"{role} lcpref must contain exactly one module22/mode{mode}/feature7 M9 row")
        before = selected[0]
        after_payload, detail, leaf_ranges = check_awb_payload(before["payload"], helper, role)
        updated[before["payloadStart"]:before["payloadEnd"]] = after_payload
        changed_rows.add(before["labelBytes"])
        ranges.extend((start + before["payloadStart"], end + before["payloadStart"]) for start, end in leaf_ranges)
        reports.append({
            "label": before["label"],
            "beforePayloadSHA256": sha(before["payload"]),
            "afterPayloadSHA256": sha(after_payload),
            "beforePayloadBytes": len(before["payload"]),
            "afterPayloadBytes": len(after_payload),
            **detail,
        })
    elif directory == "lcaec" and role == "main":
        selected = [row for row in rows if row["labelBytes"] in helper.AEC_LABELS]
        if len(selected) != 4 or {row["labelBytes"] for row in selected} != helper.AEC_LABELS:
            raise RuntimeError("main lcaec must contain exactly the four audited module550/feature7 M9 rows")
        for before in selected:
            label = before["label"]
            if label.get(1) != [550] or label.get(4) != [7]:
                raise RuntimeError("selected main AEC label is not module550/feature7")
            after_payload, detail, leaf_ranges = check_aec_payload(before["payload"], helper)
            updated[before["payloadStart"]:before["payloadEnd"]] = after_payload
            changed_rows.add(before["labelBytes"])
            ranges.extend((start + before["payloadStart"], end + before["payloadStart"]) for start, end in leaf_ranges)
            reports.append({
                "label": label,
                "beforePayloadSHA256": sha(before["payload"]),
                "afterPayloadSHA256": sha(after_payload),
                "beforePayloadBytes": len(before["payload"]),
                "afterPayloadBytes": len(after_payload),
                **detail,
            })
    else:
        raise RuntimeError(f"internal scope error for {role}/{directory}")

    result = bytes(updated)
    _after_versions, after_rows = helper.parse_tuning_bin(result)
    if len(rows) != len(after_rows):
        raise RuntimeError(f"record count changed in {role}/{directory}")
    changed = 0
    for before, after in zip(rows, after_rows):
        if before["labelBytes"] != after["labelBytes"]:
            raise RuntimeError(f"tuning label changed in {role}/{directory}")
        if before["labelBytes"] in changed_rows:
            if before["payload"] == after["payload"]:
                raise RuntimeError(f"selected M9 row did not change: {before['label']}")
            changed += 1
        elif before != after:
            raise RuntimeError(f"non-selected/M3 tuning row changed: {before['label']}")
    if changed != len(changed_rows):
        raise RuntimeError(f"wrong changed-row count in {role}/{directory}")
    return result, reports, ranges


def native_overlay(native: bytes, base):
    text = native.decode("utf-8")
    old_c = base.extract_native_c(text)
    if old_c.count(OLD_KEEP_M9_LTM) != 1:
        raise RuntimeError("native CModule does not contain exactly the reviewed M9 LTM predicate")
    new_c = old_c.replace(OLD_KEEP_M9_LTM, NEW_KEEP_M9_LTM, 1)
    if new_c.replace(NEW_KEEP_M9_LTM, OLD_KEEP_M9_LTM, 1) != old_c:
        raise RuntimeError("native CModule changed outside keep_m9_ltm")
    old_literal = json.dumps(OLD_KEEP_M9_LTM, ensure_ascii=False)[1:-1]
    new_literal = json.dumps(NEW_KEEP_M9_LTM, ensure_ascii=False)[1:-1]
    if text.count(old_literal) != 1:
        raise RuntimeError("native JavaScript must contain exactly one escaped predicate source")
    new_text = text.replace(old_literal, new_literal, 1)
    if new_text.replace(new_literal, old_literal, 1) != text:
        raise RuntimeError("native.js changed outside the exact C predicate source")
    if base.extract_native_c(new_text) != new_c:
        raise RuntimeError("escaped native.js output does not decode to the expected CModule")
    return new_text.encode("utf-8"), {
        "function": "keep_m9_ltm",
        "signatureUnchanged": True,
        "oldSource": OLD_KEEP_M9_LTM,
        "newSource": NEW_KEEP_M9_LTM,
        "exactPredicateReplacementCount": 1,
        "sourceGuardAbiRegistryAndAllOtherCBytesUnchanged": True,
        "allOtherJavaScriptBytesUnchanged": True,
    }


def check_native_predicate(profiles: dict, base) -> dict:
    compiler = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    node = shutil.which("node")
    if compiler is None or node is None:
        raise RuntimeError("native host checks require a C compiler and Node.js")
    harness = r"""
#include <assert.h>
int main(void) {
  unsigned p, lens, name;
  unsigned changed = 0;
  for (p = 0; p <= 9; ++p)
    for (lens = 0; lens <= 5; ++lens)
      for (name = 0; name <= 10; ++name) {
        int old_value = old_keep_m9_ltm(p, lens, name);
        int new_value = new_keep_m9_ltm(p, lens, name);
        int expected_old = p == 7 && lens == 1 && (name == 4 || name == 6);
        assert(old_value == expected_old);
        assert(new_value == 0);
        if (old_value != new_value) {
          assert(p == 7 && lens == 1 && (name == 4 || name == 6));
          ++changed;
        }
      }
  assert(changed == 2);
  return 0;
}
"""
    old_function = OLD_KEEP_M9_LTM.replace("keep_m9_ltm", "old_keep_m9_ltm", 1)
    new_function = NEW_KEEP_M9_LTM.replace("keep_m9_ltm", "new_keep_m9_ltm", 1)
    with tempfile.TemporaryDirectory(prefix="color-all304-predicate-") as temp_name:
        temp = Path(temp_name)
        cfile, executable = temp / "predicate.c", temp / "predicate-check"
        cfile.write_text(old_function + "\n" + new_function + "\n" + harness, encoding="utf-8")
        subprocess.run([compiler, "-std=c11", str(cfile), "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
        for profile, result in profiles.items():
            for suffix, data in (("source", result["nativeOld"]), ("overlay", result["nativeNew"])):
                path = temp / f"{profile}-{suffix}.js"
                path.write_bytes(data)
                subprocess.run([node, "--check", str(path)], check=True)
    return {
        "predicateDomain": {"profile": [0, 9], "lens": [0, 5], "name": [0, 10]},
        "predicateCases": 660,
        "oldAndNewCFunctionsCompiledAndCompared": True,
        "changedTuplesOnly": [[7, 1, 4], [7, 1, 6]],
        "newFunctionReturnsZeroForAllDomainCases": True,
        "nodeSyntaxCheckedForAllSixSourceAndOverlayScripts": True,
        "nativeJavaScriptSelfcheck": "none-present-in-frozen303-native.js",
    }


def profile_metadata(profile: dict, slug: str) -> tuple[bytes, dict]:
    old = json.loads(json.dumps(profile))
    updated = json.loads(json.dumps(profile))
    description = (
        "304 all-device offline experiment: M9 main AWB R0.95/B1.10 and main AE -0.55 EV; "
        "M9 tele AWB R0.95/B1.05; tele AE null (original AEC unchanged); CFA unchanged; "
        "device/runtime/image not verified."
    )
    updated.update({
        "calibration": description,
        "manualColorCalibration": True,
        "sourceStrategy": "Nezha OS4.0.0.28 M3/M9; shared experimental M9 WB/main-AE compensation; per-device hardware calibration retained",
        "m9MainGainFactors": {"red": 0.95, "blue": 1.10},
        "m9TeleGainFactors": {"red": 0.95, "blue": 1.05},
        "m9NominalAEStops": {"main": -0.55, "tele": None},
        "deviceTested": False,
        "runtimeTested": False,
        "runtimeVerified": False,
        "imageVerified": False,
    })
    allowed = {
        "calibration", "manualColorCalibration", "sourceStrategy",
        "m9MainGainFactors", "m9TeleGainFactors", "m9NominalAEStops",
        "deviceTested", "runtimeTested", "runtimeVerified", "imageVerified",
    }
    all_keys = set(old) | set(updated)
    changed = {key for key in all_keys if old.get(key, object()) != updated.get(key, object())}
    if not changed.issubset(allowed):
        raise RuntimeError(f"{slug}: profile metadata changed outside allowed experiment fields: {sorted(changed - allowed)}")
    if updated["m9NominalAEStops"] != {"main": -0.55, "tele": None}:
        raise RuntimeError(f"{slug}: tele AE must be explicitly null/original")
    if any(updated.get(key) is not False for key in ("deviceTested", "runtimeTested", "runtimeVerified", "imageVerified")):
        raise RuntimeError(f"{slug}: an unverified device/runtime/image flag is not false")
    if any(old.get(key, False) is not False for key in ("deviceTested", "runtimeTested", "runtimeVerified", "imageVerified", "imageVerified")):
        raise RuntimeError(f"{slug}: source metadata already claimed verification; refusing to overwrite")
    if old.get("manualColorCalibration", False) is not False:
        raise RuntimeError(f"{slug}: frozen303 manualColorCalibration baseline is not false/missing")
    if updated["manualColorCalibration"] is not True or updated["sourceStrategy"] != (
            "Nezha OS4.0.0.28 M3/M9; shared experimental M9 WB/main-AE compensation; per-device hardware calibration retained"):
        raise RuntimeError(f"{slug}: experimental calibration metadata is inaccurate")
    if updated.get("manualProColorCalibrationCopied") is not False:
        raise RuntimeError(f"{slug}: professional color calibration metadata changed unexpectedly")
    return (json.dumps(updated, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), {
        "changedFields": {
            key: {
                "sourcePresent": key in old,
                "sourceValue": old.get(key),
                "outputValue": updated.get(key),
            }
            for key in sorted(changed)
        },
        "preservedAllOtherProfileFields": True,
        "m9NominalAEStops": updated["m9NominalAEStops"],
        "verificationFlags": {key: updated[key] for key in ("deviceTested", "runtimeTested", "runtimeVerified", "imageVerified")},
    }


def assert_audit(audit: dict) -> None:
    if audit.get("schema") != "color-all-devices-audit304/v2":
        raise RuntimeError("color-all-devices audit schema changed")
    scope = audit.get("scope", {})
    if scope.get("source") != "work/pmfix303-20261025/candidate303/module":
        raise RuntimeError("audit does not identify the frozen303 source module")
    if (scope.get("auditType") != "host-only static source/payload audit" or
            scope.get("phoneAccessed") is not False or
            scope.get("productionCandidateChanged") is not False or
            scope.get("moduleAssembled") is not False or scope.get("zipBuilt") is not False):
        raise RuntimeError("audit scope is not host-only/frozen-source as expected")
    if sha(AUDIT.read_bytes()) != AUDIT_SHA256:
        raise RuntimeError("final audit SHA256 changed after review; refusing to generate from mutable evidence")
    rows = {item["profile"]: item for item in audit.get("latestTargets", [])}
    if set(rows) != (set(PROFILES) | {"pandora-os4050"}):
        raise RuntimeError("audit latestTargets no longer contain exactly the four reviewed profiles")
    tele_aec = audit.get("teleAEC", {})
    if tele_aec.get("officialTeleAECStylization", {}).get("decision") != (
            "do not import Pandora rows or modify module514/515; preserve tele AE"):
        raise RuntimeError("audit does not prohibit importing Pandora tele AEC or editing 514/515")
    for slug, spec in PROFILES.items():
        entry = rows[slug]
        if entry.get("payloadExtraTarSHA256") != spec["tar"]:
            raise RuntimeError(f"audit frozen303 tar hash mismatch for {slug}")
        for role, row_sha in (("main", AWB_ROW_SHA256), ("tele", TELE_AWB_ROW_SHA256)):
            role_data = entry.get("roles", {}).get(role, {})
            awb = role_data.get("awb", {})
            expected_label = {"module": 22, "mode": 1 if role == "main" else 4, "feature0": 7}
            if awb.get("label") != expected_label:
                raise RuntimeError(f"audit AWB target label mismatch for {slug}/{role}")
            files = awb.get("files", [])
            expected_files = [stem + ".bin" for stem in spec[role]]
            if [item.get("file") for item in files] != expected_files:
                raise RuntimeError(f"audit sensor file order/membership mismatch for {slug}/{role}")
            if any(item.get("rowSHA256") != row_sha for item in files):
                raise RuntimeError(f"audit AWB source row hash mismatch for {slug}/{role}")
            expected_unique = [10000] if role == "main" else [9600, 9800, 10000]
            for channel in ("RUniqueValues", "BUniqueValues"):
                if awb.get(channel) != expected_unique:
                    raise RuntimeError(f"audit AWB grid evidence mismatch for {slug}/{role}/{channel}")
        aec = entry["roles"]["main"]["lcaec"]["module550M9Feature7"]
        if (aec.get("rowCount") != 4 or aec.get("payloadBytes") != 6961 or
                aec.get("payloadSHA256") != [AEC_ROW_SHA256] or
                aec.get("labels") != [
                    {"mode": 37, "field3": None}, {"mode": 37, "field3": 1},
                    {"mode": 42, "field3": None}, {"mode": 42, "field3": 1},
                ]):
            raise RuntimeError(f"audit main module550/feature7 AEC evidence mismatch for {slug}")
        if entry["roles"]["tele"]["lcaec"]["module550M9Feature7"].get("rowCount") != 0:
            raise RuntimeError(f"audit reports an unexpected tele M9 module550 row for {slug}")


def build_profile(slug: str, spec: dict, helper, base):
    profile_dir = SOURCE_MODULE / "profiles" / slug
    input_paths = {
        "profiles/{}/payload-extra.tar".format(slug): profile_dir / "payload-extra.tar",
        "profiles/{}/scripts/native.js".format(slug): profile_dir / "scripts/native.js",
        "profiles/{}/profile.json".format(slug): profile_dir / "profile.json",
    }
    input_bytes = {key: path.read_bytes() for key, path in input_paths.items()}
    actual_hashes = {key: sha(value) for key, value in input_bytes.items()}
    expected_hashes = {
        f"profiles/{slug}/payload-extra.tar": spec["tar"],
        f"profiles/{slug}/scripts/native.js": spec["native"],
        f"profiles/{slug}/profile.json": spec["profile"],
    }
    if actual_hashes != expected_hashes:
        raise RuntimeError(f"frozen303 input file hashes differ for {slug}: {actual_hashes}")
    source_profile = json.loads(input_bytes[f"profiles/{slug}/profile.json"])
    for status in ("deviceTested", "runtimeTested", "runtimeVerified", "imageVerified", "phoneVerified", "savedOutputContractsVerified"):
        if status in source_profile and source_profile[status] is not False:
            raise RuntimeError(f"{slug}: frozen303 source unexpectedly claims {status}=true")

    raw = input_bytes[f"profiles/{slug}/payload-extra.tar"]
    index = helper.tar_members(raw)
    result_tar = bytearray(raw)
    selected_members = set()
    leaf_ranges = []
    member_reports = []
    for role in ("main", "tele"):
        for stem in spec[role]:
            directory = "lcpref"
            member_name = f"data/vendor/{directory}/{stem}.bin"
            if member_name not in index:
                raise RuntimeError(f"{slug}: frozen303 archive is missing {member_name}")
            member = index[member_name]
            old_member = helper.tar_member_bytes(raw, member)
            new_member, rows, relative_ranges = transform_member(old_member, helper, role, directory)
            if len(new_member) != len(old_member):
                raise RuntimeError(f"{slug}: lcpref member size changed: {member_name}")
            result_tar[member.offset_data:member.offset_data + member.size] = new_member
            selected_members.add(member_name)
            leaf_ranges.extend((member.offset_data + start, member.offset_data + end) for start, end in relative_ranges)
            member_reports.append({
                "role": role,
                "module": directory,
                "member": member_name,
                "bytes": len(old_member),
                "sourceSHA256": sha(old_member),
                "outputSHA256": sha(new_member),
                "changedRows": rows,
                "allUnselectedRowsByteIdentical": True,
            })
        if role == "main":
            for stem in spec["main"]:
                directory = "lcaec"
                member_name = f"data/vendor/{directory}/{stem}.bin"
                if member_name not in index:
                    raise RuntimeError(f"{slug}: frozen303 archive is missing {member_name}")
                member = index[member_name]
                old_member = helper.tar_member_bytes(raw, member)
                new_member, rows, relative_ranges = transform_member(old_member, helper, role, directory)
                if len(new_member) != len(old_member):
                    raise RuntimeError(f"{slug}: lcaec member size changed: {member_name}")
                result_tar[member.offset_data:member.offset_data + member.size] = new_member
                selected_members.add(member_name)
                leaf_ranges.extend((member.offset_data + start, member.offset_data + end) for start, end in relative_ranges)
                member_reports.append({
                    "role": role,
                    "module": directory,
                    "member": member_name,
                    "bytes": len(old_member),
                    "sourceSHA256": sha(old_member),
                    "outputSHA256": sha(new_member),
                    "changedRows": rows,
                    "allUnselectedRowsByteIdentical": True,
                })

    output_tar = bytes(result_tar)
    if len(output_tar) != len(raw):
        raise RuntimeError(f"{slug}: tar archive size changed")
    output_index = helper.tar_members(output_tar)
    if set(index) != set(output_index):
        raise RuntimeError(f"{slug}: tar member set changed")
    attrs = ("name", "size", "mode", "uid", "gid", "mtime", "type", "linkname", "uname", "gname")
    unchanged_members = []
    for name, before_info in index.items():
        after_info = output_index[name]
        if any(getattr(before_info, attr) != getattr(after_info, attr) for attr in attrs):
            raise RuntimeError(f"{slug}: tar member metadata changed for {name}")
        old_bytes = helper.tar_member_bytes(raw, before_info)
        new_bytes = helper.tar_member_bytes(output_tar, after_info)
        if name in selected_members:
            if old_bytes == new_bytes:
                raise RuntimeError(f"{slug}: selected M9 member unexpectedly stayed unchanged: {name}")
        else:
            if old_bytes != new_bytes:
                raise RuntimeError(f"{slug}: non-selected tar member changed: {name}")
            unchanged_members.append({"member": name, "sha256": sha(old_bytes)})
    if len(selected_members) != 6 or len(member_reports) != 6:
        raise RuntimeError(f"{slug}: expected exactly six M9 AWB/AEC members, got {len(selected_members)}")
    assert_equal_outside_ranges(raw, output_tar, leaf_ranges, f"{slug} payload-extra.tar")
    tele_aec_proofs = []
    for stem in spec["tele"]:
        member_name = f"data/vendor/lcaec/{stem}.bin"
        member = index.get(member_name)
        if member is None:
            raise RuntimeError(f"{slug}: tele AEC member missing: {member_name}")
        old_bytes = helper.tar_member_bytes(raw, member)
        new_bytes = helper.tar_member_bytes(output_tar, output_index[member_name])
        if old_bytes != new_bytes:
            raise RuntimeError(f"{slug}: tele AEC was modified despite explicit hold")
        tele_aec_proofs.append({"member": member_name, "sourceSHA256": sha(old_bytes), "outputSHA256": sha(new_bytes), "unchanged": True})

    native_old = input_bytes[f"profiles/{slug}/scripts/native.js"]
    native_new, native_report = native_overlay(native_old, base)

    new_profile, profile_report = profile_metadata(source_profile, slug)
    output_files = {
        f"profiles/{slug}/payload-extra.tar": output_tar,
        f"profiles/{slug}/scripts/native.js": native_new,
        f"profiles/{slug}/profile.json": new_profile,
    }
    unchanged_digest = sha(json.dumps(unchanged_members, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return {
        "inputs": actual_hashes,
        "outputs": output_files,
        "nativeOld": native_old,
        "nativeNew": native_new,
        "profileMetadata": profile_report,
        "tarDelta": {
            "sourceTarSHA256": sha(raw),
            "outputTarSHA256": sha(output_tar),
            "memberSetUnchanged": True,
            "memberMetadataUnchanged": True,
            "changedMemberCount": len(selected_members),
            "changedMembers": member_reports,
            "unchangedMemberCount": len(unchanged_members),
            "unchangedMemberSetSHA256": unchanged_digest,
            "allNonSelectedMembersByteIdentical": True,
            "rawTarChangedOnlyWithinSelectedAWBAndAECLeaves": True,
            "teleAECUnchangedProofs": tele_aec_proofs,
            "CFAAndRawPixelsUnchanged": True,
        },
        "nativeDelta": {
            "sourceSHA256": sha(native_old),
            "outputSHA256": sha(native_new),
            **native_report,
        },
    }


def build_manifest(results: dict, audit: dict, base) -> dict:
    source_inputs = {slug: result["inputs"] for slug, result in results.items()}
    outputs_sha = {
        path: sha(data)
        for result in results.values()
        for path, data in result["outputs"].items()
    }
    expected_output_paths = {
        f"profiles/{slug}/{filename}"
        for slug in PROFILES
        for filename in ("payload-extra.tar", "scripts/native.js", "profile.json")
    }
    if set(outputs_sha) != expected_output_paths or len(outputs_sha) != 9:
        raise RuntimeError("manifest must bind exactly the nine requested runtime overlay files")
    manifest_guard = {
        "baseModule": "work/pmfix303-20261025/candidate303/module",
        "sourceAuditSHA256": AUDIT_SHA256,
        "targets": list(PROFILES),
        "sourceInputsSHA256": source_inputs,
        "outputsSHA256": outputs_sha,
        "applySemantics": "replace only the nine listed module-relative paths with overlay bytes after verifying their listed frozen303 source hashes; leave all other paths unchanged",
    }
    return {
        "schema": "color304-all-devices-policy-overlay/v1",
        "name": "304-all-supported-device-offline-color-experiment",
        "base": "work/pmfix303-20261025/candidate303/module",
        "outputOverlayRoot": "work/color304-20261025/policy-all-devices/overlay",
        "manifestGuard": manifest_guard,
        "generation": {
            "overlayGenerated": True,
            "preparedOnly": True,
            "moduleAssembled": False,
            "zipBuilt": False,
            "phoneAccessed": False,
        },
        "sourceAudit": {
            "path": str(AUDIT.relative_to(ROOT)),
            "sha256": AUDIT_SHA256,
            "hostOnly": True,
        },
        "targetProfiles": list(PROFILES),
        "sourceInputsSHA256": source_inputs,
        "outputsSHA256": outputs_sha,
        "parameters": {
            "main": {
                "awbModule": 22,
                "awbMode": 1,
                "feature": 7,
                "awbFactors": {"R": 0.95, "B": 1.10},
                "aecModule": 550,
                "aecFeature": 7,
                "aecRows": 4,
                "aecFloatsPerRow": 9,
                "nominalAEStops": -0.55,
                "aecFloatFactor": MAIN_AE_FACTOR,
            },
            "tele": {
                "awbModule": 22,
                "awbMode": 4,
                "feature": 7,
                "awbSourceRowSHA256": TELE_AWB_ROW_SHA256,
                "awbFactors": {"R": 0.95, "B": 1.05},
                "storedValueOperation": "round(original / factor) for each existing CCT knot; preserve curve shape",
                "expectedGridR": {"8": [10105, 10316, 10526], "10": [10105, 10316, 10526], "12": [10105, 10316, 10526]},
                "expectedGridB": {"8": [9143, 9333, 9524], "10": [9143, 9333, 9524], "12": [9143, 9333, 9524]},
                "teleAEStops": None,
                "teleAEC": "unchanged original; no M9 EV leaf inferred or added",
            },
            "native": {
                "function": "keep_m9_ltm",
                "scope": "disable M9 LTM/TMC keep-predicate only; source/ABI/registry and all other code unchanged",
                "M3UltraAndCCUnchanged": True,
            },
            "CFA": "unchanged per device and lens contract",
        },
        "profiles": {
            slug: {
                "inputSHA256": result["inputs"],
                "outputSHA256": {path: sha(data) for path, data in result["outputs"].items()},
                "metadataDelta": result["profileMetadata"],
                "tarDelta": result["tarDelta"],
                "nativeDelta": result["nativeDelta"],
                "deviceTested": False,
                "runtimeTested": False,
                "runtimeVerified": False,
                "imageVerified": False,
            }
            for slug, result in results.items()
        },
        "hostChecks": check_native_predicate(results, base),
        "scopeAssertions": {
            "frozen303InputsOnly": True,
            "pandoraAndOtherProfilesUnchanged": True,
            "noCFAOrRawPixelChanges": True,
            "noTeleAECChanges": True,
            "noPhoneAccess": True,
            "noAssemblyOrPackage": True,
        },
    }


def import_base_helpers():
    spec = importlib.util.spec_from_file_location("color304b_native_helpers", TUNING_HELPER)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load reviewed 304B helpers")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    return base


def write_overlay(results: dict, manifest: dict) -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing isolated overlay: {OUTPUT}")
    temp = Path(tempfile.mkdtemp(prefix=".policy-all-devices.tmp-", dir=TASK))
    try:
        overlay = temp / "overlay"
        for result in results.values():
            for module_relative, data in result["outputs"].items():
                path = overlay / module_relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        for module_relative, expected_sha in manifest["outputsSHA256"].items():
            actual = sha((overlay / module_relative).read_bytes())
            if actual != expected_sha:
                raise RuntimeError(f"written overlay hash mismatch for {module_relative}")
        (temp / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if OUTPUT.exists():
            raise FileExistsError(f"Isolated overlay appeared during build; refusing replacement: {OUTPUT}")
        os.replace(temp, OUTPUT)
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def build() -> dict:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing isolated overlay: {OUTPUT}")
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert_audit(audit)
    base = import_base_helpers()
    helper = base.import_awb_helper()
    results = {slug: build_profile(slug, spec, helper, base) for slug, spec in PROFILES.items()}
    manifest = build_manifest(results, audit, base)
    write_overlay(results, manifest)
    return manifest


if __name__ == "__main__":
    manifest = build()
    print(json.dumps({
        "manifest": str((OUTPUT / "manifest.json").relative_to(ROOT)),
        "manifestSHA256": sha((OUTPUT / "manifest.json").read_bytes()),
        "outputsSHA256": manifest["outputsSHA256"],
        "hostChecks": manifest["hostChecks"],
    }, ensure_ascii=False, indent=2))
