import re
import subprocess
import zipfile
from pathlib import Path

AAPT2 = Path(r"D:\AI\rear screen\android-sdk\build-tools\37.0.0\aapt2.exe")
APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_18P = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
APK_ED = APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk"

def check_strings_in_17u():
    print("=== CHECK 2: Obfuscated vs Plaintext strings in 17Ultra ===")
    proc = subprocess.run([str(AAPT2), "dump", "resources", str(APK_17U)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    target_ids = {
        "0x7f140778", "0x7f140779", "0x7f140774", "0x7f140775",
        "0x7f140c43", "0x7f140c54",
    }
    # Also find tv_picturestyle_custom_* and workspace_cam_style_*
    lines = proc.stdout.splitlines()
    cur = ""
    cur_zh = None
    cur_def = None
    records = {}
    for l in lines:
        s = l.strip()
        if s.startswith("resource 0x"):
            if cur:
                records[cur] = (cur_def, cur_zh)
            cur = s
            cur_def = None
            cur_zh = None
        elif s.startswith("() "):
            cur_def = s
        elif s.startswith("(zh-rCN) "):
            cur_zh = s
    if cur:
        records[cur] = (cur_def, cur_zh)

    for k, (d, zh) in records.items():
        if any(tid in k for tid in target_ids) or any(w in k for w in ["picturestyle_custom", "cam_style", "filter_edit", "filter_action"]):
            print(f"  {k}")
            print(f"    def: {d}")
            print(f"    zh : {zh}")

def check_so_for_style_adjust():
    print("\n=== CHECK 4 & 5: Native .so support for StyleAdjustEffect / BlackMistEffect / WhiteMistEffect ===")
    targets = [b"StyleAdjustEffect", b"BlackMistEffect", b"WhiteMistEffect", b"VignetteIntensity", b"ContrastIntensity"]
    for label, apk in [("17Ultra APK", APK_17U), ("18Pro APK", APK_18P), ("Editor APK", APK_ED)]:
        print(f"  -- {label} --")
        with zipfile.ZipFile(apk) as z:
            for fn in z.namelist():
                if fn.endswith(".so"):
                    data = z.read(fn)
                    found = [t.decode() for t in targets if t in data]
                    if found:
                        print(f"    {fn}: {found}")

    # Also check KSU zip / m17-camera-port for MIVI/Candy .so
    ksu = Path(r"D:\AI\Leica-camera\artifacts\ksu-tests\Leica-camera-0.437-build437-Stock-Preview-Switch-Fix-KernelSU.zip")
    if ksu.exists():
        print(f"  -- KSU module ({ksu.name}) --")
        with zipfile.ZipFile(ksu) as z:
            for fn in z.namelist():
                if fn.endswith(".so") and any(k in fn.lower() for k in ["mivi", "candy", "render", "filter", "effect", "postproc"]):
                    data = z.read(fn)
                    found = [t.decode() for t in targets if t in data]
                    if found:
                        print(f"    {fn}: {found}")

def check_editor_other_whitelists():
    print("\n=== CHECK 5b: Decode ALL arrays in Editor ht.a ===")
    hta = (Path(__file__).resolve().parent / "decompiled/editor/sources/ht/a.java").read_text(encoding="utf-8")
    def dec(s):
        return "".join(chr(ord(c) ^ ((-906664751) & 0xFFFF)) for c in s)
    for field in ["f29077a", "f29078b", "f29079c", "f29080d"]:
        m = re.search(field + r"\s*=\s*new String\[\]\{([^}]+)\}", hta)
        if m:
            strs = re.findall(r'"([^"]+)"', m.group(1))
            print(f"  ht.a.{field} ({len(strs)}): {[dec(s) for s in strs]}")

if __name__ == "__main__":
    check_strings_in_17u()
    check_so_for_style_adjust()
    check_editor_other_whitelists()
