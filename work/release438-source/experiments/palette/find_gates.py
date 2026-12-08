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


def search_const16(apk_path: Path, target_val: int):
    hits = set()
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            class_defs_size, class_defs_off = struct.unpack_from('<II', dex, 96)
            cache = {}
            def get_str(i):
                if i in cache: return cache[i]
                off = struct.unpack_from('<I', dex, string_ids_off + i * 4)[0]
                _, p = read_uleb128(dex, off)
                s = dex[p:dex.index(b'\x00', p)].decode('utf-8', errors='replace')
                cache[i] = s
                return s
            def get_type(i):
                return get_str(struct.unpack_from('<I', dex, type_ids_off + i * 4)[0])
            for ci in range(class_defs_size):
                off = class_defs_off + ci * 32
                class_idx, _, _, _, _, _, class_data_off, _ = struct.unpack_from('<IIIIIIII', dex, off)
                if class_data_off == 0: continue
                pos = class_data_off
                sf, pos = read_uleb128(dex, pos)
                inf, pos = read_uleb128(dex, pos)
                dm, pos = read_uleb128(dex, pos)
                vm, pos = read_uleb128(dex, pos)
                for _ in range(sf + inf):
                    _, pos = read_uleb128(dex, pos)
                    _, pos = read_uleb128(dex, pos)
                for _ in range(dm + vm):
                    _, pos = read_uleb128(dex, pos)
                    _, pos = read_uleb128(dex, pos)
                    code_off, pos = read_uleb128(dex, pos)
                    if code_off == 0: continue
                    insns_size = struct.unpack_from('<I', dex, code_off + 12)[0]
                    ib = dex[code_off + 16 : code_off + 16 + insns_size * 2]
                    u = 0
                    while u + 1 < insns_size:
                        op = ib[u * 2]
                        if op == 0x13:  # const/16 vAA, #+BBBB
                            v = struct.unpack_from('<h', ib, (u + 1) * 2)[0]
                            if v == target_val:
                                hits.add(get_type(class_idx))
                                break
                            u += 2
                            continue
                        u += 1
    return sorted(hits)


def search_strings(apk_path: Path, kw_list):
    found = set()
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            for i in range(string_ids_size):
                off = struct.unpack_from('<I', dex, string_ids_off + i * 4)[0]
                _, p = read_uleb128(dex, off)
                s = dex[p:dex.index(b'\x00', p)].decode('utf-8', errors='replace')
                low = s.lower()
                if len(s) < 120 and any(k in low for k in kw_list):
                    found.add(s)
    return sorted(found)


print("=== 17Ultra const/16 3136 (FragmentNewFilterStyle) ===")
print(search_const16(APK_17U, 3136))

print("\n=== 18Pro const/16 3136 (FragmentNewFilterStyle) ===")
print(search_const16(APK_18PRO, 3136))

print("\n=== 17Ultra feature strings (camstyle/filterstyle/colorcard/newfilter) ===")
for s in search_strings(APK_17U, ["camstyle", "cam_style", "newfilter", "new_filter", "colorcard", "color_card", "filterstyle", "filter_style", "filter_upgrade"]):
    print("  ", s)

print("\n=== Editor feature strings (filter_new/filternew/colorcard/palette/styleadjust) ===")
for s in search_strings(APK_EDITOR, ["filter_new", "filternew", "colorcard", "color_card", "palette", "styleadjust", "style_adjust", "supportnewfilter", "supportfilter"]):
    print("  ", s)
