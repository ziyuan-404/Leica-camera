"""Prepare the Xiaomi 17 Pro Max OS4.0.8.0 runtime from matched stock snapshots."""
from copy import copy
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import zipfile

REPO = Path(__file__).resolve().parents[1]
NATIVE_TOOLS = REPO / 'work/18pro-to-17pro-ksu/src/leica-moment-nezha28'
sys.path.insert(0, str(NATIVE_TOOLS))
from audit_series_engine import normalized
from audit_series_pruner import audit as audit_pruner
from check_legend_preview_original import elf
from port_legend_tags import Image
from prepare_original_awb_preferences import chunks
from prepare_series_ota_native import chi_query

PROFILE = 'popsicle-os4080'
STOCK = REPO / 'build/448/live/odm'
PREVIOUS = REPO / 'build/448/old/odm'
WORK = REPO / 'build/449'
BASE = REPO / 'dist/Leica-camera-0.448-build448-Compatibility-KernelSU.zip'
CORE = 'lib64/hw/camera.qcom.core.so'
ENGINE = 'lib64/libmialgoengine.so'
CUSTOM = 'lib64/libmialgoengine_custom.so'
CHI = 'lib64/hw/com.qti.chi.override.so'
CAMX_METADATA = 'lib64/libcamxmetadata.so'
TARGET_CORE_SHA = 'effc4d61b7903a5a869b70cd79bbcbfec86a758d02e1307926eef88f85b4cddb'


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def manifest_rows(data):
    return dict(line.split('  ', 1)[::-1] for line in data.decode().splitlines())


def stock_manifest(base, group, root):
    previous = manifest_rows(base[f'stock-{group}.sha256'])
    data = (WORK / f'actual-stock-{group}').read_bytes()
    target = manifest_rows(data)
    need(previous.keys() == target.keys(), f'{group} manifest changed scope')
    for name, expected in target.items():
        if expected != previous[name]:
            need(digest((root / name).read_bytes()) == expected, f'Stock firmware differs: {name}')
    return data


