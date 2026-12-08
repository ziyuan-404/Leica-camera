"""Package the AnyCam native filter editor on the existing capture build."""

import base64
import gzip
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_capture import PORT, PROFILE, SOURCE, WORKTREE, one_replace


BUILD = 537
BASE_BUILD = 536
BASE = WORKTREE / f"dist/Leica-camera-0.438-build{BASE_BUILD}-AnyCam-Native-Editor-KernelSU.zip"
BASE_ADAPTER = f"Leica-camera-0.438-build{BASE_BUILD}.apk"
OUTPUT = WORKTREE / f"dist/Leica-camera-0.438-build{BUILD}-AnyCam-Native-Editor-KernelSU.zip"
RELEASE_VERSION = "0.501"
RELEASE = WORKTREE / f"dist/Leica-camera-{RELEASE_VERSION}.zip"
RELEASE_NAME = "Leica camera"
RELEASE_DESCRIPTION = "带上它的眼睛 基于双DCP对消变换算法 感谢苯宝宝是个醚的授权"


def release_prop(prop):
    """Release identity for module.prop; id and author stay as shipped."""
    lines = prop.decode("utf-8").split("\n")
    fields = {"name": RELEASE_NAME, "version": RELEASE_VERSION, "versionCode": str(BUILD),
              "description": RELEASE_DESCRIPTION}
    seen = set()
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0]
        if key in fields:
            lines[i] = f"{key}={fields[key]}"
            seen.add(key)
    if seen != set(fields):
        raise ValueError(f"module.prop is missing {set(fields) - seen}")
    return "\n".join(lines).encode("utf-8")


def release_customize(script):
    """Show the release version in the installer banner."""
    text, count = re.subn(r"(ui_print '- \S+ Leica camera )[0-9.]+'", lambda m: m.group(1) + RELEASE_VERSION + "'",
                          script.decode("utf-8"))
    if count != 1:
        raise ValueError("customize.sh banner not found")
    return text.encode("utf-8")
NEW_ADAPTER = f"Leica-camera-0.438-build{BUILD}.apk"
CLASS = "AnyCamMomentSettings"
CLASSES = (CLASS, "AnyCamWhitePointView", "M10REditorLabel", "MomentModelTypography", "AnyCamPreviewLooks", "AnyCamPreviewLut", "AnyCamWhitePointGuideDialog", "CameraStartup")
PACKAGE = Path("com/kobbin/leicaflavor")
TARGET_PROFILES = {
    "OPPO Find X9 Ultra wide camera 23mm f1.5 Adobe Standard.dcp": WORKTREE.parent / "Adobe DCP",
    "Hasselblad 100-20-Coated6 Adobe Standard.dcp": Path("D:/Adobe/Adobe Lightroom Classic/Resources/CameraProfiles/Adobe Standard"),
}
ARRI_PACKAGES = WORKTREE.parent / "ARRI LUT"
ARRI_DISPLAY = "ARRI_LogC3-to-Gamma24_Rec709_D65-Classic_33.cube"
# Must match render.ARRI_LOOKS.
ARRI_LOOKS = ("1110", "2110", "2120", "2130", "3110", "3112", "3150", "3210", "3220", "3410",
              "4120", "5110", "5120", "5210", "6110", "6120", "6310", "6410", "7110", "7120", "8170", "9210")


