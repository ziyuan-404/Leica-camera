#!/usr/bin/env python3
"""Read-only original protobuf descriptors and length-prefixed mi_tuning bins."""
import hashlib
import json
import struct
from check_real_cct_videoexif import ROOT, read_va, elf_loads_and_id
from check_customizer_abi import symbols_and_needed


def wire(data):
    def varint(pos):
        value = 0
        for i in range(10):
            if pos >= len(data):
                raise ValueError('Truncated varint')
            b = data[pos]
            pos += 1
            if i == 9 and b > 1:
                raise ValueError('Varint overflow')
            value |= (b & 127) << (7 * i)
            if b < 128:
                return value, pos
        raise ValueError('Varint overflow')
    fields, pos = {}, 0
    while pos < len(data):
        key, pos = varint(pos)
        number, kind = key >> 3, key & 7
        if not 0 < number < 1 << 29:
            raise ValueError('Invalid field number')
        if kind == 0:
            value, pos = varint(pos)
        else:
            if kind == 2:
                size, pos = varint(pos)
            elif kind in (1, 5):
                size = 8 if kind == 1 else 4
            else:
                raise ValueError('Unsupported wire type')
            if size > len(data) - pos:
                raise ValueError('Truncated field')
            value, pos = data[pos:pos + size], pos + size
        fields.setdefault(number, []).append(value)
    return fields


def descriptors(path):
    data = path.read_bytes()
    loads, _ = elf_loads_and_id(data)
    symbols, _, _ = symbols_and_needed(data)
    result = {}
    for name, va in symbols.items():
        if not name.startswith('descriptor_table_'):
            continue
        _, size, address = struct.unpack('<IIQ', read_va(data, loads, va, 16))
        if not 0 < size < 1 << 20:
            raise ValueError('Descriptor size')
        desc = wire(read_va(data, loads, address, size))
        result[desc[1][0].decode()] = desc
    return result


def tuning_records(path):
    data, pos = path.read_bytes(), 0
    def size():
        nonlocal pos
        if len(data) - pos < 4:
            raise ValueError('Truncated length')
        n = struct.unpack_from('<I', data, pos)[0]
        pos += 4
        return n
    def blob():
        nonlocal pos
        n = size()
        if n > len(data) - pos:
            raise ValueError('Truncated record')
        value, pos = data[pos:pos + n], pos + n
        return value
    count = size()
    if count > 100:
        raise ValueError('Version count')
    versions = [wire(blob()) for _ in range(count)]
    records = []
    while pos < len(data):
        label_offset = pos
        label = wire(blob())
        payload = blob()
        records.append((label_offset, label, payload))
    return versions, records


def main():
    # Fixed wire vectors include repeated fields, ten-byte uint64, and rejects.
    assert wire(bytes.fromhex('080108021203616263')) == {1: [1, 2], 2: [b'abc']}
    assert wire(bytes.fromhex('08ffffffffffffffffff01')) == {1: [(1 << 64) - 1]}
    for bad in ('00', '08', '120361', '08ffffffffffffffffff02', '0b'):
        try:
            wire(bytes.fromhex(bad))
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed wire accepted ' + bad)
    base = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
    lib = base / 'official-strategy-source/odm/lib64/libmituning_datacenter_base.so'
    assert hashlib.sha256(lib.read_bytes()).hexdigest() == '43461244ae4e2ae9a1ce1727cc2cfcdf4f71bda9b08d26d8f49c49055a54ead6'
    schemas = descriptors(lib)
    enums = {}
    for desc in schemas.values():
        for raw in desc.get(5, []):
            enum = wire(raw)
            enums[enum[1][0].decode()] = {wire(v)[2][0]: wire(v)[1][0].decode() for v in enum.get(2, [])}
    target_lib = base / 'target-awb-20261008/libmituning_datacenter_base.so'
    assert hashlib.sha256(target_lib.read_bytes()).hexdigest() == 'b5ecce56c90519d534b44f7e91d965944014e01afa61c3ab236a5d79a63271a4'
    target_enums = {}
    for desc in descriptors(target_lib).values():
        for raw in desc.get(5, []):
            enum = wire(raw)
            target_enums[enum[1][0].decode()] = {wire(v)[2][0]: wire(v)[1][0].decode() for v in enum.get(2, [])}
    assert enums == target_enums, 'Source/target tuning label meanings differ'
    directories = {'source': base / 'official-strategy-source/odm/etc/camera/mi_tuning',
                   'target': base / 'target-awb-20261008/mi_tuning'}
    files = {}
    for origin, directory in directories.items():
        for path in sorted(directory.glob('*.bin')):
            versions, records = tuning_records(path)
            files[origin + '/' + path.name] = {
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'versions': [{str(k): [v.decode() for v in values] for k, values in row.items()} for row in versions],
                'records': [{'offset': offset, 'label': label, 'bytes': len(payload),
                             'sha256': hashlib.sha256(payload).hexdigest()} for offset, label, payload in records],
            }
    out = base / 'official-mi-tuning-inventory.json'
    out.write_text(json.dumps({'offlineOnly': True, 'modified': False,
                              'sourceTargetLabelEnumsEqual': True,
                              'targetSchemaSha256': hashlib.sha256(target_lib.read_bytes()).hexdigest(),
                              'enums': enums, 'files': files}, indent=2) + '\n')
    print(json.dumps({'passed': True, 'wireCases': 7, 'files': len(files), 'enums': list(enums), 'output': str(out)}))


if __name__ == '__main__':
    main()
