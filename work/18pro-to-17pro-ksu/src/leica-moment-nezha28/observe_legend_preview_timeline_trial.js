'use strict';
// Scoped read-only observation of the already-mounted OS4.0.0.28 preview plugin.
// No NativeFunction, metadata query/write, image read, argument or return change.
// Listeners remain strongly owned until the runner restarts its owned provider.
const legendPreviewSpec = {
  "path":"/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so",
  "buildId":"60ccc9ca97a4613ab439501e5c67698f",
  "sha256":"b98e4422ce7991d8ac55f2ec6eb88da0d08c1aad1752b90073819bb3ffe8c566",
  "vptr":133304,"createFilterGot":134872,
  "entries":[
    {"kind":"enabled","va":55060,"head":"3f2303d5ffc302d1fd7b07a9f74300f9"},
    {"kind":"v1","va":56060,"head":"3f2303d5fd7bbaa9fc6f01a9fa6702a9"},
    {"kind":"candy","va":65920,"head":"3f2303d5fd7bbaa9fc6f01a9fa6702a9"}
  ],
  "v2":{"va":69416,"size":364,"hash":3282122786,"tailVa":69756,"tail":"e0031f2af44f42a9f50b40f9fd7bc3a8bf2303d5c0035fd6"},
  "algorithm":{"path":"/odm/lib64/libMiPhotoFilter.so","buildId":"4b794e016e909081d93161413cabdf485587e7ba","sha256":"2007fbc50d3eef06eac929133a5506c5aa3540c3619968cdec61f5691c9a9269","createFilter":658048},
  "detailLimitPerKindLegend":2
};
function legendPreviewBucket(mode,legend){return (mode===0?'snapshot':mode===1?'preview':'other')+':'+([0,1,2].includes(legend)?legend:'other');}
function legendPreviewIsSelected(mode,legend){return mode===1&&(legend===1||legend===2);}
function legendPreviewClaimDetail(budget,kind,mode,legend){
  if(!legendPreviewIsSelected(mode,legend))return false;
  const key=kind+':'+legend,n=budget[key]||0;
  if(n>=legendPreviewSpec.detailLimitPerKindLegend)return false;
  budget[key]=n+1;return true;
}
function legendPreviewHash(bytes){let h=0x811c9dc5;for(const b of bytes)h=Math.imul(h^b,0x1000193)>>>0;return h;}
function legendPreviewStopState(state){
  state.stopped=true;
  return {stopped:true,readOnly:true,counts:JSON.parse(JSON.stringify(state.counts)),
    retainedListeners:state.hooks.length,detachRequested:0,fullyDetached:state.hooks.length===0,
    restoration:'provider-restart',requiresProviderRestartBeforeScriptUnload:true,
    stopNativeReads:false,stopNativeCalls:false,imageQualityAccepted:false};
}
// A prior whole-entry hook may split two still-contiguous readable mappings.
// Cover the exact original bounded read without accepting gaps or non-readable pages.
function legendPreviewSpanCovered(address,n,lookup){
  if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
  const end=address.add(n);let cursor=address;
  for(let i=0;i<8;i++){
    const range=lookup(cursor);
    if(!range||!Number.isSafeInteger(range.size)||range.size<=0||!range.protection.includes('r')||cursor.compare(range.base)<0)throw new Error('Unreadable span');
    const limit=range.base.add(range.size);
    if(cursor.compare(limit)>=0)throw new Error('Unreadable span');
    if(end.compare(limit)<=0)return true;
    cursor=limit;
  }
  throw new Error('Readable span range bound');
}
// BEGIN preview-timeline pure
const legendPreviewTimelineLimits={transitionsPerKind:16,selfPerKind:8,ticks:60,intervalMs:10000};
function legendPreviewTimelineClaim(ledger,kind,self,current,observation={}){
  const group=ledger[kind]||(ledger[kind]={last:{},latest:{},count:0,overflow:0});
  const key=String(self);
  if(!Object.prototype.hasOwnProperty.call(group.last,key)&&Object.keys(group.last).length>=legendPreviewTimelineLimits.selfPerKind){group.overflow++;return null;}
  // Fast per-frame flags and pointer replacements remain details, not admission keys.
  const stable={sourceAlgoMode:current.sourceAlgoMode,legendMode:current.legendMode,flags:current.flags,
    bypass:current.bypass,parameterMode:current.parameterMode,initialized:current.initialized};
  const serialized=JSON.stringify(stable),previous=group.latest[key]?group.latest[key].state:null;
  group.latest[key]={...JSON.parse(JSON.stringify(observation)),state:JSON.parse(JSON.stringify(current))};
  if(group.last[key]===serialized)return null;
  group.last[key]=serialized;
  if(group.count>=legendPreviewTimelineLimits.transitionsPerKind){group.overflow++;return null;}
  group.count++;return {previous,current:JSON.parse(JSON.stringify(current)),transition:group.count};
}
function legendPreviewTimelineDelta(current,previous){
  const out={};for(const key of Object.keys(current)){
    const value=current[key],old=previous&&previous[key];
    if(typeof value==='number')out[key]=value-(typeof old==='number'?old:0);
    else if(value&&typeof value==='object'&&!Array.isArray(value))out[key]=legendPreviewTimelineDelta(value,old);
  }return out;
}
// END preview-timeline pure
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:legendPreviewSpec,bucket:legendPreviewBucket,
    selected:legendPreviewIsSelected,claimDetail:legendPreviewClaimDetail,hash:legendPreviewHash,stopState:legendPreviewStopState,spanCovered:legendPreviewSpanCovered};
  // BEGIN preview-timeline host-merge
  if(typeof module!=='undefined')Object.assign(module.exports,{timelineLimits:legendPreviewTimelineLimits,timelineClaim:legendPreviewTimelineClaim,timelineDelta:legendPreviewTimelineDelta});
  // END preview-timeline host-merge
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const state={stopped:false,hooks:[],counts:{installedCopies:0,removedCopies:0,reusedBaseRejected:0,errors:0,activeV1:0,activeLinkOverflow:0,entries:{}}};
  const bases=new Set(),timers=new Set(),budget={},active=new Map();let sequence=0;
  // BEGIN preview-timeline state
  const timelineLedger={},timelineStarted=Date.now();let timelineTimer=null,timelineTicks=0,timelinePrevious=null;
  // END preview-timeline state
  for(const entry of legendPreviewSpec.entries){
    const byModeLegend={},returnsByModeLegend={};
    for(const mode of [0,1,3])for(const legend of [0,1,2,3]){byModeLegend[legendPreviewBucket(mode,legend)]=0;returnsByModeLegend[legendPreviewBucket(mode,legend)]=0;}
    state.counts.entries[entry.kind]={calls:0,returns:0,mode1Calls:0,mode1Returns:0,selectedCalls:0,zeroReturns:0,nonzeroReturns:0,readErrors:0,details:0,byModeLegend,returnsByModeLegend};
  }
  function untag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const address=untag(p);if(address.isNull()||!address.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    legendPreviewSpanCovered(address,n,p=>Process.findRangeByAddress(p));
    return p; // Actual reads preserve the allocation tag.
  }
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
  function address(p){
    const raw=p.toString();try{p=p.strip();}catch(_){}
    const m=Process.findModuleByAddress(p),r=Process.findRangeByAddress(p);
    return {raw,address:p.toString(),owner:m?{path:m.path,base:m.base.toString(),offset:p.sub(m.base).toString()}:null,
      range:r?{base:r.base.toString(),size:r.size,protection:r.protection}:null};
  }
  function selfState(p,m){
    check(p,0xd4,8);const vptr=p.readPointer();if(!vptr.equals(m.base.add(legendPreviewSpec.vptr)))throw new Error('Source plugin object vptr');
    return {sourceAlgoMode:p.add(0xd0).readU32(),legendMode:p.add(0x26).readU8(),flags:p.add(8).readU32()};
  }
  // BEGIN preview-timeline native-state
  function timelineState(p,before){
    // Exact source fields, all within the already-guarded 0xd4B source object.
    check(p,0xd4,8);
    return {...before,bypass:p.add(0x20).readU8(),processing:p.add(0x21).readU8(),initialized:p.add(0x22).readU8(),
      parameterMode:p.add(0x70).readU32(),parameterUtil:p.add(0x78).readPointer().toString(),
      parameterTrigger:p.add(0x80).readPointer().toString(),secondaryTrigger:p.add(0x88).readPointer().toString(),
      filter:p.add(0x90).readPointer().toString(),lut:p.add(0xa0).readPointer().toString(),shading:p.add(0xa8).readPointer().toString()};
  }
  function timelineTransition(kind,phase,p,m,observed,id,thread,caller){
    if(observed.sourceAlgoMode!==1)return;
    try{
      const current=timelineState(p,observed),change=legendPreviewTimelineClaim(timelineLedger,kind,p.toString(),current,{wallMs:Date.now(),phase,id,thread});
      if(!change)return;
      send({event:'legend-preview-state-transition',kind,phase,id,thread,pluginBase:m.base.toString(),self:p.toString(),
        wallMs:Date.now(),elapsedMs:Date.now()-timelineStarted,...change,operationName:operationName(p),caller:address(caller),
        sourceFieldsOnly:true,pointerContentsRead:false,readOnly:true,nativeCalls:false,metadataWritten:false});
    }catch(e){reportError('timeline-'+kind,e);}
  }
  function timelineTick(){
    if(state.stopped||timelineTicks>=legendPreviewTimelineLimits.ticks)return;
    const counts=JSON.parse(JSON.stringify(state.counts)),deltaEntries=legendPreviewTimelineDelta(counts.entries,timelinePrevious);
    timelinePrevious=counts.entries;timelineTicks++;
    send({event:'legend-preview-time-bin',index:timelineTicks,wallMs:Date.now(),elapsedMs:Date.now()-timelineStarted,
      intervalMs:legendPreviewTimelineLimits.intervalMs,counts,deltaEntries,states:JSON.parse(JSON.stringify(timelineLedger)),readOnly:true,nativeReads:false,nativeCalls:false});
    if(timelineTicks>=legendPreviewTimelineLimits.ticks&&timelineTimer!==null){clearInterval(timelineTimer);timelineTimer=null;}
  }
  // END preview-timeline native-state
  function operationName(p){
    const text=check(p.add(0x38),24,8),tag=text.readU8(),n=(tag&1)?Number(text.add(8).readU64()):tag>>>1;
    if(!Number.isSafeInteger(n)||n<0||n>32)throw new Error('Operation label bound');
    const data=(tag&1)?text.add(16).readPointer():text.add(1);return n?check(data,n).readUtf8String(n):'';
  }
  function binding(m){
    const got=m.base.add(legendPreviewSpec.createFilterGot),target=check(got,8,8).readPointer(),reported=address(target);
    const owner=Process.findModuleByAddress(ptr(reported.address));
    let actualId=null,identityReadError=null;
    try{if(owner)actualId=buildId(owner);}catch(e){identityReadError=String(e);}
    const matches=!!owner&&owner.path===legendPreviewSpec.algorithm.path&&actualId===legendPreviewSpec.algorithm.buildId&&
      ptr(reported.address).equals(owner.base.add(legendPreviewSpec.algorithm.createFilter))&&!!reported.range&&reported.range.protection.includes('x');
    const result={event:'legend-preview-algorithm-binding',pluginBase:m.base.toString(),got:got.toString(),...reported,actualBuildId:actualId,
      expectedSourceSha256:legendPreviewSpec.algorithm.sha256,identityReadError,sourceIdentityMatches:matches,readOnly:true,nativeCalls:false};
    send(result);if(!matches)throw new Error('Original source ProcessorCreator binding mismatch');return result;
  }
  function reportError(stage,e){state.counts.errors++;if(state.counts.errors<=8)send({event:'legend-preview-observer-error',stage,error:String(e),readOnly:true});}
  function install(m){
    if(state.stopped||m.path!==legendPreviewSpec.path)return;
    const key=m.base.toString();if(bases.has(key)){state.counts.reusedBaseRejected++;return;}
    try{
      const current=Process.findModuleByAddress(m.base);if(!current||current.path!==m.path||!current.base.equals(m.base))throw new Error('Current module identity');
      if(buildId(m)!==legendPreviewSpec.buildId)throw new Error('Original source plugin identity');
      for(const entry of legendPreviewSpec.entries)if(hex(m.base.add(entry.va),16)!==entry.head)throw new Error('Whole-entry guard '+entry.kind);
      const v2=legendPreviewSpec.v2;
      if(legendPreviewHash(bytes(m.base.add(v2.va),v2.size))!==v2.hash||hex(m.base.add(v2.tailVa),24)!==v2.tail)throw new Error('V2 log-only stub guard');
      const imported=binding(m);bases.add(key);
      // Attach only the three real whole entries. V2 is guarded log-only/return0.
      for(const entry of legendPreviewSpec.entries){
        const listener=Interceptor.attach(m.base.add(entry.va),{
          onEnter(args){
            this.previewObserved=false;if(state.stopped)return;
            const count=state.counts.entries[entry.kind];count.calls++;
            try{
              const before=selfState(args[0],m);this.previewObserved=true;this.previewSelf=args[0];this.previewBefore=before;
              this.previewId=++sequence;this.previewThread=this.threadId;this.previewStarted=Date.now();
              count.byModeLegend[legendPreviewBucket(before.sourceAlgoMode,before.legendMode)]++;
              if(before.sourceAlgoMode===1)count.mode1Calls++;
              if(legendPreviewIsSelected(before.sourceAlgoMode,before.legendMode))count.selectedCalls++;
              if(entry.kind==='v1'){
                const pending=active.get(this.threadId)||[];
                if(active.size<16&&pending.length<4){pending.push({id:this.previewId,self:args[0].toString(),...before});active.set(this.threadId,pending);this.previewLinked=true;state.counts.activeV1++;}
                else state.counts.activeLinkOverflow++;
              }
              if(entry.kind==='enabled')return; // Its original body refreshes legendMode.
              // BEGIN preview-timeline enter
              timelineTransition(entry.kind,'enter',args[0],m,before,this.previewId,this.previewThread,this.returnAddress);
              // END preview-timeline enter
              this.previewDetailed=legendPreviewClaimDetail(budget,entry.kind,before.sourceAlgoMode,before.legendMode);
              if(!this.previewDetailed)return;
              count.details++;const pending=active.get(this.threadId)||[],parent=pending[pending.length-1];
              this.previewDetail={kind:entry.kind,id:this.previewId,thread:this.threadId,pluginBase:m.base.toString(),self:args[0].toString(),...before,
                operationName:operationName(args[0]),caller:address(this.returnAddress),requestV1Id:parent&&parent.self===args[0].toString()?parent.id:null};
              if(entry.kind==='v1'){this.previewDetail.request=args[1].toString();this.previewDetail.frameNumber=check(args[1].add(0x48),4,4).readU32();}
              else this.previewDetail.filterArguments={input:args[1].toString(),output:args[2].toString(),videoFormat:args[3].toInt32(),lut:args[4].toString(),shading:args[5].toString(),contentsRead:false};
              send({event:'legend-preview-original-enter',...this.previewDetail,readOnly:true});
            }catch(e){count.readErrors++;reportError('enter-'+entry.kind,e);}
          },
          onLeave(ret){
            if(!this.previewObserved)return;
            const count=state.counts.entries[entry.kind];count.returns++;
            if(ret.toInt32()===0)count.zeroReturns++;else count.nonzeroReturns++;
            try{
              if(state.stopped)return;
              const after=selfState(this.previewSelf,m);count.returnsByModeLegend[legendPreviewBucket(after.sourceAlgoMode,after.legendMode)]++;
              if(after.sourceAlgoMode===1)count.mode1Returns++;
              // BEGIN preview-timeline leave
              timelineTransition(entry.kind,'leave',this.previewSelf,m,after,this.previewId,this.previewThread,this.returnAddress);
              // END preview-timeline leave
              if(entry.kind==='enabled'&&legendPreviewClaimDetail(budget,entry.kind,after.sourceAlgoMode,after.legendMode)){
                count.details++;send({event:'legend-preview-original-enabled',kind:entry.kind,id:this.previewId,thread:this.previewThread,pluginBase:m.base.toString(),self:this.previewSelf.toString(),before:this.previewBefore,after,
                  operationName:operationName(this.previewSelf),status:ret.toInt32(),readOnly:true});
              }else if(this.previewDetailed)send({event:'legend-preview-original-return',...this.previewDetail,after,status:ret.toInt32(),elapsedMs:Date.now()-this.previewStarted,readOnly:true});
            }catch(e){count.readErrors++;reportError('leave-'+entry.kind,e);}
            finally{
              if(this.previewLinked){const pending=active.get(this.previewThread);if(pending){const index=pending.findIndex(p=>p.id===this.previewId);if(index>=0)pending.splice(index,1);if(!pending.length)active.delete(this.previewThread);}state.counts.activeV1--;}
              this.previewSelf=null;
            }
          }
        });
        state.hooks.push({base:key,path:m.path,kind:entry.kind,entry:m.base.add(entry.va),listener});
      }
      state.counts.installedCopies++;
      send({event:'legend-preview-original-ready',path:m.path,base:key,buildId:legendPreviewSpec.buildId,sourceFileSha256:legendPreviewSpec.sha256,
        entries:legendPreviewSpec.entries,v2LogOnlyStub:true,v2Hooked:false,previewMode:1,previewOperationName:'RealTimePreview',detailLimitPerKindLegend:2,algorithmBinding:imported,readOnly:true,nativeCalls:false});
    }catch(e){reportError('install',e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(state.stopped||m.path!==legendPreviewSpec.path)return;
    const timer=setTimeout(()=>{timers.delete(timer);if(!state.stopped)install(m);},100);timers.add(timer);
  },onRemoved(m){if(m.path!==legendPreviewSpec.path||state.stopped)return;state.counts.removedCopies++;
    // Never detach an entry after its owner was removed. Keep listeners until restart.
    send({event:'legend-preview-original-removed',base:m.base.toString(),path:m.path,listenersRetainedUntilProviderRestart:true,readOnly:true});
  }});
  // BEGIN preview-timeline original-stop-wrapper
  function timelineOriginalStop(){if(!state.stopped){state.stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();}return legendPreviewStopState(state);}
  // END preview-timeline original-stop-wrapper
  // BEGIN preview-timeline start
  timelinePrevious=JSON.parse(JSON.stringify(state.counts.entries));
  timelineTimer=setInterval(timelineTick,legendPreviewTimelineLimits.intervalMs);
  // END preview-timeline start
  globalThis.nezha28LegendPreviewObserver={snapshot:()=>({readOnly:true,counts:JSON.parse(JSON.stringify(state.counts)),stopped:state.stopped,bases:Array.from(bases),imageQualityAccepted:false}),
    // BEGIN preview-timeline stop-method
    stop(){if(timelineTimer!==null){clearInterval(timelineTimer);timelineTimer=null;}return timelineOriginalStop();}};
  // END preview-timeline stop-method
  rpc.exports={stop(){return globalThis.nezha28LegendPreviewObserver.stop();}};
  send({event:'legend-preview-observer-ready',waitsForOriginalMountedSource:true,newGlobalHooks:false,nativeCalls:false,metadataWritten:false,readOnly:true});
}