def adapter(original, work):
    from build_438_local import ANDROID, TOOLS, run, update_manifest
    from build_438_menu_fix import BAKSMALI, SMALI_TOOLS
    import build_438_os4080 as android_build
    from build_438_photo_identity_fix import sign_adapter

    api_dir = PORT / "build/438"
    legacy, modern = api_dir / "api-82.jar", api_dir / "api.jar"
    support = work / "support"
    android_build.ADDED_JAVA |= {"M10RColorMatch.java", "M10REnhancementColor.java"}
    android_build.compile_adapter(support, legacy, modern)
    sources = []
    for name in CLASSES:
        source = work / f"{name}.java"
        source.write_text((SOURCE.parents[1] / "app-src" / source.name).read_text(encoding="utf-8").replace(
            "de.robv.android.xposed.", "com.kobbin.leicaflavor.compat."
        ), encoding="utf-8")
        sources.append(source)
    classes = work / "classes-new"
    classes.mkdir()
    cp = os.pathsep.join(map(str, (ANDROID, support / "classes", legacy, modern)))
    run("javac", "--release", "17", "-encoding", "UTF-8", "-cp", cp, "-d", classes, *sources)
    dex = work / "addition"
    dex.mkdir()
    jar = work / "addition.jar"
    run("jar", "cf", jar, "-C", classes, ".")
    run("java", "-cp", TOOLS / "lib/d8.jar", "com.android.tools.r8.D8", "--min-api", "29",
        "--lib", ANDROID, "--classpath", support / "classes.jar", "--output", dex, jar)
    additions, baseline = work / "additions", work / "baseline"
    run(*BAKSMALI, "-o", additions, dex / "classes.dex")
    run(*BAKSMALI, "-o", baseline, original)
    for name in CLASSES:
        for path in (baseline / PACKAGE).glob(f"{name}*.smali"):
            path.unlink()
        for path in (additions / PACKAGE).glob(f"{name}*.smali"):
            (baseline / PACKAGE / path.name).write_bytes(path.read_bytes())
    entry = baseline / PACKAGE / "UltraCameraCompatibility.smali"
    anchor = (b"    invoke-static {p0}, Lcom/kobbin/leicaflavor/UltraCameraCompatibility;"
              b"->installSimulationGuide(Ljava/lang/ClassLoader;)V")
    hook = f"    invoke-static {{p0}}, Lcom/kobbin/leicaflavor/{CLASS};->install(Ljava/lang/ClassLoader;)V".encode()
    if hook not in entry.read_bytes():
        entry.write_bytes(one_replace(entry.read_bytes(), anchor, anchor + b"\n\n" + hook))
    combined = work / "settings.dex"
    run("java", "-cp", SMALI_TOOLS, "org.jf.smali.Main", "assemble", "-a", "34", "-o", combined, baseline)
    with ZipFile(original) as apk:
        manifest = update_manifest(apk.read("AndroidManifest.xml"), version_name="0.438", build=BUILD,
                                   previous_build=BASE_BUILD, previous_version="0.438")
    with TemporaryDirectory(prefix="anycam-picker-", dir=PORT / "build/438") as tmp:
        # Windows aapt2 cannot open the non-ASCII path of this experiment worktree.
        resources = Path(tmp) / "picker-res"
        shutil.copytree(SOURCE / "picker-res", resources)
        flat = Path(tmp) / "picker-compiled.zip"
        resource_apk = Path(tmp) / "picker.apk"
        run(TOOLS / "aapt2.exe", "compile", "--dir", resources / "res", "-o", flat)
        run(TOOLS / "aapt2.exe", "link", "-I", ANDROID, "--manifest", resources / "AndroidManifest.xml",
            "--package-id", "0x6e", "--allow-reserved-package-id", "--min-sdk-version", "30",
            "-o", resource_apk, flat)
        picker_data = resource_apk.read_bytes()
    return sign_adapter(original, work, BUILD, {
        "classes.dex": combined.read_bytes(),
        "AndroidManifest.xml": manifest,
        "assets/leica-picker/m10r.apk": picker_data,
    })


def runtime_with_anycam(base):
    anycam_root = WORKTREE / "build/dcp/AnyCam"
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as out:
        with tarfile.open(fileobj=io.BytesIO(base.read("anycam-runtime.tar.gz")), mode="r:gz") as src:
            for member in src.getmembers():
                norm = member.name.lstrip("./")
                # Members this build adds again (engines, ARRI LUTs, extra target profiles) are
                # dropped from the base so repeated builds do not accumulate duplicates.
                if (norm == "opt/AnyCam" or norm.startswith(("opt/AnyCam/", "opt/leica/arri/"))
                        or norm.removeprefix("opt/leica/profiles/") in TARGET_PROFILES):
                    continue
                data = src.extractfile(member) if member.isfile() else None
                out.addfile(member, data)
        files = []
        for rel_dir in ("anycam", "assets/m9", "assets/m10r", "assets/fuji", "assets/m240p", "assets/oppo", "assets/x2d", "assets/film"):
            folder = anycam_root / rel_dir
            for path in sorted(folder.rglob("*")):
                if "__pycache__" in path.parts or path.suffix == ".pyc" or not path.is_file():
                    continue
                files.append((f"opt/AnyCam/{path.relative_to(anycam_root).as_posix()}", path.read_bytes()))
        # Target profiles the phone did not ship with; the user supplies them from Adobe.
        for name, folder in TARGET_PROFILES.items():
            files.append((f"opt/leica/profiles/{name}", (folder / name).read_bytes()))
        # ARRI's LUTs are the user's own download; bundle only the display LUT and curated looks.
        with ZipFile(ARRI_PACKAGES / "ARRI - LogC3 LUT Package_data.zip") as luts:
            display = [n for n in luts.namelist() if n.endswith("/" + ARRI_DISPLAY)]
            files.append((f"opt/leica/arri/LUTs/{ARRI_DISPLAY}", luts.read(display[0])))
        with ZipFile(ARRI_PACKAGES / "ARRI Look Library LogC3 (log-to-log) 3D LUTs_data.zip") as library:
            for n in sorted(library.namelist()):
                base = n.rsplit("/", 1)[-1]
                if base.endswith(".cube") and base[:4] in ARRI_LOOKS:
                    files.append((f"opt/leica/arri/LookLibrary/{base}", library.read(n)))
        # Freestanding aarch64 shot-LUT kernel (native/lutapply.c), loaded by render.py via ctypes.
        files.append(("opt/leica/lib/liblut.so", (SOURCE / "native/liblut.so").read_bytes()))
        revision = subprocess.run(["git", "-C", str(anycam_root), "rev-parse", "HEAD"], check=True,
                                  capture_output=True, text=True).stdout.strip()
        files.append(("opt/AnyCam/.revision", f"{revision}\n".encode()))
        for arcname, raw in files:
            info = tarfile.TarInfo(arcname)
            info.size = len(raw)
            info.mode = 0o644
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            out.addfile(info, io.BytesIO(raw))
    bundle = buf.getvalue()
    return bundle, hashlib.sha256(bundle).hexdigest().encode()


