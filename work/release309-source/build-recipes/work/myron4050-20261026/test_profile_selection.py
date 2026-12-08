#!/usr/bin/env python3
"""Exercise the candidate platform.sh selector against real stock manifests."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work/myron4050-20261026"
DEFAULT_MODULE = TASK / "integration/module"
NEW_STOCK = TASK / "stock/odm"
OLD_STOCK = ROOT / "work/release231-20261018/myron/odm"
CORE_REL = Path("lib64/hw/camera.qcom.core.so")
EXPECTED_POSITIVE = {
    "new-stock-positive": (NEW_STOCK, "myron-os4050"),
    "old-stock-positive": (OLD_STOCK, "myron-os4040"),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_executable(path, content):
    path.write_text(content)
    path.chmod(0o755)


def profile_hashes(module):
    profiles = module / "profiles"
    if not profiles.is_dir():
        raise RuntimeError(f"candidate profiles directory missing: {profiles}")
    found = {}
    for source in sorted(profiles.iterdir()):
        pin = source / "core.sha256"
        if pin.is_file():
            found[source.name] = pin.read_text().strip()
    if "myron-os4040" not in found or "myron-os4050" not in found:
        raise RuntimeError("candidate must contain myron-os4040 and myron-os4050 profiles")
    return found


def make_stubs(stub_dir):
    write_executable(stub_dir / "getprop", """#!/bin/sh
case "$1" in
  ro.product.manufacturer) printf '%s\\n' Xiaomi ;;
  ro.product.brand) printf '%s\\n' Redmi ;;
  ro.product.device) printf '%s\\n' myron ;;
  ro.soc.model) printf '%s\\n' SM8850 ;;
  ro.mi.os.version.name) printf '%s\\n' OS4.0.5.0 ;;
  ro.build.version.incremental) printf '%s\\n' OS4.0.5.0 ;;
  ro.odm.build.version.incremental) printf '%s\\n' OS4.0.5.0 ;;
  *) printf '\\n' ;;
esac
""")
    write_executable(stub_dir / "mount", """#!/bin/sh
if [ "$#" -eq 3 ] && [ "$1" = --bind ] && [ "$2" = /odm ] && [ "$3" = "$MODDIR/.stock-odm-view" ]; then exit 0; fi
printf 'unexpected mount args:' >&2; printf ' <%s>' "$@" >&2; printf '\\n' >&2; exit 91
""")
    write_executable(stub_dir / "umount", """#!/bin/sh
if [ "$#" -eq 1 ] && [ "$1" = "$MODDIR/.stock-odm-view" ]; then exit 0; fi
printf 'unexpected umount args:' >&2; printf ' <%s>' "$@" >&2; printf '\\n' >&2; exit 92
""")
    write_executable(stub_dir / "rmdir", """#!/bin/sh
if [ "$#" -eq 1 ] && [ "$1" = "$MODDIR/.stock-odm-view" ]; then exit 0; fi
printf 'unexpected rmdir args:' >&2; printf ' <%s>' "$@" >&2; printf '\\n' >&2; exit 93
""")
    write_executable(stub_dir / "sha256sum", """#!/bin/sh
if [ -n "${FAKE_CORE_HASH:-}" ] && [ "$#" -eq 1 ] && [ "$1" = "$MODDIR/.stock-odm-view/lib64/hw/camera.qcom.core.so" ]; then
  printf '%s  %s\\n' "$FAKE_CORE_HASH" "$1"
  exit 0
