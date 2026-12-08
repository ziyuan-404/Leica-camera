import re
import struct
import zipfile
from pathlib import Path

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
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


def find_method_callers(apk_path: Path, target_owner: str, target_methods: set):
    hits = {}  # method -> set(caller_cls)
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            method_ids_size, method_ids_off = struct.unpack_from('<II', dex, 88)
            class_defs_size, class_defs_off = struct.unpack_from('<II', dex, 96)
            s_cache = {}
            def get_str(i):
                if i in s_cache: return s_cache[i]
                off = struct.unpack_from('<I', dex, string_ids_off + i * 4)[0]
                _, p = read_uleb128(dex, off)
                s = dex[p:dex.index(b'\x00', p)].decode('utf-8', errors='replace')
                s_cache[i] = s
                return s
            def get_type(i):
                return get_str(struct.unpack_from('<I', dex, type_ids_off + i * 4)[0])

            target_mids = {}
            for mi in range(method_ids_size):
                owner_idx, _, name_idx = struct.unpack_from('<HHI', dex, method_ids_off + mi * 8)
                if get_type(owner_idx) == target_owner:
                    m = get_str(name_idx)
                    if m in target_methods:
                        target_mids[mi] = m
            if not target_mids:
                continue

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
                cname = None
                for _ in range(dm + vm):
                    _, pos = read_uleb128(dex, pos)
                    _, pos = read_uleb128(dex, pos)
                    code_off, pos = read_uleb128(dex, pos)
                    if code_off == 0: continue
                    insns_size = struct.unpack_from('<I', dex, code_off + 12)[0]
                    ib = dex[code_off + 16 : code_off + 16 + insns_size * 2]
                    u = 0
                    while u + 2 < insns_size:
                        op = ib[u * 2]
                        if op in (0x6E, 0x6F, 0x70, 0x71, 0x72, 0x74, 0x75, 0x76, 0x77, 0x78):
                            mid = struct.unpack_from('<H', ib, (u + 1) * 2)[0]
                            if mid in target_mids:
                                cname = cname or get_type(class_idx)
                                hits.setdefault(target_mids[mid], set()).add(cname)
                            u += 3
                            continue
                        u += 1
    return hits


def find_field_users(apk_path: Path, target_owner: str):
    hits = {}  # field -> set(cls)
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            field_ids_size, field_ids_off = struct.unpack_from('<II', dex, 80)
            class_defs_size, class_defs_off = struct.unpack_from('<II', dex, 96)
            s_cache = {}
            def get_str(i):
                if i in s_cache: return s_cache[i]
                off = struct.unpack_from('<I', dex, string_ids_off + i * 4)[0]
                _, p = read_uleb128(dex, off)
                s = dex[p:dex.index(b'\x00', p)].decode('utf-8', errors='replace')
                s_cache[i] = s
                return s
            def get_type(i):
                return get_str(struct.unpack_from('<I', dex, type_ids_off + i * 4)[0])
            target_fids = {}
            for fi in range(field_ids_size):
                owner_idx, _, name_idx = struct.unpack_from('<HHI', dex, field_ids_off + fi * 8)
                if get_type(owner_idx) == target_owner:
                    target_fids[fi] = get_str(name_idx)
            if not target_fids:
                continue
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
                cname = None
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
                        if 0x52 <= op <= 0x6D:  # iget/iput/sget/sput
                            fid = struct.unpack_from('<H', ib, (u + 1) * 2)[0]
                            if fid in target_fids:
                                cname = cname or get_type(class_idx)
                                hits.setdefault(target_fids[fid], set()).add(cname)
                            u += 2
                            continue
                        u += 1
    return hits


print("=== 17Ultra callers of Te/b.h1, i1, j1, j ===")
h17 = find_method_callers(APK_17U, "LTe/b;", {"h1", "i1", "j1", "j"})
for m, cs in sorted(h17.items()):
    print(f"  Te/b.{m} ({len(cs)} callers):")
    for c in sorted(cs)[:30]:
        print(f"    -> {c}")

print("\n=== Editor users of Lht/a; fields ===")
hed = find_field_users(APK_EDITOR, "Lht/a;")
for f, cs in sorted(hed.items()):
    print(f"  ht/a.{f} ({len(cs)} users): {sorted(cs)}")
