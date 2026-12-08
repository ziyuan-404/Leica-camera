#!/usr/bin/env python3
"""Create an isolated, byte-bounded Pandora4050 M9 color trial from frozen303."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/color304-20261025"
SOURCE_MODULE = ROOT / "work/pmfix303-20261025/candidate303/module"
PROFILE = SOURCE_MODULE / "profiles/pandora-os4050"
SOURCE_TAR = PROFILE / "payload-extra.tar"
SOURCE_NATIVE = PROFILE / "scripts/native.js"
OUTPUT = TASK / "policy-trial-b"
A_OUTPUT = TASK / "policy-trial-a"
A_MANIFEST = A_OUTPUT / "manifest.json"
A_TAR = A_OUTPUT / "overlay/profiles/pandora-os4050/payload-extra.tar"
A_NATIVE = A_OUTPUT / "overlay/profiles/pandora-os4050/scripts/native.js"
A_PROFILE = A_OUTPUT / "overlay/profiles/pandora-os4050/profile.json"

EXPECTED_TAR_SHA256 = "8a2e8edcd356b918c5a05da581b3002e0037a811c33bc593aa884c5559ac1fbf"
EXPECTED_AWB_ROW_SHA256 = "e72b6d1f083b4a2ec71c0e8847a97f7c6c12e2bbdbf0fa602fe31247d6f86ff0"
EXPECTED_AEC_ROW_SHA256 = "3e279a13e5e3be4ddfdb9b8809a40cfda3fb8cb89a3d29ecb931aca872317440"
EXPECTED_AEC_LEAF = (0.6, 0.6, 0.65, 0.7, 0.7, 0.7, 0.6, 0.6, 0.6)

SENSORS = {
    "main": (
        "pandora_ofilm_stx9500u_wide_i",
        "pandora_sunny_stx9500u_wide_ii",
    ),
    "tele": (
        "pandora_ofilm_s5kjn5_tele_ii",
        "pandora_sunny_s5kjn5_tele_i",
    ),
}
AWB_FACTORS = {"main": {1: 0.95, 2: 1.10}, "tele": {1: 0.95, 2: 1.05}}
AE_STOPS = {"main": -0.55, "tele": -0.20}

OLD_PREDICATE = (
    "int keep_m9_target_calibration(unsigned profile,unsigned lens,unsigned name) "
    "{ return profile == 7 && ((lens >= 1 && lens <= 3 && (name == 4 || name == 6)) || "
    "((lens == 2 || lens == 3) && name == 1)); }"
)
NEW_PREDICATE = (
    "int keep_m9_target_calibration(unsigned profile,unsigned lens,unsigned name) "
    "{ return profile == 7 && ((lens == 2 && (name == 1 || name == 4 || name == 6)) || "
    "(lens == 3 && name == 1)); }"
)
OLD_SELF_CHECK = (
    "[[7,1,1,0],[7,1,4,1],[7,1,6,1],[7,2,1,1],[7,2,4,1],[7,2,6,1],"
    "[7,3,1,1],[7,3,4,1],[7,3,6,1],[8,2,1,0],[7,4,1,0],[7,2,2,0]]"
)
NEW_SELF_CHECK = (
    "[[7,1,1,0],[7,1,4,0],[7,1,6,0],[7,2,1,1],[7,2,4,1],[7,2,6,1],"
    "[7,3,1,1],[7,3,4,0],[7,3,6,0],[8,2,1,0],[7,4,1,0],[7,2,2,0]]"
)
NATIVE_C_RE = re.compile(
    r'const nativeColor=new CModule\(("(?:\\.|[^"\\])*")\s*,\{state:nativeState'
)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def import_awb_helper():
    helper_path = TASK.parent / "m9-calibration291-20261024/generate_policy_candidate.py"
    spec = importlib.util.spec_from_file_location("color304_awb_helper", helper_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load established tuning helper: {helper_path}")
    helper = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(helper_path.parent))
    try:
        spec.loader.exec_module(helper)
    finally:
        sys.path.pop(0)
    return helper


def awb_label(helper, mode: int) -> dict[int, list[int]]:
    maximum = (1 << 64) - 1
    return {
        1: [22], 2: [mode], 4: [7], 5: [maximum], 6: [maximum],
        7: [maximum], 8: [maximum],
    }


def require_neutral_awb(payload: bytes, helper, description: str) -> None:
    if sha_bytes(payload) != EXPECTED_AWB_ROW_SHA256:
        raise RuntimeError(f"{description}: M9 row is not the frozen303 neutral payload")
    for grid in (8, 10, 12):
        for channel in (1, 2):
            values: list[int] = []

            def read_leaf(blob: bytes) -> tuple[bytes, int]:
                pos = 0
                leaf_values = []
                while pos < len(blob):
                    value, pos = helper.transform.__globals__["readvar"](blob, pos)
                    leaf_values.append(value)
                values.extend(leaf_values)
                return blob, len(leaf_values)

            _, hits = helper.transform(payload, [grid, 2, 1, channel, 2], read_leaf)
            if hits != 528 or len(values) != 528 or set(values) != {10000}:
                raise RuntimeError(f"{description}: AWB grid {grid}/{channel} is not 528 neutral values")


def get_aec_leaves(payload: bytes, helper) -> list[bytes]:
    leaves: list[bytes] = []

    def collect(blob: bytes) -> tuple[bytes, int]:
        leaves.append(blob)
        return blob, 9

    _, count = helper.transform(payload, helper.AEC_PATH, collect)
    if count != 9 or len(leaves) != 1 or len(leaves[0]) != 36:
        raise RuntimeError("AEC M9 leaf is not one 9-float32 record at the established helper path")
    floats = struct.unpack("<9f", leaves[0])
    if any(abs(got - want) > 1e-6 for got, want in zip(floats, EXPECTED_AEC_LEAF)):
        raise RuntimeError(f"AEC leaf differs from audited 303 neutral values: {floats!r}")
    return leaves


def transform_member(data: bytes, helper, role: str, directory: str):
    original_rows = helper.parse_tuning_bin(data)[1]
    updated = bytearray(data)
    edits = []
    selected_labels = set()

    if directory == "lcpref":
        awb_rows = [row for row in original_rows if row["label"] == awb_label(helper, 1 if role == "main" else 4)]
        if len(awb_rows) != 1:
            raise RuntimeError(f"{role} {directory}: expected exactly one M9 AWB row, found {len(awb_rows)}")
        row = awb_rows[0]
        require_neutral_awb(row["payload"], helper, f"{role}/{directory}/{row['label']}")
        new_payload, counts = helper.calibrate_awb(row["payload"], AWB_FACTORS[role])
        if len(new_payload) != len(row["payload"]) or new_payload == row["payload"]:
            raise RuntimeError(f"{role} AWB transform was not a non-empty size-preserving edit")
        updated[row["payloadStart"]:row["payloadEnd"]] = new_payload
        selected_labels.add(row["labelBytes"])
        edits.append({
            "label": row["label"], "oldPayloadSHA256": sha_bytes(row["payload"]),
            "newPayloadSHA256": sha_bytes(new_payload), "oldBytes": len(row["payload"]),
            "newBytes": len(new_payload), "gridValueCounts": counts,
        })
    else:
        aec_rows = [row for row in original_rows if row["labelBytes"] in helper.AEC_LABELS]
        if len(aec_rows) != 4 or {row["labelBytes"] for row in aec_rows} != helper.AEC_LABELS:
            raise RuntimeError(f"{role} AEC: expected the exact four audited M9 labels, found {len(aec_rows)}")
        expected_leaf = 2 ** AE_STOPS[role]
        for row in aec_rows:
            if sha_bytes(row["payload"]) != EXPECTED_AEC_ROW_SHA256:
                raise RuntimeError(f"{role} AEC {row['label']}: payload differs from audited 303 neutral row")
            get_aec_leaves(row["payload"], helper)
            new_payload, count = helper.transform(
                row["payload"], helper.AEC_PATH,
                lambda blob: helper.aec_leaf(blob, expected_leaf),
            )
            if count != 9 or len(new_payload) != len(row["payload"]) or new_payload == row["payload"]:
                raise RuntimeError(f"{role} AEC {row['label']}: bounded leaf transform failed")
            updated[row["payloadStart"]:row["payloadEnd"]] = new_payload
            selected_labels.add(row["labelBytes"])
            edits.append({
                "label": row["label"], "oldPayloadSHA256": sha_bytes(row["payload"]),
                "newPayloadSHA256": sha_bytes(new_payload), "oldBytes": len(row["payload"]),
                "newBytes": len(new_payload), "changedFloatCount": count,
                "nominalStops": AE_STOPS[role], "leafFactor": expected_leaf,
            })

    result = bytes(updated)
    after_rows = helper.parse_tuning_bin(result)[1]
    if len(after_rows) != len(original_rows):
        raise RuntimeError("Tuning record count changed")
    changed = 0
    for before, after in zip(original_rows, after_rows):
        if before["labelBytes"] != after["labelBytes"]:
            raise RuntimeError("A tuning label changed")
        if before["labelBytes"] in selected_labels:
            changed += before["payload"] != after["payload"]
        elif before != after:
            raise RuntimeError(f"Out-of-scope tuning record changed: {before['label']}")
    if changed != len(edits):
        raise RuntimeError(f"Expected {len(edits)} changed records; found {changed}")
    return result, edits


def native_overlay(source: bytes) -> bytes:
    text = source.decode("utf-8")
    if text.count(OLD_PREDICATE) != 1 or text.count(OLD_SELF_CHECK) != 1:
        raise RuntimeError("Frozen303 native predicate/selfcheck source differs from reviewed baseline")
    changed = text.replace(OLD_PREDICATE, NEW_PREDICATE, 1)
    changed = changed.replace(OLD_SELF_CHECK, NEW_SELF_CHECK, 1)
    if changed.replace(NEW_PREDICATE, OLD_PREDICATE, 1).replace(NEW_SELF_CHECK, OLD_SELF_CHECK, 1) != text:
        raise RuntimeError("native.js overlay contains changes outside predicate and four expected values")
    return changed.encode("utf-8")


def extract_native_c(native_text: str) -> str:
    match = NATIVE_C_RE.search(native_text)
    if match is None:
        raise RuntimeError("Could not extract the exact nativeColor CModule literal")
    return json.loads(match.group(1))


def run_checks(native_old: bytes, native_new: bytes, out_native: Path) -> dict[str, object]:
    old_text, new_text = native_old.decode("utf-8"), native_new.decode("utf-8")
    old_c, new_c = extract_native_c(old_text), extract_native_c(new_text)
    if old_c.replace(OLD_PREDICATE, NEW_PREDICATE, 1) != new_c:
        raise RuntimeError("CModule changed outside the target keep predicate")

    compiler = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    node = shutil.which("node")
    if compiler is None or node is None:
        raise RuntimeError("Host check requires a C compiler and Node.js")
    harness = r"""
