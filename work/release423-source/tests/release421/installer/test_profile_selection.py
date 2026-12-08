"""Exercise the production selector with isolated stock ODM views."""

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path


SELECTOR = Path(__file__).with_name("platform.sh").resolve()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def add_profile(module, name, core, native, config):
    profile = module / "profiles" / name
    profile.mkdir(parents=True)
    (profile / "core.sha256").write_text(digest(core) + "\n")
    (profile / "stock-native.sha256").write_text(digest(native) + "  lib64/native.so\n")
    (profile / "stock-config.sha256").write_text(digest(config) + "  sensor.cfg\n")


def run_case(module, stock, case):
    shell = """
. "$SELECTOR"
sha256sum() { shasum -a 256 "$@"; }
getprop() { printf '%s\n' spoofed-device; }
mount() { [ "$CASE" != mount-failed ] && cp -R "$STOCK/." "$3/"; }
umount() { rm -rf "$1/"*; }
rmdir() { [ "$CASE" != unmount-dir-failed ] && command rmdir "$1"; }
if camera_abi_supported; then
  printf 'MATCH=%s\n' "$CAMERA_PROFILE"
fi
printf 'REASON=%s\nCORE=%s\n' "$ABI_REASON" "$CAMERA_CORE_SHA"
"""
    result = subprocess.run(
        ["sh", "-c", shell],
        env=dict(os.environ, SELECTOR=str(SELECTOR), MODDIR=str(module), STOCK=str(stock), CASE=case),
        check=True,
        capture_output=True,
        text=True,
    )
    report = (module / "compatibility.log").read_text()
    assert "ro.product.device=spoofed-device" in report
    assert case == "unmount-dir-failed" or not (module / ".stock-odm-view").exists()
    return dict(line.split("=", 1) for line in result.stdout.splitlines()), report


def main():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        module = root / "module"
        stock = root / "stock"
        (stock / "lib64/hw").mkdir(parents=True)
        (stock / "etc/camera").mkdir(parents=True)
        core = stock / "lib64/hw/camera.qcom.core.so"
        native = stock / "lib64/native.so"
        config = stock / "etc/camera/sensor.cfg"
        profiles = {
            "pandora-os4060": (b"pandora core", b"pandora library", b"pandora sensor"),
            "pudding-os4050": (b"pudding core", b"pudding library", b"pudding sensor"),
        }
        for name, files in profiles.items():
            add_profile(module, name, *files)
            for path, data in zip((core, native, config), files):
                path.write_bytes(data)
            selected, report = run_case(module, stock, name)
            assert selected == {"MATCH": name, "REASON": "compatible", "CORE": digest(files[0])}
            assert f"CORE SHA256: {digest(files[0])}" in report

        native.write_bytes(b"mismatched library")
        config.unlink()
        selected, report = run_case(module, stock, "mismatched-stock")
        assert selected == {"REASON": "camera-abi", "CORE": digest(profiles["pudding-os4050"][0])}
        assert "DIFF native lib64/native.so" in report
        assert "DIFF config sensor.cfg" in report and "actual=missing" in report

        core.write_bytes(b"unknown")
        selected, report = run_case(module, stock, "unknown-core")
        assert selected == {"REASON": "camera-abi", "CORE": digest(b"unknown")}
        assert "FAIL: unverified or ambiguous camera core" in report
        core.unlink()
        selected, report = run_case(module, stock, "missing-core")
        assert selected == {"REASON": "camera-abi", "CORE": ""}
        assert "CORE SHA256: missing" in report

        files = profiles["pudding-os4050"]
        for path, data in zip((core, native, config), files):
            path.write_bytes(data)
        selected, _ = run_case(module, stock, "unmount-dir-failed")
        assert selected == {"REASON": "stock-view", "CORE": digest(files[0])}
        (module / ".stock-odm-view").rmdir()
        add_profile(module, "duplicate", *files)
        selected, _ = run_case(module, stock, "duplicate-core")
        assert selected == {"REASON": "camera-abi", "CORE": digest(files[0])}
        selected, _ = run_case(module, stock, "mount-failed")
        assert selected == {"REASON": "stock-view", "CORE": ""}

    print("PASS: two exact profiles, spoofed identity, native/config mismatch, unknown/missing/duplicate core, mount and cleanup failure")


if __name__ == "__main__":
    main()
