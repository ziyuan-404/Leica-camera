import sys, re, struct, zipfile
from pathlib import Path
from find_gates import search_const16
from check_gates_callers import find_method_callers

APK_17U = Path(r'D:\AI\Leica-camera\artifacts\apk-inputs\相机Mi17Ultra_6.7.000500.0.apk')
APK_18P = Path(r'D:\AI\Leica-camera\artifacts\apk-inputs\相机Mi18Pro_6.8.002230.0.apk')

print("=== 17U const/16 2993 (FragmentCamStyleRearWorkspaceBottom) ===")
print(search_const16(APK_17U, 2993))

print("\n=== 18P const/16 2993 ===")
print(search_const16(APK_18P, 2993))

print("\n=== 18P callers of LPe/b;.m (styleVersion) ===")
h18 = find_method_callers(APK_18P, "LPe/b;", {"m"})
for m, cs in h18.items():
    print(f"  Pe/b.{m} ({len(cs)} callers):")
    for c in sorted(cs):
        print(f"    -> {c}")
