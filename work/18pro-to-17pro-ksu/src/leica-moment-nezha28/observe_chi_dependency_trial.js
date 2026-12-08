'use strict';
// Offline candidate. Two whole-function entries per independently verified target copy.
// Reads bounded Yuv2Yuv dependency ownership only; never follows port descriptors or calls native code.
const chiDepSpecs=[
  {path:'/odm/lib64/hw/com.qti.chi.override.so',buildId:'7c18427160e73679b4e968f41b443036',sha256:'122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda',taggedIdentity:{"sha256":"c34b98c3e3477912a1d3facf9d8ee670afe897d29e189e3694bfbe40089a3161","elfHeaderHex":"7f454c460201010000000000000000000300b7000100000000000000000000004000000000000000c0c477000000000000000000400038000c0040001c001a00","programHeadersHex":"0600000004000000400000000000000040000000000000004000000000000000a002000000000000a00200000000000008000000000000000100000004000000000000000000000000000000000000000000000000000000301c150000000000301c15000000000000400000000000000100000005000000004015000000000000401500000000000040150000000000f8805e0000000000f8805e00000000000040000000000000010000000600000000007400000000000000740000000000000074000000000068eb01000000000000f001000000000000400000000000000100000006000000000076000000000000007600000000000000760000000000202e010000000000f0d80600000000000040000000000000010000000600000000d077000000000000e07c000000000000e07c00000000002065000000000000206500000000000000100000000000000200000006000000103178000000000010417d000000000010417d000000000010040000000000001004000000000000080000000000000052e574640400000000007400000000000000740000000000000074000000000068eb01000000000000f0010000000000010000000000000050e5746404000000e84f110000000000e84f110000000000e84f110000000000446b000000000000446b000000000000040000000000000051e574640600000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000053e57464040000001803000000000000180300000000000018030000000000002000000000000000200000000000000008000000000000000400000004000000180300000000000018030000000000001803000000000000200000000000000020000000000000000800000000000000","gnuNoteHex":"040000001000000003000000474e55007c18427160e73679b4e968f41b443036"}},
  {path:'/odm/lib64/libchifeature2.so',buildId:'9bb4fa408b7f74a0d4e549931dbfdba7',sha256:'bace87b10bdc62fc200c132238034fa1ac2f076db9d0f8a0f51d717a7abfcf85'}
];
const chiDepGuards=[
  [0x2c6a90,'3f2303d5ff4303d1fd7b07a9fc6f08a9'],
  [0x2c0b60,'5f2403d5081440f9c83200b43f2303d5'],
  [0x2c0b90,'0d11218bb50540f9553000b4ab1e40f977d962f8f72f00b4e04a40f9f80a4239'],
  [0x2c5d30,'fd830191a6c31eb85cd03bd58c1740f9'],
  [0x2c5d8c,'692e80b937050011ff02156b6a2300540f198052701e40f9e51b00f92cf17dd325212f9bf90303aaac031ef8a720039100020c8b773200b9070400f920008052711e40f924020c8b860440f9'],
  [0x2c5e44,'611e40f9a9035ef8b3831df8e31700f92200098b410440f9'],
  [0x2c5ed0,'02108052f40315aabb001a8b730740f9600a009167d81194'],
  [0x2c6070,'fa0300aaa00600f9a40600b957c41194a3c35eb8e1031aaae20319aa59c4119496074039'],
  [0x2c0fc4,'8242403962f9ff34800e40f9200c00b4fc031faaf3031faa16018052e30300aa'],
  [0x2c1114,'8c0640f9916976f871f6ffb4e00311aa'],
  [0x2c7800,'26d2119409035c38fa1f40f9f90600f9']
];
function chiDepBound(n,max,label){if(!Number.isSafeInteger(n)||n<0||n>max)throw new Error(label+' bound');return n;}
function chiDepHex(bytes){return Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');}
function chiDepConfig(r,p){
  const out={config:r.key(p),dependencies:[]};
  try{
    p=r.check(p,0x20,8);out.dependencyCount=chiDepBound(r.u8(r.add(p,0)),8,'dependency count');
    out.internalCount=chiDepBound(r.u8(r.add(p,0x10)),8,'internal count');
    const descriptors=r.pointer(r.add(p,8)),internal=r.pointer(r.add(p,0x18));
    out.descriptorArray=r.key(descriptors);out.descriptorArrayRaw=r.raw(descriptors);out.internalArray=r.key(internal);out.internalArrayRaw=r.raw(internal);out.countMismatch=out.dependencyCount!==out.internalCount;
    if(out.internalCount)r.check(internal,out.internalCount*0x48,8);
    if(!out.dependencyCount)return out;
    const base=r.check(descriptors,out.dependencyCount*16,8);
    for(let i=0;i<out.dependencyCount;i++){
      const d=r.add(base,i*16),value=r.pointer(r.add(d,8)),item={index:i,address:r.key(d),portsPointer:r.key(value),portsPointerRaw:r.raw(value),ports:[]};out.dependencies.push(item);
      try{
        item.numPorts=chiDepBound(r.u8(d),8,'numPorts');
        if(item.numPorts){const ports=r.check(value,item.numPorts*8,8);for(let j=0;j<item.numPorts;j++)item.ports.push(r.key(r.pointer(r.add(ports,j*8))));}
        else item.pointerReadSkipped=true;
      }catch(e){item.readError=String(e);}
    }
  }catch(e){out.readError=String(e);}
  return out;
}
function chiDepSequence(r,p,onlyConfig){
  p=r.check(p,0x90,8);const nameBytes=r.bytes(r.add(p,2),128),end=Array.from(nameBytes).indexOf(0);
  // SetNextStageInfo writes this inline 128-byte buffer with strlcpy. No pointer/string guess.
  if(end!==7||chiDepHex(nameBytes.slice(0,8))!=='5975763259757600')return null;
  const out={sequence:r.key(p),name:'Yuv2Yuv',sessionCount:chiDepBound(r.u8(r.add(p,0x82)),8,'sessions'),configs:[]};
  if(!out.sessionCount)return out;
  const sessions=r.check(r.pointer(r.add(p,0x88)),out.sessionCount*16,8);
  for(let i=0;i<out.sessionCount;i++){
    const session=r.add(sessions,i*16),count=chiDepBound(r.u8(r.add(session,1)),8,'pipelines');if(!count)continue;
    const pipelines=r.check(r.pointer(r.add(session,8)),count*16,8);
    for(let j=0;j<count;j++){
      const pipeline=r.add(pipelines,j*16);if(r.u32(r.add(pipeline,4))!==3)continue;
      const config=r.pointer(r.add(pipeline,8));if(r.isNull(config)||(onlyConfig&&r.key(config)!==r.key(onlyConfig)))continue;
      chiDepBound(out.configs.length+1,8,'configs');out.configs.push({session:i,pipeline:j,...chiDepConfig(r,config)});
    }
  }
  return out;
}
function chiDepDestroySequence(r,request,requestIndex,sequenceIndex){
  chiDepBound(requestIndex,7,'request index');chiDepBound(sequenceIndex,7,'sequence index');
  request=r.check(request,0x39,8);const count=chiDepBound(r.u8(r.add(request,0x38)),8,'request count');
  if(requestIndex>=count)throw new Error('request index outside count');
  const requests=r.check(r.pointer(r.add(request,0x28)),count*16,8),info=r.check(r.pointer(r.add(requests,requestIndex*16+8)),0x40,8);
  const ids=[0x2c,0x30,0x34].map(off=>r.i32(r.add(info,off)));for(const id of ids)if(id!==-1)chiDepBound(id,7,'active sequence');
  if(sequenceIndex>Math.max(...ids))throw new Error('sequence index outside active range');
  const sequences=r.check(r.pointer(r.add(info,0x38)),(sequenceIndex+1)*8,8),p=r.pointer(r.add(sequences,sequenceIndex*8));
  return r.isNull(p)?null:chiDepSequence(r,p,null);
}
function chiDepPopulateSequence(r,frame,config){
  // Only caller LR +0x2c6090 is accepted by the runtime. x0 here is NOT a reliable this.
  frame=r.check(frame,8,8);r.check(r.add(frame,-0x28),16,8);const info=r.check(r.pointer(r.add(frame,-0x28)),0x40,8),slotOffset=r.i64Number(r.add(frame,-0x20))+8;
  chiDepBound(slotOffset,7*8,'saved sequence offset');if(slotOffset%8)throw new Error('saved sequence offset alignment');
  const slots=r.check(r.pointer(r.add(info,0x38)),slotOffset+8,8),p=r.pointer(r.add(slots,slotOffset));
  return r.isNull(p)?null:chiDepSequence(r,p,config);
}
function chiDepDiff(before,after){const clean=value=>{if(!value)return value;const {session,pipeline,...fields}=value;return fields;};return {creationObserved:!!before,changed:before?JSON.stringify(clean(before))!==JSON.stringify(clean(after)):null};}
function chiDepRules(){
  let cases=0;for(const n of [-1,9,NaN,1.5]){let refused=false;try{chiDepBound(n,8,'test');}catch(_){refused=true;}if(!refused)throw new Error('bound self-check');cases++;}
  if(chiDepBound(0,8,'test')!==0||chiDepBound(8,8,'test')!==8)throw new Error('bound endpoints');cases+=2;
  if(chiDepDiff({a:1},{a:1}).changed||!chiDepDiff({a:1},{a:2}).changed||chiDepDiff(null,{}).creationObserved)throw new Error('diff self-check');return {passed:true,cases:cases+3};
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={specs:chiDepSpecs,guards:chiDepGuards,bound:chiDepBound,config:chiDepConfig,sequence:chiDepSequence,destroySequence:chiDepDestroySequence,populateSequence:chiDepPopulateSequence,diff:chiDepDiff,rules:chiDepRules};
  else console.log(JSON.stringify(chiDepRules()));
}else{
  chiDepRules();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const chiDepStates=new Map(),chiDepRecords=new Map(),chiDepTimers=new Set(),chiDepCounts={populate:0,destroy:0,returns:0,skippedCaller:0,skippedName:0,limitSkipped:0,errors:0};
  let chiDepStopped=false,chiDepId=0;
  function chiDepUntag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function chiDepCheck(p,n,alignment){
    p=chiDepUntag(p);chiDepBound(n,4096,'read size');if(p.isNull()||!p.and(ptr(alignment-1)).isNull())throw new Error('null/misaligned '+p);
    const range=Process.findRangeByAddress(p);if(!range||!range.protection.includes('r')||range.base.add(range.size).sub(p).compare(ptr(n))<0)throw new Error('unreadable '+p+' size '+n);return p;
  }
  const chiDepReader={raw:p=>p.toString(),key:p=>chiDepUntag(p).toString(),add:(p,n)=>p.add(n),isNull:p=>p.isNull(),check:chiDepCheck,u8:p=>p.readU8(),u32:p=>p.readU32(),i32:p=>p.readS32(),pointer:p=>p.readPointer(),i64Number:p=>{const value=Number(p.readS64());if(!Number.isSafeInteger(value))throw new Error('u64 precision');return value;},bytes:(p,n)=>new Uint8Array(chiDepCheck(p,n,1).readByteArray(n))};
  function chiDepBuildId(m,spec){
    const b=chiDepCheck(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();chiDepBound(off,4096,'ELF phoff');chiDepBound(count,32,'ELF phnum');if(size!==56)throw new Error('ELF phentsize');
    for(let i=0;i<count;i++){const ph=chiDepCheck(b.add(off+i*size),56,8);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());chiDepBound(va,m.size,'ELF note VA');chiDepBound(n,4096,'ELF notes');
      const notes=chiDepCheck(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return {buildId:chiDepHex(new Uint8Array(p.add(16).readByteArray(d))),variant:'original-PT_NOTE',sourceSha256:spec.sha256};j+=next;}}
    // port_legend_tags.py reuses the original GNU PT_NOTE slot for one new PT_LOAD.
    // Accept only the exact already-audited tagged ELF header, all 12 PHDRs and retained GNU note.
    const tagged=spec.taggedIdentity;
    if(tagged&&chiDepHex(chiDepReader.bytes(b,64))===tagged.elfHeaderHex&&chiDepHex(chiDepReader.bytes(b.add(64),672))===tagged.programHeadersHex&&chiDepHex(chiDepReader.bytes(b.add(0x2f8),32))===tagged.gnuNoteHex)return {buildId:spec.buildId,variant:'tagged-full-PHDR-retained-GNU-note',sourceSha256:tagged.sha256};
    throw new Error('Build ID missing or tagged ELF identity mismatch');
  }
  function chiDepVerify(m,spec,callerOnly){const identity=chiDepBuildId(m,spec);if(identity.buildId!==spec.buildId)throw new Error('Build ID mismatch');for(const [va,hex] of chiDepGuards){if(callerOnly&&(va===0x2c6a90||va===0x2c0b60))continue;if(chiDepHex(chiDepReader.bytes(m.base.add(va),hex.length/2))!==hex)throw new Error('code guard '+va.toString(16));}return {path:m.path,base:m.base.toString(),...identity};}
  function chiDepIdentity(m,spec){return {path:m.path,base:m.base.toString(),buildId:spec.buildId,sourceSha256:spec.sha256};}
  function chiDepCaller(p){try{p=p.strip();}catch(_){}const m=Process.findModuleByAddress(p);return {address:p.toString(),path:m?m.path:null,base:m?m.base.toString():null,offset:m?p.sub(m.base).toString():null};}
  function chiDepError(stage,e,identity){chiDepCounts.errors++;if(chiDepCounts.errors<=8)send({event:'chi-dependency-error',stage,error:String(e),module:identity||null,readOnly:true});}
  function chiDepInstall(m,spec){
    const key=m.path+'|'+m.base;if(chiDepStopped||chiDepStates.has(key))return;const state={identity:chiDepIdentity(m,spec),hooks:[]};
    try{
      state.identity=chiDepVerify(m,spec);
      state.hooks.push(Interceptor.attach(m.base.add(0x2c6a90),{
        onEnter(args){
          if(chiDepCounts.populate>=8){chiDepCounts.limitSkipped++;return;}
          try{
            const caller=chiDepCaller(this.returnAddress),owner=Process.findModuleByAddress(ptr(caller.address)),ownerSpec=owner&&chiDepSpecs.find(s=>s.path===owner.path);
            if(!ownerSpec||caller.offset!=='0x2c6090'){chiDepCounts.skippedCaller++;return;}
            // PLT interposition may cross the two copies. Verify the actual caller independently.
            caller.identity=chiDepVerify(owner,ownerSpec,true);const snapshot=chiDepPopulateSequence(chiDepReader,this.context.fp,args[1]);
            if(!snapshot||snapshot.configs.length!==1){chiDepCounts.skippedName++;return;}
            this.chiDep={id:++chiDepId,config:args[1],sequence:snapshot.sequence,before:snapshot.configs[0],caller,module:state.identity,numDependencies:chiDepBound(args[3].toUInt32()&255,8,'argument dependencies')};chiDepCounts.populate++;
          }catch(e){chiDepError('populate-enter',e,state.identity);}
        },
        onLeave(ret){
          if(!this.chiDep)return;const call=this.chiDep,current=chiDepConfig(chiDepReader,call.config),row={id:call.id,thread:this.threadId,sequence:call.sequence,name:'Yuv2Yuv',module:call.module,caller:call.caller,numDependencies:call.numDependencies,result:ret.toInt32(),before:call.before,current};
          // Store copied values only. Invocation-local native pointer is discarded on return.
          chiDepRecords.set(current.config,row);if(chiDepRecords.size>8)chiDepRecords.delete(chiDepRecords.keys().next().value);
          send({event:'chi-dependency-populated',...row,readOnly:true});
        }
      }));
      state.hooks.push(Interceptor.attach(m.base.add(0x2c0b60),{
        onEnter(args){
          if(chiDepCounts.destroy>=8){chiDepCounts.limitSkipped++;return;}
          try{
            const requestIndex=args[1].toUInt32()&255,sequenceIndex=args[2].toInt32(),snapshot=chiDepDestroySequence(chiDepReader,args[0],requestIndex,sequenceIndex);
            if(!snapshot){chiDepCounts.skippedName++;return;}chiDepCounts.destroy++;
            const comparisons=snapshot.configs.map(config=>{const before=chiDepRecords.get(config.config),sameSequence=!!before&&before.sequence===snapshot.sequence;return {config:config.config,populateId:sameSequence?before.id:null,populateModule:sameSequence?before.module:null,...chiDepDiff(sameSequence?before.current:null,config)};});
            this.chiDepDestroy={id:++chiDepId,sequence:snapshot.sequence,configs:snapshot.configs.map(config=>({key:config.config,id:chiDepRecords.get(config.config)?.id||null}))};
            send({event:'chi-dependency-destroy-enter',id:this.chiDepDestroy.id,thread:this.threadId,module:state.identity,caller:chiDepCaller(this.returnAddress),request:chiDepReader.key(args[0]),requestIndex,sequenceIndex,current:snapshot,comparisons,readOnly:true});
          }catch(e){chiDepError('destroy-enter',e,state.identity);}
        },
        onLeave(){
          if(!this.chiDepDestroy)return;chiDepCounts.returns++;const call=this.chiDepDestroy;
          // Destroy has freed fields: absolutely no native reads here.
          for(const item of call.configs)if(chiDepRecords.get(item.key)?.id===item.id)chiDepRecords.delete(item.key);
          send({event:'chi-dependency-destroy-return',id:call.id,thread:this.threadId,module:state.identity,sequence:call.sequence,nativeReadAfterFree:false,readOnly:true});
        }
      }));
      chiDepStates.set(key,state);send({event:'chi-dependency-observer-ready',module:state.identity,entries:[0x2c6a90,0x2c0b60],guards:chiDepGuards.length,limit:8,filter:'Yuv2Yuv',populateCaller:0x2c6090,midFunctionHooks:false,nativeCalls:false,readOnly:true});
    }catch(e){for(const hook of state.hooks)hook.detach();chiDepError('install',e,state.identity);}
  }
  const chiDepWatcher=Process.attachModuleObserver({onAdded(m){const spec=chiDepSpecs.find(s=>s.path===m.path);if(!spec)return;const timer=setTimeout(()=>{chiDepTimers.delete(timer);if(chiDepStopped)return;const current=Process.findModuleByAddress(m.base);if(current&&current.path===m.path&&current.base.equals(m.base))chiDepInstall(current,spec);},100);chiDepTimers.add(timer);},onRemoved(m){const key=m.path+'|'+m.base,state=chiDepStates.get(key);if(!state)return;for(const hook of state.hooks)hook.detach();chiDepStates.delete(key);for(const [recordKey,row] of chiDepRecords)if(row.module.path===m.path&&row.module.base===m.base.toString())chiDepRecords.delete(recordKey);send({event:'chi-dependency-module-removed',module:state.identity,readOnly:true});}});
  globalThis.nezha28ChiDependencyObserver={stop(){chiDepStopped=true;chiDepWatcher.detach();for(const timer of chiDepTimers)clearTimeout(timer);chiDepTimers.clear();for(const state of chiDepStates.values())for(const hook of state.hooks)hook.detach();chiDepStates.clear();const result={counts:chiDepCounts,unreturnedConfigs:Array.from(chiDepRecords.values()),nativeReadAfterFree:false,readOnly:true};chiDepRecords.clear();return result;}};
}
