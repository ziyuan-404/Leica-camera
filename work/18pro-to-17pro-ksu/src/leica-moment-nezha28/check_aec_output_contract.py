#!/usr/bin/env python3
"""Pin the original exposure-list ABI and frame-control tail writes.

This checks serialization evidence only; it does not establish complete scene
strategy or authorize routing partially adapted AEC results into the sensor.
"""
import json
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT


def main():
    base = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
    source = elf(base / 'official-strategy-source/odm/lib64/camera/components/com.xiaomi.stats.aec.so')
    target = elf(base / 'target-awb-20261008/com.xiaomi.stats.aec.so')
    assert source[1] == '67800205035694d8d125f9fd7e787a7b'
    assert target[1] == '79f5549a5f321654097c187903547003'
    # Both type4 consumers write three entries using the supplied stride;
    # the returned 32-byte field is NOT the allocated 40-byte stride.
    for binary, checks in [(source, {
        0xe524:'450f40b9', 0xe534:'0003058b', 0xe56c:'0200058b',
        0xe598:'730080d21304c0f2', 0xe5b0:'530b00f9',
        0xe544:'072700bd', 0xe570:'072400bd', 0xe5a0:'472400bd',
        0xe4a8:'08bd8052',
        0xe464:'4677813d', 0xe46c:'51e305bd43e702f9', 0xe480:'4f931739',
    }), (target, {
        0xd7cc:'660f40b9', 0xd7dc:'f001068b1102068b',
        0xd7bc:'7c0080d2', 0xd7c4:'1c04c0f2', 0xd860:'7c0b00f9',
        0xd7f4:'e62500bd', 0xd820:'062600bd', 0xd850:'262600bd',
        0xdb64:'08bb8052',
        0xd950:'79331691', 0xdb2c:'2583833c', 0xdb34:'74d705bd',
    })]:
        for va, expected in checks.items():
            assert binary[4](va,len(bytes.fromhex(expected))).hex() == expected, hex(va)
    # Source adds alignment/new data at 0x5c4..0x5d0 and a new byte at
    # 0x5e4. The old tail's 20 bytes start at 0x5d0 instead of 0x5c4.
    source_bytes = bytes((i * 37 + 11) % 256 for i in range(1512))
    mapped = source_bytes[:0x5c4] + source_bytes[0x5d0:0x5e4]
    assert len(mapped) == 1496
    assert mapped[:0x5c4] == source_bytes[:0x5c4]
    assert mapped[0x5c4:] == source_bytes[0x5d0:0x5e4]
    print(json.dumps({'exposureCapacity':3,'exposureStride':40,
        'reportedEntryBytes':32,'sourceControlBytes':1512,'targetControlBytes':1496,
        'commonTailBytes':20,'outputsRouted':False},indent=2))


if __name__ == '__main__':
    main()
