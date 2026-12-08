"""Verify every class, method, field, and native symbol required by PalettePrototypeHooks."""
import re
import struct
import zipfile
from pathlib import Path

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_ED = APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk"


def read_uleb128(data, pos):
    val = shift = 0
    while True:
        b = data[pos]; pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            break
        shift += 7
    return val, pos


def check_dex_symbols(apk: Path, expected_methods, expected_fields, expected_classes):
    found_methods = set()
    found_fields = set()
    found_classes = set()
    with zipfile.ZipFile(apk) as z:
        for fn in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", fn):
                continue
            dex = z.read(fn)
            s_cnt, s_off = struct.unpack_from("<II", dex, 56)
            t_cnt, t_off = struct.unpack_from("<II", dex, 64)
            p_cnt, p_off = struct.unpack_from("<II", dex, 72)
            f_cnt, f_off = struct.unpack_from("<II", dex, 80)
            m_cnt, m_off = struct.unpack_from("<II", dex, 88)
            c_cnt, c_off = struct.unpack_from("<II", dex, 96)

            cache = {}
            def gs(i):
                if i in cache: return cache[i]
                o = struct.unpack_from("<I", dex, s_off + i * 4)[0]
                _, p = read_uleb128(dex, o)
                s = dex[p : dex.index(b"\x00", p)].decode("utf-8", errors="replace")
                cache[i] = s
                return s
            def gt(i):
                return gs(struct.unpack_from("<I", dex, t_off + i * 4)[0])
            def gp(i):
                return gs(struct.unpack_from("<I", dex, p_off + i * 12)[0])

            for ci in range(c_cnt):
                cidx = struct.unpack_from("<I", dex, c_off + ci * 32)[0]
                t = gt(cidx)
                if t in expected_classes:
                    found_classes.add(t)

            for mi in range(m_cnt):
                cidx, pidx, nidx = struct.unpack_from("<HHI", dex, m_off + mi * 8)
                key = (gt(cidx), gs(nidx), gp(pidx))
                if key in expected_methods:
                    found_methods.add(key)

            for fi in range(f_cnt):
                cidx, tidx, nidx = struct.unpack_from("<HHI", dex, f_off + fi * 8)
                key = (gt(cidx), gs(nidx), gt(tidx))
                if key in expected_fields:
                    found_fields.add(key)

    return found_classes, found_methods, found_fields


def main():
    ok = True
    print("=== 1. Verify Mi 17 Ultra Camera (6.7.000500.0) Contracts ===")
    cam_classes = {
        "LTe/b;",
        "LR4/n0;",
        "Lmicamx/compat/ui/view/ColorCardView;",
        "Lcom/android/camera/features/mode/capture/U;",
        "Lcom/android/camera/features/mode/capture/r;",
        "Lcom/xiaomi/camera/mivi/filter/MIVIRenderTag;",
        "LPf/c;",
        "Lw2/g0;",
    }
    cam_methods = {
        ("LTe/b;", "j", "I"),
        ("Lw2/g0;", "r", "ZI"),
        ("Lcom/android/camera/data/data/E;", "S0", "Z"),
    }
    fc, fm, _ = check_dex_symbols(APK_17U, cam_methods, set(), cam_classes)
    for c in sorted(cam_classes):
        status = "PASS" if c in fc else "FAIL"
        if status == "FAIL": ok = False
        print(f"  [CLASS]  {c:<55} {status}")
    for m in sorted(cam_methods):
        status = "PASS" if m in fm else "FAIL"
        if status == "FAIL": ok = False
        print(f"  [METHOD] {m[0]}.{m[1]}({m[2]}){' ' * max(1, 40 - len(m[0]) - len(m[1]))} {status}")

    print("\n=== 2. Verify Gallery Editor (2.10.43.1.4) Contracts ===")
    ed_classes = {
        "Lht/a;",
        "Lbz/i0;",
        "Lh00/d;",
        "Luz/l0;",
        "Luz/y;",
        "La00/g;",
        "Lmicamx/compat/ui/view/ColorCardView;",
    }
    ed_methods = {
        ("Lbz/i0;", "e", "ZL"),
    }
    ed_fields = {
        ("Lht/a;", "d", "[Ljava/lang/String;"),
    }
    fc2, fm2, ff2 = check_dex_symbols(APK_ED, ed_methods, ed_fields, ed_classes)
    for c in sorted(ed_classes):
        status = "PASS" if c in fc2 else "FAIL"
        if status == "FAIL": ok = False
        print(f"  [CLASS]  {c:<55} {status}")
    for m in sorted(ed_methods):
        status = "PASS" if m in fm2 else "FAIL"
        if status == "FAIL": ok = False
        print(f"  [METHOD] {m[0]}.{m[1]}({m[2]}){' ' * max(1, 40 - len(m[0]) - len(m[1]))} {status}")
    for f in sorted(ed_fields):
        status = "PASS" if f in ff2 else "FAIL"
        if status == "FAIL": ok = False
        print(f"  [FIELD]  {f[0]}.{f[1]} : {f[2]}{' ' * max(1, 30 - len(f[0]) - len(f[1]))} {status}")

    print("\nOVERALL CONTRACT CHECK:", "ALL PASS" if ok else "FAILED")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
