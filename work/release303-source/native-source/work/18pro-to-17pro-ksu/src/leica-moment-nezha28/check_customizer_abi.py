#!/usr/bin/env python3
"""Read-only identity and ABI guards for the original Nezha customizer call.

Checks saved ELF files only. No ADB, native execution, mounts, or device writes.
The import check establishes symbol-set coverage, not semantic compatibility of
every dependency. LegendST guards cover the audited plugin entry points only.
"""
from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess

from check_snapshot_request_abi import ROOT, elf_loads_and_id


SPECS = {
    "source_custom": (
        "src/nezha28-native/odm/lib64/libmialgoengine_custom.so",
        "515972608e35302dc12bddbe99d9e4b2831b73c957ef1e8c063ad516f27dd500",
        "30642adbe0c90d1e7786bf5ed493b1bc",
        {
            0x1490C: "5f2403d5a8020090089942f91ffc00a9",
            0x149C8: "3f2303d5fd7bbea9f30b00f9fd030091",
            0x510EC: "3f2303d5ffc303d1fd7b09a9fc6f0aa9",
            0x511D4: "c00240f9c1fdfff0214c0991a8c300d1",
            0x513EC: "3601889ada0600915f2300b142880054",
            0x54D60: "3f2303d5fd7bbaa9fc6f01a9fa6702a9",
            0x54D94: "f50301aaa1fdfff021101e91081540f9",
            0x54DCC: "a88359f808014039a80316b802000014",
            0x526B4: "28004039290440f90a1d01531f010072",
            0x52724: "3f010aeb69ce8dd2290caef2690ecdf2",
            0x52740: "681740f9a9835ff81f0109eb81300154",
            0x5E204: "a80356b8284c0034a88352f8155940a9",
            0x5E694: "a80356b828300034a88352f8167140a9",
            0x5E888: "9f8600f82a000014f88243f89a0218cb",
            0x5EA64: "e80300b2888600f82b000014f88243f8",
            0x5F908: "e10300aae80300b23f7c00a928c001f8",
            0x5FA80: "e80300b23f7c00a928c001f8330800f9",
            0x5FC5C: "e80300b23f7c00a928c001f8330800f9",
            0x64E4C: "3f2303d5ff4302d1fd7b04a9f92b00f9",
            0x64F64: "e2030091e10315aae40314aae50313aa",
        }),
    "target_custom": (
        "evidence/leica-moment-nezha28/phone-integration/target-libmialgoengine_custom.so",
        "93c0bab6e99996cdee034c858a80309e3f7589d7875dee0468a2fdd5cd64645c",
        "588a1d0e6fb12c85b4965a9c6953bb72",
        {
            0x5FCE8: "5f2403d5280000b0088542f91ffc00a9",
            0x5FDA4: "3f2303d5fd7bbea9f30b00f9fd030091",
            0x5BA0C: "3f2303d5ff0302d1fd7b03a9f92300f9",
            0x4CE18: "3f2303d5fd7bbaa9fc6f01a9fa6702a9",
        }),
    "target_engine": (
        "evidence/leica-moment-nezha28/phone-integration/target-libmialgoengine.so",
        "a77a670a73370b602012b65f06ee7c8b8b1ee2ba8c33ece6e210bcb7f6235774",
        "4005a05d8f264351c50719b41e5ebb60",
        {
            0x170B54: "db8641a9fb071da9810000b421200091",
            0x170B74: "e1430a91e2430791e3e30991e4c30891",
            0x170B8C: "c0023fd6fbef40f97b0100b461230091",
            0x170B90: "fbef40f97b0100b46123009100008092",
        }),
    "legendST": (
        "src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so",
        "5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15",
        "610bba80296baa57f128bbc721436157",
        {
            0x8C10: "283c40b9f30300aaf40301aa087000b9",
            0x8C34: "483040f9420042ad410cc03d083400f9",
            0x8CB4: "894240b9080140b9699200b91f110071",
            0x8DD8: "3f2303d5fd7bbca9fc5f01a9f65702a9",
            0x9288: "3f2303d5fd7bbaa9fc6f01a9fa6702a9",
            0x92B4: "f40301aa481740f9a20302d1f30300aa",
            0xA334: "683640f9080300b4600640f9812e40f9",
            0xA580: "812e40f9e0c30591de0b009468224339",
            0x9664: "210000f0200080523500805221a045f9",
            0x9690: "e83f01f9c8ffffb0082937910008a00e",
            0x96AC: "f57302b9e96f02b9e04200fce84301f9",
            0x96BC: "e1830991e00313aa410f009400e4006f",
            0xAC00: "60420391e10314aa620a0094f403002a",
        }),
}


