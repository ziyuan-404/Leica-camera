import re
import subprocess
import zipfile
from pathlib import Path
import sys
from find_colorcard import find_classes_referencing_type

APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
APK_17U = APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk"
APK_18PRO = APK_DIR / "相机Mi18Pro_6.8.002230.0.apk"
AAPT2 = Path(r"D:\AI\rear screen\android-sdk\build-tools\37.0.0\aapt2.exe")

print("=== 1. Callers of T6/q (CamStylePanelProtocol) in 17Ultra ===")
_, h = find_classes_referencing_type(APK_17U, "LT6/q;")
for dex, c in h:
    print(f"  [{dex}] {c}")

print("\n=== 2. Check layout/f8n and filter_edit_tab_palette in 17Ultra resources ===")
proc = subprocess.run([str(AAPT2), "dump", "resources", str(APK_17U)], capture_output=True, text=True, encoding="utf-8", errors="replace")
lines = proc.stdout.splitlines()
for i, line in enumerate(lines):
    if any(k in line for k in ["layout/f8n", "id/gnn", "id/gno", "filter_edit_tab", "new_filter_style", "filter_edit_panel"]):
        print("  ", line.strip())
        if i + 1 < len(lines):
            print("    ", lines[i+1].strip())
