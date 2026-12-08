#!/usr/bin/env python3
"""Review-gated Full 275 / Lite 276 module finalizer and candidate ZIP packager.

Run without --apply for a read-only plan. --apply is intentionally required;
Root should review the script and all inputs before creating sealed outputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/ai-sdsr274-20261022"
FULL_INPUT = TASK / "full-controls-candidate"
FULL_NATIVE = TASK / "native-split-candidate/pandora-os4020-native.js"
FULL_NATIVE_RECEIPT = TASK / "native-split-candidate/harbo-relocation-candidate-receipt.json"
FULL_BUILD = TASK / "full275-build-result.json"
LITE_BUILD = TASK / "lite276-build-result.json"
BASELINE_BUILD = ROOT / "work/perf274-20261022/build274-result.json"
PUBLIC_KEY = ROOT / "sh/.leica-signing/public.der"
PRIVATE_KEY = ROOT / "sh/.leica-signing/private.pem"
EXPECTED_CERT = "f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5"
JAVA = Path("/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java")
JDK = JAVA.parent.parent
BT = Path("/Users/kobbin/.local/android-sdk/build-tools/34.0.0")
RUNTIME_EXCLUDED = {".guard-proof", "README.md", "install.sha256", "payload.tar",
                    "payload.sha256", "runtime.sha256"}
OLD_HARBO_COMMENT = (
    "  # The private nezha28 libharbo is algo 2.1.6 while this device ships the 2.1.2\n"
    "  # harbo_sr_config.json, so AISP SR init aborted and digitally zoomed Legend\n"
    "  # snapshots rendered black. Ship the matching original harbo config and models.\n"
)
NEW_HARBO_COMMENT = (
    "  # Stage P1 JSON on Pandora's private path; other profiles keep the global\n"
    "  # P1 JSON copy. Keep P1 model and tone overlays unchanged for this test.\n"
)
GLOBAL_JSON_COPY = '  cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"\n'
CONFIG_COPY_BRANCH = '''  if ! private_harbo_split_profile; then
    cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"
  fi
'''
RESTART_ANCHOR = (
    "# Mounts are private to this module; the original partitions are never written.\n"
    "am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1\n"
)
PRIVATE_STAGE = '''private_harbo_split_profile() {
  [ "${PROFILE_DIR:-}" = "$MODDIR/profiles/pandora-os4020" ]
}
stage_private_harbo_json() {
  private_harbo_split_profile || return 0
  private_harbo_source=$MODDIR/harbo/harbo_sr_config.json
  private_harbo_destination=/data/vendor/lc/harbo.json
  private_harbo_tmp=/data/vendor/lc/.harbo.json.tmp.$$
  private_harbo_expected=a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f
  [ -d /data/vendor/lc ] && [ ! -L /data/vendor/lc ] || return 1
  [ -f "$private_harbo_source" ] && [ ! -L "$private_harbo_source" ] || return 1
  [ ! -L "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_destination" ] || [ -f "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_tmp" ] && [ ! -L "$private_harbo_tmp" ] || return 1
  private_harbo_source_sha=$(sha256sum "$private_harbo_source" | cut -d' ' -f1)
  [ "$private_harbo_source_sha" = "$private_harbo_expected" ] || return 1
  cp "$private_harbo_source" "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chmod 0644 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chcon u:object_r:vendor_file:s0 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_tmp_sha=$(sha256sum "$private_harbo_tmp" | cut -d' ' -f1)
  if [ "$private_harbo_tmp_sha" != "$private_harbo_expected" ]; then
    rm -f "$private_harbo_tmp"
    return 1
  fi
  mv -f "$private_harbo_tmp" "$private_harbo_destination" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_readback_sha=$(sha256sum "$private_harbo_destination" | cut -d' ' -f1)
  [ "$private_harbo_readback_sha" = "$private_harbo_expected" ] || return 1
  private_harbo_label=$(ls -Zd "$private_harbo_destination" 2>/dev/null | awk '{print $1}')
  [ "$private_harbo_label" = u:object_r:vendor_file:s0 ] || return 1
  echo "PRIVATE_HARBO_JSON_READY sha=$private_harbo_readback_sha label=$private_harbo_label"
}
if ! stage_private_harbo_json; then
  echo 'PRIVATE_HARBO_JSON_STAGE_FAILED'
  exit 1
fi
'''


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic_write(path: Path, data: bytes) -> None:
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    if temp.exists():
        raise RuntimeError(f"temporary path exists: {temp}")
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temp, mode)
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def run(args: list[object]) -> str:
    env = dict(os.environ, JAVA_HOME=str(JDK), PATH=str(JAVA.parent) + os.pathsep + os.environ["PATH"])
    return subprocess.run([str(x) for x in args], check=True, capture_output=True,
                          text=True, env=env).stdout


def parse_props(path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)


def tree_files(root: Path) -> dict[str, Path]:
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise RuntimeError(f"symlink in module: {path.relative_to(root)}")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = path
    return result


def replace_once(text: str, before: str, after: str, label: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"{label}: expected one anchor, got {text.count(before)}")
    return text.replace(before, after, 1)


def transform_full_service(text: str) -> str:
    if "private_harbo_split_profile() {" in text:
        raise RuntimeError("service already has the Pandora JSON route")
    text = replace_once(text, GLOBAL_JSON_COPY, CONFIG_COPY_BRANCH, "global P1 JSON copy")
    text = replace_once(text, OLD_HARBO_COMMENT, NEW_HARBO_COMMENT, "Harbo config comment")
    text = replace_once(text, RESTART_ANCHOR, PRIVATE_STAGE + RESTART_ANCHOR,
                        "pre-provider-restart stage point")
    if text.count('cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"') != 1:
        raise RuntimeError("non-Pandora global P1 JSON fallback was changed")
    if text.count('cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"') != 1:
        raise RuntimeError("P1 model/tone overlay changed")
    return text


def check_profile_route(service: str, profiles: Path) -> dict[str, str]:
    profile_guard = 'private_harbo_split_profile() {\n  [ "${PROFILE_DIR:-}" = "$MODDIR/profiles/pandora-os4020" ]\n}'
    if service.count(profile_guard) != 1:
        raise RuntimeError("Pandora-only service guard missing")
    routes = {}
    for directory in sorted(p for p in profiles.iterdir() if p.is_dir()):
        expected = directory.name == "pandora-os4020"
        code = 'private_harbo_split_profile() { [ "${PROFILE_DIR:-}" = "$MODDIR/profiles/pandora-os4020" ]; }; private_harbo_split_profile'
        result = subprocess.run(["/bin/sh", "-c", code], env=dict(
            os.environ, MODDIR="/module", PROFILE_DIR=f"/module/profiles/{directory.name}"),
            capture_output=True)
        if (result.returncode == 0) != expected:
            raise RuntimeError(f"profile route guard failed: {directory.name}")
        routes[directory.name] = "pandora-private-stock-json" if expected else "global-P1-json"
    if routes.get("pandora-os4020") != "pandora-private-stock-json" or any(
        route != "global-P1-json" for name, route in routes.items() if name != "pandora-os4020"
    ):
        raise RuntimeError("profile routing contract failed")
    return routes


def write_controls(module: Path, lite: bool) -> None:
    target = module / "controls.zip"
    temp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    scripts = sorted(p for p in module.glob("*.sh") if p.is_file())
    if lite and any(p.name == "editor-install.sh" for p in scripts):
        raise RuntimeError("Lite must exclude editor-install.sh")
    with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in scripts:
            info = zipfile.ZipInfo(p.name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IMODE(p.stat().st_mode) | 0o100000) << 16
            z.writestr(info, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    os.chmod(temp, stat.S_IMODE(target.stat().st_mode))
    os.replace(temp, target)
    with zipfile.ZipFile(target) as z:
        if z.namelist() != [p.name for p in scripts] or any(z.read(p.name) != p.read_bytes() for p in scripts):
            raise RuntimeError("controls.zip does not exactly match root shell scripts")


def seal(module: Path) -> None:
    atomic_write(module / "install.sha256", "".join(
        f"{sha(module / name)}  {name}\n" for name in ("customize.sh", "README.md")).encode())
    runtime = sorted(p.relative_to(module).as_posix() for p in module.rglob("*")
                     if p.is_file() and p.name not in RUNTIME_EXCLUDED)
    atomic_write(module / "runtime.sha256", "".join(
        f"{sha(module / name)}  {name}\n" for name in runtime).encode())
    proof_input = module.parent / ".guard-input"
    proof_input.write_bytes(b"LCIDX1\n" + (module / "runtime.sha256").read_bytes())
    proof = module / ".guard-proof"
    tmp = module / f".guard-proof.{os.getpid()}.tmp"
    try:
        run(["openssl", "dgst", "-sha256", "-sign", PRIVATE_KEY, "-out", tmp, proof_input])
        os.replace(tmp, proof)
        run(["openssl", "dgst", "-sha256", "-verify", PUBLIC_KEY, "-keyform", "DER",
             "-signature", proof, proof_input])
    finally:
        proof_input.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)


def verify_apk(build: dict, version: int, variant: str, apk: Path, baseline: dict) -> dict:
    assert build.get("versionCode") == version and build.get("versionName") == f"0.{version}"
    assert build.get("variant") == variant
    assert not build.get("phoneVerified", False) and not build.get("formalZipBuilt", False)
    assert build.get("applicationLabel") == build.get("launcherLabel") == "Leica camera"
    assert build.get("originalCameraApkModified") is False
    assert build.get("signerCertificateSHA256") == EXPECTED_CERT
    assert build.get("iconResourceSHA256") == baseline.get("iconResourceSHA256")
    expected_scope = ["com.android.camera"] if variant == "lite" else ["com.android.camera", "com.miui.mediaeditor"]
    assert build.get("scope") == expected_scope, build.get("scope")
    apk_path = Path(build["apk"]).resolve()
    assert apk_path.is_file() and apk_path == apk.resolve()
    assert sha(apk_path) == build.get("apkSHA256")
    expected_name = f"leica-camera-0.{version}-build{version}.apk"
    assert apk_path.name == expected_name
    badging = run([BT / "aapt", "dump", "badging", apk_path])
    assert f"versionCode='{version}' versionName='0.{version}'" in badging
    assert "application-label:'Leica camera'" in badging
    assert "label='Leica camera'" in next(line for line in badging.splitlines() if line.startswith("launchable-activity:"))
    assert "application-icon-160:'res/mipmap-anydpi-v26/ic_launcher.xml'" in badging
    sig = run([BT / "apksigner", "verify", "--print-certs", apk_path])
    cert = re.search(r"Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)", sig)
    assert cert and cert.group(1).lower() == EXPECTED_CERT
    return {"path": str(apk_path), "sha256": sha(apk_path), "certificateSHA256": cert.group(1).lower()}


def finalize(mode: str, source_module: Path, build_path: Path, classes: Path) -> dict:
    version, old_version, variant = (275, 274, "full") if mode == "full" else (276, 275, "lite")
    output = TASK / ("package275-candidate" if mode == "full" else "package276-candidate")
    module = output / "module"
    zip_name = f"Leica-camera-0.{version}-build{version}-{variant.title()}-Candidate-KernelSU.zip"
    archive = output / zip_name
    zip_dest = ROOT / "zip" / zip_name
    receipt_path = TASK / f"{version}-{variant}-package-receipt.json"
    for path in (output, archive, zip_dest, zip_dest.with_suffix(".zip.sha256"), receipt_path):
        if path.exists():
            raise RuntimeError(f"refusing to overwrite {path}")
    if not source_module.is_dir() or not build_path.is_file() or not classes.is_dir():
        raise RuntimeError("module, APK build receipt, or version-matched Java classes are missing")
    build = json.loads(build_path.read_text())
    baseline = json.loads(BASELINE_BUILD.read_text())
    name_old = f"Leica-camera-0.{old_version}-build{old_version}.apk"
    name_new = f"Leica-camera-0.{version}-build{version}.apk"
    if mode == "full":
        if FULL_NATIVE_RECEIPT.is_file():
            native_receipt = json.loads(FULL_NATIVE_RECEIPT.read_text())
        else:
            raise RuntimeError("native split receipt missing")
        assert native_receipt["output"]["path"] == str(FULL_NATIVE)
        assert sha(FULL_NATIVE) == native_receipt["output"]["sha256"]
        assert native_receipt["patchContract"]["rva"] == "0x2b0b99"
        assert native_receipt["patchContract"]["new"] == "/data/vendor/lc/harbo.json"
        assert native_receipt["profileScopeReason"].startswith("Only the live pandora-os4020 profile")
    elif not (source_module / "profiles/pandora-os4020/scripts/native.js").is_file():
        raise RuntimeError("Lite source must be prepared from the finalized Full module")

    props = parse_props(source_module / "module.prop")
    assert (props.get("id"), props.get("name"), props.get("version"), props.get("versionCode"), props.get("author")) == (
        "leica_camera_nezha28", "Leica camera", f"0.{old_version}", str(old_version), "酷安kobbin")
    if mode == "full":
        assert (source_module / name_old).is_file()
    else:
        assert not any(source_module.glob("Leica-camera-*.apk")), "prepare_lite must exclude Full APK"

    output.mkdir(parents=True)
    shutil.copytree(source_module, module, copy_function=os.link)
    apk = Path(build["apk"]).resolve()
    apk_evidence = verify_apk(build, version, variant, apk, baseline)
    (module / name_old).unlink(missing_ok=True)
    os.link(apk, module / name_new)

    if mode == "full":
        native_rel = "profiles/pandora-os4020/scripts/native.js"
        old_native = sha(module / native_rel)
        assert old_native == native_receipt["baseline"]["sha256"]
        atomic_write(module / native_rel, FULL_NATIVE.read_bytes())
        assert sha(module / native_rel) == native_receipt["output"]["sha256"]
        service_path = module / "service.sh"
        original_service = service_path.read_text()
        assert "gallery_provider_health() {" in original_service and "gallery_refresh_capabilities" in original_service
        service = transform_full_service(original_service)
        old_ready = f'echo "ready:$target:0.{old_version}" > "$RUNDIR/status"'
        service = replace_once(service, old_ready,
                               f'echo "ready:$target:0.{version}" > "$RUNDIR/status"', "runtime version status")
        if service.count("gallery_provider_health() {") != original_service.count("gallery_provider_health() {"):
            raise RuntimeError("health-check block was altered")
        atomic_write(service_path, service.encode())
        rows = json.loads((module / "source-scripts.json").read_text())
        matches = [row for row in rows if row.get("name") == "native-pandora-os4020"]
        assert len(matches) == 1
        row = matches[0]
        assert row["modulePath"] == native_rel and row["profile"] == "pandora-os4020"
        row["previousNative274"] = {"source": row["source"], "sha256": row["sha256"], "version": "0.274"}
        row["source"] = str(FULL_NATIVE)
        row["sha256"] = sha(FULL_NATIVE)
        row["candidateNote"] = "Only pandora-os4020 adds the guarded private Harbo JSON route; all other profiles keep the global P1 JSON overlay. This path change is device-unverified."
        row["nativeSplitReceipt"] = str(FULL_NATIVE_RECEIPT)
        row["nativeSplitReceiptSha256"] = sha(FULL_NATIVE_RECEIPT)
        atomic_write(module / "source-scripts.json", (json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode())
        routes = check_profile_route(service, module / "profiles")
    else:
        service_path = module / "service.sh"
        service = service_path.read_text()
        if "private_harbo_split_profile() {" not in service:
            raise RuntimeError("Lite lost the Full Pandora-only Harbo profile guard")
        old_ready = f'echo "ready:$target:0.{old_version}" > "$RUNDIR/status"'
        service = replace_once(service, old_ready,
                               f'echo "ready:$target:0.{version}" > "$RUNDIR/status"', "Lite runtime version status")
        atomic_write(service_path, service.encode())
        routes = check_profile_route(service, module / "profiles")

    custom_path = module / "customize.sh"
    custom = custom_path.read_text()
    custom = replace_once(custom, f"Leica camera 0.{old_version}", f"Leica camera 0.{version}", "installer display version")
    if custom.count(name_old) != 2:
        raise RuntimeError(f"installer APK path: expected two anchors, got {custom.count(name_old)}")
    custom = custom.replace(name_old, name_new)
    if mode == "lite":
        if 'com.miui.mediaeditor' in custom or (module / "editor-install.sh").exists() or (module / "original-editor.apk").exists():
            raise RuntimeError("Lite candidate still contains editor install artifacts")
    atomic_write(custom_path, custom.encode())

    props["version"] = f"0.{version}"
    props["versionCode"] = str(version)
    props["description"] = (
        "Full候选：未实机验收；Harbo私有JSON仅pandora-os4020，其余profile保留P1配置。"
        if mode == "full" else
        "Lite候选：未实机验收；仅相机LSPosed范围；Harbo私有JSON仅pandora-os4020。"
    )
    atomic_write(module / "module.prop", ("\n".join(f"{k}={v}" for k, v in props.items()) + "\n").encode())
    readme = (
        f"# Leica camera 0.{version} {variant.title()} candidate\n\n"
        "作者：酷安kobbin。此 ZIP 是工程候选，尚未完成本版实机验收。\n\n"
        + ("包含 Gallery readiness 候选流程。Harbo JSON 分流严格只适用于 `pandora-os4020`：该 profile 使用已核验的 `/data/vendor/lc/harbo.json`，其余 profile 继续使用全局 P1 JSON；P1 model/tone overlay 保持原样。Native HDSR 路径调整同样只编入 pandora-os4020。不能据此推断其他固件/profile 已适配。\n\n"
           if mode == "full" else
           "移除了相册二次增强的应用/模块接入，只保留相机 scope。Harbo JSON 分流严格只适用于 `pandora-os4020`；其余 profile 继续使用全局 P1 JSON。不能据此推断其他固件/profile 已适配。\n\n")
        + "APK 标签、图标资源、签名和模块完整性封印均在主机构建检查；本版完整包尚未实机验收，不主张本版设备安装、Gallery 状态或成片已通过。"
    )
    atomic_write(module / "README.md", readme.encode())
    write_controls(module, mode == "lite")
    seal(module)

    for path in module.glob("*.sh"):
        run(["sh", "-n", path])
    js_files = sorted(module.rglob("*.js"))
    for path in js_files:
        run(["node", "--check", path])
    p_check = run([JAVA, "-cp", classes, "com.kobbin.leicaflavor.P", "--check", module]).strip()
    # Java P and OpenSSL independently validate the sealed runtime index.
    with tempfile.TemporaryDirectory() as d:
        indexed = Path(d) / "guard-index"
        indexed.write_bytes(b"LCIDX1\n" + (module / "runtime.sha256").read_bytes())
        run(["openssl", "dgst", "-sha256", "-verify", PUBLIC_KEY, "-keyform", "DER",
             "-signature", module / ".guard-proof", indexed])
    assert sha(module / name_new) == build["apkSHA256"]
    props_out = parse_props(module / "module.prop")
    assert (props_out["name"], props_out["version"], props_out["versionCode"], props_out["author"]) == (
        "Leica camera", f"0.{version}", str(version), "酷安kobbin")
    before_tars = {n: sha(p) for n, p in tree_files(source_module).items() if n.endswith(".tar")}
    after_tars = {n: sha(p) for n, p in tree_files(module).items() if n.endswith(".tar")}
    assert before_tars == after_tars, "profile/payload tar content changed during packaging"

    base_files = tree_files(source_module)
    final_files = tree_files(module)
    assert set(final_files) == (set(base_files) - ({name_old} if mode == "full" else set())) | {name_new}
    allowed = {".guard-proof", "README.md", "controls.zip", "customize.sh", "install.sha256",
                "module.prop", "runtime.sha256", "service.sh", name_old, name_new}
    if mode == "full":
        allowed |= {"source-scripts.json", "profiles/pandora-os4020/scripts/native.js"}
    changed = {name for name in base_files.keys() & final_files.keys()
               if sha(base_files[name]) != sha(final_files[name])}
    if changed != allowed - {name_old, name_new}:
        raise RuntimeError(f"module delta outside contract: {sorted(changed ^ (allowed - {name_old, name_new}))}")
    for name in base_files.keys() & final_files.keys() - allowed:
        if os.stat(base_files[name]).st_ino != os.stat(final_files[name]).st_ino:
            raise RuntimeError(f"unchanged file was copied instead of hardlinked: {name}")

    names = sorted(final_files)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for name in names:
            p = module / name
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info._compresslevel = 3
            info.external_attr = (stat.S_IMODE(p.stat().st_mode) | 0o100000) << 16
            with p.open("rb") as src, z.open(info, "w", force_zip64=True) as dst:
                shutil.copyfileobj(src, dst, 4 * 1024 * 1024)
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == names
        for name in names:
            h = hashlib.sha256()
            with z.open(name) as f:
                for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
                    h.update(block)
            assert h.hexdigest() == sha(module / name), name
    zip_sha = sha(archive)
    (ROOT / "zip").mkdir(exist_ok=True)
    os.link(archive, zip_dest)
    assert archive.samefile(zip_dest)
    sidecar = archive.with_suffix(".zip.sha256")
    sidecar.write_text(f"{zip_sha}  {zip_name}\n")
    os.link(sidecar, zip_dest.with_suffix(".zip.sha256"))
    receipt = {
        "passed": True, "status": "host-built candidate; not device-verified",
        "mode": variant, "versionCode": version, "versionName": f"0.{version}",
        "module": str(module), "zip": str(zip_dest), "zipSHA256": zip_sha,
        "zipBytes": archive.stat().st_size, "zipEntries": len(names), "zipHardlinkedToProjectZip": archive.samefile(zip_dest),
        "apk": apk_evidence, "pCheck": p_check, "shellSyntax": "passed", "javascriptSyntaxFiles": len(js_files),
        "profileHarboRoutes": routes, "payloadTarHashes": before_tars,
        "deviceVerified": False, "phoneVerified": False, "formalRelease": False,
        "performanceOrPhotoClaims": "none; host packaging checks only",
    }
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    return receipt


def self_check() -> dict:
    text = FULL_INPUT.joinpath("service.sh").read_text()
    transformed = transform_full_service(text)
    routes = check_profile_route(transformed, FULL_INPUT / "profiles")
    assert "gallery_provider_health() {" in transformed and "gallery_refresh_capabilities" in transformed
    assert "private_harbo_expected=a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f" in transformed
    assert transformed.count('cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"') == 1
    return {"passed": True, "noPackageCreated": True, "serviceHealthBlockRetained": True,
            "profileRoutes": routes, "serviceAnchorTransform": "passed"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("full", "lite"), nargs="?")
    parser.add_argument("--module-in", type=Path)
    parser.add_argument("--apk-result", type=Path)
    parser.add_argument("--classes", type=Path)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--apply", action="store_true", help="required to write sealed module/ZIP outputs")
    args = parser.parse_args()
    if args.self_check:
        print(json.dumps(self_check(), ensure_ascii=False, indent=2))
        return
    if not args.mode:
        parser.error("mode is required unless --self-check is used")
    if not args.apply:
        result = {"mode": args.mode, "applyRequired": True,
                  "moduleInput": str((args.module_in or (FULL_INPUT if args.mode == "full" else TASK / "lite276-prep/lite-controls-candidate")).resolve()),
                  "apkResult": str((args.apk_result or (FULL_BUILD if args.mode == "full" else LITE_BUILD)).resolve()),
                  "classes": str(args.classes.resolve()) if args.classes else "required version-matched P classes"}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    module_in = (args.module_in or (FULL_INPUT if args.mode == "full" else TASK / "lite276-prep/lite-controls-candidate")).resolve()
    build_path = (args.apk_result or (FULL_BUILD if args.mode == "full" else LITE_BUILD)).resolve()
    classes = (args.classes or (ROOT / f"work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261008/lsposed/{275 if args.mode == 'full' else 276}/classes")).resolve()
    print(json.dumps(finalize(args.mode, module_in, build_path, classes), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
