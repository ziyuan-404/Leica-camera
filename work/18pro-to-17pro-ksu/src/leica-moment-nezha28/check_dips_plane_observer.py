#!/usr/bin/env python3
"""Read-only ELF/layout guards for the existing-entry DIPS plane observer.

This checks the original converter and argument construction, not real device
buffer contents, pixel-format semantics, algorithm quality or metadata values.
"""
import hashlib
import json
from pathlib import Path

from check_snapshot_request_abi import ROOT, elf_loads_and_id


SPECS = {
    "source_plugin": {
        "path": "src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so",
        "sha256": "5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15",
        "build_id": "610bba80296baa57f128bbc721436157",
        "sites": {
            "ImageParams_to_customImageBuffer": (0xbcc0, "5f2403d5280040b9480000b9280440b9480400b9280840b9480800b9283840b9480c00b9283c40b9481000b9287040b9481400b948020034e8031faa49c000910af17dd30df57ed3080500912b000a8b4a000a8b6c4140f94c0d00f92c000d8b8c7540b92c692db86b4d40f94b2100f92a7040b91f010aeb43feff54281840b9485800b9283440b9485c00b9c0035fd6"),
            "InitParams_height_width_stride_construction": (0x9670, "21a045f94f0f0094f73300f9f7830991c8ffffd008210191e0424efca9c358b8e83f01f9c8ffffb0082937910008a00eff3701f9ff3301f9ff3b01f9f57302b9e96f02b9e04200fce84301f9e1830991e00313aa410f0094"),
            "RunParams_planes_fds_construction": (0x9b44, "e082cf3ce1c342bde9034839ea0b41f9ffdb00f9e05f803d2800381e3f010072e082c93ce9030891a1035bfc4915899aea3341b9a082833ca00355fce9d300f9e94f42b9e1c300fde0cf00fdeaab01b9e8af01b9e9b301b9e1c30591e00313aa150e0094"),
        },
    },
    "source_DIPS": {
        "path": "src/nezha28-native/odm/lib64/libmialgo_styletrans.so",
        "sha256": "8e399a1b8e710affee23760e63e6fa3286d571020bfb797c53211ff42fa795bb",
        "build_id": "f785fa644b7e5d83b1d047efa44b742743b34934",
        "sites": {
            "Init_existing_entry_guard": (0x474358, "fd7bbaa9fc6f01a9fa6702a9f85f03a9"),
            "Run_existing_entry_guard": (0x4751d4, "ff4306d1fd7b14a9fcab00f9f85f16a9"),
            "RunParams_planes_fds_consumption": (0x4753c4, "610a40a9659a41a963124229672245296a2e4729800240f9691a40f96c4240b9e80300b9eb1b00b9ea1300b9ec2300b9e90700f94850ff97"),
        },
    },
}


def main():
    checked = {}
    for name, spec in SPECS.items():
        data = (ROOT / spec["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == spec["sha256"], name + " SHA"
        loads, build_id = elf_loads_and_id(data)
        assert build_id == spec["build_id"], name + " Build ID"
        for label, (va, hex_bytes) in spec["sites"].items():
            expected = bytes.fromhex(hex_bytes)
            spans = [(off + va - base, len(expected)) for off, base, size in loads
                     if base <= va and va + len(expected) <= base + size]
            assert len(spans) == 1, label + " mapped span"
            off, length = spans[0]
            assert data[off:off + length] == expected, label + " instruction bytes"
        checked[name] = {"buildId": build_id, "instructionSites": len(spec["sites"])}
    here = Path(__file__).parent
    observer = (here / "observe_dips_planes_trial.js").read_text()
    namespace = (here / "nezha28_m9_namespace_load.js").read_text()
    assert "Interceptor." not in observer
    assert not any(token in observer for token in (".write", "Memory.patchCode", "NativeFunction", "setInterval", "setTimeout"))
    assert "v1Calls>=2" in observer and "runCalls>=2" in observer
    assert "Math.min(n,32)" in observer and "values.length>1024" in observer
    assert "this.planeObserver=globalThis.nezha28DipsPlaneObserver" in namespace
    assert "this.planeObserver.enter(label,args,this.threadId)" in namespace
    assert "this.planeObserver.leave(label,this.planeState,status)" in namespace
    print(json.dumps({"passed": True, "elf": checked, "newHooks": 0,
                      "maximumCalls": 2, "maximumSamplesPerComponent": 1024,
                      "deviceBufferContentsVerified": False}))


if __name__ == "__main__":
    main()
