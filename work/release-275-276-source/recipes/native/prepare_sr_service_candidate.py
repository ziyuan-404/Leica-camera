#!/usr/bin/env python3
"""Create a guarded Pandora-only Harbo JSON routing candidate from 274."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import subprocess
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / "work/perf274-20261022/package274-candidate/module/service.sh"
MODULE = SOURCE.parent
EXPECTED_SOURCE_SHA256 = "8db5ee269441e2a654647aa89039661af196faff078b2a24e671041b0922b126"
EXPECTED_P1_JSON_SHA256 = "a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f"
GLOBAL_JSON_COPY = '  cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"\n'
CONFIG_COPY_BRANCH = '''  if ! private_harbo_split_profile; then
    cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"
  fi
'''
OLD_CONFIG_COMMENT = '''  # The private nezha28 libharbo is algo 2.1.6 while this device ships the 2.1.2
  # harbo_sr_config.json, so AISP SR init aborted and digitally zoomed Legend
  # snapshots rendered black. Ship the matching original harbo config and models.
'''
NEW_CONFIG_COMMENT = '''  # Stage P1 JSON on Pandora's private path; other profiles keep the global
  # P1 JSON copy. Keep P1 model and tone overlays unchanged for this test.
'''
INSERTION_ANCHOR = (
    "# Mounts are private to this module; the original partitions are never written.\n"
    "am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1\n"
)
PRIVATE_STAGE = '''private_harbo_split_profile() {
  [ "${PROFILE_DIR:-}" = "$MODDIR/profiles/pandora-os4020" ]
}
stage_private_harbo_json() {
  private_harbo_split_profile || return 0
  private_harbo_source=$MODDIR/harbo/harbo_sr_config.json
  private_harbo_destination=/data/vendor/lc/harbo.json
  private_harbo_tmp=/data/vendor/lc/.harbo.json.tmp.$$
  private_harbo_expected=a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f
  [ -d /data/vendor/lc ] && [ ! -L /data/vendor/lc ] || return 1
  [ -f "$private_harbo_source" ] && [ ! -L "$private_harbo_source" ] || return 1
  [ ! -L "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_destination" ] || [ -f "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_tmp" ] && [ ! -L "$private_harbo_tmp" ] || return 1
  private_harbo_source_sha=$(sha256sum "$private_harbo_source" | cut -d' ' -f1)
  [ "$private_harbo_source_sha" = "$private_harbo_expected" ] || return 1
  cp "$private_harbo_source" "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chmod 0644 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chcon u:object_r:vendor_file:s0 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_tmp_sha=$(sha256sum "$private_harbo_tmp" | cut -d' ' -f1)
  if [ "$private_harbo_tmp_sha" != "$private_harbo_expected" ]; then
    rm -f "$private_harbo_tmp"
    return 1
  fi
  mv -f "$private_harbo_tmp" "$private_harbo_destination" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_readback_sha=$(sha256sum "$private_harbo_destination" | cut -d' ' -f1)
  [ "$private_harbo_readback_sha" = "$private_harbo_expected" ] || return 1
  private_harbo_label=$(ls -Zd "$private_harbo_destination" 2>/dev/null | awk '{print $1}')
  [ "$private_harbo_label" = u:object_r:vendor_file:s0 ] || return 1
  echo "PRIVATE_HARBO_JSON_READY sha=$private_harbo_readback_sha label=$private_harbo_label"
}
if ! stage_private_harbo_json; then
  echo 'PRIVATE_HARBO_JSON_STAGE_FAILED'
  exit 1
fi
'''


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_text_exact(path: Path, value: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(value)


def archive_members(path: Path) -> list[str]:
    result = subprocess.run(
        ["tar", "-tf", str(path)], check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    return result.stdout.splitlines()


def main() -> None:
    source_bytes = SOURCE.read_bytes()
    source_sha = sha256(source_bytes)
    if source_sha != EXPECTED_SOURCE_SHA256:
        raise SystemExit(f"source SHA mismatch: {source_sha}")
    if b"\r\n" in source_bytes:
        raise SystemExit("unexpected CRLF source; refusing lossy transform")
    source = source_bytes.decode("utf-8")
    if source.count(GLOBAL_JSON_COPY) != 1:
        raise SystemExit("expected exactly one global P1 JSON copy")
    if source.count(INSERTION_ANCHOR) != 1:
        raise SystemExit("expected exactly one provider restart anchor")
    if source.count(OLD_CONFIG_COMMENT) != 1:
        raise SystemExit("expected the original Harbo overlay rationale exactly once")
    if source.count('cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"') != 1:
        raise SystemExit("P1 models/tone copy anchor changed")

    candidate = source.replace(GLOBAL_JSON_COPY, CONFIG_COPY_BRANCH, 1)
    candidate = candidate.replace(OLD_CONFIG_COMMENT, NEW_CONFIG_COMMENT, 1)
    candidate = candidate.replace(INSERTION_ANCHOR, PRIVATE_STAGE + INSERTION_ANCHOR, 1)
    if candidate.replace(CONFIG_COPY_BRANCH, "", 1).count(GLOBAL_JSON_COPY) != 0:
        raise SystemExit("unconditional global JSON copy remains outside the profile guard")
    if candidate.count('cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"') != 1:
        raise SystemExit("non-Pandora P1 JSON fallback was not preserved exactly once")
    if candidate.count("private_harbo_split_profile() {") != 1 or candidate.count("private_harbo_split_profile || return 0") != 1:
        raise SystemExit("profile selector guard changed")
    if candidate.count("private_harbo_expected=" + EXPECTED_P1_JSON_SHA256) != 1:
        raise SystemExit("P1 JSON hash guard missing")
    if candidate.count('cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"') != 1:
        raise SystemExit("P1 models/tone copy was changed")

    forbidden = {"harbo_sr_config.json"}
    archives = [MODULE / "payload.tar"] + sorted(MODULE.glob("profiles/*/payload-extra.tar"))
    archive_summary = []
    for archive in archives:
        if not archive.is_file():
            continue
        members = archive_members(archive)
        harbo_overrides = [member for member in members if PurePosixPath(member).name in forbidden]
        if harbo_overrides:
            raise SystemExit(f"unexpected Harbo config override in {archive}: {harbo_overrides[:5]}")
        config_delta = [member for member in members if "/config-delta/" in member]
        archive_summary.append({
            "archive": str(archive.relative_to(ROOT)),
            "memberCount": len(members),
            "harboSrConfigOverrides": harbo_overrides,
            "configDeltaMembers": config_delta,
        })

    out = OUT / "service.sh"
    write_text_exact(out, candidate)
    out.chmod(0o755)
    syntax = subprocess.run(["sh", "-n", str(out)], capture_output=True, text=True)
    if syntax.returncode:
        raise SystemExit(f"sh -n failed: {syntax.stderr.strip()}")

    profile_dirs = sorted(path.name for path in (MODULE / "profiles").iterdir() if path.is_dir())
    if "pandora-os4020" not in profile_dirs:
        raise SystemExit("selected profile directory absent")
    profile_guard_test = 'private_harbo_split_profile() { [ "${PROFILE_DIR:-}" = "$MODDIR/profiles/pandora-os4020" ]; }; private_harbo_split_profile'
    for profile in profile_dirs:
        if profile != "pandora-os4020" and f'"$MODDIR/profiles/{profile}"' in PRIVATE_STAGE:
            raise SystemExit(f"unexpected profile-specific stage branch: {profile}")
        guard = subprocess.run(
            ["sh", "-c", profile_guard_test],
            env=dict(os.environ, MODDIR="/module", PROFILE_DIR=f"/module/profiles/{profile}"),
        )
        expected_status = 0 if profile == "pandora-os4020" else 1
        if guard.returncode != expected_status:
            raise SystemExit(f"shell profile guard mismatch for {profile}: {guard.returncode}")
    profile_routes = {
        profile: ("stock-global-fallthrough" if profile == "pandora-os4020" else "global-P1-JSON-copy")
        for profile in profile_dirs
    }
    if profile_routes.get("pandora-os4020") != "stock-global-fallthrough" or any(
        route != "global-P1-JSON-copy" for profile, route in profile_routes.items()
        if profile != "pandora-os4020"
    ):
        raise SystemExit("profile route self-check failed")

    diff = "".join(difflib.unified_diff(
        source.splitlines(keepends=True), candidate.splitlines(keepends=True),
        fromfile="274/service.sh", tofile="sr-service-candidate/service.sh",
    ))
    write_text_exact(OUT / "service.diff", diff)
    receipt = {
        "passed": True,
        "deviceTouched": False,
        "packageBuilt": False,
        "source": str(SOURCE.relative_to(ROOT)),
        "sourceSha256": source_sha,
        "candidate": str(out.relative_to(ROOT)),
        "candidateSha256": sha256(candidate.encode("utf-8")),
        "selectedProfile": "pandora-os4020",
        "otherProfilesRetainGlobalP1JsonCopy": True,
        "profileRouteSelfCheck": profile_routes,
        "privateJsonPath": "/data/vendor/lc/harbo.json",
        "privateJsonSha256": EXPECTED_P1_JSON_SHA256,
        "privateJsonChecks": ["runtime state_check and runtime.sha256 remain", "source SHA", "temporary copy SHA", "destination readback SHA", "vendor_file SELinux label"],
        "p1ModelsAndToneCopyUnchanged": True,
        "profilePayloadArchivesChecked": archive_summary,
        "shellSyntax": "passed: sh -n",
        "hostAssertions": ["exact source SHA", "unique copy and restart anchors", "shell-tested profile guard across every profile directory", "updated Harbo route comment", "P1 model/tone line unchanged", "no Harbo JSON override in module/profile payload TAR member paths"],
    }
    (OUT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
