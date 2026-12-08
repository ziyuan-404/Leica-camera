#!/usr/bin/env python3
"""Read-only static audit of original DIPS dump level, root and input stage."""
import hashlib
import json

from check_snapshot_request_abi import ROOT, elf_loads_and_id


def main():
    data = (ROOT / "src/nezha28-native/odm/lib64/libmialgo_styletrans.so").read_bytes()
    assert hashlib.sha256(data).hexdigest() == "8e399a1b8e710affee23760e63e6fa3286d571020bfb797c53211ff42fa795bb"
    loads, build_id = elf_loads_and_id(data)
    assert build_id == "f785fa644b7e5d83b1d047efa44b742743b34934"

    def at(va, length):
        spans = [off + va - base for off, base, size in loads if base <= va and va + length <= base + size]
        assert len(spans) == 1
        return data[spans[0]:spans[0] + length]

    sites = {
        "property_get_atoi_accept_1_to_3": (0x474694, "80e6fff000241891e14302910c511f94e04302910e511f94080400511f090071c80c0054"),
        "Init_passes_dump_level_in_w7": (0x474b50, "e1e30191e4830191e5230191e6830291e00317aae203162ae303182ae703152ac61aff97"),
        "pipeline_stores_dump_level_310": (0x43b7a8, "60220a91e10314aa761203b9775603b9"),
        "global_dump_root_constructor": (0x41c26c, "c8048052a14700b021600891e0420090a9ad8c52a241009042002091492eac72008041f92800003908e9ffd008313091291000b93f5000390001c03d2010803c3db12014"),
        "styletrans_subdir_and_capture_subdir_mkdir_0700": (0x44a92c, "604100d061e7ff9021a43091e8c30c9194e3109197e71091007c41f9f3c30c9119e7ff97e8c34c396a0240b2e9a341f9013880521f0100724001899acaf81f94e8c34c3968000036e0a341f9b6f71f9488e3503901388052892742f91f010072e002899ac0f81f94f503002a"),
        "actual_yuv_to_rgb_tensor_input_png_dump": (0x44b4bc, "951343b941e6ffb021442391e8a30391e00314aa38e4ff97e0c30991e1430b91c5f51f94e1a30391e2c30991e003152ae3031f2ae4031f2aadbfff97"),
        "image_writer_returns_without_write_when_level_below_1": (0x43b3c0, "56d03bd5c81640f91f040071a8831ff8ab110054"),
    }
    for label, (va, expected) in sites.items():
        assert at(va, len(expected) // 2).hex() == expected, label
    strings = {0x147609: "persist.vendor.camera.styletrans.dump.level", 0x13ec0c: "/data/vendor/camera",
               0x136c29: "/styletrans/", 0x17ca6c: "x_ori", 0x167943: "d_lux", 0x1636e2: "_cct", 0x154413: "/",
               0x1148d1: "input_yuv2rgb.png", 0x13c12b: "yuv2rgb_input_y.dat", 0x139672: "resize1_input.dat"}
    for va, value in strings.items():
        assert at(va, len(value) + 1) == value.encode() + b"\0"
    print(json.dumps({"passed": True, "buildId": build_id, "instructionSites": len(sites), "strings": len(strings),
                      "property": strings[0x147609], "acceptedLevels": [1, 2, 3],
                      "root": "/data/vendor/camera/styletrans/", "inputStage": "input_yuv2rgb.png",
                      "changesPhoneOrProperty": False, "actualDumpCreated": False}))


if __name__ == "__main__":
    main()
