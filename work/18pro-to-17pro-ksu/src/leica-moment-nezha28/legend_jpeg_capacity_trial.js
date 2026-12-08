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
 const engine=Process.getModuleByName('libmialgoengine.so');
 const hex=(p,n)=>Array.from(new Uint8Array(p.readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');
 if(engine.path!=='/odm/lib64/libmialgoengine.so'||hex(engine.base.add(0x9c840),16)!=='3f2303d5ff8303d1fd7b0ba9f6570ca9')throw Error('Engine identity mismatch');
 const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
 const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const keys=['xiaomi.app.module','com.xiaomi.sessionparams.legendMode'].map(x=>Memory.allocUtf8String(x));
 const hooks=[];let enabled=false,errors=0,applied=0;
 function value(m,k){const x=find(m,k);return Number(x[4].toString())!==1?null:x[2]===0?x[5].readU8():x[2]===1?x[5].readS32():null;}
 hooks.push(Interceptor.attach(engine.base.add(0x9c840),{
 onEnter(args){this.session=null;try{const m=args[1].add(0x40).readPointer();this.scope={moduleId:value(m,keys[0]),legend:value(m,keys[1])};this.session=args[0];}catch(e){errors++;send({event:'jpeg-error',error:String(e)});}},
 onLeave(){if(!this.session)return;try{const p=this.session,old=p.add(0x3dc).readU32(),w=p.add(0x3e4).readU32(),h=p.add(0x3e8).readU32();
 const next=capacity(old,w,h,this.scope.moduleId,this.scope.legend);
 if(enabled&&next!==old){p.add(0x3dc).writeU32(next);applied++;}
 send({event:'jpeg-session-capacity',...this.scope,w,h,old,next,applied:enabled&&next!==old});
 }catch(e){errors++;send({event:'jpeg-error',error:String(e)});}}
 }));
 send({event:'jpeg-capacity-ready',enabled});
 rpc.exports={selectmode(n){enabled=n===1;return {enabled};},stop(){for(const h of hooks)h.detach();return {applied,errors,restoration:'provider-restart'};}};
}
