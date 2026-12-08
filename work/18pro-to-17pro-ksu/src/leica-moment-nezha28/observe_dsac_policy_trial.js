'use strict';
// Read-only original target DSAC observation. No scheduler, metadata or result changes.
// Keep every listener strongly owned until the runner restarts its owned provider.
const dsacPolicySpec={
  path:'/odm/lib64/libcom.xiaomi.dsac.so',
  artifactRole:'actual-target-original-dsac',
  buildId:'40ab715c7206a88f670fd4fba06560d1',
  sha256:'2119ec580b51ea3f300dbfc53eae4a29292bd99d3bf159f1f5deab8e3d075052',
  detailLimitPerEntry:16,
  entries:[
    {kind:'mask',va:0xf8088,head:'3f2303d5fd7bbaa9fc6f01a9fa6702a9'},
    {kind:'algoDelay',va:0xfd524,head:'3f2303d5ff0303d1fd7b06a9fc6f07a9'},
    {kind:'storageDelay',va:0xfebd8,head:'3f2303d5ff8302d1fd7b05a9f93300f9'},
    {kind:'timer',va:0x80a24,head:'3f2303d5ffc301d1fd7b04a9f65705a9'},
    {kind:'loading',va:0x855e8,head:'3f2303d5fd7bbaa9fc6f01a9fa6702a9'},
    {kind:'cancel',va:0x801c0,head:'3f2303d5fd7bbea9f44f01a9fd030091'}
  ]
};
function dsacPolicyEntryFields(kind,args,r){
  const self=args[0],values={self:self.toString()};let policyRef=null;
  if(kind==='mask'){
    const p=r.check(args[1],0x2c,8);
    values.support={address:p.toString(),algoIdU32:r.u32(p),rawFlag4:r.u8(p.add(4)),rawFlag5:r.u8(p.add(5)),
      frameIdRawU64:r.u64(p.add(8)),metadataAddress:r.pointer(p.add(0x18)).toString(),
      sceneTypeU32:r.u32(p.add(0x24)),operationU32:r.u32(p.add(0x28))};
  }else if(kind==='algoDelay')values.maskU32=args[1].toUInt32();
  else if(kind==='storageDelay'||kind==='timer'){
    policyRef=r.check(args[1],4,4);values.policyBeforeRawU32=r.u32(policyRef);
  }
  if(kind==='timer'||kind==='cancel'||kind==='loading'){
    r.check(self,0x11c,8);
    values.loadingState={delayStateRawU32:r.u32(self.add(0x118)),cameraTopRawU8:r.u8(self.add(0x10c))};
  }
  if(kind==='loading'){
    const shared=r.check(args[1],16,8),task=r.pointer(shared);r.check(task,0xcc,8);
    values.task={sharedPtrAddress:shared.toString(),address:task.toString(),taskIdRawU64:r.u64(task.add(0xa8)),storageCategoryRawU32:r.u32(task.add(0xc8))};
  }
  return {values,policyRef};
}
function dsacPolicyReturnFields(kind,ret,policyRef,r){
  const values={};
  if(kind==='mask')values.maskU32=ret.toUInt32();
  else if(kind==='algoDelay')values.originalBool=!!(ret.toUInt32()&1);
  else if(kind==='storageDelay'){
    values.delayReturnRaw=ret.toString();const numeric=Number(values.delayReturnRaw);
    if(Number.isSafeInteger(numeric)&&numeric>=0)values.delayReturnUnsigned=numeric;
  }
  if(policyRef)values.policyAfterRawU32=r.u32(r.check(policyRef,4,4));
  return values;
}
function dsacPolicyStopState(state){
  state.stopped=true;
  return {stopped:true,readOnly:true,counts:JSON.parse(JSON.stringify(state.counts)),retainedListeners:state.hooks.length,
    detachRequested:0,fullyDetached:state.hooks.length===0,requiresProviderRestartBeforeScriptUnload:true,
    restoration:'provider-restart',stopNativeReads:false,stopNativeCalls:false,schedulerChanged:false,metadataWritten:false};
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:dsacPolicySpec,entryFields:dsacPolicyEntryFields,returnFields:dsacPolicyReturnFields,stopState:dsacPolicyStopState};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const state={stopped:false,hooks:[],counts:{installedCopies:0,removedCopies:0,reusedBaseRejected:0,errors:0,activeCalls:0,entries:{}}};
  for(const e of dsacPolicySpec.entries)state.counts.entries[e.kind]={calls:0,returns:0,details:0,readErrors:0};
  const bases=new Set(),timers=new Set();let sequence=0;
  function untag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const address=untag(p);if(address.isNull()||!address.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    const range=Process.findRangeByAddress(address);
    if(!range||!range.protection.includes('r')||address.compare(range.base)<0||address.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');
    return p;
  }
  const reader={check,u32:p=>p.readU32(),u8:p=>p.readU8(),pointer:p=>p.readPointer(),u64:p=>p.readU64().toString()};
  function bytes(p,n){return new Uint8Array(check(p,n).readByteArray(n));}
  function hex(p,n){return Array.from(bytes(p,n),x=>x.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=check(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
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
  function reportError(stage,e){state.counts.errors++;if(state.counts.errors<=8)send({event:'dsac-policy-observer-error',stage,error:String(e),readOnly:true});}
  function install(m){
    if(state.stopped||m.path!==dsacPolicySpec.path)return;
    const key=m.base.toString();if(bases.has(key)){state.counts.reusedBaseRejected++;return;}
    try{
      const current=Process.findModuleByAddress(m.base);if(!current||current.path!==m.path||!current.base.equals(m.base))throw new Error('Current module identity');
      if(buildId(m)!==dsacPolicySpec.buildId)throw new Error('Actual target DSAC Build ID');
      for(const e of dsacPolicySpec.entries){
        const entry=m.base.add(e.va),range=Process.findRangeByAddress(entry);
        if(!range||!range.protection.includes('x')||entry.add(16).compare(range.base.add(range.size))>0||hex(entry,16)!==e.head)throw new Error('Whole-entry guard '+e.kind);
      }
      bases.add(key);
      for(const entry of dsacPolicySpec.entries){
        const listener=Interceptor.attach(m.base.add(entry.va),{
          onEnter(args){
            this.dsacCounted=false;this.dsacDetail=null;this.dsacPolicyRef=null;if(state.stopped)return;
            const count=state.counts.entries[entry.kind];count.calls++;state.counts.activeCalls++;this.dsacCounted=true;
            if(count.details>=dsacPolicySpec.detailLimitPerEntry)return;
            count.details++;
            try{
              const sample=dsacPolicyEntryFields(entry.kind,args,reader);this.dsacPolicyRef=sample.policyRef;
              this.dsacDetail={kind:entry.kind,id:++sequence,thread:this.threadId,moduleBase:key,callerRaw:this.returnAddress.toString(),
                timeUnixMs:Date.now(),...sample.values};
              send({event:'dsac-policy-original-enter',...this.dsacDetail,readOnly:true});
            }catch(e){count.readErrors++;reportError('enter-'+entry.kind,e);}
          },
          onLeave(ret){
            if(!this.dsacCounted)return;
            const count=state.counts.entries[entry.kind];count.returns++;state.counts.activeCalls--;
            try{
              if(state.stopped||!this.dsacDetail)return;
              const result=dsacPolicyReturnFields(entry.kind,ret,this.dsacPolicyRef,reader),finishedUnixMs=Date.now();
              send({event:'dsac-policy-original-return',...this.dsacDetail,...result,finishedUnixMs,elapsedMs:finishedUnixMs-this.dsacDetail.timeUnixMs,readOnly:true,
                schedulerChanged:false,metadataWritten:false,argumentsChanged:false,returnChanged:false});
            }catch(e){count.readErrors++;reportError('leave-'+entry.kind,e);}
            finally{this.dsacPolicyRef=null;this.dsacDetail=null;}
          }
        });
        state.hooks.push({base:key,path:m.path,kind:entry.kind,entry:m.base.add(entry.va),listener});
      }
      state.counts.installedCopies++;
      send({event:'dsac-policy-original-ready',path:m.path,base:key,buildId:dsacPolicySpec.buildId,artifactRole:dsacPolicySpec.artifactRole,
        actualFileSha256:dsacPolicySpec.sha256,entries:dsacPolicySpec.entries,detailLimitPerEntry:dsacPolicySpec.detailLimitPerEntry,
        readonlyFields:{supportSceneType:'policy operation classification; distinct from task storage category',frameIdRawU64:'raw identifier; no guessed low/high split',taskIdRawU64:'raw identifier; no guessed equality with SupportInfo frame ID'},
        readOnly:true,nativeCalls:false,metadataWritten:false,schedulerChanged:false});
    }catch(e){reportError('install',e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(state.stopped||m.path!==dsacPolicySpec.path)return;
    const timer=setTimeout(()=>{timers.delete(timer);if(!state.stopped)install(m);},100);timers.add(timer);
  },onRemoved(m){if(state.stopped||m.path!==dsacPolicySpec.path)return;state.counts.removedCopies++;
    send({event:'dsac-policy-original-removed',base:m.base.toString(),path:m.path,listenersRetainedUntilProviderRestart:true,readOnly:true});
  }});
  globalThis.nezha28DSACPolicyObserver={snapshot:()=>({readOnly:true,stopped:state.stopped,counts:JSON.parse(JSON.stringify(state.counts)),bases:Array.from(bases)}),
    stop(){if(!state.stopped){state.stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();}return dsacPolicyStopState(state);}};
  rpc.exports={stop(){return globalThis.nezha28DSACPolicyObserver.stop();}};
  send({event:'dsac-policy-observer-ready',waitsForActualTarget:true,newGlobalHooks:false,nativeCalls:false,metadataWritten:false,schedulerChanged:false,readOnly:true});
}
