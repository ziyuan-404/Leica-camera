'use strict';
// Read-only observer of the frozen official M9 RAW SDK; no pixel reads or writes.
const path='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_rawembedder.so';
const buildId='4f 4f f6 a1 e5 5f a6 c8 ab 7d aa 69 47 29 29 b9 8d 0d fe 6f';
const heads=[[0x477ec,'fc6fbaa9fa6701a9f85f02a9f65703a9'],[0x4b4d0,'e80f19fcfc6f01a9fa6702a9f85f03a9'],[0x44450,'fc0f1af8fa6701a9f85f02a9f65703a9']];
const profiles=new Map(),hooks=[];let installed=false,disabled=false,count=0;
const log=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);
const tag=Memory.allocUtf8String('LeicaColorDiag');
function emit(e){if(count++>=240)return;log(4,tag,Memory.allocUtf8String(JSON.stringify({timeMs:Date.now(),pid:Process.id,thread:Process.getCurrentThreadId(),...e})));}
function safe(f){try{f();}catch(e){emit({event:'COLOR_RAW_UNAVAILABLE',reason:String(e)});}}
function shape(p){if(p.isNull())return null;const b=p.add(0x10).readPointer(),end=p.add(0x18).readPointer();if(end.sub(b).toUInt32()!==16)return null;return[Number(b.readU64().toString()),Number(b.add(8).readU64().toString())];}
function install(m){
 if(installed||disabled||m.path!==path)return;
 try{
  if(Memory.scanSync(m.base,0x1000,buildId).length!==1)throw Error('SDK build ID');
  // Existing CFA hooks patch live entry bytes. Attest the same frozen ELF file,
  // keeping its mapped build ID check; these VAs equal file offsets in this SDK.
  const file=new File(path,'rb');
  try{for(const[a,h]of heads){file.seek(a,0);const actual=Array.from(new Uint8Array(file.readBytes(16)),x=>x.toString(16).padStart(2,'0')).join('');if(actual!==h)throw Error('SDK file code guard');}}finally{file.close();}
 }catch(e){disabled=true;emit({event:'COLOR_RAW_ABI_REJECTED',reason:String(e)});return;}
 installed=true;
 hooks.push(Interceptor.attach(m.base.add(0x477ec),{onEnter(a){this.key=a[0].toString();safe(()=>{const p=a[3];this.profile={sensorType:p.add(24).readS32(),sensorMode:p.add(28).readS32(),rawType:p.add(0x2ae8).readS32(),width:p.add(8).readS32(),height:p.add(12).readS32()};});},onLeave(r){if(this.profile&&r.toInt32()===0){if(profiles.size>=32)profiles.clear();profiles.set(this.key,this.profile);emit({event:'COLOR_RAW_INIT',...this.profile});}}}));
 hooks.push(Interceptor.attach(m.base.add(0x4b4d0),{onEnter(a){safe(()=>{const p=a[0],profile=profiles.get(p.toString());emit({event:'COLOR_RAW_RUN',profile:profile||null,physicalBayer:p.add(0x454).readS32(),width:p.add(0x444).readS32(),height:p.add(0x440).readS32(),stride:p.add(0x400).readS32(),black:Array.from({length:4},(_,i)=>p.add(0x404+i*4).readS32()),white:Array.from({length:4},(_,i)=>p.add(0x414+i*4).readS32()),encoderPresent:!p.add(0xa8).readPointer().isNull(),decoderPresent:!p.add(0xb8).readPointer().isNull()});});}}));
 hooks.push(Interceptor.attach(m.base.add(0x44450),{onEnter(a){safe(()=>{const p=a[0];this.shapes={inputShape:shape(p.add(0x20).readPointer()),outputShape:shape(p.add(0x30).readPointer())};});},onLeave(r){if(this.shapes)emit({event:'COLOR_RAW_PACK_RETURN',result:r.toInt32(),...this.shapes});}}));
 emit({event:'COLOR_RAW_OBSERVER_READY',readOnly:true,pixelsCollected:false});
}
for(const m of Process.enumerateModules())install(m);
Process.attachModuleObserver({onAdded(m){install(m);}});
emit({event:'COLOR_RAW_OBSERVER_STATUS',installed,disabled,readOnly:true,coverage:'official M9 RAW SDK; M3 may use another path'});
send({event:'__leica_ready__',result:{readOnly:true,installed,disabled}});
