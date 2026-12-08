#!/usr/bin/env python3
"""Package candidate307 only after root supplies a bound, passing device selection."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import zipfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/history306-20261025"
MODULE = TASK / "candidate307/module"
ASSEMBLY_RECEIPT = TASK / "assembly-receipt-307.json"
BUILD_RECEIPT = TASK / "build-receipt-307.json"
HOST_VALIDATION = TASK / "host-validation-307.json"
CLASSES = TASK / "build-output-307/307/classes"
OUTPUT_DIR = TASK / "release307"
ZIP_NAME = "Leica-camera-0.307-build307-Editor-Task-History-Test-KernelSU.zip"
EVIDENCE_ZIP = OUTPUT_DIR / ZIP_NAME
EVIDENCE_SHA = EVIDENCE_ZIP.with_suffix(".zip.sha256")
PUBLIC_ZIP = ROOT / "zip" / ZIP_NAME
PUBLIC_SHA = PUBLIC_ZIP.with_suffix(".zip.sha256")
PACKAGE_RECEIPT = TASK / "307-package-receipt.json"
FINALIZER_PATH = ROOT / "work/ai-sdsr274-20261022/finalize_candidate_package.py"

SPEC = importlib.util.spec_from_file_location("finalizer307_package", FINALIZER_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Cannot load existing package finalizer: {FINALIZER_PATH}")
finalizer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(finalizer)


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


def module_rows(root: Path) -> list[dict]:
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError(f"Missing or unsafe module tree: {root}")
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(f"Symlink is not allowed in module: {path}")
        if path.is_file():
            rows.append({"path": path.relative_to(root).as_posix(),
                         "size": path.stat().st_size, "sha256": sha(path)})
    return rows


def tree_hash(rows: list[dict]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return sha_bytes(payload)


def verify_index(name: str) -> dict[str, str]:
    index = MODULE / name
    verified = {}
    for line in index.read_text(encoding="utf-8").splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2 or len(fields[0]) != 64:
            raise RuntimeError(f"Malformed {name} row: {line!r}")
        digest, relative = fields[0].lower(), fields[1].strip()
        target = MODULE / relative
        if (relative.startswith("/") or ".." in Path(relative).parts or
                target.is_symlink() or not target.is_file() or relative in verified or
                sha(target) != digest):
            raise RuntimeError(f"Invalid or mismatched {name} entry: {relative}")
        verified[relative] = digest
    if not verified:
        raise RuntimeError(f"Empty checksum index: {name}")
    return verified


def verify_runtime_signature() -> None:
    import tempfile
    with tempfile.TemporaryDirectory(prefix="leica307-package-guard-") as tmp:
        index = Path(tmp) / "guard-index"
        index.write_bytes(b"LCIDX1\n" + (MODULE / "runtime.sha256").read_bytes())
        finalizer.run(["openssl", "dgst", "-sha256", "-verify", finalizer.PUBLIC_KEY,
                       "-keyform", "DER", "-signature", MODULE / ".guard-proof", index])


def verify_controls() -> None:
    scripts = sorted(path for path in MODULE.glob("*.sh") if path.is_file())
    with zipfile.ZipFile(MODULE / "controls.zip") as archive:
        if archive.namelist() != [path.name for path in scripts]:
            raise RuntimeError("controls.zip inventory differs from root shell scripts")
        for path in scripts:
            if archive.read(path.name) != path.read_bytes():
                raise RuntimeError(f"controls.zip is stale for {path.name}")


def verify_device_selection(selection_path: Path) -> tuple[dict, dict, str]:
    selection = load_json(selection_path)
    device_ref = selection.get("deviceResult", {})
    if not isinstance(device_ref, dict) or not device_ref.get("path") or not device_ref.get("sha256"):
        raise RuntimeError("Selection must bind deviceResult.path and deviceResult.sha256")
    device_path = Path(str(device_ref["path"]))
    if not device_path.is_absolute():
        device_path = (selection_path.parent / device_path).resolve()
    device = load_json(device_path)
    rows = module_rows(MODULE)
    module_tree = tree_hash(rows)
    runtime_sha = sha(MODULE / "runtime.sha256")
    assembly_sha = sha(ASSEMBLY_RECEIPT)
    build_sha = sha(BUILD_RECEIPT)
    expected_selection = {
        "status": "PASS_DEVICE_ACCEPTANCE", "versionCode": 307, "versionName": "0.307",
        "module": str(MODULE), "candidateModuleTreeSHA256": module_tree,
        "runtimeIndexSHA256": runtime_sha,
        "assemblyReceiptSHA256": assembly_sha, "buildReceiptSHA256": build_sha,
    }
    for key, expected in expected_selection.items():
        actual = selection.get(key)
        if key == "module" and actual:
            actual = str(Path(str(actual)).resolve())
        if actual != expected:
            raise RuntimeError(f"Final selection {key} mismatch: {actual!r} != {expected!r}")
    device_sha = sha(device_path)
    if device_sha != device_ref["sha256"]:
        raise RuntimeError("Device result SHA does not match the final selection")
    device_expected = {
        "status": "PASS", "versionCode": 307,
        "candidateModuleTreeSHA256": module_tree, "runtimeIndexSHA256": runtime_sha,
        "phoneAccessed": True, "deviceVerified": True,
        "verifiedDevice": "pandora", "otherDevicesNotPhysicallyVerified": True,
        "existingEnhancementTasksVisible": True,
        "taskHistoryPersistsAfterEditorProcessRestart": True,
        "existingTaskKeysPreserved": True,
        "taskHistoryPersistsAfterEditorReopen": True, "finalScreenLocked": True,
    }
    for key, expected in device_expected.items():
        if device.get(key) != expected:
            raise RuntimeError(f"Device result {key} did not pass: {device.get(key)!r}")
    return selection, device, device_sha


def preflight(selection_path: Path) -> dict:
    selection, device, device_sha = verify_device_selection(selection_path)
    assembly = load_json(ASSEMBLY_RECEIPT)
    build = load_json(BUILD_RECEIPT)
    host = load_json(HOST_VALIDATION)
    props = finalizer.parse_props(MODULE / "module.prop")
    rows = module_rows(MODULE)
    module_tree = tree_hash(rows)
    if (assembly.get("status") != "PASS_HOST_ONLY" or
            assembly.get("versionCode") != 307 or
            assembly.get("candidateModuleTreeSHA256") != module_tree or
            build.get("versionCode") != 307 or
            build.get("apkSHA256") != sha(MODULE / "Leica-camera-0.307-build307.apk") or
            host.get("status") != "PASS_HOST_ONLY" or
            props.get("version") != "0.307" or props.get("versionCode") != "307" or
            props.get("author") != "酷安kobbin"):
        raise RuntimeError("Candidate307 build/assembly/module receipts disagree")
    if (MODULE / "Leica-camera-0.304-build304.apk").exists():
        raise RuntimeError("Candidate307 still contains the superseded 304 APK")
    for index in ("runtime.sha256", "install.sha256", "payload.sha256"):
        verify_index(index)
    verify_runtime_signature()
    verify_controls()
    finalizer.run([finalizer.JAVA, "-cp", CLASSES,
                   "com.kobbin.leicaflavor.P", "--check", MODULE])
    if any(path.exists() for path in (OUTPUT_DIR, EVIDENCE_ZIP, EVIDENCE_SHA,
                                      PUBLIC_ZIP, PUBLIC_SHA, PACKAGE_RECEIPT)):
        raise RuntimeError("Refusing to overwrite existing 307 package output")
    return {"status": "PACKAGE_PREFLIGHT_PASS", "selectionSHA256": sha(selection_path),
            "deviceResultSHA256": device_sha,
            "moduleTreeSHA256": module_tree,
            "runtimeIndexSHA256": sha(MODULE / "runtime.sha256"),
            "deviceVerified": True, "zipBuilt": False}


def package(selection_path: Path) -> dict:
    gate = preflight(selection_path)
    selection, device, device_sha = verify_device_selection(selection_path)
    rows = module_rows(MODULE)
    expected = {row["path"]: row["sha256"] for row in rows}
    OUTPUT_DIR.mkdir(parents=True)
    with zipfile.ZipFile(EVIDENCE_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for row in sorted(rows, key=lambda item: item["path"]):
            name = row["path"]
            path = MODULE / name
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info._compresslevel = 3
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                shutil.copyfileobj(source, target, 4 * 1024 * 1024)
    with zipfile.ZipFile(EVIDENCE_ZIP) as archive:
        if archive.namelist() != sorted(expected):
            raise RuntimeError("ZIP member inventory differs from candidate307")
        for name in archive.namelist():
            digest = hashlib.sha256()
            with archive.open(name) as member:
                for block in iter(lambda: member.read(4 * 1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != expected[name]:
                raise RuntimeError(f"ZIP member SHA mismatch: {name}")
    digest = sha(EVIDENCE_ZIP)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sidecar = EVIDENCE_SHA
    sidecar.write_text(f"{digest}  {EVIDENCE_ZIP.name}\n", encoding="utf-8")
    (ROOT / "zip").mkdir(exist_ok=True)
    os.link(EVIDENCE_ZIP, PUBLIC_ZIP)
    os.link(sidecar, PUBLIC_SHA)
    if not EVIDENCE_ZIP.samefile(PUBLIC_ZIP):
        raise RuntimeError("Published ZIP is not hardlinked to task evidence")
    receipt = {
        "versionCode": 307, "versionName": "0.307", "zip": str(PUBLIC_ZIP),
        "zipSHA256": digest, "zipBytes": EVIDENCE_ZIP.stat().st_size,
        "zipMemberCount": len(expected), "runtimeIndexSHA256": gate["runtimeIndexSHA256"],
        "module": str(MODULE), "moduleTreeSHA256": gate["moduleTreeSHA256"],
        "finalSelection": str(selection_path), "finalSelectionSHA256": gate["selectionSHA256"],
        "deviceResultSHA256": device_sha, "allMembersVerified": True,
        "zipHardlinkedToEvidence": True, "phoneVerified": True, "zipBuilt": True,
        "verifiedDevice": "pandora", "otherDevicesNotPhysicallyVerified": True,
    }
    finalizer.atomic_write(PACKAGE_RECEIPT,
                           (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, required=True,
                        help="root-supplied final-selection JSON that binds the passing device result")
    parser.add_argument("--apply", action="store_true", help="write the verified ZIP to evidence and zip/")
    args = parser.parse_args()
    result = package(args.selection.resolve()) if args.apply else preflight(args.selection.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
