#!/usr/bin/env python3
"""Create a reproducible, host-only Lite source and module-controls candidate.

This prepares review inputs only. It does not build/sign APKs or ZIPs, update
integrity seals, change installed state, or touch a device. `--out-root` must
be on the same filesystem as both input trees so unchanged files can be hardlinked.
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
import zipfile


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "work/repair267-m9-lens-match-20261022/app-src267"
DEFAULT_MODULE = ROOT / "work/perf274-20261022/package274-candidate/module"
DEFAULT_OUT = ROOT / "work/ai-sdsr274-20261022"

REMOVE_JAVA = (
    "GalleryMomentEntry.java",
    "GalleryDiagnostics.java",
    "MomentActivation.java",
    "MomentTrial.java",
    "MomentLicense.java",
    "EditorLeicaIdentity.java",
    "M9NeutralPostprocess.java",
    "M9NeutralCorrection.java",
    "PortraitCompatibility.java",
)
REMOVE_MODULE = (
    "editor-install.sh",
    "original-editor.apk",
    "stock-editor.sha256",
)
REMOVE_MODULE_APK_GLOB = "Leica-camera-*.apk"
UNCHANGED_CAMERA_FILES = (
    "payload.tar",
    "payload.sha256",
    "profiles/pandora-os4020/scripts/native.js",
    "profiles/pandora-os4020/scripts/field.js",
    "profiles/pandora-os4020/scripts/awb-live.js",
)
FORBIDDEN_LITE_MARKERS = (
    "com.miui.mediaeditor",
    "GalleryMomentEntry",
    "GalleryDiagnostics",
    "MomentActivation",
    "MomentTrial",
    "MomentLicense(",
    "EditorLeicaIdentity",
    "M9NeutralPostprocess",
    "M9NeutralCorrection",
    "PortraitCompatibility",
    "--editor",
    "--restore-editor-scope",
    "--gallery",
    "--hold-editor-provider",
    "original-editor.apk",
    "installGalleryMomentEntry",
    "NEZHA_STOCK_EDITOR_SHA",
)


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


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one exact anchor, found {count}")
    return text.replace(old, new, 1)


def remove_between(text: str, start: str, end: str, label: str) -> str:
    starts = [i for i in range(len(text)) if text.startswith(start, i)]
    ends = [i for i in range(len(text)) if text.startswith(end, i)]
    if len(starts) != 1 or len(ends) != 1 or ends[0] <= starts[0]:
        raise RuntimeError(f"{label}: expected unique ordered boundary markers")
    return text[:starts[0]] + text[ends[0]:]


def edit_file(path: Path, transform) -> tuple[str, str]:
    before = read_text(path)
    after = transform(before)
    if before == after:
        raise RuntimeError(f"Transform made no change: {path}")
    atomic_write(path, after.encode("utf-8"))
    return before, after


def transform_leica_flavor(text: str) -> str:
    text = replace_once(
        text,
        '    static final String NEZHA_STOCK_EDITOR_SHA = "ea1cd5c1dd7a8fcbefe8512c1cc4bf8d214ce8ae8900798e5c3ebf1c7488e34c";\n',
        "",
        "LeicaFlavor stock editor identity",
    )
    text = remove_between(
        text,
        "    static void installGalleryMomentEntry(",
        "    @Override public void handleLoadPackage(",
        "LeicaFlavor Gallery install method",
    )
    text = replace_once(
        text,
        '        if ("com.miui.mediaeditor".equals(lp.packageName)) {\n'
        '            installGalleryMomentEntry(lp); return;\n'
        '        }\n',
        "",
        "LeicaFlavor MediaEditor route",
    )
    return text


def transform_bridge(text: str) -> str:
    text = replace_once(
        text,
        '    public static final String EDITOR_PACKAGE = "com.miui.mediaeditor";\n',
        "",
        "Bridge editor package constant",
    )
    return replace_once(
        text,
        "        return CAMERA_PACKAGE.equals(packageName) || EDITOR_PACKAGE.equals(packageName);",
        "        return CAMERA_PACKAGE.equals(packageName);",
        "Bridge package scope",
    )


def transform_p(text: str) -> str:
    text = replace_once(text, "import android.os.Build;\n", "", "P Build import")
    for line, label in (
        ('    private static final String EDITOR_PACKAGE="com.miui.mediaeditor";\n', "P editor package"),
        ('    private static final String EDITOR_AUTHORITY="com.miui.mediaeditor.api";\n', "P editor authority"),
        ('    private static final String EDITOR_SIGNER_SHA256="c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025";\n', "P editor signer"),
        ('    private static final String RUNDIR="/data/adb/leica-camera-runtime";\n', "P holder runtime directory"),
        ('    private static final String MODULEDIR="/data/adb/modules/leica_camera_nezha28";\n', "P holder module directory"),
    ):
        text = replace_once(text, line, "", label)
    text = replace_once(
        text,
        '            if(ownApk||path.equals("original-editor.apk")||path.equals("stock-editor.sha256")||path.endsWith(".sh")||path.endsWith(".js")||path.startsWith("bin/"))\n',
        '            if(ownApk||path.equals("stock-editor.sha256")||path.endsWith(".sh")||path.endsWith(".js")||path.startsWith("bin/"))\n',
        "P editor artifact verification",
    )
    text = remove_between(
        text,
        "    private static final class EditorSnapshot{",
        "    private static String indexedDigest(",
        "P editor snapshot and scope observation",
    )
    text = remove_between(
        text,
        "    private static String expectedEditorSha(File root)throws Exception{",
        "    public static void main(String[] args)throws Exception{",
        "P editor APK/provider/holder/scope operations",
    )
    main = '''    public static void main(String[] args)throws Exception{
        boolean check=args.length==2&&args[0].equals("--check");
        boolean repair=args.length==2&&args[0].equals("--repair");
        boolean files=args.length==2&&args[0].equals("--repair-files");
        boolean uninstall=args.length==2&&args[0].equals("--uninstall");
        if(!check&&!repair&&!files&&!uninstall&&args.length!=1)throw new IllegalArgumentException("unsupported option");
        File root=new File(args[check||repair||files||uninstall?1:0]).getCanonicalFile();
        try{
            if(repair||files||uninstall)repairControls(root);
            String expected=verify(root);
            if(uninstall){
                if(!new File(root,"stock-editor.sha256").exists()&&owned("com.android.camera","a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0",true))System.out.println("LC_CAMERA_UPDATE");
                if(owned("com.kobbin.leicaflavor",expected,false))System.out.println("LC_ADAPTER");
            }else if(!check&&!files)installed(expected);
        }catch(Exception e){
            if(!check&&root.getPath().equals("/data/adb/modules/leica_camera_nezha28")){
                new FileOutputStream(new File(root,"disable")).close();
                new ProcessBuilder("/system/bin/setprop","sys.leica_camera.guard","blocked").start().waitFor();
            }
            Throwable reason=e instanceof java.lang.reflect.InvocationTargetException?((java.lang.reflect.InvocationTargetException)e).getCause():e;
            System.err.println("Leica camera: 状态校验失败，请重新安装正式包并重启。 code="+reason.getClass().getSimpleName()+":"+reason.getMessage());
            System.exit(1);
        }
    }
'''
    start = text.find("    public static void main(String[] args)throws Exception{")
    end = text.rfind("\n}")
    if start < 0 or end <= start or text.count("    public static void main(String[] args)throws Exception{") != 1:
        raise RuntimeError("P supported local-only CLI: expected unique main method and final class boundary")
    text = text[:start] + main.rstrip("\n") + "\n}"
    if text.count("MomentLicenseKey.VALUE") != 1:
        raise RuntimeError("P must keep the signed runtime index key")
    return text


def transform_shell(module: Path) -> dict[str, tuple[str, str]]:
    changes: dict[str, tuple[str, str]] = {}

    def apply(name: str, transform) -> None:
        changes[name] = edit_file(module / name, transform)

    def customize(s: str) -> str:
        s = remove_between(
            s,
            '. "$MODPATH/editor-install.sh"\n',
            'touch "$MODPATH/app-installed"\n',
            "customize editor install workflow",
        )
        return replace_once(
            s,
            "ui_print '- 首次安装：在 LSPosed 启用 Leica camera，勾选相机 com.android.camera 和小米相册-编辑 com.miui.mediaeditor；不要勾选系统框架'",
            "ui_print '- 首次安装：在 LSPosed 启用 Leica camera 并勾选相机 com.android.camera；不要勾选系统框架'",
            "customize LSPosed scope instruction",
        )

    apply("customize.sh", customize)

    def action(s: str) -> str:
        return remove_between(
            s,
            '. "$MODDIR/editor-install.sh"\n',
            'if [ "$(getprop sys.leica_camera.runtime)" = degraded ]',
            "action editor install/check workflow",
        )

    apply("action.sh", action)

    def service(s: str) -> str:
        s = replace_once(s, "echo 'pending:boot-owner' > \"$RUNDIR/gallery-status\"\n", "", "service initial Gallery status")
        s = remove_between(s, "holder_pid=\nholder_stop=\nholder_ready=\n", "controller_exit() {\n", "service Gallery holder functions")
        old_exit = '''controller_exit() {
  result=$?
  set +e
  holder_stop_owned
  echo 'pending:provider-owner-stopped' > "$RUNDIR/gallery-status"
  setprop sys.leica_camera.runtime stopped
  echo "CONTROLLER_EXIT $(date) result=$result"
  setprop ctl.start cameraserver
}
'''
        new_exit = '''controller_exit() {
  result=$?
  set +e
  setprop sys.leica_camera.runtime stopped
  echo "CONTROLLER_EXIT $(date) result=$result"
  setprop ctl.start cameraserver
}
'''
        s = replace_once(s, old_exit, new_exit, "service Gallery holder exit cleanup")
        gallery_readiness_comments = (
            "# Refresh only Gallery's regenerable capability cache; the holder below owns\n"
            "# provider readiness and keeps the editor process bound while Gallery reopens.\n",
            "# Gallery remains pending until holder and installed-provider health both pass.\n"
            "# Refresh only the regenerable Gallery capability cache after that gate.\n",
        )
        matched_comment = next((comment for comment in gallery_readiness_comments if comment in s), None)
        if matched_comment is None:
            raise RuntimeError("service Gallery readiness comment: expected baseline or Full candidate anchor")
        s = replace_once(s, matched_comment, "", "service Gallery readiness comment")
        mount_anchor = "# Mounts are private to this module; the original partitions are never written.\n"
        private_stage_anchor = "private_harbo_split_profile() {\n"
        if private_stage_anchor in s:
            if s.count(private_stage_anchor) != 1:
                raise RuntimeError("Pandora private Harbo stage: expected one exact start anchor")
            end_anchor = private_stage_anchor
        else:
            end_anchor = mount_anchor
        s = remove_between(
            s,
            '. "$MODDIR/editor-install.sh"\n',
            end_anchor,
            "service editor install/provider holder startup",
        )
        if private_stage_anchor in s:
            for anchor, label in (
                (private_stage_anchor, "guard start"),
                ('private_harbo_destination=/data/vendor/lc/harbo.json\n', "destination"),
                ('private_harbo_expected=a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f\n', "JSON hash"),
                ("if ! stage_private_harbo_json; then\n", "stage call"),
                ('if ! private_harbo_split_profile; then\n', "global P1 fallback"),
            ):
                if s.count(anchor) != 1:
                    raise RuntimeError(f"Pandora private Harbo stage {label}: expected one anchor")
        return replace_once(s, "  gallery_holder_monitor\n", "", "service Gallery holder monitor")

    apply("service.sh", service)

    def diagnostics(s: str) -> str:
        s = remove_between(
            s,
            ' for path in "$MODDIR/editor-state.log" "$MODDIR/editor-install.log" "$RUNDIR/gallery-status"; do\n',
            ' for name in camera-preload.log camera-install-pending.log; do\n',
            "diagnostics editor/Gallery exports and classification",
        )
        s = replace_once(
            s,
            "  for pkg in com.android.camera com.kobbin.leicaflavor com.miui.gallery com.miui.mediaeditor com.sukisu.ultra me.weishu.kernelsu com.rifsxd.ksunext com.bmax.apatch; do\n",
            "  for pkg in com.android.camera com.kobbin.leicaflavor com.sukisu.ultra me.weishu.kernelsu com.rifsxd.ksunext com.bmax.apatch; do\n",
            "diagnostics application inventory",
        )
        tag_count = s.count(" LeicaGalleryEntry:I")
        if tag_count != 2:
            raise RuntimeError(f"diagnostics Gallery log tag: expected two occurrences, found {tag_count}")
        s = s.replace(" LeicaGalleryEntry:I", "")
        return replace_once(
            s,
            "echo '偏色诊断：新拍M9/M3的1倍、2倍、5倍，再复现一次增强；约20秒后发送本诊断包及增强前后原图。'",
            "echo '偏色诊断：新拍M9/M3的1倍、2倍、5倍；约20秒后发送本诊断包及新拍原图。'",
            "diagnostics camera-only color guidance",
        )

    apply("diagnostics.sh", diagnostics)
    return changes


def make_controls_zip(module: Path) -> None:
    target = module / "controls.zip"
    temp = module / f".controls.zip.{os.getpid()}.tmp"
    mode = stat.S_IMODE(target.stat().st_mode)
    shell_files = sorted(p for p in module.glob("*.sh") if p.is_file())
    if "editor-install.sh" in {p.name for p in shell_files}:
        raise RuntimeError("Editor installer must be absent from Lite controls")
    with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in shell_files:
            info = zipfile.ZipInfo(path.name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IMODE(path.stat().st_mode) | 0o100000) << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    os.chmod(temp, mode)
    os.replace(temp, target)


def unified_diff(path: str, before: str, after: str) -> str:
    return "".join(difflib.unified_diff(
        before.splitlines(keepends=True), after.splitlines(keepends=True),
        fromfile=f"baseline/{path}", tofile=f"lite/{path}"))


def ensure_no_markers(text: str, markers: tuple[str, ...], label: str) -> None:
    found = [marker for marker in markers if marker in text]
    if found:
        raise RuntimeError(f"{label} contains removed-feature markers: {found}")


def verify_outputs(source: Path, source_out: Path, module: Path,
                   module_out: Path, source_changes: dict[str, tuple[str, str]],
                   module_changes: dict[str, tuple[str, str]], removed_module: list[str]) -> None:
    removed = set(REMOVE_JAVA) | {"local_only_variant.py"}
    for name in removed:
        if (source_out / name).exists():
            raise RuntimeError(f"Lite source still contains removed file: {name}")
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        if rel in removed or rel in source_changes:
            continue
        if not os.path.samefile(path, source_out / rel):
            raise RuntimeError(f"Unchanged source was modified or copied unsafely: {rel}")

    java_text = "\n".join(p.read_text(encoding="utf-8") for p in source_out.rglob("*.java"))
    ensure_no_markers(java_text, FORBIDDEN_LITE_MARKERS, "Lite Java source")
    bridge = read_text(source_out / "compat/Bridge.java")
    if "return CAMERA_PACKAGE.equals(packageName);" not in bridge or "EDITOR_PACKAGE" in bridge:
        raise RuntimeError("Bridge is not camera-only")
    flavor = read_text(source_out / "LeicaFlavor.java")
    for marker in ("installMomentReadiness", "installLegend", "supportedLegendValue", "mode == 167"):
        if marker not in flavor:
            raise RuntimeError(f"Camera M3/M9 routing was removed: {marker}")
    program = read_text(source_out / "P.java")
    if "MomentLicenseKey.VALUE" not in program or "static byte[] index(File root)" not in program:
        raise RuntimeError("P signed index verification or shared MomentLicenseKey reference was removed")
    if "stockEditorPolicyIndexed" not in program or 'new File(root,"stock-editor.sha256").exists()' not in program:
        raise RuntimeError("P legacy stock-editor integrity/uninstall safety guard was weakened")
    for option in ("--check", "--repair", "--repair-files", "--uninstall"):
        if option not in program:
            raise RuntimeError(f"P camera lifecycle option missing: {option}")
    for option in ("--editor", "--gallery", "--restore-editor-scope", "--hold-editor-provider"):
        if option in program:
            raise RuntimeError(f"P still exposes editor/Gallery option: {option}")

    removed_set = set(removed_module)
    for path in module.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(module).as_posix()
        if rel in removed_set or rel in module_changes or rel == "controls.zip":
            continue
        if not (module_out / rel).is_file() or not os.path.samefile(path, module_out / rel):
            raise RuntimeError(f"Unchanged module content was modified: {rel}")
    for rel in UNCHANGED_CAMERA_FILES:
        if not os.path.samefile(module / rel, module_out / rel):
            raise RuntimeError(f"Camera payload/profile changed: {rel}")

    for name in module_changes:
        text = read_text(module_out / name)
        ensure_no_markers(text, FORBIDDEN_LITE_MARKERS, f"Lite module {name}")
    for name in ("customize.sh", "action.sh", "service.sh", "diagnostics.sh", "camera-install.sh"):
        subprocess.run(["/bin/sh", "-n", str(module_out / name)], check=True)
    controls = module_out / "controls.zip"
    with zipfile.ZipFile(controls) as archive:
        names = archive.namelist()
        expected = sorted(p.name for p in module_out.glob("*.sh") if p.is_file())
        if names != expected or "editor-install.sh" in names:
            raise RuntimeError("Lite controls.zip membership does not match root shell scripts")
        for name in names:
            if archive.read(name) != (module_out / name).read_bytes():
                raise RuntimeError(f"Lite controls.zip content differs: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--module", type=Path, default=DEFAULT_MODULE)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    source, baseline_module, out = args.source.resolve(), args.module.resolve(), args.out_root.resolve()
    if not source.is_dir() or not baseline_module.is_dir():
        raise SystemExit("Source or module input does not exist")
    source_out, module_out = out / "lite-src", out / "lite-controls-candidate"
    for path in (source_out, module_out):
        if path.exists():
            raise SystemExit(f"Refusing to overwrite existing output: {path}")
    if source == source_out or baseline_module == module_out:
        raise SystemExit("Input and output paths must be distinct")
    out.parent.mkdir(parents=True, exist_ok=True)
    devices = {source.stat().st_dev, baseline_module.stat().st_dev, out.parent.stat().st_dev}
    if len(devices) != 1:
        raise SystemExit("--out-root must be on the same filesystem as source and module inputs")

    source_input_rows = file_rows(source)
    source_input_tree = tree_sha(source_input_rows)
    source_out.parent.mkdir(parents=True, exist_ok=True)
    hardlink_copy(source, source_out)
    hardlink_copy(baseline_module, module_out)

    source_changes: dict[str, tuple[str, str]] = {}
    for relative, transform in (
        ("LeicaFlavor.java", transform_leica_flavor),
        ("compat/Bridge.java", transform_bridge),
        ("P.java", transform_p),
    ):
        source_changes[relative] = edit_file(source_out / relative, transform)

    for name in REMOVE_JAVA + ("local_only_variant.py",):
        target = source_out / name
        if not target.is_file():
            raise RuntimeError(f"Expected Lite-only removal source missing: {target}")
        target.unlink()

    module_changes = transform_shell(module_out)
    removed_module = []
    for name in REMOVE_MODULE:
        target = module_out / name
        if target.exists():
            if not target.is_file():
                raise RuntimeError(f"Expected module file, found non-file: {target}")
            target.unlink()
            removed_module.append(name)
    for target in sorted(module_out.glob(REMOVE_MODULE_APK_GLOB)):
        if target.is_file():
            target.unlink()
            removed_module.append(target.name)
    make_controls_zip(module_out)

    verify_outputs(source, source_out, baseline_module, module_out,
                   source_changes, module_changes, removed_module)

    scope_file = out / "lite-scope.list"
    atomic_write(scope_file, b"com.android.camera\n")
    roster = out / "lite-java-roster.txt"
    java_names = sorted(p.relative_to(source_out).as_posix()
                        for p in source_out.rglob("*.java"))
    atomic_write(roster, ("\n".join(java_names) + "\n").encode("utf-8"))

    diff_parts = []
    for relative, (before, after) in source_changes.items():
        diff_parts.append(unified_diff(relative, before, after))
    for name in REMOVE_JAVA + ("local_only_variant.py",):
        path = source / name
        if path.is_file() and path.suffix == ".java":
            diff_parts.append(f"\nREMOVED SOURCE: {name} sha256={sha256(path)}\n")
    atomic_write(out / "lite-source.diff", "".join(diff_parts).encode("utf-8"))
    control_diff = []
    for relative, (before, after) in module_changes.items():
        control_diff.append(unified_diff(relative, before, after))
    control_diff.append("\nREMOVED MODULE FILES:\n")
    for name in removed_module:
        path = baseline_module / name
        control_diff.append(f"- {name} sha256={sha256(path)}\n")
    atomic_write(out / "lite-controls.diff", "".join(control_diff).encode("utf-8"))

    source_output_rows = file_rows(source_out)
    changes_report = {}
    for rel, (before, after) in source_changes.items():
        changes_report[rel] = {
            "inputSha256": hashlib.sha256(before.encode("utf-8")).hexdigest(),
            "outputSha256": sha256(source_out / rel),
        }
    for rel, (before, after) in module_changes.items():
        changes_report[f"module/{rel}"] = {
            "inputSha256": hashlib.sha256(before.encode("utf-8")).hexdigest(),
            "outputSha256": sha256(module_out / rel),
        }
    changes_report["module/controls.zip"] = {
        "inputSha256": sha256(baseline_module / "controls.zip"),
        "outputSha256": sha256(module_out / "controls.zip"),
    }
    manifest = {
        "status": "host-only Lite source/control candidate; not buildable/installable until rebuilt and resealed",
        "version": "unset; version-independent transform",
        "sourceInput": str(source),
        "sourceInputTreeSha256": source_input_tree,
        "sourceOutput": str(source_out),
        "sourceOutputTreeSha256": tree_sha(source_output_rows),
        "moduleInput": str(baseline_module),
        "moduleOutput": str(module_out),
        "moduleInputRuntimeIndexSha256": sha256(baseline_module / "runtime.sha256"),
        "moduleInputGuardProofSha256": sha256(baseline_module / ".guard-proof"),
        "moduleSealStatus": "unchanged baseline seals are intentionally stale; no runtime/index/signature refresh performed",
        "legacySafetyGuard": "P retains only stock-editor.sha256 signature validation and the existing camera-update uninstall gate; Lite packages no editor APK or policy asset",
        "liteScope": ["com.android.camera"],
        "scopeTransition": {
            "authorizedTarget": "remove only com.kobbin.leicaflavor -> com.miui.mediaeditor; leave every other module/package scope unchanged",
            "automaticDatabaseMutation": False,
            "existingSupportedDeleteApiInP": False,
            "formerModernRead": "SELECT COUNT(*) FROM scope WHERE module_pkg_name=? AND app_pkg_name=? AND user_id=0",
            "formerLegacyRead": "SELECT COUNT(*) FROM scope WHERE mid IN (SELECT mid FROM modules WHERE module_pkg_name=?) AND app_pkg_name=? AND user_id=0",
            "formerWriteMethod": "restoreEditorScope used INSERT OR IGNORE only; no deletion method was present",
            "requiredDeviceFollowup": "Root must complete a full device reboot, then verify old Full holder release and only the authorized module scope; do not claim cleanup from host metadata",
        },
        "removedSourceFiles": list(REMOVE_JAVA) + ["local_only_variant.py"],
        "removedModuleFiles": removed_module,
        "changedFiles": changes_report,
        "liteJavaSourceRoster": str(roster),
        "generatedBuildInputStillRequired": "MomentLicenseKey.java must be generated from the existing public signing key; this script does not build",
        "fullToLiteTransition": "no editor APK/data/LSPosed DB mutation; Root must complete a full device reboot and verify old provider holder release and module-only scope before acceptance",
        "validation": {
            "hardlinkBaselinePreservation": "passed for all unchanged source/module files",
            "shellSyntax": "passed: sh -n on transformed controls",
            "controlsZipMembershipAndBytes": "passed",
            "cameraProfilesAndPayloads": "passed by hardlink identity for listed camera assets",
            "apkOrZipBuild": False,
            "deviceOrADB": False,
            "targetRepositoryWrite": False,
        },
    }
    (out / "lite-preparation.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    note = f'''# Lite controls candidate — not installable

This is a host-only review artifact generated by `prepare_lite.py` from:

- App source: `{source}`
- Module baseline: `{baseline_module}`

It removes this module's Gallery/MediaEditor second-enhancement hooks, install
workflow, provider holder and Gallery-only diagnostics. It retains the camera
M3/M9 route and camera runtime profiles/payloads. The module candidate's
`runtime.sha256`, `.guard-proof`, and `install.sha256` remain baseline values;
changed controls make those seals stale. No APK or KSU ZIP was built or signed.

`P` retains the legacy `stock-editor.sha256` signature and camera-update
uninstall safety gate only. Lite does not package that policy file or any
editor APK and does not activate, install, downgrade, or hook MediaEditor.

Lite declares only `com.android.camera` in `lite-scope.list`. The candidate does
not mutate LSPosed storage, MediaEditor package state, Gallery state, or user
data. Full-to-Lite acceptance still requires Root's reboot and device-side
verification of old provider-holder release and the `com.kobbin.leicaflavor`
scope row; no unverified scope/database cleanup is claimed. The former `P`
reader selected modern schema by checking for `modules_state`, then read
`scope(module_pkg_name, app_pkg_name, user_id)`; its legacy branch joined
`scope.mid` to `modules.mid`. Its only editor-scope write used `INSERT OR
IGNORE` in `restoreEditorScope`; this source had no delete API.
'''
    (out / "LITE-CANDIDATE-NOT-INSTALLABLE.md").write_text(note, encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "sourceInputTreeSha256": source_input_tree,
        "sourceOutputTreeSha256": manifest["sourceOutputTreeSha256"],
        "liteSource": str(source_out),
        "liteControlsCandidate": str(module_out),
        "liteScope": manifest["liteScope"],
        "changedFiles": list(changes_report),
        "removedSourceFiles": manifest["removedSourceFiles"],
        "removedModuleFiles": removed_module,
        "apkOrZipBuild": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
