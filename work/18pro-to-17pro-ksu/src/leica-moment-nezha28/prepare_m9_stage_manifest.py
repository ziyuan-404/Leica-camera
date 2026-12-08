#!/usr/bin/env python3
"""Review-only Nezha .28 M9 assets; hashes/ELF imports, no device or ELF execution."""
import hashlib
import json
from pathlib import Path
import re
import zlib

from check_snapshot_plugins import ROOT, SOURCE, TARGET, output, symbols

EVIDENCE = TARGET.parent
ORIGIN = ROOT / "src/nezha28-native"
PRIVATE = "/data/vendor/camera/leica-moment-nezha28/m9-runtime"
SHARED = [
    "libc.so", "libm.so", "libdl.so", "liblog.so", "libz.so", "libcutils.so",
    "libutils.so", "libcamera_metadata.so", "libcom.xiaomi.pluginutils.so",
    "libcom.xiaomi.metadatautils.so", "libcom.xiaomi.debug.so", "com.xiaomi.camdfx.so",
    "libcamlog.so", "libcom.xiaomi.cam.miexifmgr.so", "libcameraopt_stub.so",
    "libc++.so", "libOpenCL.so", "libcdsprpc.so", "libmicamera_adapter.so",
]
PRIVATE_LIBS = [
    "camera/plugins/com.xiaomi.plugin.legendST.so", "libmialgo_styletrans.so",
    "libLMSceneSeg.so", "libmialgo_utils.so", "libc++_shared.so", "libmetatagwrapper.so",
    "libmetadataHelper.so",
    "libQnnHtp.so", "libQnnSystem.so", "libQnnHtpV81Stub.so",
]
OPTIONAL_HOST = {
    "libmage.so": "Retained in the independently passing set; dynamic load not individually proved",
    "libQnnHtpPrepare.so": "Passing fixed-context run logged PrepareLib is not loaded; not a required fixed-model dependency",
}
OPTIONAL_DSP = ["libQnnSystem.so", "libQnnNetRunDirectV81Skel.so", "libQnnHtpV81.so",
                "libQnnHexagonSkel_dspApp.so", "libQnnSaver.so"]
