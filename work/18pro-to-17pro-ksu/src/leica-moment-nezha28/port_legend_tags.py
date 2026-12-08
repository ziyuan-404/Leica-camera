#!/usr/bin/env python3
"""Add original Nezha legend and EI parameters to the target CHI tag table.

Keep target executable code, dependencies, old section order and old tag order.
The extra load segment holds copied tables and standard RELA fixups; the target
library's original Android packed relocations remain intact.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile

TASK = Path(__file__).resolve().parents[2]
OUT = TASK / 'evidence/leica-moment-nezha28/phone-integration'
TARGET = OUT / 'target-chi.so'
SOURCE = TASK / 'src/nezha28-native/odm/lib64/hw/com.qti.chi.override.so'


class Image:
    def __init__(self, path):
        self.data = path.read_bytes()
        self.elf = ELFFile(io.BytesIO(self.data))

    def offset(self, addr):
        for seg in self.elf.iter_segments():
            if seg['p_type'] == 'PT_LOAD' and seg['p_vaddr'] <= addr < seg['p_vaddr'] + seg['p_filesz']:
                return seg['p_offset'] + addr - seg['p_vaddr']
        raise ValueError(hex(addr))

    def read(self, addr, size):
        off = self.offset(addr)
        return self.data[off:off + size]

    def string(self, addr):
        return self.read(addr, 512).split(b'\0')[0].decode()

    def sections(self, info):
        ptr, count = struct.unpack('<QI', self.read(info, 12))
        result = []
        for i in range(count):
            row = self.read(ptr + 32 * i, 32)
            name, base, n, tags, visibility = struct.unpack('<QIIQI4x', row)
            values = []
            for j in range(n):
                raw = self.read(tags + j * 32, 32)
                values.append({'name': self.string(struct.unpack_from('<Q', raw)[0]), 'raw': raw})
            result.append({'name': self.string(name), 'raw': row, 'tags': values})
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', choices=['pandora', 'pudding', 'popsicle', 'pandora-os4020', 'pudding-os4020', 'popsicle-os4020', 'pudding-os4040', 'popsicle-os4040'], default='pandora')
    parser.add_argument('--bundle', type=Path, help='explicit extracted firmware root; requires an exact expected CHI SHA256')
    parser.add_argument('--expected-sha256', help='reviewed full-file SHA256 required with --bundle')
    args = parser.parse_args()
    # Reviewed query_oem_vendortag entry and its ADRP/ADD table destination.
    profiles = {
        'pandora': ('122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda', 0x4cf120, 0x763800),
        'pudding': ('128ba378840c5df975eae7556445253dc17ffc0d4372912c9a6813fb574fe098', 0x4c8890, 0x75b800),
        'popsicle': ('3eb0fbb8ff1557e2cb85aa7c511ea75a1a9c7042bd7d3a93a2cadaa7600a6feb', 0x4c87a0, 0x75b800),
        'pandora-os4020': ('da928f00f51e75935d3cbc0d2b95c10ad17898653d1fd1e6d4080b5c8dcee198', 0x4cf0a0, 0x763800),
    }
    if args.bundle:
        if args.device not in ('pudding-os4040', 'popsicle-os4040') or not args.expected_sha256:
            parser.error('--bundle requires a 4.0.4.0 device and --expected-sha256')
        from prepare_series_ota_native import chi_query
        target_path = args.bundle / 'odm/lib64/hw/com.qti.chi.override.so'
        reviewed = chi_query(target_path)
        assert len(args.expected_sha256) == 64 and reviewed['sha256'] == args.expected_sha256.lower(), (
            'explicit firmware CHI SHA256 mismatch', reviewed['sha256'], args.expected_sha256)
        expected, query, info = reviewed['sha256'], int(reviewed['query'], 16), int(reviewed['table'], 16)
    else:
        if args.expected_sha256 or args.device.endswith('-os4040'):
            parser.error('4.0.4.0 preparation requires both --bundle and --expected-sha256')
    if not args.bundle and args.device in ('pudding-os4020', 'popsicle-os4020'):
        from prepare_series_ota_native import chi_query
        device = args.device.removesuffix('-os4020')
        path = TASK / f'evidence/install-20261015/os4020-{device}/odm/lib64/hw/com.qti.chi.override.so'
        reviewed = chi_query(path)
        profiles.update({
            'pudding-os4020': ('349932ac684226106c997887691a4e58814d6dcad7c8de34097aa2e613337ce5', 0x4cf1a0, 0x763800),
            'popsicle-os4020': ('3f9af28081f961d1f9cbdd365b4e19a3f5798bacbb68bfbcc5c69f5ac45cf076', 0x4cf130, 0x763800),
        })
        assert profiles[args.device] == (reviewed['sha256'], int(reviewed['query'], 16), int(reviewed['table'], 16))
    if not args.bundle:
        expected, query, info = profiles[args.device]
        target_path = TARGET if args.device == 'pandora' else TASK / 'evidence/install-20261011/device-bundles' / args.device / 'odm/lib64/hw/com.qti.chi.override.so'
        if args.device.endswith('-os4020'):
            target_path = TASK / f"evidence/install-20261015/os4020-{args.device.removesuffix('-os4020')}/odm/lib64/hw/com.qti.chi.override.so"
        output = OUT if args.device == 'pandora' else target_path.parents[3] / 'adapted'
    else:
        output = args.bundle / 'adapted'
    output.mkdir(exist_ok=True)
    target, source = Image(target_path), Image(SOURCE)
    assert target.elf['e_machine'] == source.elf['e_machine'] == 'EM_AARCH64'
    # Exact query_oem_vendortag implementations were independently disassembled.
    assert target.read(query, 4) == bytes.fromhex('5f2403d5')
    assert source.read(0x4d6b80, 4) == bytes.fromhex('5f2403d5')
    assert hashlib.sha256(target.data).hexdigest() == expected
    assert hashlib.sha256(source.data).hexdigest() == '94b90f6b3d10c691632ae7aff0b8ecc038635ed2e7cabad7f5b51d7b52021d57'
    old = target.sections(info)
    original = source.sections(0x76f860)
    assert len(old) == 291 and len(original) == 307
    session = next(s for s in old if s['name'] == 'com.xiaomi.sessionparams')
    src_session = next(s for s in original if s['name'] == 'com.xiaomi.sessionparams' and len(s['tags']) == 27)
    assert [t['name'] for t in session['tags']] == [t['name'] for t in src_session['tags'][:23]]
    legend = src_session['tags'][23]
    style = next(s for s in original if s['name'] == 'xiaomi.camera.legendMode')
    ei = next(s for s in original if s['name'] == 'com.xiaomi.camera.eiParams')
    assert not any(s['name'] == ei['name'] for s in old)
    assert [t['name'] for t in ei['tags']] == ['manualAdjustEI', 'currentEIValue', 'loficEnable']
    assert [struct.unpack('<IIQQ',t['raw'][8:]) for t in ei['tags']] == [(1,0,1,0),(1,0,1,0),(0,0,4,0)]
    added_sections = [style, ei]  # Preserve the already deployed legend section ID.
    assert legend['name'] == 'legendMode' and len(style['tags']) == 1
    for tag in [legend, style['tags'][0]]:
        assert struct.unpack('<IIQQ', tag['raw'][8:]) == (0, 0, 1, 0)
    segments = [dict(s.header) for s in target.elf.iter_segments()]
    align = lambda n: (n + 4095) & ~4095
    file_base = align(len(target.data))
    address_base = align(max(s['p_vaddr'] + s['p_memsz'] for s in segments if s['p_type'] == 'PT_LOAD'))
    extra = bytearray()
    relocs = []

    def append(raw, alignment=8):
        extra.extend(b'\0' * (-len(extra) % alignment))
        addr = address_base + len(extra)
        extra.extend(raw)
        return addr

    def pointer(at, to):
        struct.pack_into('<Q', extra, at - address_base, to)
        relocs.append((at, 1027, to))  # R_AARCH64_RELATIVE

    # Copy each existing section row so old group/tag IDs stay in the same order.
    table = append(b''.join(s['raw'] for s in old + added_sections))
    for i, s in enumerate(old):
        for field in [0, 16]:
            pointer(table + i * 32 + field, struct.unpack_from('<Q', s['raw'], field)[0])
    session_index = old.index(session)
    tags = append(b''.join(t['raw'] for t in session['tags']) + legend['raw'])
    for i, tag in enumerate(session['tags']):
        pointer(tags + i * 32, struct.unpack_from('<Q', tag['raw'])[0])
    pointer(tags + 23 * 32, append(b'legendMode\0'))
    # Replace the copied session row's tag pointer fixup, rather than duplicating it.
    location = table + session_index * 32 + 16
    relocs = [r for r in relocs if r[0] != location]
    pointer(location, tags)
    struct.pack_into('<I', extra, table + session_index * 32 + 12 - address_base, 24)
    for i, section in enumerate(added_sections, len(old)):
        new_row = table + i * 32
        pointer(new_row, append(section['name'].encode() + b'\0'))
        new_tags = append(b''.join(t['raw'] for t in section['tags']))
        for j, tag in enumerate(section['tags']):
            pointer(new_tags + j * 32, append(tag['name'].encode() + b'\0'))
        pointer(new_row + 16, new_tags)
    # Standard RELA is applied after original Android packed RELA; this updates
    # the already existing info pointer without rewriting packed relocations.
    relocs.append((info, 1027, table))
    rela = append(b''.join(struct.pack('<QQq', *r) for r in relocs))
    dynamic = target.elf.get_section_by_name('.dynamic')
    entries = []
    for pos in range(0, len(dynamic.data()), 16):
        tag, value = struct.unpack_from('<qQ', dynamic.data(), pos)
        if tag == 0:
            break
        assert tag not in [7, 8], 'Existing standard RELA needs merging'
        entries.append((tag, value))
    entries += [(7, rela), (8, len(relocs) * 24), (0, 0)]
    dynamic_addr = append(b''.join(struct.pack('<qQ', *x) for x in entries))
    result = bytearray(target.data) + bytearray(file_base - len(target.data)) + extra
    struct.pack_into('<I', result, target.offset(info) + 8, len(old + added_sections))
    # Reuse the non-property PT_NOTE slot; all code/data addresses stay fixed.
    note = next(i for i, s in enumerate(segments) if s['p_type'] == 'PT_NOTE' and s['p_offset'] == 0x2e0)
    segments.pop(note)
    load = dict(p_type='PT_LOAD', p_flags=6, p_offset=file_base, p_vaddr=address_base,
                p_paddr=address_base, p_filesz=len(extra), p_memsz=len(extra), p_align=4096)
    at = max(i for i, s in enumerate(segments) if s['p_type'] == 'PT_LOAD') + 1
    segments.insert(at, load)
    types = {'PT_PHDR': 6, 'PT_LOAD': 1, 'PT_DYNAMIC': 2, 'PT_NOTE': 4,
             'PT_GNU_RELRO': 0x6474e552, 'PT_GNU_EH_FRAME': 0x6474e550,
             'PT_GNU_STACK': 0x6474e551, 'PT_GNU_PROPERTY': 0x6474e553}
    assert len(segments) == target.elf['e_phnum']
    for i, s in enumerate(segments):
        if s['p_type'] == 'PT_DYNAMIC':
            s.update(p_offset=file_base + dynamic_addr - address_base, p_vaddr=dynamic_addr,
                     p_paddr=dynamic_addr, p_filesz=len(entries) * 16, p_memsz=len(entries) * 16)
        struct.pack_into('<IIQQQQQQ', result, target.elf['e_phoff'] + 56 * i,
                         types[s['p_type']], *(s[x] for x in ['p_flags', 'p_offset', 'p_vaddr', 'p_paddr', 'p_filesz', 'p_memsz', 'p_align']))
    dynamic_index = next(i for i, section in enumerate(target.elf.iter_sections()) if section.name == '.dynamic')
    struct.pack_into('<QQQ', result, target.elf['e_shoff'] + target.elf['e_shentsize'] * dynamic_index + 16,
                     dynamic_addr, file_base + dynamic_addr - address_base, len(entries) * 16)
    path = output / 'chi-legend-ei-tags.so'
    path.write_bytes(result)
    patched = Image(path)
    new_dynamic = patched.elf.get_section_by_name('.dynamic')
    dynamic_segment = next(s for s in patched.elf.iter_segments() if s['p_type'] == 'PT_DYNAMIC')
    assert new_dynamic['sh_addr'] == dynamic_segment['p_vaddr'] == dynamic_addr
    assert new_dynamic['sh_offset'] == dynamic_segment['p_offset']
    assert new_dynamic['sh_size'] == dynamic_segment['p_filesz'] == len(entries) * 16
    assert patched.elf.get_section_by_name('.text').data() == target.elf.get_section_by_name('.text').data()
    assert patched.read(table, len(old) * 32)[:session_index * 32] == b''.join(s['raw'] for s in old[:session_index])
    assert len({r[0] for r in relocs}) == len(relocs)
    manifest = {'target_sha256': hashlib.sha256(target.data).hexdigest(),
                'source_sha256': hashlib.sha256(source.data).hexdigest(),
                'patched_sha256': hashlib.sha256(result).hexdigest(), 'old_sections': 291,
                'new_sections': len(old + added_sections), 'old_session_tags': 23, 'new_session_tags': 24,
                'added': ['com.xiaomi.sessionparams.legendMode'] + [s['name'] + '.' + t['name'] for s in added_sections for t in s['tags']],
                'executable_code_unchanged': True, 'extra_relocations': len(relocs), 'runtime_tested': False}
    (output / 'chi-legend-ei-tags.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
