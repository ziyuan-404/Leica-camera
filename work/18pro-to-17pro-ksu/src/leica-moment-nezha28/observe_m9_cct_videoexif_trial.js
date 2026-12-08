'use strict';
// Independent optional callback for the existing exact GetRealCCT entry observer.
// No new hooks, no replacement, no metadata writes, no native pointers retained.
// VideoExif diagnostic is opt-in at the existing original helper return, before fallback.
const cctContractNames=[
  ['realCCT','com.xiaomi.camera.statsawb.realCCT'],
  ['oldAWBCCT','org.quic.camera2.statsconfigs.AWBFrameControlCCT'],
  ['oldAWB','com.qti.stats.internal.perFrame.frameControl.AWBFrameControl'],
  ['videoDebugAWBCCT','com.xiaomi.camera.videoDebugInfo.awbCCT']
];
const cctContractTypeBytes=[1,4,4,8,8,8];
function cctContractBound(n,max,label){if(!Number.isSafeInteger(n)||n<0||n>max)throw new Error(label+' bound');return n;}
function cctVideoDebugDecode(reader,row,data){
  row.producerField='VideoExif+0x88 = ColorSync SATAlgoInfo+8, before ColorPreference';
  row.acceptedRangePolicy=[1000,20000]; // Diagnostic admission only; no conversion or bridge use.
  if(row.type!==0||row.count!==42){row.decodeSkipped='expected BYTE/count42';return row;}
  const p=reader.check(data,42,1),hex=reader.hex(p,42);row.firstBytesHex=hex;
  row.headerU16LE=parseInt(hex.slice(2,4)+hex.slice(0,2),16);
  if(row.headerU16LE!==0x0430){row.decodeSkipped='expected header0x0430';return row;}
  // Byte decode intentionally accepts the producer's unaligned u32 at blob+0x1e.
  row.satCctRawU32At1e=parseInt(hex.slice(66,68)+hex.slice(64,66)+hex.slice(62,64)+hex.slice(60,62),16);
  row.accepted=Number.isInteger(row.satCctRawU32At1e)&&row.satCctRawU32At1e>=1000&&row.satCctRawU32At1e<=20000;
  if(!row.accepted)row.decodeSkipped='CCT outside diagnostic range';
  return row;
}
function cctContractDecode(reader,entry,kind){
  const [tag,index,type,reserved,countValue,data]=entry,count=Number(countValue.toString());
  const row={tag:Number(tag),index:Number(index),type:Number(type),reserved:Number(reserved),count,data:reader.key(data)};
  if(row.type===6||count===0||reader.isNull(data)){row.present=false;return row;}
  cctContractBound(count,1048576,'entry count');cctContractBound(row.type,5,'entry type');
  if(kind==='videoDebugAWBCCT'){row.present=true;return cctVideoDebugDecode(reader,row,data);}
  const available=count*cctContractTypeBytes[row.type],needed=kind==='oldAWB'?16:4;
  row.present=true;row.availableBytes=available;
  if(available<needed){row.decodeSkipped='short entry';return row;}
  const p=reader.check(data,needed,1);row.firstBytesHex=reader.hex(p,needed);
  if(kind==='oldAWB'){
    row.qcomFirst16={gainFloat0:reader.f32(p),gainFloat1:reader.f32(reader.add(p,4)),gainFloat2:reader.f32(reader.add(p,8)),cctRawU32At0c:reader.u32(reader.add(p,12))};
    row.qcomFirst16.allThreeGainsFinitePositive=[row.qcomFirst16.gainFloat0,row.qcomFirst16.gainFloat1,row.qcomFirst16.gainFloat2].every(v=>Number.isFinite(v)&&v>0);
  }else{
    row.rawU32=reader.u32(p);row.rawI32=reader.i32(p);row.rawF32=reader.f32(p);
    row.typedScalar=row.type===1?row.rawI32:row.type===2?row.rawF32:null;
    row.typedScalarKind=row.type===1?'int32':row.type===2?'float32':'unclassified';
  }
  return row;
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={names:cctContractNames,typeBytes:cctContractTypeBytes,bound:cctContractBound,decode:cctContractDecode};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const cctContractSpec={path:'/odm/lib64/libcom.xiaomi.metadatautils.so',buildId:'3c38d5e1c4299ddc32bd8cd950c967ff',find:0xdf30,findGuard:'3f2303d5ff0301d1fd7b01a9f51300f9'};
  const cctContractCounts={calls:0,completed:0,errors:0,rejected:0,limitSkipped:0,compatReads:0};let cctContractStopped=false,cctContractNative=null;
  const cctVideoCounts={calls:0,completed:0,errors:0,limitSkipped:0};
  function cctContractUntag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function cctContractCheck(p,n,alignment){
    cctContractBound(n,4096,'read bytes');const canonical=cctContractUntag(p);
    if(canonical.isNull()||!canonical.and(ptr(alignment-1)).isNull())throw new Error('null/misaligned '+canonical);
    const range=Process.findRangeByAddress(canonical);
    if(!range||!range.protection.includes('r')||range.base.add(range.size).sub(canonical).compare(ptr(n))<0)throw new Error('unreadable '+canonical+' size '+n);
    return p; // Preserve the original allocation tag for actual reads/native calls.
  }
  function cctContractHex(p,n){return Array.from(new Uint8Array(cctContractCheck(p,n,1).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
  const cctContractReader={key:p=>cctContractUntag(p).toString(),isNull:p=>p.isNull(),check:cctContractCheck,add:(p,n)=>p.add(n),hex:cctContractHex,u32:p=>p.readU32(),i32:p=>p.readS32(),f32:p=>p.readFloat()};
  function cctContractBuildId(m){
    const b=cctContractCheck(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();cctContractBound(off,4096,'ELF phoff');cctContractBound(count,32,'ELF phnum');if(size!==56)throw new Error('ELF phentsize');
    for(let i=0;i<count;i++){const ph=cctContractCheck(b.add(off+i*size),56,8);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());cctContractBound(va,m.size,'ELF note VA');cctContractBound(n,4096,'ELF note bytes');const notes=cctContractCheck(b.add(va),n,4);
      for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note bound');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return cctContractHex(p.add(16),d);j+=next;}}
    throw new Error('Build ID absent');
  }
  function cctContractGetNative(){
    const modules=Process.enumerateModules().filter(m=>m.path===cctContractSpec.path);if(modules.length!==1)throw new Error('Exact metadatautils module');const m=modules[0];
    if(cctContractNative&&cctContractNative.base===m.base.toString())return cctContractNative;
    if(cctContractBuildId(m)!==cctContractSpec.buildId||cctContractHex(m.base.add(cctContractSpec.find),16)!==cctContractSpec.findGuard)throw new Error('Metadata find identity/entry guard');
    const find=new NativeFunction(m.base.add(cctContractSpec.find),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
    cctContractNative={base:m.base.toString(),find,names:cctContractNames.map(([kind,name])=>({kind,name,key:Memory.allocUtf8String(name)}))};return cctContractNative;
  }
  function cctContractReadPair(sharedPair,includeVideo=false){
    const pair=cctContractCheck(sharedPair,16,8),metadata=pair.readPointer(),owner=pair.add(8).readPointer();
    cctContractCheck(metadata,0x80,8);cctContractCheck(owner,16,8);
    const native=cctContractGetNative(),values=native.names.filter(item=>includeVideo||item.kind!=='videoDebugAWBCCT').map(item=>({kind:item.kind,name:item.name,...cctContractDecode(cctContractReader,native.find(metadata,item.key),item.kind)}));
    return {metadata:cctContractReader.key(metadata),owner:cctContractReader.key(owner),values};
  }
  function cctContractReadForCompatibility(sharedPair,context,includeVideo=false){
    if(cctContractStopped)throw new Error('CCT reader stopped');
    if(!context||context.kind!=='cct'||context.callerOffset!==0x9810||!Number.isInteger(context.sequence)||context.sequence<1)throw new Error('Exact compatibility context');
    cctContractCounts.compatReads++;
    const modules=Process.enumerateModules().filter(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so');
    if(modules.length!==1||cctContractBuildId(modules[0])!=='f104c12664f3260b6238fe1901654a59')throw new Error('Source helper identity');
    const helper=modules[0],vptr=cctContractCheck(context.helperThis,8,8).readPointer();
    if(!vptr.equals(helper.base.add(0x48768))||!cctContractCheck(vptr.add(0x2c0),8,8).readPointer().equals(helper.base.add(0x277dc)))throw new Error('Source helper vptr/CCT slot');
    return cctContractReadPair(sharedPair,includeVideo);
  }
  function cctContractSample(sharedPair,context){
    if(cctContractStopped)return;
    // Caller identity and shared_ptr argument originate from the existing guarded source helper entry.
    if(!context||context.kind!=='cct'||context.callerOffset!==0x9810){cctContractCounts.rejected++;return;}
    if(cctContractCounts.calls>=2){cctContractCounts.limitSkipped++;return;}
    const call=++cctContractCounts.calls;
    try{
      const reading=cctContractReadPair(sharedPair);
      // The original helper/caller owns this live shared_ptr. Only copied numbers/strings leave this callback.
      cctContractCounts.completed++;send({event:'m9-cct-contract-values',call,sequence:context.sequence,thread:context.thread,...reading,
        units:'No conversion: raw vendor scalar and Qcom AWB+0xc u32 recorded; units require actual value agreement',nativeReadOnlyCalls:3,newHooks:false,metadataWritten:false,originalCctReturnChanged:false,readOnly:true});
    }catch(e){cctContractCounts.errors++;send({event:'m9-cct-contract-read-error',call,error:String(e),readOnly:true,metadataWritten:false});}
  }
  function cctVideoSampleAfterOriginal(sharedPair,output,context){
    if(cctContractStopped)return;
    if(cctVideoCounts.calls>=2){cctVideoCounts.limitSkipped++;return;}
    const call=++cctVideoCounts.calls;
    try{
      if(!context||!Number.isInteger(context.originalStatus))throw new Error('Original status required');
      const originalOutput=cctContractCheck(output,4,4).readU32();
      const reading=cctContractReadForCompatibility(sharedPair,context,true);
      cctVideoCounts.completed++;
      send({event:'m9-cct-videoexif-values',call,sequence:context.sequence,thread:context.thread,...reading,
        originalStatus:context.originalStatus,originalOutput,observedAt:'original-helper-return-before-compatibility',
        nativeReadOnlyCalls:4,newHooks:false,metadataWritten:false,originalCctReturnChanged:false,
        usedForCompatibility:false,sourceNewCctEquivalenceProven:false,readOnly:true});
    }catch(e){cctVideoCounts.errors++;send({event:'m9-cct-videoexif-read-error',call,sequence:context&&context.sequence,error:String(e),metadataWritten:false,usedForCompatibility:false,readOnly:true});}
  }
  globalThis.nezha28CCTContractObserver={sample:cctContractSample,sampleAfterOriginal:cctVideoSampleAfterOriginal,readForCompatibility:cctContractReadForCompatibility,snapshot:()=>({counts:{...cctContractCounts},videoDebugCounts:{...cctVideoCounts},maximumVideoDebugBytes:42,videoDebugUsedForCompatibility:false,stopped:cctContractStopped,newHooks:false,maximumCalls:2,maximumBytesPerAWB:16,metadataWritten:false}),stop(){cctContractStopped=true;cctContractNative=null;return this.snapshot();}};
  rpc.exports={stop(){return globalThis.nezha28CCTContractObserver.stop();}};
  send({event:'m9-cct-contract-ready',videoDebugDiagnosticAvailable:true,videoDebugMaximumCalls:2,videoDebugUsedForCompatibility:false,newHooks:false,metadataWritten:false,maximumCalls:2,requiresExistingExactGetRealCCTEntryCallback:true,readOnly:true});
}
