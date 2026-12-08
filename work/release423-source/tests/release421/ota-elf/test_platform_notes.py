"""Check Build-ID-only admission through the actual platform selector."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from generate import BASE, STOCK, TASK, WORK


PROFILE = 'pandora-os4060'
PLATFORM = TASK.parent / 'installer/platform.sh'
STOCK_ROOT = WORK / STOCK[PROFILE]
LEAF, PIN = next(iter(json.loads((TASK / 'historical-proofs.json').read_text())[PROFILE].items()))
CONFIG = 'mi_tuning/default.bin'

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    odm = root / 'odm'
    module = root / 'module'
    profile = module / 'profiles' / PROFILE
    profile.mkdir(parents=True)
    (module / '.stock-odm-view').symlink_to(odm, target_is_directory=True)
    shutil.copy2(TASK / 'stock-native-notes.sh', module)
    shutil.copy2(TASK / 'profiles' / PROFILE / 'stock-native-notes.sha256', profile)
    stock_profile = BASE / 'profiles' / PROFILE
    shutil.copy2(stock_profile / 'core.sha256', profile)
    for group, prefix in [('native', ''), ('config', 'etc/camera/')]:
        source = stock_profile / f'stock-{group}.sha256'
        shutil.copy2(source, profile)
        for line in source.read_text().splitlines():
            _, relative = line.split()
            fixture = odm / (prefix + relative)
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.symlink_to(STOCK_ROOT / (prefix + relative))

    leaf = odm / LEAF
    original = leaf.read_bytes()
    leaf.unlink()
    offset = PIN['offset']
    changed = original[:offset] + bytes(range(16)) + original[offset + 16:]
    leaf.write_bytes(changed)

    def check(expected_exit, expected_report):
        result = subprocess.run([
            '/bin/sh', '-c',
            '''
            sha256sum() { LC_ALL=C shasum -a 256 "$@"; }
            getprop() { printf '\n'; }
            mount() { [ "$*" = "--bind /odm $MODDIR/.stock-odm-view" ]; }
            umount() { [ "$1" = "$MODDIR/.stock-odm-view" ]; }
            rmdir() { [ "$1" = "$MODDIR/.stock-odm-view" ]; }
            MODDIR=$1
            . "$2"
            camera_abi_supported
            ''',
            'test-platform-notes', module, PLATFORM,
        ], capture_output=True, text=True)
        report = (module / 'compatibility.log').read_text()
        if result.returncode != expected_exit or any(line not in report for line in expected_report):
            raise AssertionError((result, report[-3000:]))

    check(0, [f'PROFILE: {PROFILE}', f'MATCH: GNU Build ID only {LEAF}', 'RESULT: compatible'])
    program_table = struct.unpack_from('<Q', changed, 32)[0]
    entry_size, entry_count = struct.unpack_from('<HH', changed, 54)
    for i in range(entry_count):
        kind, flags, text_offset = struct.unpack_from('<IIQ', changed, program_table + i * entry_size)
        if kind == 1 and flags & 1:
            break
    else:
        raise AssertionError('missing executable ELF segment')
    edited = bytearray(changed)
    edited[text_offset] ^= 1
    leaf.write_bytes(edited)
    check(1, [f'DIFF native {LEAF}', 'RESULT: camera-abi'])
    leaf.write_bytes(changed)
    config = odm / 'etc/camera' / CONFIG
    original_config = config.read_bytes()
    config.unlink()
    config.write_bytes(original_config + b'\0')
    check(1, [f'MATCH: GNU Build ID only {LEAF}', f'DIFF config {CONFIG}', 'RESULT: camera-abi'])

print('PASS full selector accepts a Build-ID-only OTA and rejects other ELF or config changes')
