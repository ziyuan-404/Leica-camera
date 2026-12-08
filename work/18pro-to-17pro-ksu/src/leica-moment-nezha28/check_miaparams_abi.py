#!/usr/bin/env python3
"""Check the exact local ELF evidence consumed by the MiaParams trial; no ADB."""
from pathlib import Path
import hashlib
import json
import re
import struct
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[2]
JS = (Path(__file__).with_name('legend_offcam_miaparams_abi_trial.js')).read_text()


def read_va(elf, stream, va, count):
    for segment in elf.iter_segments():
        if (segment['p_type'] == 'PT_LOAD' and segment['p_vaddr'] <= va
                and va + count <= segment['p_vaddr'] + segment['p_filesz']):
            stream.seek(segment['p_offset'] + va - segment['p_vaddr'])
            return stream.read(count)
    raise AssertionError(f'VA outside file: {va:x}')


def build_id(elf):
    return next(note['n_desc'] for segment in elf.iter_segments()
                if segment['p_type'] == 'PT_NOTE' for note in segment.iter_notes()
                if note['n_type'] == 'NT_GNU_BUILD_ID')


def fnv(data):
    result = 0x811c9dc5
    for byte in data:
        result = ((result ^ byte) * 0x1000193) & 0xffffffff
    return result


results = []
pattern = r"'([^']+\.so)':\{id:'([^']+)',wrapper:(0x[0-9a-f]+),hash:(0x[0-9a-f]+),sha256:'([^']+)'"
specs = re.findall(pattern, JS)
assert len(specs) == 6
for name, identity, wrapper, expected_hash, sha in specs:
    folder = 'preloadplugins' if '.offcam' in name else 'plugins'
    path = ROOT / 'src/nezha28-native/odm/lib64/camera' / folder / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        assert build_id(elf) == identity
        va = int(wrapper, 16)
        body = read_va(elf, stream, va, 0x1d0)
        assert fnv(body) == int(expected_hash, 16)
        assert body[:16].hex() == '3f2303d5ff4303d1fd7b0aa9f55b00f9'
        # Every source wrapper reads/zeros an entire shared pair at arg+0x80.
        assert struct.unpack_from('<I', body, 0x8c)[0] == 0x3dc02281
        assert struct.unpack_from('<I', body, 0x90)[0] == 0xa9087e9f
        assert struct.unpack_from('<I', body, 0xf8)[0] == 0xf94047f4
        assert struct.unpack_from('<I', body, 0x104)[0] == 0x91002281
        assert struct.unpack_from('<I', body, 0x108)[0] == 0x92800000
        # Resolve the actual slot+0x10 from each plugin vtable address point.
        vtables = [s for s in elf.get_section_by_name('.dynsym').iter_symbols()
                   if s.name.startswith('_ZTV') and s['st_value']]
        matching = [s.name for s in vtables
                    if int.from_bytes(read_va(elf, stream, s['st_value'] + 0x20, 8), 'little') == va]
        assert matching, name
        results.append({'module': name, 'buildId': identity, 'wrapper': wrapper,
                        'fnv1a': expected_hash, 'vtableSlot10': matching})

target = ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-libmialgoengine.so'
with target.open('rb') as stream:
    elf = ELFFile(stream)
    assert build_id(elf) == '4005a05d8f264351c50719b41e5ebb60'
    for field in ['stringCopy', 'retain', 'destroy', 'caller']:
        offset = int(re.search(r'\b' + field + r':(0x[0-9a-f]+)', JS).group(1), 16)
        head_field = 'stringHead' if field == 'stringCopy' else field + 'Head'
        head = re.search(r'\b' + head_field + r":'([^']+)'", JS).group(1)
        assert read_va(elf, stream, offset, 16).hex() == head, field
    # The original target inline copy retains metadata owners+20/+30;
    # its destructor only releases those owners and the string, never +88.
    for va, instruction in [(0x1106e0, 0x910020a1), (0x1106fc, 0x91002021),
                            (0x111a80, 0xf9401814), (0x111ab4, 0xf9401274),
                            (0x110740, 0xd63f00e0), (0x111e7c, 0xd63f0220)]:
        assert int.from_bytes(read_va(elf, stream, va, 4), 'little') == instruction

print(json.dumps({'passed': True, 'modules': results,
                  'targetSize': '0x88', 'sourceSize': '0x90',
                  'wrapperTargetReturn': '0x110744',
                  'otherTargetInnerReturn': '0x111e80'}, indent=2))