EXTRA_PINS = {"odm/lib64/libmetatagwrapper.so":
              "3786907c69ee6a927532f08db287b3fa0e7c5faa0a2af4ba7f5f4e35603fdecd"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def elf(path, host=True):
    raw = path.read_bytes()
    assert raw[:4] == b"\x7fELF", path
    if host:
        assert raw[:6] == b"\x7fELF\x02\x01" and raw[18:20] == b"\xb7\x00", path
    dynamic = output("llvm-readelf", "-d", path)
    # DSP SHT_NOTE alignment is 4096; record its pinned SHA instead of treating it as a host note.
    note = output("llvm-readelf", "-n", path) if host else ""
    return {"elf_machine": int.from_bytes(raw[18:20], "little"),
            "build_id": re.findall(r"Build ID: (\w+)", note),
            "needed": re.findall(r"\(NEEDED\).*\[([^]]+)\]", dynamic)}


def vtable(path, symbol):
    listing = output("llvm-nm", "--dynamic", "--defined-only", path)
    start = int(next(line.split()[0] for line in listing.splitlines()
                     if line.split()[-1] == symbol), 16) + 16
    rows = [line.split() for line in output("llvm-readelf", "-rW", path).splitlines()
            if re.match(r"[0-9a-f]{16} ", line)]
    return {int(row[0], 16) - start: row[4] for row in rows
            if len(row) > 4 and row[2] == "R_AARCH64_ABS64" and 0 <= int(row[0], 16) - start < 0x500}


def helper_abi():
    source = vtable(SOURCE / "libmetadataHelper.so", "_ZTVN10metahelper18QcomMetadataHelperE")
    target = vtable(TARGET / "target-libmetadataHelper.so", "_ZTVN10metahelper18QcomMetadataHelperE")
    records = []
    for callsite, slot, method in [(0x9744, 0x28, "GetAndroidJpegOrientation"),
        (0x97fc, 0x2c0, "GetRealCCT"), (0x98c0, 0x2c8, "GetImgName"),
        (0x9ad0, 0x378, "GetAECFrameControl")]:
        assert method in source[slot], (method, source[slot])
        matches = [hex(k) for k, value in target.items() if value == source[slot]]
        records.append({"source_legendst_ldr_va": hex(callsite), "source_slot": hex(slot),
                        "exact_source_method": source[slot], "current_target_at_source_slot": target.get(slot),
                        "current_target_equivalent_slots": matches})
    assert [r["current_target_equivalent_slots"] for r in records] == [["0x28"], [], ["0x2a0"], ["0x350"]]
    adapter_source, adapter_target = SOURCE / "libmicamera_adapter.so", TARGET / "target-adapter.so"
    checks = []
    for name, source_path, target_path, table, slots in [
        ("helper-manager", SOURCE / "libmetadataHelper.so", TARGET / "target-libmetadataHelper.so",
         "_ZTVN10metahelper21MetaHelperManagerImplE", [0x10, 0x18]),
        ("adapter-manager", adapter_source, adapter_target, "_ZTVN7adapter18AdapterManagerImplE", [0x10, 0x18]),
        ("adapter-customization", adapter_source, adapter_target, "_ZTVN7adapter21QcomCustomizationImplE", [0x48])]:
        a, b = vtable(source_path, table), vtable(target_path, table)
        for slot in slots:
            assert a[slot] == b[slot], (name, slot, a[slot], b[slot])
            checks.append({"interface": name, "slot": hex(slot), "exact_matching_method": a[slot]})
    return {"current_target_helper_compatible_with_unmodified_legendst": False,
            "source_helper_required": "GetRealCCT has no equivalent target virtual/exported method",
            "legendst_calls": records, "matching_manager_adapter_slots": checks}


def main():
    pins = json.loads((EVIDENCE / "source-files.json").read_text())
    records = []

    def target_helper(name):
        return TARGET / ("target-adapter.so" if name == "libmicamera_adapter.so" else "target-" + name)

    def add(relative, group, destination, reason, required=True, visible=None):
        path = ORIGIN / relative
        raw = path.read_bytes()
        identity = pins.get(relative)
        expected = identity["sha256"] if identity else EXTRA_PINS[relative]
        assert digest(path) == expected, f"Source identity changed: {relative}"
        if identity:
            assert len(raw) == identity["bytes"], relative
        record = {"source": str(path.relative_to(ROOT)), "bytes": len(raw),
                  "sha256": expected, "group": group, "stage_destination": destination,
                  "required_for_review_baseline": required, "reason": reason}
        if visible:
            record["original_required_visible_path"] = visible
        if raw[:4] == b"\x7fELF":
            record.update(elf(path, group != "private_dsp"))
        records.append(record)

    for name in PRIVATE_LIBS:
        add("odm/lib64/" + name, "private_host", PRIVATE + "/lib/" + Path(name).name,
            "Original private helper is required by incompatible target slots / missing GetRealCCT"
            if name == "libmetadataHelper.so" else
            "Original plugin / transitive DT_NEEDED / HTP dynamic backend family")
    for name, reason in OPTIONAL_HOST.items():
        add("odm/lib64/" + name, "private_host", PRIVATE + "/lib/" + name, reason, False)
    add("odm/lib/rfsa/adsp/libQnnHtpV81Skel.so", "private_dsp",
        PRIVATE + "/dsp/libQnnHtpV81Skel.so", "Actual source path opened in passing private-device log")
    for name in OPTIONAL_DSP:
        add("odm/lib/rfsa/adsp/" + name, "private_dsp", PRIVATE + "/dsp/" + name,
            "Retained in passing private set; individual necessity not proved", False)

    config = json.loads((ORIGIN / "odm/etc/camera/styletrans_params.json").read_text())["styletrans"]
    assert config["model_version"] == "1.0.1.5"
    assert config["styletrans_size"] == [864, 1120, 3] and config["colorfix_size"] == [544, 544, 3]
    models = [model["dlc_name"] for model in config["snpe"]["dlcs"]]
    assert set(models) == {"styletrans_low.minn", "styletrans_high.minn", "styletrans_colorfix.minn"}
    assets = ["styletrans_params.json", "human_segmentation_768/lm_human_segmentation_768_pipeline",
              "human_segmentation_768/lm_human_segmentation_768_model"]
    for name in models:
        raw = ORIGIN / "odm/etc/camera/styletrans" / name
        compressed = raw.parent / "compressed" / name
        assert zlib.decompress(compressed.read_bytes()) == raw.read_bytes(), name
        assets += ["styletrans/" + name, "styletrans/compressed/" + name]
    for name in assets:
        add("odm/etc/camera/" + name, "original_models", PRIVATE + "/etc/camera/" + name,
            "Original fixed algorithm path; human mask init/run proved in independent M9 log",
            visible="/odm/etc/camera/" + name)
    for name in ["xiaomi/legendsnapshot.json", "leica_filter_param_m9_preview.bin",
                 "leica_filter_param_m9_snapshot.bin"]:
        add("odm/etc/camera/" + name, "graph_or_preview", PRIVATE + "/etc/camera/" + name,
            "Separate original graph/preview configuration; keep existing target files outside this overlay",
            visible="/odm/etc/camera/" + name)

    private_names = {Path(name).name for name in PRIVATE_LIBS} | set(OPTIONAL_HOST)
    assert private_names.isdisjoint(SHARED), "Private runtime must not bind default QNN or NDK C++"
    assert len({r["stage_destination"] for r in records}) == len(records)
    assert all(r["stage_destination"].startswith(PRIVATE + "/") for r in records)
    assert not any("libmicamera_hal_core.so" in r["stage_destination"] for r in records)
    current_pairs = {}
    for dependency in SHARED:
        source, target = SOURCE / dependency, TARGET / ("target-" + dependency)
        if source.is_file() and target.is_file():
            current_pairs[dependency] = (symbols(source), symbols(target), digest(target))
    comparisons, missing = [], []
    for record in records:
        if record["group"] != "private_host":
            continue
        path = ROOT / record["source"]
        imports = symbols(path, True)
        for dependency in record["needed"]:
            assert dependency in private_names or dependency in SHARED, (path, dependency)
            if dependency in current_pairs:
                source_exports, target_exports, target_sha = current_pairs[dependency]
                used = sorted(imports & source_exports)
                absent = sorted(set(used) - target_exports)
                comparisons.append({"consumer": path.name, "target_dependency": dependency,
                                    "target_sha256": target_sha, "source_owned_imports": used,
                                    "missing_in_current_target": absent})
                missing += [(path.name, dependency, name) for name in absent]
    assert not missing, missing
    for name in ["libmetadataHelper.so", "libmicamera_adapter.so"]:
        target = target_helper(name)
        assert target.is_file(), "Read the current dynamic helper before a provider trial: " + name
        assert "GetInstance" in symbols(target), name
    plugin = SOURCE / "camera/plugins/com.xiaomi.plugin.legendST.so"
    assert {"miviconnect"} <= symbols(plugin)
    assert {"MialgoAi_DIPS_GetVersion", "MialgoAi_DIPS_Init", "MialgoAi_DIPS_Run",
            "MialgoAi_DIPS_SetLogLevel", "MialgoAi_DIPS_Unit"} <= symbols(SOURCE / "libmialgo_styletrans.so")
    assert b"/odm/lib64/libmetadataHelper.so\0" in plugin.read_bytes()
    assert b"/odm/lib64/libmicamera_adapter.so\0" in (SOURCE / "libmetatagwrapper.so").read_bytes()
    manifest = {
        "scope": "Review-only source assets and symbol coverage; no device changes or source ELF execution",
        "strict_minimum_proven": False, "provider_namespace_run_verified": False,
        "private_root": PRIVATE, "files": records,
        "namespace_profile": "Private QNN baseline; the shared-original-QNN alternative below is explicit opt-in",
        "default_namespace_link_whitelist": SHARED,
        "must_not_link_from_default": sorted(private_names),
        "alternative_shared_original_qnn": {
            "rpc": "load('shared')", "namespace_search_path": "",
            "required_source_target_full_sha_equality": [
                {"file": name, "target_path": "/odm/lib64/"+name,
                 "expected_sha256": digest(SOURCE/name), "build_id": elf(SOURCE/name)["build_id"]}
                for name in ["libQnnHtp.so", "libQnnSystem.so", "libQnnHtpV81Stub.so"]],
            "runtime_verification": "Resolve each actual namespace handle's known function to the exact default module path/build ID; reject private QNN shadows",
            "private_algorithm_helper_and_ndk_cpp_remain_isolated": True,
            "this_static_script_does_not_verify_phone_hashes_or_default_device_state": True,
        },
        "current_target_import_comparisons": comparisons,
        "shared_dependencies_without_current_source_target_pair": sorted(set(SHARED) - set(current_pairs)),
        "dynamic_target_helpers": [{"path": "/odm/lib64/" + name,
            "sha256": digest(target_helper(name)), "entry": "GetInstance",
            "used_by_private_runtime": name == "libmicamera_adapter.so"}
            for name in ["libmetadataHelper.so", "libmicamera_adapter.so"]],
        "helper_abi": helper_abi(),
        "pending_runtime_checks": [
            "Actual isolated namespace host paths/build IDs while default QNN identities stay unchanged",
            "Absolute helper/adapter path visibility and virtual interface layout",
            "Shared libcdsprpc CDSP PD and source V81 Skel selection without global path replacement",
            "Real source backend/device creation before DIPS; no forced statuses or performance stubs",
            "Original miviconnect registration, initialize/process, graph output and JPEG save",
        ],
    }
    destination = EVIDENCE / "m9-stage-manifest.json"
    destination.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"pass": True, "files": len(records),
        "review_baseline_files": sum(r["required_for_review_baseline"] for r in records),
        "current_target_comparisons": len(comparisons), "missing_symbols": missing,
        "manifest": str(destination)}, indent=2))


if __name__ == "__main__":
    main()
