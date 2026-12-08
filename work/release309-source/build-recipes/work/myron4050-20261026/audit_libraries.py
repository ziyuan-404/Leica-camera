#!/usr/bin/env python3
"""Read-only ELF ABI evidence for native files changed since frozen full307."""
import argparse
import hashlib
import io
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple

from elftools.common.exceptions import ELFError
from elftools.elf.elffile import ELFFile


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COMPARISON = ROOT / "work/myron4050-20261026/stock-comparison.json"
DEFAULT_OLD_ROOT = ROOT / "work/release231-20261018/myron/odm"
DEFAULT_NEW_ROOT = ROOT / "work/myron4050-20261026/stock/odm"
DEFAULT_OUTPUT = ROOT / "work/myron4050-20261026/library-abi-comparison.json"
ALLOC_FLAG = 0x2
SAFE_PATH = re.compile(r"[A-Za-z0-9._+@/-]+\Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_relpath(raw: str) -> str:
    if not SAFE_PATH.fullmatch(raw) or raw.startswith("/"):
        raise ValueError("unsafe path in stock comparison: {!r}".format(raw))
    parts = raw.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("unsafe path in stock comparison: {!r}".format(raw))
    return PurePosixPath(*parts).as_posix()


def section_record(section: Any, elf: Any, index: int, occurrence: int) -> Dict[str, Any]:
    section_type = section["sh_type"]
    flags = int(section["sh_flags"])
    content_hash = None if section_type == "SHT_NOBITS" else sha256(section.data())
    return {
        "name": section.name,
        "occurrence": occurrence,
        "index": index,
        "type": str(section_type),
        "flags": flags,
        "allocatable": bool(flags & ALLOC_FLAG),
        "address": int(section["sh_addr"]),
        "offset": int(section["sh_offset"]),
        "size": int(section["sh_size"]),
        "alignment": int(section["sh_addralign"]),
        "entrySize": int(section["sh_entsize"]),
        "link": int(section["sh_link"]),
        "info": int(section["sh_info"]),
        "contentSha256": content_hash,
    }


def build_id(elf: Any) -> Optional[str]:
    for section in elf.iter_sections():
        if section.name != ".note.gnu.build-id":
            continue
        for note in section.iter_notes():
            if note["n_type"] == "NT_GNU_BUILD_ID":
                desc = note["n_desc"]
                return desc.hex() if isinstance(desc, bytes) else str(desc).lower()
    return None


def defined_symbols(elf: Any) -> Optional[List[Dict[str, Any]]]:
    table = elf.get_section_by_name(".dynsym")
    if table is None:
        return None
    result = []
    for symbol in table.iter_symbols():
        entry = symbol.entry
        section_index = entry["st_shndx"]
        if section_index == "SHN_UNDEF":
            continue
        section_name = str(section_index)
        if isinstance(section_index, int) and section_index < elf.num_sections():
            section_name = elf.get_section(section_index).name
        info, other = entry["st_info"], entry["st_other"]
        result.append({
            "name": symbol.name,
            "value": int(entry["st_value"]),
            "size": int(entry["st_size"]),
            "binding": str(info["bind"]),
            "type": str(info["type"]),
            "visibility": str(other["visibility"]),
            "sectionIndex": section_index,
            "section": section_name,
        })
    return result


def dynamic_info(elf: Any) -> Dict[str, Any]:
    needed, soname, rpath, runpath = [], [], [], []
    found = False
    for section in elf.iter_sections():
        if section["sh_type"] != "SHT_DYNAMIC":
            continue
        found = True
        for tag in section.iter_tags():
            kind = tag.entry["d_tag"]
            if kind == "DT_NEEDED":
                needed.append(tag.needed)
            elif kind == "DT_SONAME":
                soname.append(tag.soname)
            elif kind == "DT_RPATH":
                rpath.append(tag.rpath)
            elif kind == "DT_RUNPATH":
                runpath.append(tag.runpath)
    return {"available": found, "needed": needed, "soname": soname, "rpath": rpath, "runpath": runpath}


def inspect_elf(data: bytes) -> Dict[str, Any]:
    if not data.startswith(b"\x7fELF"):
        return {"parseStatus": "non-ELF", "reason": "missing ELF magic"}
    try:
        elf = ELFFile(io.BytesIO(data))
        sections: Dict[Tuple[str, int], Dict[str, Any]] = {}
        occurrence: Dict[str, int] = defaultdict(int)
        for index, section in enumerate(elf.iter_sections()):
            ordinal = occurrence[section.name]
            occurrence[section.name] += 1
            sections[(section.name, ordinal)] = section_record(section, elf, index, ordinal)
        return {
            "parseStatus": "elf",
            "elf": {
                "class": int(elf.elfclass),
                "littleEndian": bool(elf.little_endian),
                "machine": str(elf["e_machine"]),
                "type": str(elf["e_type"]),
                "entry": int(elf["e_entry"]),
                "buildId": build_id(elf),
            },
            "sections": sections,
            "symbols": defined_symbols(elf),
            "dynamic": dynamic_info(elf),
        }
    except (ELFError, ValueError, IndexError, KeyError, OSError, EOFError, TypeError, struct.error) as exc:
        return {"parseStatus": "invalid-ELF", "reason": "{}: {}".format(type(exc).__name__, exc)}


SECTION_LAYOUT_FIELDS = ("type", "flags", "address", "offset", "size", "alignment", "entrySize", "link", "info")
SYMBOL_META_FIELDS = ("binding", "type", "visibility", "section")


def section_equal(old: Dict[str, Any], new: Dict[str, Any]) -> Tuple[bool, Optional[bool]]:
    layout_equal = all(old[key] == new[key] for key in SECTION_LAYOUT_FIELDS)
    if old["contentSha256"] is None and new["contentSha256"] is None:
        bytes_equal = None
        same_content = old["type"] == new["type"] == "SHT_NOBITS"
    else:
        bytes_equal = old["contentSha256"] == new["contentSha256"]
        same_content = bytes_equal
    return layout_equal and same_content, bytes_equal


def compare_sections(old: Dict[Tuple[str, int], Dict[str, Any]], new: Dict[Tuple[str, int], Dict[str, Any]]) -> Dict[str, Any]:
    rows, loadable = [], []
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if a is None:
            status = "added"
            layout_equal, bytes_equal = False, False
        elif b is None:
            status = "removed"
            layout_equal, bytes_equal = False, False
        else:
            identical, bytes_equal = section_equal(a, b)
            layout_equal = all(a[field] == b[field] for field in SECTION_LAYOUT_FIELDS)
            status = "identical" if identical else "changed"
        row = {
            "key": {"name": key[0], "occurrence": key[1]},
            "status": status,
            "layoutEqual": layout_equal,
            "bytesEqual": bytes_equal,
            "old": a,
            "new": b,
        }
        rows.append(row)
        if (a and a["allocatable"]) or (b and b["allocatable"]):
            loadable.append(row)
    counts = Counter(row["status"] for row in loadable)
    return {
        "all": rows,
        "loadableSectionEquality": {
            "oldCount": sum(1 for row in loadable if row["old"] is not None),
            "newCount": sum(1 for row in loadable if row["new"] is not None),
            "identical": counts["identical"],
            "changed": counts["changed"],
            "added": counts["added"],
            "removed": counts["removed"],
            "details": loadable,
        },
    }


def symbol_sort_key(symbol: Dict[str, Any]) -> Tuple[Any, ...]:
    return tuple(symbol[key] for key in ("value", "size", "binding", "type", "visibility", "section"))


def compare_symbols(old: Optional[List[Dict[str, Any]]], new: Optional[List[Dict[str, Any]]]) -> Dict[str, Any]:
    if old is None or new is None:
        return {
            "available": old is not None and new is not None,
            "oldAvailable": old is not None,
            "newAvailable": new is not None,
            "oldDefinedCount": len(old) if old is not None else None,
            "newDefinedCount": len(new) if new is not None else None,
            "added": [], "removed": [], "addressChanges": [], "addressShiftHistogram": {},
            "sizeChanges": [], "metadataChanges": [], "unchanged": None,
        }
    old_names: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    new_names: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for symbol in old:
        old_names[symbol["name"]].append(symbol)
    for symbol in new:
        new_names[symbol["name"]].append(symbol)
    added, removed, address_changes, size_changes, metadata_changes = [], [], [], [], []
    shifts: Counter = Counter()
    unchanged = 0
    for name in sorted(old_names.keys() | new_names.keys()):
        old_group = sorted(old_names.get(name, []), key=symbol_sort_key)
        new_group = sorted(new_names.get(name, []), key=symbol_sort_key)
        paired = min(len(old_group), len(new_group))
        removed.extend(old_group[paired:])
        added.extend(new_group[paired:])
        for old_symbol, new_symbol in zip(old_group[:paired], new_group[:paired]):
            delta = new_symbol["value"] - old_symbol["value"]
            changed = False
            if delta:
                address_changes.append({"name": name, "old": old_symbol, "new": new_symbol, "delta": delta})
                shifts[delta] += 1
                changed = True
            if old_symbol["size"] != new_symbol["size"]:
                size_changes.append({"name": name, "old": old_symbol, "new": new_symbol,
                                     "delta": new_symbol["size"] - old_symbol["size"]})
                changed = True
            fields = [field for field in SYMBOL_META_FIELDS if old_symbol[field] != new_symbol[field]]
            if fields:
                metadata_changes.append({"name": name, "fields": fields, "old": old_symbol, "new": new_symbol})
                changed = True
            if not changed:
                unchanged += 1
    return {
        "available": True,
        "oldDefinedCount": len(old),
        "newDefinedCount": len(new),
        "pairedCount": sum(min(len(old_names[name]), len(new_names[name]))
                            for name in old_names.keys() & new_names.keys()),
        "addedCount": len(added),
        "removedCount": len(removed),
        "addressChangeCount": len(address_changes),
        "sizeChangeCount": len(size_changes),
        "metadataChangeCount": len(metadata_changes),
        "unchangedCount": unchanged,
        "added": added,
        "removed": removed,
        "addressChanges": address_changes,
        "addressShiftHistogram": {str(delta): shifts[delta] for delta in sorted(shifts)},
        "sizeChanges": size_changes,
        "metadataChanges": metadata_changes,
    }


def compare_pair(old_data: bytes, new_data: bytes) -> Dict[str, Any]:
    old, new = inspect_elf(old_data), inspect_elf(new_data)
    row: Dict[str, Any] = {
        "oldFile": {"size": len(old_data), "sha256": sha256(old_data), "parseStatus": old["parseStatus"]},
        "newFile": {"size": len(new_data), "sha256": sha256(new_data), "parseStatus": new["parseStatus"]},
        "oldReason": old.get("reason"),
        "newReason": new.get("reason"),
    }
    if old["parseStatus"] != "elf" or new["parseStatus"] != "elf":
        row["status"] = "non-ELF" if "non-ELF" in (old["parseStatus"], new["parseStatus"]) else "invalid-ELF"
        row["oldElf"] = old.get("elf")
        row["newElf"] = new.get("elf")
        return row
    section_diff = compare_sections(old["sections"], new["sections"])
    symbols = compare_symbols(old["symbols"], new["symbols"])
    old_text = next((row for row in old["sections"].values() if row["name"] == ".text"), None)
    new_text = next((row for row in new["sections"].values() if row["name"] == ".text"), None)
    text_equal = None
    if old_text is not None and new_text is not None:
        text_equal = old_text["size"] == new_text["size"] and old_text["contentSha256"] == new_text["contentSha256"]
    deps_equal = old["dynamic"]["needed"] == new["dynamic"]["needed"]
    build_id_changed = old["elf"]["buildId"] != new["elf"]["buildId"]
    if text_equal is True:
        classification = "text-byte-identical"
    elif text_equal is False and symbols["addressChangeCount"]:
        classification = "changed-text-with-export-address-shifts"
    elif text_equal is False:
        classification = "changed-text"
    else:
        classification = "no-comparable-text-section"
    row.update({
        "status": "elf",
        "oldElf": old["elf"],
        "newElf": new["elf"],
        "buildIdChanged": build_id_changed,
        "likelyRecompiled": bool(build_id_changed and text_equal is False),
        "classification": classification,
        "text": {
            "old": old_text,
            "new": new_text,
            "byteIdentical": text_equal,
        },
        "sections": section_diff["all"],
        "loadableSectionEquality": section_diff["loadableSectionEquality"],
        "dependencies": {
            "old": old["dynamic"],
            "new": new["dynamic"],
            "neededEqual": deps_equal,
            "addedNeeded": [item for item in new["dynamic"]["needed"] if item not in old["dynamic"]["needed"]],
            "removedNeeded": [item for item in old["dynamic"]["needed"] if item not in new["dynamic"]["needed"]],
        },
        "symbols": symbols,
    })
    return row


def pinned_changed_paths(comparison: Dict[str, Any]) -> List[Dict[str, str]]:
    checks = comparison["fingerprintChecks"]
    old_checks = checks["old"]["native"]
    new_checks = checks["new"]["native"]
    old_records = {item["path"]: item["actual"] for item in old_checks["matches"] + old_checks["changed"]}
    new_records = {item["path"]: item["actual"] for item in new_checks["matches"] + new_checks["changed"]}
    rows = []
    for item in new_checks["changed"]:
        rel = safe_relpath(item["path"])
        old_hash, new_hash = old_records.get(rel), item.get("actual")
        if not old_hash or not new_hash:
            raise ValueError("missing pinned old/new hash for changed native input: {}".format(rel))
        if new_records.get(rel) != new_hash:
            raise ValueError("inconsistent new hash records for: {}".format(rel))
        rows.append({"path": rel, "oldSha256": old_hash, "newSha256": new_hash})
    return sorted(rows, key=lambda item: item["path"])


def compare_files(old_root: Path, new_root: Path, pins: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    reports = []
    for pin in pins:
        old_path, new_path = old_root / pin["path"], new_root / pin["path"]
        old_data, new_data = old_path.read_bytes(), new_path.read_bytes()
        old_hash, new_hash = sha256(old_data), sha256(new_data)
        if old_hash != pin["oldSha256"] or new_hash != pin["newSha256"]:
            raise ValueError("input hash differs from stock comparison for {}: old={} new={}".format(
                pin["path"], old_hash, new_hash))
        report = compare_pair(old_data, new_data)
        report["path"] = pin["path"]
        report["pinnedOldSha256"] = pin["oldSha256"]
        report["pinnedNewSha256"] = pin["newSha256"]
        reports.append(report)
    return reports


def self_test(old_root: Path) -> None:
    core = old_root / "lib64/hw/camera.qcom.core.so"
    data = core.read_bytes()
    result = compare_pair(data, data)
    assert result["status"] == "elf"
    assert result["oldElf"]["buildId"] == result["newElf"]["buildId"]
    assert all(section["status"] == "identical" for section in result["sections"])
    assert result["loadableSectionEquality"]["changed"] == 0
    assert result["loadableSectionEquality"]["added"] == 0
    assert result["loadableSectionEquality"]["removed"] == 0
    assert result["dependencies"]["neededEqual"] is True
    symbols = result["symbols"]
    assert symbols["addedCount"] == symbols["removedCount"] == symbols["addressChangeCount"] == 0
    assert symbols["sizeChangeCount"] == symbols["metadataChangeCount"] == 0
    print("self-test: old core vs itself: sections, dependencies, and defined dynsym equal")


def summary(reports: List[Dict[str, Any]]) -> None:
    non_elf = [row["path"] for row in reports if row["status"] != "elf"]
    identical_text = [row["path"] for row in reports if row.get("text", {}).get("byteIdentical") is True]
    changed_text = [row["path"] for row in reports if row.get("text", {}).get("byteIdentical") is False]
    shifted = [row["path"] for row in reports if row.get("symbols", {}).get("addressChangeCount", 0)]
    recompiled = [row["path"] for row in reports if row.get("likelyRecompiled")]
    dep_changed = [row["path"] for row in reports if row.get("dependencies", {}).get("neededEqual") is False]
    print("native changed paths: {}; ELF: {}; non-ELF/invalid: {}".format(len(reports), len(reports) - len(non_elf), len(non_elf)))
    print(".text byte-identical: {} [{}]".format(len(identical_text), ", ".join(identical_text)))
    print(".text changed: {}; likely recompiled by build-id + .text evidence: {}".format(len(changed_text), len(recompiled)))
    print("defined dynsym address-shift paths: {}; dependency-list changes: {}".format(len(shifted), len(dep_changed)))
    if non_elf:
        print("non-ELF/invalid paths: " + ", ".join(non_elf))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-comparison", type=Path, default=DEFAULT_COMPARISON)
    parser.add_argument("--old-root", type=Path, default=DEFAULT_OLD_ROOT)
    parser.add_argument("--new-root", type=Path, default=DEFAULT_NEW_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        old_root, new_root = args.old_root.resolve(strict=True), args.new_root.resolve(strict=True)
        if args.self_test:
            self_test(old_root)
            return 0
        comparison_path = args.stock_comparison.resolve(strict=True)
        comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
        expected_old = Path(comparison["oldStockRoot"]).resolve(strict=True)
        expected_new = Path(comparison["newStockRoot"]).resolve(strict=True)
        if old_root != expected_old or new_root != expected_new:
            raise ValueError("comparison roots do not match stock-comparison.json")
        pins = pinned_changed_paths(comparison)
        reports = compare_files(old_root, new_root, pins)
        if len(reports) != 48:
            raise ValueError("expected 48 changed native files, found {}".format(len(reports)))
        payload = {
            "schemaVersion": 1,
            "comparison": "ELF sections, defined dynsym, address shifts, and dynamic dependencies; read-only evidence",
            "stockComparison": str(comparison_path),
            "stockComparisonSha256": sha256(comparison_path.read_bytes()),
            "oldRoot": str(old_root),
            "newRoot": str(new_root),
            "changedNativeCount": len(reports),
            "reports": reports,
        }
        output = args.output.resolve(strict=False)
        protected = [old_root, new_root, comparison_path,
                     ROOT / ".codex/tasks/current.md",
                     ROOT / "work/history306-20261025/candidate307/module"]
        if any(output == path or (path.is_dir() and path.resolve() in output.parents) for path in protected):
            raise ValueError("refusing to write output under a protected source tree")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, ELFError) as exc:
        print("audit_libraries: {}".format(exc), file=sys.stderr)
        return 2
    summary(reports)
    print("JSON: {}".format(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