def transfer_chi(original, scratch):
    template = scratch / 'ported-4060.so'
    template.write_bytes(original)
    old = Image(PREVIOUS / CHI)
    new = Image(STOCK / CHI)
    port = Image(template)
    old_info = int(chi_query(PREVIOUS / CHI)['table'], 16)
    info = int(chi_query(STOCK / CHI)['table'], 16)
    need(old_info == info and old.sections(old_info) == new.sections(info),
         'Stock CHI section order, tag descriptors or pointers moved')
    need(old.elf.get_section_by_name('.dynamic').data() == new.elf.get_section_by_name('.dynamic').data(),
         'Stock CHI dynamic entries changed')
    old_section = old.elf.get_section_by_name('.dynamic').header
    new_section = new.elf.get_section_by_name('.dynamic').header
    port_section = port.elf.get_section_by_name('.dynamic').header
    need(all(old_section[k] == new_section[k] for k in ('sh_addr', 'sh_offset', 'sh_size')),
         'Stock CHI dynamic section moved')
    previous_loads = [s for s in old.elf.iter_segments() if s['p_type'] == 'PT_LOAD']
    target_loads = [s for s in new.elf.iter_segments() if s['p_type'] == 'PT_LOAD']
    for key in ('p_vaddr', 'p_offset', 'p_align', 'p_flags'):
        need([s[key] for s in previous_loads] == [s[key] for s in target_loads],
             f'Stock CHI load segments changed {key}')
    previous_port_loads = [i for i,s in enumerate(port.elf.iter_segments()) if s['p_type'] == 'PT_LOAD']
    extra = port.elf.get_segment(previous_port_loads[-1])
    need(len(previous_port_loads) == len(target_loads) + 1
         and extra['p_offset'] >= len(new.data)
         and extra['p_vaddr'] >= max(s['p_vaddr'] + s['p_memsz'] for s in target_loads),
         'Invalid CHI tag extension')
    extra_offset = extra['p_offset']
    result = bytearray(new.data) + bytearray(extra_offset - len(new.data)) + port.data[extra_offset:]
    count = struct.unpack_from('<I', port.read(info, 12), 8)[0]
    need(count == 293 and new.read(info, 8) == port.read(info, 8), 'Unexpected patched CHI table header')
    struct.pack_into('<I', result, new.offset(info) + 8, count)

    # Preserve all new firmware's load segments and native code. Move only the
    # dynamic header and add the old tag extension after the last original load.
    def headers(img):
        size = img.elf['e_phentsize']
        start = img.elf['e_phoff']
        return [(seg, img.data[start+i*size:start+(i+1)*size]) for i,seg in enumerate(img.elf.iter_segments())]

    port_headers = headers(port)
    dynamic = next(raw for seg,raw in port_headers if seg['p_type'] == 'PT_DYNAMIC')
    target_headers = []
    for seg, raw in headers(new):
        if seg['p_type'] == 'PT_NOTE' and seg['p_offset'] == 0x2e0:
            continue
        target_headers.append((seg, dynamic if seg['p_type'] == 'PT_DYNAMIC' else raw))
    last_load = max(i for i,(seg,_) in enumerate(target_headers) if seg['p_type'] == 'PT_LOAD')
    target_headers.insert(last_load + 1, port_headers[previous_port_loads[-1]])
    need(len(target_headers) == new.elf['e_phnum'], 'CHI program header count changed')
    start = new.elf['e_phoff']
    joined = b''.join(raw for _,raw in target_headers)
    result[start:start+len(joined)] = joined
    index = next(i for i,s in enumerate(new.elf.iter_sections()) if s.name == '.dynamic')
    struct.pack_into('<QQQ', result, new.elf['e_shoff']+new.elf['e_shentsize']*index+16,
                     *(port_section[k] for k in ('sh_addr', 'sh_offset', 'sh_size')))
    patched = scratch / 'ported-4080.so'
    patched.write_bytes(result)
    check = Image(patched)
    need(check.elf.get_section_by_name('.text').data() == new.elf.get_section_by_name('.text').data()
         and check.elf.get_section_by_name('.dynamic').data() == port.elf.get_section_by_name('.dynamic').data(),
         'Patched CHI changed executable code or dynamic tag relocations')
    return bytes(result)


def rebuild_tuning(payload, scratch):
    result = io.BytesIO()
    modules = {'lcpref': {22, 23}, 'lcaec': {514, 515, 520, 521, 550, 551}}
    with tarfile.open(fileobj=io.BytesIO(payload)) as archive, tarfile.open(fileobj=result, mode='w') as rebuilt:
        for entry in archive:
            if entry.isdir():
                rebuilt.addfile(entry)
                continue
            need(entry.isfile() and '..' not in Path(entry.name).parts, f'Unexpected tuning entry {entry.name}')
            data = archive.extractfile(entry).read()
            parts = entry.name.split('/')
            if len(parts) == 4 and parts[2] in modules and parts[3].endswith('.bin'):
                folder, name = parts[2:]
                donor = scratch / 'old-tuning.bin'
                donor.write_bytes(data)
                header, current = chunks(STOCK / 'etc/camera/mi_tuning' / name)
                _, previous = chunks(donor)

                def is_policy(label):
                    return label.get(1, [-1])[0] in modules[folder]

                retained = [row for row in current if not is_policy(row[0])]
                policy = [row for row in previous if is_policy(row[0])]
                need(bool(policy), f'Missing existing {folder} strategy for {name}')
                data = header + b''.join(chunk for _, chunk in retained + policy)
                merged = scratch / 'merged-tuning.bin'
                merged.write_bytes(data)
                need(chunks(merged) == (header, retained + policy), f'Rebuilt tuning cannot be parsed: {name}')
            member = copy(entry)
            member.size = len(data)
            rebuilt.addfile(member, io.BytesIO(data))
    return result.getvalue()


