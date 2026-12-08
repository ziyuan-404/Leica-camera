"use strict";
// Reserve RAW10 plus bounded Legend metadata before allocation; never bypass bounds.
function capacity(old, width, height, moduleId, legend) {
  if(moduleId!==256||legend!==1||width!==4096||height!==3072)return old;
  if(!Number.isSafeInteger(old)||old<1024*1024||old>128*1024*1024)throw Error("JPEG capacity bounds");
  return Math.ceil((old+width*height*10/8+65536)/4096)*4096;
}
if(typeof Process==='undefined') {
  const a=require('assert');
  a.equal(capacity(19042336,4096,3072,256,1),34840576);
  a.equal(capacity(19042336,4096,3072,163,1),19042336);
  a.equal(capacity(19042336,4096,3072,256,2),19042336);
  a.throws(()=>capacity(1,4096,3072,256,1));
  console.log('Legend JPEG capacity checks passed');
}else{
 const hal=Process.getModuleByName('libmicamera_hal_core.so');
 const hex=(p,n)=>Array.from(new Uint8Array(p.readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');
 if(hal.path!=='/odm/lib64/libmicamera_hal_core.so'||hex(hal.base.add(0x1322e0),16)!=='3f2303d5ff0302d1fd7b02a9fc6f03a9'||hex(hal.base.add(0x3ebab0),16)!=='3f2303d5ff0301d1fd7b01a9f51300f9')throw Error('HAL identity mismatch');
 const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
 const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const keys=['xiaomi.app.module','com.xiaomi.sessionparams.legendMode'].map(x=>Memory.allocUtf8String(x));
 const streams=new Map(),hooks=[];let enabled=false,errors=0,applied=0;
 function value(m,k){const x=find(m,k);return Number(x[4].toString())!==1?null:x[2]===0?x[5].readU8():x[2]===1?x[5].readS32():null;}
 hooks.push(Interceptor.attach(hal.base.add(0x1322e0),{onEnter(args){try{
 const m=args[4].readPointer();if(m.isNull())return;
 const scope={moduleId:value(m,keys[0]),legend:value(m,keys[1])};
 const start=args[2].readPointer(),end=args[2].add(8).readPointer(),size=end.sub(start).toInt32();
 if(size<0||size>16*64||size%16)throw Error('Stream vector bounds');
 for(let i=0;i<size;i+=16){const p=start.add(i).readPointer();streams.delete(p.toString());if(p.add(0xe0).readU32()===33){streams.set(p.toString(),scope);send({event:'jpeg-stream',...scope,w:p.add(0xd8).readU32(),h:p.add(0xdc).readU32(),capacity:p.add(0xf0).readU32()});}}
 }catch(e){errors++;send({event:'jpeg-error',error:String(e)});}}}));
 hooks.push(Interceptor.attach(hal.getExportByName('_ZN5mihal12StreamWraperC1EPNS_12CameraDeviceE'),{onEnter(args){streams.delete(args[0].toString());}}));
 hooks.push(Interceptor.attach(hal.base.add(0x3ebab0),{
 onEnter(args){this.p=args[0];},onLeave(result){try{const p=this.p,s=streams.get(p.toString());if(!s)return;
 const w=p.add(0xd8).readU32(),h=p.add(0xdc).readU32(),old=result.toUInt32(),next=capacity(old,w,h,s.moduleId,s.legend);
 if(next!==old){if(enabled){result.replace(ptr(next));applied++;}send({event:'jpeg-stream-capacity',...s,w,h,old,next,applied:enabled});}
 }catch(e){errors++;send({event:'jpeg-error',error:String(e)});}}
 }));
 send({event:'jpeg-stream-ready',enabled});
 rpc.exports={selectmode(n){enabled=n===1;return {enabled};},stop(){for(const h of hooks)h.detach();return {applied,errors};}};
}
