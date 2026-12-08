import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

JADX = Path(r"D:\AI\Leica-camera\m17-camera-port\build\analysis\jadx\bin\jadx.bat")
APK_DIR = Path(r"D:\AI\Leica-camera\artifacts\apk-inputs")
OUT = (Path(__file__).resolve().parent / "decompiled")

JOBS = [
    (
        APK_DIR / "相机Mi18Pro_6.8.002230.0.apk",
        OUT / "18pro",
        [
            "Q4.h0", "Q4.l0", "Q4.q0", "U9.T", "S5.J", "E1.s2",
            "com.android.camera.features.mode.capture.f",
            "com.android.camera.features.mode.capture.Q0",
            "com.xiaomi.camera.mivi.filter.MIVIRenderTag",
            "Tu.r", "Mu.g",
            "r2.V0", "r2.h1", "E1.w",
        ],
    ),
    (
        APK_DIR / "相机Mi17Ultra_6.7.000500.0.apk",
        OUT / "17ultra",
        [
            "com.android.camera.features.mode.capture.N0",
            "com.xiaomi.camera.mivi.filter.MIVIRenderTag",
            "cv.s", "Vu.g",
            "s2.W0", "s2.i1", "F1.n",
        ],
    ),
    (
        APK_DIR / "小米相册-编辑-2.10.43.1.4(210994314.apk",
        OUT / "editor",
        [
            "j00.j2", "a00.g", "p00.f",
        ],
    ),
]


def run_one(args):
    apk, out_dir, cls = args
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [str(JADX), "--no-res", "-d", str(out_dir), "--single-class", cls, str(apk)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return cls, res.returncode, res.stderr.strip()[:120]


def main():
    tasks = []
    for apk, out_dir, classes in JOBS:
        for c in classes:
            tasks.append((apk, out_dir, c))
    with ThreadPoolExecutor(max_workers=4) as ex:
        for cls, rc, err in ex.map(run_one, tasks):
            print(f"  {cls}: rc={rc} {err}")


if __name__ == "__main__":
    main()
