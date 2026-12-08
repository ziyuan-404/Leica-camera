#!/usr/bin/env python3
"""Check relocated direct calls, including hidden helpers and imported PLT slots.

This is an offline control-flow check, not proof of data semantics or runtime ABI.
"""
import json
import io
from elftools.elf.elffile import ELFFile
import struct
from pathlib import Path
from audit_series_engine import image, normalized, E


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def imported(im, address):
    words = struct.unpack('<IIII', im[4](address, 16))
    if words[0] & 0x9f00001f != 0x90000010 or words[1] & 0xffc003ff != 0xf9400211:
        return None
    page = (address & ~4095) + (signed(((words[0] >> 5) & 0x7ffff) * 4 + ((words[0] >> 29) & 3), 21) << 12)
    row = im[3].get(page + ((words[1] >> 10) & 4095) * 8)
    return row['symbol'] if row and row['type'] == 1026 else None


def code_with_strings(im, address, data):
    words = list(struct.unpack('<'+'I'*(len(data)//4), data))
    for i in range(1, len(words)):
        a, b = words[i-1:i+1]
        if a & 0x9f000000 != 0x90000000 or b & 0xffc00000 != 0x91000000:
            continue
        if (a & 31) != ((b >> 5) & 31):
            continue
        page = ((address+(i-1)*4) & ~4095) + (signed(((a >> 5) & 0x7ffff)*4+((a >> 29)&3), 21) << 12)
        target = page + ((b >> 10) & 4095)
        try:
            value = im[4](target, 256).split(b'\0', 1)[0]
            value.decode('utf8')
        except (StopIteration, UnicodeDecodeError):
            continue
        if value and all(x >= 32 for x in value):
            yield i, value
    return


def got_references(im, address, data):
    words = struct.unpack('<'+'I'*(len(data)//4), data)
    for i, word in enumerate(words):
        if word & 0xffc00000 != 0xf9400000:
            continue
        register = (word >> 5) & 31
        for j in range(i-1, max(-1, i-5), -1):
            prior = words[j]
            if prior & 0x9f00001f == 0x90000000 | register:
                page = ((address+j*4) & ~4095) + (signed(((prior >> 5) & 0x7ffff)*4+((prior >> 29)&3), 21) << 12)
                row = im[3].get(page + ((word >> 10) & 4095)*8)
                if row and row['symbol'] and row['type'] in (257, 1025, 1026):
                    yield i, (row['type'], row['symbol'], row['addend'])
                break
            if prior & 31 == register:
                break


def byte_references(address, data):
    """Decode ADRP plus unsigned LDRB/STRB, retaining instruction/register checks."""
    words = struct.unpack('<'+'I'*(len(data)//4), data)
    for i, word in enumerate(words):
        if word & 0xffc00000 not in (0x39400000, 0x39000000):
            continue
        register = (word >> 5) & 31
        for j in range(i-1, max(-1, i-5), -1):
            prior = words[j]
            if prior & 0x9f00001f == 0x90000000 | register:
                page = ((address+j*4) & ~4095) + (signed(((prior >> 5) & 0x7ffff)*4+((prior >> 29)&3), 21) << 12)
                yield i, page + ((word >> 10) & 4095)
                break
            if prior & 31 == register:
                break


def atomic_feature(im, address, data, fdes):
    # Exact 48-byte outlined atomic-add implementation, including both LSE and
    # LL/SC paths. Only ADRP page and LDRB byte displacement may relocate.
    template = bytes.fromhex('5f2403d5900000d010427c3970000034200020f8c0035fd6f00300aa207c5fc81100108b317c0fc8afffff35c0035fd6')
    acquire_release = bytes.fromhex('5f2403d5900000d010427c39700000342000e0f8c0035fd6f00300aa20fc5fc81100108b31fc0fc8afffff35c0035fd6')
    if len(data) != 48 or not any(data[:4] == t[:4] and data[12:] == t[12:] for t in (template, acquire_release)):
        return None
    a,b = struct.unpack_from('<II', data,4)
    assert a & 0x9f00001f == 0x90000010 and b & 0xffc003ff == 0x39400210
    refs=dict(byte_references(address,data))
    assert set(refs)=={2}
    byte=refs[2]
    obj=ELFFile(io.BytesIO(im[0]))
    bss=obj.get_section_by_name('.bss')
    assert bss['sh_type']=='SHT_NOBITS' and bss['sh_addr']<=byte<bss['sh_addr']+bss['sh_size']
    # The feature byte is written by the first .init_array constructor. This
    # constructor is then checked recursively, including getauxval and all
    # fallback string/import operands; zero BSS alone would not prove identity.
    init=obj.get_section_by_name('.init_array')
    constructor=struct.unpack_from('<Q',init.data())[0]
    assert fdes[constructor]==152
    stores=dict(byte_references(constructor,im[4](constructor,152)))
    assert stores=={8:byte,27:byte,34:byte}, ('atomic feature writers',stores)
    return byte,constructor


def check(old_path, new_path, roots):
    old, syms, old_fdes = image(old_path)
    new, new_syms, new_fdes = image(new_path)
    visited = set()
    feature_pairs = set()
    atomic_checks = []
    def visit(a, b):
        if (a, b) in visited:
            return
        visited.add((a, b))
        x, y = imported(old, a), imported(new, b)
        if x or y:
            assert x == y, ('import', hex(a), hex(b), x, y)
            return
        assert a in old_fdes and b in new_fdes, ('no function boundary', hex(a), hex(b))
        size = old_fdes[a]
        assert size == new_fdes[b], ('function size', hex(a), hex(b))
        left, right = old[4](a, size), new[4](b, size)
        ll, rr = normalized(left), normalized(right)
        ax,bx=atomic_feature(old,a,left,old_fdes),atomic_feature(new,b,right,new_fdes)
        if ax or bx:
            assert ax and bx
            feature_pairs.add((ax[0],bx[0]))
            visit(ax[1],bx[1])
            atomic_checks.append(dict(old=hex(a),new=hex(b),oldByte=hex(ax[0]),newByte=hex(bx[0]),
                                      oldConstructor=hex(ax[1]),newConstructor=hex(bx[1]),
                                      completeConstructorAndCallsVerified=True))
        byte_left,byte_right=dict(byte_references(a,left)),dict(byte_references(b,right))
        for i in byte_left.keys() & byte_right.keys():
            if (byte_left[i],byte_right[i]) in feature_pairs:
                assert ll[i] & ~0x3ffc00 == rr[i] & ~0x3ffc00
                ll[i] &= ~0x3ffc00
                rr[i] &= ~0x3ffc00
        strings_left = dict(code_with_strings(old, a, left))
        strings_right = dict(code_with_strings(new, b, right))
        for i in strings_left.keys() & strings_right.keys():
            if strings_left[i] == strings_right[i]:
                ll[i] &= ~0x3ffc00
                rr[i] &= ~0x3ffc00
        got_left, got_right = dict(got_references(old, a, left)), dict(got_references(new, b, right))
        for i in got_left.keys() & got_right.keys():
            if got_left[i] == got_right[i]:
                ll[i] &= ~0x3ffc00
                rr[i] &= ~0x3ffc00
        assert ll == rr, ('instructions', hex(a), hex(b))
        for i in range(0, size, 4):
            u, v = (struct.unpack_from('<I', data, i)[0] for data in (left, right))
            if u & 0x7c000000 == 0x14000000:
                aa,bb=a+i+signed(u & 0x3ffffff,26)*4,b+i+signed(v & 0x3ffffff,26)*4
            elif u & 0xff000010 == 0x54000000 or u & 0x7e000000 == 0x34000000:
                aa,bb=a+i+signed((u>>5)&0x7ffff,19)*4,b+i+signed((v>>5)&0x7ffff,19)*4
            elif u & 0x7e000000 == 0x36000000:
                aa,bb=a+i+signed((u>>5)&0x3fff,14)*4,b+i+signed((v>>5)&0x3fff,14)*4
            else:
                continue
            if a <= aa < a+size:
                assert aa-a == bb-b, ('local branch', hex(a+i))
            else:
                visit(aa, bb)
    for a, b in roots:
        visit(a, b)
    return dict(oldBuildId=old[1], newBuildId=new[1], checkedFunctionsAndImports=len(visited),
                directCallTargetsVerified=True, atomicFeatureChecks=atomic_checks, runtimeTested=False)


def self_test():
    import tempfile
    old=E/'leica-moment-nezha28/phone-integration/target-libmialgoengine.so'
    target=E/'install-20261015/os4020-pudding/odm/lib64/libmialgoengine.so'
    roots=[(0x1ca8c0,0x1ca770)]
    result=check(old,target,roots)
    assert result['atomicFeatureChecks']
    obj=ELFFile(io.BytesIO(target.read_bytes()))
    def offset(va):
        seg=next(s for s in obj.iter_segments() if s['p_type']=='PT_LOAD' and s['p_vaddr']<=va<s['p_vaddr']+s['p_filesz'])
        return seg['p_offset']+va-seg['p_vaddr']
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'wrong-feature.so'
        # Correct atomic instruction pointed at an unrelated BSS byte must fail;
        # a changed initializer branch must fail even with the right byte target.
        for va,mask in [(0x1ca778,1<<10),(0x1ca3b0+0x14,1<<5)]:
            data=bytearray(target.read_bytes());at=offset(va)
            struct.pack_into('<I',data,at,struct.unpack_from('<I',data,at)[0]^mask)
            path.write_bytes(data)
            try:
                check(old,path,roots)
            except AssertionError:
                pass
            else:
                raise AssertionError(('invalid atomic feature accepted',hex(va)))
    print('atomic feature positive and two negative checks passed')


if __name__ == '__main__':
    import sys
    if '--self-test' in sys.argv:
        self_test()
        raise SystemExit(0)
    bundle = E/'install-20261015/os4020-pandora'
    rows = json.loads((bundle/'adapted/engine-addresses.json').read_text())['addresses']
    roots = [(int(a, 16), int(row['new'], 16)) for a, row in rows.items() if 'bytes' in row]
    result = check(E/'leica-moment-nezha28/phone-integration/target-libmialgoengine.so',
                   bundle/'odm/lib64/libmialgoengine.so', roots)
    (bundle/'adapted/engine-call-targets.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))
