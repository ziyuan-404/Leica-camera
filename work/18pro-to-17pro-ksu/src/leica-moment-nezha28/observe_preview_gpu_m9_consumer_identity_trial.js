'use strict';
// Optional diagnostic only. Observe the original source GetRealCCT invocation;
// never invoke a source helper, mutate its result, or feed a SAT/CCT bridge.
const consumerIdentityNames=[
  {kind:'physicalCamera',name:'xiaomi.snapshot.physCameraId',sourceIndex:199,maximumBytes:1},
  {kind:'multiCamera',name:'com.qti.chi.multicamerainfo.MultiCameraIds',sourceIndex:163,maximumBytes:20},
  {kind:'snapshotRequest',name:'xiaomi.ai.asd.SnapshotReqInfo',sourceIndex:242,maximumBytes:100}
];
const consumerIdentityTypeBytes=[1,4,4,8,8,8];
function consumerIdentityDecode(entry,spec,r){
  const [tag,index,type,reserved,countValue,data]=entry,count=Number(countValue.toString());
  const row={kind:spec.kind,name:spec.name,sourceIndex:spec.sourceIndex,tag:Number(tag),index:Number(index),type:Number(type),reserved:Number(reserved),count,data:r.key(data)};
  if(row.type===6||count===0||r.isNull(data)){row.present=false;return row;}
  if(!Number.isSafeInteger(count)||count<0||count>1048576||!Number.isInteger(row.type)||row.type<0||row.type>5)throw new Error('Entry type/count bound');
  row.present=true;row.availableBytes=count*consumerIdentityTypeBytes[row.type];
  // Identity layouts are not inferred from differently typed vendor entries.
  if(row.type!==0&&row.type!==1){row.decodeSkipped='Only raw BYTE/INT32 identity data';return row;}
  const bytes=Math.min(row.availableBytes,spec.maximumBytes),p=r.check(data,bytes,1);
  row.copiedBytes=bytes;row.firstBytesHex=r.hex(p,bytes);
  if(spec.kind==='physicalCamera')row.rawFirstByte=r.u8(p);
  else row.rawWordsU32=Array.from({length:Math.floor(bytes/4)},(_,i)=>r.u32(r.add(p,4*i)));
  row.requestIdSemanticsProven=false;row.awbProducerAssociationProven=false;
  return row;
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={names:consumerIdentityNames,typeBytes:consumerIdentityTypeBytes,decode:consumerIdentityDecode};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const root='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/';
  const specs={
    helper:{path:root+'libmetadataHelper.so',buildId:'f104c12664f3260b6238fe1901654a59',entry:0x277dc,
      symbol:'_ZN10metahelper18metadataHelperBase10GetRealCCTENSt3__110shared_ptrI10MiMetadataEEPj',vptr:0x48768,slot:0x2c0},
    plugin:{path:root+'com.xiaomi.plugin.legendST.so',buildId:'610bba80296baa57f128bbc721436157',caller:0x9810,
      callSite:0x97f8,callHead:'280340f9086141f9e1830891e2330991e00319aa00013fd6'},
    metadata:{path:'/odm/lib64/libcom.xiaomi.metadatautils.so',buildId:'3c38d5e1c4299ddc32bd8cd950c967ff',entry:0xdf30,
      symbol:'_ZNK10MiMetadata4findEPKc',head:'3f2303d5ff0301d1fd7b01a9f51300f9'}
  };
  const counts={calls:0,completed:0,rejected:0,limitSkipped:0,errors:0,readOnlyFindCalls:0};
  const maximumCalls=8;let stopped=false;
  function key(p){return p.and(ptr('0x00ffffffffffffff')).toString();}
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read bytes bound');
    const canonical=p.and(ptr('0x00ffffffffffffff'));
    if(canonical.isNull()||!canonical.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned read');
    const range=Process.findRangeByAddress(canonical);
    if(!range||!range.protection.includes('r')||canonical.compare(range.base)<0||canonical.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');
    return p;
  }
  function hex(p,n){return Array.from(new Uint8Array(check(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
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
        if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;}
    }throw new Error('Build ID absent');
  }
  function exact(spec){const matches=Process.enumerateModules().filter(m=>m.path===spec.path);
    if(matches.length!==1||buildId(matches[0])!==spec.buildId)throw new Error('Exact module identity '+spec.path);return matches[0];}
  function exportedAddress(m,spec){const p=m.getExportByName(spec.symbol);
    if(!p.equals(m.base.add(spec.entry)))throw new Error('Export/address guard '+spec.symbol);return p;}
  const reader={key,isNull:p=>p.isNull(),check,hex,add:(p,n)=>p.add(n),u8:p=>p.readU8(),u32:p=>p.readU32()};
  const names=consumerIdentityNames.map(s=>({...s,pointer:Memory.allocUtf8String(s.name)}));
  function sample(sharedPair,context){
    if(stopped)return;
    // This callback is called only by the NEW exact-entry companion, before the
    // original helper executes. Do not re-read the already-attached helper head.
    if(!context||context.installer!=='preview-gpu-m9-metadata-identity-v1'||context.wholeEntryGuarded!==true||
       context.kind!=='cct'||context.entryOffset!==0x277dc||context.callerOffset!==0x9810||
       !Number.isInteger(context.sequence)||context.sequence<1){counts.rejected++;return;}
    if(counts.calls>=maximumCalls){counts.limitSkipped++;return;}
    const call=++counts.calls;
    try{
      const helper=exact(specs.helper),plugin=exact(specs.plugin),metadata=exact(specs.metadata);
      const target=exportedAddress(helper,specs.helper),findEntry=exportedAddress(metadata,specs.metadata);
      const findRange=Process.findRangeByAddress(findEntry);
      if(!findRange||!findRange.protection.includes('x')||hex(findEntry,16)!==specs.metadata.head)throw new Error('Whole-entry metadata find guard');
      if(hex(plugin.base.add(specs.plugin.callSite),24)!==specs.plugin.callHead)throw new Error('Exact source ST callsite');
      const vptr=check(context.helperThis,8,8).readPointer();
      if(!vptr.equals(helper.base.add(specs.helper.vptr))||!check(vptr.add(specs.helper.slot),8,8).readPointer().equals(target))throw new Error('Exact source helper object/slot');
      const pair=check(sharedPair,16,8),object=pair.readPointer(),owner=pair.add(8).readPointer();check(object,0x80,8);check(owner,16,8);
      const find=new NativeFunction(findEntry,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
      const values=names.map(s=>{counts.readOnlyFindCalls++;return consumerIdentityDecode(find(object,s.pointer),s,reader);});
      counts.completed++;
      send({event:'m9-consumer-identity-values',call,sequence:context.sequence,thread:context.thread,
        moduleGeneration:helper.path+'@'+helper.base.toString(),helperThis:key(context.helperThis),metadata:key(object),owner:key(owner),
        callerOffset:specs.plugin.caller,wallMs:Date.now(),values,observedAt:'original-helper-entry-before-execution',
        nativeReadOnlyFindCalls:3,sourceHelperInvocationsAdded:0,newHooks:false,outputRead:false,
        metadataWritten:false,argumentsChanged:false,returnChanged:false,readOnly:true,cacheFeedsConsumer:false,
        producerRequestAssociationProven:false});
    }catch(e){counts.errors++;send({event:'m9-consumer-identity-error',call,sequence:context.sequence,error:String(e),readOnly:true,metadataWritten:false});}
  }
  function snapshot(){return {counts:{...counts},stopped,maximumCalls,maximumCopiedBytesPerCall:121,newHooks:false,
    retainedNativePointers:false,cacheFeedsConsumer:false,metadataWritten:false,sourceHelperInvocationsAdded:0,
    requiresExactWholeEntryCompanion:true,stopNativeReads:false,stopNativeCalls:false};}
  globalThis.nezha28M9ConsumerIdentityObserver={sample,snapshot,stop(){stopped=true;return snapshot();}};
  rpc.exports={snapshot,stop(){return globalThis.nezha28M9ConsumerIdentityObserver.stop();}};
  send({event:'m9-consumer-identity-ready',specs,names:consumerIdentityNames,readOnly:true,newHooks:false,
    nativeReadOnlyFindCallsPerSample:3,maximumCalls,maximumCopiedBytesPerCall:121,sourceHelperInvocationsAdded:0,
    metadataWritten:false,cacheFeedsConsumer:false,requiresExactWholeEntryCompanion:true,
    limits:['Raw consumer tags do not establish producer request/session semantics.',
      'No output or return-status read; existing compatibility behavior is unchanged.',
      'Companion native listeners must remain loaded until the owned provider restart.']});
}
