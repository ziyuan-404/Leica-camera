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

const aecSpec={"rows": [{"file": "libmiaec.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmiaec.so", "buildId": "60149ae6182948ddcd9305302ba38bd5d7908f7c", "sha256": "ed4306004513155c95e08260c789e9b0f704b758617d2699027f5ec8b27c10f0"}, {"file": "com.xiaomi.stats.aec.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/com.xiaomi.stats.aec.so", "buildId": "67800205035694d8d125f9fd7e787a7b", "sha256": "017911ccc31b66e211ca2aa5b058ace608ab5e4b7e120d5437fa66a6d2466c68"}, {"file": "libmituning_datacenter.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmituning_datacenter.so", "buildId": "a79ce2a2139af77388a5d0777fd249e4", "sha256": "ac2fe5407da3ee11a39c8560e31c1fe2518b2182619c29121f51f8246cc933db"}, {"file": "libmituning_datacenter_base.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmituning_datacenter_base.so", "buildId": "3e302bff584f2e0eef756ed4d5fede4058cde37a", "sha256": "43461244ae4e2ae9a1ce1727cc2cfcdf4f71bda9b08d26d8f49c49055a54ead6"}, {"file": "libmituning_utils.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmituning_utils.so", "buildId": "487a877269a70b3fa1fb39486e685902ae887b59", "sha256": "8bca33e0064ed6b056d1a44f07b648eb097d8f35e404a9b1db1b73ab19be07d4"}, {"file": "libprotobuf-cpp-full-21.12.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libprotobuf-cpp-full-21.12.so", "buildId": "fd55f0df59881c2a56bb0424133404a1", "sha256": "9f41431b783d0ee0c73df0d25fe66693c77d4ad04270ced4a72140a88bc6f747"}], "entryHead": "f657bda9f44f01a9fd7b02a9fd830091", "interfaceHead": "3f2303d5fd7bbea9f44f01a9fd030091", "createHead": "3f2303d5fd7bbaa9fc6f01a9fa6702a9", "destroyHead": "3f2303d5ffc301d1fd7b01a9fc6f02a9"};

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
 const target=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','55bce53b00e80837e44f9fd845f4ac9e');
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

;(async()=>{try{const result=await rpc.exports.load();send({event:"__leica_ready__",result});}catch(error){send({event:"__leica_failed__",error:String(error),stack:error.stack});}})();
