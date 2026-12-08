#!/usr/bin/env python3
"""Read-only comparison of saved M9 originals; never rewrites image metadata."""
import hashlib
import json
import struct
import sys
from pathlib import Path
from inspect_official_awb_tuning import wire


def icc(data):
    if data[:2] != b'\xff\xd8':
        raise ValueError('Not JPEG')
    pos, chunks, total = 2, {}, None
    while pos < len(data):
        if data[pos] != 255:
            raise ValueError('Invalid JPEG marker')
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos == len(data):
            raise ValueError('Truncated marker')
        marker = data[pos]
        pos += 1
        if marker in (0xda, 0xd9):
            break
        if marker == 1 or 0xd0 <= marker <= 0xd7:
            continue
        if pos + 2 > len(data):
            raise ValueError('Truncated segment')
        size = int.from_bytes(data[pos:pos + 2], 'big')
        if size < 2 or pos + size > len(data):
            raise ValueError('Invalid segment length')
        body = data[pos + 2:pos + size]
        pos += size
        if marker == 0xe2 and body.startswith(b'ICC_PROFILE\0'):
            if len(body) < 14:
                raise ValueError('Truncated ICC header')
            index, count = body[12:14]
            if not 1 <= index <= count or index in chunks or total not in (None, count):
                raise ValueError('Invalid ICC sequence')
            total, chunks[index] = count, body[14:]
    if total is None or len(chunks) != total:
        raise ValueError('Missing ICC chunks')
    return b''.join(chunks[i] for i in range(1, total + 1))


def summarize(path):
    data = path.read_bytes()
    metadata = json.loads(path.with_suffix(path.suffix + '.metadata.json').read_text())
    items = {i['name']: i for i in metadata['items']}
    meta = items['Legend.M9.meta']
    if meta['OffsetType'] != 'EOF':
        raise ValueError('Unexpected metadata offset')
    start = len(data) - int(meta['Offset'])
    size = int(meta['length'])
    if start < 0 or size < 0 or start + size > len(data):
        raise ValueError('Metadata outside file')
    fields = wire(data[start:start + size])
    gains = wire(fields[3][0])
    f32 = lambda value: struct.unpack('<f', value)[0]
    raw = items['Legend.M9']
    raw_start = len(data) - int(raw['Offset'])
    raw_size = int(raw['length'])
    if raw['OffsetType'] != 'EOF' or not 0 <= raw_start <= raw_start + raw_size <= start:
        raise ValueError('RAW outside file or overlapping metadata')
    return {
        'file': path.name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
        'exif': {k: metadata[k] for k in ('0x110', '0x829a', '0x829d', '0x8827', '0x9204', '0x920a', '0xa403', '0x9999')},
        'iccSha256': hashlib.sha256(icc(data)).hexdigest(),
        'raw': raw, 'jpegAndOtherBytes': len(data) - raw_size - size,
        'legendMetaBytes': size,
        'awbGainRGB': [f32(gains[i][0]) for i in (1, 2, 3)],
        'field18Matrix': list(struct.unpack('<9f', fields[18][0])),
        'unnamedFloatFields': {str(i): f32(fields[i][0]) for i in (4, 5, 19)},
        'hardwareVendorFields': {str(i): fields.get(i, [0])[0] for i in range(30, 34)},
        'note': 'Fields 30..33 are front/main/ultra/tele vendor IDs, not sensor modes. Unknown fields remain unnamed. Cross-sensor gains must not be copied as a correction.',
    }


def check():
    body = b'ICC_PROFILE\0\x01\x01test'
    sample = b'\xff\xd8\xff\xe2' + struct.pack('>H', len(body) + 2) + body + b'\xff\xda'
    assert icc(sample) == b'test'
    for bad in (sample[:8], sample.replace(b'\x01\x01test', b'\x02\x02test'), b'bad'):
        try:
            icc(bad)
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed ICC accepted')
    assert wire(bytes.fromhex('0d0000803f')) == {1: [struct.pack('<f', 1)]}


if __name__ == '__main__':
    check()
    if len(sys.argv) == 1:
        print('JPEG ICC bounds and protobuf check passed')
    else:
        print(json.dumps([summarize(Path(p)) for p in sys.argv[1:]], indent=2))
