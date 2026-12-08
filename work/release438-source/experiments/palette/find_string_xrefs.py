import re
import struct
import zipfile
from pathlib import Path

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_EDITOR = APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk"


def read_uleb128(data, pos):
    val = 0
    shift = 0
    while True:
        b = data[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            break
        shift += 7
    return val, pos


def find_xrefs_in_dex(dex: bytes, target_substrings):
    if dex[:4] != b'dex\n':
        return {}
    string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
    type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
    class_defs_size, class_defs_off = struct.unpack_from('<II', dex, 96)

    # First find matching string indices
    target_str_ids = {}
    strings_cache = {}
    def get_str(idx):
        if idx in strings_cache:
            return strings_cache[idx]
        off = struct.unpack_from('<I', dex, string_ids_off + idx * 4)[0]
        _, pos = read_uleb128(dex, off)
        end = dex.index(b'\x00', pos)
        s = dex[pos:end].decode('utf-8', errors='replace')
        strings_cache[idx] = s
        return s

    for i in range(string_ids_size):
        s = get_str(i)
        for t in target_substrings:
            if t in s:
                target_str_ids[i] = s
                break

    if not target_str_ids:
        return {}

    def get_type(idx):
        desc_idx = struct.unpack_from('<I', dex, type_ids_off + idx * 4)[0]
        return get_str(desc_idx)

    # Scan class_defs -> class_data -> methods -> insns for const-string (0x1a) / const-string/jumbo (0x1b)
    results = {}  # target_str -> set(class_name)
    for ci in range(class_defs_size):
        off = class_defs_off + ci * 32
        class_idx, _, _, _, _, _, class_data_off, _ = struct.unpack_from('<IIIIIIII', dex, off)
        if class_data_off == 0:
            continue
        pos = class_data_off
        sf_cnt, pos = read_uleb128(dex, pos)
        if_cnt, pos = read_uleb128(dex, pos)
        dm_cnt, pos = read_uleb128(dex, pos)
        vm_cnt, pos = read_uleb128(dex, pos)
        for _ in range(sf_cnt + if_cnt):
            _, pos = read_uleb128(dex, pos)
            _, pos = read_uleb128(dex, pos)
        cls_name = None
        for _ in range(dm_cnt + vm_cnt):
            _, pos = read_uleb128(dex, pos)
            _, pos = read_uleb128(dex, pos)
            code_off, pos = read_uleb128(dex, pos)
            if code_off == 0:
                continue
            insns_size = struct.unpack_from('<I', dex, code_off + 12)[0]
            insns_start = code_off + 16
            # Fast scan of 16-bit code units
            u = 0
            while u < insns_size:
                word = struct.unpack_from('<H', dex, insns_start + u * 2)[0]
                op = word & 0xFF
                if op == 0x1A and u + 1 < insns_size:  # const-string vAA, string@BBBB
                    sid = struct.unpack_from('<H', dex, insns_start + (u + 1) * 2)[0]
                    if sid in target_str_ids:
                        if cls_name is None:
                            cls_name = get_type(class_idx)
                        results.setdefault(target_str_ids[sid], set()).add(cls_name)
                    u += 2
                    continue
                elif op == 0x1B and u + 2 < insns_size:  # const-string/jumbo vAA, string@BBBBBBBB
                    sid = struct.unpack_from('<I', dex, insns_start + (u + 1) * 2)[0]
                    if sid in target_str_ids:
                        if cls_name is None:
                            cls_name = get_type(class_idx)
                        results.setdefault(target_str_ids[sid], set()).add(cls_name)
                    u += 3
                    continue
                u += 1
    return results


def scan(apk_path: Path, label: str, targets):
    print(f"\n================ {label} ================")
    all_res = {}
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if re.match(r"^classes\d*\.dex$", name):
                res = find_xrefs_in_dex(z.read(name), targets)
                for s, cs in res.items():
                    all_res.setdefault(s, set()).update(cs)
    for s in sorted(all_res.keys()):
        cs = sorted(all_res[s])
        print(f"  STR: {s!r}")
        for c in cs[:15]:
            print(f"       -> {c}")


def main():
    cam_targets = [
        "filter_edit_tab_palette",
        "LutPaletteGenerator",
        "createPaletteItem",
        ";Grain=",
        ";VignetteIntensity=",
        "ComponentManuallySoftLight",
        "ComponentManuallyVignette",
        "RecipeListItem",
        "lut_palette_",
        "isSupportFilter",
        "supportFilter",
        "isSupportPalette",
        "supportPalette",
        "FilterUpgrade",
        "filter_upgrade",
        "ColorPalette",
        "color_palette",
        "CustomStyle",
        "StyleAdjust",
        "SoftLight",
    ]
    scan(APK_18PRO, "18Pro Camera", cam_targets)
    scan(APK_17U, "17Ultra Camera", cam_targets)

    ed_targets = [
        "@StyleAdjustEffect",
        "photo_guide_desc_filter_new",
        "ColorPaletteView",
        "applyFilterEffect: SoftLight",
        "isSupportFilter",
        "supportPalette",
        "isSupportPalette",
        "filter_new",
        "filterNew",
        "palette",
    ]
    scan(APK_EDITOR, "Gallery Editor", ed_targets)


if __name__ == "__main__":
    main()