#include <assert.h>
int main(void) {
  unsigned p, lens, name;
  for (p = 0; p <= 9; ++p)
    for (lens = 0; lens <= 5; ++lens)
      for (name = 0; name <= 10; ++name) {
        int expected = p == 7 && ((lens == 2 && (name == 1 || name == 4 || name == 6)) ||
                                  (lens == 3 && name == 1));
        assert(keep_m9_target_calibration(p, lens, name) == expected);
      }
  return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="color304-native-check-") as temp:
        c_path = Path(temp) / "native-check.c"
        exe_path = Path(temp) / "native-check"
        c_path.write_text(new_c + "\n" + harness, encoding="utf-8")
        subprocess.run([compiler, "-std=c11", "-DCHECK", str(c_path), "-o", str(exe_path)], check=True)
        subprocess.run([str(exe_path)], check=True)

    subprocess.run([node, "--check", str(out_native)], check=True)
    node_contract = r"""
const assert = require('assert');
const fs = require('fs');
const text = fs.readFileSync(process.argv[1], 'utf8');
const match = text.match(/for\(const \[profile,lens,name,expected\] of (\[\[.*?\]\])\)if\(nativeKeepCalibration/);
assert(match, 'native selfcheck tuple list missing');
const rows = JSON.parse(match[1]);
assert.deepStrictEqual(rows, [[7,1,1,0],[7,1,4,0],[7,1,6,0],[7,2,1,1],[7,2,4,1],[7,2,6,1],[7,3,1,1],[7,3,4,0],[7,3,6,0],[8,2,1,0],[7,4,1,0],[7,2,2,0]]);
const keep = (profile,lens,name) => profile === 7 && ((lens === 2 && (name === 1 || name === 4 || name === 6)) || (lens === 3 && name === 1));
for (let p=0;p<=9;p++) for (let lens=0;lens<=5;lens++) for (let name=0;name<=10;name++)
  assert.strictEqual(keep(p,lens,name), p===7 && ((lens===2&&(name===1||name===4||name===6))||(lens===3&&name===1)));
for (const [profile,lens,name,expected] of rows) assert.strictEqual(keep(profile,lens,name), !!expected);
"""
    subprocess.run([node, "-e", node_contract, str(out_native)], check=True)
    return {
        "cPredicateExhaustiveCases": 10 * 6 * 11,
        "cPredicateExhaustivePassed": True,
        "nodeSyntaxCheckPassed": True,
        "nodeSelfcheckCases": 12,
        "nodeSelfcheckPassed": True,
        "sourceQueryModesAndRegistryCodeUnchanged": True,
        "nativeJsChangesLimitedToPredicateAndFourSelfcheckValues": True,
    }


