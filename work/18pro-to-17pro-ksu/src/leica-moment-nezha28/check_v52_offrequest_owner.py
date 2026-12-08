#!/usr/bin/env python3
"""Read-only reproducible check of the v52 source request owner crash evidence.
Does not load source ELF, run ADB, or change any frozen script.
"""
import hashlib
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / 'evidence/leica-moment-nezha28'
PI = EV / 'phone-integration'
ELF = ROOT / 'src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamjpeg.so'
TOMB = PI / 'snapshot-v52-capture-tombstone.txt'
WORDS = {
    0x2a898: 0x940004ac,  # finalize -> OffRequestInfo copy
    0x2bba4: 0x9101e280, 0x2bba8: 0x9101e2a1, 0x2bbac: 0x940009ed,
    0x2cd48: 0xf90033fb, 0x2d20c: 0xf94033fc,
    0x2d878: 0x9101e2a0, 0x2d87c: 0xaa1c03e1, 0x2d880: 0x940002b8,
    0x2e404: 0xf9403a88, 0x2e408: 0xf9003a68,
    0x2e40c: 0xf9403e88, 0x2e410: 0xf9003e68,
    0x2c09c: 0xf9407a74, 0x2c0b4: 0xf9400288, 0x2c0bc: 0xf9400908,
}


def main():
    raw = ELF.read_bytes()
    assert raw[:6] == b'\x7fELF\x02\x01'
    phoff = struct.unpack_from('<Q', raw, 32)[0]
    entsz, n = struct.unpack_from('<HH', raw, 54)
    assert entsz == 56 and n < 32
    loads = []
    for i in range(n):
        typ, flags, off, va, _, filesz, memsz, align = struct.unpack_from('<IIQQQQQQ', raw, phoff + i*entsz)
        if typ == 1:
            loads.append((va, off, filesz))
    def at(va, size=4):
        for start, off, count in loads:
            if start <= va and va + size <= start + count:
                return raw[off+va-start:off+va-start+size]
        raise AssertionError(f'Unbacked VA {va:x}')
    for va, expected in WORDS.items():
        actual = int.from_bytes(at(va), 'little')
        assert actual == expected, f'Code guard {va:x}: {actual:08x} != {expected:08x}'
    t = TOMB.read_text()
    assert hashlib.sha256(TOMB.read_bytes()).hexdigest() == '2b097d8e74e384a1dfe266a758f19a39e9ac92a113dd0845d1cb931d4bc05cdf'
    assert 'BuildId: 1c206649e8724e9a99ab17e63ec59c4a' in t
    memory = {}
    for line in t.splitlines():
        m = re.match(r'\s+([0-9a-f]{16}) ([0-9a-f]{16}) ([0-9a-f]{16}) ', line)
        if m:
            address = int(m[1], 16)
            memory[address] = int(m[2], 16)
            memory[address+8] = int(m[3], 16)
    original, local, owner = 0x6e833fad20, 0x6e833fa060, 0xb400007142724470
    assert memory[0x6e833fa580 - 0x340 + 0x60] == original
    assert memory[0x6e833fa580] == 0x6e833fa6b0
    assert memory[0x6e833fa6b8] & ((1 << 39) - 1) == 0x7288022000 + 0x11edec
    assert memory[original+0x70] == memory[local+0xe8] == 0
    assert memory[original+0x78] == memory[local+0xf0] == owner
    first = memory[owner & 0x00ffffffffffffff]
    assert first.to_bytes(8, 'little') == b'src_tp10'
    assert (first + 0x10) & 0x00ffffffffffffff == 0x3170745f637283
    events = []
    for i, line in enumerate((PI/'snapshot-run-v52/messages.jsonl').read_text().splitlines(), 1):
        p = json.loads(line).get('payload', {})
        if p.get('module') == 'com.xiaomi.plugin.offcamjpeg.so' and p.get('event', '').startswith('offcam-request-abi'):
            events.append((i, p['event']))
    assert events == [(60, 'offcam-request-abi-module-ready')]
    print(json.dumps({'passed': True, 'instruction_guards': len(WORDS),
        'private_pair_matches_actual_input': True, 'outer_caller_low39_engine_offset': '0x11edec', 'exact_fault_from_ascii_vtable': True,
        'jpeg_bridge_events': events, 'source_elf_sha256': hashlib.sha256(raw).hexdigest(),
        'limit': 'Does not establish initial input+78 value, earlier writer/free, rejected caller or reload.'}, indent=2))


if __name__ == '__main__':
    main()
