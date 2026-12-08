'use strict';
// Explicit load only. Original DSOs and native ProviderManager constructors own providers.
const privateFactoryRetained=[],privateFactoryHandles=[],privateFactoryProviders=new Map();
let privateFactoryLoaded=false,privateFactoryAttempted=false;
let privateFactoryRouteEntries=null;
let privateFactoryManagerEntries=null;
const privateFactoryScopes=new Map(),privateFactoryHooks=[];
function privateFactoryChoice(scope,name){
 if(!scope||![0,1].includes(scope.type))return null;
 if(scope.module===256&&scope.operation===0x8001&&[1,2].includes(scope.legend)&&[
  'com.xiaomi.plugin.mileicafilter','com.xiaomi.plugin.filmnoise','com.xiaomi.plugin.legendST',
  'com.xiaomi.plugin.offcammfnr','com.xiaomi.plugin.offcamformatconvertor','com.xiaomi.plugin.offcamjpeg'
 ].includes(name))return name+'.nezha28';
 return scope.module===167&&scope.operation===0x9008&&name==='com.xiaomi.plugin.mileicafilter'?name+'.hongkong':null;
}
function privateFactoryHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
function privateFactoryId(m){
 const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw Error('ELF64 LE');
 const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
 if(off>4096||size!==56||count>32)throw Error('ELF headers bound');
 for(let i=0;i<count;i++){
  const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw Error('ELF note bound');
  for(let j=0;j+12<=n;){
   const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw Error('ELF malformed note');
   if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return privateFactoryHex(p.add(16),d);
   j+=next;
  }
 }
 throw Error('Build ID absent');
}
function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}

const awbLoadSpec={"rows": [{"file": "libawbcore.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/cct-semantic-source/odm/lib64/camera/components/libawbcore.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libawbcore.so", "sha256": "a7a693e2f42b6c010bffd3fec37b71716d29c059cfe6e96ef35e02bed85c1749", "buildId": "fcb3c5d9b18652086052dd375b6a711dacfde8b5", "bytes": 4237320}, {"file": "com.xiaomi.stats.awb.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/cct-semantic-source/odm/lib64/camera/components/com.xiaomi.stats.awb.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/com.xiaomi.stats.awb.so", "sha256": "b929d774e4ed8733bed615a662b03b45dc40e7e6fad2585ef54f4906324b59ed", "buildId": "2430677333d35c71da550ba4210e9708", "bytes": 101472}, {"file": "libaiawb.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libaiawb.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libaiawb.so", "sha256": "6d1495b781ae8e9dc39b2f36515a390979f088cc6d525f74e9e4a2cb6f5a28c8", "buildId": "25b56ee7c29491cec5d13bbb6df77d6e20f97000", "bytes": 12594864}, {"file": "libmituning_datacenter.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libmituning_datacenter.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_datacenter.so", "sha256": "ac2fe5407da3ee11a39c8560e31c1fe2518b2182619c29121f51f8246cc933db", "buildId": "a79ce2a2139af77388a5d0777fd249e4", "bytes": 433448}, {"file": "libmituning_datacenter_base.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libmituning_datacenter_base.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_datacenter_base.so", "sha256": "43461244ae4e2ae9a1ce1727cc2cfcdf4f71bda9b08d26d8f49c49055a54ead6", "buildId": "3e302bff584f2e0eef756ed4d5fede4058cde37a", "bytes": 526648}, {"file": "libmituning_utils.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libmituning_utils.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_utils.so", "sha256": "8bca33e0064ed6b056d1a44f07b648eb097d8f35e404a9b1db1b73ab19be07d4", "buildId": "487a877269a70b3fa1fb39486e685902ae887b59", "bytes": 182504}, {"file": "libprotobuf-cpp-full-21.12.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/vendor/lib64/libprotobuf-cpp-full-21.12.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libprotobuf-cpp-full-21.12.so", "sha256": "9f41431b783d0ee0c73df0d25fe66693c77d4ad04270ced4a72140a88bc6f747", "buildId": "fd55f0df59881c2a56bb0424133404a1", "bytes": 2284384}], "slots": [{"offset": 16, "name": "_Z9AWBCreateP16MiAWBCreateParam", "va": 2025636}, {"offset": 24, "name": "_Z11AWBGetParamP13MiAWBGetParam", "va": 2025124}, {"offset": 32, "name": "_Z11AWBSetParamP13MiAWBSetParam", "va": 2024908}, {"offset": 40, "name": "_Z10AWBProcessP17MiAWBProcessInputP18MiAWBProcessOutput", "va": 2025340}, {"offset": 48, "name": "_Z10AWBDestroyP17MiAWBDestroyParam", "va": 2026432}], "imports": [{"got": 4190144, "name": "AiAwbGetVersion"}, {"got": 4197256, "name": "_ZN9MI_TUNING19iMiTuningDataCenter21GetMiTuningDataCenterEv"}, {"got": 4199720, "name": "_ZN6google8protobuf8internal20AddDescriptorsRunnerC1EPKNS1_15DescriptorTableE"}], "table": 4861304};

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
 const dc=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_datacenter.so','a79ce2a2139af77388a5d0777fd249e4');
 const root=dc.base.add(0x211bf);if(root.readUtf8String()!=='/odm/etc/camera/mi_tuning')throw Error('Source tuning root');
 const protection=Process.findRangeByAddress(root).protection;if(!Memory.protect(root,24,'rw-'))throw Error('Root protection');root.writeUtf8String('/data/vendor/lcpref');Memory.protect(root,24,protection);
 send({event:'original-preference-root',root:'/data/vendor/lcpref',sourcePreferenceAndLinks:true,otherTuning:'target-original'});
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

;(async()=>{try{const result=await rpc.exports.load();send({event:"__leica_ready__",result});}catch(error){send({event:"__leica_failed__",error:String(error),stack:error.stack});}})();
