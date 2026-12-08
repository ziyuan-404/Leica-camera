#!/usr/bin/env python3
"""Static Nezha .28 plugin identity/import checks; never loads a source ELF."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/nezha28-native/odm/lib64"
TARGET = ROOT / "evidence/leica-moment-nezha28/phone-integration"
LLVM = Path(os.environ.get("NEZHA_LLVM_BIN", "/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin"))
HASHES = {
    "offcammfnr": "0769fbaec523b86ea2994fae4837ce495c9a5d3df18d82ef45aca0cd43b2576a",
    "offcamformatconvertor": "4088aa45c7dc1577f906964077e8bb1b54a0b0c4511745b31fc600bbd53d9ae0",
    "offcamjpeg": "470b1048aa51b6d75041f4c4b7dcd24c9f441dfed8e133112beebfff98f4eed2",
    "watermark": "f4f92345c804faa62be3aef8d7d35881ea2a82836cde7d85baf97640334be047",
    "filmnoise": "7363b8f61dab02fc38b190dbc127e97565306a79a5b5ad2b0009e226de33cc6b",
    "legendST": "5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15",
}


def output(tool, *args):
    return subprocess.check_output([str(LLVM / tool), *map(str, args)], text=True)


def symbols(path, undefined=False):
    # Ignore symbol-version spelling when comparing the same Android APIs.
    return {line.split()[-1].split("@")[0] for line in output(
        "llvm-nm", "--dynamic", "--undefined-only" if undefined else "--defined-only", path
    ).splitlines() if line.split()}


def describe(path):
    raw = path.read_bytes()
    assert raw[:6] == b"\x7fELF\x02\x01" and raw[18:20] == b"\xb7\x00", path
    return {"path": str(path.relative_to(ROOT)), "size": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "needed": re.findall(r"\(NEEDED\).*\[([^]]+)\]", output("llvm-readelf", "-d", path))}


def main():
    providers = {}
    for target in sorted(TARGET.glob("target-*.so")):
        source = SOURCE / target.name.removeprefix("target-")
        if source.is_file():
            providers[source.name] = (symbols(source), symbols(target), describe(target))
    assert "libmicamera_hal_core.so" in providers, "Read current target HAL core first"
    fastmessage = TARGET / "target-libfastmessage.so"
    offcamadapter = TARGET / "target-libcom.xiaomi.offcamadapter.so"
    fast_exports, adapter_exports = symbols(fastmessage), symbols(offcamadapter)
    assert "GetOffCamAdapterIntf" in adapter_exports
    records = []
    for name, expected in HASHES.items():
        path = SOURCE / "camera" / ("preloadplugins" if name.startswith("offcam") else "plugins") / f"com.xiaomi.plugin.{name}.so"
        record = describe(path)
        assert record["sha256"] == expected, f"Source identity changed: {path}"
        exports, imports = symbols(path), symbols(path, True)
        assert "miviconnect" in exports and "_ZN7mialgo215ProviderManager3addEPNS_8ProviderE" in imports
        initializers = sorted(s for s in exports if "10initializeEP10CreateInfo16MiaNodeInterface" in s)
        assert len(initializers) == 1, (name, initializers)
        record["initialize"] = initializers[0]
        record["target_comparisons"] = {}
        for dependency in record["needed"]:
            if dependency in providers:
                source_exports, target_exports, identity = providers[dependency]
                used = imports & source_exports
                record["target_comparisons"][dependency] = {
                    "target_sha256": identity["sha256"], "source_provider_imports": sorted(used),
                    "missing_in_target": sorted(used - target_exports)}
        record["needed_without_source_and_current_target_pair"] = [
            dep for dep in record["needed"] if dep not in providers]
        record["dynamic_offcamadapter_name"] = b"libcom.xiaomi.offcamadapter.so\0" in path.read_bytes()
        if name.startswith("offcam"):
            required_fast = sorted(s for s in imports if s.startswith("_ZN11fastmessage7request"))
            assert len(required_fast) == 1 and set(required_fast) <= fast_exports
            assert record["dynamic_offcamadapter_name"]
            record["current_fastmessage_imports"] = required_fast
        records.append(record)
    result = {"scope": "Static symbol coverage only; object/callback layouts and actual execution still require device checks",
              "current_fastmessage": describe(fastmessage), "current_dynamic_offcamadapter": describe(offcamadapter),
              "plugins": records}
    destination = TARGET.parent / "snapshot-plugin-compat.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    missing = [(Path(r["path"]).name, dep, c["missing_in_target"]) for r in records
               for dep, c in r["target_comparisons"].items() if c["missing_in_target"]]
    print(json.dumps({"plugins": len(records), "current_target_pairs": len(providers),
                      "missing_symbols": missing, "result": str(destination)}, indent=2))
    assert not missing, "Unresolved source-owned imports in current target libraries"


if __name__ == "__main__":
    main()
