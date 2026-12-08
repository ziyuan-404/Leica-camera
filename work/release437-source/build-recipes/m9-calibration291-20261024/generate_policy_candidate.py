#!/usr/bin/env python3
"""Build a byte-bounded experimental M9 policy trial from frozen 290 profile tars.

This deliberately changes only the existing M9 AWBPreference row and the four
existing M9 AEC_Stylization rows in each admitted main-camera member. It does
not alter the frozen 290 module, profile metadata, RAW/CFA contracts, or scripts.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import struct
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work/m9-calibration291-20261024"
BASE_MODULE = ROOT / "work/m9-multidevice290-20261024/candidate290/module"
SOURCE_BIN = ROOT / (
    "work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/"
    "phone-integration/official-strategy-source/odm/etc/camera/mi_tuning/"
    "nezha_ofilm_ovx10500u_wide_ii.bin"
)
SOURCE_SEMCO_BIN = ROOT / (
    "work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/"
    "phone-integration/official-strategy-source/odm/etc/camera/mi_tuning/"
    "nezha_semco_ovx10500u_wide_i.bin"
)
ESTIMATE = WORK / "calibration-estimate.json"
OUT_DEFAULT = WORK / "policy-candidate"

# Import the already-reviewed protobuf transforms; do not duplicate their wire
# editing behavior in this candidate generator.
TUNING_SCRIPT_DIR = ROOT / "work/18pro-to-17pro-ksu/src/leica-moment-nezha28"
sys.path.insert(0, str(TUNING_SCRIPT_DIR))
from inspect_official_awb_tuning import wire  # noqa: E402
from prepare_m9_calibration import calibrate as calibrate_awb  # noqa: E402
from prepare_m9_calibration import transform  # noqa: E402


PROFILE_INPUT_SHA256 = {
    "pandora-os4050": "8a2e8edcd356b918c5a05da581b3002e0037a811c33bc593aa884c5559ac1fbf",
    "pudding-os4050": "d8f92f0e94b4b13fe5e1acd4c259e8577f5f33fae519ac04c13da3a791c01f84",
    "popsicle-os4050": "a0d2281cdecae91df093412f7fa7e3723c48be7ed6578133107002638f5bec2b",
    "myron-os4040": "91ed9610e99b568f3b259688182ebbf03919cabb4ed4fa59a7fef5b58f5a290d",
}

# These exact profile-approved main sensor members are the current own-sensor
# calibration bins. Both admitted primary modules are included per profile.
MAIN_SENSORS = {
    "pandora-os4050": (
        "pandora_ofilm_stx9500u_wide_i",
        "pandora_sunny_stx9500u_wide_ii",
    ),
    "pudding-os4050": (
        "pudding_ofilm_ovx9500_wide_ii",
        "pudding_sunny_ovx9500_wide_i",
    ),
    "popsicle-os4050": (
        "popsicle_ofilm_stx9500u_wide_i",
        "popsicle_semco_stx9500u_wide_ii",
    ),
    "myron-os4040": (
        "myron_aac_ovx9500_wide_ii",
        "myron_sunny_ovx9500_wide_i",
    ),
}

PROFILE_PRESET_STATUS = {
    "pandora-os4050": "reference-side heuristic; exact 291 candidate remains unverified",
    "pudding-os4050": "shared 17P experimental preset; model-specific result unverified",
    "popsicle-os4050": "shared 17P experimental preset; model-specific result unverified",
    "myron-os4040": "shared 17P experimental preset; model-specific result unverified",
}

AWB_SOURCE_FILE_SHA256 = "fcd23102ef91f7fbe23bf4f6d35abb6adcb109c74b59089a1ae5a7d89fc7410d"
SEMCO_SOURCE_FILE_SHA256 = "e6f7f3359e973cfc66c4844133cd2263e5198dd83e6c9fb2650d565f51b7c76a"
AWB_SOURCE_PAYLOAD_SHA256 = "e72b6d1f083b4a2ec71c0e8847a97f7c6c12e2bbdbf0fa602fe31247d6f86ff0"
AEC_SOURCE_PAYLOAD_SHA256 = "3e279a13e5e3be4ddfdb9b8809a40cfda3fb8cb89a3d29ecb931aca872317440"
ESTIMATE_SHA256 = "ff0600964872a8bb75bf43b3b56e6867e9177382bb7760bd113df39aa0b3bf12"

UINT64_MAX = (1 << 64) - 1
AWB_LABEL = {
    1: [22], 2: [1], 4: [7], 5: [UINT64_MAX], 6: [UINT64_MAX],
    7: [UINT64_MAX], 8: [UINT64_MAX],
}
M3_LABEL = {
    1: [22], 2: [1], 3: [1], 4: [8], 5: [UINT64_MAX], 6: [UINT64_MAX],
    7: [UINT64_MAX], 8: [UINT64_MAX],
}
AEC_LABELS = {
    # Exact descriptor-label records from the original 17U main AEC source bin.
    bytes.fromhex("08a6041025200728ffffffffffffffffff0130ffffffffffffffffff0138ffffffffffffffffff0140ffffffffffffffffff01"),
    bytes.fromhex("08a60410251801200728ffffffffffffffffff0130ffffffffffffffffff0138ffffffffffffffffff0140ffffffffffffffffff01"),
    bytes.fromhex("08a604102a200728ffffffffffffffffff0130ffffffffffffffffff0138ffffffffffffffffff0140ffffffffffffffffff01"),
    bytes.fromhex("08a604102a1801200728ffffffffffffffffff0130ffffffffffffffffff0138ffffffffffffffffff0140ffffffffffffffffff01"),
}
AEC_PATH = [4, 3, 2, 1]
AWB_GAINS = {1: 0.96, 2: 1.10}
NOMINAL_AE_STOPS = -0.19
AE_FACTOR = 2**NOMINAL_AE_STOPS


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_tuning_bin(data: bytes) -> tuple[list[bytes], list[dict[str, Any]]]:
    """Parse the established length-prefixed mi_tuning bin record container."""
    pos = 0

    def take_blob() -> tuple[bytes, int]:
        nonlocal pos
        if len(data) - pos < 4:
            raise ValueError("truncated length-prefixed tuning bin")
        size_offset = pos
        size = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if size > len(data) - pos:
            raise ValueError("truncated length-prefixed tuning blob")
        start = pos
        blob = data[pos : pos + size]
        pos += size
        return blob, start

    if len(data) < 4:
        raise ValueError("empty tuning bin")
    version_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    if not 0 < version_count < 100:
        raise ValueError(f"unexpected version count: {version_count}")
    versions = [take_blob()[0] for _ in range(version_count)]
    for item in versions:
        wire(item)

    records: list[dict[str, Any]] = []
    while pos < len(data):
        label_offset = pos
        label, _label_data_offset = take_blob()
        payload, payload_start = take_blob()
        records.append({
            "labelBytes": label,
            "label": wire(label),
            "payload": payload,
            "payloadStart": payload_start,
            "payloadEnd": payload_start + len(payload),
            "recordOffset": label_offset,
        })
    if pos != len(data):
        raise ValueError("tuning bin trailing bytes were not consumed")
    return versions, records


def aec_leaf(data: bytes, factor: float) -> tuple[bytes, int]:
    if len(data) != 9 * 4:
        raise ValueError(f"AEC target leaf must be 9 float32 values, got {len(data)}")
    values = struct.unpack("<9f", data)
    expected = (0.6, 0.6, 0.65, 0.7, 0.7, 0.7, 0.6, 0.6, 0.6)
    if any(abs(got - want) > 1e-6 for got, want in zip(values, expected)):
        raise ValueError(f"unexpected original AEC row values: {values!r}")
    return struct.pack("<9f", *(value * factor for value in values)), 9


def assert_only_path_changed(old: bytes, new: bytes, path: list[int]) -> None:
    """Assert all protobuf siblings outside a single nested leaf are byte exact."""
    old_fields, new_fields = wire(old), wire(new)
    if old_fields.keys() != new_fields.keys():
        raise AssertionError("protobuf field set changed")
    target = path[0]
    for field in old_fields:
        before, after = old_fields[field], new_fields[field]
        if field != target:
            if before != after:
                raise AssertionError(f"unselected protobuf field {field} changed")
            continue
        if len(before) != len(after):
            raise AssertionError(f"protobuf occurrence count changed at field {field}")
        if len(path) == 1:
            if before == after:
                raise AssertionError("expected target leaf to change")
            continue
        for left, right in zip(before, after):
            if not isinstance(left, bytes) or not isinstance(right, bytes):
                raise AssertionError("target path did not remain length-delimited")
            assert_only_path_changed(left, right, path[1:])


def find_one(records: list[dict[str, Any]], predicate, description: str) -> dict[str, Any]:
    matches = [record for record in records if predicate(record)]
    if len(matches) != 1:
        raise AssertionError(f"expected one {description}, got {len(matches)}")
    return matches[0]


def exact_source_rows(source_bytes: bytes) -> dict[str, Any]:
    _versions, records = parse_tuning_bin(source_bytes)
    awb = find_one(
        records,
        lambda r: r["label"] == AWB_LABEL,
        "17U main AWBPreference/M9 Legend row",
    )
    if sha256(awb["payload"]) != AWB_SOURCE_PAYLOAD_SHA256:
        raise AssertionError("17U AWB source payload does not match the pinned original")
    aec = [
        r for r in records
        if r["label"].get(1) == [550] and r["label"].get(4) == [7]
    ]
    if len(aec) != 4 or {r["labelBytes"] for r in aec} != AEC_LABELS:
        raise AssertionError("17U source AEC rows/labels differ from the exact four-row set")
    if any(sha256(r["payload"]) != AEC_SOURCE_PAYLOAD_SHA256 for r in aec):
        raise AssertionError("17U AEC source row payload does not match the pinned original")
    return {"awb": awb, "aec": aec}


def selected_rows(records: list[dict[str, Any]], module: int) -> list[dict[str, Any]]:
    if module == 22:
        return [
            r for r in records
            if r["label"].get(1) == [22]
            and r["label"].get(2) == [1]
            and r["label"].get(4) == [7]
        ]
    if module == 550:
        return [
            r for r in records
            if r["label"].get(1) == [550]
            and r["label"].get(4) == [7]
        ]
    raise ValueError(f"unsupported target module {module}")


def make_awb_bin(data: bytes, source_payload: bytes) -> tuple[bytes, dict[str, Any]]:
    _versions, records = parse_tuning_bin(data)
    selected = find_one(
        records,
        lambda r: r["label"] == AWB_LABEL,
        "main AWBPreference/M9 Legend record",
    )
    m3_rows = [r for r in records if r["label"] == M3_LABEL]
    if len(m3_rows) != 1:
        raise AssertionError(f"expected one exact M3 Monopan row, got {len(m3_rows)}")
    if selected["payload"] != source_payload:
        raise AssertionError("target AWB payload differs from the original 17U policy row")
    identity, _ = calibrate_awb(selected["payload"], {1: 1.0, 2: 1.0})
    if identity != selected["payload"]:
        raise AssertionError("identity AWB transform changed the input payload")
    calibrated, grid_counts = calibrate_awb(selected["payload"], AWB_GAINS)
    if calibrated == selected["payload"] or len(calibrated) != len(selected["payload"]):
        raise AssertionError("AWB policy transform must change values while preserving length")

    result = bytearray(data)
    result[selected["payloadStart"] : selected["payloadEnd"]] = calibrated
    out = bytes(result)
    _after_versions, after_records = parse_tuning_bin(out)
    if len(after_records) != len(records):
        raise AssertionError("AWB record count changed")
    changed = [
        (before, after)
        for before, after in zip(records, after_records)
        if before["labelBytes"] != after["labelBytes"] or before["payload"] != after["payload"]
    ]
    if len(changed) != 1 or changed[0][0]["labelBytes"] != selected["labelBytes"]:
        raise AssertionError("AWB edit must change exactly the selected M9 row")
    after_m3 = find_one(after_records, lambda r: r["label"] == M3_LABEL, "M3 Monopan row")
    if after_m3["payload"] != m3_rows[0]["payload"]:
        raise AssertionError("M3 feature0=8 payload changed")
    if any(
        before != after
        for before, after in zip(records, after_records)
        if before["labelBytes"] != selected["labelBytes"]
    ):
        raise AssertionError("a non-M9 AWB record changed")
    return out, {
        "module": "lcpref",
        "labelHex": selected["labelBytes"].hex(),
        "recordOffset": selected["recordOffset"],
        "payloadOffset": selected["payloadStart"],
        "payloadBytes": len(selected["payload"]),
        "sourcePayloadSha256": sha256(source_payload),
        "inputPayloadSha256": sha256(selected["payload"]),
        "outputPayloadSha256": sha256(calibrated),
        "gridValueCounts": grid_counts,
        "changedRecords": 1,
        "m3Feature8RowByteIdentical": True,
    }


def make_aec_bin(data: bytes, source_payload: bytes) -> tuple[bytes, dict[str, Any]]:
    _versions, records = parse_tuning_bin(data)
    selected = selected_rows(records, 550)
    if len(selected) != 4 or {r["labelBytes"] for r in selected} != AEC_LABELS:
        raise AssertionError("main AEC bin must have exactly the four pinned M9 labels")
    if any(r["payload"] != source_payload for r in selected):
        raise AssertionError("main AEC rows differ from the pinned original policy payload")

    result = bytearray(data)
    row_reports = []
    for record in selected:
        old = record["payload"]
        identity, identity_count = transform(
            old, AEC_PATH, lambda value: aec_leaf(value, 1.0)
        )
        if identity != old or identity_count != 9:
            raise AssertionError("identity AEC transform changed the input or missed values")
        new, count = transform(
            old, AEC_PATH, lambda value: aec_leaf(value, AE_FACTOR)
        )
        if count != 9 or len(new) != len(old) or new == old:
            raise AssertionError("AEC transform must change nine float values in place")
        assert_only_path_changed(old, new, AEC_PATH)
        result[record["payloadStart"] : record["payloadEnd"]] = new
        row_reports.append({
            "labelHex": record["labelBytes"].hex(),
            "recordOffset": record["recordOffset"],
            "payloadOffset": record["payloadStart"],
            "payloadBytes": len(old),
            "inputPayloadSha256": sha256(old),
            "outputPayloadSha256": sha256(new),
            "changedFloatCount": count,
        })

    out = bytes(result)
    _after_versions, after_records = parse_tuning_bin(out)
    if len(after_records) != len(records):
        raise AssertionError("AEC record count changed")
    changed = []
    for before, after in zip(records, after_records):
        same_label = before["labelBytes"] == after["labelBytes"]
        same_payload = before["payload"] == after["payload"]
        if not same_label or not same_payload:
            changed.append((before, after))
    if len(changed) != 4 or {before["labelBytes"] for before, _ in changed} != AEC_LABELS:
        raise AssertionError("AEC edit must change exactly the four M9 feature7 records")
    for before, after in zip(records, after_records):
        if before["labelBytes"] not in AEC_LABELS and before != after:
            raise AssertionError("a non-M9 AEC record changed")
        if before["labelBytes"] in AEC_LABELS and before["labelBytes"] != after["labelBytes"]:
            raise AssertionError("AEC record labels changed")
    return out, {
        "module": "lcaec",
        "recordLabelsHex": [r["labelHex"] for r in row_reports],
        "sourcePayloadSha256": sha256(source_payload),
        "changedRecords": len(row_reports),
        "changedFloatCountPerRecord": 9,
        "rows": row_reports,
        "allOtherRecordsByteIdentical": True,
    }


def tar_members(raw: bytes) -> dict[str, tarfile.TarInfo]:
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        members = tf.getmembers()
        if any(not item.isfile() for item in members):
            raise AssertionError("profile payload-extra tar contains a non-file member")
        by_name: dict[str, tarfile.TarInfo] = {}
        for item in members:
            if item.name in by_name:
                raise AssertionError(f"duplicate tar member {item.name}")
            by_name[item.name] = item
        return by_name


def tar_member_bytes(raw: bytes, member: tarfile.TarInfo) -> bytes:
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        fileobj = tf.extractfile(member)
        if fileobj is None:
            raise AssertionError(f"could not read tar member {member.name}")
        payload = fileobj.read()
    if len(payload) != member.size:
        raise AssertionError(f"tar member size mismatch for {member.name}")
    return payload


def build_one_profile(
    slug: str,
    output_tar: Path,
    source_rows: dict[str, Any],
) -> dict[str, Any]:
    input_tar = BASE_MODULE / "profiles" / slug / "payload-extra.tar"
    raw = input_tar.read_bytes()
    input_sha = sha256(raw)
    if input_sha != PROFILE_INPUT_SHA256[slug]:
        raise AssertionError(f"frozen 290 input tar hash mismatch for {slug}: {input_sha}")
    if output_tar.exists():
        raise FileExistsError(f"refusing to overwrite existing candidate: {output_tar}")

    member_index = tar_members(raw)
    edited: list[dict[str, Any]] = []
    data_ranges: list[tuple[int, int]] = []
    result = bytearray(raw)
    selected_member_names: set[str] = set()
    for sensor in MAIN_SENSORS[slug]:
        lcpref_name = f"data/vendor/lcpref/{sensor}.bin"
        lcaec_name = f"data/vendor/lcaec/{sensor}.bin"
        for expected_name in (lcpref_name, lcaec_name):
            if expected_name not in member_index:
                raise AssertionError(f"missing admitted main member: {slug}/{expected_name}")
            selected_member_names.add(expected_name)
        for module, name in (("lcpref", lcpref_name), ("lcaec", lcaec_name)):
            member = member_index[name]
            original_member = tar_member_bytes(raw, member)
            if module == "lcpref":
                new_member, edit = make_awb_bin(original_member, source_rows["awb"]["payload"])
            else:
                new_member, edit = make_aec_bin(original_member, source_rows["aec"][0]["payload"])
            if len(new_member) != len(original_member):
                raise AssertionError(f"size-changing member edit rejected: {name}")
            result[member.offset_data : member.offset_data + member.size] = new_member
            edit.update({
                "member": name,
                "inputMemberBytes": len(original_member),
                "inputMemberSha256": sha256(original_member),
                "outputMemberSha256": sha256(new_member),
                "tarDataOffset": member.offset_data,
            })
            edited.append(edit)
            for row in edit.get("rows", [edit]):
                payload_offset = int(row["payloadOffset"])
                payload_bytes = int(row["payloadBytes"])
                data_ranges.append((member.offset_data + payload_offset,
                                    member.offset_data + payload_offset + payload_bytes))

    out_raw = bytes(result)
    if len(out_raw) != len(raw):
        raise AssertionError("profile tar size changed")
    out_members = tar_members(out_raw)
    if set(out_members) != set(member_index):
        raise AssertionError("profile tar member set changed")
    if any(
        (member.name, member.size, member.mode, member.uid, member.gid,
         member.mtime, member.type, member.linkname, member.uname, member.gname)
        != (out_members[member.name].name, out_members[member.name].size,
            out_members[member.name].mode, out_members[member.name].uid,
            out_members[member.name].gid, out_members[member.name].mtime,
            out_members[member.name].type, out_members[member.name].linkname,
            out_members[member.name].uname, out_members[member.name].gname)
        for member in member_index.values()
    ):
        raise AssertionError("tar member metadata changed")

    # Raw-tar diff audit: every changed byte must fall inside one of the exact
    # selected record payload windows. Headers, padding, indexes, and all other
    # member data are byte-identical.
    allowed_ranges = sorted(data_ranges)
    changed_byte_count = 0
    cursor = 0
    for start, end in allowed_ranges:
        if start < cursor or end > len(raw):
            raise AssertionError("selected record payload windows overlap or exceed tar")
        if raw[cursor:start] != out_raw[cursor:start]:
            raise AssertionError(f"tar byte outside selected record payload changed near {cursor}")
        changed_byte_count += sum(
            left != right for left, right in zip(raw[start:end], out_raw[start:end])
        )
        cursor = end
    if raw[cursor:] != out_raw[cursor:]:
        raise AssertionError(f"tar byte outside selected record payload changed near {cursor}")
    if not changed_byte_count:
        raise AssertionError("candidate tar had no changed bytes")

    output_tar.parent.mkdir(parents=True, exist_ok=True)
    # Write only after every structural and raw-byte assertion has passed.
    output_tar.write_bytes(out_raw)
    actual_output = output_tar.read_bytes()
    if actual_output != out_raw:
        raise AssertionError("written candidate tar does not match verified in-memory bytes")

    original_member_count = len(member_index)
    unchanged_members = original_member_count - len(selected_member_names)
    return {
        "profile": slug,
        "presetStatus": PROFILE_PRESET_STATUS[slug],
        "inputTar": str(input_tar.relative_to(ROOT)),
        "inputTarSha256": input_sha,
        "outputTar": str(output_tar.relative_to(ROOT)),
        "outputTarSha256": sha256(actual_output),
        "tarBytes": len(raw),
        "archiveSizePreserved": True,
        "tarMemberCount": original_member_count,
        "exactEditedMemberCount": len(edited),
        "uneditedTarMembersByteIdentical": unchanged_members,
        "editedMembers": edited,
        "rawTarChangedByteCount": changed_byte_count,
        "rawTarChangedByteWindows": [
            {"startInclusive": start, "endExclusive": end} for start, end in allowed_ranges
        ],
        "assertions": {
            "pinned290InputHash": True,
            "exactAdmittedMainSensorMembers": True,
            "onlyM9RecordsChanged": True,
            "recordLabelsUnchanged": True,
            "allOtherRecordsAndMembersByteIdentical": True,
            "tarHeadersPaddingAndMetadataByteIdentical": True,
            "archiveSizePreserved": True,
        },
    }


def assert_second_invocation_rejected(output_dir: Path, profiles: list[dict[str, Any]]) -> None:
    """Run the production CLI again and prove it rejects without altering tars."""
    before = {
        item["outputTar"]: sha256((ROOT / item["outputTar"]).read_bytes())
        for item in profiles
    }
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--output-dir", str(output_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0 or "refusing to reuse candidate output directory" not in result.stderr:
        raise AssertionError("second production invocation did not reject the existing candidate")
    after = {
        item["outputTar"]: sha256((ROOT / item["outputTar"]).read_bytes())
        for item in profiles
    }
    if after != before:
        raise AssertionError("rejected repeat invocation modified a candidate tar")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT_DEFAULT)
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    if output_dir.exists():
        raise FileExistsError(
            f"refusing to reuse candidate output directory {output_dir}; choose a fresh path"
        )

    source_bytes = SOURCE_BIN.read_bytes()
    source_sha = sha256(source_bytes)
    if source_sha != AWB_SOURCE_FILE_SHA256:
        raise AssertionError(f"17U source donor file hash mismatch: {source_sha}")
    source_rows = exact_source_rows(source_bytes)
    semco_bytes = SOURCE_SEMCO_BIN.read_bytes()
    semco_sha = sha256(semco_bytes)
    if semco_sha != SEMCO_SOURCE_FILE_SHA256:
        raise AssertionError(f"17U Semco source donor file hash mismatch: {semco_sha}")
    semco_rows = exact_source_rows(semco_bytes)
    if (
        source_rows["awb"]["labelBytes"] != semco_rows["awb"]["labelBytes"]
        or source_rows["awb"]["payload"] != semco_rows["awb"]["payload"]
        or {r["labelBytes"]: r["payload"] for r in source_rows["aec"]}
        != {r["labelBytes"]: r["payload"] for r in semco_rows["aec"]}
    ):
        raise AssertionError("Ofilm and Semco original 17U M9 policy rows differ")
    estimate_bytes = ESTIMATE.read_bytes()
    estimate_sha = sha256(estimate_bytes)
    if estimate_sha != ESTIMATE_SHA256:
        raise AssertionError(f"experimental estimate report hash mismatch: {estimate_sha}")
    estimate = json.loads(estimate_bytes)
    selected = estimate.get("selected", {})
    if selected != {
        "rg": 0.96,
        "bg": 1.10,
        "nominalTargetStops": -0.19,
        "aecTargetFactor": AE_FACTOR,
    }:
        raise AssertionError(f"unexpected trial factors in estimate report: {selected!r}")
    if estimate.get("status") != "initial-experimental-policy-estimate-not-sensor-calibration":
        raise AssertionError("estimate report no longer declares an experimental heuristic")

    output_dir.mkdir(parents=True, exist_ok=True)
    profiles = []
    for slug in MAIN_SENSORS:
        output_tar = output_dir / "profiles" / slug / "payload-extra.calibrated.tar"
        profiles.append(build_one_profile(slug, output_tar, source_rows))

    assert_second_invocation_rejected(output_dir, profiles)
    profiles_map: dict[str, Any] = {}
    for item in profiles:
        policy_members = []
        for edited in item["editedMembers"]:
            is_awb = edited["module"] == "lcpref"
            module_id = 22 if is_awb else 550
            policy_class = "AWBPreference" if is_awb else "AEC_Stylization"
            policy_members.append({
                "path": edited["member"],
                "policyClass": policy_class,
                "sensorName": Path(edited["member"]).stem,
                "moduleId": module_id,
                "featureId": 7,
                "beforeSHA256": edited["inputMemberSha256"],
                "afterSHA256": edited["outputMemberSha256"],
                "beforeRecordPayloadSHA256": (
                    edited.get("inputPayloadSha256")
                    if is_awb else edited["rows"][0]["inputPayloadSha256"]
                ),
                "afterRecordPayloadSHA256": (
                    edited.get("outputPayloadSha256")
                    if is_awb else edited["rows"][0]["outputPayloadSha256"]
                ),
            })
        if len(policy_members) != 4:
            raise AssertionError(f"{item['profile']} must report exactly four edited policy members")
        profiles_map[item["profile"]] = {
            "payloadExtraTar": str((ROOT / item["outputTar"]).relative_to(WORK)),
            "payloadExtraTarSHA256": item["outputTarSha256"],
            "basePayloadExtraTarSHA256": item["inputTarSha256"],
            "policyMembers": policy_members,
            "presetStatus": item["presetStatus"],
            "tarBytes": item["tarBytes"],
            "archiveSizePreserved": item["archiveSizePreserved"],
            "tarMemberCount": item["tarMemberCount"],
            "exactEditedMemberCount": item["exactEditedMemberCount"],
            "uneditedTarMembersByteIdentical": item["uneditedTarMembersByteIdentical"],
            "editedMembers": item["editedMembers"],
            "rawTarChangedByteCount": item["rawTarChangedByteCount"],
            "rawTarChangedByteWindows": item["rawTarChangedByteWindows"],
            "assertions": item["assertions"],
        }
    manifest = {
        "schemaVersion": 1,
        "candidate": "M9 policy calibration trial 291",
        "status": "offline experimental candidate awaiting root review",
        "versionCode": 291,
        "versionName": "0.291",
        "baseModuleManifestSHA256": "3dfaa0064dd185a771385622527c1603163d5b5519fe64e509ed7d7346591a5b",
        "adapterApkSHA256": "b20c63be3c6cadaa9e5dffef54861d5b2630cc8f83acd167016ed3b971f8d98b",
        "m9MainGainFactors": {"red": AWB_GAINS[1], "blue": AWB_GAINS[2]},
        "nominalTargetStops": NOMINAL_AE_STOPS,
        "fieldScriptsChanged": False,
        "nativeScriptsChanged": False,
        "deviceRuntimeVerified": False,
        "physicalCalibrationComplete": False,
        "rawEnhancementVerified": False,
        "source": {
            "frozenProfileBase": str(BASE_MODULE.relative_to(ROOT)),
            "source17UMainTuningBin": str(SOURCE_BIN.relative_to(ROOT)),
            "source17UMainTuningBinSha256": source_sha,
            "source17USemcoMainTuningBin": str(SOURCE_SEMCO_BIN.relative_to(ROOT)),
            "source17USemcoMainTuningBinSha256": semco_sha,
            "originalAWBRowPayloadSha256": AWB_SOURCE_PAYLOAD_SHA256,
            "originalAECRowsPayloadSha256": AEC_SOURCE_PAYLOAD_SHA256,
            "calibrationEstimateReport": str(ESTIMATE.relative_to(ROOT)),
            "calibrationEstimateSha256": estimate_sha,
            "calibrationEstimateStatus": estimate["status"],
        },
        "policy": {
            "scope": "Main rear M9 Legend only via exact existing feature0=7 policy rows",
            "m9OnlySelectorProof": {
                "profileSelector": "native.js maps module=256 Legend mode 1 to feature0=7; mode 2 maps to feature0=8",
                "runtimeM3Evidence": "289h M3 capture used legend=2 and Legend.MONOPAN path",
                "runtimeM9Evidence": "289h M9 capture used legend=1 and Legend.M9 path",
                "M3Feature0_8Changed": False,
            },
            "awb": {
                "module": 22,
                "mode": 1,
                "feature0": 7,
                "sourcePayloadSha256": AWB_SOURCE_PAYLOAD_SHA256,
                "outputGainFactors": {"R": AWB_GAINS[1], "B": AWB_GAINS[2]},
                "storedGridOperation": "round(originalPreference / factor)",
                "gridPaths": [8, 10, 12],
                "exactPayloadPaths": "[grid,2,1,channel,2]",
            },
            "aec": {
                "module": 550,
                "feature0": 7,
                "exactRowsPerMainMember": 4,
                "exactSourcePayloadSha256": AEC_SOURCE_PAYLOAD_SHA256,
                "nestedFloatPath": AEC_PATH,
                "floatCountPerRecord": 9,
                "nominalTargetStops": NOMINAL_AE_STOPS,
                "targetFactor": AE_FACTOR,
            },
            "rawAndImageBoundary": {
                "rawCfaPixelsChanged": False,
                "cfaOrderChanged": False,
                "blackWhiteLevelsChanged": False,
                "fieldJsChanged": False,
                "rawCompanionMetadataRule": "allow OEM capture path to serialize adjusted AISP_AWBGAIN once; do not scale RAW pixels and multiply companion gains again",
            },
        },
        "factorInterpretation": {
            "type": "heuristic initial experimental preset; not physical sensor calibration",
            "trainingPair": estimate.get("trainingPair"),
            "repeatPair": estimate.get("repeatPair"),
            "limits": estimate.get("limits", []),
            "sharedPresetAuthorizedForOtherThree": True,
            "otherThreeHaveIndependentCalibrationEvidence": False,
            "nominalAeStopsAreNotMeasuredEv": True,
        },
        "profiles": profiles_map,
        "generationAssertions": {
            "identityAwbTransform": True,
            "identityAecTransform": True,
            "exactAwbRowCountPerMember": 1,
            "exactAecFeature550Feature7RowCountPerMember": 4,
            "exactRecordLabelsMatchedOriginal17USource": True,
            "M3Feature0_8RowsByteIdentical": True,
            "allNonselectedRecordsByteIdentical": True,
            "allNonselectedTarMembersByteIdentical": True,
            "tarMetadataAndMemberHeadersByteIdentical": True,
            "repeatGenerationRejected": True,
            "candidateOutputDoesNotOverwriteFrozen290": True,
        },
    }
    manifest_path = output_dir / "policy-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "passed": True,
        "manifest": str(manifest_path.relative_to(ROOT)),
        "profiles": len(profiles),
        "editedTarMembers": sum(p["exactEditedMemberCount"] for p in profiles),
        "awbGainFactors": AWB_GAINS,
        "nominalAeStops": NOMINAL_AE_STOPS,
        "status": manifest["status"],
    }, indent=2))


if __name__ == "__main__":
    main()
