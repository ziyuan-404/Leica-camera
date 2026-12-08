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
const ns = create(ctext('nezha28_camx_load_trial'), ctext(directory), ctext(''), 1, ctext(directory), ptr(0));
if (ns.isNull()) throw new Error('Namespace: '+lastError());
if (!link(ns, ptr(0), ctext('libc++.so:libcutils.so:liblog.so:libutils.so:libcamxcoreutils.so:libcamxmetadata.so:libcamxsocketserverutil.so:libmetatagwrapper.so:libhardware.so:libhidlbase.so:libhidltransport.so:libcamxcommonutils.so:libcamxods.so:libcamxasyncdumpmanager.so:libcameraopt.so:libcamxsettingsmanager.so:libqti_vndfwk_detect.so:com.xiaomi.camdfx.so:com.xiaomi.customlogger.so:com.xiaomi.stubv1.chi.so:libiqdbgmgr.so:libfastmessage.so:com.xiaomi.stubv1.camx.so:libcdsprpc.so:libutilscallstack.so:com.xiaomi.immunesystem.bigdata.so:libcamera_metadata.so:libcamerabuffer.so:libcamxcsl.so:libcamxcslhw.so:libcamxfdengine.so:libcamximageformatutils.so:libcdsp_default_listener.so:liboischannel.so:libois_channel_stub.so:libprotobuf-cpp-full-21.12.so:libqmi_cci.so:libqmi_common_so.so:libqmi_encdec.so:libsns_direct_channel_stub.so:libsensinghubapi-prop.so:libsensinghubapi.so:libQshQmiIDL.so:libtinyxml2.so:libcameraobserver.so:libmicamGlobalPool.so:libAF.so:libauto_focus_stark.so:libsensinghubsession.so:libsv.so:libz.so:libdl.so:libc.so:libm.so')))
  throw new Error('Namespace link: '+lastError());
const ext = Memory.alloc(48); ext.writeByteArray(new Uint8Array(48)); ext.writeU64(0x200); ext.add(40).writePointer(ns);
const handle = load(ctext(directory+'/camera.qcom.core.so'), 2, ext);
if (handle.isNull()) throw new Error('Preview load: '+lastError());

send({event:'camx-original-loaded',pid:Process.id,hardwareInitialized:false});
rpc.exports={stop(){return {libraryClosed:close(handle)===0,hardwareInitialized:false};}};
