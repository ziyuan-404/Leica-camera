import re
import struct
import zipfile
from pathlib import Path

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_EDITOR = APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk"


def parse_dex_strings_and_types(dex_bytes: bytes):
    # Minimal DEX parser for string_ids and class_defs
    if dex_bytes[:4] != b'dex\n':
        return [], []
    string_ids_size, string_ids_off = struct.unpack_from('<II', dex_bytes, 56)
    type_ids_size, type_ids_off = struct.unpack_from('<II', dex_bytes, 64)
    class_defs_size, class_defs_off = struct.unpack_from('<II', dex_bytes, 96)

    strings = []
    for i in range(string_ids_size):
        str_data_off = struct.unpack_from('<I', dex_bytes, string_ids_off + i * 4)[0]
        # skip uleb128 utf16_size
        pos = str_data_off
        while dex_bytes[pos] & 0x80:
            pos += 1
        pos += 1
        end = dex_bytes.index(b'\x00', pos)
        strings.append(dex_bytes[pos:end].decode('utf-8', errors='replace'))

    types = []
    for i in range(type_ids_size):
        desc_idx = struct.unpack_from('<I', dex_bytes, type_ids_off + i * 4)[0]
        types.append(strings[desc_idx] if desc_idx < len(strings) else "")

    classes = []
    for i in range(class_defs_size):
        class_idx = struct.unpack_from('<I', dex_bytes, class_defs_off + i * 32)[0]
        classes.append(types[class_idx] if class_idx < len(types) else "")

    return strings, classes


def scan_apk(apk_path: Path, label: str, patterns):
    print(f"\n================ {label}: {apk_path.name} ================")
    matched_classes = set()
    matched_strings = set()
    so_files = []
    with zipfile.ZipFile(apk_path) as z:
        for name in z.namelist():
            if name.endswith(".so"):
                so_files.append((name, z.getinfo(name).file_size))
            if re.match(r"^classes\d*\.dex$", name):
                data = z.read(name)
                strings, classes = parse_dex_strings_and_types(data)
                for c in classes:
                    low = c.lower()
                    if any(p in low for p in patterns):
                        matched_classes.add((name, c))
                for s in strings:
                    low = s.lower()
                    if any(p in low for p in patterns):
                        if len(s) < 180:
                            matched_strings.add(s)

    print(f"Native .so count: {len(so_files)}")
    print(f"Matched classes: {len(matched_classes)}")
    for dex, c in sorted(matched_classes)[:120]:
        print(f"  [CLS {dex}] {c}")
    print(f"Matched strings (filtered, showing up to 150 of {len(matched_strings)}):")
    # Prioritize interesting strings (vendor tags, feature flags, config keys)
    interesting = [
        s for s in sorted(matched_strings)
        if any(k in s.lower() for k in [
            "palette", "recipe", "softlight", "soft_light", "vignette", "grain",
            "coldwarm", "cold_warm", "greenmagenta", "magenta", "tone", "filter_new",
            "filternew", "filter_upgrade", "filterupgrade", "colorplate", "color_plate",
            "xiaomi.", "com.xiaomi", "support", "persist.", "ro.", "xmp", "exif"
        ])
    ]
    for s in interesting[:150]:
        print(f"  [STR] {s}")
    return so_files


def main():
    patterns_cam = [
        "palette", "recipe", "softlight", "soft_light", "coldwarm", "cold_warm",
        "filterupgrade", "filter_upgrade", "filternew", "filter_new",
        "colorplate", "color_plate", "colorwheel", "color_wheel",
        "customstyle", "custom_style", "photostyle", "photo_style",
        "vignette", "grain"
    ]
    so18 = scan_apk(APK_18PRO, "18Pro Camera", patterns_cam)
    so17 = scan_apk(APK_17U, "17Ultra Camera", patterns_cam)
    scan_apk(APK_EDITOR, "Gallery Editor 2.10.43.1.4", patterns_cam)

    # Compare .so files between 18Pro and 17U
    map18 = {n: sz for n, sz in so18}
    map17 = {n: sz for n, sz in so17}
    print("\n================ .SO DIFF (18Pro vs 17Ultra) ================")
    for n in sorted(set(map18) - set(map17)):
        print(f"  +ONLY 18Pro: {n} ({map18[n]} bytes)")
    for n in sorted(set(map17) - set(map18)):
        print(f"  +ONLY 17U:   {n} ({map17[n]} bytes)")
    for n in sorted(set(map18) & set(map17)):
        if map18[n] != map17[n]:
            print(f"  ~DIFF SIZE:  {n}: 18Pro={map18[n]} vs 17U={map17[n]}")


if __name__ == "__main__":
    main()
