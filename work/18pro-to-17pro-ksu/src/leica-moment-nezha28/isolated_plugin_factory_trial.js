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
function privateFactoryLoad(){
 if(privateFactoryAttempted)throw Error('Load attempted already; restart provider before retry');
 privateFactoryAttempted=true;
 const u=isolatedFactorySpec.utils,utils=privateFactoryModule('/odm/lib64/libcom.xiaomi.pluginutils.so',u.buildId);
 const ctor=new NativeFunction(privateFactoryGuard(utils,u.ctor),'void',['pointer']);
 const register=new NativeFunction(privateFactoryGuard(utils,u.register),'void',['pointer','pointer','uint','uint']);
 const confirm=new NativeFunction(privateFactoryGuard(utils,u.confirm),'bool',['pointer']);
 const providers=new NativeFunction(privateFactoryGuard(utils,u.providers),'pointer',['pointer','pointer']);
 const type=utils.base.add(u.type),version=utils.base.add(u.version).readU32(),lowest=utils.base.add(u.lowest).readU32();
 const engine=privateFactoryModule('/odm/lib64/libmialgoengine.so',isolatedFactorySpec.engine.buildId);
 const meta=privateFactoryModule('/odm/lib64/libcom.xiaomi.metadatautils.so','3c38d5e1c4299ddc32bd8cd950c967ff');
 privateFactoryRouteEntries={engine,node:privateFactoryGuard(engine,isolatedFactorySpec.engine.node),
  factory:privateFactoryGuard(engine,isolatedFactorySpec.engine.factory),
  find:privateFactoryGuard(meta,{va:0xdf30,head:'3f2303d5ff0301d1fd7b01a9f51300f9'})};
 if(privateFactoryHex(type,24)!=='18506c7567696e577261706572'+'00'.repeat(11)||version!==1||lowest!==1)
  throw Error('Original provider contract '+JSON.stringify({type:privateFactoryHex(type,24),version,lowest}));
 privateFactoryManagerEntries={ctor,register,confirm,providers,type,version,lowest};
 const libdl=Module.load('libdl_android.so');
 const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
 const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
 const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
 const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
 const shared=['libc.so','libm.so','libdl.so','liblog.so','libz.so','libcutils.so','libutils.so','libcamera_metadata.so',
  'libcom.xiaomi.pluginutils.so','libcom.xiaomi.metadatautils.so','libcom.xiaomi.debug.so','com.xiaomi.camdfx.so',
  'libcamlog.so','libcom.xiaomi.cam.miexifmgr.so','libpostprocinfo.so','libhardware.so','libtinyxml2.so',
  'libfastmessage.so','libmicamera_hal_core.so','libmicamera_adapter.so','libcom.xiaomi.offcamadapter.so','libc++.so','libc++_shared.so','libOpenCL.so','libmpbase.so',
  'libnativewindow.so','libui.so','libEGL.so','libGLESv3.so','libcameraopt_stub.so',
  'libsync.so','libhidlbase.so','libhidltransport.so','libbase.so'];
 const results=[];
 for(const group of isolatedFactorySpec.groups){
  const ns=create(privateFactoryText('leica_isolated_'+group.name),privateFactoryText(group.directory),privateFactoryText(''),1,privateFactoryText(group.directory),ptr(0));
  if(ns.isNull()||!link(ns,ptr(0),privateFactoryText(shared.filter(name=>!group.files.some(file=>file.file===name)).join(':'))))throw Error('Private namespace '+group.name);
  const ext=Memory.alloc(48);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);privateFactoryRetained.push(ext);
  for(const file of group.files){
   const handle=load(privateFactoryText(file.path),2,ext);
   if(handle.isNull()){const e=error();throw Error('Load '+file.path+': '+(e.isNull()?'unknown':e.readCString()));}
   privateFactoryHandles.push(handle);
   const m=privateFactoryModule(file.path,file.buildId);
   if(!file.alias)continue;
   const manager=Memory.alloc(48);manager.writeByteArray(new Uint8Array(48));privateFactoryRetained.push(manager);ctor(manager);
   register(manager,type,version,lowest);
   const empty=providers(manager,type);
   if(empty.isNull()||empty.add(16).readU64().toString()!=='0')throw Error('Original register type '+file.file);
   const connect=new NativeFunction(privateFactoryGuard(m,{va:file.connect,head:file.connectHead}),'bool',['pointer']);
   if(!connect(manager)||!confirm(manager))throw Error('Original source connect/confirm '+file.file);
   const list=providers(manager,type);
   if(list.isNull()||list.add(16).readU64().toString()!=='1')throw Error('Expected one original provider '+file.file);
   const node=list.add(8).readPointer();
   if(node.equals(list)||!node.readPointer().equals(list)||!node.add(8).readPointer().equals(list))throw Error('Original provider list sentinel');
   const provider=node.add(16).readPointer();
   if(provider.isNull()||!provider.readPointer().equals(m.base.add(file.vptr)))throw Error('Original provider vptr '+file.file);
   for(const imported of file.filterImports){
    const bound=m.base.add(imported.slot).readPointer(),owner=Process.findModuleByAddress(bound);
    const expected=group.files.find(f=>f.file==='libMiPhotoFilter.so');
    if(!owner||owner.path!==expected.path||privateFactoryId(owner)!==expected.buildId)throw Error('Private PhotoFilter binding');
   }
   const createAddress=privateFactoryGuard(m,file.creator);
   if(!provider.readPointer().add(0x20).readPointer().equals(createAddress))throw Error('Original provider creator slot');
   privateFactoryProviders.set(file.alias,{provider,canonical:file.canonical,manager,module:m,create:new NativeFunction(createAddress,'pointer',['pointer'])});
   results.push({alias:file.alias,path:m.path,provider:provider.toString(),vptr:provider.readPointer().toString(),filterImports:file.filterImports.length});
  }
 }
 privateFactoryLoaded=true;
 const result={event:'isolated-original-providers-ready',results,graphChanged:false,ordinaryProviderChanged:false,requiresProviderRestartBeforeUnload:true};send(result);return result;
}
function privateFactoryAddM9(){
 const file=isolatedFactorySpec.m9,m=privateFactoryModule(file.path,file.buildId);
 const {ctor,register,confirm,providers,type,version,lowest}=privateFactoryManagerEntries;
 if(privateFactoryProviders.has(file.alias))throw Error('M9 provider registered once');
 const manager=Memory.alloc(48);manager.writeByteArray(new Uint8Array(48));privateFactoryRetained.push(manager);ctor(manager);
 register(manager,type,version,lowest);
 const connect=new NativeFunction(privateFactoryGuard(m,{va:file.connect,head:file.connectHead}),'bool',['pointer']);
 if(!connect(manager)||!confirm(manager))throw Error('Original M9 private connect');
 const list=providers(manager,type);
 if(list.isNull()||list.add(16).readU64().toString()!=='1')throw Error('One source M9 provider');
 const provider=list.add(8).readPointer().add(16).readPointer();
 if(provider.isNull()||!provider.readPointer().equals(m.base.add(file.vptr)))throw Error('Source M9 provider vptr');
 const address=privateFactoryGuard(m,file.creator);
 if(!provider.readPointer().add(0x20).readPointer().equals(address))throw Error('Source M9 creator slot');
 privateFactoryProviders.set(file.alias,{provider,canonical:file.canonical,manager,module:m,create:new NativeFunction(address,'pointer',['pointer'])});
 const result={event:'isolated-original-m9-provider-ready',path:m.path,provider:provider.toString()};send(result);return result;
}
function privateFactoryString(p){
 const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;
 if(!Number.isSafeInteger(n)||n<0||n>256)throw Error('Factory string bound');
 return n===0?'':(long?p.add(16).readPointer():p.add(1)).readUtf8String(n);
}
function privateFactoryArm(){
 if(!privateFactoryLoaded||privateFactoryHooks.length)throw Error('Load before arm, once');
 const e=privateFactoryRouteEntries;
 const find=new NativeFunction(e.find,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const keys={module:privateFactoryText('xiaomi.app.module'),legend:privateFactoryText('com.xiaomi.sessionparams.legendMode')};
 const original=new NativeFunction(e.factory,'pointer',['pointer','pointer']);
 privateFactoryHooks.push(Interceptor.attach(e.node,{
  onEnter(args){
   this.thread=Process.getCurrentThreadId();let scope=null;
   try{
    const p=args[1],metadata=p.add(0x40).readPointer();
    scope={type:p.readU32(),operation:p.add(4).readU32(),module:null,legend:null};
    if(!metadata.isNull())for(const [name,key] of Object.entries(keys)){
     const x=find(metadata,key),n=Number(x[4].toString());
     scope[name]=n===1?(x[2]===1?x[5].readS32():x[2]===0?x[5].readU8():null):null;
    }
   }catch(error){send({event:'isolated-factory-scope-error',error:String(error)});}
   const stack=privateFactoryScopes.get(this.thread)||[];stack.push(scope);privateFactoryScopes.set(this.thread,stack);
  },
  onLeave(){const stack=privateFactoryScopes.get(this.thread);if(stack){stack.pop();if(!stack.length)privateFactoryScopes.delete(this.thread);}}
 }));
 const replacement=new NativeCallback((self,namePointer)=>{
  try{
   const stack=privateFactoryScopes.get(Process.getCurrentThreadId()),scope=stack&&stack[stack.length-1];
   const name=privateFactoryString(namePointer),choice=privateFactoryChoice(scope,name);
   if(choice===null)return original(self,namePointer);
   const source=privateFactoryProviders.get(choice);if(!source)throw Error('Private provider absent '+choice);
   const wrapper=source.create(source.provider);
   if(wrapper.isNull())throw Error('Original creator returned null');
   const owner=Process.findModuleByAddress(wrapper.readPointer());
   if(!owner||!owner.base.equals(source.module.base))throw Error('Original wrapper owner differs');
   send({event:'isolated-original-wrapper',name,choice,scope,path:owner.path,wrapper:wrapper.toString()});return wrapper;
  }catch(error){send({event:'isolated-factory-route-error',error:String(error)});return ptr(0);}
 },'pointer',['pointer','pointer']);
 privateFactoryRetained.push(replacement,original);Interceptor.replace(e.factory,replacement);
 send({event:'isolated-factory-route-ready',ordinaryModesUnchanged:true,metadataWrites:0});
}
rpc.exports={load:privateFactoryLoad,addm9:privateFactoryAddM9,arm:privateFactoryArm,stop(){return {loaded:privateFactoryLoaded,providers:privateFactoryProviders.size,residentHandles:privateFactoryHandles.length,requiresProviderRestartBeforeScriptUnload:privateFactoryHandles.length>0};}};
send({event:'isolated-factory-trial-ready',loadsNothingUntilRpcLoad:true});
