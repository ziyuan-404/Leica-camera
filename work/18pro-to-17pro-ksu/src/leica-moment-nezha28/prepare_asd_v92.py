#!/usr/bin/env python3
"""Add source ASD only to the independent M3/M9 preview graph."""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from elftools.elf.elffile import ELFFile
from prepare_original_asd_load import main as prepare, OUT, ROOT
from prepare_isolated_v84 import identity
from prepare_isolated_bundle_v84 import once


def main():
    prepare()
    manifest = json.loads((OUT / 'manifest.json').read_text())
    source = OUT / 'source/odm/lib64/libmicamGlobalPool.so'
    target = OUT / 'target-libmicamGlobalPool.so'
    # Generic pool code and all its relocations are byte-identical. Share the
    # existing producers; a private empty pool would lose their real inputs.
    sections = ['.text', '.rodata', '.data.rel.ro', '.rela.dyn', '.rela.plt']
    with source.open('rb') as a, target.open('rb') as b:
        ae, be = ELFFile(a), ELFFile(b)
        for name in sections:
            assert ae.get_section_by_name(name).data() == be.get_section_by_name(name).data(), name
    base = (OUT.parent.parent / 'resume-20261008/snapshot-combined-v91.js').read_text()
    assert hashlib.sha256(base.encode()).hexdigest() == '7deac0977ddbeefe837bc276640f953bde4352fd1f967d01bacfb0576680b60f'
    match = re.search(r'const isolatedFactorySpec=(.*);\n', base)
    spec = json.loads(match[1])
    rows = [dict(r) for r in manifest['rows'] if r['file'] not in ['libmicamGlobalPool.so', 'libcom.xiaomi.pluginutils.so', 'libSNPE.so']]
    row = next(r for r in rows if r['file'] == 'com.xiaomi.plugin.asd.so')
    row.update(canonical='com.xiaomi.plugin.asd', alias='com.xiaomi.plugin.asd.nezha28', filterImports=[])
    spec['groups'].append(dict(name='nezha28_asd', directory=manifest['directory'], files=rows))
    # The phone's original SDK is byte-identical to the firmware source. Keep
    # its hardware/DSP dynamic loading in its native namespace.
    sdk=next(r for r in manifest['rows'] if r['file']=='libSNPE.so')
    assert sdk['sha256']=='488c46701405e987987c8d2f45280bcd4d7cc8811146a825f5e761a80b6998ce'
    assert (OUT/'target-snpe-sha256.txt').read_text().split()[0]==sdk['sha256']
    code = once(base, match[0], 'const isolatedFactorySpec=' + json.dumps(spec) + ';\n')
    choice = " if(!scope||![0,1].includes(scope.type))return null;"
    code = once(code, choice, choice + "\n // Module256 is the independent entry, restricted by the App to M3/M9.\n if(scope.type===1&&scope.module===256&&scope.operation===0x8001&&name==='com.xiaomi.plugin.asd')return name+'.nezha28';")
    shared = "'libsync.so','libhidlbase.so','libhidltransport.so','libbase.so'];"
    code = once(code, shared, shared.replace('];', ",'libmicamGlobalPool.so','libutilscallstack.so','libcameraopt.so','libGLESv2.so','libcdsprpc.so','libQnnHtp.so','libQnnSystem.so','libQnnHtpV81Stub.so','libQnnHtpPrepare.so','libSNPE.so'];"))
    guard="const sdk=privateFactoryModule('/odm/lib64/libSNPE.so','b7f8cc027e38099c');"
    code=once(code,'privateFactoryLoad();globalThis.isolatedFactoryRpc=rpc.exports;})();',
        'privateFactoryLoad();'+guard+'globalThis.isolatedFactoryRpc=rpc.exports;})();')
    _, _, _, _, read = identity(Path(row['source']))
    _, _, _, _, target_read = identity(OUT.parent / 'original-aec/target-com.xiaomi.plugin.asd.so')
    method='_ZN7adapter18QcomPrivInfoHolder20asd_get_exptimetableEiPNSt3__16vectorIN8miholder29CaptureExptimeCalculateInfo_tENS1_9allocatorIS4_EEEE'
    for path, expected, slot in [(ROOT/'src/nezha28-native/odm/lib64/libmicamera_adapter.so','ab0302d361677eb88f67fce2c52ade71',0x378),
        (ROOT/'evidence/leica-moment-nezha28/phone-integration/target-adapter.so','f4102df939c721f23ee9691c3afe5222',0x368)]:
        _, adapter, symbols, relocations, adapter_read = identity(path)
        assert adapter['buildId']==expected
        assert relocations[symbols['_ZTVN7adapter18QcomPrivInfoHolderE']+16+slot]['symbol']==method
        assert adapter_read(symbols[method],0x1c).hex()=='5f2403d5103440f9900000b4e003012ae10302aa00021fd6c0035fd6'
    assert read(0x6af40,0x60)==target_read(0x67834,0x60)  # 448-byte native exposure table elements
    assert read(0x6afa4,0x0c)==target_read(0x67898,0x0c)
    # The intervening call is the same sized-delete PLT import at different VAs.
    assert read(0x6afa0,4).hex()=='b0d00094' and target_read(0x67894,4).hex()=='f7cc0094'
    assert read(0x56018,0x18).hex()=='e02b40f961b652b9080040f908bd41f9e2e3009100013fd6'
    # TrackerCatmap's consumed prefix is identical: frame/header24 + labels4800.
    # Source has a larger unused tail; copy only the real target payload. Keep
    # the exact type check, corrected to this target ABI, and all label maths.
    for a,b in [(0x90be4,0x8c644),(0x90be8,0x8c648),(0x90bf0,0x8c650),
                (0x90c00,0x8c65c),(0x90c2c,0x8c68c),(0x90c38,0x8c698),
                (0x90c3c,0x8c69c),(0x90c40,0x8c6a0),(0x90c60,0x8c6c0)]:
        assert read(a,4)==target_read(b,4),hex(a)
    for va,old in [(0x90bd8,'025d8252'),(0x915e0,'085d8252'),(0x9169c,'085d8252')]:
        assert read(va,4).hex()==old
    assert read(0x915e4,12).hex()=='0820a072ff02086be1030054'
    assert read(0x25e3b,33)==b'/odm/etc/camera/scene_cls_model/\0'
    models=OUT/'source/odm/etc/camera/scene_cls_model'
    model_rows=[dict(file=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(models.iterdir()) if p.is_file()]
    assert len(model_rows)==12
    (OUT/'models-manifest.json').write_text(json.dumps(model_rows,indent=2)+'\n')
    config_root = '/data/vendor/lc/'
    assert len(config_root) == len('/odm/etc/camera/')
    config_rows=[]
    for name, strings in [('libmismartae.so', ['/odm/etc/camera/']),
        ('libaiassistae.so', ['/odm/etc/camera/aiassistae_Albedo.json', '/odm/etc/camera/model_aiaealbedo.minn']),
        ('com.xiaomi.plugin.asd.so', ['/odm/etc/camera/sceneDetection.xml', '/odm/etc/camera/xiaomiSceneDetection.xml', '/odm/etc/camera/asdConfig.json'])]:
        item=next(r for r in rows if r['file']==name)
        data,_,_,_,reader=identity(Path(item['source']))
        # This firmware maps these read-only strings at their file offsets.
        for before in strings:
            needle=before.encode()+b'\0'
            assert data.count(needle)==1, before
            va=data.index(needle)
            assert reader(va,len(needle))==needle
            after=config_root+before[len('/odm/etc/camera/'):]
            assert len(after)==len(before)
            config_rows.append(dict(file=name,va=va,before=before,after=after))
    configs=OUT/'config-source/odm/etc/camera'
    config_manifest=[dict(file=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(configs.iterdir()) if p.is_file()]
    assert len(config_manifest)==25
    (OUT/'config-manifest.json').write_text(json.dumps(config_manifest,indent=2)+'\n')
    anchor='   const m=privateFactoryModule(file.path,file.buildId);\n'
    fix='''   if(group.name==='nezha28_asd'&&file.file==='com.xiaomi.plugin.asd.so'){
    const adapter=privateFactoryModule('/odm/lib64/libmicamera_adapter.so','f4102df939c721f23ee9691c3afe5222');
    const method=adapter.getExportByName('''+json.dumps(method)+''');
    if(!adapter.base.add(0xc16a8).readPointer().equals(method))throw Error('Target ASD exposure table slot');
    const site=m.base.add(0x56024);
    if(privateFactoryHex(m.base.add(0x56018),24)!=='e02b40f961b652b9080040f908bd41f9e2e3009100013fd6')throw Error('Source ASD exposure callsite');
    Memory.patchCode(site,4,p=>p.writeByteArray([0x08,0xb5,0x41,0xf9]));
    if(privateFactoryHex(site,4)!=='08b541f9')throw Error('Source ASD exposure slot correction');
    for(const [va,before,after] of [[0x90bd8,'025d8252',[0x02,0x5b,0x82,0x52]],[0x915e0,'085d8252',[0x08,0x5b,0x82,0x52]],[0x9169c,'085d8252',[0x08,0x5b,0x82,0x52]]]){
     const p=m.base.add(va);if(privateFactoryHex(p,4)!==before)throw Error('Source tracker ABI guard');
     Memory.patchCode(p,4,out=>out.writeByteArray(after));
    }
    const model=m.base.add(0x25e3b),page=model.and(ptr(-Process.pageSize)),protection=Process.findRangeByAddress(model).protection;
    if(model.readCString()!=='/odm/etc/camera/scene_cls_model/')throw Error('Original ASD model root');
    if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('ASD model root protection');
    try{model.writeUtf8String('/data/vendor/camera/lcasdmodels/');}finally{if(!Memory.protect(page,Process.pageSize,protection))throw Error('ASD model root restore');}
    send({event:'original-asd-tracker-abi-fixed',targetPayloadBytes:4824,sourceConsumedHeaderBytes:24,sourceLabelMathUnchanged:true,modelRoot:model.readCString()});
    send({event:'original-asd-exposure-slot-fixed',sourceSlot:0x378,targetSlot:0x368,algorithmChanged:false});
   }
'''
    config_fix='''   if(group.name==='nezha28_asd'){
    for(const row of '''+json.dumps(config_rows)+'''){
     if(row.file!==file.file)continue;
     const p=m.base.add(row.va),page=p.and(ptr(-Process.pageSize)),protection=Process.findRangeByAddress(p).protection;
     if(p.readCString()!==row.before)throw Error('Original ASD config root guard '+row.before);
     if(protection.includes('x'))Memory.patchCode(p,row.after.length+1,out=>out.writeUtf8String(row.after));
     else{
      if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('ASD config protection');
      try{p.writeUtf8String(row.after);}finally{if(!Memory.protect(page,Process.pageSize,protection))throw Error('ASD config restore');}
     }
     if(p.readCString()!==row.after)throw Error('ASD config path verification');
     send({event:'original-asd-config-root',file:row.file,path:row.after,configurationChanged:false});
    }
   }
'''
    code=once(code,anchor,anchor+fix+config_fix)
    # Both initializers read the same CreateInfo fields and copy the full 0x68
    # NodeInterface. V2 reads the same buffer metadata pairs and frame field.
    for a, b in [(0x43e54,0x43304),(0x43e60,0x43310),(0x43e6c,0x4331c),
                 (0x43e74,0x43324),(0x43e7c,0x4332c),(0x43e84,0x43334),
                 (0x46fcc,0x462c4),(0x46fd0,0x462c8),(0x46fd4,0x462cc),
                 (0x46ff4,0x462ec),(0x46ff8,0x462f0),(0x47020,0x46318)]:
        assert read(a,4) == target_read(b,4), (hex(a),hex(b))
    # The source processor allocation is larger; its private object stays owned
    # by the source implementation. Interface loads/stores are identical.
    for offset in range(0,0x38,4):
        if offset != 4:
            assert read(0x439c4+offset,4) == target_read(0x42e88+offset,4), hex(offset)
    wrapper = read(0x67e84, 0x1d0)
    value = 0x811c9dc5
    for byte in wrapper:
        value = ((value ^ byte) * 0x1000193) & 0xffffffff
    assert wrapper[:16].hex() == '3f2303d5ff4303d1fd7b0aa9f55b00f9'
    marker = "  'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',wrapper:"
    entry = {'id': row['buildId'], 'wrapper': 0x67e84, 'hash': value, 'sha256': row['sha256'], 'path': row['path']}
    code = once(code, marker, "  'com.xiaomi.plugin.asd.so':" + json.dumps(entry) + ',\n' + marker)
    _, pool, _, _, _ = identity(target)
    observe = dict(path=row['path'], id=row['buildId'], pool=pool, entries={})
    for kind, va in [('initialize',0x4393c),('process',0x46f4c),('destroy',0x48a64),('preexposure',0x4b3c4)]:
        observe['entries'][kind] = dict(va=va, head=read(va,16).hex())
    observer = "\n(()=>{\nconst asdExecutionSpec=" + json.dumps(observe) + ';\n'
    observer += Path(__file__).with_name('observe_original_asd_execution.js').read_text() + '\n})();\n'
    code = once(code, 'privateFactoryLoad();'+guard+'globalThis.isolatedFactoryRpc=rpc.exports;})();',
        'privateFactoryLoad();'+guard + observer + 'globalThis.isolatedFactoryRpc=rpc.exports;})();')
    dest = OUT / 'snapshot-combined-v94.js'
    dest.write_text(code)
    subprocess.run(['node','--check',str(dest)],check=True)
    (OUT / 'v94-contract.json').write_text(json.dumps(dict(scriptSha256=hashlib.sha256(code.encode()).hexdigest(),
        baseSha256=hashlib.sha256(base.encode()).hexdigest(), poolSectionsIdentical=sections,
        sharedTargetPool=pool, routing='ASD only type1/module256/operation0x8001',
        sourceMiaParamsClone=entry, sharedOriginalSdk=sdk, configRoot=config_root, configRows=config_rows, configManifest=config_manifest, noManualColorOrExposure=True),indent=2)+'\n')
    print(dest)


if __name__ == '__main__':
    main()
