'use strict';
// Serialize source preview publication for the target metadata ABI.
// Snapshot routing is handled separately by route_asd_snapshot.js.
// Source algorithm, native history and global pools stay in the source layout.
const smartaeSourceSize=3468,smartaeTargetSize=3464,smartaeInsertedAt=0x494;
function smartaePack(bytes){
 if(bytes.length!==smartaeSourceSize)throw Error('Source SmartAE output size');
 const out=new Uint8Array(smartaeTargetSize);
 out.set(bytes.subarray(0,smartaeInsertedAt));out.set(bytes.subarray(smartaeInsertedAt+4),smartaeInsertedAt);return out;
}
function smartaeUnpack(bytes){
 if(bytes.length!==smartaeTargetSize)throw Error('Target SmartAE output size');
 const out=new Uint8Array(smartaeSourceSize);
 out.set(bytes.subarray(0,smartaeInsertedAt));out.set(bytes.subarray(smartaeInsertedAt),smartaeInsertedAt+4);return out;
}
if(typeof Process==='undefined'){
 const assert=require('assert'),bytes=Uint8Array.from({length:3464},(_,i)=>(i*37)&255);
 assert.deepStrictEqual(smartaePack(smartaeUnpack(bytes)),bytes);
 assert.throws(()=>smartaePack(bytes));assert.throws(()=>smartaeUnpack(new Uint8Array(3468)));
 assert.deepStrictEqual(Array.from(smartaeUnpack(bytes).subarray(0x494,0x498)),[0,0,0,0]);
 console.log('SmartAE serialization bounds and every-byte roundtrip passed');
}else{
 const source=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so','8085dd2a77246b371f2c457983fb2fcc');
 const hooks=[],counts={metadata:0,errors:0};
 const update=source.enumerateImports().filter(i=>i.name==='_ZN10MiMetadata6updateEjPKhm');
 if(update.length!==1)throw Error('ASD byte metadata update import');
 const owner=Process.findModuleByAddress(update[0].address);
 if(!owner||owner.path!=='/odm/lib64/libcom.xiaomi.metadatautils.so')throw Error('Metadata copy owner');
 privateFactoryGuard(source,{va:0x7c80c,head:'88ab97526202088b83b18152668d0094'});
 hooks.push(Interceptor.attach(update[0].address,{
  onEnter(args){
   this.scratch=null;
   if(!this.returnAddress.equals(source.base.add(0x7c81c)))return;
   if(args[3].toUInt32()!==3468)throw Error('Source SmartAE metadata length');
   this.scratch=Memory.alloc(3464);this.scratch.writeByteArray(smartaePack(new Uint8Array(args[2].readByteArray(3468))));
   args[2]=this.scratch;args[3]=ptr(3464);counts.metadata++;
  },onLeave(){this.scratch=null;}
 }));
 send({event:'smartae-output-abi-ready',source:3468,target:3464,insertedAt:0x494,sourceAlgorithmUnchanged:true});
 rpc.exports={stop(){for(const h of hooks)h.detach();return counts;}};
}
