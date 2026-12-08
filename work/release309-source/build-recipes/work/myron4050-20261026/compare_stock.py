#!/usr/bin/env python3
"""Compare a Myron ODM tree with the frozen full307 stock fingerprints."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE = ROOT / "work/history306-20261025/candidate307/module/profiles/myron-os4040"
DEFAULT_OLD_STOCK = ROOT / "work/release231-20261018/myron/odm"
CORE_PATH = "lib64/hw/camera.qcom.core.so"
HEX_SHA256 = re.compile(r"[0-9a-fA-F]{64}\Z")
MANIFEST_LINE = re.compile(r"([0-9a-fA-F]{64})  (.+)\Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_relative_path(raw: str) -> str:
    if not raw or raw.startswith("/") or "\\" in raw:
        raise ValueError(f"unsafe manifest path: {raw!r}")
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise ValueError(f"unsafe manifest path: {raw!r}")
    parts = raw.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"unsafe manifest path: {raw!r}")
    if raw != raw.strip():
        raise ValueError(f"unsafe manifest path: {raw!r}")
    return PurePosixPath(*parts).as_posix()


def parse_manifest(text: str, label: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line:
            continue
        match = MANIFEST_LINE.fullmatch(line)
        if not match:
            raise ValueError(f"{label}:{line_number}: malformed SHA-256 manifest entry")
        digest, raw_path = match.groups()
        rel = safe_relative_path(raw_path)
        if rel in entries:
            raise ValueError(f"{label}:{line_number}: duplicate manifest path: {rel}")
        entries[rel] = digest.lower()
    return entries


def read_core_digest(profile: Path) -> str:
    content = (profile / "core.sha256").read_text(encoding="ascii").strip()
    if not HEX_SHA256.fullmatch(content):
        raise ValueError(f"{profile / 'core.sha256'}: expected one 64-digit SHA-256 digest")
    return content.lower()


def resolve_manifest_target(root: Path, rel: str) -> Path:
    # Resolve parents and links before reading so a manifest cannot escape its ODM root.
    base = root.resolve(strict=False)
    try:
        target = (base / PurePosixPath(rel)).resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"cannot safely resolve manifest path {rel!r}: {exc}") from exc
    if not target.is_relative_to(base):
        raise ValueError(f"manifest path resolves outside ODM root: {rel!r}")
    return base / PurePosixPath(rel)


def object_digest(path: Path) -> tuple[str, str]:
    mode = path.lstat().st_mode
    if stat.S_ISREG(mode):
        return "file", sha256_file(path)
    if stat.S_ISLNK(mode):
        target_mode = path.stat().st_mode
        if stat.S_ISREG(target_mode):
            return "symlink", sha256_file(path)
    raise ValueError(f"manifest entry is not a regular file or symlink: {path}")


def compare_expected(root: Path, entries: dict[str, str], odm_root: Path | None = None) -> dict[str, object]:
    base = root.resolve(strict=False)
    boundary = (odm_root or root).resolve(strict=False)
    if not base.is_relative_to(boundary):
        raise ValueError(f"manifest directory resolves outside ODM root: {root}")
    result: dict[str, object] = {"expectedCount": len(entries), "matches": [], "changed": [], "missing": []}
    for rel, expected in sorted(entries.items()):
        target = resolve_manifest_target(base, rel)
        try:
            kind, actual = object_digest(target)
        except FileNotFoundError:
            result["missing"].append({"path": rel, "expected": expected, "actual": None})
            continue
        record = {"path": rel, "expected": expected, "actual": actual, "kind": kind}
        result["matches" if actual == expected else "changed"].append(record)
    return result


def compare_core(root: Path, expected: str) -> dict[str, object]:
    target = resolve_manifest_target(root, CORE_PATH)
    try:
        kind, actual = object_digest(target)
    except FileNotFoundError:
        return {"path": CORE_PATH, "expected": expected, "actual": None, "status": "missing"}
    return {
        "path": CORE_PATH,
        "expected": expected,
        "actual": actual,
        "kind": kind,
        "status": "match" if expected == actual else "changed",
    }


def inventory_item(path: Path, rel: str) -> dict[str, str] | None:
    mode = path.lstat().st_mode
    if stat.S_ISREG(mode):
        return {"path": rel, "kind": "file", "sha256": sha256_file(path)}
    if stat.S_ISLNK(mode):
        target = os.readlink(path)
        return {
            "path": rel,
            "kind": "symlink",
            "target": target,
            "sha256": hashlib.sha256(os.fsencode(target)).hexdigest(),
        }
    return None


def collect_scope(root: Path, scope: str) -> dict[str, dict[str, str]]:
    """Inventory regular files and symlinks without following symlinked directories."""
    start = root / scope
    try:
        mode = start.lstat().st_mode
    except FileNotFoundError:
        return {}
    inventory: dict[str, dict[str, str]] = {}

    def add(path: Path, rel: str) -> None:
        item = inventory_item(path, rel)
        if item is not None:
            inventory[rel] = item

    if stat.S_ISLNK(mode) or stat.S_ISREG(mode):
        add(start, scope)
    elif stat.S_ISDIR(mode):
        def walk(directory: Path, prefix: str) -> None:
            with os.scandir(directory) as entries:
                for entry in sorted(entries, key=lambda item: item.name):
                    rel = f"{prefix}/{entry.name}"
                    path = Path(entry.path)
                    if entry.is_symlink():
                        add(path, rel)
                    elif entry.is_dir(follow_symlinks=False):
                        walk(path, rel)
                    elif entry.is_file(follow_symlinks=False):
                        add(path, rel)
        walk(start, scope)
    return inventory


def inventory_diff(old: dict[str, dict[str, str]], new: dict[str, dict[str, str]]) -> dict[str, list[dict[str, object]]]:
    added: list[dict[str, object]] = []
    removed: list[dict[str, object]] = []
    changed: list[dict[str, object]] = []
    for rel in sorted(old.keys() | new.keys()):
        if rel not in old:
            added.append({"path": rel, "new": new[rel]})
        elif rel not in new:
            removed.append({"path": rel, "old": old[rel]})
        elif old[rel] != new[rel]:
            changed.append({"path": rel, "old": old[rel], "new": new[rel]})
    return {"added": added, "removed": removed, "changed": changed}


def load_profile(profile: Path) -> tuple[str, dict[str, str], dict[str, str]]:
    profile = profile.resolve(strict=True)
    if not profile.is_dir():
        raise ValueError(f"profile is not a directory: {profile}")
    core = read_core_digest(profile)
    native = parse_manifest((profile / "stock-native.sha256").read_text(encoding="utf-8"), "stock-native.sha256")
    config = parse_manifest((profile / "stock-config.sha256").read_text(encoding="utf-8"), "stock-config.sha256")
    return core, native, config


def require_root(path: Path, label: str) -> Path:
    root = path.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"{label} is not a directory: {root}")
    return root


def safe_output_path(output: Path, inputs: list[Path]) -> Path:
    dest = output.resolve(strict=False)
    current_file = (ROOT / ".codex/tasks/current.md").resolve(strict=False)
    protected = [current_file, (ROOT / "work/history306-20261025/candidate307/module").resolve(strict=True)]
    protected.extend(inputs)
    for source in protected:
        if dest == source or source.is_dir() and source in dest.parents:
            raise ValueError(f"refusing to write output inside protected input: {source}")
    return dest


def build_report(stock_root: Path, old_stock_root: Path, profile: Path) -> dict[str, object]:
    expected_core, native, config = load_profile(profile)
    stock_root = require_root(stock_root, "new stock root")
    old_stock_root = require_root(old_stock_root, "old stock root")
    roots = {"old": old_stock_root, "new": stock_root}
    checks: dict[str, object] = {}
    for label, root in roots.items():
        checks[label] = {
            "core": compare_core(root, expected_core),
            "native": compare_expected(root, native, root),
            "config": compare_expected(root / "etc/camera", config, root),
        }

    inventories: dict[str, object] = {}
    for scope in ("lib64", "etc/camera"):
        old_inventory = collect_scope(old_stock_root, scope)
        new_inventory = collect_scope(stock_root, scope)
        inventories[scope] = {
            "old": [old_inventory[key] for key in sorted(old_inventory)],
            "new": [new_inventory[key] for key in sorted(new_inventory)],
            **inventory_diff(old_inventory, new_inventory),
        }
    return {
        "schemaVersion": 1,
        "profile": str(profile.resolve()),
        "oldStockRoot": str(old_stock_root),
        "newStockRoot": str(stock_root),
        "expectedCoreSha256": expected_core,
        "fingerprintChecks": checks,
        "inventories": inventories,
    }


def self_test() -> None:
    digest = hashlib.sha256(b"same").hexdigest()
    changed_digest = hashlib.sha256(b"other").hexdigest()
    assert parse_manifest(f"{digest}  lib64/match.so\n", "test") == {"lib64/match.so": digest}
    for bad in (
        f"{digest}  ../escape\n",
        f"{digest}  /absolute\n",
        f"{digest}  lib64\\escape\n",
        f"{digest}  lib64/a\n{digest}  lib64/a\n",
        "not-a-digest  lib64/a\n",
    ):
        try:
            parse_manifest(bad, "test")
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted invalid manifest: {bad!r}")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "lib64").mkdir()
        (root / "lib64/match.so").write_bytes(b"same")
        (root / "lib64/change.so").write_bytes(b"new")
        (root / "lib64/real.so").write_bytes(b"same")
        (root / "lib64/link.so").symlink_to("real.so")
        (root / "lib64/dangling.so").symlink_to("not-present.so")
        checks = compare_expected(root, {
            "lib64/match.so": digest,
            "lib64/change.so": changed_digest,
            "lib64/link.so": digest,
            "lib64/dangling.so": digest,
            "lib64/missing.so": digest,
        })
        assert [item["path"] for item in checks["matches"]] == ["lib64/link.so", "lib64/match.so"]
        assert next(item for item in checks["matches"] if item["path"] == "lib64/link.so")["kind"] == "symlink"
        assert [item["path"] for item in checks["changed"]] == ["lib64/change.so"]
        assert [item["path"] for item in checks["missing"]] == ["lib64/dangling.so", "lib64/missing.so"]

        outside = Path(tempfile.gettempdir()) / (root.name + "-outside")
        (root / "lib64/outside.so").symlink_to(outside)
        try:
            compare_expected(root, {"lib64/outside.so": digest})
        except ValueError as exc:
            assert "outside ODM root" in str(exc)
        else:
            raise AssertionError("accepted symlink escaping ODM root")

        old = {"lib64/same": {"path": "lib64/same", "kind": "file", "sha256": digest}}
        assert inventory_diff(old, dict(old)) == {"added": [], "removed": [], "changed": []}
        new = {
            "lib64/same": {"path": "lib64/same", "kind": "file", "sha256": changed_digest},
            "lib64/added": {"path": "lib64/added", "kind": "file", "sha256": digest},
        }
        diff = inventory_diff(old, new)
        assert [item["path"] for item in diff["changed"]] == ["lib64/same"]
        assert [item["path"] for item in diff["added"]] == ["lib64/added"]
        assert diff["removed"] == []
    print("self-test: OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-root", type=Path, help="newly extracted ODM root")
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="frozen full307 profile")
    parser.add_argument("--old-stock-root", type=Path, default=DEFAULT_OLD_STOCK)
    parser.add_argument("--output", type=Path, help="write deterministic JSON report here")
    parser.add_argument("--self-test", action="store_true", help="run small assert-based checks")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.stock_root is None:
        parser.error("--stock-root is required unless --self-test is used")
    if args.output is None:
        parser.error("--output is required unless --self-test is used")
    try:
        profile = args.profile.resolve(strict=True)
        stock_root = require_root(args.stock_root, "new stock root")
        old_stock_root = require_root(args.old_stock_root, "old stock root")
        output = safe_output_path(args.output, [profile, stock_root, old_stock_root])
        report = build_report(stock_root, old_stock_root, profile)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"compare_stock: {exc}", file=sys.stderr)
        return 2
    print(f"report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
