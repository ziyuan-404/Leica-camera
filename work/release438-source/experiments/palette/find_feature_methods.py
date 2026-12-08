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


def inspect_calls_in_classes(apk_path: Path, target_classes, filter_owner_subs):
    results = {}  # cls -> set((owner, method, proto))
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            proto_ids_size, proto_ids_off = struct.unpack_from('<II', dex, 72)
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
            def get_proto(i):
                shorty_idx = struct.unpack_from('<I', dex, proto_ids_off + i * 12)[0]
                return get_str(shorty_idx)

            for ci in range(class_defs_size):
                off = class_defs_off + ci * 32
                class_idx, _, _, _, _, _, class_data_off, _ = struct.unpack_from('<IIIIIIII', dex, off)
                if class_data_off == 0: continue
                cname = get_type(class_idx)
                if cname not in target_classes:
                    continue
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
                    while u + 2 < insns_size:
                        op = ib[u * 2]
                        if op in (0x6E, 0x6F, 0x70, 0x71, 0x72, 0x74, 0x75, 0x76, 0x77, 0x78):
                            mid = struct.unpack_from('<H', ib, (u + 1) * 2)[0]
                            if mid < method_ids_size:
                                owner_idx, proto_idx, name_idx = struct.unpack_from('<HHI', dex, method_ids_off + mid * 8)
                                owner = get_type(owner_idx)
                                mname = get_str(name_idx)
                                proto = get_proto(proto_idx)
                                if any(sub in owner for sub in filter_owner_subs):
                                    results.setdefault(cname, set()).add((owner, mname, proto))
                            u += 3
                            continue
                        u += 1
    return results


print("=== 17Ultra Te/b & Common calls in CamStyle/Filter classes ===")
r17 = inspect_calls_in_classes(
    APK_17U,
    {
        "LL4/A;",
        "Lcom/android/camera/features/mode/capture/P;",
        "Lcom/android/camera/features/mode/capture/N0;",
        "LR4/n0;",
        "LA4/m;",
        "LA4/N0;",
        "LA4/i1;",
        "LA4/s1;",
        "LA4/v1;",
        "LR5/c;",
    },
    ["LTe/b;", "럮럢럠"]
)
for cls, calls in sorted(r17.items()):
    print(f"  {cls}:")
    for owner, mname, proto in sorted(calls):
        print(f"    -> {owner}.{mname} ({proto})")

print("\n=== Editor boolean/feature calls in filter/palette classes ===")
red = inspect_calls_in_classes(
    APK_EDITOR,
    {
        "Lj00/j2$a$a;",
        "Lj00/j2;",
        "Lh00/d;",
        "Luz/q;",
        "Luz/l0;",
        "Luz/y;",
        "Lp00/f;",
    },
    ["Lrt/", "Lcom/miui/mediaeditor/", "Lyi/", "Lbb/", "Lwd/", "Lg00/", "Lh00/", "La00/", "Lp00/", "Lbz/"]
)
for cls, calls in sorted(red.items()):
    bool_calls = [(o, m, p) for (o, m, p) in sorted(calls) if p.startswith("Z") and len(p) <= 2]
    print(f"  {cls} (boolean calls, {len(bool_calls)}):")
    for owner, mname, proto in bool_calls[:40]:
        print(f"    -> {owner}.{mname} ({proto})")
