'use strict';
// Only original Create/Destroy, using a live target Create invocation's parameters.
// No SetParam, Process, AWB output routing, gain writes, or synthetic camera frames.
const awbWrapperOwners=[],awbWrapperHooks=[],awbWrapperSeen=new Set(),awbWrapperResults=[];
let awbWrapperStopped=false,awbWrapperBusy=0,awbWrapperPaths=0;
const awbWrapperModule=(name)=>{
 const row=awbLoadSpec.rows.find(r=>r.file===name);return privateFactoryModule(row.path,row.buildId);
};
const awbWrapperCore=awbWrapperModule('libawbcore.so'),awbWrapperSource=awbWrapperModule('com.xiaomi.stats.awb.so');
const awbWrapperTarget=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.awb.so','8ebf7bc745687a3b527d076cc3a546c1');
const awbWrapperNative=(m,va,head,result,args)=>new NativeFunction(privateFactoryGuard(m,{va,head}),result,args);
const awbWrapperCreate=awbWrapperNative(awbWrapperSource,0xa6d0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9','int',['pointer','pointer']);
const awbWrapperDestroy=awbWrapperNative(awbWrapperSource,0x9f70,'3f2303d5ffc301d1fd7b02a9fa6703a9','void',['pointer','pointer']);
function awbWrapperInstances(){
 const table=awbWrapperCore.base.add(awbLoadSpec.table),rows=[];
 for(let i=0;i<16;i++){const p=table.add(8*i).readPointer();if(!p.isNull())rows.push({camera:i,pointer:p.toString()});}return rows;
}
function awbWrapperCamera(list){
 const n=list.add(8).readU32();if(n!==8)throw Error('Actual eight Create params required');
 const rows=list.readPointer();let info=null,sensor=null;
 for(let i=0;i<n;i++){
  const row=rows.add(i*16),type=row.add(12).readU32();
  if(type===5){if(row.add(8).readU32()!==16)throw Error('CameraInfo ABI');info=row.readPointer();}
  if(type===7){
   if(row.add(8).readU32()!==128)throw Error('SensorName ABI');
   const p=row.readPointer(),n=new Uint8Array(p.readByteArray(128)).indexOf(0);
   if(n<1)throw Error('Bounded actual sensor name');sensor=p.readUtf8String(n);
  }
 }
 if(!info||info.isNull()||!sensor)throw Error('Actual camera/sensor missing');
 const camera=info.add(4).readU32();
 const expected={0:'pandora_sunny_stx9500u_wide_ii',2:'pandora_sunny_ov50m_ultra_i',3:'pandora_ofilm_s5kjn5_tele_ii'};
 if(expected[camera]!==sensor)throw Error('Unverified actual sensor identity');
 return {camera,info,sensor};
}
rpc.exports={load(){
 if(awbWrapperStopped||awbWrapperHooks.length||awbWrapperInstances().length)throw Error('Fresh private original AWB required');
 // Same native table destination used by the source ChiAWBAlgorithmEntry.
 awbWrapperNative(awbWrapperCore,0x1eee1c,'f44fbea9fd7b01a9fd430091b4100090','void',['pointer'])(awbWrapperSource.base.add(0x18010));
 for(const row of awbLoadSpec.slots)if(!awbWrapperSource.base.add(0x18010+row.offset).readPointer().equals(awbWrapperCore.base.add(row.va)))throw Error('Source wrapper core table');
 const table=awbWrapperTarget.base.add(0x18060),query=table.add(0x20).readPointer();
 const owner=Process.findModuleByAddress(query);if(!owner||owner.path!=='/odm/lib64/hw/camera.qcom.core.so')throw Error('Actual CHI vendor-tag query '+JSON.stringify(owner&&{path:owner.path,offset:query.sub(owner.base).toString()}));
 awbWrapperNative(awbWrapperSource,0xacd0,'3f2303d5ff0301d1fd7b02a9f44f03a9','void',['pointer'])(table);
 if(privateFactoryHex(awbWrapperSource.base.add(0x180c0),48)!==privateFactoryHex(table,48))throw Error('Original SetInterface copied real target CHI');
 const cache=privateFactoryText('/data/vendor/camera/leica-moment-nezha28/official-awb/cache');
 const pathAddress=privateFactoryGuard(awbWrapperCore,{va:0x1f13e4,head:'ff4304d1fc4f0fa9fd7b10a9fd030491'});
 awbWrapperHooks.push(Interceptor.attach(pathAddress,{onEnter(args){
  const caller=this.returnAddress.sub(awbWrapperCore.base).toString();
  if(!['0x1f0584','0x1f1048'].includes(caller)||!args[4].equals(awbWrapperCore.base.add(0x36a306)))throw Error('Unexpected original warm-start formatter');
  // Directory compatibility only. Original filename, values, decisions and format stay native.
  args[4]=cache;awbWrapperPaths++;
 }}));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x8fc0,head:'3f2303d5fd7bbaa9fb0b00f9fa6702a9'}),{
  onEnter(args){
   this.awbWrapperActual=null;if(awbWrapperStopped)return;
   try{const actual=awbWrapperCamera(args[0]);if(awbWrapperSeen.has(actual.camera))return;
    awbWrapperSeen.add(actual.camera);this.awbWrapperActual={...actual,list:args[0],targetOut:args[1]};
   }catch(error){send({event:'original-awb-wrapper-create-error',error:String(error),stage:'target-enter'});}
  },
  onLeave(ret){
   const actual=this.awbWrapperActual;if(!actual||awbWrapperStopped||ret.toInt32()!==0)return;
   awbWrapperBusy++;
   let source=ptr(0);
   const result={event:'original-awb-wrapper-create-check',camera:actual.camera,sensor:actual.sensor,
    targetInstance:actual.targetOut.readPointer().toString(),cameraFramesProcessed:0,ordinaryRoutingChanged:false,metadataWritten:false};
   try{
    const out=Memory.alloc(8);out.writePointer(ptr(0));awbWrapperOwners.push(out);
    result.originalCreate=awbWrapperCreate(actual.list,out);source=out.readPointer();result.sourceInstance=source.toString();
    if(result.originalCreate!==0||source.isNull())throw Error('Original wrapper Create failed');
    result.sourceCoreCreated=awbWrapperInstances().some(r=>r.camera===actual.camera);
    if(!result.sourceCoreCreated)throw Error('Original source core absent');
   }catch(error){result.error=String(error);}
   finally{
    if(!source.isNull()){
     // Original Destroy ABI: 24-byte row {type, padding, data, size, padding}.
     // CameraInfo is the same live native payload passed to the actual Create.
     const row=Memory.alloc(24),list=Memory.alloc(16);row.writeByteArray(new Uint8Array(24));list.writeByteArray(new Uint8Array(16));
     row.writeU32(1);row.add(8).writePointer(actual.info);row.add(16).writeU32(16);list.writePointer(row);list.add(8).writeU32(1);
     awbWrapperOwners.push(row,list);awbWrapperDestroy(source,list);
     result.sourceCoreCleared=!awbWrapperInstances().some(r=>r.camera===actual.camera);
    }
    awbWrapperBusy--;awbWrapperResults.push(result);send(result);
   }
  }
 }));
 const result={event:'original-awb-wrapper-create-ready',provider:Process.id,sourceCoreTableVerified:true,originalSetInterface:true,
  separateCache:true,realCreateParamsOnly:true,processingChanged:false,fullOriginalStrategyProven:false};send(result);return result;
},stop(){
 if(awbWrapperBusy||awbWrapperInstances().length)throw Error('Source objects not fully cleared');
 awbWrapperStopped=true;for(const h of awbWrapperHooks)h.detach();Interceptor.flush();
 return {stopped:true,results:awbWrapperResults,pathRedirects:awbWrapperPaths,sourceObjectsRemaining:0,cameraFramesProcessed:0,
  ordinaryRoutingChanged:false,metadataWritten:false,fullOriginalStrategyProven:false};
}};
