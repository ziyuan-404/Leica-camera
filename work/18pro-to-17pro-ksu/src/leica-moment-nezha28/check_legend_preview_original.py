#!/usr/bin/env python3
"""Verify actual source entry/vtable/PLT and V2 stub. No native execution."""
import hashlib
import json
import re
import struct
from pathlib import Path
from check_snapshot_request_abi import ROOT, elf_loads_and_id


def relocation_rows(blob):
    if blob[:4] != b'APS2':
        assert len(blob) % 24 == 0
        return [struct.unpack_from('<QQq', blob, i) for i in range(0,len(blob),24)]
    cursor = 4
    def sleb():
        nonlocal cursor
        value = shift = 0
        while True:
            byte = blob[cursor]; cursor += 1
            value |= (byte & 127) << shift; shift += 7
            if not byte & 128:
                return value-(1 << shift) if byte & 64 else value
            assert shift <= 70
    count, offset = sleb(), sleb()
    assert 0 <= count <= 1000000
    rows = []; addend = 0
    while len(rows) < count:
        size, flags = sleb(), sleb()
        assert 0 < size <= count-len(rows) and not flags & ~15
        delta = sleb() if flags & 2 else None
        info = sleb() if flags & 1 else None
        add_delta = sleb() if flags & 8 and flags & 4 else None
        for _ in range(size):
            offset += delta if delta is not None else sleb()
            actual_info = info if info is not None else sleb()
            if flags & 8:
                addend += add_delta if add_delta is not None else sleb()
            else:
                addend = 0
            rows.append((offset, actual_info, addend))
    assert cursor == len(blob)
    return rows


def elf(path):
    data = path.read_bytes()
    loads, bid = elf_loads_and_id(data)
    h = struct.unpack_from('<16sHHIQQQIHHHHHH', data)
    sections = [struct.unpack_from('<IIQQQQIIQQ', data, h[6] + i * h[11]) for i in range(h[12])]
    names = sections[h[13]]
    text = data[names[4]:names[4]+names[5]]
    named = {text[s[0]:text.index(0, s[0])].decode(): s for s in sections}
    symbols = named['.dynsym']
    strings = sections[symbols[6]]
    strtab = data[strings[4]:strings[4]+strings[5]]
    syms = []
    for pos in range(symbols[4], symbols[4]+symbols[5], symbols[9]):
        sym = struct.unpack_from('<IBBHQQ', data, pos)
        syms.append((strtab[sym[0]:strtab.index(0, sym[0])].decode(), sym[4]))
    relocs = {}
    for name in ['.rela.dyn', '.rela.plt']:
        section = named[name]
        for target, info, addend in relocation_rows(data[section[4]:section[4]+section[5]]):
            relocs[target] = dict(type=info & 0xffffffff, symbol=syms[info >> 32][0], value=syms[info >> 32][1], addend=addend)
    def read(va, size):
        off = next(o + va-v for o, v, z in loads if v <= va and va+size <= v+z)
        return data[off:off+size]
    return data, bid, syms, relocs, read


