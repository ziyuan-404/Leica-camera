'use strict';
// Observe only original source calls. No NativeFunction calls into camera code,
// metadata/return writes, scheduling changes, or pixel reads.
const spec=/*SPEC*/null;
const hooks=[],seen=new Set(),counts={},contexts=new Map(),attestations=[];
let stopped=false,active=0,sequence=0,total=0,errors=0;
const log=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);
const tag=Memory.allocUtf8String('LeicaSensorMode');
function emit(row){if(total++<1600)log(4,tag,Memory.allocUtf8String(JSON.stringify({timeMs:Date.now(),pid:Process.id,thread:Process.getCurrentThreadId(),...row})));}
function hex(bytes){return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');}
function sensorSpanWithin(value,n,base,length){
 const mask=0x00ffffffffffffffn,address=BigInt(value.toString())&mask,start=BigInt(base.toString())&mask;
 return Number.isSafeInteger(n)&&n>=0&&n<=1048576&&address!==0n&&address>=start&&address+BigInt(n)<=start+BigInt(length)&&address+BigInt(n)<=mask;
}
function span(p,n){const address=p.and(ptr('0x00ffffffffffffff'));if(address.isNull())throw Error('null');const r=Process.findRangeByAddress(address);if(!r||!r.protection.includes('r')||!sensorSpanWithin(address,n,r.base,r.size))throw Error('unreadable span');return p;}
function metadata(shared){return span(shared,16).readPointer().toString();}
function sensorSnapshot(priv){
 // Only in checkInputParamValid's synchronous invocation: its caller owns both
 // the live private object and frame array. Do not retain any of these pointers.
 const count=span(priv.add(0x5f3c),4).readU32();if(count<1||count>16)throw Error('frame count outside 1..16');
 const frames=span(priv.add(0x5b60),8).readPointer();
 return {count,startModeS32:span(priv.add(0x7ac),4).readS32(),frameArray:frames.toString(),
  expectedModes:Array.from({length:count},(_,i)=>span(priv.add(0x4d84+56*i),4).readS32()),
  actualModes:Array.from({length:count},(_,i)=>span(frames.add(0x74+0x5bc0*i),4).readS32())};
}
function output(row){if(row.output==='int')return {outS32:span(row.out,4).readS32()};if(row.output==='info')return {outDefined48To71:hex(span(row.out.add(48),24).readByteArray(24))};return {};}
function install(m){
 if(stopped)return;const identity=spec.find(s=>s.path===m.path);if(!identity||seen.has(m.base.toString()))return;
 try{
  const file=new File(m.path,'rb');let bytes;try{bytes=file.readBytes(identity.bytes+1);}finally{file.close();}
  if(bytes.byteLength!==identity.bytes||Checksum.compute('sha256',bytes)!==identity.sha256)throw Error('full source SHA256');
  if(Memory.scanSync(m.base,0x1000,identity.buildId.match(/../g).join(' ')).length!==1)throw Error('mapped BuildID');
  // Existing verified scripts may already interpose these entries. Attest the
  // frozen file and export VA, then report live bytes without undoing its hook.
  const entries=identity.entries.map(e=>{
   if((e.symbol&&!m.getExportByName(e.symbol).equals(m.base.add(e.va)))||hex(bytes.slice(e.fileOffset,e.fileOffset+32))!==e.head)throw Error('file entry '+e.kind);
   const liveHead=hex(span(m.base.add(e.va),32).readByteArray(32));
   return {kind:e.kind,va:e.va,fileOffset:e.fileOffset,fileHead:e.head,liveHead,fileEntryGuardVerified:true,liveEntryMatchesFile:liveHead===e.head};
  });
  attestations.push({path:m.path,entries});
  seen.add(m.base.toString());
  for(const e of identity.entries){
   if(e.instructionOnly){hooks.push(Interceptor.attach(m.base.add(e.va),{onEnter(){
    if(stopped)return;const stack=contexts.get(Process.getCurrentThreadId()),scope=stack&&stack[stack.length-1];
    if(!scope||scope.kind!=='GetSmartAeInfo')return;
    const key='SmartAeFindReturn',n=(counts[key]||0)+1;counts[key]=n;if(n>80)return;
    try{const p=span(this.context.sp,32);emit({event:'smartae-real-find-return',n,parent:scope,tag:p.readU32(),type:p.add(8).readS32(),count:p.add(16).readU64().toString(),data:p.add(24).readPointer().toString(),descriptorAddress:p.toString(),pixelsCollected:false});}
    catch(error){errors++;emit({event:'sensor-mode-read-error',kind:e.kind,error:String(error)});}
   }}));continue;}
   hooks.push(Interceptor.attach(m.base.add(e.va),{
   onEnter(args){
    if(stopped)return;
    this.entered=true;active++;this.tid=Process.getCurrentThreadId();
    const key=identity.path+':'+e.kind,n=(counts[key]||0)+1;counts[key]=n;
    const stack=contexts.get(this.tid)||[];this.parent=stack.length?stack[stack.length-1]:null;
    this.id=++sequence;this.isProcessor=identity.role!=='helper';
    this.trackContext=this.isProcessor||e.kind==='GetSmartAeInfo';
    if(this.trackContext){this.contextRow={id:this.id,kind:e.kind,self:args[0].toString(),priv:e.privArg===undefined?(this.parent?this.parent.priv:null):args[e.privArg].toString()};stack.push(this.contextRow);contexts.set(this.tid,stack);}
    this.detail=n<=80; if(!this.detail)return;
    try{
     this.row={id:this.id,n,kind:e.kind,path:m.path,self:args[0].toString(),caller:this.returnAddress.toString(),parent:this.parent};
     if(this.isProcessor){Object.assign(this.row,this.contextRow);if(e.rawArg!==undefined)this.row.opaquePvArgument=args[e.rawArg].toString();if(e.kind==='getAIspSensorMode')this.row.inputModeS32=args[1].toInt32();if(e.kind==='setFrameParam')this.row.frameIndex=args[3].toUInt32();if(e.kind==='checkInputParamValid')this.row.sensorSnapshot=sensorSnapshot(args[1]);}
     else{this.row.shared=args[1].toString();this.row.metadata=metadata(args[1]);this.row.out=args[2].toString();this.out=args[2];this.output=e.output;}
     emit({event:'sensor-mode-enter',...this.row});
    }catch(error){errors++;emit({event:'sensor-mode-read-error',kind:e.kind,error:String(error)});}
   },
   onLeave(ret){
    if(!this.entered)return;
    try{if(this.detail&&!stopped&&this.row){let out={};if(!this.isProcessor)out=output(this);const result={event:'sensor-mode-return',...this.row,returnS32:ret.toInt32(),...out};if(!this.isProcessor)result.outputSuccess=ret.toInt32()===0;if(e.kind==='checkInputParamValid')result.rawCheckReturnBool=!!(ret.toUInt32()&1);if(e.kind==='getAIspSensorMode')result.mappedModeS32=ret.toInt32();emit(result);}}
    catch(error){errors++;emit({event:'sensor-mode-read-error',kind:e.kind,error:String(error)});}
    finally{if(this.trackContext){const stack=contexts.get(this.tid);if(stack&&stack[stack.length-1]===this.contextRow){stack.pop();if(!stack.length)contexts.delete(this.tid);}else errors++;}active--;}
   }
  }));
  }
  emit({event:'sensor-mode-module-ready',path:m.path,sha256:identity.sha256,buildId:identity.buildId,entries,liveCodeUnchangedClaimed:false,existingHookChainPreserved:true,readOnly:true});
 }catch(error){errors++;emit({event:'sensor-mode-identity-rejected',path:m.path,error:String(error)});}
}
const observer=Process.attachModuleObserver({onAdded:install});
rpc.exports={status(){return {readOnly:true,stopped,active,errors,counts,installed:seen.size,hooks:hooks.length,attestations};},async stop(){stopped=true;observer.detach();for(let i=0;active&&i<200;i++)await new Promise(resolve=>setTimeout(resolve,10));if(active)return {fullyDetached:false,active,requiresRemainLoaded:true};for(const h of hooks.splice(0))h.detach();Interceptor.flush();contexts.clear();return {fullyDetached:true,active,errors,counts,readOnly:true};}};
send({event:'__leica_ready__',result:{readOnly:true,installed:seen.size,hooks:hooks.length,pixelsCollected:false,limits:'Per entry first 80 calls; SensorModeInfo only proven written bytes +48..+71; raw metadata arguments are addresses only.'}});
