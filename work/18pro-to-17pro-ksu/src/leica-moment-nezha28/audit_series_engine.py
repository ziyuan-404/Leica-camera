#!/usr/bin/env python3
"""Audit engine call sites and hidden helpers before generating a device runtime."""
import io
import json
import struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from elftools.dwarf.callframe import FDE
from check_legend_preview_original import elf

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'evidence'


def image(path):
    parsed = elf(path)
    obj = ELFFile(io.BytesIO(parsed[0]))
    funcs = [s for s in obj.get_section_by_name('.dynsym').iter_symbols()
             if s['st_info']['type'] == 'STT_FUNC' and s['st_size'] and s['st_shndx'] != 'SHN_UNDEF']
    fdes = {x['initial_location']: x['address_range'] for x in obj.get_dwarf_info().EH_CFI_entries() if isinstance(x, FDE)}
    return parsed, funcs, fdes


def normalized(data):
    result = []
    for w, in struct.iter_unpack('<I', data):
        if w & 0x1f000000 == 0x10000000: w &= 0x9f00001f
        elif w & 0x7c000000 == 0x14000000: w &= 0xfc000000
        elif w & 0xff000010 == 0x54000000: w &= 0xff00001f
        elif w & 0x7e000000 == 0x34000000: w &= 0xff00001f
        elif w & 0x7e000000 == 0x36000000: w &= 0xfff8001f
        elif w & 0x3b000000 == 0x18000000: w &= 0xff00001f
        result.append(w)
    return result


def audit(device, bundle=None):
    old, funcs, fdes = image(E/'leica-moment-nezha28/phone-integration/target-libmialgoengine.so')
    bundle = Path(bundle) if bundle is not None else E/'install-20261011/device-bundles'/device
    new, newfuncs, newfdes = image(bundle/'odm/lib64/libmialgoengine.so')
    named = {s.name: s for s in newfuncs}
    mapping = {}
    for addr in (0x10ace0, 0xc84e0, 0x9f960, 0xcaa70, 0x170b90, 0x110740):
        matches = [s for s in funcs if s['st_value'] <= addr < s['st_value']+s['st_size']]
        assert matches, hex(addr)
        s = min(matches, key=lambda s: s['st_size']); t = named[s.name]
        assert s['st_size'] == t['st_size']
        target = t['st_value'] + addr - s['st_value']
        # Call-site argument setup must match, not only a common function prologue.
        before, count = (36, 52) if addr == 0x170b90 else ((32, 48) if addr == 0x110740 else (0, 16))
        assert old[4](addr-before, count) == new[4](target-before, count), hex(addr)
        mapping[hex(addr)] = dict(new=hex(target), symbol=s.name, evidence='symbol-size-and-call-window')
    candidates = json.loads((bundle/'engine-function-candidates.json').read_text())
    for addr in (0x111b20, 0x111ca0, 0x1548c0, 0x10ac30, 0xb2be0, 0x111a70, 0x1ca8c0):
        row = next(r for r in candidates if int(r['old'],16) == addr)
        best = row['candidates'][0]; target = int(best['new'],16)
        assert addr in fdes and target in newfdes and fdes[addr] == newfdes[target]
        a, b = old[4](addr,fdes[addr]), new[4](target,newfdes[target])
        if addr == 0x1ca8c0:
            # AArch64 outlined atomic add: only CPU-feature byte address differs.
            assert len(a) == len(b) == 48
            assert a[:4] == b[:4] and a[12:] == b[12:]
            assert struct.unpack_from('<I',b,8)[0] & 0xffc003ff == 0x39400210
        else:
            assert normalized(a) == normalized(b)
            assert best['differentInstructions'] == 0
            assert len(row['candidates']) == 1 or row['candidates'][1]['differentInstructions'] > 0
        mapping[hex(addr)] = dict(new=hex(target), bytes=fdes[addr], evidence='normalized-full-function',
                                 newHead=b[:16].hex(), branchTargetsReviewed=False)
    key = '_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEED2Ev'
    slots = [a for a,r in new[3].items() if r['symbol'] == key and r['type'] == 1025]
    assert len(slots) == 1
    result = dict(device=device, buildId=new[1], addresses=mapping, stringDestructorGot=hex(slots[0]),
                  runtimeTested=False, completeRuntimePort=False,
                  remaining=['review branch destinations of hidden helpers', 'sensor and AEC/AWB contracts', 'platform runtime guards'])
    (bundle/'adapted/engine-addresses.json').write_text(json.dumps(result,indent=2)+'\n')
    print(device, json.dumps(result))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--device', choices=('pandora', 'pudding', 'popsicle'))
    args = parser.parse_args()
    if args.bundle:
        if not args.device:
            parser.error('--bundle requires --device')
        audit(args.device, args.bundle)
    else:
        for device in (args.device,) if args.device else ('pudding','popsicle'): audit(device)
