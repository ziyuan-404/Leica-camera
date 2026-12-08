from pathlib import Path

BASE = (Path(__file__).resolve().parent / "decompiled/17ultra/sources")

for pat in ["A4\\v1.java", "capture\\r.java", "h1.java"]:
    for p in BASE.rglob("*.java"):
        if str(p).endswith(pat):
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            print(f"\n================ {p.relative_to(BASE)} ({len(lines)} lines) ================")
            for i, l in enumerate(lines):
                if any(k in l for k in ["2993", "3136", "3539", "styleVersion", ".j()", "C5230g0"]):
                    for j in range(max(0, i-12), min(len(lines), i+14)):
                        print(f"  {j+1}: {lines[j]}")
                    print("  ----")
