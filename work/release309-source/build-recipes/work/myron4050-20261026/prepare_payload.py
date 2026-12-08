#!/usr/bin/env python3
"""Build the Myron 4.0.5.0 tuning payload while retaining frozen307 policies."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import platform
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/myron4050-20261026"
BASELINE_TAR = ROOT / "work/history306-20261025/candidate307/module/profiles/myron-os4040/payload-extra.tar"
OLD_TUNING = ROOT / "work/release231-20261018/myron/odm/etc/camera/mi_tuning"
NEW_TUNING = TASK / "stock/odm/etc/camera/mi_tuning"
OUTPUT_TAR = TASK / "payload-extra.tar"
MANIFEST = TASK / "payload-preparation.json"
PARSER_DIR = ROOT / "work/18pro-to-17pro-ksu/src/leica-moment-nezha28"
sys.path.insert(0, str(PARSER_DIR))
from prepare_original_awb_preferences import chunks  # noqa: E402

POLICY_MODULES = {
    "lcpref": {22, 23},
    "lcaec": {514, 515, 520, 521, 550, 551},
}
TAR_PREFIX = {"lcpref": "data/vendor/lcpref/", "lcaec": "data/vendor/lcaec/"}
METADATA_FIELDS = (
    "name", "mode", "uid", "gid", "mtime", "uname", "gname", "type",
    "linkname", "devmajor", "devminor", "pax_headers",
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def parse_bytes(data: bytes):
    with tempfile.NamedTemporaryFile(suffix=".bin") as temp:
        temp.write(data)
        temp.flush()
        return chunks(Path(temp.name))


def module_id(label: dict) -> int:
    values = label.get(1, [-1])
    return values[0] if values else -1


def records_by_policy(records, modules):
    selected = [(label, raw) for label, raw in records if module_id(label) in modules]
    other = [(label, raw) for label, raw in records if module_id(label) not in modules]
    return other, selected


def archive_members(path: Path):
    with tarfile.open(path, "r:*") as archive:
        infos = archive.getmembers()
        names = [item.name for item in infos]
        require(len(names) == len(set(names)), f"duplicate tar member: {path}")
        result = []
        for info in infos:
            name = info.name
            pure = PurePosixPath(name)
            require(name and not pure.is_absolute() and "\\" not in name and
                    pure.as_posix() == name and all(part not in ("", ".", "..") for part in pure.parts),
                    f"unsafe tar member path: {name!r}")
            require(info.isreg() and info.type in (tarfile.REGTYPE, tarfile.AREGTYPE),
                    f"non-regular tar member rejected: {name!r} type={info.type!r}")
            stream = archive.extractfile(info)
            require(stream is not None, f"cannot read tar member: {name}")
            data = stream.read()
            require(len(data) == info.size, f"tar member length mismatch: {name}")
            result.append((info, data))
        return result


def tar_tuning_names(members):
    found = {}
    for info, _ in members:
        for directory, prefix in TAR_PREFIX.items():
            if info.name.startswith(prefix) and info.name.endswith(".bin"):
                found.setdefault(directory, set()).add(info.name[len(prefix):])
    expected = {directory: {path.name for path in NEW_TUNING.glob("*.bin")}
                for directory in POLICY_MODULES}
    for directory in POLICY_MODULES:
        require(expected[directory], f"no stock tuning files found for {directory}")
        require(found.get(directory, set()) == expected[directory],
                f"{directory} tar files differ from stock set: "
                f"missing={sorted(expected[directory] - found.get(directory, set()))} "
                f"extra={sorted(found.get(directory, set()) - expected[directory])}")
    return {f"{TAR_PREFIX[directory]}{name}" for directory, names in expected.items() for name in names}


def tuning_merge(members):
    expected_names = tar_tuning_names(members)
    old_names = {p.name for p in OLD_TUNING.glob("*.bin") if p.is_file() and not p.is_symlink()}
    new_names = {p.name for p in NEW_TUNING.glob("*.bin") if p.is_file() and not p.is_symlink()}
    require(old_names == new_names == {Path(name).name for name in expected_names if "/lcpref/" in name},
            "old/new stock tuning file sets do not match the seven tar bin names")

    baseline_data = {info.name: data for info, data in members if info.name in expected_names}
    replacements, receipts = {}, []
    for directory, modules in POLICY_MODULES.items():
        for name in sorted(new_names):
            tar_name = f"{TAR_PREFIX[directory]}{name}"
            frozen = baseline_data[tar_name]
            old_path, new_path = OLD_TUNING / name, NEW_TUNING / name
            require(old_path.is_file() and not old_path.is_symlink(), f"old stock tuning missing/unsafe: {old_path}")
            require(new_path.is_file() and not new_path.is_symlink(), f"new stock tuning missing/unsafe: {new_path}")

            frozen_header, frozen_records = parse_bytes(frozen)
            old_header, old_records = chunks(old_path)
            new_header, new_records = chunks(new_path)
            old_other, _ = records_by_policy(old_records, modules)
            frozen_other, frozen_policy = records_by_policy(frozen_records, modules)
            new_other, _ = records_by_policy(new_records, modules)
            require(frozen_header == old_header,
                    f"frozen307 header differs from old stock for {tar_name}")
            require(frozen_other == old_other,
                    f"frozen307 non-policy record order/bytes differ from old stock for {tar_name}; "
                    f"old={len(old_other)} frozen={len(frozen_other)} "
                    f"oldBytes={sum(len(raw) for _, raw in old_other)} "
                    f"frozenBytes={sum(len(raw) for _, raw in frozen_other)}")
            require(frozen_policy, f"frozen307 has no selected policy records for {tar_name}")

            merged = new_header + b"".join(raw for _, raw in new_other + frozen_policy)
            replacements[tar_name] = merged
            receipts.append({
                "member": tar_name,
                "oldStockSha256": sha256(old_path.read_bytes()),
                "newStockSha256": sha256(new_path.read_bytes()),
                "frozen307MemberSha256": sha256(frozen),
                "outputMemberSha256": sha256(merged),
                "oldHeaderSha256": sha256(old_header),
                "newHeaderSha256": sha256(new_header),
                "frozen307HeaderSha256": sha256(frozen_header),
                "oldNonPolicyRecords": len(old_other),
                "frozen307NonPolicyRecords": len(frozen_other),
                "newNonPolicyRecords": len(new_other),
                "frozen307PolicyRecords": len(frozen_policy),
                "frozen307PolicyBytes": sum(len(raw) for _, raw in frozen_policy),
                "frozen307PolicySha256": sha256(b"".join(raw for _, raw in frozen_policy)),
                "nonPolicySequenceSha256": sha256(b"".join(raw for _, raw in new_other)),
                "nonPolicyOldBaselineMatchedInOrder": True,
            })
    require(set(replacements) == expected_names, "merge replacement set differs from expected tuning members")
    return replacements, receipts


def write_archive(members, replacements):
    temp_path = OUTPUT_TAR.with_suffix(".tar.tmp")
    with tarfile.open(temp_path, "w", format=tarfile.USTAR_FORMAT, encoding="utf-8", errors="strict") as out:
        for info, old_data in members:
            data = replacements.get(info.name, old_data)
            clone = copy.copy(info)
            clone.size = len(data)
            out.addfile(clone, io.BytesIO(data))
    os.replace(temp_path, OUTPUT_TAR)


def verify_output():
    baseline = archive_members(BASELINE_TAR)
    output = archive_members(OUTPUT_TAR)
    require([info.name for info, _ in output] == [info.name for info, _ in baseline],
            "output archive member order/set differs from frozen307")
    changed = []
    output_by_name = {info.name: (info, data) for info, data in output}
    baseline_by_name = {info.name: (info, data) for info, data in baseline}
    tuning_names = tar_tuning_names(baseline)
    for info, data in baseline:
        out_info, out_data = output_by_name[info.name]
        for field in METADATA_FIELDS:
            require(getattr(out_info, field) == getattr(info, field),
                    f"tar metadata changed for {info.name}: {field}")
        if info.name in tuning_names:
            changed.append(info.name)
            require(out_data != data, f"expected tuning member did not change: {info.name}")
        else:
            require(out_data == data and out_info.size == info.size,
                    f"non-tuning tar member changed: {info.name}")
    require(set(changed) == tuning_names, "changed member set differs from tuning files")

    for directory, modules in POLICY_MODULES.items():
        for name in sorted({Path(member).name for member in tuning_names if f"/{directory}/" in member}):
            tar_name = f"{TAR_PREFIX[directory]}{name}"
            frozen = baseline_by_name[tar_name][1]
            output_bytes = output_by_name[tar_name][1]
            old_header, old_records = chunks(OLD_TUNING / name)
            new_header, new_records = chunks(NEW_TUNING / name)
            frozen_header, frozen_records = parse_bytes(frozen)
            result_header, result_records = parse_bytes(output_bytes)
            old_other, _ = records_by_policy(old_records, modules)
            frozen_other, frozen_policy = records_by_policy(frozen_records, modules)
            new_other, _ = records_by_policy(new_records, modules)
            result_other, result_policy = records_by_policy(result_records, modules)
            require(frozen_header == old_header and frozen_other == old_other,
                    f"frozen307 did not match old stock before merge: {tar_name}")
            require(result_header == new_header and result_other == new_other and result_policy == frozen_policy,
                    f"output parse invariant failed: {tar_name}")
            require(frozen_policy and len(result_records) == len(new_other) + len(frozen_policy),
                    f"output policy/count invariant failed: {tar_name}")
    return {
        "status": "PASS",
        "memberCount": len(output),
        "tuningMembersChanged": len(changed),
        "nonTuningMembersByteAndMetadataIdentical": len(output) - len(changed),
        "outputTarSha256": sha256(OUTPUT_TAR.read_bytes()),
    }


def build():
    members = archive_members(BASELINE_TAR)
    replacements, files = tuning_merge(members)
    write_archive(members, replacements)
    check = verify_output()
    baseline_hash = sha256(BASELINE_TAR.read_bytes())
    manifest = {
        "format": 1,
        "device": "myron",
        "targetFirmware": "OS4.0.5.0",
        "offlineOnly": True,
        "runtimeTested": False,
        "sensorCalibrationChanged": False,
        "colorPolicySource": "complete frozen307 policy records, including existing304 compensation",
        "policySelection": {name: sorted(values) for name, values in POLICY_MODULES.items()},
        "parser": {
            "function": "prepare_original_awb_preferences.chunks",
            "source": str((PARSER_DIR / "prepare_original_awb_preferences.py").relative_to(ROOT)),
            "sourceSha256": sha256((PARSER_DIR / "prepare_original_awb_preferences.py").read_bytes()),
            "pythonVersion": platform.python_version(),
            "pythonExecutable": sys.executable,
        },
        "inputs": {
            "baselineTar": str(BASELINE_TAR.relative_to(ROOT)),
            "baselineTarSha256": baseline_hash,
            "oldStockDirectory": str(OLD_TUNING.relative_to(ROOT)),
            "newStockDirectory": str(NEW_TUNING.relative_to(ROOT)),
            "oldAndNewTuningFiles": 7,
        },
        "outputTar": str(OUTPUT_TAR.relative_to(ROOT)),
        "files": files,
        "memberDiffs": [
            {"member": name, "baselineSha256": sha256(dict((i.name, b) for i, b in members)[name]),
             "outputSha256": sha256(replacements[name]),
             "baselineBytes": len(dict((i.name, b) for i, b in members)[name]),
             "outputBytes": len(replacements[name])}
            for name in sorted(replacements)
        ],
        "validation": check,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    report = build()
    print(json.dumps(report["validation"], sort_keys=True))
