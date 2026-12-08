"""Exercise pre-boot camera gating and same-core OTA marker recovery."""

import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path


INSTALLER = Path(__file__).resolve().parent
CORE = "a" * 64
OTHER_CORE = "b" * 64
OLD_FIRMWARE = "system|1|odm|1"
NEW_FIRMWARE = "system|1|odm|2"
GETPROP = """
getprop() {
  case "$1" in
    ro.system.build.fingerprint) printf '%s\n' system ;;
    ro.system.build.version.incremental) printf '%s\n' 1 ;;
    ro.odm.build.fingerprint) printf '%s\n' odm ;;
    ro.odm.build.version.incremental) printf '%s\n' "$ODM_VERSION" ;;
  esac
}
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run_early(module, current_core, factory_sha, odm_version="1"):
    shell = GETPROP + """
sha256sum() {
  case "$1" in
    /odm/lib64/hw/camera.qcom.core.so) printf '%s  %s\n' "$CURRENT_CORE" "$1" ;;
    */original-camera.apk) printf '%s  %s\n' "$CAMERA_SHA" "$1" ;;
    /product/priv-app/Camera/Camera.apk)
      [ "$FACTORY_SHA" != missing ] && printf '%s  %s\n' "$FACTORY_SHA" "$1" ;;
    *) return 1 ;;
  esac
}
chcon() { :; }
mount() { printf '%s\n' "$3" > "$MODDIR/overlay"; }
rm() { return 1; }
. "$0"
"""
    overlay = module / "overlay"
    overlay.unlink(missing_ok=True)
    result = subprocess.run(
        ["sh", "-c", shell, str(module / "post-fs-data.sh")],
        env=dict(os.environ, CURRENT_CORE=current_core, FACTORY_SHA=factory_sha,
                 ODM_VERSION=odm_version),
        check=False,
    )
    return result.returncode, overlay.exists(), (module / "camera-preload.log").read_text()


def refresh(module, factory, current_core, reason, odm_version="1"):
    shell = GETPROP + """
. "$MODDIR/camera-install.sh"
dumpsys() { printf 'Hidden system packages:\n    codePath=%s\n' "$FACTORY"; }
readlink() { printf '%s\n' "$2"; }
camera_preload_path_valid() { [ "$1" = "$FACTORY/Camera.apk" ]; }
mount() { cp -R "$2/." "$3/"; }
umount() { rm -f "$1/Camera.apk"; }
sha256sum() { shasum -a 256 "$@"; }
camera_refresh_preload
"""
    return subprocess.run(
        ["sh", "-c", shell],
        env=dict(os.environ, LC_ALL="C", MODDIR=str(module), FACTORY=str(factory),
                 CAMERA_CORE_SHA=current_core, ABI_REASON=reason, ODM_VERSION=odm_version),
        check=False,
    ).returncode


def main():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        module = root / "module"
        factory = root / "factory"
        profile = module / "profiles/pandora-os4060"
        profile.mkdir(parents=True)
        factory.mkdir()
        for name in ("camera-install.sh", "post-fs-data.sh"):
            shutil.copyfile(INSTALLER / name, module / name)
        (module / "root-runtime.sh").write_text("ROOT_BUSYBOX=true\n")
        (profile / "core.sha256").write_text(CORE + "\n")
        stock = factory / "Camera.apk"
        stock.write_bytes(b"new stock camera")
        old_sha = digest(b"old stock camera")
        new_sha = digest(stock.read_bytes())
        factory_path = "/product/priv-app/Camera/Camera.apk"
        marker = module / "camera-preload.conf"
        installed = f"{factory_path}\n{old_sha}\n{CORE}\n{OLD_FIRMWARE}\n"
        marker.write_text(installed)

        code, mounted, log = run_early(module, CORE, old_sha)
        assert code == 0 and mounted and log.startswith("CAMERA_PRELOAD_READY")
        code, mounted, log = run_early(module, OTHER_CORE, old_sha)
        assert code == 1 and not mounted and log == "CAMERA_PRELOAD_CORE_CHANGED\n"
        assert refresh(module, factory, OTHER_CORE, "compatible") == 1
        assert marker.read_text() == installed
        stock.write_bytes(b"old stock camera")
        code, mounted, log = run_early(module, CORE, old_sha, odm_version="2")
        assert code == 1 and not mounted and log == "CAMERA_PRELOAD_FIRMWARE_CHANGED\n"
        assert refresh(module, factory, CORE, "camera-abi", odm_version="2") == 1
        assert marker.read_text() == installed
        assert refresh(module, factory, CORE, "compatible", odm_version="2") == 0
        assert marker.read_text() == f"{factory}/Camera.apk\n{old_sha}\n{CORE}\n{NEW_FIRMWARE}\n"
        assert refresh(module, factory, CORE, "compatible", odm_version="2") == 1

        stock.write_bytes(b"new stock camera")
        marker.write_text(installed)
        code, mounted, log = run_early(module, CORE, new_sha)
        assert code == 1 and not mounted and log == "CAMERA_PRELOAD_FACTORY_CHANGED\n"
        assert refresh(module, factory, CORE, "camera-abi") == 1
        assert marker.read_text() == installed
        assert refresh(module, factory, CORE, "compatible") == 0
        assert marker.read_text() == f"{factory}/Camera.apk\n{new_sha}\n{CORE}\n{OLD_FIRMWARE}\n"
        assert stat.S_IMODE(marker.stat().st_mode) == 0o600
        assert not (module / "overlay").exists()
        assert refresh(module, factory, CORE, "compatible") == 1

        marker.write_text(f"{factory_path}\n{new_sha}\n{CORE}\n{OLD_FIRMWARE}\n")
        assert run_early(module, CORE, new_sha)[0:2] == (0, True)
        code, mounted, log = run_early(module, CORE, "missing")
        assert code == 1 and not mounted and log == "CAMERA_PRELOAD_FACTORY_CHANGED\n"
        assert refresh(module, factory, CORE, "compatible") == 0
        assert marker.read_text() == f"{factory}/Camera.apk\n{new_sha}\n{CORE}\n{OLD_FIRMWARE}\n"
        marker.write_text(f"{factory_path}\n{old_sha}\n")
        assert run_early(module, CORE, old_sha)[0:2] == (0, True)
        assert run_early(module, OTHER_CORE, old_sha)[0:2] == (1, False)
        assert run_early(module, CORE, new_sha)[0:2] == (1, False)
        assert refresh(module, factory, CORE, "compatible") == 1
        assert marker.read_text() == f"{factory_path}\n{old_sha}\n"

    print("PASS: known core preload, changed core refusal, firmware/factory OTA rearm, moved APK, full ABI failure, legacy marker")


if __name__ == "__main__":
    main()
