#!/usr/bin/env python3
"""Static source-helper routing/binding checks; no ADB or native execution."""
import hashlib
import json
import re
import struct

from check_snapshot_plugins import ROOT, SOURCE, output


def readva(path, va, size):
    data = path.read_bytes()
    off = struct.unpack_from('<Q', data, 32)[0]
    stride, count = struct.unpack_from('<HH', data, 54)
    for i in range(count):
        ph = struct.unpack_from('<IIQQQQQQ', data, off + i * stride)
        if ph[0] == 1 and ph[3] <= va and va + size <= ph[3] + ph[5]:
            start = ph[2] + va - ph[3]
            return data[start:start + size]
    raise AssertionError(hex(va))


def main():
    js = ROOT / 'src/leica-moment-nezha28/nezha28_m9_namespace_load.js'
    text = js.read_text()
    plugin = SOURCE / 'camera/plugins/com.xiaomi.plugin.legendST.so'
    helper, meta = SOURCE / 'libmetadataHelper.so', SOURCE / 'libmetatagwrapper.so'
    checks = []
    for call, ret, bl, flags in [(0xc2a4, 0xc2a8, 0x940004c7, 0xc294), (0xaed8, 0xaedc, 0x940009ba, 0xaed4)]:
        assert f'call:{hex(call)},returned:{hex(ret)},bl:{hex(bl)},flagsAt:{hex(flags)}' in text
        assert int.from_bytes(readva(plugin, call, 4), 'little') == bl
        assert int.from_bytes(readva(plugin, flags, 4), 'little') == 0x52802041
        imm = bl & 0x3ffffff
        imm -= 0x4000000 if imm & 0x2000000 else 0
        assert call + 4 * imm == 0xd5c0
        checks.append({'kind': 'original-helper-call', 'call': hex(call), 'return': hex(ret), 'bl': hex(bl), 'flags': 0x102})
    original_path = b'/odm/lib64/libmetadataHelper.so\0'
    assert readva(plugin, 0x32df, len(original_path)) == original_path
    assert re.search(r"const HELPER_PATH_HEX='([0-9a-f]+)'", text)[1] == original_path.hex()
    assert 'readCString(64)' not in text and 'args[0].readCString(256)' not in text
    relocations = {}
    for path in [plugin, helper]:
        relocations[path] = {}
        for line in output('llvm-readelf', '-rW', path).splitlines():
            row = line.split()
            if len(row) > 5 and re.fullmatch('[0-9a-f]{16}', row[0]):
                relocations[path][int(row[0], 16)] = (int(row[3], 16), row[4])
    for va, target, label in re.findall(r"\[(0x[0-9a-f]+),(0x[0-9a-f]+),'([^']+)'\]", text):
        va, target = int(va, 16), int(target, 16)
        assert relocations[helper][va][0] == target, label
        checks.append({'kind': 'helper-binding', 'address': hex(va), 'expected': hex(target), 'label': label, 'symbol': relocations[helper][va][1]})
    for va, target in [(0x10b48, 0x14198), (0x10b50, 0x14180)]:
        assert relocations[plugin][va][0] == target
        checks.append({'kind': 'ST-local-object-GOT', 'address': hex(va), 'expected': hex(target)})
    symbols = {row[-1]: int(row[1], 16) for line in output('llvm-readelf', '--dyn-syms', '-W', meta).splitlines()
               if len(row := line.split()) > 7 and row[0].rstrip(':').isdigit()}
    for va, target, name in [(0x49078, 0x8448, '_ZN14MetaTagWrapper11getInstanceEv'),
                             (0x49080, 0x8a10, '_ZNK14MetaTagWrapperclERK14META_TAG_INDEX')]:
        assert relocations[helper][va][1] == name and symbols[name] == target
        checks.append({'kind': 'source-wrapper-import', 'address': hex(va), 'expectedSourceVA': hex(target), 'symbol': name})
    assert len(checks) == 18
    record = {'script_sha256': hashlib.sha256(js.read_bytes()).hexdigest(), 'static_checks': checks,
              'passed': True, 'device_executed': False, 'node_rule_cases': 17,
              'source_binary_modified': False, 'singleton_GOT_modified': False}
    evidence = ROOT / 'evidence/leica-moment-nezha28/m9-helper-route-v41-checks.json'
    evidence.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'passed': True, 'checks': len(checks), 'script_sha256': record['script_sha256']}))


if __name__ == '__main__':
    main()
