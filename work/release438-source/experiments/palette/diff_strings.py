import re
import subprocess
from pathlib import Path

AAPT2 = Path(r"D:\AI\rear screen\android-sdk\build-tools\37.0.0\aapt2.exe")
APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_EDITOR = APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk"


def extract_zh_strings(apk: Path):
    proc = subprocess.run(
        [str(AAPT2), "dump", "resources", str(apk)],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    res_map = {}  # name -> (id, val)
    val_set = {}  # val -> (id, name)
    cur_id = ""
    cur_name = ""
    for line in proc.stdout.splitlines():
        s = line.strip()
        if s.startswith("resource 0x"):
            parts = s.split()
            cur_id = parts[1]
            cur_name = parts[2] if len(parts) > 2 else ""
        elif s.startswith("(zh-rCN)"):
            m = re.match(r'\(zh-rCN\)\s+"(.*)"', s)
            if m and cur_name.startswith("string/"):
                val = m.group(1)
                res_map[cur_name] = (cur_id, val)
                val_set[val] = (cur_id, cur_name)
    return res_map, val_set


def main():
    m18, v18 = extract_zh_strings(APK_18PRO)
    m17, v17 = extract_zh_strings(APK_17U)
    med, ved = extract_zh_strings(APK_EDITOR)

    print(f"18Pro zh-rCN strings: {len(m18)}")
    print(f"17Ultra zh-rCN strings: {len(m17)}")
    print(f"Editor zh-rCN strings: {len(med)}")

    print("\n=== Search '调色' / '色盘' / '色调' / '滤镜' in 18Pro ===")
    for val, (rid, rname) in sorted(v18.items()):
        if any(k in val for k in ["调色", "色盘", "调盘", "光影", "影调", "色彩风格", "原图", "恢复"]):
            in17 = "YES" if val in v17 else "NO"
            print(f"  [{in17}] {rid} {rname}: {val}")

    print("\n=== ALL zh-rCN string VALUES only in 18Pro (not in 17Ultra) ===")
    only_18 = sorted(set(v18.keys()) - set(v17.keys()))
    print(f"Count: {len(only_18)}")
    for val in only_18:
        rid, rname = v18[val]
        print(f"  +18Pro {rid} {rname}: {val}")

    print("\n=== Search '调色' / '色盘' in Editor ===")
    for val, (rid, rname) in sorted(ved.items()):
        if any(k in val for k in ["调色", "色盘", "滤镜", "复原"]):
            print(f"  [Editor] {rid} {rname}: {val}")


if __name__ == "__main__":
    main()
