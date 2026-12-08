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


def find_classes_referencing_type(apk_path: Path, type_sub: str):
    hits = set()
    defined = set()
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            if type_sub.encode() not in dex:
                continue
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            field_ids_size, field_ids_off = struct.unpack_from('<II', dex, 80)
            method_ids_size, method_ids_off = struct.unpack_from('<II', dex, 88)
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

            target_tids = set()
            for ti in range(type_ids_size):
                ts = get_type(ti)
                if type_sub in ts:
                    target_tids.add(ti)
            if not target_tids:
                continue

            # Also find method_ids whose class_idx is in target_tids
            target_mids = set()
            for mi in range(method_ids_size):
                cidx = struct.unpack_from('<H', dex, method_ids_off + mi * 8)[0]
                if cidx in target_tids:
                    target_mids.add(mi)

            for ci in range(class_defs_size):
                off = class_defs_off + ci * 32
                class_idx, _, _, _, _, _, class_data_off, _ = struct.unpack_from('<IIIIIIII', dex, off)
                if class_idx in target_tids:
                    defined.add((name, get_type(class_idx)))
                if class_data_off == 0:
                    continue
                pos = class_data_off
                sf_cnt, pos = read_uleb128(dex, pos)
                if_cnt, pos = read_uleb128(dex, pos)
                dm_cnt, pos = read_uleb128(dex, pos)
                vm_cnt, pos = read_uleb128(dex, pos)
                # check field types
                cls_name = None
                fidx = 0
                for _ in range(sf_cnt):
                    d, pos = read_uleb128(dex, pos)
                    _, pos = read_uleb128(dex, pos)
                    fidx += d
                    tidx = struct.unpack_from('<H', dex, field_ids_off + fidx * 8 + 2)[0]
                    if tidx in target_tids:
                        cls_name = cls_name or get_type(class_idx)
                        hits.add((name, cls_name))
                fidx = 0
                for _ in range(if_cnt):
                    d, pos = read_uleb128(dex, pos)
                    _, pos = read_uleb128(dex, pos)
                    fidx += d
                    tidx = struct.unpack_from('<H', dex, field_ids_off + fidx * 8 + 2)[0]
                    if tidx in target_tids:
                        cls_name = cls_name or get_type(class_idx)
                        hits.add((name, cls_name))
                for _ in range(dm_cnt + vm_cnt):
                    _, pos = read_uleb128(dex, pos)
                    _, pos = read_uleb128(dex, pos)
                    code_off, pos = read_uleb128(dex, pos)
                    if code_off == 0 or cls_name is not None:
                        continue
                    insns_size = struct.unpack_from('<I', dex, code_off + 12)[0]
                    insns_bytes = dex[code_off + 16 : code_off + 16 + insns_size * 2]
                    u = 0
                    while u + 1 < insns_size:
                        op = insns_bytes[u * 2]
                        if op in (0x1C, 0x1F, 0x20, 0x22):
                            tid = struct.unpack_from('<H', insns_bytes, (u + 1) * 2)[0]
                            if tid in target_tids:
                                cls_name = get_type(class_idx)
                                hits.add((name, cls_name))
                                break
                            u += 2
                            continue
                        elif op in (0x6E, 0x6F, 0x70, 0x71, 0x72, 0x74, 0x75, 0x76, 0x77, 0x78) and u + 2 < insns_size:
                            mid = struct.unpack_from('<H', insns_bytes, (u + 1) * 2)[0]
                            if mid in target_mids:
                                cls_name = get_type(class_idx)
                                hits.add((name, cls_name))
                                break
                            u += 3
                            continue
                        u += 1
    return sorted(defined), sorted(hits)


for label, apk in [("18Pro", APK_18PRO), ("17Ultra", APK_17U), ("Editor", APK_EDITOR)]:
    d, h = find_classes_referencing_type(apk, "ColorCardView")
    print(f"\n=== {label} ColorCardView ===")
    print(f"  Defined ({len(d)}): {[x[1] for x in d[:10]]}")
    print(f"  Referenced by ({len(h)}):")
    for dex, c in h:
        if "ColorCardView" not in c:
            print(f"    [{dex}] {c}")