fi
exec env LC_ALL=C shasum -a256 "$@"
""")


def run_case(module, profile_pins, key, stock, duplicate=False, unknown=False):
    with tempfile.TemporaryDirectory(prefix="myron-profile-selection-") as tmp:
        sandbox = Path(tmp) / "module"
        profiles = sandbox / "profiles"
        stubs = Path(tmp) / "bin"
        profiles.mkdir(parents=True)
        stubs.mkdir()
        for name in sorted(profile_pins):
            (profiles / name).symlink_to((module / "profiles" / name).resolve(), target_is_directory=True)
        if duplicate:
            (profiles / "zz-test-duplicate-myron-os4050").symlink_to(
                (module / "profiles/myron-os4050").resolve(), target_is_directory=True)
        (sandbox / ".stock-odm-view").symlink_to(stock.resolve(), target_is_directory=True)
        make_stubs(stubs)
        env = {
            "MODDIR": str(sandbox),
            "PLATFORM_SH": str(module / "platform.sh"),
            "PATH": str(stubs) + os.pathsep + os.environ["PATH"],
            "LC_ALL": "C",
        }
        if unknown:
            env["FAKE_CORE_HASH"] = "0" * 64
        shell = '''
. "$PLATFORM_SH"
if camera_abi_supported; then status=0; else status=$?; fi
printf 'HOST_STATUS=%s\\n' "$status"
printf 'HOST_REASON=%s\\n' "${ABI_REASON:-unset}"
'''
        result = subprocess.run(["/bin/sh", "-c", shell], cwd=sandbox, env=env,
                                text=True, capture_output=True)
        log_path = sandbox / "compatibility.log"
        log = log_path.read_bytes() if log_path.exists() else b""
        log_text = log.decode("utf-8", errors="replace")
        lines = log_text.splitlines()
        selected = [line.split(": ", 1)[1] for line in lines if line.startswith("PROFILE: ")]
        status_lines = [line.split(": ", 1)[1] for line in lines if line.startswith("RESULT: ")]
        fail_lines = [line for line in lines if line.startswith("FAIL:")]
        core_fail = [line for line in lines if line.startswith("FAIL: unverified or ambiguous camera core ")]
        matches = [name for name, digest in profile_pins.items()
                   if digest == ("0" * 64 if unknown else sha256((stock / CORE_REL).read_bytes()))]
        if duplicate:
            matches.append("zz-test-duplicate-myron-os4050")
        host_status = next((line.partition("=")[2] for line in result.stdout.splitlines()
                            if line.startswith("HOST_STATUS=")), "missing")
        host_reason = next((line.partition("=")[2] for line in result.stdout.splitlines()
                            if line.startswith("HOST_REASON=")), "missing")
        return {
            "case": key,
            "stockRoot": str(stock.relative_to(ROOT)),
            "stockCoreSha256": sha256((stock / CORE_REL).read_bytes()),
            "coreHashOverride": "0" * 64 if unknown else None,
            "expectedStatus": "compatible" if key in EXPECTED_POSITIVE else "camera-abi",
            "status": status_lines[-1] if status_lines else host_reason,
            "shellFunctionExitCode": host_status,
            "selectedProfile": selected[-1] if len(selected) == 1 else None,
            "expectedProfile": EXPECTED_POSITIVE[key][1] if key in EXPECTED_POSITIVE else None,
            "coreHashMatches": matches,
            "failureLines": fail_lines,
            "coreFailureLines": core_fail,
            "compatibilityLogSha256": sha256(log),
            "compatibilityLogBytes": len(log),
            "hostStdout": result.stdout.strip(),
            "hostStderr": result.stderr.strip(),
            "shellProcessExitCode": result.returncode,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=DEFAULT_MODULE,
                        help="integration candidate module root")
    args = parser.parse_args()
    module = args.module.resolve()
    platform_sh = module / "platform.sh"
    if not platform_sh.is_file():
        raise SystemExit(f"candidate integration is not ready; missing {platform_sh}")
    if shutil.which("shasum") is None:
        raise SystemExit("host requires shasum for the sha256sum compatibility wrapper")
    profile_pins = profile_hashes(module)
    expected = {
        "new-stock-positive": (NEW_STOCK, "myron-os4050"),
        "old-stock-positive": (OLD_STOCK, "myron-os4040"),
    }
    for stock, name in expected.values():
        require_stock = stock / CORE_REL
        if not require_stock.is_file():
            raise SystemExit(f"required stock core is missing: {require_stock}")
        if profile_pins[name] != sha256(require_stock.read_bytes()):
            raise SystemExit(f"candidate profile core pin does not match its stock case: {name}")

    cases = [
        run_case(module, profile_pins, key, stock)
        for key, (stock, _) in expected.items()
    ]
    cases.append(run_case(module, profile_pins, "unknown-core-negative", NEW_STOCK, unknown=True))
    cases.append(run_case(module, profile_pins, "duplicate-core-negative", NEW_STOCK, duplicate=True))
    for item in cases:
        item["passed"] = (
            item["status"] == item["expectedStatus"] and
            item["shellProcessExitCode"] == 0 and
            item["shellFunctionExitCode"] == ("0" if item["expectedStatus"] == "compatible" else "1") and
            item["selectedProfile"] == item["expectedProfile"] and
            (item["case"] != "duplicate-core-negative" or len(item["coreHashMatches"]) == 2) and
            (item["case"] != "unknown-core-negative" or not item["selectedProfile"])
        )
    passed = all(item["passed"] for item in cases)
    report = {
        "format": 1,
        "status": "PASS" if passed else "FAIL",
        "moduleRoot": str(module.relative_to(ROOT)) if module.is_relative_to(ROOT) else str(module),
        "platformSha256": sha256(platform_sh.read_bytes()),
        "sourceMethod": "candidate platform.sh sourced in /bin/sh; MODDIR isolated in a temporary directory",
        "stockView": "temporary .stock-odm-view symlink to the selected exact stock ODM root",
        "mountStubs": "mount/umount/rmdir accept only the expected temporary view arguments",
        "hashWrapper": "sha256sum delegates to env LC_ALL=C shasum -a256; unknown case fakes only the exact core hash read",
        "runtimeTested": False,
        "phoneAccessed": False,
        "sessionServiceWhitelist": "left for root's exact candidate diff review",
        "cases": cases,
    }
    out = TASK / "selection-validation.json"
    summary_path = TASK / "selection-validation.stdout.json"
    summary = {"status": report["status"], "cases": [
        {"case": item["case"], "passed": item["passed"], "status": item["status"],
         "selectedProfile": item["selectedProfile"],
         "logSha256": item["compatibilityLogSha256"]}
        for item in cases
    ], "receipt": str(out.relative_to(ROOT))}
    report["stdoutSummaryFile"] = str(summary_path.relative_to(ROOT))
    report["stdoutSummary"] = summary
    summary_line = json.dumps(summary, sort_keys=True)
    summary_path.write_text(summary_line + "\n")
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(summary_line)
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
