import re
import struct
import zipfile
from pathlib import Path

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"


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


def decode_xor_classname(s: str):
    # find key from 'Lcom/mi/device/' -> s starts with 'L'
    if not s.startswith('L') or len(s) < 16:
        return None
    key = ord(s[1]) ^ ord('c')
    out = []
    for ch in s[1:-1]:
        d = ord(ch) ^ key
        if 32 <= d < 127:
            out.append(chr(d))
        else:
            return None
    res = ''.join(out)
    if res.startswith('com.mi.device.'):
        return res, hex(key)
    return None


def list_device_classes(apk_path: Path):
    devs = []
    with zipfile.ZipFile(apk_path) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"^classes\d*\.dex$", name):
                continue
            dex = z.read(name)
            string_ids_size, string_ids_off = struct.unpack_from('<II', dex, 56)
            type_ids_size, type_ids_off = struct.unpack_from('<II', dex, 64)
            class_defs_size, class_defs_off = struct.unpack_from('<II', dex, 96)
            s_cache = {}
            def get_str(i):
                if i in s_cache: return s_cache[i]
                off = struct.unpack_from('<I', dex, string_ids_off + i * 4)[0]
                _, p = read_uleb128(dex, off)
                s = dex[p:dex.index(b'\x00', p)].decode('utf-8', errors='replace')
                s_cache[i] = s
                return s
            for ci in range(class_defs_size):
                class_idx = struct.unpack_from('<I', dex, class_defs_off + ci * 32)[0]
                t = get_str(struct.unpack_from('<I', dex, type_ids_off + class_idx * 4)[0])
                dec = decode_xor_classname(t)
                if dec:
                    devs.append((dec[0], dec[1], name, t))
    return sorted(devs)


d17 = list_device_classes(APK_17U)
d18 = list_device_classes(APK_18PRO)
set17 = {x[0] for x in d17}
set18 = {x[0] for x in d18}
print(f"17U device classes: {len(d17)}, 18Pro device classes: {len(d18)}")
print("Only in 18Pro:", sorted(set18 - set17))
print("Only in 17U:", sorted(set17 - set18))
for name in sorted(set18 - set17):
    for row in d18:
        if row[0] == name:
            print("  18Pro new device:", row[0], "dex=", row[2])
