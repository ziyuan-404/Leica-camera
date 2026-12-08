#!/usr/bin/env python3
"""Assemble a host-only 307 module from frozen 304D and the verified 307 APK."""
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

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/history306-20261025"
BASE_TASK = ROOT / "work/color304-20261025"
FINALIZER_PATH = ROOT / "work/ai-sdsr274-20261022/finalize_candidate_package.py"
BUILD_SCRIPT = TASK / "build_307.py"
FROZEN_INPUTS = TASK / "frozen-inputs-304d-306.json"
FROZEN_INPUTS_SHA256 = "b963309dd74fda85c14da22f92212354f276b917da71b59320cc0c1c3cb33ee5"
BASE = BASE_TASK / "candidate304d/module"
BASE_ASSEMBLY = BASE_TASK / "assembly-receipt-304d.json"
APK_307 = TASK / "build-output-307/307/leica-camera-0.307-build307.apk"
APK_CLASSES_307 = APK_307.parent / "classes"
BUILD_RECEIPT_307 = TASK / "build-receipt-307.json"
HOST_VALIDATION_307 = TASK / "host-validation-307.json"
SOURCE_FREEZE_307 = TASK / "source-freeze-307.json"
CANDIDATE = TASK / "candidate307"
MODULE = CANDIDATE / "module"
ASSEMBLY_RECEIPT = TASK / "assembly-receipt-307.json"
OLD_APK = "Leica-camera-0.304-build304.apk"
NEW_APK = "Leica-camera-0.307-build307.apk"
SOURCE_INDEX = "source-scripts.json"
CHANGED_SHARED = {
    ".guard-proof", "README.md", "controls.zip", "customize.sh", "install.sha256",
    "module.prop", "runtime.sha256", "service.sh", SOURCE_INDEX,
}
EXPECTED_SCOPE = ["com.android.camera", "com.miui.mediaeditor"]