def assert_aec_role_rows_match(old_members, helper) -> None:
    wide_bytes = helper.tar_member_bytes(old_members["raw"], old_members["index"][f"data/vendor/lcaec/{SENSORS['main'][0]}.bin"])
    tele_bytes = helper.tar_member_bytes(old_members["raw"], old_members["index"][f"data/vendor/lcaec/{SENSORS['tele'][0]}.bin"])
    wide_rows = [row for row in helper.parse_tuning_bin(wide_bytes)[1] if row["labelBytes"] in helper.AEC_LABELS]
    tele_rows = [row for row in helper.parse_tuning_bin(tele_bytes)[1] if row["labelBytes"] in helper.AEC_LABELS]
    wide_sig = {row["labelBytes"]: row["payload"] for row in wide_rows}
    tele_sig = {row["labelBytes"]: row["payload"] for row in tele_rows}
    if wide_sig != tele_sig:
        raise RuntimeError("Tele AEC labels/leaves differ from wide audited baseline; refusing to infer tele policy")
    for payload in tele_sig.values():
        get_aec_leaves(payload, helper)


def awb_grid_values(payload: bytes, helper, grid: int, channel: int) -> list[int]:
    values: list[int] = []

    def read_leaf(blob: bytes) -> tuple[bytes, int]:
        pos = 0
        leaf_values = []
        while pos < len(blob):
            value, pos = helper.transform.__globals__["readvar"](blob, pos)
            leaf_values.append(value)
        values.extend(leaf_values)
        return blob, len(leaf_values)

    _, hits = helper.transform(payload, [grid, 2, 1, channel, 2], read_leaf)
    if hits != 528 or len(values) != 528:
        raise RuntimeError(f"AWB A/B comparison found invalid grid {grid}/{channel}")
    return values


