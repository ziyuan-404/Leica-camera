#!/usr/bin/env python3
"""Stage original ASD dependencies and a private, non-routing provider load check."""
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path
from prepare_isolated_v84 import identity
from check_snapshot_request_abi import ROOT

OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/original-asd'
PHONE = '/data/vendor/camera/leica-moment-nezha28/official-asd/lib'


def main():
    original = ROOT / 'src/nezha28-native'
    extracted = OUT / 'source/odm/lib64'
    paths = [original / 'odm/lib64/libc++_shared.so', extracted / 'libSNPE.so']
    paths += [extracted / n for n in ['libmicamGlobalPool.so', 'libmetatagwrapper.so',
        'libanc_edof_checker.so', 'libmialgo_cls.so', 'libmialgo_sd.so', 'libmismartae.so',
        'libaiassistae.so', 'libmage.so']]
    # The resident target utility entry points are already instrumented by v91.
    # Use an identical private copy so the load check can retain exact guards.
    paths += [ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-libcom.xiaomi.pluginutils.so',
        original / 'odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so']
    stage = OUT / 'lib'
    stage.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in paths:
        data, row, symbols, relocations, read = identity(path)
        name = path.name.removeprefix('target-')
        shutil.copyfile(path, stage / name)
        row.update(file=name, source=str(path), path=PHONE + '/' + name)
        if path.name == 'com.xiaomi.plugin.asd.so':
            assert row['buildId'] == '8085dd2a77246b371f2c457983fb2fcc'
            assert b'xiaomi.ai.asd.PreExposureTimeParam\0' in data
            vptr = symbols['_ZTV17ASDPluginProvider'] + 16
            relocation = relocations.get(vptr + 0x20)
            creator = relocation['value'] + relocation['addend'] if relocation else struct.unpack('<Q', read(vptr + 0x20, 8))[0]
            assert creator == 0x6849c
            row.update(vptr=vptr, connect=symbols['miviconnect'],
                connectHead=read(symbols['miviconnect'], 16).hex(),
                creator=dict(va=creator, head=read(creator, 16).hex()))
        rows.append(row)
    # The source ODM wrapper already uses the target's real adapter query slot.
    _, _, _, _, read = identity(extracted / 'libmetatagwrapper.so')
    assert read(0x8570, 4).hex() == '082540f9'
    utils = json.loads((ROOT / 'evidence/leica-moment-nezha28/resume-20261008/isolated-plugin-factory-v84.json').read_text())['utils']
    spec = dict(rows=rows, utils=utils, directory=PHONE)
    prelude = (Path(__file__).with_name('isolated_plugin_factory_trial.js').read_text().split('function privateFactoryLoad(){')[0])
    code = prelude + '\nconst asdSpec=' + json.dumps(spec) + ';\n'
    code += Path(__file__).with_name('original_asd_load_trial.js').read_text()
    dest = OUT / 'original-asd-load.js'
    dest.write_text(code)
    subprocess.run(['node', '--check', str(dest)], check=True)
    (OUT / 'manifest.json').write_text(json.dumps({**spec,
        'scriptSha256': hashlib.sha256(code.encode()).hexdigest(),
        'outputsRouted': False, 'algorithmCreated': False}, indent=2) + '\n')
    _, target, symbols, _, read = identity(OUT.parent / 'original-aec/target-com.xiaomi.plugin.asd.so')
    target.update(path='/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so', entries={})
    for kind, va in [('wrapper', 0x64828),
        ('initialize', symbols['_ZN9ASDPlugin10initializeEP10CreateInfo16MiaNodeInterface']),
        ('v2', symbols['_ZN9ASDPlugin14processRequestEP20ProcessRequestInfoV2']),
        ('destroy', symbols['_ZN9ASDPlugin7destroyEv'])]:
        target['entries'][kind] = dict(va=va, head=read(va,16).hex())
    observer = prelude + '\nconst asdContractSpec=' + json.dumps(target) + ';\n'
    observer += Path(__file__).with_name('observe_asd_contract_trial.js').read_text()
    observer_path = OUT / 'observe-asd-contract.js'
    observer_path.write_text(observer)
    subprocess.run(['node', '--check', str(observer_path)], check=True)
    print(json.dumps({'files': len(rows), 'script': str(dest), 'outputsRouted': False}))


if __name__ == '__main__':
    main()
