#!/usr/bin/env python3
"""Verify AEC OEM producer/consumer provenance from the original binaries."""
import json
import struct
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT

BASE = ROOT / 'evidence/leica-moment-nezha28/phone-integration'


def main():
    source = elf(ROOT / 'src/nezha28-native/odm/lib64/hw/camera.qcom.core.so')
    target = elf(BASE / 'target-camera.qcom.core.so')
    wrapper = elf(BASE / 'official-strategy-source/odm/lib64/camera/components/com.xiaomi.stats.aec.so')
    assert source[1] == '2fa22ff8bd4beec8d2367abb5f3070aa'
    assert target[1] == 'e5af556a7bfd9e1adea21efef7ac64df'
    assert wrapper[1] == '67800205035694d8d125f9fd7e787a7b'
    # Property tag 0x08010000 = input metadata mask + control antibanding.
    assert source[4](0x1463c5c, 4).hex() == '2e00a152'
    assert source[4](0x1463c74, 4).hex() == '4ea902b9'
    # Both GetHALAECParam read this same property row and write HAL block +0x5c.
    assert source[4](0x146dc98, 16).hex() == 'aa5d41f96a0000b4400140b9605e00b9'
    assert target[4](0x14389f8, 16).hex() == 'aa5d41f96a0000b4400140b9805e00b9'
    assert source[4](0x146d5a8, 4).hex() == '1b8e9052'  # block 0x8470
    assert target[4](0x14382f8, 4).hex() == '1b859052'  # block 0x8428
    # Original OEM slot29 points to source self+0x84cc, not a guessed constant.
    assert source[4](0x15c1e54, 4).hex() == '87999052'
    table = source[4](0x28d9e7, 29)
    assert 0x15c1f1c + 4*table[28] == 0x15c1f1c
    assert source[4](0x15c1f20, 8).hex() == 'ed2740f96d0200f9'
    # Source OEM7 points to self+0x5c560. Its original producer queries the
    # 168-byte PreExposureTimeParam pool, global camera -1, then copies it intact.
    assert 0x15c1f1c + 4*table[6] == 0x15c20d8
    assert source[4](0x15c1eec,4).hex() == '31821591'
    assert source[4](0x15c4128,8).hex() == '0200801265030294'
    assert source[4](0x15c419c,12).hex() == '111580521120a072df02116b'
    assert source[4](0x15c57f0,16).hex() == '818340ad8203c03debff40f9618100ad'
    assert source[4](0x15c5814,24).hex() == '895340f9810344ad821fc03d695100f9610104ad621d803d'
    assert wrapper[4](0x154d0,40).hex() == '6e030b8b96030b8b0b0100d060ffffb000282c91c80140b9772947f9c80200b9c94140b9c95200b9'
    # OEM30 is the real input lofic/ei vendor tag, not an ASD float at a
    # guessed target offset. Registration is separate from request presence.
    assert source[4](0x94dc9, len(b'com.xiaomi.camera.eiParams\0')) == b'com.xiaomi.camera.eiParams\0'
    assert source[4](0x1d1c77, len(b'loficEnable\0')) == b'loficEnable\0'
    assert source[4](0x15c0b6c,4).hex() == '45010532'  # input mask
    assert 0x15c4430 + 4*struct.unpack('<H',source[4](0x28da04+40*2,2))[0] == 0x15c4fa8
    assert source[4](0x15c4fb0,16).hex() == 'c30240b9e7fb40f9940140b9e30c00b9'
    assert source[4](0x15c8534,8).hex() == '500d40b9905f0fb9'
    assert wrapper[4](0x1514c,16).hex() == '660040b9df000071e3079f1a63220039'
    # Source IO object allocation is calloc(1, 0x77fb8), preserving the original
    # absent-input state; the source App only writes EI for video modes.
    assert source[4](0x1520434,36).hex() == '00f78f52e1031f2ae000a072e2031f2ae3031faae4031f2a117c0494fa0300aa2b770294'
    assert source[3][0x16d4a40]['symbol'] == '_ZnwmiiPKcj'
    allocator = elf(ROOT/'evidence/leica-moment-nezha28/resume-20261009/aec-allocator-source/odm/lib64/libcamxcommonutils.so')
    assert allocator[1] == 'cfa6542c6d94ec37a9b6958b431828b7'
    assert allocator[4](0x50550,16).hex() == '5f2403d5e10300aa2000805277620014'
    assert allocator[4](0x68f38,16).hex() == '300000b0116641f910220b9120021fd6'
    assert allocator[3][0x6d2c8]['symbol'] == 'calloc'
    print(json.dumps({'sourceOem':29, 'sourceField':hex(0x8470+0x5c),
        'targetField':hex(0x8428+0x5c), 'requestTag':'0x08010000',
        'outputsRouted':False, 'preExposurePoolBytes':168,'preExposureCamera':-1,'loficInput':'com.xiaomi.camera.eiParams/loficEnable', 'loficAbsentRule':'calloc-zero then retain-last', 'remainingUnmappedOem':[24]}, indent=2))


if __name__ == '__main__':
    main()