def assert_trial_b_delta(helper, source_tar: bytes, b_tar: bytes, b_files: dict[str, bytes],
                         b_native: bytes, b_profile: bytes) -> dict[str, object]:
    for path in (A_MANIFEST, A_TAR, A_NATIVE, A_PROFILE):
        if not path.is_file():
            raise FileNotFoundError(f"Required immutable trial-a input is missing: {path}")
    a_manifest = json.loads(A_MANIFEST.read_text(encoding="utf-8"))
    a_tar = A_TAR.read_bytes()
    a_native = A_NATIVE.read_bytes()
    a_profile_bytes = A_PROFILE.read_bytes()
    a_profile = json.loads(a_profile_bytes)
    b_profile_obj = json.loads(b_profile.decode("utf-8"))
    if a_manifest.get("name") != "color304-policy-trial-a":
        raise RuntimeError("Trial-a manifest identity changed")
    if a_manifest.get("sourcePayloadExtraTarSHA256") != sha_bytes(source_tar):
        raise RuntimeError("Trial-a and trial-b do not share the frozen303 tar input")
    a_files_manifest = a_manifest.get("files", {})
    if a_files_manifest != {
        "profiles/pandora-os4050/payload-extra.tar": sha_bytes(a_tar),
        "profiles/pandora-os4050/scripts/native.js": sha_bytes(a_native),
        "profiles/pandora-os4050/profile.json": sha_bytes(a_profile_bytes),
    }:
        raise RuntimeError("Trial-a three-file overlay manifest does not bind its exact bytes")
    if b_native != a_native:
        raise RuntimeError("Native overlay differs from trial-a; trial-b must not change tone routing")
    if (b_profile_obj.get("m9TeleGainFactors") != a_profile.get("m9TeleGainFactors") or
            b_profile_obj.get("m9NominalAEStops", {}).get("tele") != a_profile.get("m9NominalAEStops", {}).get("tele")):
        raise RuntimeError("Trial-b tele profile parameters differ from trial-a")
    expected_tele = {
        "AWBFactors": {"R": 0.95, "B": 1.05},
        "storedGridOperation": "round(current neutral preference / factor)",
        "nominalAEStops": -0.20,
        "AELeafFactor": 2 ** -0.20,
    }
    if a_manifest.get("parameters", {}).get("tele") != expected_tele:
        raise RuntimeError("Trial-a tele manifest parameters are not the expected baseline")
    if AWB_FACTORS["tele"] != {1: 0.95, 2: 1.05} or AE_STOPS["tele"] != -0.20:
        raise RuntimeError("Trial-b source tele constants changed unexpectedly")
    if (b_profile_obj.get("m9MainGainFactors") != {"red": 0.95, "blue": 1.10} or
            b_profile_obj.get("m9NominalAEStops", {}).get("main") != -0.55):
        raise RuntimeError("Trial-b profile does not report the exact main parameters")

    a_index, b_index = helper.tar_members(a_tar), helper.tar_members(b_tar)
    if set(a_index) != set(b_index):
        raise RuntimeError("Trial-a/trial-b tar member sets differ")
    main_members = {
        f"data/vendor/{directory}/{sensor}.bin"
        for sensor in SENSORS["main"] for directory in ("lcpref", "lcaec")
    }
    if len(main_members) != 4:
        raise RuntimeError("Internal main-member allowlist is not exactly four files")
    changed_members = set()
    allowed_ranges = []
    a_files = {}
    for name, a_info in a_index.items():
        b_info = b_index[name]
        attrs = ("name", "size", "mode", "uid", "gid", "mtime", "type", "linkname", "uname", "gname")
        if any(getattr(a_info, attr) != getattr(b_info, attr) for attr in attrs):
            raise RuntimeError(f"Trial-a/trial-b tar metadata changed: {name}")
        a_data = helper.tar_member_bytes(a_tar, a_info)
        b_data = helper.tar_member_bytes(b_tar, b_info)
        a_files[name] = a_data
        if name not in main_members:
            if a_data != b_data:
                raise RuntimeError(f"Trial-b changed non-main tar member: {name}")
            continue
        if a_data == b_data:
            raise RuntimeError(f"Expected a main-only parameter delta in {name}")
        changed_members.add(name)
        directory = name.split("/")[2]
        a_rows = helper.parse_tuning_bin(a_data)[1]
        b_rows = helper.parse_tuning_bin(b_data)[1]
        if len(a_rows) != len(b_rows):
            raise RuntimeError(f"Record count changed between trials: {name}")
        for before, after in zip(a_rows, b_rows):
            if before["labelBytes"] != after["labelBytes"]:
                raise RuntimeError(f"Label changed between trials: {name}")
            selected = (directory == "lcpref" and before["label"] == awb_label(helper, 1)) or (
                directory == "lcaec" and before["labelBytes"] in helper.AEC_LABELS
            )
            if selected:
                if before["payload"] == after["payload"]:
                    raise RuntimeError(f"Expected main M9 payload delta missing: {name}/{before['label']}")
                allowed_ranges.append((a_info.offset_data + before["payloadStart"],
                                       a_info.offset_data + before["payloadEnd"]))
            elif before != after:
                raise RuntimeError(f"Unselected record differs between trials: {name}/{before['label']}")
        if directory == "lcpref":
            old_row = next(row for row in a_rows if row["label"] == awb_label(helper, 1))
            new_row = next(row for row in b_rows if row["label"] == awb_label(helper, 1))
            for grid in (8, 10, 12):
                old_r = awb_grid_values(old_row["payload"], helper, grid, 1)
                new_r = awb_grid_values(new_row["payload"], helper, grid, 1)
                old_b = awb_grid_values(old_row["payload"], helper, grid, 2)
                new_b = awb_grid_values(new_row["payload"], helper, grid, 2)
                if set(old_r) != {10204} or set(new_r) != {10526}:
                    raise RuntimeError(f"Main AWB red factors do not match A→B at grid {grid}")
                if old_b != new_b or set(new_b) != {9091}:
                    raise RuntimeError(f"Main AWB blue factor changed unexpectedly at grid {grid}")

    if changed_members != main_members:
        raise RuntimeError(f"Trial-b changed file set is not exactly four main bins: {sorted(changed_members)}")
    cursor = 0
    for start, end in sorted(allowed_ranges):
        if start < cursor or a_tar[cursor:start] != b_tar[cursor:start]:
            raise RuntimeError(f"Trial-a/trial-b tar differs outside selected main payload near {cursor}")
        cursor = end
    if a_tar[cursor:] != b_tar[cursor:]:
        raise RuntimeError("Trial-a/trial-b tar differs outside selected main M9 payloads")

    for name in main_members:
        if b_files[name] != helper.tar_member_bytes(b_tar, b_index[name]):
            raise RuntimeError(f"Trial-b new directory mismatch: {name}")
    for name in (f"data/vendor/{directory}/{sensor}.bin"
                 for sensor in SENSORS["tele"] for directory in ("lcpref", "lcaec")):
        if b_files[name] != a_files[name]:
            raise RuntimeError(f"Trial-b tele bin differs from trial-a: {name}")
    return {
        "sameFrozen303TarInput": True,
        "changedTarMembers": sorted(changed_members),
        "allNonMainTarMembersByteIdenticalToA": True,
        "allTeleBinFilesByteIdenticalToA": True,
        "nativeOverlayByteIdenticalToA": True,
        "onlyMainM9AwbAndAecRecordsDiffer": True,
        "mainAWBRedValuesAtoB": {"A": 10204, "B": 10526},
        "mainAWBBlueValuesUnchanged": {"A": 9091, "B": 9091},
        "teleParametersUnchanged": True,
    }


