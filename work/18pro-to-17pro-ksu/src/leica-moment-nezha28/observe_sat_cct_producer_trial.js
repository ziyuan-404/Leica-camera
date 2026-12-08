'use strict';
// Read-only whole-entry producer observation; no cache feeds the delayed ST request.
const satCctSpec={
  detailLimit:128,initialDetails:32,periodicCalls:60,payloadLimit:48,
  modules:[
    {role:'target_awb_core',path:'/odm/lib64/camera/components/libawbcore.so',buildId:'df2a18bce837918fce159d0992dfe3ce85874ebe',
      sha256:'fc8a0ff6b8e626deee23a33c7d9313578882054e852e905be09a68b1bc740775',entries:[
        {kind:'process',va:0x1ca1fc,head:'ff4301d1f70b00f9f65702a9f44f03a9'},
        {kind:'getter',va:0x1c7bdc,head:'ff8304d1ea6300fde9230d6dfc5f0ea9'}]},
    {role:'target_core',path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'e5af556a7bfd9e1adea21efef7ac64df',
      sha256:'07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a',entries:[
        {kind:'publish',va:0x1560c60,head:'3f2303d5fd7bbaa9fc6f01a9fa6702a9'}]}
  ]
};
function satCctClaim(kind,count){
  if(count.details>=satCctSpec.detailLimit)return false;
  if(kind!=='getter'&&count.calls>satCctSpec.initialDetails&&count.calls%satCctSpec.periodicCalls!==0)return false;
  count.details++;return true;
}
function satCctIdentity(header,manager){
  return {sameCamera:header.cameraIdU32===manager.cameraIdU32,sameRequest:header.requestIdU64===manager.requestIdU64};
}
function satCctHeader(p,r){
  r.check(p,16,8);return {address:p.toString(),cameraIdU32:r.u32(p),requestIdU64:r.u64(p.add(8))};
}
function satCctManager(self,r){
  const p=r.pointer(r.check(self,0x18,8).add(0x10));r.check(p,0x968,8);
  return {address:p.toString(),cameraIdU32:r.u32(p.add(0x3a8)),requestIdU64:r.u64(p.add(0x3b0)),
    skipCurrentFrameRawU32:r.u32(p.add(0x420)),satCctRawU32:r.u32(p.add(0x964)),satCctRawHex:r.hex(p.add(0x964),4)};
}
function satCctOem(self,payload,r){
  r.check(payload,0x254,8);const count=r.u32(payload.add(0x250));
  if(count>satCctSpec.payloadLimit)throw new Error('OEM payload count bound');
  const infos=[];
  for(let i=0;i<count;i++){
    if(r.u32(payload.add(4*i))!==0x2b)continue;
    const entry=r.pointer(payload.add(0xc8+8*i));
    if(entry.isNull()){infos.push({index:i,nullEntry:true});continue;}
    const info=r.pointer(r.check(entry,8,8));
    if(info.isNull()){infos.push({index:i,entry:entry.toString(),nullInfo:true});continue;}
    r.check(info,0x360,8);infos.push({index:i,entry:entry.toString(),address:info.toString(),
      cameraIdU32:r.u32(info.add(0x35c)),requestIdU64:r.u64(info.add(8))});
  }
  const sat=self.add(0x1c348);r.check(sat,4,4);
  return {payloadAddress:payload.toString(),countU32:count,infos,videoExifSatCctRawU32:r.u32(sat),videoExifSatCctRawHex:r.hex(sat,4)};
}
function satCctEntry(kind,args,r){
  const self=args[0],parameter=args[1],sample={self:self.toString(),parameter:parameter.toString()};
  if(kind==='publish')sample.oemBefore=satCctOem(self,parameter,r);
  else{
    r.check(parameter,kind==='getter'?0x2c:8,8);
    sample.header=satCctHeader(r.pointer(parameter),r);sample.managerBefore=satCctManager(self,r);
    sample.headerMatchesManagerBefore=satCctIdentity(sample.header,sample.managerBefore);
    if(kind==='getter'){
      sample.typeU32=r.u32(parameter.add(8));sample.outputBefore=r.pointer(parameter.add(0x20)).toString();
      sample.returnedBytesBeforeU32=r.u32(parameter.add(0x28));
    }
  }
  return sample;
}
function satCctReturn(kind,self,parameter,sample,status,r){
  const out={originalInnerStatusRawS32:status};
  if(kind==='publish')out.oemAfter=satCctOem(self,parameter,r);
  else{
    out.managerAfter=satCctManager(self,r);out.headerMatchesManagerAfter=satCctIdentity(sample.header,out.managerAfter);
    out.sameManager=sample.managerBefore.address===out.managerAfter.address;
    if(kind==='getter'){
      r.check(parameter,0x2c,8);const output=r.pointer(parameter.add(0x20)),n=r.u32(parameter.add(0x28));
      out.outputAfter=output.toString();out.returnedBytesU32=n;out.outputSatRead=false;
      // Original inner status and exact copied byte count gate this read, not outer GetParam's forced zero.
      if(status===0&&n===0x124&&!output.isNull()){
        r.check(output,0x124,1);out.outputSatCctRawU32=r.u32(output.add(0x88));
        out.outputSatCctRawHex=r.hex(output.add(0x88),4);out.outputSatRead=true;
        out.outputSatEqualsManagerAfter=out.outputSatCctRawU32===out.managerAfter.satCctRawU32;
      }
    }
  }
  return out;
}
function satCctStopState(state){
  state.stopped=true;return {stopped:true,readOnly:true,counts:JSON.parse(JSON.stringify(state.counts)),
    retainedListeners:state.hooks.length,detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,
    metadataWritten:false,nativeCalls:false,cacheFeedsConsumer:false};
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:satCctSpec,claim:satCctClaim,identity:satCctIdentity,
    entry:satCctEntry,returned:satCctReturn,oem:satCctOem,stopState:satCctStopState};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const state={stopped:false,hooks:[],counts:{installedCopies:0,removedCopies:0,reusedBaseRejected:0,errors:0,activeCalls:0,entries:{}}};
  for(const m of satCctSpec.modules)for(const e of m.entries)state.counts.entries[e.kind]={calls:0,returns:0,eligible:0,details:0,readErrors:0};
  const seen=new Set(),timers=new Set();let sequence=0;
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    const range=Process.findRangeByAddress(a);
    if(!range||!range.protection.includes('r')||a.compare(range.base)<0||a.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');
    return p;
  }
  function hex(p,n){return Array.from(new Uint8Array(check(p,n).readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  const reader={check,hex,pointer:p=>p.readPointer(),u32:p=>p.readU32(),u64:p=>p.readU64().toString()};
  function buildId(m){
    const b=check(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(!Number.isSafeInteger(off)||off<0||off>4096||size!==56||count>32)throw new Error('ELF header bound');
    for(let i=0;i<count;i++){
      const ph=check(b.add(off+56*i),56,8);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());
      if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bound');
      const notes=check(b.add(va),n,4);
      for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;
      }
    }throw new Error('Build ID absent');
  }
  function error(stage,e){state.counts.errors++;if(state.counts.errors<=8)send({event:'sat-cct-producer-error',stage,error:String(e),readOnly:true});}
  function install(m,spec){
    if(state.stopped)return;const key=m.path+'@'+m.base.toString();
    if(seen.has(key)){state.counts.reusedBaseRejected++;return;}
    try{
      const current=Process.findModuleByAddress(m.base);
      if(!current||current.path!==spec.path||!current.base.equals(m.base)||buildId(m)!==spec.buildId)throw new Error('Exact current target identity');
      for(const e of spec.entries){const p=m.base.add(e.va),range=Process.findRangeByAddress(p);
        if(!range||!range.protection.includes('x')||p.add(16).compare(range.base.add(range.size))>0||hex(p,16)!==e.head)throw new Error('Whole-entry guard '+e.kind);}
      seen.add(key);
      for(const e of spec.entries){
        const listener=Interceptor.attach(m.base.add(e.va),{
          onEnter(args){
            this.satCounted=false;this.satSample=null;if(state.stopped)return;
            const count=state.counts.entries[e.kind];count.calls++;state.counts.activeCalls++;this.satCounted=true;
            try{
              // Read no other getter argument unless this actual inner invocation is type7.
              if(e.kind==='getter'&&reader.u32(check(args[1],12,8).add(8))!==7)return;
              count.eligible++;if(!satCctClaim(e.kind,count))return;
              this.satSelf=args[0];this.satParameter=args[1];
              this.satSample={kind:e.kind,id:++sequence,thread:this.threadId,moduleGeneration:key,callerRaw:this.returnAddress.toString(),
                startedUnixMs:Date.now(),...satCctEntry(e.kind,args,reader)};
              send({event:'sat-cct-producer-enter',...this.satSample,readOnly:true,metadataWritten:false});
            }catch(err){count.readErrors++;error('enter-'+e.kind,err);}
          },
          onLeave(ret){
            if(!this.satCounted)return;const count=state.counts.entries[e.kind];count.returns++;state.counts.activeCalls--;
            try{
              if(state.stopped||!this.satSample)return;
              const result=satCctReturn(e.kind,this.satSelf,this.satParameter,this.satSample,ret.toInt32(),reader),finishedUnixMs=Date.now();
              send({event:'sat-cct-producer-return',...this.satSample,...result,finishedUnixMs,elapsedMs:finishedUnixMs-this.satSample.startedUnixMs,
                readOnly:true,nativeCalls:false,metadataWritten:false,argumentsChanged:false,returnChanged:false,cacheFeedsConsumer:false});
            }catch(err){count.readErrors++;error('leave-'+e.kind,err);}
            finally{this.satSelf=null;this.satParameter=null;this.satSample=null;}
          }
        });state.hooks.push({generation:key,kind:e.kind,listener});
      }
      state.counts.installedCopies++;send({event:'sat-cct-producer-module-ready',path:m.path,base:m.base.toString(),buildId:spec.buildId,
        expectedFileSha256:spec.sha256,entries:spec.entries,readOnly:true,nativeCalls:false,metadataWritten:false});
    }catch(err){error('install-'+spec.role,err);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){const spec=satCctSpec.modules.find(s=>s.path===m.path);if(state.stopped||!spec)return;
    const timer=setTimeout(()=>{timers.delete(timer);if(!state.stopped)install(m,spec);},100);timers.add(timer);
  },onRemoved(m){if(state.stopped||!satCctSpec.modules.some(s=>s.path===m.path))return;state.counts.removedCopies++;
    send({event:'sat-cct-producer-module-removed',path:m.path,base:m.base.toString(),listenersRetainedUntilProviderRestart:true,readOnly:true});}});
  globalThis.nezha28SatCctProducerObserver={
    snapshot:()=>({readOnly:true,stopped:state.stopped,counts:JSON.parse(JSON.stringify(state.counts)),generations:Array.from(seen)}),
    stop(){if(!state.stopped){state.stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();}return satCctStopState(state);}
  };
  rpc.exports={stop(){return globalThis.nezha28SatCctProducerObserver.stop();},snapshot(){return globalThis.nezha28SatCctProducerObserver.snapshot();}};
  send({event:'sat-cct-producer-observer-ready',spec:satCctSpec,readOnly:true,nativeCalls:false,metadataWritten:false,cacheFeedsConsumer:false,
    limits:['First32 and every60th process/publish calls, maximum128 details each; all type7 getters eligible, maximum128 details.',
      'Same path/base reuse is refused; module generation identity has concurrent unmap/read limitations.',
      'Manager/OEM/header identities are raw observations; producer-to-source-consumer association is not established.',
      'Returned Process/skip0 does not by itself establish fresh SAT calculation; no latest-value cache.']});
}
