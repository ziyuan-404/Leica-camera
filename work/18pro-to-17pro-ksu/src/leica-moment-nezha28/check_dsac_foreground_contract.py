#!/usr/bin/env python3
"""Read-only ELF audit of the original source and actual target DSAC policy."""
import hashlib
import json
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / 'evidence/leica-moment-nezha28/phone-integration'


class Elf:
    def __init__(self, path, digest):
        self.path = path
        self.data = path.read_bytes()
        assert hashlib.sha256(self.data).hexdigest() == digest, path
        self.handle = path.open('rb')
        self.elf = ELFFile(self.handle)
        self.relocations = {}
        for sec in self.elf.iter_sections():
            if sec['sh_type'] not in ('SHT_RELA', 'SHT_REL'):
                continue
            symbols = self.elf.get_section(sec['sh_link'])
            for rel in sec.iter_relocations():
                self.relocations[rel['r_offset']] = {
                    'symbol': symbols.get_symbol(rel['r_info_sym']).name,
                    'addend': rel.entry.get('r_addend'),
                }
        self.digest = digest
        self.build_id = next(
            note['n_desc']
            for sec in self.elf.iter_sections()
            if sec['sh_type'] == 'SHT_NOTE'
            for note in sec.iter_notes()
            if note['n_type'] == 'NT_GNU_BUILD_ID'
        )

    def read(self, va, size):
        segment = next(
            seg for seg in self.elf.iter_segments()
            if seg['p_type'] == 'PT_LOAD'
            and seg['p_vaddr'] <= va
            and va + size <= seg['p_vaddr'] + seg['p_filesz']
        )
        offset = segment['p_offset'] + va - segment['p_vaddr']
        return self.data[offset:offset + size]

    def word(self, va):
        return struct.unpack('<I', self.read(va, 4))[0]

    def plt_symbol(self, va):
        adrp, ldr = struct.unpack('<II', self.read(va, 8))
        assert adrp & 0x9F00001F == 0x90000010
        assert ldr & 0xFFC003FF == 0xF9400211
        immediate = ((adrp >> 29) & 3) | (((adrp >> 5) & 0x7FFFF) << 2)
        if immediate & (1 << 20):
            immediate -= 1 << 21
        got = (va & ~0xFFF) + (immediate << 12) + (((ldr >> 10) & 0xFFF) * 8)
        return self.relocations[got]['symbol']


source = Elf(ROOT / 'src/nezha28-native/odm/lib64/libcom.xiaomi.dsac.so',
             '8d4907f91caf30663bf5aa2fe6ee78a5cf404b41356cde14cb90eadc11111d28')
target = Elf(P / 'target-libcom.xiaomi.dsac.so',
             '2119ec580b51ea3f300dbfc53eae4a29292bd99d3bf159f1f5deab8e3d075052')
rows = []


def guard(owner, va, expected, meaning):
    actual = owner.word(va)
    assert actual == expected, (owner.path, hex(va), hex(actual), hex(expected))
    rows.append({'owner': 'source' if owner is source else 'target',
                 'va': hex(va), 'word': f'{actual:08x}', 'meaning': meaning})


def call(owner, va, plt, symbol_part):
    word = owner.word(va)
    assert word & 0xFC000000 == 0x94000000
    delta = word & 0x03FFFFFF
    if delta & (1 << 25):
        delta -= 1 << 26
    assert va + (delta << 2) == plt
    name = owner.plt_symbol(plt)
    assert symbol_part in name, (hex(va), name, symbol_part)
    rows.append({'owner': 'source' if owner is source else 'target',
                 'va': hex(va), 'plt': hex(plt), 'symbol': name})