def write_independent(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def build() -> dict[str, object]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    for path in (SOURCE_TAR, SOURCE_NATIVE, PROFILE / "profile.json"):
        if not path.is_file():
            raise FileNotFoundError(path)
    profile = json.loads((PROFILE / "profile.json").read_text(encoding="utf-8"))
    if profile.get("sourceFirmware") != "nezha OS4.0.0.28 source payload/strategy":
        raise RuntimeError("Frozen303 profile source firmware identity changed")
    if profile.get("deviceTested") is not False or profile.get("runtimeVerified") is not False:
        raise RuntimeError("Frozen303 profile verification boundary changed")

    helper = import_awb_helper()
    raw = SOURCE_TAR.read_bytes()
    if sha_bytes(raw) != EXPECTED_TAR_SHA256:
        raise RuntimeError("Frozen303 payload-extra.tar hash changed")
    member_index = helper.tar_members(raw)
    if len(member_index) != len(set(member_index)):
        raise RuntimeError("Duplicate tar members")
    for role, sensors in SENSORS.items():
        for sensor in sensors:
            for directory in ("lcpref", "lcaec"):
                member_name = f"data/vendor/{directory}/{sensor}.bin"
                if member_name not in member_index:
                    raise RuntimeError(f"Missing frozen303 member {member_name}")

    assert_aec_role_rows_match({"raw": raw, "index": member_index}, helper)
    result_tar = bytearray(raw)
    old_files: dict[str, bytes] = {}
    new_files: dict[str, bytes] = {}
    file_receipts = []
    allowed_ranges = []

    for role, sensors in SENSORS.items():
        for sensor in sensors:
            for directory in ("lcpref", "lcaec"):
                member_name = f"data/vendor/{directory}/{sensor}.bin"
                member = member_index[member_name]
                old_data = helper.tar_member_bytes(raw, member)
                new_data, edits = transform_member(old_data, helper, role, directory)
                if len(new_data) != len(old_data):
                    raise RuntimeError(f"Size changed in {member_name}")
                result_tar[member.offset_data:member.offset_data + member.size] = new_data
                old_files[member_name] = old_data
                new_files[member_name] = new_data
                file_receipts.append({
                    "role": role, "directory": directory, "member": member_name,
                    "bytes": len(old_data), "oldSHA256": sha_bytes(old_data),
                    "newSHA256": sha_bytes(new_data), "recordEdits": edits,
                })
                for row in helper.parse_tuning_bin(old_data)[1]:
                    if directory == "lcpref" and row["label"] == awb_label(helper, 1 if role == "main" else 4):
                        allowed_ranges.append((member.offset_data + row["payloadStart"], member.offset_data + row["payloadEnd"]))
                    elif directory == "lcaec" and row["labelBytes"] in helper.AEC_LABELS:
                        allowed_ranges.append((member.offset_data + row["payloadStart"], member.offset_data + row["payloadEnd"]))

    output_tar = bytes(result_tar)
    out_index = helper.tar_members(output_tar)
    if set(out_index) != set(member_index):
        raise RuntimeError("payload-extra.tar member set changed")
    for member_name, before in member_index.items():
        after = out_index[member_name]
        attrs = ("name", "size", "mode", "uid", "gid", "mtime", "type", "linkname", "uname", "gname")
        if any(getattr(before, attr) != getattr(after, attr) for attr in attrs):
            raise RuntimeError(f"tar metadata changed for {member_name}")
        expected = new_files.get(member_name, helper.tar_member_bytes(raw, before))
        if helper.tar_member_bytes(output_tar, after) != expected:
            raise RuntimeError(f"tar member bytes mismatch for {member_name}")

    cursor = 0
    for start, end in sorted(allowed_ranges):
        if start < cursor or end > len(raw) or raw[cursor:start] != output_tar[cursor:start]:
            raise RuntimeError(f"tar byte changed outside selected M9 payload near offset {cursor}")
        cursor = end
    if raw[cursor:] != output_tar[cursor:]:
        raise RuntimeError("tar trailer/header/padding changed outside selected M9 payloads")

    native_old = SOURCE_NATIVE.read_bytes()
    native_new = native_overlay(native_old)
    old_profile = (PROFILE / "profile.json").read_bytes()
    profile_trial = dict(profile)
    profile_trial.update({
        "calibration": "304 policy trial-b: main M9 AWB R0.95/B1.10, nominal AE -0.55EV; tele M9 AWB R0.95/B1.05, nominal AE -0.20EV; experimental only, not physical calibration",
        "m9MainGainFactors": {"red": 0.95, "blue": 1.10},
        "m9TeleGainFactors": {"red": 0.95, "blue": 1.05},
        "m9NominalAEStops": {"main": -0.55, "tele": -0.20},
        "deviceTested": False,
        "runtimeTested": False,
        "runtimeVerified": False,
        "imageVerified": False,
    })
    new_profile = (json.dumps(profile_trial, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    overlay_tar_rel = Path("profiles/pandora-os4050/payload-extra.tar")
    overlay_native_rel = Path("profiles/pandora-os4050/scripts/native.js")
    overlay_profile_rel = Path("profiles/pandora-os4050/profile.json")
    out_native = OUTPUT / "overlay" / overlay_native_rel
    trial_a_delta = assert_trial_b_delta(helper, raw, output_tar, new_files, native_new, new_profile)

    OUTPUT.mkdir(parents=True)
    for member_name, data in old_files.items():
        write_independent(OUTPUT / "old" / member_name, data)
    for member_name, data in new_files.items():
        write_independent(OUTPUT / "new" / member_name, data)
    native_rel = Path("profiles/pandora-os4050/scripts/native.js")
    write_independent(OUTPUT / "old" / Path("profiles/pandora-os4050/profile.json"), old_profile)
    write_independent(OUTPUT / "new" / Path("profiles/pandora-os4050/profile.json"), new_profile)
    write_independent(OUTPUT / "old" / native_rel, native_old)
    write_independent(OUTPUT / "new" / native_rel, native_new)
    write_independent(out_native, native_new)
    write_independent(OUTPUT / "overlay" / overlay_tar_rel, output_tar)
    write_independent(OUTPUT / "overlay" / overlay_profile_rel, new_profile)

    checks = run_checks(native_old, native_new, out_native)
    manifest = {
        "name": "color304-policy-trial-b",
        "base": str(PROFILE.relative_to(ROOT)),
        "sourcePayloadExtraTarSHA256": sha_bytes(raw),
        "newPayloadExtraTarSHA256": sha_bytes(output_tar),
        "payloadExtraTarBytes": len(raw),
        "memberSetUnchanged": True,
        "tarMemberMetadataUnchanged": True,
        "tarDiffLimitedToSelectedM9Payloads": True,
        "deviceTested": False,
        "packageBuilt": False,
        "parameters": {
            "main": {"AWBFactors": {"R": 0.95, "B": 1.10}, "storedGridOperation": "round(current neutral preference / factor)", "nominalAEStops": -0.55, "AELeafFactor": 2 ** -0.55},
            "tele": {"AWBFactors": {"R": 0.95, "B": 1.05}, "storedGridOperation": "round(current neutral preference / factor)", "nominalAEStops": -0.20, "AELeafFactor": 2 ** -0.20},
        },
        "teleAWBSourceNote": "Trial intentionally starts from frozen303 neutral mode4 row; official Nezha tele row SHA 1babe32f... is recorded in calibration-source-audit.md and is not merged here.",
        "sourceFirmware": profile["sourceFirmware"],
        "files": {
            str(overlay_tar_rel): sha_bytes(output_tar),
            str(overlay_native_rel): sha_bytes(native_new),
            str(overlay_profile_rel): sha_bytes(new_profile),
        },
        "payloadMembers": file_receipts,
        "trialAComparison": trial_a_delta,
        "nativeOverlay": {
            "output": str(out_native.relative_to(ROOT)),
            "baseSHA256": sha_bytes(native_old),
            "overlaySHA256": sha_bytes(native_new),
            "changedCFunction": "keep_m9_target_calibration",
            "sourceQueryModesUnchanged": True,
            "registryGuardsUnchanged": True,
            "selfCheckChangedTuples": [[7, 1, 4, 0], [7, 1, 6, 0], [7, 3, 4, 0], [7, 3, 6, 0]],
            "ultraKeepsTargetLTM_TMC_CC": True,
            "teleKeepsTargetCC": True,
        },
        "oldNewBinaryDirectory": {
            "old": str((OUTPUT / "old").relative_to(ROOT)),
            "new": str((OUTPUT / "new").relative_to(ROOT)),
            "filesAreIndependentCopies": True,
        },
        "hostChecks": checks,
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
