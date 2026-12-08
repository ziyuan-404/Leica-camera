"""Exercise the production shell verifier on official and modified ELF fixtures."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from generate import STOCK, TASK, WORK


def verify(candidate, relative, manifest, expected):
    result = subprocess.run([
        '/bin/sh', '-c',
        '''
        sha256sum() { LC_ALL=C shasum -a 256 "$@"; }
        . "$1"
        camera_native_note_match "$2" "$3" "$4"
        ''',
        'test-native-notes', TASK / 'stock-native-notes.sh', candidate, relative, manifest,
    ], capture_output=True, text=True)
    if result.returncode != (0 if expected else 1) or result.stderr:
        raise AssertionError((candidate, relative, manifest, expected, result))


def first_executable_offset(data):
    table = struct.unpack_from('<Q', data, 32)[0]
    size, count = struct.unpack_from('<HH', data, 54)
    for i in range(count):
        kind, flags, offset, _, _, size_in_file, _, _ = struct.unpack_from(
            '<IIQQQQQQ', data, table + i * size
        )
        if kind == 1 and flags & 1 and size_in_file > 16:
            return offset + 8
    raise AssertionError('missing executable ELF segment')


proofs = json.loads((TASK / 'historical-proofs.json').read_text())
assert all(len(proofs[name]) == 10 for name in ('pandora-os4050', 'pandora-os4060'))
assert 'pandora' not in proofs
with tempfile.TemporaryDirectory() as temp:
    sandbox = Path(temp)
    candidate = sandbox / 'camera-test.so'
    for profile, pins in proofs.items():
        manifest = TASK / 'profiles' / profile / 'stock-native-notes.sha256'
        for relative, pin in pins.items():
            historical = WORK / STOCK[pin['historicalAliases'][0]] / relative
            verify(historical, relative, manifest, True)
            data = (WORK / STOCK[profile] / relative).read_bytes()
            offset = pin['offset']
            candidate.write_bytes(data[:offset] + bytes(range(16)) + data[offset + 16:])
            verify(candidate, relative, manifest, True)

    profile = 'pandora-os4060'
    relative, pin = next(iter(proofs[profile].items()))
    manifest = TASK / 'profiles' / profile / 'stock-native-notes.sha256'
    data = (WORK / STOCK[profile] / relative).read_bytes()
    for offset in (first_executable_offset(data), 40, pin['offset'] - 1):
        changed = bytearray(data)
        changed[offset] ^= 1
        candidate.write_bytes(changed)
        verify(candidate, relative, manifest, False)
    candidate.write_bytes(data + b'\0')
    verify(candidate, relative, manifest, False)
    candidate.write_bytes(data)
    verify(candidate, 'lib64/hw/camera.qcom.core.so', manifest, False)
    verify(candidate, relative, sandbox / 'missing', False)
    duplicate = sandbox / 'duplicate.sha256'
    duplicate.write_text(manifest.read_text() * 2)
    verify(candidate, relative, duplicate, False)
    link = sandbox / 'link.so'
    link.symlink_to(candidate)
    verify(link, relative, manifest, False)
print(f"PASS historical and synthetic Build IDs for {sum(map(len, proofs.values()))} pins, guarded negatives")
