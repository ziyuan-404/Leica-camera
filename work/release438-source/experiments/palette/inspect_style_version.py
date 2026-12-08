from pathlib import Path

BASE = (Path(__file__).resolve().parent / "decompiled")

def find_file(root: Path, name_sub: str):
    for p in root.rglob("*.java"):
        if p.name == name_sub or name_sub in str(p):
            return p
    return None

# 1. 18Pro Pe.b around styleVersion
peb = (BASE / "18pro/sources/Pe/b.java").read_text(encoding="utf-8", errors="replace").splitlines()
for i, l in enumerate(peb):
    if "styleVersion" in l:
        print("=== 18Pro Pe.b styleVersion ===")
        for j in range(max(0, i-4), min(len(peb), i+14)):
            print(f"  {j+1}: {peb[j]}")

# 2. 17U s2.Y0
y0_path = find_file(BASE / "17ultra/sources", "Y0.java")
print(f"\n=== 17U s2.Y0 ({y0_path}) ===")
if y0_path:
    print("\n".join(y0_path.read_text(encoding="utf-8", errors="replace").splitlines()[:90]))

# 3. 17U z1.b around C5230g0 / .r(
z1_path = find_file(BASE / "17ultra/sources", "z1\\b.java") or find_file(BASE / "17ultra/sources", "b.java")
# find exact z1
for p in (BASE / "17ultra/sources").rglob("*.java"):
    if "z1" in str(p.parent) and p.name == "b.java":
        z1_path = p
        break
print(f"\n=== 17U z1.b ({z1_path}) around C5230g0.r ===")
if z1_path:
    lines = z1_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, l in enumerate(lines):
        if "C5230g0" in l or ".r(" in l or "styleVersion" in l or "3136" in l:
            for j in range(max(0, i-4), min(len(lines), i+10)):
                print(f"  {j+1}: {lines[j]}")
            print("  ---")

# 4. 17U v2.U around C5230g0.r
v2_path = None
for p in (BASE / "17ultra/sources").rglob("*.java"):
    if "v2" in str(p.parent) and p.name == "U.java":
        v2_path = p
        break
print(f"\n=== 17U v2.U ({v2_path}) around C5230g0.r ===")
if v2_path:
    lines = v2_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, l in enumerate(lines):
        if "C5230g0" in l:
            for j in range(max(0, i-4), min(len(lines), i+12)):
                print(f"  {j+1}: {lines[j]}")
            print("  ---")

# 5. 17U capture/U.java (FragmentCamStyleRearWorkspaceBottom)
u_path = BASE / "17ultra/sources/com/android/camera/features/mode/capture/U.java"
print(f"\n=== 17U capture/U.java (first 60 lines) ===")
if u_path.exists():
    print("\n".join(u_path.read_text(encoding="utf-8", errors="replace").splitlines()[:60]))
