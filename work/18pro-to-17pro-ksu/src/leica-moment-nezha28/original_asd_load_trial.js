'use strict';
// Load and register only. No source algorithm instance, camera graph, or output change.
let asdLoadResult=null;
rpc.exports={load(){
 if(asdLoadResult)throw Error('ASD load once');
 const libdl=Module.load('libdl_android.so');
 const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
 const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
 const dlopen=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
 const dlerror=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
 const shared='libc.so:libm.so:libdl.so:liblog.so:libz.so:libcutils.so:libutils.so:libutilscallstack.so:libcamera_metadata.so:libcom.xiaomi.metadatautils.so:libcom.xiaomi.debug.so:com.xiaomi.camdfx.so:libcamlog.so:libcom.xiaomi.cam.miexifmgr.so:libfastmessage.so:libcameraopt_stub.so:libcameraopt.so:libtinyxml2.so:libui.so:libnativewindow.so:libEGL.so:libGLESv3.so:libc++.so:libmicamera_adapter.so:libsync.so:libhidlbase.so:libhidltransport.so:libvndksupport.so:android.hardware.graphics.allocator-V2-ndk.so:libbinder_ndk.so:libbinder.so:libdmabufheap.so';
 const ns=create(privateFactoryText('nezha28_original_asd_contract'),privateFactoryText(asdSpec.directory),privateFactoryText(''),1,privateFactoryText(asdSpec.directory),ptr(0));
 if(ns.isNull()||!link(ns,ptr(0),privateFactoryText(shared+':libGLESv2.so:libcdsprpc.so:libQnnHtp.so:libQnnSystem.so:libQnnHtpV81Stub.so:libQnnHtpPrepare.so')))throw Error('ASD namespace');
 const ext=Memory.alloc(48);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);privateFactoryRetained.push(ext);
 for(const row of asdSpec.rows){
  const h=dlopen(privateFactoryText(row.path),2,ext);if(h.isNull()){const p=dlerror();throw Error(row.file+': '+(p.isNull()?'unknown':p.readCString()));}
  privateFactoryHandles.push(h);privateFactoryModule(row.path,row.buildId);
 }
 const u=asdSpec.utils,utils=privateFactoryModule(asdSpec.directory+'/libcom.xiaomi.pluginutils.so',u.buildId);
 const ctor=new NativeFunction(privateFactoryGuard(utils,u.ctor),'void',['pointer']);
 const register=new NativeFunction(privateFactoryGuard(utils,u.register),'void',['pointer','pointer','uint','uint']);
 const confirm=new NativeFunction(privateFactoryGuard(utils,u.confirm),'bool',['pointer']);
 const providers=new NativeFunction(privateFactoryGuard(utils,u.providers),'pointer',['pointer','pointer']);
 const type=utils.base.add(u.type),version=utils.base.add(u.version).readU32(),lowest=utils.base.add(u.lowest).readU32();
 if(privateFactoryHex(type,24)!=='18506c7567696e577261706572'+'00'.repeat(11)||version!==1||lowest!==1)throw Error('ASD provider type ABI');
 const row=asdSpec.rows.find(r=>r.file==='com.xiaomi.plugin.asd.so'),m=privateFactoryModule(row.path,row.buildId);
 const manager=Memory.alloc(48);manager.writeByteArray(new Uint8Array(48));privateFactoryRetained.push(manager);ctor(manager);register(manager,type,version,lowest);
 const connect=new NativeFunction(privateFactoryGuard(m,{va:row.connect,head:row.connectHead}),'bool',['pointer']);
 if(!connect(manager)||!confirm(manager))throw Error('Original ASD provider registration');
 const list=providers(manager,type);if(list.isNull()||list.add(16).readU64().toString()!=='1')throw Error('One original ASD provider');
 const node=list.add(8).readPointer();if(node.equals(list)||!node.readPointer().equals(list)||!node.add(8).readPointer().equals(list))throw Error('ASD provider list');
 const provider=node.add(16).readPointer();if(provider.isNull()||!provider.readPointer().equals(m.base.add(row.vptr)))throw Error('ASD provider vptr');
 if(!provider.readPointer().add(0x20).readPointer().equals(privateFactoryGuard(m,row.creator)))throw Error('ASD provider creator slot');
 asdLoadResult={event:'original-asd-private-loaded',libraries:asdSpec.rows.length,provider:provider.toString(),
  algorithmInstancesCreated:0,outputsRouted:false,ordinaryGraphChanged:false,privateGlobalPool:true};send(asdLoadResult);return asdLoadResult;
},stop(){return {loaded:asdLoadResult!==null,outputsRouted:false,algorithmInstancesCreated:0,privateLibrariesResidentUntil:'provider exit'};}};
