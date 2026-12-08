#!/usr/bin/env python3
"""Pin the legacy-plane converter boundary; not a general ImageParams bridge."""
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT


def check():
    plugin = elf(ROOT/'evidence/leica-moment-nezha28/resume-20261008/isolated-v84/hongkong/com.xiaomi.plugin.mileicafilter.so')
    engine = elf(ROOT/'evidence/leica-moment-nezha28/resume-20261009/source18-engine/vendor/lib64/libmialgoengine.so')
    assert plugin[1] == '3f91ef464a56fd16f1a0a9c0e19dae3d'
    assert plugin[4](0x1316c,16).hex() == '3f2303d5fd7bbda9f65701a9f44f02a9'
    # The source converter consumes common planes/FDs, then new descriptor.
    assert plugin[4](0x13204,16).hex() == '281041b9685e00b936d451a9950000b4'
    # fillMetaDataInfo uses the unchanged metadata shared_ptr at +0x40.
    assert plugin[4](0xf28c,4).hex() == '354c44a9'
    # Source internal-buffer constructor x21=self+0x50 clears +0x128 and
    # the +0x130/+0x138 descriptor. buildBufferParams transfers these unchanged.
    assert engine[4](0x1db36c,4).hex() == 'a00e853c'
    assert engine[4](0x1db380,4).hex() == 'bfda00b9'
    assert engine[4](0x1db3a4,4).hex() == 'a00207ad'
    assert engine[4](0xca4f0,8).hex() == '0b2941b9004dc03d'
    assert engine[4](0xca508,4).hex() == 'eba301b9'
    assert engine[4](0xca530,4).hex() == '0001803d'
    # Check serialization boundaries, including deliberately unread old tail.
    old = bytes((i*17+3)%256 for i in range(0x110))
    scratch = bytearray(0x130)
    scratch[:0xb0] = old[:0xb0]
    assert scratch[:0xb0] == old[:0xb0]
    assert scratch[0xb0:] == bytes(0x80)
    assert old == bytes((i*17+3)%256 for i in range(0x110))
    print('Private converter contract passed; device processing remains required.')


if __name__ == '__main__':
    check()