class Contract:
    def __init__(self, path):
        self.old = elf(PREVIOUS / path)
        self.new = elf(STOCK / path)
        self.entries = {}

    def bind(self, old, new, size=16, *, same_instructions=True):
        before = self.old[4](old, size)
        after = self.new[4](new, size)
        if same_instructions:
            need(normalized(before) == normalized(after), f'Instruction window moved or changed: {old:#x} -> {new:#x}')
        self.entries[old] = new
        return before.hex(), after.hex()

    def symbol(self, name, old, new):
        need(dict(self.old[2])[name] == old and dict(self.new[2])[name] == new,
             f'Symbol no longer matches contract: {name}')

    def relocation(self, old, new):
        need(self.old[3][old] == self.new[3][new], f'Relocation changed semantics: {old:#x} -> {new:#x}')
        self.entries[old] = new

    def replacements(self):
        spaced = lambda value: bytes.fromhex(value).hex(' ')
        return {
            self.old[1]: self.new[1],
            spaced(self.old[1]): spaced(self.new[1]),
            digest(self.old[0]): digest(self.new[0]),
        }


def bind_metadata():
    metadata = Contract(CAMX_METADATA)
    apis = (
        ('_ZN18ChiMetadataManager8GetInputEPK11ChiMetadatajii', 0x35840, 16),
        ('_ZNK19FrameworkMetaBuffer6GetTagEjR16ChiMetadataEntryij', 0x2e350, 196),
        ('_ZN16NativeMetaBuffer6SetTagEjPKvjji', 0x68df0, 476),
        ('_ZN16NativeMetaBuffer4CopyEP11ChiMetadatajii', 0x676c0, 3684),
        ('_ZNK16NativeMetaBuffer6GetTagEjR16ChiMetadataEntryij', 0x6cd20, 780),
        ('_ZN16NativeMetaBuffer9DeleteTagEji', 0x6c9e0, 16),
        ('_ZN16NativeMetaBufferD1Ev', 0x63fa0, 16),
        ('_ZN16NativeMetaBuffer5ResetEv', 0x643d0, 16),
        ('_ZN16NativeMetaBuffer16ReleaseReferenceEji', 0x71850, 16),
        ('_ZN16MetaDataInfoUtil19GetUniqueIndexByTagEj', 0x35050, 8),
        ('_ZN16MetaDataInfoUtil25GetTotalMetadataTagsCountEv', 0x352e0, 8),
        ('_ZN12MetadataUtil13GetTagByIndexEj', 0x4d900, 416),
        ('_ZN12MetadataUtil14GetSectionNameEj', 0x50650, 64),
        ('_ZN12MetadataUtil10GetTagNameEj', 0x50690, 120),
        ('_ZN16MetaDataInfoUtil12GetTypeByTagEj', 0x35070, 456),
    )
    for symbol, address, size in apis:
        metadata.symbol(symbol, address, address)
        old_head, new_head = metadata.bind(address, address, size)
        need(old_head[:32] == new_head[:32], f'Metadata entry instructions changed: {symbol}')
    metadata.symbol('_ZTV19FrameworkMetaBuffer', 0x78008, 0x78008)
    metadata.symbol('_ZTV16NativeMetaBuffer', 0x784e0, 0x784e0)
    for offset in (0x78020, 0x784f8, 0x78548, 0x78560, 0x785a0):
        metadata.relocation(offset, offset)
    return metadata