def symbols_and_needed(data):
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, h[6] + i * h[11])
                for i in range(h[12])]

    def cstr(tab, start):
        return tab[start:tab.index(b"\0", start)].decode("utf8")

    defined, undefined, needed = {}, set(), []
    for sec in sections:
        if sec[1] not in (6, 11):
            continue
        strings = sections[sec[6]]
        tab = data[strings[4]:strings[4] + strings[5]]
        step = sec[9]
        for off in range(sec[4], sec[4] + sec[5], step):
            if sec[1] == 11:
                name, info, _, shndx, value, _ = struct.unpack_from("<IBBHQQ", data, off)
                if not name:
                    continue
                name = cstr(tab, name)
                if shndx:
                    defined[name] = value
                else:
                    undefined.add(name)
            else:
                kind, value = struct.unpack_from("<qQ", data, off)
                if kind == 1:
                    needed.append(cstr(tab, value))
    return defined, undefined, needed


def check():
    binaries, parsed = {}, {}
    for name, (path, sha, expected_id, sites) in SPECS.items():
        data = (ROOT / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == sha, name + " SHA mismatch"
        loads, build_id = elf_loads_and_id(data)
        assert build_id == expected_id, name + " Build ID mismatch"
        for va, expected in sites.items():
            matches = [(off, base) for off, base, size in loads
                       if base <= va and va + 16 <= base + size]
            assert len(matches) == 1, (name, hex(va), "VA mapping")
            off, base = matches[0]
            assert data[off + va - base:off + va - base + 16].hex() == expected, (name, hex(va))
        binaries[name] = {"build_id": build_id, "sites_passed": len(sites)}
        parsed[name] = symbols_and_needed(data)

    _, source_imports, source_needed = parsed["source_custom"]
    _, target_imports, target_needed = parsed["target_custom"]
    _, engine_imports, _ = parsed["target_engine"]
    extra_imports = source_imports - target_imports
    assert extra_imports == {"_ZN14MetaTagWrapper11getInstanceEv",
                             "_ZNK14MetaTagWrapperclERK14META_TAG_INDEX"}
    assert extra_imports <= engine_imports, "New custom imports absent from target engine"
    assert set(source_needed) - set(target_needed) == {"libmetatagwrapper.so"}
    assert set(target_needed) <= set(source_needed)

    tool = Path("/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin/llvm-readelf")
    assert tool.is_file(), "LLVM readelf is required to decode Android packed relocations"
    slots = ["disablePortSelect", "lookForDisableNodesForPreAnchorProc", "nodeBypassRuleSelect",
             "customizedForBokeh", "customizeFinal", "decideFeaturePipeline", "disableNodeByCustomization"]
    vtables = {}
    for name, vt in [("source_custom", 0x68170), ("target_custom", 0x64008)]:
        relocs = {}
        output = subprocess.check_output([str(tool), "-r", str(ROOT / SPECS[name][0])], text=True)
        for line in output.splitlines():
            cols = line.split()
            if len(cols) >= 5 and re.fullmatch("[0-9a-fA-F]{16}", cols[0]):
                relocs[int(cols[0], 16)] = cols[4]
        vtables[name] = [relocs[vt + 0x20 + 8 * i] for i in range(len(slots))]
        for method, symbol in zip(slots, vtables[name]):
            assert method in symbol, (name, method, symbol)
        if name == "source_custom":
            for slot, method in [(0x68818, "customizeForUltraHdr"),
                                 (0x68810, "customizeForSuperHD"),
                                 (0x68808, "customizeForLegend")]:
                assert method in relocs[slot], (hex(slot), relocs[slot])
    assert vtables["source_custom"] == vtables["target_custom"], "Vtable signature/order mismatch"
    source_defined = parsed["source_custom"][0]
    target_defined = parsed["target_custom"][0]
    source_final = next(s for s in source_defined if "14customizeFinal" in s)
    assert target_defined[source_final] == 0x5BA0C
    assert source_defined[source_final] == 0x64E4C
    return {"passed": True, "binaries": binaries, "pruner_object_size": "0x8",
            "manager_object_size": "0x18", "same_virtual_slots": slots,
            "extra_imports_already_required_by_target_engine": sorted(extra_imports),
            "source_needed": source_needed,
            "source_final": {"va": "0x64e4c", "return": "void", "pointer_arguments": 6,
                             "internal_call_order": ["UltraHdr", "SuperHD", "Legend"],
                             "runtime_got_guards_required": {"0x68818": "source+0x54d60",
                                                             "0x68810": "source+0x52678",
                                                             "0x68808": "source+0x510ec"}},
            "scope": "static identities/signatures/call-site guards; no device execution claim"}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
