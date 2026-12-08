#!/usr/bin/env python3
"""Read-only static guards for the Pandora -> Nezha offcam request ABI bridge.

This verifies the exact analyzed binaries and instruction sites. It does not
claim device execution success, establish borrowed-pointer lifetime, or modify
any file/device. No third-party Python packages are required.
"""
from pathlib import Path
import hashlib
import json
import struct


ROOT = Path(__file__).resolve().parents[2]
SPECS = {
    "target_engine": {
        "path": "evidence/leica-moment-nezha28/phone-integration/target-libmialgoengine.so",
        "sha256": "a77a670a73370b602012b65f06ee7c8b8b1ee2ba8c33ece6e210bcb7f6235774",
        "build_id": "4005a05d8f264351c50719b41e5ebb60",
        "sites": {
            "request_map_assign": (0x1548C0, "3f2303d5ff8302d1fd7b04a9fc6f05a9"),
            "request_destroy": (0x10AC30, "3f2303d5fd7bbda9f50b00f9f44f02a9"),
            "preprocess_copy": (0x111B20, "3f2303d5fd7bbca9f85f01a9f65702a9"),
            "preprocess_virtual_call_return_1546e8": (0x1546E4, "a0013fd6f32340f9730100b461220091"),
            "request_private_raw_pointer": (0x118DA4, "042040f9e4ab01f9eb5740b9ab060035"),
            "image_assignment": (0x12CFB0, "3f2303d5fd7bbca9f70b00f9f65702a9"),
            "image_shared_pair_40": (0x12CFE0, "375844a9960000b4c122009120008052"),
            "image_shared_pair_50": (0x12D028, "975a45a9960000b4c122009120008052"),
            "image_weak_pair_60": (0x12D070, "975646a9950000b4a142009120008052"),
            "image_raw_70": (0x12D094, "810244ad7f0214eb821ec03d610204ad"),
            "image_raw_a0_dc": (0x12D0A8, "80d2cc3c828645ad832ac03d60d28c3c"),
            "image_string_e0": (0x12D0C0, "c002005469024e3888024e38e9000037"),
            "image_tail_f8_10f": (0x12D118, "8f8640f9e00313aa8282cf3c6f8600f9"),
            "image_stride_110": (0x1549F0, "734204d17f0217eba00e00546c025d38"),
        },
    },
    "source_engine": {
        "path": "src/nezha28-native/odm/lib64/libmialgoengine.so",
        "sha256": "a1b1f61feacc0be2feba97e12a4391eb34e1312b438adaedf4d26f772c91d50c",
        "build_id": "1d16050c5ff4e2720b1a0e4f5573f1fa",
        "sites": {
            "preprocess_copy": (0x722D0, "3f2303d5fd7bbca9f85f01a9f65702a9"),
            "request_destroy": (0x6B2D0, "3f2303d5fd7bbda9f50b00f9f44f02a9"),
            "request_private_shared_load": (0x79B54, "9be343a9980000b40123009120008052"),
            "request_private_shared_store": (0x79B74, "fba301f9f8a701f9750100b4a1220091"),
        },
    },
    "source_format": {
        "path": "src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamformatconvertor.so",
        "sha256": "4088aa45c7dc1577f906964077e8bb1b54a0b0c4511745b31fc600bbd53d9ae0",
        "build_id": "50a4ba45bedc612fcfe1596d99e2dedd",
        "sites": {
            "string_vector_copy": (0x2985C, "3f2303d5ff4302d1fd7b05a9f85f06a9"),
            "request_copy": (0x34878, "3f2303d5fd7bbca9f85f01a9f65702a9"),
            "request_destroy": (0x34A80, "3f2303d5fd7bbda9f50b00f9f44f02a9"),
            "image_copy": (0x48A68, "3f2303d5fd7bbda9f65701a9f44f02a9"),
            "image_assignment": (0x4AE40, "3f2303d5ff0301d1fd7b01a9f51300f9"),
            "image_shared_pair_40": (0x48A98, "282040f9a80e04f8282440f9a80600f9"),
            "image_shared_pair_50": (0x48AB8, "882a40f9f60313aac80e05f8882e40f9"),
            "image_weak_pair_60": (0x48ADC, "883240f9683200f9883640f9683600f9"),
            "image_raw_70": (0x48AFC, "810244ade80314aa821ec03d610204ad"),
            "image_raw_a0_dc": (0x48B10, "838645ad80d2cc3c822ac03d60d28c3c"),
            "image_string_e0": (0x48B28, "090d4e38c9000037090940f90001c03d"),
            "image_tail_f8_10f": (0x48B50, "888640f98082cf3ce00313aa688600f9"),
            "image_destroy": (0x36FD8, "3f2303d5fd7bbea9f44f01a9fd030091"),
            "image_destroy_weak68": (0x37004, "603640f9400000b4b9950094742e40f9"),
            "image_destroy_shared58": (0x37010, "742e40f9b40000b48122009100008092"),
            "image_destroy_shared48": (0x37028, "732640f9b30000b46122009100008092"),
            "image_stride_110": (0x36EA8, "88420491680600f904000014e00313aa"),
            "image_index_stride_110": (0x331DC, "08228052c91640f91f2003d58826289b"),
            "request_retained_copy": (0x33D8C, "f5830591a0e20191e1031caab8020094"),
            "request_stored_in_map": (0x33F9C, "19a3009400a00091e1830591e9020094"),
        },
    },
}


def elf_loads_and_id(data):
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    assert header[0][:6] == b"\x7fELF\x02\x01", "Expected ELF64 little endian"
    assert header[2] == 183 and header[9] == 56, "Expected AArch64 ELF64"
    loads, build_ids = [], []
    for i in range(header[10]):
        typ, _, off, va, _, size, _, _ = struct.unpack_from(
            "<IIQQQQQQ", data, header[5] + i * header[9])
        if typ == 1:
            loads.append((off, va, size))
        elif typ == 4:
            cursor, end = off, off + size
            while cursor + 12 <= end:
                name_size, desc_size, kind = struct.unpack_from("<III", data, cursor)
                cursor += 12
                name = data[cursor:cursor + name_size]
                cursor = (cursor + name_size + 3) & ~3
                desc = data[cursor:cursor + desc_size]
                cursor = (cursor + desc_size + 3) & ~3
                assert cursor <= end, "Invalid ELF note"
                if kind == 3 and name == b"GNU\x00":
                    build_ids.append(desc.hex())
    assert len(build_ids) == 1, "Missing or ambiguous Build ID"
    return loads, build_ids[0]


def check():
    result = {}
    for name, spec in SPECS.items():
        data = (ROOT / spec["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == spec["sha256"], name + " SHA mismatch"
        loads, build_id = elf_loads_and_id(data)
        assert build_id == spec["build_id"], name + " Build ID mismatch"
        for label, (va, expected) in spec["sites"].items():
            matching = [(off, base) for off, base, size in loads if base <= va and va + 16 <= base + size]
            assert len(matching) == 1, (name, label, "VA mapping")
            off, base = matching[0]
            assert data[off + va - base:off + va - base + 16].hex() == expected, (name, label, "instruction mismatch")
        result[name] = {"build_id": build_id, "sites_passed": len(spec["sites"])}
    return {"passed": True, "binaries": result,
            "image_params_size": "0x110", "target_request_size": "0x78", "source_request_size": "0x80",
            "scope": "static identity/instruction guards only; device execution and private lifetime remain runtime checks"}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
