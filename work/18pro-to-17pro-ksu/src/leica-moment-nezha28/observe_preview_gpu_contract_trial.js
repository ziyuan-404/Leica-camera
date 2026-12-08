'use strict';
// Read-only original GPU contract. No native calls, image reads, or mutations.
// Source candy keeps its plugin self in x19 at these exact virtual call sites.
const previewGpuSpec = {
  "plugin":{"path":"/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so","buildId":"60ccc9ca97a4613ab439501e5c67698f","sha256":"b98e4422ce7991d8ac55f2ec6eb88da0d08c1aad1752b90073819bb3ffe8c566","vptr":133304},
  "algorithm":{"path":"/odm/lib64/libMiPhotoFilter.so","buildId":"4b794e016e909081d93161413cabdf485587e7ba","sha256":"2007fbc50d3eef06eac929133a5506c5aa3540c3619968cdec61f5691c9a9269","vptr":1079480},
  "entries":[
    {"kind":"configure","va":415300,"head":"fd7bbea9fc0b00f9fd030091ff0308d1","slot":80,"caller":67912,"returnsBoolean":true},
    {"kind":"upload","va":419788,"head":"ff8301d1fd7b05a9fd430191a0031ff8","slot":48,"caller":67980,"returnsBoolean":true},
    {"kind":"process","va":424376,"head":"ff0303d1fd7b0ba9fdc3029148d03bd5","slot":96,"caller":68032,"returnsBoolean":false}
  ],
  "limits":{"selfs":16,"details":96,"intervalMs":10000,"lutDetails":32,"lutBytes":14739,"scriptBytes":1024}
};
function previewGpuBranch(configured,bypass,format){
  const notToFbo=(format&0xf00)!==0x100;
  return {notToFbo,copyBranch:(!configured&&notToFbo)||!!bypass};
}
function previewGpuLut(bytes){
  if(bytes.length!==14739)throw new Error('Original LUT size');
  let hash=0x811c9dc5,equal=0,maxChannelDelta=0;
  for(const b of bytes)hash=Math.imul(hash^b,0x1000193)>>>0;
  for(let i=0;i<bytes.length;i+=3){
    const d=Math.max(bytes[i],bytes[i+1],bytes[i+2])-Math.min(bytes[i],bytes[i+1],bytes[i+2]);
    if(d===0)equal++;if(d>maxChannelDelta)maxChannelDelta=d;
  }
  return {fnv1a32:hash,bytes:bytes.length,triplets:4913,equalTriplets:equal,maxChannelDelta,
    allTripletsEqual:equal===4913,interpretation:'Byte triplets only; shader/output grayscale still requires native path and pixels.'};
}
function previewGpuClaim(ledger,key,signature,now,limit=96){
  if(!Object.prototype.hasOwnProperty.call(ledger,key)&&Object.keys(ledger).length>=16)return false;
  const old=ledger[key]||(ledger[key]={signature:null,time:-Infinity,count:0});
  if(old.count>=limit||(old.signature===signature&&now-old.time<10000))return false;
  old.signature=signature;old.time=now;old.count++;return true;
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:previewGpuSpec,branch:previewGpuBranch,lut:previewGpuLut,claim:previewGpuClaim};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const state={stopped:false,hooks:[],errors:0,details:0,lutDetails:0,active:0,calls:{},returns:{},copyPredictions:0,gpuPredictions:0};
  const modules={},installed=new Set(),timers=new Set(),ledger={},lutLedger={};let sequence=0;
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read bound');
    const a=p.and(ptr('0x00ffffffffffffff'));
    if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/alignment');
    const end=a.add(n);let cursor=a;
    for(let i=0;i<8;i++){
      const r=Process.findRangeByAddress(cursor);
      if(!r||!r.protection.includes('r')||cursor.compare(r.base)<0||cursor.compare(r.base.add(r.size))>=0)throw new Error('Unreadable span');
      if(end.compare(r.base.add(r.size))<=0)return p;
      cursor=r.base.add(r.size);
    }throw new Error('Range count');
  }
  function bytes(p,n){return new Uint8Array(check(p,n).readByteArray(n));}
  function hex(p,n){return Array.from(bytes(p,n),x=>x.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=check(m.base,64,8);
    if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(!Number.isSafeInteger(off)||off<0||off>4096||size!==56||count>32)throw new Error('ELF header bound');
    for(let i=0;i<count;i++){
      const ph=check(b.add(off+i*size),56,8);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());
      if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bound');
      const notes=check(b.add(va),n,4);
      for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;
      }
    }throw new Error('Build ID absent');
  }
  function fail(stage,e){state.errors++;if(state.errors<=8)send({event:'preview-gpu-contract-error',stage,error:String(e),readOnly:true});}
  function stripped(p){try{return p.strip();}catch(_){return p;}}
  function identity(m,s){
    const current=Process.findModuleByAddress(m.base);
    return current&&current.path===s.path&&current.base.equals(m.base)&&buildId(current)===s.buildId;
  }
  function filterState(p){
    check(p,0x38,8);const a=modules.algorithm;
    if(!p.readPointer().equals(a.base.add(previewGpuSpec.algorithm.vptr)))throw new Error('GPU filter vptr');
    for(const e of previewGpuSpec.entries)
      if(!stripped(check(p.readPointer().add(e.slot),8,8).readPointer()).equals(a.base.add(e.va)))throw new Error('GPU virtual slot');
    const configured=!!p.add(0x28).readU8(),bypass=!!p.add(0x2a).readU8(),format=p.add(0x2c).readU32();
    return {filter:p.toString(),vptr:p.readPointer().toString(),configured,bypass,format,
      context:p.add(0x10).readPointer().toString(),synchronous:!p.add(0x29).readU8(),...previewGpuBranch(configured,bypass,format)};
  }
  function pluginState(p,filter){
    check(p,0xd4,8);if(!p.readPointer().equals(modules.plugin.base.add(previewGpuSpec.plugin.vptr)))throw new Error('Plugin x19 vptr');
    if(!p.add(0x90).readPointer().equals(filter))throw new Error('Plugin filter ownership');
    return {self:p.toString(),mode:p.add(0xd0).readU32(),legend:p.add(0x26).readU8(),frame:p.add(0x14).readU32(),
      flags:p.add(8).readU32(),parameterMode:p.add(0x70).readU32(),pluginBypass:!!p.add(0x20).readU8(),
      parameterChanged:!!p.add(0x98).readU8(),lut:p.add(0xa0).readPointer().toString(),shading:p.add(0xa8).readPointer().toString()};
  }
  function frame(p){
    check(p,0x30,8);return {pointer:p.toString(),clientBuffer:p.readPointer().toString(),textureWord:p.add(8).readPointer().toString(),
      stride0:p.add(0x10).readU32(),stride1:p.add(0x14).readU32(),width:p.add(0x18).readU32(),height:p.add(0x1c).readU32(),
      field20:p.add(0x20).readPointer().toString(),crop:p.add(0x28).readPointer().toString(),pixelsRead:false};
  }
  function script(p){
    check(p,24,8);const tag=p.readU8(),n=(tag&1)?Number(p.add(8).readU64()):tag>>>1;
    if(!Number.isSafeInteger(n)||n<0||n>previewGpuSpec.limits.scriptBytes)throw new Error('Script length');
    const data=(tag&1)?p.add(16).readPointer():p.add(1);return n?check(data,n).readUtf8String(n):'';
  }
  function lut(p){
    const out=new Uint8Array(previewGpuSpec.limits.lutBytes);
    for(let off=0;off<out.length;off+=4096)out.set(bytes(p.add(off),Math.min(4096,out.length-off)),off);
    return previewGpuLut(out);
  }
  function install(){
    if(state.stopped||!modules.plugin||!modules.algorithm)return;
    const p=modules.plugin,a=modules.algorithm,key=a.base.toString();if(installed.has(key))return;
    try{
      if(!identity(p,previewGpuSpec.plugin)||!identity(a,previewGpuSpec.algorithm))throw new Error('Source identity');
      for(const e of previewGpuSpec.entries){
        if(hex(a.base.add(e.va),16)!==e.head)throw new Error('Whole entry '+e.kind);
        const target=stripped(check(a.base.add(previewGpuSpec.algorithm.vptr+e.slot),8,8).readPointer());
        if(!target.equals(a.base.add(e.va)))throw new Error('Relocated virtual slot '+e.kind);
      }
      installed.add(key);
      for(const e of previewGpuSpec.entries){
        state.calls[e.kind]=0;state.returns[e.kind]=0;
        const listener=Interceptor.attach(a.base.add(e.va),{
          onEnter(args){
            this.observed=false;if(state.stopped||!stripped(this.returnAddress).equals(p.base.add(e.caller)))return;
            try{
              const before=filterState(args[0]),owner=pluginState(this.context.x19,args[0]);
              if(owner.mode!==1||![1,2].includes(owner.legend))return;
              this.observed=true;this.self=args[0];this.kind=e.kind;this.id=++sequence;
              state.calls[e.kind]++;state.active++;
              if(e.kind==='process'){if(before.copyBranch)state.copyPredictions++;else state.gpuPredictions++;}
              const geometry=e.kind==='process'?{input:frame(args[1]),output:frame(args[2])}:null;
              const signature=JSON.stringify({kind:e.kind,legend:owner.legend,parameterMode:owner.parameterMode,...before,
                input:geometry?{width:geometry.input.width,height:geometry.input.height,stride0:geometry.input.stride0,stride1:geometry.input.stride1}:null});
              this.detail=state.details<previewGpuSpec.limits.details&&previewGpuClaim(ledger,e.kind+':'+before.filter,signature,Date.now());
              if(!this.detail)return;
              state.details++;this.record={id:this.id,kind:e.kind,thread:this.threadId,timeMs:Date.now(),...owner,before,geometry};
              if(e.kind==='configure')this.record.script=script(args[1]);
              if(e.kind==='upload'){
                this.record.upload={data:args[1].toString(),size:args[2].toInt32(),index:args[3].toInt32(),channels:args[4].toInt32(),format:args[5].toInt32()};
                if(this.record.upload.size===17&&this.record.upload.channels===3&&this.record.upload.format===512&&
                  state.lutDetails<previewGpuSpec.limits.lutDetails&&previewGpuClaim(lutLedger,before.filter+':'+owner.legend,args[1].toString(),Date.now(),16)){
                  state.lutDetails++;this.record.lut=lut(args[1]);
                }
              }
              send({event:'preview-gpu-contract-enter',...this.record,readOnly:true});
            }catch(error){fail('enter-'+e.kind,error);}
          },
          onLeave(ret){
            if(!this.observed)return;
            state.returns[e.kind]++;state.active--;
            if(state.stopped||!this.detail)return;
            try{send({event:'preview-gpu-contract-return',...this.record,after:filterState(this.self),
              returnBoolean:e.returnsBoolean?!!(ret.toUInt32()&1):null,
              returnStatusMeaningful:e.returnsBoolean,processReturnIsNotAStatus:e.kind==='process',readOnly:true});}
            catch(error){fail('leave-'+e.kind,error);}
          }
        });state.hooks.push({kind:e.kind,listener,base:key});
      }
      send({event:'preview-gpu-contract-ready',pluginBase:p.base.toString(),algorithmBase:key,spec:previewGpuSpec,
        nativeCalls:false,metadataWritten:false,imageRead:false,readOnly:true});
    }catch(error){fail('install',error);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){
    for(const name of ['plugin','algorithm'])if(m.path===previewGpuSpec[name].path){
      modules[name]=m;const timer=setTimeout(()=>{timers.delete(timer);install();},100);timers.add(timer);
    }
  },onRemoved(m){
    for(const name of ['plugin','algorithm'])if(modules[name]&&modules[name].base.equals(m.base)){
      state.stopped=true;send({event:'preview-gpu-contract-removed',path:m.path,base:m.base.toString(),listenersRetainedUntilProviderRestart:true,readOnly:true});
    }
  }});
  function snapshot(){return {stopped:state.stopped,errors:state.errors,details:state.details,lutDetails:state.lutDetails,active:state.active,
    calls:{...state.calls},returns:{...state.returns},copyPredictions:state.copyPredictions,gpuPredictions:state.gpuPredictions,
    retainedListeners:state.hooks.length,detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,
    actualGpuOutputProven:false,imageQualityAccepted:false,readOnly:true};}
  globalThis.nezha28PreviewGpuContractObserver={snapshot,stop(){state.stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();return snapshot();}};
  rpc.exports={stop(){return globalThis.nezha28PreviewGpuContractObserver.stop();}};
  send({event:'preview-gpu-contract-observer-ready',readOnly:true,nativeCalls:false,metadataWritten:false,imageRead:false});
}
