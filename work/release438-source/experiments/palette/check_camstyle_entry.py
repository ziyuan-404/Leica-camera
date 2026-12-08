import sys, zipfile, re, struct
from pathlib import Path
from find_colorcard import find_classes_referencing_type
from check_gates_callers import find_method_callers

APK_17U = Path(r'D:\AI\Leica-camera\artifacts\apk-inputs\相机Mi17Ultra_6.7.000500.0.apk')
APK_18P = Path(r'D:\AI\Leica-camera\artifacts\apk-inputs\相机Mi18Pro_6.8.002230.0.apk')

print("=== 17U callers of Lw2/g0;.r ===")
print(find_method_callers(APK_17U, "Lw2/g0;", {"r"}))

for cls in [
    "Lcom/android/camera/features/mode/capture/U;",
    "Lcom/android/camera/features/mode/capture/T;",
    "Lcom/android/camera/features/mode/capture/S;",
]:
    _, h = find_classes_referencing_type(APK_17U, cls)
    print(f"\n=== 17U refs to {cls} ===")
    for dex, c in h:
        if cls not in c:
            print(f"  [{dex}] {c}")

# Also check camera.feature.styleVersion in 18Pro!
from find_string_xrefs import find_xrefs_in_dex
with zipfile.ZipFile(APK_18P) as z:
    for fn in sorted(z.namelist()):
        if re.match(r'^classes\d*\.dex$', fn):
            res = find_xrefs_in_dex(z.read(fn), ['camera.feature.styleVersion'])
            if res:
                print(f"\n=== 18Pro camera.feature.styleVersion in {fn}: {res} ===")
