'use strict';
// Nezha OS4.0.0.28 original caller and algorithm; initialization only, no graph override.
const engine = Process.getModuleByName('libmialgoengine.so');
if (engine.path !== '/odm/lib64/libmialgoengine.so') throw new Error('Engine path');
const retained = [];
function ctext(s) { const p = Memory.allocUtf8String(s); retained.push(p); return p; }
const libdl = Module.load('libdl_android.so');
const create = new NativeFunction(libdl.getExportByName('android_create_namespace'), 'pointer',
  ['pointer','pointer','pointer','uint64','pointer','pointer']);
const link = new NativeFunction(libdl.getExportByName('android_link_namespaces'), 'bool', ['pointer','pointer','pointer']);
const load = new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'), 'pointer', ['pointer','int','pointer']);
const symbol = new NativeFunction(Module.getGlobalExportByName('dlsym'), 'pointer', ['pointer','pointer']);
const close = new NativeFunction(Module.getGlobalExportByName('dlclose'), 'int', ['pointer']);
const error = new NativeFunction(Module.getGlobalExportByName('dlerror'), 'pointer', []);
function lastError() { const p = error(); return p.isNull() ? 'no dlerror' : p.readCString(); }
const directory = '/data/vendor/camera/leica-moment-nezha28';
const ns = create(ctext('nezha28_m3_provider_trial'), ctext(directory), ctext(''), 1, ctext(directory), ptr(0));
if (ns.isNull()) throw new Error('Namespace: '+lastError());
if (!link(ns, ptr(0), ctext('libc.so:libm.so:libdl.so:liblog.so:libc++_shared.so:libOpenCL.so:libcutils.so:libutils.so:libcamera_metadata.so:libcom.xiaomi.pluginutils.so:libcom.xiaomi.metadatautils.so:libcom.xiaomi.debug.so:com.xiaomi.camdfx.so:libcamlog.so:libcom.xiaomi.cam.miexifmgr.so:libcameraopt_stub.so:libc++.so')))
  throw new Error('Namespace link: '+lastError());
const ext = Memory.alloc(48); ext.writeByteArray(new Uint8Array(48)); ext.writeU64(0x200); ext.add(40).writePointer(ns);
const handle = load(ctext(directory+'/com.xiaomi.plugin.filmnoise.so'), 2, ext);
if (handle.isNull()) throw new Error('Monopan load: '+lastError());

const destroyAddress=symbol(handle,ctext('_ZN15FilmNoisePluginD0Ev'));
if(destroyAddress.isNull())throw new Error('No deleting destructor');
const caller=Process.findModuleByAddress(destroyAddress);
if(caller.path!==directory+'/com.xiaomi.plugin.filmnoise.so')throw new Error('Unexpected caller');
const monopan=symbol(handle,ctext('MonopanProcess'));
const algorithm=Process.findModuleByAddress(monopan);
if(!algorithm || algorithm.path!==directory+'/libmialgo_monopan.so')throw new Error('Unexpected Monopan');
// Original provider create() body at 0x6874 does not read its this argument.
if(caller.base.add(0x6874).readU32()!==0xd503233f)throw new Error('Factory guard');
const factory=new NativeFunction(caller.base.add(0x6874),'pointer',['pointer']);
const destroy=new NativeFunction(destroyAddress,'void',['pointer']);
let instance=factory(ptr(0));
if(instance.isNull())throw new Error('Factory returned null');
send({event:'filmnoise-created',pid:Process.id,caller:caller.path,algorithm:algorithm.path,processingTested:false});
const initializeAddress=symbol(handle,ctext('_ZN15FilmNoisePlugin10initializeEP10CreateInfo16MiaNodeInterface'));
if(initializeAddress.isNull())throw new Error('No initializer');
const initialize=new NativeFunction(initializeAddress,'int',['pointer','pointer','pointer']);
let initialized=false;
const hooks=[];
const plugin=Process.enumerateModules().find(m=>m.name==='com.xiaomi.plugin.mileicafilter.so');
if(!plugin)throw new Error('Target Leica caller not loaded');
const entries=plugin.enumerateExports().filter(e=>e.type==='function' && e.name.includes('10initializeEP10CreateInfo16MiaNodeInterface'));
if(entries.length!==1)throw new Error('Target initializer not unique');
hooks.push(Interceptor.attach(entries[0].address,{onEnter(args){
  if(initialized)return;
  const status=initialize(instance,args[1],args[2]);
  const bytes=new Uint8Array(instance.add(0x98).readByteArray(168));
  initialized=status===0;
  send({event:'filmnoise-initialized',status,borrowedRealCreateInfo:true,borrowedRealInterface:true,
        initBytes:Array.from(bytes),processingTested:false});
}}));
send({event:'ready',pid:Process.id,waitingFor:'real Leica initialization'});
rpc.exports={stop(){for(const hook of hooks)hook.detach();destroy(instance);instance=ptr(0);const closed=close(handle)===0;return {instanceDestroyed:true,libraryClosed:closed,initialized,processingTested:false};}};
