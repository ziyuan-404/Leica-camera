import os
import re
import subprocess
import zipfile
from pathlib import Path

WORKSPACE = Path(r"D:\AI\Leica-camera")
APK_DIR = WORKSPACE / "artifacts" / "apk-inputs"
AAPT2 = Path(r"D:\AI\rear screen\android-sdk\build-tools\37.0.0\aapt2.exe")
OUT_DIR = Path(__file__).resolve().parent

APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_EDITOR = APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk"
APK_EDITOR2 = APK_DIR / "相册编辑.apk"


def dump_strings(apk_path: Path, keywords):
    proc = subprocess.run(
        [str(AAPT2), "dump", "strings", str(apk_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    matches = []
    for line in proc.stdout.splitlines():
        low = line.lower()
        if any(k in low for k in keywords):
            matches.append(line.strip())
    return matches


def dump_resources_grep(apk_path: Path, keywords):
    proc = subprocess.run(
        [str(AAPT2), "dump", "resources", str(apk_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    matches = []
    cur_res = ""
    for line in proc.stdout.splitlines():
        s = line.strip()
        if s.startswith("resource 0x"):
            cur_res = s
            low = s.lower()
            if any(k in low for k in keywords):
                matches.append(cur_res)
        else:
            low = s.lower()
            if any(k in low for k in keywords):
                matches.append(f"{cur_res}  ==>  {s}")
    return matches


def compare_zip_entries(apk_a: Path, apk_b: Path):
    with zipfile.ZipFile(apk_a) as za, zipfile.ZipFile(apk_b) as zb:
        set_a = set(za.namelist())
        set_b = set(zb.namelist())
    only_a = sorted(set_a - set_b)
    only_b = sorted(set_b - set_a)
    return only_a, only_b


def main():
    kw = ["调色盘", "palette", "color_plate", "colorplate", "color_pad", "colorpad", "color_wheel", "colorwheel", "tone_palette", "photostyle", "photo_style", "cvtype", "custom_style", "lut_palette"]
    print("=== 1. Resource grep in 18Pro ===")
    m18 = dump_resources_grep(APK_18PRO, ["调色盘", "palette", "color_plate", "color_pad", "color_wheel", "colorwheel"])
    print(f"18Pro resource matches: {len(m18)}")
    for line in m18[:120]:
        print("  ", line)

    print("\n=== 2. Resource grep in 17Ultra ===")
    m17 = dump_resources_grep(APK_17U, ["调色盘", "palette", "color_plate", "color_pad", "color_wheel", "colorwheel"])
    print(f"17U resource matches: {len(m17)}")
    for line in m17[:120]:
        print("  ", line)

    print("\n=== 3. Resource grep in Editor (2.10.43.1.4) ===")
    med = dump_resources_grep(APK_EDITOR, ["调色盘", "palette", "color_plate", "color_pad", "color_wheel", "colorwheel"])
    print(f"Editor resource matches: {len(med)}")
    for line in med[:120]:
        print("  ", line)

    print("\n=== 4. Assets & Libs diff (only in 18Pro vs 17Ultra) ===")
    only_18, only_17 = compare_zip_entries(APK_18PRO, APK_17U)
    only_18_interesting = [x for x in only_18 if x.startswith(("assets/", "lib/"))]
    only_17_interesting = [x for x in only_17 if x.startswith(("assets/", "lib/"))]
    print(f"Assets/libs only in 18Pro ({len(only_18_interesting)}):")
    for x in only_18_interesting[:120]:
        print("  +18Pro:", x)
    print(f"Assets/libs only in 17Ultra ({len(only_17_interesting)}):")
    for x in only_17_interesting[:60]:
        print("  +17U:", x)

    # Also check what 相册编辑.apk is
    with zipfile.ZipFile(APK_EDITOR2) as z:
        print(f"\n=== 5. 相册编辑.apk top entries ({len(z.namelist())}) ===")
        for x in z.namelist()[:20]:
            print("  ", x)


if __name__ == "__main__":
    main()
