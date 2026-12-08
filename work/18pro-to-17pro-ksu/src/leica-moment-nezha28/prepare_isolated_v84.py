#!/usr/bin/env python3
"""Prepare private original DSOs and exact ELF contracts; no device writes."""
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
from check_legend_preview_original import elf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261008'
PHONE = '/data/vendor/camera/leica-moment-nezha28/isolated-v84'


def identity(path):
    data, bid, symbols, relocs, read = elf(path)
    return data, {'buildId': bid, 'sha256': hashlib.sha256(data).hexdigest()}, dict(symbols), relocs, read


def main():
    groups = []
    staged = OUT / 'isolated-v84'
    originals = ROOT / 'src/nezha28-native/odm/lib64'
    specs = [('nezha28', originals, [
        'libMiPhotoFilter.so', 'libmialgo_monopan.so',
        'camera/plugins/com.xiaomi.plugin.filmnoise.so',
        'camera/plugins/com.xiaomi.plugin.mileicafilter.so',
        'camera/preloadplugins/com.xiaomi.plugin.offcammfnr.so',
        'camera/preloadplugins/com.xiaomi.plugin.offcamformatconvertor.so',
        'camera/preloadplugins/com.xiaomi.plugin.offcamjpeg.so']),
        ('hongkong', ROOT / 'src/hongkong-native/odm/lib64', [
            str(OUT / 'source18-filter/vendor/lib64/libmetatagwrapper.so'),
            str(ROOT / 'src/hongkong-native/vendor/lib64/libcameraopt_stub.so'),
            'camera/plugins/com.xiaomi.plugin.mileicafilter.so'])]
    for group, directory, names in specs:
        rows = []
        if group == 'hongkong':
            names = [str(OUT / 'source18-filter/vendor/lib64/libMiPhotoFilter.so')] + names
        for name in names:
            source = Path(name) if Path(name).is_absolute() else directory / name
            data, row, symbols, relocs, read = identity(source)
            row.update(file=source.name, source=str(source), path=PHONE + '/' + group + '/' + source.name)
            if source.name.startswith('com.xiaomi.plugin.'):
                va = symbols['miviconnect']
                vtables = [(key, value) for key, value in symbols.items() if key.startswith('_ZTV') and key.endswith('Provider')]
                if group == 'hongkong':
                    assert not vtables and va == 0xc520
                    assert read(0xc53c, 12).hex() == 'c800009008c12591e10300aa'
                    vptr = 0x24970  # Exact source miviconnect ADRP/ADD address point.
                else:
                    assert len(vtables) == 1, vtables
                    vptr = vtables[0][1] + 16
                row.update(connect=va, connectHead=read(va, 16).hex(), vptr=vptr,
                           canonical=source.name[:-3], alias=source.name[:-3] + '.' + group)
                creator_slot = vptr + 0x20
                relocation = relocs.get(creator_slot)
                creator = (relocation['value'] + relocation['addend']) if relocation else struct.unpack('<Q', read(creator_slot, 8))[0]
                assert creator and creator % 4 == 0
                row['creator'] = dict(va=creator, head=read(creator, 16).hex())
                row['filterImports'] = [dict(slot=slot, symbol=r['symbol']) for slot, r in relocs.items()
                                        if r['symbol'].startswith('_ZN16ProcessorCreator12createFilter')]
            target = staged / group / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            assert hashlib.sha256(target.read_bytes()).hexdigest() == row['sha256']
            rows.append(row)
        groups.append(dict(name=group, directory=PHONE + '/' + group, files=rows))
    utils = ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-libcom.xiaomi.pluginutils.so'
    _, u, symbols, _, read = identity(utils)
    for key, name in {
        'ctor': '_ZN7mialgo215ProviderManagerC2Ev',
        'register': '_ZN7mialgo215ProviderManager12registerTypeERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEjj',
        'confirm': '_ZN7mialgo215ProviderManager17confirmAddictionsEv',
        'providers': '_ZNK7mialgo215ProviderManager12getProvidersERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE'
    }.items():
        va = symbols[name]
        u[key] = dict(va=va, head=read(va, 16).hex())
    for key, suffix in [('type', '19PLUMA_PROVIDER_TYPEE'), ('version', '23PLUMA_INTERFACE_VERSIONE'),
                        ('lowest', '30PLUMA_INTERFACE_LOWEST_VERSIONE')]:
        va = symbols['_ZN20PluginWraperProvider' + suffix]
        u[key] = va
    assert read(u['type'], 24) == b'\x18PluginWraper' + b'\0' * 11
    assert struct.unpack('<II', read(u['version'], 8)) == (1, 1)
    engine = ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-libmialgoengine.so'
    _, e, symbols, _, read = identity(engine)
    for key, symbol in {
        'node': '_ZN7mialgo27MiaNode4initEPNS_15MiaCreateParamsE',
        'factory': '_ZN7mialgo213MPluginModule27getPluginWraperByPluginNameENSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE'
    }.items():
        va = symbols[symbol]
        e[key] = dict(va=va, head=read(va, 16).hex())
    st_path = originals / 'camera/plugins/com.xiaomi.plugin.legendST.so'
    _, st, symbols, relocs, read = identity(st_path)
    provider_vtables = [(n, v) for n, v in symbols.items() if n.startswith('_ZTV') and 'Provider' in n]
    assert len(provider_vtables) == 1
    st['vptr'] = provider_vtables[0][1] + 16
    row = relocs.get(st['vptr'] + 0x20)
    creator = row['value'] + row['addend'] if row else struct.unpack('<Q',read(st['vptr']+0x20,8))[0]
    st.update(path='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/'+st_path.name,
              file=st_path.name, canonical=st_path.name[:-3], alias=st_path.name[:-3]+'.nezha28',
              connect=symbols['miviconnect'], connectHead=read(symbols['miviconnect'],16).hex(),
              creator=dict(va=creator,head=read(creator,16).hex()), filterImports=[])
    spec = dict(groups=groups, utils=u, engine=e, m9=st, root=PHONE)
    source = Path(__file__).with_name('isolated_plugin_factory_trial.js').read_text()
    script = 'const isolatedFactorySpec=' + json.dumps(spec, ensure_ascii=True) + ';\n' + source
    (OUT / 'isolated-plugin-factory-v84.js').write_text(script)
    (OUT / 'isolated-plugin-factory-v84.json').write_text(json.dumps(spec, indent=2) + '\n')
    subprocess.run(['node', '--check', str(OUT / 'isolated-plugin-factory-v84.js')], check=True)
    print(json.dumps({'groups': [(g['name'], len(g['files'])) for g in groups],
                      'scriptSha256': hashlib.sha256(script.encode()).hexdigest(), 'deviceWrites': False}))


if __name__ == '__main__':
    main()
