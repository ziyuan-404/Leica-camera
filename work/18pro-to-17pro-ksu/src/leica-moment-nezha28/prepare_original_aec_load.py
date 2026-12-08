#!/usr/bin/env python3
"""Prepare isolated, original AEC dependency loading; no exposure output routing."""
import hashlib
import json
import shutil
import subprocess
from check_legend_preview_original import ROOT, elf
from inspect_official_awb_tuning import descriptors
from prepare_original_awb_preferences import chunks, MAPPING

BASE = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/original-aec'
PHONE = '/data/vendor/camera/leica-moment-nezha28/official-aec/lib'


def main():
    source = BASE / 'official-strategy-source'
    components = source / 'odm/lib64/camera/components'
    a, b = [descriptors(p / 'libmiaec.so') for p in (components, BASE / 'target-awb-20261008')]
    assert len(b) == 21 and all(a[k] == v for k, v in b.items())
    assert set(a) - set(b) == {'AEC_Stylization.proto'}
    paths = [components / 'libmiaec.so', components / 'com.xiaomi.stats.aec.so']
    paths += [source / 'odm/lib64' / n for n in ('libmituning_datacenter.so', 'libmituning_datacenter_base.so', 'libmituning_utils.so')]
    paths += [source / 'vendor/lib64/libprotobuf-cpp-full-21.12.so']
    stage = OUT / 'lib'
    stage.mkdir(parents=True, exist_ok=True)
    tuning = OUT / 'mi_tuning'
    tuning.mkdir(exist_ok=True)
    tuning_rows = []
    for p in sorted((BASE / 'target-awb-20261008/mi_tuning').glob('*.bin')):
        header, actual = chunks(p)
        source_name = MAPPING.get(p.name, 'nezha_sunny_ov50m_front_i.bin' if 'front' in p.name else p.name)
        original = chunks(source / 'odm/etc/camera/mi_tuning' / source_name)[1]
        def use(label):
            return label.get(1, [-1])[0] in (514, 515, 520, 521, 550, 551)
        unchanged = [c for l, c in actual if not use(l)]
        changed = [c for l, c in original if use(l)]
        out = tuning / p.name
        out.write_bytes(header + b''.join(unchanged + changed))
        h, checked = chunks(out)
        assert h == header and [c for l, c in checked if not use(l)] == unchanged
        assert [c for l, c in checked if use(l)] == changed
        tuning_rows.append({'file': p.name, 'source': source_name, 'originalRecords': len(changed),
                            'sha256': hashlib.sha256(out.read_bytes()).hexdigest()})
    rows = []
    for p in paths:
        data, bid, _, _, read = elf(p)
        shutil.copyfile(p, stage / p.name)
        rows.append({'file': p.name, 'path': PHONE + '/' + p.name, 'buildId': bid,
                     'sha256': hashlib.sha256(data).hexdigest()})
    _, _, _, _, wrapper = elf(paths[1])
    _, _, _, _, core = elf(paths[0])
    spec = {'rows': rows, 'entryHead': core(0x1123f4, 16).hex(),
            'interfaceHead': wrapper(0x16f40, 16).hex(), 'createHead': wrapper(0x16610, 16).hex(),
            'destroyHead': wrapper(0x13260, 16).hex()}
    prelude = (ROOT / 'src/leica-moment-nezha28/isolated_plugin_factory_trial.js').read_text().split('function privateFactoryLoad(){')[0]
    code = prelude + '\nconst aecSpec=' + json.dumps(spec) + ';\n' + r'''
let aecResult=null;
rpc.exports={load(){
 const libdl=Module.load('libdl_android.so');
 const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
 const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
 const dlopen=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
 const dlerror=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
 const directory=aecSpec.rows[0].path.slice(0,-'libmiaec.so'.length);
 const ns=create(privateFactoryText('nezha28_original_aec_check'),privateFactoryText(directory),privateFactoryText(''),1,privateFactoryText(directory),ptr(0));
 const shared='libc.so:libm.so:libdl.so:liblog.so:libz.so:libc++.so:libc++_shared.so:libcamxcommonutils.so:libcamxsettingsmanager.so:libmicamGlobalPool.so:libcutils.so:libsync.so:com.xiaomi.camdfx.so:libchilog.so:libcameraopt.so';
 if(ns.isNull()||!link(ns,ptr(0),privateFactoryText(shared)))throw Error('AEC namespace');
 const ext=Memory.alloc(48);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);
 for(const row of aecSpec.rows){const h=dlopen(privateFactoryText(row.path),2,ext);if(h.isNull()){const p=dlerror();throw Error(row.file+': '+(p.isNull()?'unknown':p.readCString()));}privateFactoryHandles.push(h);privateFactoryModule(row.path,row.buildId);}
 const dcRow=aecSpec.rows.find(r=>r.file==='libmituning_datacenter.so'),dc=privateFactoryModule(dcRow.path,dcRow.buildId),root=dc.base.add(0x211bf);
 if(root.readUtf8String()!=='/odm/etc/camera/mi_tuning')throw Error('AEC private tuning root');
 const protection=Process.findRangeByAddress(root).protection;if(!Memory.protect(root,24,'rw-'))throw Error('AEC tuning protection');root.writeUtf8String('/data/vendor/lcaec');Memory.protect(root,24,protection);
 const source=privateFactoryModule(aecSpec.rows[1].path,aecSpec.rows[1].buildId),core=privateFactoryModule(aecSpec.rows[0].path,aecSpec.rows[0].buildId);
 const target=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','79f5549a5f321654097c187903547003');
 const factory=source.base.add(0x37e58);if(!factory.readPointer().isNull())throw Error('Existing original AEC factory');
 for(let i=0;i<8;i++)if(!factory.add(0xa8+8*i).readPointer().isNull())throw Error('Source AEC object exists');
 const flags=Memory.alloc(8);flags.writeByteArray(new Uint8Array(8));privateFactoryRetained.push(flags);
 new NativeFunction(privateFactoryGuard(core,{va:0x1123f4,head:aecSpec.entryHead}),'void',['pointer','pointer'])(flags,factory);
 if(factory.readPointer().isNull())throw Error('Original AEC manager');
 const actual=target.base.add(0x36ca0),query=actual.add(0x20).readPointer(),owner=Process.findModuleByAddress(query);
 if(!owner||owner.path!=='/odm/lib64/hw/camera.qcom.core.so')throw Error('Actual CHI query owner');
 new NativeFunction(privateFactoryGuard(source,{va:0x16f40,head:aecSpec.interfaceHead}),'void',['pointer'])(actual);
 aecResult={event:'original-aec-private-loaded',provider:Process.id,sourceSchemas:22,targetSchemas:21,sourceOnlySchema:'AEC_Stylization.proto',objectsCreated:0,exposureOutputsRouted:false};send(aecResult);return aecResult;
},stop(){return {loaded:aecResult!==null,exposureOutputsRouted:false,privateLibrariesResidentUntil:'provider exit'};}};
'''
    p = OUT / 'original-aec-load.js'
    p.write_text(code)
    subprocess.run(['node', '--check', str(p)], check=True)
    (OUT / 'manifest.json').write_text(json.dumps({**spec, 'tuning': tuning_rows, 'scriptSha256': hashlib.sha256(code.encode()).hexdigest(),
                                                'sourceOnlySchema': 'AEC_Stylization.proto'}, indent=2) + '\n')
    print(json.dumps({'originalLibraries': len(rows), 'equalSchemas': 21, 'script': str(p)}))


if __name__ == '__main__':
    main()
