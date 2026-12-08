from pathlib import Path
import re

# 1. Decode ht.a.f29080d
hta = (Path(__file__).resolve().parent / "decompiled/editor/sources/ht/a.java").read_text(encoding='utf-8')
def dec(s):
    return ''.join(chr(ord(c) ^ ((-906664751) & 0xFFFF)) for c in s)
for m in re.finditer(r'f29080d\s*=\s*new String\[\]\{([^}]+)\}', hta):
    strs = re.findall(r'"([^"]+)"', m.group(1))
    print('Editor ht.a.f29080d decoded:', [dec(s) for s in strs])

# 2. Check U5/M.java around .j()
u5m = (Path(__file__).resolve().parent / "decompiled/17ultra/sources/U5/M.java").read_text(encoding='utf-8', errors='replace').splitlines()
for i, l in enumerate(u5m):
    if '.j()' in l or 'styleVersion' in l or '3136' in l:
        print(f'=== U5.M line {i+1} ===')
        for j in range(max(0, i-6), min(len(u5m), i+15)):
            print(f'{j+1}: {u5m[j]}')

# 3. Check P.java around 3136
pj = (Path(__file__).resolve().parent / "decompiled/17ultra/sources/com/android/camera/features/mode/capture/P.java").read_text(encoding='utf-8', errors='replace').splitlines()
for i, l in enumerate(pj):
    if '3136' in l:
        print(f'=== P.java line {i+1} ===')
        for j in range(max(0, i-12), min(len(pj), i+12)):
            print(f'{j+1}: {pj[j]}')

# 4. Check e00/u.java around f29080d
eu = (Path(__file__).resolve().parent / "decompiled/editor/sources/e00/u.java").read_text(encoding='utf-8', errors='replace').splitlines()
for i, l in enumerate(eu):
    if 'f29080d' in l or 'i0.e' in l:
        print(f'=== e00.u line {i+1} ===')
        for j in range(max(0, i-6), min(len(eu), i+12)):
            print(f'{j+1}: {eu[j]}')