def action_with_renderer(digest):
    action = (SOURCE / "capture-one.sh").read_text(encoding="utf-8").encode()
    action = one_replace(action, b"@ANYCAM_RUNTIME_SHA@", digest)
    payload = b'replay="/opt/leica/jobs/$token/replay.py"\n'
    # The state check caps every control script at 64 KiB, so the Python sources travel
    # gzip-compressed and base64-encoded; toybox restores them byte for byte.
    for path in ("replay.py", "render.py"):
        delimiter = f"LEICA_ANYCAM_{Path(path).stem.upper()}"
        source = (SOURCE / path).read_text(encoding="utf-8").rstrip().encode() + b"\n"
        packed = base64.encodebytes(gzip.compress(source, compresslevel=9, mtime=0))
        payload += (f"/system/bin/base64 -d <<'{delimiter}' | /system/bin/gzip -dc >\"$job/{path}\" || exit 1\n"
                    .encode())
        payload += packed + f"{delimiter}\n".encode()
    action = one_replace(action, b'replay="$program/replay.py"\n# @ANYCAM_REPLAY_PAYLOAD@\n', payload)
    if len(action) > 60000:
        raise ValueError(f"action.sh is {len(action)} bytes; the state check rejects control scripts over 64 KiB")
    return action


def native_with_current_trial(base):
    script = base.read(PROFILE + "native.js")
    boundary = b"\nlet M10R_NATIVE_ENABLE=false;"
    wrapper, marker, camera = script.partition(boundary)
    if not marker or not wrapper.startswith(b"let mobileDcpTrialLogger;") or b"installMobileDcpTrial" not in camera:
        raise ValueError("Missing native AnyCam wrapper boundary")
    native = (SOURCE.parent / "dcp/mobile.js").read_text(encoding="utf-8").rstrip().encode() + b"\n" + marker + camera
    subprocess.run(["node", "--check"], input=native, check=True)
    return native


def raw_cfa_with_current_capture(base):
    """Swap the RAW export hook embedded by build_capture for the current capture.js."""
    script = base.read(PROFILE + "raw-cfa.js").decode("utf-8")
    start = script.index("// Export only an explicitly armed, validated RawPack input")
    # End of the exportAnyCamCapture function only; module code follows it.
    tail = "log('raw-copy-skipped', {reason: String(error)});\n  }\n}\n"
    end = script.index(tail, start) + len(tail)
    current = (SOURCE / "capture.js").read_text(encoding="utf-8").rstrip() + "\n"
    patched = (script[:start] + current + script[end:]).encode("utf-8")
    subprocess.run(["node", "--check"], input=patched, check=True)
    return patched


def main():
    sys.path.insert(0, str(PORT / "tools"))
    from build_438_photo_identity_fix import verified_base, write_module_update

    with TemporaryDirectory(prefix="anycam-settings-", dir=WORKTREE / "build/dcp") as temp, ZipFile(BASE) as base:
        work = Path(temp)
        original, key = verified_base(base, BASE_ADAPTER, work, BASE_BUILD)
        runtime_bundle, runtime_digest = runtime_with_anycam(base)
        changes = {
            "module.prop": release_prop(base.read("module.prop")),
            "customize.sh": release_customize(base.read("customize.sh").replace(BASE_ADAPTER.encode(), NEW_ADAPTER.encode())),
            "action.sh": action_with_renderer(runtime_digest),
            "anycam-runtime.tar.gz": runtime_bundle,
            PROFILE + "native.js": native_with_current_trial(base),
            PROFILE + "raw-cfa.js": raw_cfa_with_current_capture(base),
            NEW_ADAPTER: adapter(original, work),
        }
        # Provider AWB scripts come from module-source (build 525 shipped an experimental
        # native SmartAE gate that crashed the provider; this restores the original hook).
        for script in sorted((SOURCE.parent.parent / "module-source/profiles").glob("*/scripts/awb-live.js")):
            name = f"profiles/{script.parent.parent.name}/scripts/awb-live.js"
            base.getinfo(name)
            changes[name] = script.read_bytes().replace(bytes([13, 10]), bytes([10]))
        session = (SOURCE.parent.parent / "module-source/session.sh").read_bytes().replace(bytes([13, 10]), bytes([10]))
        base.getinfo("session.sh")
        changes["session.sh"] = session
        result = work / "module.zip"
        staging = work / "zip"
        staging.mkdir()
        write_module_update(base, staging, key, changes, BASE_ADAPTER, NEW_ADAPTER, result)
        result.replace(OUTPUT)
    shutil.copyfile(OUTPUT, RELEASE)
    print(OUTPUT, flush=True)
    print(RELEASE, flush=True)


if __name__ == "__main__":
    main()
