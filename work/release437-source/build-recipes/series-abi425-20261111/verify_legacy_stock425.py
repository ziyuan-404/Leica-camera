#!/usr/bin/env python3
"""Run the 425 selector against the checksum-bound legacy Pandora ODM view."""
import json
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import tempfile

from verify_stock425 import TASK, WORK, select, sha


EVIDENCE = WORK / '18pro-to-17pro-ksu/evidence'
MOMENT = EVIDENCE / 'leica-moment-nezha28'
ARCHIVE = MOMENT / 'resume-20261010/ksu110/module/payload.tar'
PREFIX = 'data/vendor/camera/leica-moment-nezha28/isolated-config-v84/'
POPSICLE = WORK / 'compat234-20261019/popsicle40/bundle/odm/odm/lib64'
MYRON = WORK / 'release231-20261018/myron/odm/lib64'
PANDORA = WORK / 'pandora4060-20261103/stock/odm/lib64/camera'
NATIVE_SOURCES = {
    **{f'lib64/{name}': POPSICLE / name for name in (
        'libmicamera_adapter.so', 'libmicamera_hal_policy.so', 'libcom.xiaomi.offcamadapter.so')},
    **{f'lib64/{name}': MYRON / name for name in (
        'libhwliqinterface2.so', 'libmicamGlobalPool.so', 'libcom.xiaomi.metadatautils.so',
        'libmismartae.so', 'libaiassistae.so')},
    **{f'lib64/hw/{name}': MOMENT / 'phone-integration' / f'target-{name}' for name in (
        'com.qti.chi.override.so', 'camera.qcom.core.so')},
    **{f'lib64/camera/{name}': PANDORA / name for name in (
        'com.qti.tuned.pandora_sunny_stx9500u_wide_ii.bin',
        'com.qti.tuned.pandora_sunny_ov50m_ultra_i.bin',
        'com.qti.tuned.pandora_ofilm_s5kjn5_tele_ii.bin')},
    'lib64/libSNPE.so': WORK / 'release231-20261018/songyuan/odm/lib64/libSNPE.so',
    'lib64/libmialgoengine.so': EVIDENCE / 'gallery-v2-research/legend-config-20261006/libmialgoengine.so',
}


def read_manifest(path, expected_count):
    entries = {}
    for line in path.read_text().splitlines():
        checksum, name = line.split(None, 1)
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or str(relative) != name or name in entries:
            raise ValueError(f'Invalid manifest path: {name!r}')
        entries[name] = checksum
    if len(entries) != expected_count:
        raise ValueError(f'Unexpected entry count in {path}')
    return entries


def verify(module):
    profile = module / 'profiles/pandora'
    native_manifest = profile / 'stock-native.sha256'
    config_manifest = profile / 'stock-config.sha256'
    native = read_manifest(native_manifest, 15)
    config = read_manifest(config_manifest, 582)
    if native.keys() != NATIVE_SOURCES.keys():
        raise ValueError('Legacy native source paths do not match the profile manifest')
    if native['lib64/hw/camera.qcom.core.so'] != (profile / 'core.sha256').read_text().strip():
        raise ValueError('Legacy profile core and native manifest differ')

    with tempfile.TemporaryDirectory(prefix='series425-pandora-legacy-') as directory:
        stock = Path(directory)
        for name, source in NATIVE_SOURCES.items():
            if sha(source) != native[name]:
                raise ValueError(f'Legacy native SHA-256 mismatch: {source}')
            dest = stock / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(source)

        members = {PREFIX + name: name for name in config}
        checked = set()
        with tarfile.open(ARCHIVE, 'r:') as archive:
            for member in archive:
                name = members.get(member.name)
                if name is None:
                    continue
                if not member.isfile() or name in checked:
                    raise ValueError(f'Invalid archive member: {member.name}')
                dest = stock / 'etc/camera' / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, dest.open('xb') as target:
                    shutil.copyfileobj(source, target)
                if sha(dest) != config[name]:
                    raise ValueError(f'Legacy config SHA-256 mismatch: {member.name}')
                checked.add(name)
        if config.keys() != checked:
            raise ValueError(f'Missing archive members: {sorted(config.keys() - checked)}')

        result = select(module, 'pandora', stock)

    del result['firmwareFixture']
    result.update(firmware='OS4.0.0.41.XBLCNXM', odmFirmware='OS4.0.0.40.XBLCN',
                  coreSha256=native['lib64/hw/camera.qcom.core.so'],
                  nativeManifestSha256=sha(native_manifest), configManifestSha256=sha(config_manifest),
                  configSource=str(ARCHIVE.relative_to(WORK)), configArchivePrefix=PREFIX,
                  historicalCompatibilityLog='boot-crash-0201-20261015/compatibility.log')
    (TASK / 'legacy-stock-425.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f"PASS production selector: pandora, {result['native']} native + {result['config']} config checks")


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