def rebind_scripts(files):
    core = Contract(CORE)
    engine = Contract(ENGINE)
    custom = Contract(CUSTOM)
    metadata = bind_metadata()
    core_symbols = (
        ('_ZN4CamX17TuningDataManagerC1Ev', 0x15f53d0, 0x15f69e0),
        ('_ZN4CamX17SensorHwInterface11GetInstanceEv', 0x1318850, 0x1319e60),
        ('_ZN4CamX17SensorHwInterface20GetTuningDataManagerEj', 0x1319d10, 0x131b320),
        ('_ZNK4CamX17SensorHwInterface24GetImageSensorModuleDataEj', 0x131a2f0, 0x131b900),
        ('_ZN4CamX17TuningDataManager12GetChromatixEv', 0x15f5570, 0x15f6b80),
        ('_ZN4CamX17TuningDataManager13GetModuleNameEv', 0x15f5ab0, 0x15f70c0),
    )
    for symbol, old, new in core_symbols:
        core.symbol(symbol, old, new)
        core.bind(old, new, 8 if old in (0x15f53d0, 0x15f5ab0) else 16)
    for old, new, size in (
        (0x15f53d4, 0x15f69e4, 8), (0x1597900, 0x1598f10, 180),
        (0x159a260, 0x159b870, 572), (0x155c890, 0x155dea0, 16),
        (0x1438290, 0x14398a0, 16), (0x158ada0, 0x158c3b0, 16),
        (0x42d2d0, 0x42d2d0, 16), (0x41c420, 0x41c420, 16),
        (0x42d31c, 0x42d31c, 20), (0x41c4a0, 0x41c4a0, 16),
        (0xaf4358, 0xaf4358, 8), (0x355a50, 0x355a50, 16),
        (0x37e1c0, 0x37e1c0, 16), (0x3f1330, 0x3f1330, 16), (0x3efab0, 0x3efab0, 16),
    ):
        core.bind(old, new, size)
    core.relocation(0x16969d8, 0x16969d8)
    old_query, new_query = core.bind(0x351870, 0x351870)
    # The wrapper still sets w3=1, then branches to the same tag resolver.
    core.bind(0x1602a10, 0x1604020, 16)
    for old, new, size in (
        (0xb9a10, 0xf10e0, 16), (0x124c60, 0xd80b0, 16),
        (0x1af250, 0x9f960, 16), (0xc0800, 0xf7f20, 376),
        (0xc0980, 0xf80a0, 104), (0x1039d0, 0x13a820, 1928),
        (0xb9960, 0xf1030, 148), (0x7924c, 0x1b3dbc, 16),
        (0x7926c, 0x1b3ddc, 16),
        (0x79270, 0x1b3de0, 16), (0x1271f0, 0xda640, 16),
        (0x654a0, 0xb2be0, 152), (0x77e70, 0xf7e70, 176),
        (0xbf4d0, 0xf6b40, 16), (0xbf4d4, 0xf6b44, 16),
    ):
        engine.bind(old, new, size)
    engine.relocation(0x1d7958, 0x1d7a00)
    # Identical atomic add implementation except for the CPU feature flag relocation.
    old_retain, new_retain = engine.bind(0x1ca370, 0x1ca8c0, same_instructions=False)
    old_atomic = normalized(engine.old[4](0x1ca370, 48))
    new_atomic = normalized(engine.new[4](0x1ca8c0, 48))
    need([i for i, (a,b) in enumerate(zip(old_atomic, new_atomic)) if a != b] == [2]
         and (old_atomic[2] ^ new_atomic[2]) == 0x1000, 'Atomic retain changed outside feature-byte access')
    prev_final = audit_pruner(PREVIOUS / CUSTOM)
    new_final = audit_pruner(STOCK / CUSTOM)
    for key in ('final','vtable','addressPoint','slot','vtableGot'):
        custom.entries[int(prev_final[key],16)] = int(new_final[key],16)
    custom.entries[int(prev_final['factoryWindow'],16)] = int(new_final['factoryWindow'],16)
    need(prev_final['finalSymbol'] == new_final['finalSymbol'] and prev_final['finalHead'] == new_final['finalHead'],
         'Pruner virtual method ABI changed')

    def edits(contract, keys):
        return {f'{key:#x}': f'{contract.entries[key]:#x}' for key in keys
                if contract.entries[key] != key}

    def replace(text, values):
        pattern = '|'.join(re.escape(old) for old in sorted(values, key=len, reverse=True))
        return re.sub(pattern, lambda match: values[match[0]], text) if pattern else text

    result = {}
    global_ids = core.replacements() | engine.replacements() | custom.replacements()
    for name, data in files.items():
        if not name.startswith('scripts/') or not name.endswith('.js'):
            continue
        content = data.decode()
        terms = dict(global_ids)
        if name == 'scripts/native.js':
            terms.update(edits(core, [0x15f53d4, 0x1318850, 0x1319d10, 0x131a2f0, 0x15f5570, 0x15f5ab0]))
            terms.update(edits(engine, [0x1af250, 0xc0800, 0xc0980, 0x1039d0, 0xb9960, 0x7924c, 0x7926c,
                                         0x79270, 0x1271f0,
                                         0x654a0, 0x1ca370, 0x77e70, 0xbf4d0, 0xbf4d4, 0x1d7958]))
            terms.update(edits(custom, custom.entries))
            terms[old_retain] = new_retain
            terms[prev_final['factoryHead']] = new_final['factoryHead']
            for key,label in ((0xb9a10, 'node'), (0x124c60, 'factory')):
                terms[f'"{label}":{{"va":{key},'] = f'"{label}":{{"va":{engine.entries[key]},'
                need(content.count(f'"{label}":{{"va":{key},') == 1, f'Missing engine {label} guard')
        elif name == 'scripts/field.js':
            terms.update(edits(core, [0x1438290, 0x158ada0, 0x1597900]))
            terms[old_query] = new_query
        elif name == 'scripts/awb-live.js':
            terms.update(edits(core, [0x155c890, 0x159a260]))
            terms[old_query] = new_query
            terms.update(metadata.replacements())
        result[name] = replace(content, terms).encode()
    return result


