#!/usr/bin/env python3
"""Scope the frozen, working v77 bridges to the private original modules."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
from check_legend_preview_original import elf
from prepare_isolated_v84 import main as prepare, OUT, ROOT, PHONE


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)


def main():
    prepare()
    frozen = (OUT / 'snapshot-combined-v77.js').read_text()
    assert hashlib.sha256(frozen.encode()).hexdigest() == '86709e351b111092beb83288f52ef638ab7cf8dc87d841d4917ebbc91c91f508'
    header, *blocks = frozen.split('\n(()=>{\n')
    assert len(blocks) == 21
    rows = []
    private = PHONE + '/nezha28/'
    for block in blocks:
        name = re.search(r'trialStops.push\(\[[\'"]([^\'"]+)', block)[1]
        old = block
        if name in ['observe_legend_execution.js', 'observe_offcam_trial.js']:
            marker = '  function addModule(m){'
            scoped = ['com.xiaomi.plugin.filmnoise.so', 'libmialgo_monopan.so'] if name.startswith('observe_legend') else ['com.xiaomi.plugin.offcammfnr.so','com.xiaomi.plugin.offcamformatconvertor.so','com.xiaomi.plugin.offcamjpeg.so']
            block = once(block, marker, marker + '\n    if(' + json.dumps(scoped) + '.includes(m.name)&&m.path!==' + json.dumps(private) + '+m.name)return;')
            block = block.replace('Process.findModuleByName(m.name)', 'Process.findModuleByAddress(m.base)')
        if name == 'legend_offcam_preprocess_abi_jpeg_trial.js':
            for marker in ['  function addPlugin(m){', '  function addRequestPlugin(m){']:
                block = once(block, marker, marker + '\n    if(m.path!==' + json.dumps(private) + '+m.name)return;')
            block = once(block, 'Process.findModuleByName(vectorSpec.module)', 'Process.enumerateModules().find(m=>m.path===' + json.dumps(private) + '+vectorSpec.module)')
            block = once(block, 'Process.findModuleByName(name)', 'Process.enumerateModules().find(m=>m.path===' + json.dumps(private) + '+name)')
            block = block.replace('Process.findModuleByName(m.name)', 'Process.findModuleByAddress(m.base)')
        if name == 'legend_offcam_miaparams_abi_trial.js':
            # Source18 has the same 0x90 MiaParams move, with a smaller wrapper frame.
            path = ROOT / 'src/hongkong-native/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
            data, bid, symbols, relocs, read = elf(path)
            blob = read(0x12f94, 0x198)
            h = 0x811c9dc5
            for byte in blob:
                h = ((h ^ byte) * 0x1000193) & 0xffffffff
            assert read(0x12ffc, 4).hex() == '8122c03d' and read(0x13000, 4).hex() == '9f7e08a9'
            spec = dict(id=bid, wrapper=0x12f94, hash=h, sha256=hashlib.sha256(data).hexdigest(),
                        head=blob[:16].hex(), size=len(blob), path=PHONE+'/hongkong/'+path.name)
            marker = 'function hashBytes(bytes)'
            block = once(block, marker, 'const proPrivateSpec=' + json.dumps(spec) + ';\n' + marker)
            block = once(block, '      const spec=pluginSpecs[m.name],entry=m.base.add(spec.wrapper);', '      const spec=m.path===proPrivateSpec.path?proPrivateSpec:pluginSpecs[m.name],entry=m.base.add(spec.wrapper);')
            block = once(block, '      if(spec.path&&m.path!==spec.path)return;', '      if(m.path!==(spec.path||' + json.dumps(private) + '+m.name))return;')
            block = once(block, 'hex(entry,16)!==wrapperHead||hashBytes(bytes(entry,wrapperSize))', 'hex(entry,16)!==(spec.head||wrapperHead)||hashBytes(bytes(entry,spec.size||wrapperSize))')
        if name == 'observe_legend_preview_timeline_trial.js':
            block = once(block, '/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so', private+'com.xiaomi.plugin.mileicafilter.so')
            block = once(block, '/odm/lib64/libMiPhotoFilter.so', private+'libMiPhotoFilter.so')
        if name == 'nezha28_m9_namespace_load.js':
            block = once(block, 'load:m9Load("shared"),armed:m9Register()', 'load:m9Load("shared"),privateProvider:globalThis.isolatedFactoryRpc.addm9(),armed:m9Register()')
        rows.append(dict(name=name, changed=block!=old, sha256=hashlib.sha256(block.encode()).hexdigest()))
        blocks[rows.__len__()-1] = block
    factory = (OUT / 'isolated-plugin-factory-v84.js').read_text()
    # Load and guard before any of the original observation hooks touch entries.
    prefix = '(()=>{\n' + factory + '\nprivateFactoryLoad();globalThis.isolatedFactoryRpc=rpc.exports;})();\n'
    code = prefix + header + ''.join('\n(()=>{\n'+b for b in blocks)
    code = once(code, 'const values=trialLoads.map(load=>load());', 'const values=trialLoads.map(load=>load());globalThis.isolatedFactoryRpc.arm();')
    target = OUT/'snapshot-combined-v84.js'
    target.write_text(code)
    subprocess.run(['node','--check',str(target)],check=True)
    report = dict(output=str(target), sha256=hashlib.sha256(code.encode()).hexdigest(), components=rows,
                  ordinaryGlobalPlugins='original target; only patched CHI in overlay',
                  privateRouting='Legend256/0x8001 M3+M9; Pro167/0x9008 filter', deployed=False)
    (OUT/'snapshot-combined-v84.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
