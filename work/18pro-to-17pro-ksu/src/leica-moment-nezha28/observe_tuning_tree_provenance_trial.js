'use strict';
// Read only the original loader argument and original GetChromatix return; never query native code.
const tuningTreeSpec={
  path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'e5af556a7bfd9e1adea21efef7ac64df',
  sha256:'07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a',
  managerLimit:64,pathByteLimit:1024,loadRecordLimit:128,treeRecordLimit:256,
  entries:[
    {kind:'load',symbol:'_ZN4CamX17TuningDataManager17LoadTunedDataFileEPKc',va:0x15f5470,head:'3f2303d5fd7bbda9f65701a9f44f02a9'},
    {kind:'tree',symbol:'_ZN4CamX17TuningDataManager12GetChromatixEv',va:0x15f5570,head:'5f2403d5088040f9680000b4000140f9'}]
};
function tuningTreePath(p,r){
  for(let n=0;n<tuningTreeSpec.pathByteLimit;n++){
    if(r.u8(r.check(p.add(n),1))!==0)continue;
    if(n===0)throw new Error('Empty filename');
    // Only the bytes before NUL are decoded; fixed-size readUtf8String would include NUL.
    const filePath=r.utf8(r.check(p,n),n);
    return {filePath,pathBytes:n,absolutePath:filePath.startsWith('/')};
  }throw new Error('Filename NUL not found within bound');
}
function tuningTreeState(){return {managers:new Map(),sequence:0,managerLimitRejected:0};}
function tuningTreeBeginLoad(s,key,manager,path){
  let entry=s.managers.get(key);
  if(!entry){
    if(s.managers.size>=tuningTreeSpec.managerLimit){s.managerLimitRejected++;return {key,manager,tracked:false,...path};}
    entry={manager,loadSequence:0,activeLoads:0,overlappingLoad:false,filePath:null,lastTreeSignature:null};s.managers.set(key,entry);
  }
  if(entry.activeLoads===0)entry.overlappingLoad=false;else entry.overlappingLoad=true;
  entry.activeLoads++;entry.loadSequence=++s.sequence;entry.filePath=null;entry.lastTreeSignature=null;
  return {key,manager,tracked:true,loadSequence:entry.loadSequence,...path};
}
function tuningTreeEndLoad(s,ticket,status){
  const entry=ticket.tracked?s.managers.get(ticket.key):null;
  if(entry){
    entry.activeLoads--;entry.lastStatusRawS32=status;
    if(entry.activeLoads===0&&!entry.overlappingLoad&&entry.loadSequence===ticket.loadSequence&&status===0&&ticket.absolutePath)
      entry.filePath=ticket.filePath;
  }
  return {...ticket,originalStatusRawS32:status,activeLoads:entry?entry.activeLoads:null,
    overlappingLoad:entry?entry.overlappingLoad:null,sameManagerSuccessfulLoadObserved:!!entry&&entry.filePath!==null};
}
function tuningTreeBeginGet(s,key,manager){const entry=s.managers.get(key);return {key,manager,loadSequenceAtEntry:entry?entry.loadSequence:0,
  loadStableAtEntry:!!entry&&entry.activeLoads===0&&!entry.overlappingLoad};}
