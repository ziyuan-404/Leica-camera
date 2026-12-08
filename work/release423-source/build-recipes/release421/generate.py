"""Pin verified Qualcomm libraries whose historical bytes differ only in the GNU Build ID."""
import hashlib
import json
from pathlib import Path
import re
import struct


TASK = Path(__file__).resolve().parent
WORK = TASK.parent.parent
BASE = WORK / 'm9-v1-cct15-420-20261107/candidate-420/module'
OLD = WORK / 'm10r-asd394-20261104/candidate/module'
FILES = tuple(
    f'lib64/camera/components/com.qti.{name}.so'
    for name in (
        'hwcfg.bps', 'hwcfg.ife', 'hwcfg.ipe', 'hwcfg.mctfe', 'hwcfg.ofe',
        'node.eisv2', 'node.eisv3', 'node.fd', 'node.gme', 'node.muxer',
    )
)
STOCK = {
    'pandora-os4020': '18pro-to-17pro-ksu/evidence/install-20261015/os4020-pandora/odm',
    'pandora-os4050': 'os4050-20261023/pandora/odm',
    'pandora-os4060': 'pandora4060-20261103/stock/odm',
    'popsicle': '18pro-to-17pro-ksu/evidence/install-20261011/device-bundles/popsicle/odm',
    'popsicle-os4020': 'os4040-20261017/firmware/popsicle/odm',
    'popsicle-os4050': 'os4050-20261023/popsicle/odm',
    'popsicle-os4060': 'series4060-20261103/popsicle/stock/odm',
    'pudding': '18pro-to-17pro-ksu/evidence/install-20261011/device-bundles/pudding/odm',
    'pudding-os4020': '18pro-to-17pro-ksu/evidence/install-20261015/os4020-pudding/odm',
    'pudding-os4040': 'os4040-20261017/firmware/pudding/odm',
    'pudding-os4050': 'os4050-20261023/pudding/odm',
    'pudding-os4060': 'series4060-20261103/pudding/stock/odm',
    'myron-os4040': 'release231-20261018/myron/odm',
    'myron-os4050': 'myron4050-20261026/stock/odm',
    'myron-os4060': 'series4060-20261103/myron/stock/odm',
}
NOTE_HEADER = bytes.fromhex('040000001000000003000000474e5500')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def descriptor(data):
    if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', data, 16) != (3, 183):
        raise ValueError('Expected AArch64 ELF64 little-endian shared library')
    program_offset, section_offset = struct.unpack_from('<QQ', data, 32)
    program_size, programs, section_size, sections, names = struct.unpack_from('<HHHHH', data, 54)
    if program_size != 56 or section_size != 64 or not 0 < names < sections:
        raise ValueError('Invalid ELF table layout')
    table = [struct.unpack_from('<IIQQQQIIQQ', data, section_offset + i * section_size)
             for i in range(sections)]
    names_start, names_size = table[names][4:6]
    names = data[names_start:names_start + names_size]
    notes = [row for row in table if names[row[0]:].split(b'\0', 1)[0] == b'.note.gnu.build-id']
    if len(notes) != 1:
        raise ValueError('Expected a unique GNU Build ID note section')
    _, kind, flags, _, note_offset, size, *_ = notes[0]
    if (kind != 7 or flags != 2 or size != 32
            or data[note_offset:note_offset + 16] != NOTE_HEADER):
        raise ValueError('Unexpected GNU Build ID note')
    for index in range(programs):
        kind, _, start, _, _, size, _, _ = struct.unpack_from(
            '<IIQQQQQQ', data, program_offset + index * program_size
        )
        if kind == 4 and start <= note_offset and note_offset + 32 <= start + size <= len(data):
            return note_offset + 16
    raise ValueError('GNU Build ID section is outside the ELF note segment')


def collect():
    rows = {}
    for name, stock_path in STOCK.items():
        stock = WORK / stock_path
        profile = BASE / 'profiles' / name
        if not profile.exists():
            profile = OLD / 'profiles' / name
        if sha((stock / 'lib64/hw/camera.qcom.core.so').read_bytes()) != (profile / 'core.sha256').read_text().strip():
            raise ValueError(f'Stock core identity differs: {name}')
        pins = {path: digest for digest, path in (
            line.split() for line in (profile / 'stock-native.sha256').read_text().splitlines()
        )}
        rows[name] = {}
        for path in FILES:
            data = (stock / path).read_bytes()
            if sha(data) != pins[path]:
                raise ValueError(f'Stock file differs from the recorded fingerprint: {name} {path}')
            offset = descriptor(data)
            rows[name][path] = {
                'buildID': data[offset:offset + 16].hex(),
                'digest': sha(data[:offset] + bytes(16) + data[offset + 16:]),
                'size': len(data),
                'offset': offset,
            }
    return rows


def main():
    rows = collect()
    manifest = {}
    for name, paths in rows.items():
        profile = BASE / 'profiles' / name
        if not profile.is_dir():
            continue
        shared = [*(BASE / 'scripts').glob('*.js'), *BASE.glob('*.sh')]
        script_text = ''.join(script.read_text().lower() for script in (
            *shared, *(profile / 'scripts').glob('*.js')
        ))
        compact_scripts = re.sub(r'\s+', '', script_text)
        pins = []
        proofs = {}
        for path, row in paths.items():
            # Do not normalize any library or known ID referenced by this profile's code.
            if (Path(path).name in script_text or row['buildID'] in compact_scripts):
                raise ValueError(f'Runtime script references guarded leaf {name} {path}')
            aliases = [
                other for other, comparison in rows.items()
                if other.split('-')[0] == name.split('-')[0]
                and comparison[path]['digest'] == row['digest']
                and comparison[path]['buildID'] != row['buildID']
            ]
            if not aliases:
                continue
            pins.append(f"{row['digest']} {row['size']} {row['offset']} 16 {path}\n")
            proofs[path] = {**row, 'historicalAliases': aliases}
        if pins:
            output = TASK / 'profiles' / name / 'stock-native-notes.sha256'
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(''.join(pins))
            manifest[name] = proofs
    (TASK / 'historical-proofs.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Historical Build-ID-only rows:', {name: len(paths) for name, paths in manifest.items()})


if __name__ == '__main__':
    main()