SPEC = importlib.util.spec_from_file_location("finalizer307", FINALIZER_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Cannot load existing module finalizer: {FINALIZER_PATH}")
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


def load_json(path: Path) -> dict | list:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Missing or unsafe input JSON: {path}")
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
    return sha_bytes(json.dumps(rows, ensure_ascii=False, sort_keys=True,
                                separators=(",", ":")).encode("utf-8"))


def file_hashes(root: Path) -> dict[str, str]:
    return {row["path"]: row["sha256"] for row in module_rows(root)}


def atomic_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    if temp.exists() or temp.is_symlink():
        raise RuntimeError(f"Temporary output exists: {temp}")
    mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else stat.S_IMODE(source.stat().st_mode)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with source.open("rb") as src, os.fdopen(fd, "wb") as dst:
            shutil.copyfileobj(src, dst, 4 * 1024 * 1024)
            dst.flush()
            os.fsync(dst.fileno())
        os.chmod(temp, mode)
        os.replace(temp, target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def atomic_text(path: Path, value: str) -> None:
    finalizer.atomic_write(path, value.encode("utf-8"))


def replace_once(path: Path, before: str, after: str, count: int) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(before) != count:
        raise RuntimeError(f"Unexpected version reference count in {path.name}: {before!r}")
    atomic_text(path, text.replace(before, after))


def verify_index(module: Path, name: str) -> dict[str, str]:
    index = module / name
    verified: dict[str, str] = {}
    for line in index.read_text(encoding="utf-8").splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2 or len(fields[0]) != 64:
            raise RuntimeError(f"Malformed {name} row: {line!r}")
        digest, relative = fields[0].lower(), fields[1].strip()
        if any(char not in "0123456789abcdef" for char in digest):
            raise RuntimeError(f"Malformed SHA256 in {name}: {digest!r}")
        path = module / relative
        if (relative.startswith("/") or ".." in Path(relative).parts or path.is_symlink() or
                not path.is_file() or relative in verified or sha(path) != digest):
            raise RuntimeError(f"Invalid or mismatched {name} entry: {relative}")
        verified[relative] = digest
    if not verified:
        raise RuntimeError(f"Empty index: {name}")
    return verified


def verify_runtime_signature(module: Path) -> None:
    import tempfile
    with tempfile.TemporaryDirectory(prefix="leica307-guard-") as temp_dir:
        index = Path(temp_dir) / "guard-index"
        index.write_bytes(b"LCIDX1\n" + (module / "runtime.sha256").read_bytes())
        finalizer.run(["openssl", "dgst", "-sha256", "-verify", finalizer.PUBLIC_KEY,
                       "-keyform", "DER", "-signature", module / ".guard-proof", index])


def verify_controls(module: Path) -> None:
    import zipfile
    scripts = sorted(path for path in module.glob("*.sh") if path.is_file())
    with zipfile.ZipFile(module / "controls.zip") as archive:
        if archive.namelist() != [path.name for path in scripts]:
            raise RuntimeError("controls.zip entry list does not match module shell scripts")
        for path in scripts:
            if archive.read(path.name) != path.read_bytes():
                raise RuntimeError(f"controls.zip is stale for {path.name}")


def verify_inputs() -> tuple[dict, dict[str, str], dict, dict]:
    build = load_json(BUILD_RECEIPT_307)
    host = load_json(HOST_VALIDATION_307)
    source = load_json(SOURCE_FREEZE_307)
    assembly_304d = load_json(BASE_ASSEMBLY)
    if sha(FROZEN_INPUTS) != FROZEN_INPUTS_SHA256:
        raise RuntimeError("Pinned 304D hash snapshot changed")
    frozen = load_json(FROZEN_INPUTS)
    rows = module_rows(BASE)
    base_hashes = {row["path"]: row["sha256"] for row in rows}
    if (rows != frozen["candidate304d"].get("rows") or
            tree_hash(rows) != frozen["candidate304d"].get("treeSHA256") or
            sha(BASE_ASSEMBLY) != frozen["artifacts"]["assemblyReceipt304d"]["sha256"]):
        raise RuntimeError("Frozen candidate304d/receipt differs from the pinned snapshot")
    for artifact in frozen["artifacts"].values():
        path = Path(artifact["path"])
        if path.is_symlink() or not path.is_file() or sha(path) != artifact["sha256"]:
            raise RuntimeError(f"Frozen 304 input changed: {path}")
    if (assembly_304d.get("status") != "PASS_HOST_ONLY" or
            assembly_304d.get("candidateModuleTreeSHA256") != tree_hash(rows)):
        raise RuntimeError("304D assembly receipt does not bind its frozen module")
    if ((build.get("versionCode"), build.get("versionName")) != (307, "0.307") or
            Path(str(build.get("apk", ""))).resolve() != APK_307.resolve() or
            build.get("apkSHA256") != sha(APK_307)):
        raise RuntimeError("307 build receipt does not bind the built APK")
    if (host.get("status") != "PASS_HOST_ONLY" or
            host.get("buildReceiptSHA256") != sha(BUILD_RECEIPT_307) or
            host.get("sourceReceiptSHA256") != sha(SOURCE_FREEZE_307) or
            host.get("phoneAccessed") is not False or host.get("zipBuilt") is not False):
        raise RuntimeError("307 host validation is missing or inconsistent")
    if ((source.get("versionCode"), source.get("versionName")) != (307, "0.307") or
            source.get("sourceCopyIndependentInodes") is not True or
            set(source.get("codeChanges", [])) != {"EditorTaskHistory.java", "GalleryMomentEntry.java"} or
            source.get("sourceDeltaVs306") != ["EditorTaskHistory.java"]):
        raise RuntimeError("307 source freeze does not describe the 304 and 306 two-step source delta")
    if sha(BASE / OLD_APK) != frozen["artifacts"]["apk304"]["sha256"]:
        raise RuntimeError("Frozen 304D module APK differs from exact frozen build APK")
    return frozen, base_hashes, build, host


def append_history_entry(module: Path, base_hash: str) -> dict:
    path = module / SOURCE_INDEX
    data = load_json(path)
    if not isinstance(data, list) or any(row.get("name") == "editor-task-history-307" for row in data):
        raise RuntimeError("source-scripts.json is not appendable from the frozen 304D state")
    entry = {
        "name": "editor-task-history-307", "versionCode": 307, "versionName": "0.307",
        "candidateNote": "Scope the stock editor task-history registration predicate to the original fw.d.a registrar frame; preserve the native factory and existing CN, device, and process gates; no DB schema, account, or expiry handling change.",
        "baseCandidate": "candidate304d", "baseCandidatePath": str(BASE),
        "baseCandidateTreeSHA256": base_hash,
        "baseAssemblyReceiptPath": str(BASE_ASSEMBLY), "baseAssemblyReceiptSHA256": sha(BASE_ASSEMBLY),
        "sourceFreezePath": str(SOURCE_FREEZE_307), "sourceFreezeSHA256": sha(SOURCE_FREEZE_307),
        "buildReceiptPath": str(BUILD_RECEIPT_307), "buildReceiptSHA256": sha(BUILD_RECEIPT_307),
        "changedSourceFiles": ["GalleryMomentEntry.java", "EditorTaskHistory.java"],
        "exactAPKMapping": {"registrationInitializer": "fw.d.a", "registrationPredicate": "rt.a.g",
                             "nativeFactory": "fw.b", "taskFragment": "uv.s",
                             "registry": "s50.j.a", "factoryInterface": "tp0.a",
                             "featureEnum": "s50.i/LEGENDARY"},
        "threadLocalRegistrarFrameOnly": True,
        "originalFactoryPathPreserved": True,
        "mainProcessOnly": True, "fourDeviceGatePreserved": True,
        "originalChinaRegionGatePreserved": True, "databaseSchemaChanged": False,
        "accountHandlingChanged": False, "taskExpiryHandlingChanged": False,
        "profilesUnchanged": True, "nativeAndCfaPayloadsUnchanged": True,
        "originalCameraAndEditorApksUnchanged": True,
        "deviceVerified": False, "runtimeVerified": False,
    }
    data.append(entry)
    atomic_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    if load_json(path)[:-1] != load_json(BASE / SOURCE_INDEX):
        raise RuntimeError("Historical source entries changed while appending the 307 record")
    return entry


def preflight() -> dict:
    frozen, base_hashes, build, _ = verify_inputs()
    if CANDIDATE.exists() or CANDIDATE.is_symlink() or ASSEMBLY_RECEIPT.exists() or ASSEMBLY_RECEIPT.is_symlink():
        raise RuntimeError("Refusing to overwrite candidate307 or its assembly receipt")
    props = finalizer.parse_props(BASE / "module.prop")
    if (props.get("id"), props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) != (
            "leica_camera_nezha28", "Leica camera", "0.304", "304", "酷安kobbin"):
        raise RuntimeError("Frozen 304D module identity/version mismatch")
    return {"status": "PREFLIGHT_PASS", "baseModuleTreeSHA256": frozen["candidate304d"]["treeSHA256"],
            "buildReceiptSHA256": sha(BUILD_RECEIPT_307), "apkSHA256": build["apkSHA256"],
            "moduleFileCount": len(base_hashes), "expectedChangedPaths": sorted(CHANGED_SHARED | {OLD_APK, NEW_APK}),
            "phoneAccessed": False, "zipBuilt": False}


def assemble() -> dict:
    preflight()
    frozen, base_hashes, build, _ = verify_inputs()
    stage = TASK / f".candidate307-stage-{os.getpid()}"
    if stage.exists() or stage.is_symlink():
        raise RuntimeError(f"Refusing existing staging path: {stage}")
    stage.mkdir()
    committed = False
    try:
        module = stage / "module"
        shutil.copytree(BASE, module, copy_function=os.link)
        (module / OLD_APK).unlink()
        atomic_copy(APK_307, module / NEW_APK)
        replace_once(module / "customize.sh", "Leica camera 0.304", "Leica camera 0.307", 1)
        replace_once(module / "customize.sh", OLD_APK, NEW_APK, 2)
        replace_once(module / "service.sh", "ready:$target:0.304", "ready:$target:0.307", 1)

        props_path = module / "module.prop"
        props = finalizer.parse_props(props_path)
        if (props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) != (
                "Leica camera", "0.304", "304", "酷安kobbin"):
            raise RuntimeError("Candidate304D module properties differ from the pinned baseline")
        props["version"] = "0.307"
        props["versionCode"] = "307"
        props["description"] = "307测试版：保留冻结304D全部profile与成像载荷；限定原厂编辑任务历史factory注册帧；待本机回归。"
        atomic_text(props_path, "\n".join(f"{key}={value}" for key, value in props.items()) + "\n")

        readme_path = module / "README.md"
        readme = readme_path.read_text(encoding="utf-8")
        old_heading = "# Leica camera 0.304 四机 M9 色彩实验版"
        if readme.count(old_heading) != 1:
            raise RuntimeError("Frozen 304D README heading changed")
        readme = readme.replace(old_heading, "# Leica camera 0.307 编辑任务历史测试版（承接304D）", 1)
        author_line = "作者：酷安kobbin。\n\n"
        note = ("本版从冻结304D继续，仅在原厂fw.d.a注册帧内用ThreadLocal临时放行原生rt.a.g谓词，"
                "由原厂路径创建并注册任务历史factory；"
                "不改任务数据库结构、账户处理或任务有效期逻辑。此处为封装说明，实际设备回归结果见本轮记录。\n\n")
        if readme.count(author_line) != 1:
            raise RuntimeError("Frozen 304D README author section changed")
        atomic_text(readme_path, readme.replace(author_line, author_line + note, 1))
        provenance = append_history_entry(module, frozen["candidate304d"]["treeSHA256"])

        finalizer.write_controls(module, lite=False)
        finalizer.seal(module)
        for path in sorted(module.glob("*.sh")):
            finalizer.run(["sh", "-n", path])
        js_files = sorted(module.rglob("*.js"))
        for path in js_files:
            finalizer.run(["node", "--check", path])
        indexes = {name: verify_index(module, name)
                   for name in ("runtime.sha256", "install.sha256", "payload.sha256")}
        verify_runtime_signature(module)
        verify_controls(module)
        p_check = finalizer.run([
            finalizer.JAVA, "-cp", APK_CLASSES_307,
            "com.kobbin.leicaflavor.P", "--check", module,
        ]).strip()

        after_hashes = file_hashes(module)
        removed, added = base_hashes.keys() - after_hashes.keys(), after_hashes.keys() - base_hashes.keys()
        changed = {name for name in base_hashes.keys() & after_hashes.keys()
                   if base_hashes[name] != after_hashes[name]}
        if removed != {OLD_APK} or added != {NEW_APK} or changed != CHANGED_SHARED:
            raise RuntimeError(f"Candidate307 delta differs from allowlist: removed={sorted(removed)} added={sorted(added)} changed={sorted(changed)}")
        for name in (set(base_hashes) & set(after_hashes)) - changed:
            if os.stat(BASE / name).st_ino != os.stat(module / name).st_ino:
                raise RuntimeError(f"Unchanged file was not hardlinked from frozen 304D: {name}")
        for name in changed:
            if os.stat(BASE / name).st_ino == os.stat(module / name).st_ino:
                raise RuntimeError(f"Changed file still aliases frozen 304D: {name}")
        if after_hashes[NEW_APK] != build["apkSHA256"]:
            raise RuntimeError("Candidate307 module APK differs from the verified build APK")
        if after_hashes["payload.sha256"] != base_hashes["payload.sha256"]:
            raise RuntimeError("Candidate307 changed the frozen payload checksum index")
        for path, digest in base_hashes.items():
            if path.startswith("profiles/") or path in {"original-camera.apk", "original-editor.apk"}:
                if after_hashes.get(path) != digest:
                    raise RuntimeError(f"Frozen profile or original APK changed: {path}")
        props_after = finalizer.parse_props(module / "module.prop")
        if (props_after.get("name"), props_after.get("version"), props_after.get("versionCode"),
                props_after.get("author")) != ("Leica camera", "0.307", "307", "酷安kobbin"):
            raise RuntimeError("Candidate307 module identity/version mismatch")
        if any(sha(Path(item["path"])) != item["sha256"]
               for item in frozen["artifacts"].values()):
            raise RuntimeError("A frozen 304D input changed during assembly")

        os.replace(stage, CANDIDATE)
        committed = True
        final_module = CANDIDATE / "module"
        receipt = {
            "status": "PASS_HOST_ONLY", "versionCode": 307, "versionName": "0.307",
            "candidateModule": str(final_module), "candidateModuleTreeSHA256": tree_hash(module_rows(final_module)),
            "base304dModule": str(BASE), "base304dModuleTreeSHA256": frozen["candidate304d"]["treeSHA256"],
            "base304dAssemblyReceipt": str(BASE_ASSEMBLY), "base304dAssemblyReceiptSHA256": sha(BASE_ASSEMBLY),
            "frozen304dInputs": str(FROZEN_INPUTS), "frozen304dInputsSHA256": FROZEN_INPUTS_SHA256,
            "buildReceipt": str(BUILD_RECEIPT_307), "buildReceiptSHA256": sha(BUILD_RECEIPT_307),
            "hostValidation": str(HOST_VALIDATION_307), "hostValidationSHA256": sha(HOST_VALIDATION_307),
            "sourceFreeze": str(SOURCE_FREEZE_307), "sourceFreezeSHA256": sha(SOURCE_FREEZE_307),
            "provenanceEntry": provenance, "removedModulePaths": sorted(removed),
            "addedModulePaths": sorted(added), "changedModulePaths": sorted(changed),
            "runtimeIndexSHA256": sha(final_module / "runtime.sha256"),
            "installIndexSHA256": sha(final_module / "install.sha256"),
            "payloadIndexSHA256": sha(final_module / "payload.sha256"),
            "runtimeIndexEntries": len(indexes["runtime.sha256"]),
            "installIndexEntries": len(indexes["install.sha256"]),
            "payloadIndexEntries": len(indexes["payload.sha256"]),
            "runtimeSignatureVerified": True, "controlsZipVerified": True,
            "controlsZipRegeneratedFor307References": True,
            "hardlinkedUnchangedFiles": True, "changedFilesUseIndependentInodes": True,
            "profileAndOriginalApkBytesIdenticalTo304D": True,
            "shellSyntaxFiles": len(list(final_module.glob("*.sh"))),
            "javascriptSyntaxFiles": len(js_files), "pCheck": p_check, "pCheckSucceeded": True,
            "phoneAccessed": False, "deviceVerified": False, "zipBuilt": False,
        }
        finalizer.atomic_write(ASSEMBLY_RECEIPT, (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return receipt
    finally:
        if not committed and stage.exists() and not stage.is_symlink():
            shutil.rmtree(stage)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write candidate307/module and host-only receipt")
    args = parser.parse_args()
    print(json.dumps(assemble() if args.apply else preflight(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