def make_profile(zip_path, output):
    old_name = 'profiles/popsicle-os4060/'
    with zipfile.ZipFile(zip_path) as archive:
        previous = {name.removeprefix(old_name): archive.read(name) for name in archive.namelist()
                    if name.startswith(old_name) and not name.endswith('/')}
    need(digest((STOCK / CORE).read_bytes()) == TARGET_CORE_SHA, 'Unexpected OS4.0.8.0 target core')
    need(digest((PREVIOUS / CORE).read_bytes()) == previous['core.sha256'].decode().strip(),
         'Unexpected OS4.0.6.0 reference core')
    result = rebind_scripts(previous)
    result['core.sha256'] = f'{TARGET_CORE_SHA}\n'.encode()
    result['stock-native.sha256'] = (stock_manifest(previous, 'native', STOCK)
        + f'{digest((STOCK / CAMX_METADATA).read_bytes())}  {CAMX_METADATA}\n'.encode())
    result['stock-config.sha256'] = stock_manifest(previous, 'config', STOCK / 'etc/camera')
    result['cfa-coverage.json'] = previous['cfa-coverage.json']
    result['profile.json'] = (json.dumps({
        'device': PROFILE, 'firmware': 'OS4.0.8.0.XPBCNXM', 'firmwareBuildIncremental': 'OS4.0.7.1.XPBCN',
        'inheritedProfile': 'popsicle-os4060', 'experimental': True,
        'sourceStrategy': 'Retain the previous M3/M9/M10R paths and merge their policy records into stock OS4.0.8.0 calibration.'
    }, indent=2) + '\n').encode()
    work = output.parent / 'prepare'
    work.mkdir(parents=True, exist_ok=True)
    result['chi-override.so'] = transfer_chi(previous['chi-override.so'], work)
    result['payload-extra.tar'] = rebuild_tuning(previous['payload-extra.tar'], work)
    for name, data in result.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if path.suffix == '.js':
            subprocess.run(['node', '--check', str(path)], check=True)
    print(f'Prepared {PROFILE}: {len(result)} entries')


if __name__ == '__main__':
    make_profile(BASE, WORK / PROFILE)
