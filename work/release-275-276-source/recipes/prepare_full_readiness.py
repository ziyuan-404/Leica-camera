#!/usr/bin/env python3
"""Prepare a reproducible, host-only Full Gallery-readiness candidate.

This copies 274 source and module inputs into isolated review trees, applies
exact anchored transforms, repacks candidate controls.zip, and runs static
self-checks. It does not build, seal, install, or access a device.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "work/repair267-m9-lens-match-20261022/app-src267"
DEFAULT_MODULE = ROOT / "work/perf274-20261022/package274-candidate/module"
DEFAULT_OUT = ROOT / "work/ai-sdsr274-20261022"
PROBE_METHOD = "leica_camera_gallery_ready_v1"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_rows(root: Path) -> list[dict[str, object]]:
    rows = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if path.is_symlink():
            raise RuntimeError(f"Symlink input is unsupported: {path}")
        rows.append({
            "path": path.relative_to(root).as_posix(),
            "size": path.stat().st_size,
            "sha256": sha256(path),
        })
    return rows


def tree_sha(rows: list[dict[str, object]]) -> str:
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def hardlink_copy(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination, copy_function=os.link)


def atomic_write(path: Path, data: bytes) -> None:
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    if temporary.exists():
        raise RuntimeError(f"Temporary path already exists: {temporary}")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one exact anchor, found {count}")
    return text.replace(old, new, 1)


def transform_java(text: str) -> str:
    helper_anchor = '''    static String key(String method) {
        if ("method_is_device_support_capabilities".equals(method)) return "method_is_legend_available";
        if ("method_is_legend_available".equals(method)) return "key_common_is_available";
        return null;
    }
'''
    helper = helper_anchor + '''    private static Bundle galleryReadyProbe(int callingUid,int providerPid) {
        if(!galleryReadyCallerAllowed(callingUid))return null;
        Bundle result=new Bundle();
        result.putBoolean("leica_gallery_ready",true);
        result.putInt("provider_pid",providerPid);
        return result;
    }
    private static boolean galleryReadyCallerAllowed(int callingUid) {
        return callingUid==0;
    }
'''
    text = replace_once(text, helper_anchor, helper, "Gallery root-only readiness helper")
    hook_anchor = '''            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if(key((String)p.args[0])!=null)report((String)p.args[0],"phase=request thread="+Thread.currentThread().getId());
            }
'''
    hook = '''            @Override protected void beforeHookedMethod(MethodHookParam p) {
                if("leica_camera_gallery_ready_v1".equals((String)p.args[0])) {
                    p.setResult(galleryReadyProbe(android.os.Binder.getCallingUid(),android.os.Process.myPid()));
                    return;
                }
                if(key((String)p.args[0])!=null)report((String)p.args[0],"phase=request thread="+Thread.currentThread().getId());
            }
'''
    text = replace_once(text, hook_anchor, hook, "Gallery readiness method before normal key handling")
    old_test = '''    public static void main(String[] args) {
        if(!"method_is_legend_available".equals(key("method_is_device_support_capabilities"))
                || !"key_common_is_available".equals(key("method_is_legend_available"))
                || !"other".equals(callerKind("PRIVATE_CALLER")) || !"other".equals(schemeKind("PRIVATE_SCHEME"))
                || key("method_is_xm_legend_available")!=null || key(null)!=null || key("")!=null)
            throw new AssertionError("Gallery provider contract whitelist");
        System.out.println("Gallery provider contract whitelist passed");
    }
'''
    new_test = '''    public static void main(String[] args) {
        if(!"method_is_legend_available".equals(key("method_is_device_support_capabilities"))
                || !"key_common_is_available".equals(key("method_is_legend_available"))
                || !"other".equals(callerKind("PRIVATE_CALLER")) || !"other".equals(schemeKind("PRIVATE_SCHEME"))
                || key("method_is_xm_legend_available")!=null || key(null)!=null || key("")!=null)
            throw new AssertionError("Gallery provider contract whitelist");
        if(!galleryReadyCallerAllowed(0)||galleryReadyCallerAllowed(1000)||galleryReadyCallerAllowed(2000))
            throw new AssertionError("non-root Gallery readiness must fail closed");
        System.out.println("Gallery provider contract and root-only caller gate checks passed");
    }
'''
    return replace_once(text, old_test, new_test, "Gallery readiness UID self-test")


def transform_editor_install(text: str) -> str:
    old_cache_block = '''  gallery_cache=/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml
  if [ -f "$gallery_cache" ]; then
    am force-stop --user 0 com.miui.gallery </dev/null >/dev/null 2>&1 || return 1
    [ -f "$MODDIR/gallery-capabilities-before.xml" ] || cp -p "$gallery_cache" "$MODDIR/gallery-capabilities-before.xml"
    rm -f "$gallery_cache" "$gallery_cache.bak"
    echo 'GALLERY_CAPABILITIES_REFRESHED'
  fi
'''
    text = replace_once(text, old_cache_block, "", "Move Gallery cache invalidation out of editor_prepare")
    anchor = "editor_prepare_locked() {\n"
    refresh = '''gallery_refresh_capabilities() {
  gallery_cache=/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml
  # Health was verified first; stop Gallery even when its XML cache is absent.
  am force-stop --user 0 com.miui.gallery </dev/null >/dev/null 2>&1 || return 1
  if [ -f "$gallery_cache" ]; then
    if [ ! -f "$MODDIR/gallery-capabilities-before.xml" ]; then
      cp -p "$gallery_cache" "$MODDIR/gallery-capabilities-before.xml" || return 1
    fi
  fi
  rm -f "$gallery_cache" "$gallery_cache.bak" || return 1
  echo 'GALLERY_CAPABILITIES_REFRESHED'
}
'''
    return replace_once(text, anchor, refresh + anchor, "Post-health Gallery refresh function")


def transform_service(text: str) -> str:
    text = replace_once(
        text,
        "# Refresh only Gallery's regenerable capability cache; the holder below owns\n"
        "# provider readiness and keeps the editor process bound while Gallery reopens.\n",
        "# Gallery remains pending until holder and installed-provider health both pass.\n"
        "# Refresh only the regenerable Gallery capability cache after that gate.\n",
        "Update Gallery readiness ordering comment",
    )
    anchor = "gallery_holder_start() {\n"
    health_functions = '''gallery_health_bundle_pid() {
  case "$1" in *'
'*) return 0;; esac
  printf '%s\\n' "$1" | sed -n \\
    -e 's/^Result: Bundle\\[{leica_gallery_ready=true, provider_pid=\\([0-9][0-9]*\\)}\\]$/\\1/p' \\
    -e 's/^Result: Bundle\\[{provider_pid=\\([0-9][0-9]*\\), leica_gallery_ready=true}\\]$/\\1/p'
}
gallery_provider_health() {
  health_pid_before=$(/system/bin/pidof com.miui.mediaeditor 2>/dev/null) || return 1
  case "$health_pid_before" in ''|*[!0-9]*) echo 'GALLERY_PROVIDER_HEALTH_BAD_INITIAL_PID'; return 1;; esac
  health_call_result=0
  health_output=$("$ROOT_BUSYBOX" timeout -k 1 5 /system/bin/content call --user 0 --uri content://com.miui.mediaeditor.api --method leica_camera_gallery_ready_v1 2>&1) || health_call_result=$?
  if [ "$health_call_result" != 0 ]; then
    echo 'GALLERY_PROVIDER_HEALTH_CALL_FAILED: bounded timeout or content error'
    return 1
  fi
  health_pid_after=$(/system/bin/pidof com.miui.mediaeditor 2>/dev/null) || return 1
  case "$health_pid_after" in ''|*[!0-9]*) echo 'GALLERY_PROVIDER_HEALTH_BAD_FINAL_PID'; return 1;; esac
  [ "$health_pid_before" = "$health_pid_after" ] || { echo 'GALLERY_PROVIDER_HEALTH_PID_CHANGED'; return 1; }
  health_bundle_pid=$(gallery_health_bundle_pid "$health_output")
  case "$health_bundle_pid" in ''|*[!0-9]*) echo 'GALLERY_PROVIDER_HEALTH_BAD_BUNDLE'; return 1;; esac
  [ "$health_bundle_pid" = "$health_pid_after" ] || { echo 'GALLERY_PROVIDER_HEALTH_BUNDLE_PID_MISMATCH'; return 1; }
  echo "GALLERY_PROVIDER_HEALTH_OK pid=$health_bundle_pid"
}
'''
    text = replace_once(text, anchor, health_functions + anchor, "Bounded provider health check")
    text = replace_once(
        text,
        "        echo 'ready:provider-holder' > \"$RUNDIR/gallery-status\"\n",
        "        echo 'pending:provider-health' > \"$RUNDIR/gallery-status\"\n",
        "Do not report Gallery ready from holder liveness alone",
    )
    old_flow = '''if editor_prepare; then
  if gallery_holder_start; then :; else
    echo 'pending:editor-or-provider-holder:check-editor-state.log' > "$RUNDIR/gallery-status"
    echo 'GALLERY_PROVIDER_HOLDER_PENDING: camera runtime remains independent'
  fi
else
  echo 'pending:editor-install-or-scope:check-editor-state.log' > "$RUNDIR/gallery-status"
  echo 'GALLERY_EDITOR_PENDING: camera runtime remains independent'
fi
'''
    new_flow = '''if editor_prepare; then
  if gallery_holder_start; then
    if gallery_provider_health; then
      if gallery_refresh_capabilities; then
        echo 'ready:provider-health' > "$RUNDIR/gallery-status"
        echo 'GALLERY_READY: provider hook health verified and capability cache invalidated'
      else
        echo 'pending:capability-refresh:check-editor-state.log' > "$RUNDIR/gallery-status"
        holder_stop_owned
        echo 'GALLERY_PENDING: capability refresh failed; camera runtime remains independent'
      fi
    else
      echo 'pending:provider-health:check-editor-state.log' > "$RUNDIR/gallery-status"
      holder_stop_owned
      echo 'GALLERY_PENDING: provider hook health failed; camera runtime remains independent'
    fi
  else
    echo 'pending:editor-or-provider-holder:check-editor-state.log' > "$RUNDIR/gallery-status"
    echo 'GALLERY_PROVIDER_HOLDER_PENDING: camera runtime remains independent'
  fi
else
  echo 'pending:editor-install-or-scope:check-editor-state.log' > "$RUNDIR/gallery-status"
  echo 'GALLERY_EDITOR_PENDING: camera runtime remains independent'
fi
'''
    return replace_once(text, old_flow, new_flow, "Gate Gallery-ready state on provider health and refresh")


def make_controls_zip(module: Path) -> None:
    target = module / "controls.zip"
    temporary = module / f".controls.zip.{os.getpid()}.tmp"
    mode = stat.S_IMODE(target.stat().st_mode)
    shell_files = sorted(path for path in module.glob("*.sh") if path.is_file())
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in shell_files:
            info = zipfile.ZipInfo(path.name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    os.chmod(temporary, mode)
    os.replace(temporary, target)


def unified_diff(path: str, before: str, after: str) -> str:
    return "".join(difflib.unified_diff(
        before.splitlines(keepends=True), after.splitlines(keepends=True),
        fromfile=f"baseline/{path}", tofile=f"full-readiness/{path}"))


def check_parser(service: Path) -> None:
    text = service.read_text(encoding="utf-8")
    start = text.index("gallery_health_bundle_pid() {\n")
    end = text.index("gallery_provider_health() {\n", start)
    function = text[start:end]
    cases = {
        "Result: Bundle[{leica_gallery_ready=true, provider_pid=4312}]": "4312",
        "Result: Bundle[{provider_pid=4312, leica_gallery_ready=true}]": "4312",
        "null": "",
        "Result: Bundle[{leica_gallery_ready=false, provider_pid=4312}]": "",
        "Result: Bundle[{leica_gallery_ready=true}]": "",
        "Result: Bundle[{leica_gallery_ready=true, provider_pid=4312, extra=x}]": "",
        "Result: Bundle[{leica_gallery_ready=true, provider_pid=abc}]": "",
        "Result: Bundle[{leica_gallery_ready=true, provider_pid=4312}]\nnoise": "",
    }
    with tempfile.TemporaryDirectory(prefix="gallery-health-parser-") as temp:
        runner = Path(temp) / "parser-test.sh"
        lines = ["#!/bin/sh", "set -eu", function]
        for value, expected in cases.items():
            quoted_value = "'" + value.replace("'", "'\\''") + "'"
            quoted_expected = "'" + expected.replace("'", "'\\''") + "'"
            lines.append(f"actual=$(gallery_health_bundle_pid {quoted_value})")
            lines.append(f"[ \"$actual\" = {quoted_expected} ]")
        lines.append("echo 'health parser cases passed'")
        runner.write_text("\n".join(lines) + "\n", encoding="utf-8")
        subprocess.run(["/bin/sh", str(runner)], check=True, capture_output=True, text=True)


def verify_outputs(source: Path, source_out: Path, module: Path, module_out: Path,
                   source_before: str, module_before: dict[str, str]) -> dict[str, object]:
    java_path = source_out / "GalleryMomentEntry.java"
    java_text = java_path.read_text(encoding="utf-8")
    required_java = (
        '"leica_camera_gallery_ready_v1".equals((String)p.args[0])',
        "android.os.Binder.getCallingUid()",
        "android.os.Process.myPid()",
        "private static boolean galleryReadyCallerAllowed(int callingUid)",
        "return callingUid==0;",
        "if(!galleryReadyCallerAllowed(callingUid))return null;",
        'result.putBoolean("leica_gallery_ready",true)',
        'result.putInt("provider_pid",providerPid)',
        "galleryReadyCallerAllowed(0)||galleryReadyCallerAllowed(1000)||galleryReadyCallerAllowed(2000)",
    )
    for marker in required_java:
        if marker not in java_text:
            raise RuntimeError(f"Readiness Java contract missing: {marker}")
    if java_text.index('"leica_camera_gallery_ready_v1"') > java_text.index("if(key((String)p.args[0])!=null)"):
        raise RuntimeError("Readiness method does not precede normal provider-key handling")

    service_path = module_out / "service.sh"
    service_text = service_path.read_text(encoding="utf-8")
    required_service = (
        '"$ROOT_BUSYBOX" timeout -k 1 5 /system/bin/content call --user 0 --uri content://com.miui.mediaeditor.api --method leica_camera_gallery_ready_v1',
        "health_pid_before=$(/system/bin/pidof com.miui.mediaeditor 2>/dev/null)",
        "health_pid_after=$(/system/bin/pidof com.miui.mediaeditor 2>/dev/null)",
        "[ \"$health_bundle_pid\" = \"$health_pid_after\" ]",
        "echo 'pending:provider-health' > \"$RUNDIR/gallery-status\"",
        "echo 'ready:provider-health' > \"$RUNDIR/gallery-status\"",
    )
    for marker in required_service:
        if marker not in service_text:
            raise RuntimeError(f"Readiness service contract missing: {marker}")
    sequence = [
        service_text.index("if gallery_holder_start; then", service_text.index("if editor_prepare; then")),
        service_text.index("if gallery_provider_health; then", service_text.index("if editor_prepare; then")),
        service_text.index("if gallery_refresh_capabilities; then", service_text.index("if editor_prepare; then")),
        service_text.index("echo 'ready:provider-health' > \"$RUNDIR/gallery-status\"", service_text.index("if editor_prepare; then")),
    ]
    if sequence != sorted(sequence) or len(set(sequence)) != len(sequence):
        raise RuntimeError("Gallery readiness/cache refresh ordering is wrong")
    holder_start = service_text.index("gallery_holder_start() {")
    holder_end = service_text.index("gallery_holder_monitor() {", holder_start)
    holder_body = service_text[holder_start:holder_end]
    if "ready:provider-holder" in holder_body:
        raise RuntimeError("Gallery holder liveness still writes a ready status")
    if "holder_stop_owned\n      echo 'GALLERY_PENDING: provider hook health failed" not in service_text:
        raise RuntimeError("Provider-health failure does not clean up the owned holder")

    editor_path = module_out / "editor-install.sh"
    editor_text = editor_path.read_text(encoding="utf-8")
    prepare_start = editor_text.index("editor_prepare_locked() {")
    refresh_start = editor_text.index("gallery_refresh_capabilities() {")
    # Function declaration may precede editor_prepare_locked; inspect the body itself.
    prepare_body = editor_text[prepare_start:]
    if "/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml" in prepare_body:
        raise RuntimeError("editor_prepare still invalidates Gallery capability cache")
    refresh_body = editor_text[refresh_start:prepare_start]
    force_index = refresh_body.index("am force-stop --user 0 com.miui.gallery")
    cache_index = refresh_body.index("if [ -f \"$gallery_cache\" ]; then")
    if force_index > cache_index:
        raise RuntimeError("Gallery must be force-stopped even when cache XML is absent")
    allowed_removal = 'rm -f "$gallery_cache" "$gallery_cache.bak"'
    if refresh_body.count(allowed_removal) != 1 or "rm -rf" in refresh_body:
        raise RuntimeError("Gallery refresh deletion scope changed")
    if 'cp -p "$gallery_cache" "$MODDIR/gallery-capabilities-before.xml"' not in refresh_body:
        raise RuntimeError("Gallery first-backup semantics were not preserved")
    if "  fi\n  rm -f \"$gallery_cache\" \"$gallery_cache.bak\" || return 1\n" not in refresh_body:
        raise RuntimeError("Capability .bak deletion must run even when the XML is absent")

    check_parser(service_path)
    for path in sorted(module_out.glob("*.sh")):
        subprocess.run(["/bin/sh", "-n", str(path)], check=True)
    with zipfile.ZipFile(module_out / "controls.zip") as archive:
        names = archive.namelist()
        expected = sorted(path.name for path in module_out.glob("*.sh") if path.is_file())
        if names != expected:
            raise RuntimeError("Candidate controls.zip membership differs from root shell scripts")
        for name in names:
            if archive.read(name) != (module_out / name).read_bytes():
                raise RuntimeError(f"Candidate controls.zip content differs: {name}")

    changed_source = {"GalleryMomentEntry.java"}
    changed_module = {"service.sh", "editor-install.sh", "controls.zip"}
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(source).as_posix()
        target = source_out / relative
        if relative in changed_source:
            if os.path.samefile(path, target):
                raise RuntimeError(f"Changed Java file still shares baseline inode: {relative}")
        elif not os.path.samefile(path, target):
            raise RuntimeError(f"Unchanged source is not hardlinked to baseline: {relative}")
    for path in module.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(module).as_posix()
        target = module_out / relative
        if relative in changed_module:
            if relative != "controls.zip" and os.path.samefile(path, target):
                raise RuntimeError(f"Changed controls file still shares baseline inode: {relative}")
        elif not os.path.samefile(path, target):
            raise RuntimeError(f"Unchanged module file is not hardlinked to baseline: {relative}")

    return {
        "javaReadinessGate": "passed: source contains a pure UID gate self-test for 0/1000/2000; Android Bundle construction/response shape is not host-executed and remains for device validation",
        "healthParser": "passed: both valid Bundle field orders; null, false, missing, extra, malformed, and noisy outputs rejected",
        "boundedHealthCall": "passed: exact BusyBox timeout -k 1 5 invocation; Root verified target BusyBox 1.36.1.1 supports it",
        "cacheOrdering": "passed: editor_prepare no longer invalidates; provider health precedes refresh; Gallery is force-stopped even without XML; only XML and .bak removed, including an orphan .bak",
        "failurePath": "passed: provider health failure sets Gallery pending, calls existing owner-checked holder cleanup, and camera flow continues without Gallery retry",
        "shellSyntax": "passed: /bin/sh -n on candidate root shell scripts",
        "controlsZip": "passed: deterministic membership/content match for all root shell scripts",
        "baselineIsolation": "passed: unchanged source/module files remain hardlinks; edited files use atomic replacement",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--module", type=Path, default=DEFAULT_MODULE)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    source, baseline_module, out = args.source.resolve(), args.module.resolve(), args.out_root.resolve()
    if not source.is_dir() or not baseline_module.is_dir():
        raise SystemExit("Source or module input does not exist")
    source_out, module_out = out / "full-src", out / "full-controls-candidate"
    for path in (source_out, module_out):
        if path.exists():
            raise SystemExit(f"Refusing to overwrite existing output: {path}")
    if source == source_out or baseline_module == module_out:
        raise SystemExit("Input and output paths must be distinct")
    out.mkdir(parents=True, exist_ok=True)
    devices = {source.stat().st_dev, baseline_module.stat().st_dev, out.stat().st_dev}
    if len(devices) != 1:
        raise SystemExit("Output must share a filesystem with both inputs for hardlink isolation")

    source_rows = file_rows(source)
    module_rows = file_rows(baseline_module)
    source_tree = tree_sha(source_rows)
    module_tree = tree_sha(module_rows)
    hardlink_copy(source, source_out)
    hardlink_copy(baseline_module, module_out)

    original_java = (source / "GalleryMomentEntry.java").read_text(encoding="utf-8")
    java_after = transform_java(original_java)
    atomic_write(source_out / "GalleryMomentEntry.java", java_after.encode("utf-8"))
    shell_before = {
        name: (baseline_module / name).read_text(encoding="utf-8")
        for name in ("service.sh", "editor-install.sh")
    }
    shell_after = {
        "service.sh": transform_service(shell_before["service.sh"]),
        "editor-install.sh": transform_editor_install(shell_before["editor-install.sh"]),
    }
    for name, text in shell_after.items():
        atomic_write(module_out / name, text.encode("utf-8"))
    make_controls_zip(module_out)

    validations = verify_outputs(source, source_out, baseline_module, module_out,
                                 original_java, shell_before)
    source_diff = unified_diff("GalleryMomentEntry.java", original_java, java_after)
    controls_diff = "".join(
        unified_diff(name, shell_before[name], shell_after[name])
        for name in ("service.sh", "editor-install.sh"))
    atomic_write(out / "full-source.diff", source_diff.encode("utf-8"))
    atomic_write(out / "full-controls.diff", controls_diff.encode("utf-8"))

    source_output_rows = file_rows(source_out)
    module_output_rows = file_rows(module_out)
    manifest = {
        "status": "isolated host-only Full readiness candidate; NOT buildable or installable",
        "transform": str(Path(__file__).resolve()),
        "version": "unset; no APK or module version allocated",
        "sourceInput": str(source),
        "sourceInputTreeSha256": source_tree,
        "sourceOutput": str(source_out),
        "sourceOutputTreeSha256": tree_sha(source_output_rows),
        "moduleInput": str(baseline_module),
        "moduleInputTreeSha256": module_tree,
        "moduleOutput": str(module_out),
        "moduleOutputTreeSha256": tree_sha(module_output_rows),
        "changedFiles": {
            "GalleryMomentEntry.java": {
                "inputSha256": hashlib.sha256(original_java.encode("utf-8")).hexdigest(),
                "outputSha256": sha256(source_out / "GalleryMomentEntry.java"),
            },
            "module/service.sh": {
                "inputSha256": hashlib.sha256(shell_before["service.sh"].encode("utf-8")).hexdigest(),
                "outputSha256": sha256(module_out / "service.sh"),
            },
            "module/editor-install.sh": {
                "inputSha256": hashlib.sha256(shell_before["editor-install.sh"].encode("utf-8")).hexdigest(),
                "outputSha256": sha256(module_out / "editor-install.sh"),
            },
            "module/controls.zip": {
                "inputSha256": sha256(baseline_module / "controls.zip"),
                "outputSha256": sha256(module_out / "controls.zip"),
            },
        },
        "integritySeals": {
            "runtime.sha256": {"baselineSha256": sha256(baseline_module / "runtime.sha256"), "status": "unchanged and stale for changed controls"},
            ".guard-proof": {"baselineSha256": sha256(baseline_module / ".guard-proof"), "status": "unchanged and stale for changed controls"},
            "install.sha256": {"baselineSha256": sha256(baseline_module / "install.sha256"), "status": "unchanged; no reseal performed"},
        },
        "readinessContract": {
            "method": PROBE_METHOD,
            "authority": "content://com.miui.mediaeditor.api",
            "callerGate": "Binder.getCallingUid()==0; every other caller gets null/fail-closed",
            "response": {"leica_gallery_ready": True, "provider_pid": "Process.myPid()"},
            "serviceGate": "holder liveness -> bounded BusyBox timeout -k 1 5 content call -> exact stable editor PID match -> Gallery force-stop/cache invalidation -> Gallery ready status",
        "cacheMutation": "only media_editor_capabilities.xml and its .bak; if XML exists, first pre-refresh backup remains one-time; both cache files are removed even if XML is absent; Gallery force-stop is unconditional after provider health succeeds",
            "failureBehavior": "pending Gallery status, owner-checked holder cleanup; camera startup remains independent; no Gallery retry loop",
        },
        "evidenceBoundary": "Controlled false is_legend_available cache reproduced missing arrow/clickable=false. The probe and ordering repair are a candidate; natural failure cause remains unknown and no natural recovery is claimed.",
        "validation": validations,
        "build": False,
        "install": False,
        "deviceOrADB": False,
        "baselineModified": False,
    }
    (out / "full-readiness-preparation.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    note = f'''# Full Gallery readiness candidate — not buildable or installable

This host-only candidate was generated by `prepare_full_readiness.py` from:

- Java source: `{source}`
- Module controls: `{baseline_module}`

It adds a root-UID-only `leica_camera_gallery_ready_v1` provider probe. The
response contains `leica_gallery_ready=true` and the actual
`MediaEditorProviderForGallery` process PID. The service accepts Gallery
readiness only after holder startup, a bounded BusyBox `timeout -k 1 5`
`content call`, and an exact stable PID match. It then force-stops Gallery
unconditionally and removes only `media_editor_capabilities.xml` and its
`.bak` (including an orphan `.bak`), preserving the one-time first-cache backup
when the XML exists. The UID predicate has a pure host self-test; Android
`Bundle` construction and response shape are source-checked but not host-run.
Health or refresh failure
leaves Gallery pending and invokes the existing owner-checked holder cleanup;
camera startup continues without a Gallery retry loop.

The controlled false `is_legend_available` cache reproduced the missing arrow
and non-clickable accessibility state. This is an isolated candidate for
Root's review, not proof of the natural failure cause or a claim that natural
recovery was demonstrated. Gallery's dependency on the key remains unverified.

`controls.zip` contains the candidate root shell scripts, but `runtime.sha256`,
`.guard-proof`, and `install.sha256` are unchanged baseline values. The changed
controls therefore make this candidate **not buildable or installable** until
Root approves the diff and a later authorized build reseals all required
integrity inputs. No APK, module ZIP, device, or ADB operation was performed.
'''
    (out / "FULL-READINESS-CANDIDATE-NOT-INSTALLABLE.md").write_text(note, encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "source": str(source_out),
        "controls": str(module_out),
        "sourceDiff": str(out / "full-source.diff"),
        "controlsDiff": str(out / "full-controls.diff"),
        "validations": validations,
        "build": False,
        "install": False,
        "deviceOrADB": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
