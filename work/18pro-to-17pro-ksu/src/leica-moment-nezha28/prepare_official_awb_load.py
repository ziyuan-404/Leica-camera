#!/usr/bin/env python3
"""Freeze a private original-AWB loader check; no camera routing or AWB objects."""
import hashlib
import json
import shutil
import subprocess
from check_real_cct_videoexif import ROOT, SPECS
from check_legend_preview_original import elf
from inspect_official_awb_tuning import descriptors

BASE = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261008/official-awb-load'
PHONE = '/data/vendor/camera/leica-moment-nezha28/official-awb/lib'


def main():
    sources = [(ROOT / SPECS[n]['path'], SPECS[n]['sha256'])
               for n in ('source_awb_core', 'source_awb_wrapper')]
    manifest = json.loads((BASE / 'official-strategy-source/manifest.json').read_text())
    sources += [(ROOT / row['path'], row['sha256']) for row in manifest['libraries']]
    sources += [(BASE / 'official-strategy-source/vendor/lib64/libprotobuf-cpp-full-21.12.so',
                 '9f41431b783d0ee0c73df0d25fe66693c77d4ad04270ced4a72140a88bc6f747')]
    source_desc = descriptors(sources[0][0])
    target_desc = descriptors(BASE / 'target-awb-20261008/libawbcore.so')
    assert len(target_desc) == 21 and all(source_desc[k] == v for k, v in target_desc.items())
    assert set(source_desc) - set(target_desc) == {'AWBAiAwb.proto'}
    stage = OUT / 'lib'
    stage.mkdir(parents=True, exist_ok=True)
    rows, core_symbols, core_relocs = [], None, None
    for path, expected in sources:
        data, build_id, symbols, relocs, read = elf(path)
        assert hashlib.sha256(data).hexdigest() == expected, path
        shutil.copyfile(path, stage / path.name)
        rows.append(dict(file=path.name, source=str(path), path=PHONE + '/' + path.name,
                         sha256=expected, buildId=build_id, bytes=len(data)))
        if path.name == 'libawbcore.so':
            core_symbols, core_relocs = dict(symbols), relocs
            assert core_symbols['Entry'] == 0x1eee1c
            assert read(0x1eee1c, 16).hex() == 'f44fbea9fd7b01a9fd430091b4100090'
    slots = []
    for offset, got in [(16, 0x402ea0), (24, 0x4030e0), (32, 0x402c18),
                        (40, 0x403118), (48, 0x4030f0)]:
        row = core_relocs[got]
        assert row['addend'] == 0 and core_symbols[row['symbol']] == row['value']
        slots.append(dict(offset=offset, name=row['symbol'], va=row['value']))
    imports = []
    for got, row in core_relocs.items():
        if row['symbol'] in ('_ZN9MI_TUNING19iMiTuningDataCenter21GetMiTuningDataCenterEv',
                             'AiAwbGetVersion', '_ZN6google8protobuf8internal20AddDescriptorsRunnerC1EPKNS1_15DescriptorTableE'):
            imports.append(dict(got=got, name=row['symbol']))
    assert len(imports) == 3
    prelude = (ROOT / 'src/leica-moment-nezha28/isolated_plugin_factory_trial.js').read_text().split('function privateFactoryLoad(){')[0]
    code = prelude + '\nconst awbLoadSpec=' + json.dumps(dict(rows=rows, slots=slots, imports=imports, table=core_symbols['awbcore'])) + ';\n' + r'''
let awbLoadResult=null;
rpc.exports={load(){
 if(awbLoadResult)throw Error('Load once');
 const libdl=Module.load('libdl_android.so');
 const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
 const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
 const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
 const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
 const directory=awbLoadSpec.rows[0].path.slice(0,-'libawbcore.so'.length);
 const ns=create(privateFactoryText('nezha28_original_awb_check'),privateFactoryText(directory),privateFactoryText(''),1,privateFactoryText(directory),ptr(0));
 const shared='libc.so:libm.so:libdl.so:liblog.so:libz.so:libc++.so:libc++_shared.so:libOpenCL.so:libcdsprpc.so:libcamxcommonutils.so:libcutils.so:libsync.so:com.xiaomi.camdfx.so:libchilog.so:libcameraopt.so';
 if(ns.isNull()||!link(ns,ptr(0),privateFactoryText(shared)))throw Error('Original AWB namespace');
 const ext=Memory.alloc(48);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);
 for(const row of awbLoadSpec.rows){
  const h=load(privateFactoryText(row.path),2,ext);
  if(h.isNull()){const e=error();throw Error(row.file+': '+(e.isNull()?'unknown':e.readCString()));}
  privateFactoryHandles.push(h);privateFactoryModule(row.path,row.buildId);
 }
 const core=privateFactoryModule(awbLoadSpec.rows[0].path,awbLoadSpec.rows[0].buildId);
 const table=Memory.alloc(56);table.writeByteArray(new Uint8Array(56));
 new NativeFunction(privateFactoryGuard(core,{va:0x1eee1c,head:'f44fbea9fd7b01a9fd430091b4100090'}),'void',['pointer'])(table);
 for(const row of awbLoadSpec.slots)if(!table.add(row.offset).readPointer().equals(core.base.add(row.va)))throw Error('Original AWB entry table '+row.name);
 const bindings=awbLoadSpec.imports.map(row=>{
  const address=core.base.add(row.got).readPointer(),owner=Process.findModuleByAddress(address);
  if(!owner||!awbLoadSpec.rows.some(f=>f.path===owner.path))throw Error('AWB import escaped private dependency '+row.name);
  return {name:row.name,path:owner.path};
 });
 const instances=core.base.add(awbLoadSpec.table);
 for(let i=0;i<16;i++)if(!instances.add(i*8).readPointer().isNull())throw Error('Unexpected source AWB instance');
 awbLoadResult={event:'original-awb-private-loaded',provider:Process.id,bindings,originalFunctions:awbLoadSpec.slots,
  privateProtobuf:true,awbObjectsCreated:0,processingExecuted:false,hooks:0,metadataWritten:false,ordinaryRoutingChanged:false,
  librariesResidentUntil:'provider exit',fullOriginalStrategyProven:false};send(awbLoadResult);return awbLoadResult;
},stop(){return {loaded:awbLoadResult!==null,hooks:0,metadataWritten:false,ordinaryRoutingChanged:false};}};
send({event:'original-awb-loader-ready',loadsNothingUntilRpcLoad:true});
'''
    target = OUT / 'original-awb-load.js'
    target.write_text(code)
    subprocess.run(['node', '--check', str(target)], check=True)
    wrapper = OUT / 'original-awb-wrapper-create-trial.js'
    wrapper.write_text(prelude + '\nconst awbLoadSpec=' + json.dumps(dict(rows=rows, slots=slots, table=core_symbols['awbcore'])) + ';\n' +
                       (ROOT / 'src/leica-moment-nezha28/original_awb_wrapper_create_trial.js').read_text())
    subprocess.run(['node', '--check', str(wrapper)], check=True)
    report = dict(rows=rows, originalFunctionSlots=slots, privateImports=imports,
                  sharedAWBTuningSchemasEqual=21, sourceOnlySchema='AWBAiAwb.proto',
                  output=str(target), scriptSha256=hashlib.sha256(code.encode()).hexdigest(),
                  sourceOnly=True, deployed=False, cameraRoutingChanged=False)
    (OUT / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, originalLibraries=len(rows), sharedSchemas=21, output=str(target))))


if __name__ == '__main__':
    main()
