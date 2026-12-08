'use strict';
// Bounded, read-only CHI contract capture; detaches hot hooks after eight calls.
const awbPublicSpec=[
 {path:'/odm/lib64/camera/components/com.xiaomi.stats.awb.so',id:'8ebf7bc745687a3b527d076cc3a546c1',entries:[
  {kind:'create',va:0x8fc0,head:'3f2303d5fd7bbaa9fb0b00f9fa6702a9'},
  {kind:'get',va:0x8390,head:'3f2303d5ff4301d1fd7b02a9f65703a9'},
  {kind:'set',va:0x8620,head:'3f2303d5ff0302d1fd7b02a9fb1b00f9'},
  {kind:'process',va:0x8d80,head:'3f2303d5ff4301d1fd7b02a9f51b00f9'}]},
 {path:'/odm/lib64/hw/camera.qcom.core.so',id:'e5af556a7bfd9e1adea21efef7ac64df',entries:[
  {kind:'oem',va:0x155c890,head:'3f2303d5eb2bb86de923016dfd7b02a9'}]}
];
const awbPublicGetSeen=new Set();
const awbPublicHooks=[],awbPublicCounts={},awbPublicRecords=[];
const awbPublicParserAllocations=[];
let awbPublicStopped=false;
function awbPublicSpan(p,n){
 // Frida hides its own allocations from Process.findRangeByAddress.
 if(Number.isSafeInteger(n)&&n>=0&&n<=4096&&awbPublicParserAllocations.some(r=>p.compare(r.p)>=0&&p.add(n).compare(r.p.add(r.n))<=0))return p;
 const a=p.and(ptr('0x00ffffffffffffff')),r=Process.findRangeByAddress(a);
 if(a.isNull()||!r||!r.protection.includes('r')||!Number.isSafeInteger(n)||n<0||n>4096||a.add(n).compare(r.base.add(r.size))>0)throw Error('AWB readable span');
 return p;
}
function awbPublicHex(p,n){return Array.from(new Uint8Array(awbPublicSpan(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
function awbPublicList(p,child=false){
 awbPublicSpan(p,16);const n=p.add(8).readU32(),rows=[];
 if(n>64)throw Error('AWB count bound');
 const base=p.readPointer(),stride=child?24:16;
 if(n)awbPublicSpan(base,n*stride);
 for(let i=0;i<n;i++){
  const e=base.add(i*stride),data=e.readPointer(),size=e.add(8).readU32(),type=e.add(child?16:12).readU32();
  const row={type,size,pointer:data.toString()};
  if(!data.isNull()&&size){
   try{row.head=awbPublicHex(data,Math.min(size,64));}catch(error){row.readError=String(error);}
   if(!child&&type===40&&size===16)row.oem=awbPublicList(data,true);
  }
  rows.push(row);
 }
 return {pointer:p.toString(),count:n,rows};
}
function awbPublicParserCheck(){
 // Parser-only memory, never passed to a camera function.
 const alloc=n=>{const p=Memory.alloc(n);awbPublicParserAllocations.push({p,n});return p;};
 try{
 const flag=alloc(4),child=alloc(24),childList=alloc(16),row=alloc(16),list=alloc(16);
 flag.writeU32(1);child.writeByteArray(new Uint8Array(24));child.writePointer(flag);child.add(8).writeU32(4);child.add(16).writeU32(23);
 childList.writePointer(child);childList.add(8).writeU32(1);row.writePointer(childList);row.add(8).writeU32(16);row.add(12).writeU32(40);
 list.writePointer(row);list.add(8).writeU32(1);const before=awbPublicHex(child,24),out=awbPublicList(list);
 if(out.rows[0].oem.rows[0].type!==23||out.rows[0].oem.rows[0].head!=='01000000'||awbPublicHex(child,24)!==before)throw Error('AWB parser check');
 list.add(8).writeU32(65);let refused=false;try{awbPublicList(list);}catch(_){refused=true;}if(!refused)throw Error('AWB parser count check');
 return {passed:true,nativeCameraCalls:0,sourceObjectsCreated:0};
 }finally{awbPublicParserAllocations.length=0;}
}
function awbPublicRecord(row){awbPublicRecords.push(row);send({event:'awb-public-contract',readOnly:true,argumentsChanged:false,...row});}
rpc.exports={load(){
 if(awbPublicHooks.length||awbPublicStopped)throw Error('One trial only');
 const check=awbPublicParserCheck();
 for(const spec of awbPublicSpec){
  const matches=Process.enumerateModules().filter(m=>m.path===spec.path);if(matches.length!==1)throw Error('Exact AWB module');
  const m=matches[0];if(privateFactoryId(m)!==spec.id)throw Error('AWB Build ID');
  for(const e of spec.entries){
   privateFactoryGuard(m,e);awbPublicCounts[e.kind]=0;
   let listener;
   listener=Interceptor.attach(m.base.add(e.va),{
    onEnter(args){
     this.awbSample=null;if(awbPublicStopped||awbPublicCounts[e.kind]>=(e.kind==='get'?16:8))return;
     if(e.kind==='get'){const type=args[1].readU32();if(awbPublicGetSeen.has(type))return;awbPublicGetSeen.add(type);}
     awbPublicCounts[e.kind]++;
     try{
      const sample={kind:e.kind,ordinal:awbPublicCounts[e.kind],thread:this.threadId,self:args[0].toString()};
      if(e.kind==='oem'){
       const info=awbPublicSpan(args[1],0x360),module=info.add(0xb8).readPointer();
       sample.request=info.add(8).readU64().toString();sample.camera=info.add(0x35c).readU32();
       sample.module=module.isNull()?null:awbPublicSpan(module,4).readU32();
       sample.oemInfo=info.toString();this.awbOutput=args[2];this.awbSelf=args[0];
      }else{
       sample.inputs=awbPublicList(e.kind==='get'?args[1].add(8):args[e.kind==='create'?0:1]);
       if(e.kind==='get'){sample.queryType=args[1].readU32();this.awbOutput=args[1].add(24);sample.outputsBefore=awbPublicList(this.awbOutput,true);}
       if(e.kind==='create')this.awbOutput=args[1];
       if(e.kind==='process'){this.awbOutput=args[2];sample.outputsBefore=awbPublicList(args[2],true);}
      }
      this.awbSample=sample;
     }catch(error){awbPublicRecord({kind:e.kind,stage:'enter',error:String(error)});}
    },
    onLeave(ret){
     if(this.awbSample){
      try{
       const sample=this.awbSample;sample.returnRaw=ret.toInt32();
       if(e.kind==='oem'){
        sample.setList=awbPublicList(this.awbOutput);
        const current=awbPublicSpan(this.awbSelf.add(0x73650),8).readPointer();
        if(!current.isNull()){
         awbPublicSpan(current,0x360);const module=current.add(0xb8).readPointer();
         sample.currentInfo={pointer:current.toString(),request:current.add(8).readU64().toString(),camera:current.add(0x35c).readU32(),
          module:module.isNull()?null:awbPublicSpan(module,4).readU32()};
        }
       }
       if(e.kind==='create')sample.instance=awbPublicSpan(this.awbOutput,8).readPointer().toString();
       if(e.kind==='process'||e.kind==='get')sample.outputsAfter=awbPublicList(this.awbOutput,true);
       awbPublicRecord(sample);
      }catch(error){awbPublicRecord({kind:e.kind,stage:'leave',error:String(error)});}
     }
     if(awbPublicCounts[e.kind]>=(e.kind==='get'?16:8))listener.detach();
    }
   });awbPublicHooks.push(listener);
  }
 }
 const result={event:'awb-public-contract-ready',provider:Process.id,parserCheck:check,readOnly:true,maxCallsPerHook:8,
  sourceObjectsCreated:0,processingChanged:false,metadataWritten:false};send(result);return result;
},stop(){
 awbPublicStopped=true;for(const h of awbPublicHooks)h.detach();Interceptor.flush();
 return {stopped:true,counts:awbPublicCounts,records:awbPublicRecords.length,readOnly:true,metadataWritten:false,processingChanged:false};
}};