call(source, 0x11D1F4, 0x18A868, 'PowerDataCapture_getTripodStatus')
call(target, 0xFFB4C, 0x16C628, 'PowerDataCapture_getTripodStatus')
for owner, va, word, text in [
    (source, 0x11D1FC, 0x39443688, 'read source EnableTripodDelay at this+10d'),
    (source, 0x11D210, 0xF9407280, 'read source maximum delay at this+e0'),
    (source, 0x11D358, 0x528000A8, 'select DelayPolicy enum5'),
    (target, 0xFFB54, 0x39441688, 'read target EnableTripodDelay at this+105'),
    (target, 0xFFCB0, 0x528000A8, 'select DelayPolicy enum5'),
    (target, 0x80CA8, 0x52800021, 'set loading delay-state1'),
    (target, 0x821C4, 0x52800022, 'cond_clockwait uses clock1'),
    (target, 0x8D748, 0xF9400414, 'camera listener captures LoadingController'),
    (target, 0x8D74C, 0x39400033, 'camera listener receives actual boolean'),
    (target, 0x8D750, 0x91043297, 'camera top-state at LoadingController+10c'),
    (target, 0x7D9F8, 0x9121A129, 'camera listener vtable address171868'),
    (source, 0x11199C, 0xFC048E60, 'ctor establishes x19=this+48'),
    (source, 0x111C3C, 0x91005262, 'Legend limit output=this+5c'),
    (source, 0x118A50, 0x7100051F, 'Legend flag must equal1'),
    (source, 0x118A60, 0x52800081, 'IForm storage category4'),
    (source, 0x118A64, 0xF9405108, 'IForm virtual slot a0'),
    (source, 0x118B90, 0xB9405E68, 'read Legend storage limit this+5c'),
    (source, 0x118B94, 0x6B0802DF, 'compare actual stored count with limit'),
    (source, 0x118B98, 0x54002BE2, 'at capacity branch119114'),
    (source, 0x119118, 0x528002A9, 'at capacity failure reason21'),
    (source, 0x1194DC, 0x120002E0, 'QuickShot returns boolean'),
]:
    guard(owner, va, word, text)

for va, plt, name in [
    (0x80B88, 0x16B068, 'getStorageDelayTime'),
    (0x80CAC, 0x16AFA8, 'setLoadDelayState'),
    (0x80CD0, 0x16B038, 'runAfter'),
    (0x821C8, 0x16B1E8, 'pthread_cond_clockwait'),
    (0x80314, 0x16AF48, 'notify_all'),
    (0x8DA2C, 0x16AFD8, 'cancelLoadingDelayTimer'),
]:
    call(target, va, plt, name)

assert struct.unpack('<Q', target.read(0x171898, 8))[0] == 0x8D71C
relr = target.elf.get_section_by_name('.relr.dyn')
assert relr is not None
relr_locations = set()
base = 0
for word in struct.unpack('<' + 'Q' * (len(relr.data()) // 8), relr.data()):
    if word & 1 == 0:
        relr_locations.add(word)
        base = word + 8
    else:
        relr_locations.update(base + (bit - 1) * 8 for bit in range(1, 64) if word & (1 << bit))
        base += 63 * 8
assert 0x171898 in relr_locations
rows.append({'owner': 'target', 'va': '0x171898', 'relocationAddend': '0x8d71c',
             'meaning': 'camera listener vtable171868+30 invokes listener8d71c'})
for owner, va, value in [
    (source, 0x2E1FF, b'dsacTripod\0'),
    (target, 0x2B1FA, b'dsacTripod\0'),
    (source, 0x31DEE, b'MaxStorageNumForLegend'),
    (source, 0x28B31, b'com.xiaomi.sessionparams.legendMode\0'),
    (target, 0x2993B, b'miuiCamera status change: %d -> %d'),
    (target, 0x22BA1, b'close miuiCamera: Alarm DSAC tasks'),
]:
    assert owner.read(va, len(value)) == value, (owner.path, hex(va))
    rows.append({'owner': 'source' if owner is source else 'target',
                 'va': hex(va), 'string': value.rstrip(b'\0').decode()})

configs = {}
for label, path in [
    ('source', ROOT / 'src/nezha28-native/odm/etc/camera/xiaomi/DSACSettings.json'),
    ('target', P / 'target-DSACSettings.json'),
]:
    data = json.loads(path.read_text())
    configs[label] = {k: data.get(k) for k in [
        'EnableTripodDelay', 'DelayTimeMaxLimit', 'AlgoProcessDelay', 'MaxStorageNumForLegend']}
    assert data['EnableTripodDelay'] is True and data['DelayTimeMaxLimit'] == 600000
    assert data['AlgoProcessDelay'] == 1
assert configs['source']['MaxStorageNumForLegend'] == 9
assert configs['target']['MaxStorageNumForLegend'] is None

result = {'pass': True, 'readOnly': True, 'phoneOperations': False,
          'identity': {label: {'path': str(owner.path.relative_to(ROOT)),
                              'sha256': owner.digest, 'buildId': owner.build_id}
                       for label, owner in [('source', source), ('target', target)]},
          'configs': configs, 'checks': rows,
          'limits': [
              'Static ELF flow and original configuration; no runtime state read or changed.',
              'Legend capacity9 is a QuickShot admission limit, not a foreground delay bypass.',
              'Camera top false cancels the original timer; no fabricated top/tripod status is proposed.',
              'No request/module256 argument exists on getStorageDelayTime or cancelLoadingDelayTimer.',
          ]}
out = P / 'dsac-foreground-contract-audit.json'
out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(f'PASS {len(rows)} ELF/config checks -> {out.relative_to(ROOT)}')
