#!/usr/bin/env python3
"""Reproduce v41e's BTI-incompatible mid-function BL relocation; no phone access."""
import json
import re
import struct
from pathlib import Path

from check_snapshot_request_abi import ROOT, elf_loads_and_id


def check():
    data = (ROOT / 'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so').read_bytes()
    loads, identity = elf_loads_and_id(data)
    assert identity == '5c5b9f75f7d8c7de4fc0b06100e36211'

    def at(va, length):
        matches = [(offset, base) for offset, base, size in loads if base <= va and va + length <= base + size]
        assert len(matches) == 1, hex(va)
        offset, base = matches[0]
        return data[offset + va - base:offset + va - base + length]

    # GNU_PROPERTY_AARCH64_FEATURE_1_AND: BTI=1, PAC=2.
    features = None
    phoff = struct.unpack_from('<Q', data, 32)[0]
    phsize, phcount = struct.unpack_from('<HH', data, 54)
    for i in range(phcount):
        ph = phoff + i * phsize
        if struct.unpack_from('<I', data, ph)[0] != 4:
            continue
        offset = struct.unpack_from('<Q', data, ph + 8)[0]
        size = struct.unpack_from('<Q', data, ph + 32)[0]
        end = offset + size
        while offset + 12 <= end:
            namesize, descsize, kind = struct.unpack_from('<III', data, offset)
            name = data[offset + 12:offset + 12 + namesize]
            desc = offset + 12 + ((namesize + 3) & ~3)
            if name == b'GNU\0' and kind == 5:
                prop = desc
                while prop + 8 <= desc + descsize:
                    propkind, propsize = struct.unpack_from('<II', data, prop)
                    if propkind == 0xc0000000 and propsize == 4:
                        features = struct.unpack_from('<I', data, prop + 8)[0]
                    prop += 8 + ((propsize + 7) & ~7)
            offset = desc + ((descsize + 3) & ~3)
    assert features == 3, features

    call = struct.unpack('<I', at(0x5094, 4))[0]
    assert call & 0xfc000000 == 0x94000000
    imm26 = call & 0x3ffffff
    if imm26 & 0x2000000:
        imm26 -= 0x4000000
    target = 0x5094 + imm26 * 4
    assert target == 0x8360
    assert at(target, 4).hex() == '30000090'  # ADRP x16, not a BTI landing pad.

    tombstone = ROOT / 'evidence/leica-moment-nezha28/phone-integration/snapshot-v41e-m3-tombstone.txt'
    text = tombstone.read_text()
    assert 'signal 4 (SIGILL), code 1 (ILL_ILLOPC)' in text
    lr, pc = [int(x, 16) for x in re.search(r'\blr\s+([0-9a-f]{16}).*?\bpc\s+([0-9a-f]{16})', text).groups()]
    memory = {}
    for line in text.splitlines():
        match = re.match(r'\s*([0-9a-f]{16}) ([0-9a-f]{16}) ([0-9a-f]{16}) ', line)
        if match:
            address, a, b = [int(x, 16) for x in match.groups()]
            for i, byte in enumerate(struct.pack('<QQ', a, b)):
                memory[address + i] = byte

    def captured(address, length):
        return bytes(memory[address + i] for i in range(length))

    def literal(address, register):
        word = struct.unpack('<I', captured(address, 4))[0]
        assert word & 0xff00001f == 0x58000000 | register
        imm19 = word >> 5 & 0x7ffff
        if imm19 & 0x40000:
            imm19 -= 0x80000
        return struct.unpack('<Q', captured(address + imm19 * 4, 8))[0]

    assert captured(lr - 12, 4) == at(0x5090, 4)
    assert captured(lr - 4, 4).hex() == 'c0033fd6'  # BLR x30
    assert literal(lr - 8, 30) == pc
    base = pc - target
    assert literal(lr, 16) == base + 0x5098
    assert captured(lr + 4, 4).hex() == '00025fd6'  # RET x16
    assert captured(pc, 16) == at(target, 16)
    return {'evidenceVerified': True, 'observerRuntimeSafe': False,
            'buildId': identity, 'gnuFeatures': {'BTI': True, 'PAC': True},
            'originalCall': 'direct BL at +0x5094 -> grayImage PLT +0x8360',
            'relocatedCall': f'BLR x30 at {hex(lr - 4)} -> {hex(pc)}',
            'fault': 'SIGILL at the unchanged non-BTI PLT ADRP landing instruction',
            'resume': hex(base + 0x5098),
            'limitation': 'tombstone ESR is zero; instruction stream and ELF BTI property establish the incompatible transfer'}


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
