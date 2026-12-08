#!/usr/bin/env python3
"""Read-only guards for the 0x88 target / 0x90 source isEnabled ABI boundary."""
import json
import struct

from check_snapshot_request_abi import ROOT, elf_loads_and_id


SPECS = {
    "target_b2y": (
        "evidence/leica-moment-nezha28/phone-integration/target-com.xiaomi.plugin.offcamb2y.so",
        "a6ccbe212027b8231792086ddae128a2",
        {0x2100C: "3f2303d5ff0303d1fd7b09a9f55300f9",
         0x210BC: "8082c73c9f1200f9e80b00f9680240f9",
         0x210F8: "f41b40f9f303002a740100b481220091"},
        (0x64928, 0x2100C)),
    "source_mfnr": (
        "src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcammfnr.so",
        "c2ad6a0b1e2026909ce3e89479173aec",
        {0x21034: "3f2303d5ff4303d1fd7b0aa9f55b00f9",
         0x210C0: "8122c03d9f7e08a98282c33ce003803d",
         0x2112C: "f44740f9f303002a740100b481220091",
         0x21138: "812200910000809208040194e00000b5"},
        (0x64948, 0x21034)),
    "target_engine": (
        "evidence/leica-moment-nezha28/phone-integration/target-libmialgoengine.so",
        "4005a05d8f264351c50719b41e5ebb60",
        {0x1106F0: "fa430491e58713a9810000b421200091",
         0x110734: "870b40f9e1430491e00313aae0003fd6"},
        None),
}


def check():
    result = {}
    for name, (path, expected_id, sites, vtable_slot) in SPECS.items():
        data = (ROOT / path).read_bytes()
        loads, build_id = elf_loads_and_id(data)
        assert build_id == expected_id, name

        def at(va, size):
            matches = [(off, base) for off, base, length in loads
                       if base <= va and va + size <= base + length]
            assert len(matches) == 1, (name, hex(va))
            off, base = matches[0]
            return data[off + va - base:off + va - base + size]

        for va, expected in sites.items():
            assert at(va, 16).hex() == expected, (name, hex(va))
        if vtable_slot:
            slot, expected = vtable_slot
            assert struct.unpack("<Q", at(slot, 8))[0] == expected, name
        result[name] = {"build_id": build_id, "sites": len(sites)}
    target_size, source_size, source_owner = 0x88, 0x90, 0x88
    assert source_owner == target_size and source_owner + 8 == source_size
    # target caller sp = fp-0x290; its x1 is sp+0x110.
    assert -0x290 + 0x110 + source_owner == -0xF8
    return {"passed": True, "binaries": result,
            "target_size": hex(target_size), "source_size": hex(source_size),
            "source_extra_owner": hex(source_owner),
            "target_110740_out_of_bounds_slot": "fp-0xf8",
            "scope": "proves static 8-byte boundary overrun; does not identify the v35 runtime writer"}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