def main():
    source = ROOT/'src/leica-moment-nezha28/observe_legend_preview_original_trial.js'
    text = source.read_text()
    spec = json.loads(re.search(r'const legendPreviewSpec = (\{.*?\n\});', text, re.S).group(1))
    path = ROOT/'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
    data, bid, syms, relocs, read = elf(path)
    assert hashlib.sha256(data).hexdigest() == spec['sha256'] and bid == spec['buildId']
    symbols = dict(syms)
    names = {'enabled':'_ZN19MiLeicaFilterPlugin9isEnabledE9MiaParams',
             'v1':'_ZN19MiLeicaFilterPlugin14processRequestEP18ProcessRequestInfo',
             'candy':'_ZN19MiLeicaFilterPlugin12candyProcessEPN12videoprocess16FilterFrameParamES2_NS0_11VideoFormatEP11param_lut_tP21param_shading_float_t'}
    for entry in spec['entries']:
        assert symbols[names[entry['kind']]] == entry['va']
        assert read(entry['va'], 16).hex() == entry['head']
        assert read(entry['va'], 4).hex() == '3f2303d5'  # original PACIASP whole-entry
    assert spec['vptr'] == 0x208b8 and symbols['_ZTV19MiLeicaFilterPlugin']+16 == spec['vptr']
    for slot, name in [(0x28,names['v1']),(0x30,'_ZN19MiLeicaFilterPlugin14processRequestEP20ProcessRequestInfoV2'),(0x60,names['enabled'])]:
        row = relocs[spec['vptr']+slot]
        assert row['type'] == 257 and row['symbol'] == name and row['value'] == symbols[name] and row['addend'] == 0
    creator = '_ZN16ProcessorCreator12createFilterEN12videoprocess11VideoFormatEb'
    assert relocs[spec['createFilterGot']]['type'] == 1026 and relocs[spec['createFilterGot']]['symbol'] == creator
    assert read(0x1ef20,16).hex() == '100000d0116e47f910623b9120021fd6'
    # The genuine processing implementation calls candyProcess through this exact PLT/GOT.
    assert read(0xe400,4).hex() == '8e430094'
    assert relocs[0x20fe0]['symbol'] == names['candy'] and relocs[0x20fe0]['value'] == 0x10180
    # Source initialize explicitly labels0 as OfflineSnapshot and1 as RealTimePreview.
    assert read(0xc690,4).hex() == '284440b9' and read(0xc6a8,4).hex() == '08d000b9'
    assert read(0xc69c,4).hex() == '1f050071' and read(0xc6b4,4).hex() == '40010054'
    assert read(0x5c33,16) == b'OfflineSnapshot\0' and read(0x6dc7,16) == b'RealTimePreview\0'
    assert read(0xdc04,4).hex() == '40018052' and read(0xdc0c,4).hex() == '20018052'
    v2 = spec['v2']; stub = read(v2['va'], v2['size']); h = 0x811c9dc5
    for byte in stub:
        h = ((h ^ byte)*0x1000193) & 0xffffffff
    assert h == v2['hash'] and read(v2['tailVa'],24).hex() == v2['tail']
    allowed = {0x1edb8,0x1edd0,0x1ede8,0x1ee00,0x1ee18}
    calls = []
    for i in range(0,len(stub),4):
        word = struct.unpack_from('<I',stub,i)[0]
        assert word & 0xfffffc1f != 0xd63f0000  # no indirect processing call
        if word & 0xfc000000 == 0x94000000:
            offset = word & 0x3ffffff
            if offset & 0x2000000: offset -= 0x4000000
            target = v2['va']+i+offset*4
            assert target in allowed
            calls.append(hex(target))
    assert read(v2['tailVa'],4).hex() == 'e0031f2a' and read(v2['tailVa']+20,4).hex() == 'c0035fd6'
    algo = ROOT/'src/nezha28-native/odm/lib64/libMiPhotoFilter.so'
    adata, abid, asyms, _, _ = elf(algo)
    assert hashlib.sha256(adata).hexdigest() == spec['algorithm']['sha256'] and abid == spec['algorithm']['buildId']
    assert dict(asyms)[creator] == spec['algorithm']['createFilter']
    result = dict(passed=True, offlineOnly=True, nativeExecuted=False, entries=spec['entries'],
                  pluginSha256=spec['sha256'], algorithmSha256=spec['algorithm']['sha256'],
                  sourceModeEnums={'0':'OfflineSnapshot','1':'RealTimePreview'},
                  vtableAddressPoint=hex(spec['vptr']), v2LogOnlyCalls=calls, v2ReturnsZero=True,
                  createFilterGot=hex(spec['createFilterGot']), createFilterSymbol=creator,
                  trueV1AndCandyCovered=True, actualPreviewProcessingProven=False,
                  candidateSha256=hashlib.sha256(source.read_bytes()).hexdigest())
    target = ROOT/'evidence/leica-moment-nezha28/preview-original-elf-check.json'
    target.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
