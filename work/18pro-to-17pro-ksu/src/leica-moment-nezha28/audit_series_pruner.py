#!/usr/bin/env python3
"""Resolve per-device Final vtables from ELF symbols/relocations, never guesses."""
import hashlib
import json
import struct
from pathlib import Path
from check_legend_preview_original import elf

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'evidence'
VTABLE = '_ZTVN7mialgo223QcomPrunerCustomizationE'


def audit(path):
    data, build, symbols, relocations, read = elf(path)
    symbols = dict(symbols)
    finals = [s for s in symbols if s.startswith('_ZN7mialgo223QcomPrunerCustomization14customizeFinalE')]
    assert len(finals) == 1
    name = finals[0]
    vtable, final = symbols[VTABLE], symbols[name]
    slot = vtable + 16 + 0x30
    assert relocations[slot] == dict(type=257, symbol=name, value=final, addend=0)
    got = [a for a, r in relocations.items() if r == dict(type=1025, symbol=VTABLE, value=vtable, addend=0)]
    assert len(got) == 1
    factory=symbols['_ZN7mialgo224CustomizationManagerImpl22GetPrunerCustomizationEv']+0x24
    words=struct.unpack('<IIIII',read(factory,20))
    assert words[0] & 0x9f00001f == 0x90000008
    assert words[1] & 0xffc003ff == 0xf9400108
    assert words[2:] == (0xf9000660,0x91004108,0xf9000008)
    imm=((words[0]>>5)&0x7ffff)<<2 | ((words[0]>>29)&3)
    if imm & (1<<20): imm-=1<<21
    resolved=(factory & ~4095)+(imm<<12)+((words[1]>>10)&4095)*8
    assert resolved == got[0]
    assert read(final, 16).hex() == '3f2303d5ff0302d1fd7b03a9f92300f9'
    return dict(path=str(path), buildId=build, sha256=hashlib.sha256(data).hexdigest(),
                finalSymbol=name, final=hex(final), vtable=hex(vtable),
                addressPoint=hex(vtable+16), slot=hex(slot), vtableGot=hex(got[0]),
                finalHead=read(final, 16).hex(), factoryWindow=hex(factory),
                factoryHead=read(factory,16).hex(), runtimeTested=False)


def main():
    old = audit(E / 'leica-moment-nezha28/phone-integration/target-libmialgoengine_custom.so')
    assert old['vtable'] == '0x64008' and old['final'] == '0x5ba0c'
    for device in ('pudding', 'popsicle'):
        bundle = E / 'install-20261011/device-bundles' / device
        result = audit(bundle / 'odm/lib64/libmialgoengine_custom.so')
        assert result['finalSymbol'] == old['finalSymbol']
        result['oldSlotWouldTarget'] = next((n for n, a in elf(Path(result['path']))[2]
                                            if a == int(old['slot'], 16)), None)
        (bundle / 'adapted/pruner-relocations.json').write_text(json.dumps(result, indent=2)+'\n')
        print(device, json.dumps(result))


if __name__ == '__main__':
    main()
