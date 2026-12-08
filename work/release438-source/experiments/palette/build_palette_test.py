"""Build the 17 Ultra photo palette update on top of Build 461."""
import os
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

OUT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT_DIR.parents[3] / "tools"))

from build_437_os4080 import replace_once
from build_438_local import ANDROID, BUILT, TOOLS, run, update_manifest
from build_438_menu_fix import BAKSMALI, SMALI_TOOLS
from build_438_photo_identity_fix import PACKAGE_PATH, sign_adapter, verified_base, write_module_update

SOURCE_NAMES = ("PalettePrototypeHooks", "PaletteFilterHooks")
BASE_BUILD = 461
PACKAGES = OUT_DIR.parent / "packages"
BASE = PACKAGES / f"Leica-camera-0.438-build{BASE_BUILD}-Palette-Test-KernelSU.zip"
OLD_ADAPTER = f"Leica-camera-0.438-build{BASE_BUILD}.apk"
BUILD = 463
NEW_ADAPTER = f"Leica-camera-0.438-build{BUILD}.apk"
OUT_APK = OUT_DIR / f"Leica-camera-0.438-build{BUILD}-palette-test.apk"
OUT_ZIP = PACKAGES / f"Leica-camera-0.438-build{BUILD}-Palette-Test-KernelSU.zip"


def build_palette_dex(original_apk: Path, work: Path) -> bytes:
    sources = []
    for name in SOURCE_NAMES:
        source = OUT_DIR / "prototype" / f"{name}.java"
        copy = work / source.name
        copy.write_text(source.read_text(encoding="utf-8").replace(
            "de.robv.android.xposed.", "com.kobbin.leicaflavor.compat."
        ), encoding="utf-8")
        sources.append(copy)

    cls_dir = work / "palette_classes"
    cls_dir.mkdir()
    cp = os.pathsep.join(map(str, [ANDROID, BUILT / "classes", BUILT / "modern-api.jar"]))
    run("javac", "--release", "17", "-encoding", "UTF-8", "-cp", cp, "-d", cls_dir, *sources)

    jar = work / "palette.jar"
    run("jar", "cf", jar, "-C", cls_dir, ".")
    dex_out = work / "palette_dex"
    dex_out.mkdir()
    run(
        "java", "-cp", TOOLS / "lib/d8.jar", "com.android.tools.r8.D8",
        "--min-api", "29", "--lib", ANDROID,
        "--classpath", BUILT / "classes",
        "--classpath", BUILT / "modern-api.jar",
        "--output", dex_out, jar,
    )

    updated = work / "updated_smali"
    baseline = work / "baseline_smali"
    run(*BAKSMALI, "-o", updated, dex_out / "classes.dex")
    run(*BAKSMALI, "-o", baseline, original_apk)

    for name in SOURCE_NAMES:
        package = updated / PACKAGE_PATH
        for path in [package / f"{name}.smali", *package.glob(f"{name}$*.smali")]:
            (baseline / PACKAGE_PATH / path.name).write_bytes(path.read_bytes())

    patched_dex = work / "patched.dex"
    run("java", "-cp", SMALI_TOOLS, "org.jf.smali.Main", "assemble", "-a", "34", "-o", patched_dex, baseline)
    return patched_dex.read_bytes()


def main():
    with tempfile.TemporaryDirectory(prefix="palette-test-", dir=OUT_DIR) as td:
        work = Path(td)
        with ZipFile(BASE) as base:
            original, key = verified_base(base, OLD_ADAPTER, work, BASE_BUILD)
            dex = build_palette_dex(original, work)
            with ZipFile(original) as apk:
                manifest = update_manifest(
                    apk.read("AndroidManifest.xml"),
                    version_name="0.438",
                    build=BUILD,
                    previous_build=BASE_BUILD,
                    previous_version="0.438",
                )
            signed_apk = sign_adapter(original, work, BUILD, {"classes.dex": dex, "AndroidManifest.xml": manifest})
            OUT_APK.write_bytes(signed_apk)
            print(f"Built test adapter APK: {OUT_APK} ({len(signed_apk)} bytes)")

            changes = {
                NEW_ADAPTER: signed_apk,
                "module.prop": replace_once(base.read("module.prop"), f"versionCode={BASE_BUILD}\n".encode(),
                                            f"versionCode={BUILD}\n".encode()),
                "customize.sh": base.read("customize.sh").replace(OLD_ADAPTER.encode(), NEW_ADAPTER.encode()),
                "README.md": base.read("README.md") + (
                    f"\nBuild {BUILD} 为 17 Ultra 徕卡专属滤镜匹配原厂调色盘底图，恢复大师滤镜及胶片滤镜，并将徕卡滤镜排在补回的滤镜前。\n"
                ).encode("utf-8"),
            }
            write_module_update(base, work, key, changes, OLD_ADAPTER, NEW_ADAPTER, OUT_ZIP)
            print(f"Built KernelSU zip: {OUT_ZIP} ({OUT_ZIP.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
