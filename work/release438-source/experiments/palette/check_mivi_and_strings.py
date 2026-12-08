import re
import subprocess
import zipfile
from pathlib import Path

AAPT2 = Path(r"D:\AI\rear screen\android-sdk\build-tools\37.0.0\aapt2.exe")
APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_18P = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"


def dump_zh_and_def(apk: Path):
    proc = subprocess.run([str(AAPT2), "dump", "resources", str(apk)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    res = {}  # id -> (name, def_val, zh_val)
    cur_id = cur_name = None
    def_val = zh_val = None
    for line in proc.stdout.splitlines():
        s = line.strip()
        if s.startswith("resource 0x"):
            if cur_id and cur_name.startswith("string/"):
                res[cur_id] = (cur_name, def_val, zh_val)
            parts = s.split()
            cur_id = parts[1]
            cur_name = parts[2] if len(parts) > 2 else ""
            def_val = zh_val = None
        elif cur_name and cur_name.startswith("string/"):
            if s.startswith('() "'):
                m = re.match(r'\(\)\s+"(.*)"', s)
                if m: def_val = m.group(1)
            elif s.startswith('(zh-rCN) "'):
                m = re.match(r'\(zh-rCN\)\s+"(.*)"', s)
                if m: zh_val = m.group(1)
    if cur_id and cur_name.startswith("string/"):
        res[cur_id] = (cur_name, def_val, zh_val)
    return res


def try_decode_xiaomi_masked(s: str):
    if not s or len(s) < 2:
        return None
    # Key is first char ^ 0x40 (or check ASCII printable first char)
    c0 = ord(s[0])
    if c0 >= 128:
        return None
    # Try keys: c0 ^ 0x40, c0, etc.
    for key in [c0 ^ 0x40, c0]:
        dec = "".join(chr(ord(ch) ^ key) for ch in s[1:])
        # Check if decoded looks like valid Chinese or English
        cjk = sum(1 for ch in dec if '\u4e00' <= ch <= '\u9fff')
        if cjk >= max(1, len(dec) // 3):
            return dec, hex(key)
    return None


def main():
    r17 = dump_zh_and_def(APK_17U)
    r18 = dump_zh_and_def(APK_18P)
    zh18_set = {zh for (_, _, zh) in r18.values() if zh}

    print("=== 17Ultra masked zh-rCN strings that decode to plaintext in 18Pro ===")
    matched = []
    unmatched = []
    for rid, (rname, dval, zval) in sorted(r17.items()):
        if not zval:
            continue
        dec_info = try_decode_xiaomi_masked(zval)
        if dec_info:
            dec, key = dec_info
            if dec in zh18_set:
                matched.append((rid, rname, zval, dec, key))
            else:
                unmatched.append((rid, rname, zval, dec, key))

    print(f"Matched against 18Pro plaintext: {len(matched)} strings!")
    for rid, rname, raw, dec, key in matched[:60]:
        print(f"  {rid} ({rname}) [key={key}]: {raw!r}  ==>  {dec}")
    if len(matched) > 60:
        print(f"  ... and {len(matched) - 60} more matched strings!")
    print(f"Decoded but not exact-matched in 18Pro: {len(unmatched)}")
    for rid, rname, raw, dec, key in unmatched[:15]:
        print(f"  [UNM] {rid} ({rname}) [key={key}]: {dec[:60]}")

    # Check MIVILutSaver & non-destructive filter strings in 17U vs 18P
    print("\n=== Check non-destructive filter / MIVILutSaver / saveOriginal in 17U vs 18P ===")
    for label, apk in [("17U", APK_17U), ("18P", APK_18P)]:
        hits = set()
        with zipfile.ZipFile(apk) as z:
            for fn in z.namelist():
                if re.match(r"^classes\d*\.dex$", fn):
                    d = z.read(fn)
                    for kw in [b"MIVILutSaver", b"nonDestructive", b"NonDestructive", b"isSupportFilterEdit", b"supportFilterOrigin", b"saveFilterOriginal", b"original_image", b"styleAdjust", b"StyleAdjustEffect", b"supportCamStyle", b"camera.feature.styleVersion"]:
                        if kw in d:
                            hits.add(kw.decode())
        print(f"  {label}: {sorted(hits)}")


if __name__ == "__main__":
    main()
