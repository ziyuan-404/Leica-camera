#!/usr/bin/env python3
"""Check the original JPEG derived V1 entry and v52 frame-chain evidence.
Read-only; never loads Android ELF or touches the phone.
"""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path
from check_v52_offrequest_owner import ROOT, EV, ELF, TOMB

READELF = Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin/llvm-readelf')
SOURCE_SHA = '470b1048aa51b6d75041f4c4b7dcd24c9f441dfed8e133112beebfff98f4eed2'


def va_bytes(data, address, size):
    off = struct.unpack_from('<Q', data, 32)[0]
    step, count = struct.unpack_from('<HH', data, 54)
    assert data[:6] == b'\x7fELF\x02\x01' and step == 56
    for i in range(count):
        typ, _, fileoff, va, _, length, _, _ = struct.unpack_from('<IIQQQQQQ', data, off+i*step)
        if typ == 1 and va <= address and address+size <= va+length:
            return data[fileoff+address-va:fileoff+address-va+size]
    raise AssertionError(f'Unbacked VA {address:x}')


def main():
    raw = ELF.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOURCE_SHA
    words = {0x20548:0xd503233f, 0x2054c:0xd104c3ff,
             0x20558:0xa90d7bfd, 0x20570:0x910343fd,
             0x2057c:0xaa0103f3, 0x20dd8:0xaa1403e0,
             0x20ddc:0xaa1303e1, 0x20de0:0x9400d67c,
             0x2c20c:0xd503233f, 0x2c210:0xa9ba7bfd,
             0x2c228:0x910003fd, 0x2c238:0xaa0103fb,
             0x567d0:0xf0000010, 0x567d4:0xf946be11,
             0x567d8:0x9135e210, 0x567dc:0xd61f0220}
    for va, expected in words.items():
        assert int.from_bytes(va_bytes(raw, va, 4), 'little') == expected, hex(va)
    assert va_bytes(raw,0x20548,16).hex() == '3f2303d5ffc304d1eb2b0b6de9230c6d'
    assert 0x20de0 + (0xd67c << 2) == 0x567d0
    rel = subprocess.check_output([str(READELF),'--relocations','--wide',str(ELF)],text=True)
    expected = {
        0x58960: ('R_AARCH64_ABS64','0000000000020548','_ZN11OfflineJpeg14processRequestEP18ProcessRequestInfo'),
        0x58c78: ('R_AARCH64_ABS64','0000000000020548','_ZN11OfflineJpeg14processRequestEP18ProcessRequestInfo'),
        0x59d78: ('R_AARCH64_JUMP_SLOT','000000000002c20c','_ZN14OfflineCamBase14processRequestEP18ProcessRequestInfo')}
    rows = []
    for address, parts in expected.items():
        matches = [line for line in rel.splitlines() if line.startswith(f'{address:016x} ')]
        assert len(matches) == 1 and all(part in matches[0] for part in parts)
        rows.append(matches[0])
    assert 0x58928+0x10+0x28 == 0x58960
    assert 0x58c40+0x10+0x28 == 0x58c78
    target = (EV/'phone-integration/target-libmialgoengine.so').read_bytes()
    assert va_bytes(target,0x11edd8,20).hex() == 'e03640f9612240f90d0040f9ab1540f960013fd6'
    memory = {}
    for line in TOMB.read_text().splitlines():
        m = re.match(r'\s+([0-9a-f]{16}) ([0-9a-f]{16}) ([0-9a-f]{16}) ',line)
        if m:
            a=int(m[1],16);memory[a]=int(m[2],16);memory[a+8]=int(m[3],16)
    base_fp, outer_fp = 0x6e833fa580, 0x6e833fa6b0
    assert memory[base_fp] == outer_fp
    outer_sp=outer_fp-0xd0
    assert outer_sp-0x60 == base_fp
    assert memory[outer_fp+8] & ((1<<39)-1) == 0x7288022000+0x11edec
    assert memory[base_fp+0x50] == 0xb4000071721ab0d0
    assert memory[base_fp+0x58] == 0x6e833fad20
    bridge=(ROOT/'src/leica-moment-nezha28/legend_offcam_preprocess_abi_trial.js').read_text()
    assert "request:0x2c20c" in bridge
    assert "if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}" in bridge
    report={'passed':True,'source_sha256':SOURCE_SHA,'instruction_guards':len(words),
        'vtable_relocations':rows,'engine_callsite':'11ede8 BLR [vptr+28]; LR11edec',
        'actual_jpeg_entry':'20548 OfflineJpeg::processRequest',
        'inner_base_call':'20de0 BL PLT567d0/GOT59d78 -> 2c20c; LR20de4',
        'frame_match':{'base_fp':hex(base_fp),'outer_fp':hex(outer_fp),'outer_sp':hex(outer_sp)},
        'cause':'Bridge hooks inner base2c20c but accepts only engine callers; derived20548 calls base from source20de4.',
        'minimal_fix':'Hook JPEG whole entry20548 with exact head3f2303d5ffc304d1eb2b0b6de9230c6d; retain engine caller filter and existing owned clone.',
        'limit':'Static/frame evidence; runtime diagnostic must confirm actual callback caller and regression must validate complete capture.'}
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
