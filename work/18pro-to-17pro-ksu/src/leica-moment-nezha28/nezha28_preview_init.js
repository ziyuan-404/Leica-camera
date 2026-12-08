'use strict';
// Original Nezha preview plugin load check only; no instances or frame processing.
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
const ns = create(ctext('nezha28_preview_load_trial'), ctext(directory), ctext(''), 1, ctext(directory), ptr(0));
if (ns.isNull()) throw new Error('Namespace: '+lastError());
if (!link(ns, ptr(0), ctext('libc.so:libm.so:libdl.so:liblog.so:libc++_shared.so:libOpenCL.so:libcutils.so:libutils.so:libcamera_metadata.so:libcom.xiaomi.pluginutils.so:libcom.xiaomi.metadatautils.so:libcom.xiaomi.debug.so:com.xiaomi.camdfx.so:libcamlog.so:libcom.xiaomi.cam.miexifmgr.so:libcameraopt_stub.so:libc++.so:libmpbase.so:libnativewindow.so:libui.so:libEGL.so:libGLESv3.so:libMiPhotoFilter.so')))
  throw new Error('Namespace link: '+lastError());
const ext = Memory.alloc(48); ext.writeByteArray(new Uint8Array(48)); ext.writeU64(0x200); ext.add(40).writePointer(ns);
const handle = load(ctext(directory+'/com.xiaomi.plugin.mileicafilter.so'), 2, ext);
if (handle.isNull()) throw new Error('Preview load: '+lastError());

const initAddr=symbol(handle,ctext('_ZN19MiLeicaFilterPlugin10initializeEP10CreateInfo16MiaNodeInterface'));
const caller=Process.findModuleByAddress(initAddr);
if(caller.path!==directory+'/com.xiaomi.plugin.mileicafilter.so')throw new Error('Unexpected caller');
if(caller.base.add(0x12028).readU32()!==0xd503233f)throw new Error('Factory guard');
const factory=new NativeFunction(caller.base.add(0x12028),'pointer',['pointer']);
const destroy=new NativeFunction(symbol(handle,ctext('_ZN19MiLeicaFilterPluginD0Ev')),'void',['pointer']);
const initialize=new NativeFunction(initAddr,'int',['pointer','pointer','pointer']);
const instance=factory(ptr(0));
let initialized=false;
const target=Process.getModuleByName('com.xiaomi.plugin.mileicafilter.so');
if(target.path===caller.path)throw new Error('Source confused with target');
const targetInit=target.getExportByName('_ZN19MiLeicaFilterPlugin10initializeEP10CreateInfo16MiaNodeInterface');
const hook=Interceptor.attach(targetInit,{onEnter(args){
 if(initialized)return;
 const status=initialize(instance,args[1],args[2]);
 initialized=status===0;
 send({event:'preview-original-initialized',status,algoMode:instance.add(0xd0).readU32(),legendMode:instance.add(0x26).readU8(),previewTested:false});
}});
send({event:'ready',pid:Process.id,waitingFor:'real Leica initialization'});
rpc.exports={stop(){hook.detach();destroy(instance);return {initialized,libraryClosed:close(handle)===0,previewTested:false};}};
