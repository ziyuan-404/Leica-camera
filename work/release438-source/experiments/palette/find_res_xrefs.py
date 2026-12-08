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


def find_int_const_and_type_xrefs(apk_path: Path, target_ints, target_type_subs=()):
    res_ints = {x: set() for x in target_ints}
    res_types = {t: set() for t in target_type_subs}
    packed_targets = {x: struct.pack('<I', x) for x in target_ints}

    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            if dex[:4] != b'dex\n':
                continue
            # Quick pre-check
            has_any_int = any(b in dex for b in packed_targets.values())
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            class_defs_size, class_defs_off = struct.unpack_from('<II', dex, 96)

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

            def get_type(idx):
                desc_idx = struct.unpack_from('<I', dex, type_ids_off + idx * 4)[0]
                return get_str(desc_idx)

            target_type_ids = {}
            if target_type_subs:
                for ti in range(type_ids_size):
                    ts = get_type(ti)
                    for sub in target_type_subs:
                        if sub in ts:
                            target_type_ids[ti] = sub

            if not has_any_int and not target_type_ids:
                continue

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
                    insns_bytes = dex[code_off + 16 : code_off + 16 + insns_size * 2]
                    if has_any_int:
                        for x, pb in packed_targets.items():
                            if pb in insns_bytes:
                                if cls_name is None:
                                    cls_name = get_type(class_idx)
                                res_ints[x].add(cls_name)
                    if target_type_ids:
                        # check check-cast (0x1f), instance-of (0x20), new-instance (0x22), const-class (0x1c)
                        u = 0
                        while u + 1 < insns_size:
                            op = insns_bytes[u * 2]
                            if op in (0x1C, 0x1F, 0x20, 0x22):
                                tid = struct.unpack_from('<H', insns_bytes, (u + 1) * 2)[0]
                                if tid in target_type_ids:
                                    if cls_name is None:
                                        cls_name = get_type(class_idx)
                                    res_types[target_type_ids[tid]].add(cls_name)
                                u += 2
                                continue
                            u += 1
    return res_ints, res_types


def main():
    print("=== 18Pro Resource ID xrefs ===")
    ri, _ = find_int_const_and_type_xrefs(
        APK_18PRO,
        [0x7f140778, 0x7f140779, 0x7f140c43, 0x7f140764, 0x7f141603, 0x7f140815, 0x7f141491, 0x7f141492, 0x7f141494, 0x7f141496]
    )
    for k, v in ri.items():
        print(f"  0x{k:08x}: {sorted(v)}")

    print("\n=== Editor Resource ID & ColorPaletteView xrefs ===")
    ri_ed, rt_ed = find_int_const_and_type_xrefs(
        APK_EDITOR,
        [0x7f140b2d, 0x7f140b3f],
        ["ColorPaletteView"]
    )
    for k, v in ri_ed.items():
        print(f"  0x{k:08x}: {sorted(v)}")
    for k, v in rt_ed.items():
        print(f"  TYPE {k}: {sorted(v)}")


if __name__ == "__main__":
    main()
