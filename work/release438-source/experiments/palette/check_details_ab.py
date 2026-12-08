import re
import struct
import zipfile
from pathlib import Path
import sys
from find_string_xrefs import find_xrefs_in_dex

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_18P = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"

print("=== 1. Check original_image & MIVILutSaver & styleVersion xrefs in 17U ===")
with zipfile.ZipFile(APK_17U) as z:
    for fn in sorted(z.namelist()):
        if re.match(r'^classes\d*\.dex$', fn):
            res = find_xrefs_in_dex(z.read(fn), [
                'MIVILutSaver', 'original_image', 'supportFilterEdit',
                'pref_camera_filter_edit', 'isSupportSaveOriginal',
                'save_original', 'FilterEdit', 'NonDestructive'
            ])
            for k, v in res.items():
                print(f"  [{fn}] {k!r} -> {sorted(v)[:10]}")

print("\n=== 2. Check all occurrences of .j() / .m() comparisons in decompiled files ===")
for p in (Path(__file__).resolve().parent / "decompiled/17ultra/sources").rglob("*.java"):
    txt = p.read_text(encoding="utf-8", errors="replace")
    for i, l in enumerate(txt.splitlines(), 1):
        if "bVar.j()" in l or "f16436a.j()" in l or "bVar2.j()" in l:
            print(f"  {p.name}:{i}: {l.strip()}")

print("\n=== 3. Check 18Pro Hongkong/Madrid q0() return value ===")
# In 18Pro, find Hongkong class in classes3.dex and inspect q0() bytecode
with zipfile.ZipFile(APK_18P) as z:
    dex = z.read("classes3.dex")
    s_cnt, s_off = struct.unpack_from('<II', dex, 56)
    t_cnt, t_off = struct.unpack_from('<II', dex, 64)
    m_cnt, m_off = struct.unpack_from('<II', dex, 88)
    c_cnt, c_off = struct.unpack_from('<II', dex, 96)
    def read_u(pos):
        v = sh = 0
        while True:
            b = dex[pos]; pos += 1
            v |= (b & 0x7f) << sh
            if not (b & 0x80): break
            sh += 7
        return v, pos
    def gs(i):
        o = struct.unpack_from('<I', dex, s_off + i*4)[0]
        _, p = read_u(o)
        return dex[p:dex.index(b'\x00', p)].decode('utf-8', errors='replace')
    def gt(i):
        return gs(struct.unpack_from('<I', dex, t_off + i*4)[0])
    for ci in range(c_cnt):
        cidx, _, _, _, _, _, cdo, _ = struct.unpack_from('<IIIIIIII', dex, c_off + ci*32)
        t = gt(cidx)
        if not t.startswith('L') or len(t) < 16 or cdo == 0: continue
        key = ord(t[1]) ^ ord('c')
        dec = ''.join(chr(ord(ch) ^ key) if 32 <= (ord(ch)^key) < 127 else '?' for ch in t[1:-1])
        if dec.startswith('com.mi.device.'):
            pos = cdo
            sf, pos = read_u(pos); inf, pos = read_u(pos); dm, pos = read_u(pos); vm, pos = read_u(pos)
            for _ in range(sf + inf):
                _, pos = read_u(pos); _, pos = read_u(pos)
            midx = 0
            for _ in range(dm):
                d, pos = read_u(pos); _, pos = read_u(pos); _, pos = read_u(pos)
                midx += d
            midx = 0
            for _ in range(vm):
                d, pos = read_u(pos); _, pos = read_u(pos); co, pos = read_u(pos)
                midx += d
                _, _, nidx = struct.unpack_from('<HHI', dex, m_off + midx*8)
                if gs(nidx) == 'q0' and co != 0:
                    isz = struct.unpack_from('<I', dex, co + 12)[0]
                    ib = dex[co+16 : co+16+isz*2]
                    print(f"  {dec}.q0() bytecode ({isz} units): {ib.hex()}")
