'use strict';
// Whole-entry, read-only target mode producer observer. Native owners are untouched.
if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
const lensCustomizationSpec={
 override:{name:'com.qti.chi.override.so',path:'/odm/lib64/hw/com.qti.chi.override.so',buildId:'7c18427160e73679b4e968f41b443036'},
 metadata:{name:'libcamxmetadata.so',path:'/odm/lib64/libcamxmetadata.so',buildId:'2b9c9f53cf694947af320cb4218836a7'},
 entries:[
  ['fill','override',0x67b0a0,'_ZN8ChxUtils18FillTuningModeDataEP11ChiMetadata25ChiModeUsecaseSubModeTypejPjS3_S3_S3_P22ChiTuningModeParameter','3f2303d5ffc304d1fd7b0da9fc6f0ea9'],
  ['adjust','override',0x67b8f0,'_ZN8ChxUtils20AdjustTuningModeDataEP11ChiMetadataR22ChiTuningModeParameter','3f2303d5ff0302d1fd7b03a9f92300f9'],
  ['execute','override',0x6be0d0,null,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
  ['nativeTag','metadata',0x6aa60,'_ZN16NativeMetaBuffer6GetTagEPKcS1_j','3f2303d5ff4301d1fd7b02a9f51b00f9'],
  ['frameworkTag','metadata',0x2e820,'_ZN19FrameworkMetaBuffer6GetTagEPKcS1_j','3f2303d5ff8301d1fd7b04a9f44f05a9']
 ],
 section:0x109d44,controlName:0xb097f,sensorName:0xc9b61,
 fillReturn:0x6bec34,adjustReturn:0x67b45c,controlReturn:0x67b93c,sensorReturn:0x67bd10,
 maximumRows:256,minimumSampleMs:1000,maximumThreads:64,maximumDepth:8
};
function lensContractCheck(p,n,alignment=1){
 if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
 const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned read');
 let cursor=a,end=a.add(n);for(let i=0;i<8;i++){
  const r=Process.findRangeByAddress(cursor);if(!r||!r.protection.includes('r')||cursor.compare(r.base)<0)throw new Error('Unreadable range');
  const limit=r.base.add(r.size);if(cursor.compare(limit)>=0)throw new Error('Empty range');if(end.compare(limit)<=0)return p;cursor=limit;
 }throw new Error('Read span bound');
}
function lensContractString(p,n){const b=new Uint8Array(lensContractCheck(p,n).readByteArray(n)),end=b.indexOf(0);if(end<0)throw new Error('String bound');return String.fromCharCode(...b.subarray(0,end));}
function lensContractHex(p,n){return Array.from(new Uint8Array(lensContractCheck(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
function lensContractBuildId(m){
 const b=lensContractCheck(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
 const off=Number(b.add(32).readU64()),sz=b.add(54).readU16(),count=b.add(56).readU16();
 if(!Number.isSafeInteger(off)||off<0||off>4096||sz!==56||count>32)throw new Error('ELF header bounds');
 for(let i=0;i<count;i++){
  const ph=lensContractCheck(b.add(off+i*sz),56,8);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bounds');
  const notes=lensContractCheck(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return lensContractHex(p.add(16),d);j+=next;}
 }
 // The verified tag-table patch reuses PT_NOTE; its original GNU note stays mapped.
 if(m.path===lensCustomizationSpec.override.path&&
    lensContractHex(b.add(64+5*56),56)==='010000000600000000d077000000000000e07c000000000000e07c0000000000206500000000000020650000000000000010000000000000'&&
    lensContractHex(b.add(0x2f8),32)==='040000001000000003000000474e55007c18427160e73679b4e968f41b443036')return lensCustomizationSpec.override.buildId;
 throw new Error('Build ID absent');
}

const customizationModules=Object.fromEntries(['override','metadata'].map(k=>{
 const s=lensCustomizationSpec[k],m=Process.getModuleByName(s.name);
 if(m.path!==s.path||lensContractBuildId(m)!==s.buildId)throw new Error('Exact loaded identity '+k);return [k,m];
}));
const entryAddresses={};
for(const [key,owner,offset,symbol,head] of lensCustomizationSpec.entries){
 const m=customizationModules[owner],p=m.base.add(offset),range=Process.findRangeByAddress(p);
 if(!range||!range.protection.includes('x')||lensContractHex(p,16)!==head||(symbol&&!m.getExportByName(symbol).equals(p)))throw new Error('Whole-entry ABI guard '+key);
 entryAddresses[key]=p;
}
const overrideBase=customizationModules.override.base,contexts=new Map(),listeners=[],rows=[];
const counts={execute:0,fill:0,adjust:0,selected:0,tagReturns:0,errors:0,limitSkipped:0,stackSkipped:0};
let stopped=false,lastSampleMs=-Infinity,serial=0;
function customizationKey(p){return p.and(ptr('0x00ffffffffffffff')).toString();}
function customizationCaller(p){try{return p.strip();}catch(_){return p;}}
function customizationModes(p){
 const a=new Uint8Array(lensContractCheck(p,0x44,4).readByteArray(0x44)),d=new DataView(a.buffer,a.byteOffset,a.byteLength),count=d.getUint32(0,true);
 if(count<1||count>8)throw new Error('Mode count bound');
 const modes=Array.from({length:count},(_,i)=>[d.getUint32(4+8*i,true),d.getUint32(8+8*i,true)]);
 const sensor=modes.filter(([kind])=>kind===1),feature=modes.filter(([kind])=>kind===3);
 return {count,modes,kind1:sensor.length===1?sensor[0][1]:null,kind1LowU16:sensor.length===1?sensor[0][1]&65535:null,profile:feature.length===1?feature[0][1]:null};
}
// ponytail: per-thread nesting is bounded; skip overflow rather than infer parent identity.
function customizationPush(thread,kind,value){
 let c=contexts.get(thread);if(!c){if(contexts.size>=lensCustomizationSpec.maximumThreads){counts.stackSkipped++;return null;}c={execute:[],fill:[],adjust:[],overflow:{execute:0,fill:0,adjust:0}};contexts.set(thread,c);}
 const token={thread,kind,value,overflow:c[kind].length>=lensCustomizationSpec.maximumDepth||c.overflow[kind]>0};
 if(token.overflow){c.overflow[kind]++;counts.stackSkipped++;}else c[kind].push(token);return token;
}
function customizationTop(thread,kind){const c=contexts.get(thread);return c&&!c.overflow[kind]?c[kind].at(-1)?.value:null;}
function customizationPop(token){
 if(!token)return;const c=contexts.get(token.thread);if(!c)return;
 if(token.overflow)c.overflow[token.kind]--;else if(c[token.kind].at(-1)===token)c[token.kind].pop();else{c[token.kind]=[];counts.stackSkipped++;}
 if(['execute','fill','adjust'].every(k=>!c[k].length&&!c.overflow[k]))contexts.delete(token.thread);
}
function customizationError(stage,e){counts.errors++;if(counts.errors<=16)send({event:'lens-customization-error',stage,error:String(e),readOnly:true});}
listeners.push(Interceptor.attach(entryAddresses.execute,{
 onEnter(args){if(stopped)return;counts.execute++;this.customizationToken=customizationPush(this.threadId,'execute',{usecase:customizationKey(args[0]),request:args[1]});},
 onLeave(){customizationPop(this.customizationToken);}
}));
listeners.push(Interceptor.attach(entryAddresses.fill,{
 onEnter(args){if(stopped)return;counts.fill++;
  const request=customizationCaller(this.returnAddress).equals(overrideBase.add(lensCustomizationSpec.fillReturn))?customizationTop(this.threadId,'execute'):null;
  this.customizationToken=customizationPush(this.threadId,'fill',{metadata:customizationKey(args[0]),naturalSensorMode:args[2].toUInt32(),usecaseMode:args[1].toUInt32(),output:args[7],request,adjustments:[]});
 },
 onLeave(){const token=this.customizationToken;try{if(!stopped&&token&&!token.overflow){const f=token.value;
   for(const row of f.adjustments){if(!f.output.isNull())row.fillOutput=customizationModes(f.output);else row.fillOutput=null;row.fillReturnedWallMs=Date.now();rows.push(row);send({event:'lens-customization-selection',...row});}
  }}catch(e){customizationError('fill-leave',e);}finally{customizationPop(token);}}
}));
listeners.push(Interceptor.attach(entryAddresses.adjust,{
 onEnter(args){if(stopped)return;counts.adjust++;
  // Always shadow nested Adjust calls, including unselected samples.
  const placeholder={selected:false},token=customizationPush(this.threadId,'adjust',placeholder);this.customizationToken=token;if(!token||token.overflow)return;
  if(!customizationCaller(this.returnAddress).equals(overrideBase.add(lensCustomizationSpec.adjustReturn)))return;
  const f=customizationTop(this.threadId,'fill');if(!f||f.metadata!==customizationKey(args[0]))return;
  if(counts.selected>=lensCustomizationSpec.maximumRows||Date.now()-lastSampleMs<lensCustomizationSpec.minimumSampleMs){counts.limitSkipped++;return;}
  try{
   const before=customizationModes(args[1]);
   const request=f.request?{usecase:f.request.usecase,request:customizationKey(f.request.request),frame:lensContractCheck(f.request.request,4,4).readU32()}:null;
   lastSampleMs=Date.now();counts.selected++;
   Object.assign(placeholder,{selected:true,parameter:args[1],fill:f,row:{call:++serial,thread:this.threadId,metadata:f.metadata,naturalSensorMode:f.naturalSensorMode,naturalSensorLowU16:f.naturalSensorMode&65535,usecaseMode:f.usecaseMode,beforeAdjust:before,afterAdjust:null,control:null,sensor:null,request,requestAssociationProven:request!==null,physicalCameraId:null,queryTreeAssociationProven:false,sourceOriginalRuntimeObserved:false,wallMs:Date.now(),readOnly:true,nativeCallsAdded:0,metadataWritten:false,argumentsChanged:false,returnChanged:false}});
  }catch(e){customizationError('adjust-enter',e);}
 },
 onLeave(){const token=this.customizationToken;try{if(!stopped&&token&&!token.overflow&&token.value.selected){const a=token.value;
   a.row.afterAdjust=customizationModes(a.parameter);a.row.adjustReturnedWallMs=Date.now();a.row.controlBit1Observed=a.row.control?.present===true?!!(a.row.control.value&2):null;
   a.row.kind1Changed=a.row.beforeAdjust.kind1!==a.row.afterAdjust.kind1;a.fill.adjustments.push(a.row);
  }}catch(e){customizationError('adjust-leave',e);}finally{customizationPop(token);}}
}));
for(const method of ['nativeTag','frameworkTag'])listeners.push(Interceptor.attach(entryAddresses[method],{
 onEnter(args){if(stopped)return;
  // Unrelated hot-path calls require no range, name or data reads.
  const caller=customizationCaller(this.returnAddress),kind=caller.equals(overrideBase.add(lensCustomizationSpec.controlReturn))?'control':caller.equals(overrideBase.add(lensCustomizationSpec.sensorReturn))?'sensor':null;if(!kind)return;
  const a=customizationTop(this.threadId,'adjust');if(!a?.selected||a.row.metadata!==customizationKey(args[0]))return;
  const name=kind==='control'?lensCustomizationSpec.controlName:lensCustomizationSpec.sensorName;
  if(!args[1].equals(overrideBase.add(lensCustomizationSpec.section))||!args[2].equals(overrideBase.add(name))||args[3].toUInt32()!==0)return;
  this.customizationTag={a,kind,method};
 },
 onLeave(result){const tag=this.customizationTag;if(stopped||!tag)return;try{
  if(customizationTop(this.threadId,'adjust')!==tag.a)return;
  const value={method:tag.method,pointer:customizationKey(result),present:!result.isNull(),value:result.isNull()?null:lensContractCheck(result,1).readU8()};tag.a.row[tag.kind]=value;counts.tagReturns++;
 }catch(e){customizationError('tag-return',e);}}
}));
function customizationSnapshot(){return {counts:{...counts},rows:rows.slice(),activeThreads:contexts.size,stopped,readOnly:true,nativeCallsAdded:0,metadataWritten:false,retainedListeners:listeners.length,detachRequested:0,stopNativeReads:false,stopNativeCalls:false,requiresProviderRestartBeforeScriptUnload:true};}
globalThis.nezha28LensCustomizationObserver={snapshot:customizationSnapshot,stop(){stopped=true;return customizationSnapshot();}};
rpc.exports={snapshot:customizationSnapshot,stop(){return globalThis.nezha28LensCustomizationObserver.stop();}};
send({event:'lens-customization-ready',spec:lensCustomizationSpec,wholeEntriesOnly:true,readOnly:true,nativeCallsAdded:0,metadataWritten:false,physicalCameraIdInferred:false,sourceOriginalRuntimeObserved:false,limits:['Samples are limited to one per second and 256 rows per provider lifetime.','Request frame/usecase is reported only for same-thread direct ExecuteCaptureRequest -> Fill -> Adjust; no physical lens or IQ cross-thread association is inferred.','No source-original runtime is observed; target customization may differ from source.','Listeners are retained until the owned provider restart before script unload.']});