function tuningTreeEndGet(s,ticket,tree){
  const entry=s.managers.get(ticket.key),stable=ticket.loadStableAtEntry&&!!entry&&entry.loadSequence===ticket.loadSequenceAtEntry&&entry.activeLoads===0&&!entry.overlappingLoad;
  const filePath=stable?entry.filePath:null,signature=JSON.stringify([tree,filePath,entry?entry.loadSequence:0,stable]);
  const changed=!entry||entry.lastTreeSignature!==signature;if(entry)entry.lastTreeSignature=signature;
  return {...ticket,tree,filePath,loadSequenceAtReturn:entry?entry.loadSequence:0,stableLoadAcrossGet:stable,
    sameManagerSuccessfulLoadObserved:filePath!==null,changed,nullTree:tree==='0x0'};
}
function tuningTreeStopState(s){s.stopped=true;return {stopped:true,readOnly:true,retainedListeners:s.hooks.length,
  counts:JSON.parse(JSON.stringify(s.counts)),detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,nativeCalls:false,metadataWritten:false};}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:tuningTreeSpec,path:tuningTreePath,state:tuningTreeState,beginLoad:tuningTreeBeginLoad,
    endLoad:tuningTreeEndLoad,beginGet:tuningTreeBeginGet,endGet:tuningTreeEndGet,stopState:tuningTreeStopState};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const model=tuningTreeState(),state={stopped:false,hooks:[],counts:{installedCopies:0,removedCopies:0,reusedBaseRejected:0,
    errors:0,activeCalls:0,loadCalls:0,loadReturns:0,treeCalls:0,treeReturns:0,loadRecords:0,treeRecords:0}};
  const seen=new Set(),timers=new Set();
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    const range=Process.findRangeByAddress(a);
    if(!range||!range.protection.includes('r')||a.compare(range.base)<0||a.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');
    return p;
  }
  function hex(p,n){return Array.from(new Uint8Array(check(p,n).readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  const reader={check,u8:p=>p.readU8(),utf8:(p,n)=>p.readUtf8String(n)};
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
  function error(stage,e){state.counts.errors++;if(state.counts.errors<=8)send({event:'tuning-tree-provenance-error',stage,error:String(e),readOnly:true});}
  function emit(kind,row,extra){
    const field=kind==='load'?'loadRecords':'treeRecords',limit=kind==='load'?tuningTreeSpec.loadRecordLimit:tuningTreeSpec.treeRecordLimit;
    if(state.counts[field]>=limit)return;state.counts[field]++;
    send({event:'tuning-tree-provenance-'+kind,...row,...extra,readOnly:true,nativeCalls:false,metadataWritten:false,
      argumentsChanged:false,returnChanged:false,physicalRoleProven:false,fileHashChecked:false,managerLifetimeProven:false,treeConstructionAfterLoadObserved:false});
  }
  function install(m){
    if(state.stopped)return;const generation=m.path+'@'+m.base.toString();
    if(seen.has(generation)){state.counts.reusedBaseRejected++;return;}
    try{
      // Native path/export/BuildID validation happens only here, never in a hot callback.
      const current=Process.findModuleByAddress(m.base);
      if(!current||current.path!==tuningTreeSpec.path||!current.base.equals(m.base)||buildId(m)!==tuningTreeSpec.buildId)throw new Error('Exact current target identity');
      for(const e of tuningTreeSpec.entries){const p=m.getExportByName(e.symbol),range=Process.findRangeByAddress(p);
        if(!p.equals(m.base.add(e.va))||!range||!range.protection.includes('x')||p.add(16).compare(range.base.add(range.size))>0||hex(p,16)!==e.head)throw new Error('Whole-entry export guard '+e.kind);}
      seen.add(generation);
      for(const e of tuningTreeSpec.entries){
        const listener=Interceptor.attach(m.base.add(e.va),{
          onEnter(args){
            this.tuningCounted=false;this.tuningTicket=null;if(state.stopped)return;
            state.counts[e.kind+'Calls']++;state.counts.activeCalls++;this.tuningCounted=true;
            try{
              const manager=args[0].toString(),key=generation+'|'+manager;
              this.tuningExtra={moduleGeneration:generation,thread:this.threadId,callerRaw:this.returnAddress.toString(),startedUnixMs:Date.now()};
              if(e.kind==='load'){
                let path;try{path=tuningTreePath(args[1],reader);}catch(err){path={filePath:null,absolutePath:false,pathError:String(err)};error('filename',err);}
                this.tuningTicket=tuningTreeBeginLoad(model,key,manager,path);
              }else this.tuningTicket=tuningTreeBeginGet(model,key,manager);
            }catch(err){error('enter-'+e.kind,err);}
          },
          onLeave(ret){
            if(!this.tuningCounted)return;state.counts[e.kind+'Returns']++;state.counts.activeCalls--;
            try{
              if(state.stopped||!this.tuningTicket)return;
              const row=e.kind==='load'?tuningTreeEndLoad(model,this.tuningTicket,ret.toInt32()):tuningTreeEndGet(model,this.tuningTicket,ret.toString());
              if(e.kind==='load'||row.changed)emit(e.kind,row,{...this.tuningExtra,finishedUnixMs:Date.now()});
            }catch(err){error('leave-'+e.kind,err);}finally{this.tuningTicket=null;this.tuningExtra=null;}
          }
        });state.hooks.push({generation,kind:e.kind,listener});
      }
      state.counts.installedCopies++;send({event:'tuning-tree-provenance-module-ready',generation,path:m.path,base:m.base.toString(),
        buildId:tuningTreeSpec.buildId,expectedFileSha256:tuningTreeSpec.sha256,entries:tuningTreeSpec.entries,readOnly:true,nativeCalls:false});
    }catch(err){error('install',err);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(state.stopped||m.path!==tuningTreeSpec.path)return;
    const timer=setTimeout(()=>{timers.delete(timer);if(!state.stopped)install(m);},100);timers.add(timer);
  },onRemoved(m){if(state.stopped||m.path!==tuningTreeSpec.path)return;state.counts.removedCopies++;
    send({event:'tuning-tree-provenance-module-removed',path:m.path,base:m.base.toString(),listenersRetainedUntilProviderRestart:true,readOnly:true});}});
  globalThis.nezha28TuningTreeProvenanceObserver={
    snapshot:()=>({stopped:state.stopped,readOnly:true,counts:JSON.parse(JSON.stringify(state.counts)),managerLimitRejected:model.managerLimitRejected,
      managers:Array.from(model.managers,([key,entry])=>({key,...entry})),generations:Array.from(seen)}),
    stop(){if(!state.stopped){state.stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();}return tuningTreeStopState(state);}
  };
  rpc.exports={stop(){return globalThis.nezha28TuningTreeProvenanceObserver.stop();},snapshot(){return globalThis.nezha28TuningTreeProvenanceObserver.snapshot();}};
  send({event:'tuning-tree-provenance-observer-ready',spec:tuningTreeSpec,readOnly:true,nativeCalls:false,metadataWritten:false,
    limits:['Attach before coldstart and wait for module-ready; earlier loads cannot be reconstructed.',
      'Success means original loader returned0 after complete FRead; file hashes, aliases and physical lens roles require separate evidence.',
      'Map holds pointer strings only;64 managers,128 load rows,256 changed tree rows; no tree dereference or native query.',
      'Failed/overlapping loads invalidate path association; manager destruction/address reuse cannot be proven by these two entries.',
      'CreateTunedModeTree is not observed; same-manager file load/returned tree does not alone prove a fresh parse after that load.',
      'Native listeners remain until owned provider restart; stop must precede restart and script unload.']});
}
