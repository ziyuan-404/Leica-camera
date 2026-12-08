#!/usr/bin/env python3
"""Check source ELF call sites used by the read-only Y observer; no ADB."""
import hashlib
import json
import re
from pathlib import Path

from check_snapshot_request_abi import ROOT, elf_loads_and_id


def check():
    js = Path(__file__).with_name('observe_filmnoise_y_trial.js').read_text()
    data = (ROOT / 'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so').read_bytes()
    assert hashlib.sha256(data).hexdigest() == '7363b8f61dab02fc38b190dbc127e97565306a79a5b5ad2b0009e226de33cc6b'
    loads, identity = elf_loads_and_id(data)
    assert identity == '5c5b9f75f7d8c7de4fc0b06100e36211'
    assert "id='" + identity + "'" in js

    def at(va, size):
        matches = [(offset, base) for offset, base, length in loads if base <= va and va + size <= base + length]
        assert len(matches) == 1, hex(va)
        offset, base = matches[0]
        return data[offset + va - base:offset + va - base + size]

    guards = re.findall(r"\[(0x[0-9a-f]+),'([0-9a-f]{32})'\]", js)
    assert [int(offset, 16) for offset, _ in guards] == [0x4d78, 0x5090]
    for offset, expected in guards:
        assert at(int(offset, 16), 16).hex() == expected, offset
    # The real V1 keeps request in x20; the format-converted MiImages are
    # sp+0x1a0 / sp+0x130. Monopan return is copied w0 -> w24 before b5090.
    expected = {
        0x46e8: 'f40301aa',
        0x4d60: '811740f9e2830691720d0094a11640f9e2c304916f0d0094',
        0x4d78: '60a240f9c01000b4e1830691e2c30491700d0094f803002ac0000014',
        0x5090: 'a11640f9b30c0094',  # output ImageParams -> original grayImage
        0x50a0: '864a40b9',          # original request word+0x48 read
    }
    for offset, value in expected.items():
        assert at(offset, len(value) // 2).hex() == value, hex(offset)
    assert 'this.context.sp.add(0x1a0)' in js and 'this.context.sp.add(0x130)' in js
    assert 'status:this.context.x24.toInt32()' in js
    assert 'Interceptor.attach(m.base.add(0x4d88)' not in js
    assert 'Interceptor.attach(m.base.add(0x4d8c)' not in js
    return {'passed': True, 'buildId': identity, 'callSites': [hex(int(offset, 16)) for offset, _ in guards],
            'input': 'sp+0x1a0', 'output': 'sp+0x130', 'status': 'w24', 'readOnly': True}


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
