'use strict';
let stop=null,attempted=false;
function arm(){
// Read-only ABI probe of the target .41 native snapshot routing.
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),policy=Process.getModuleByName('libmicamera_hal_policy.so'),engine=Process.getModuleByName('libmialgoengine.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const keys={module:Memory.allocUtf8String('xiaomi.app.module'),legend:Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode'),signature:Memory.allocUtf8String('com.xiaomi.mivi2.postSessionSig')};
function text(p,count){const bytes=new Uint8Array(p.readByteArray(count)),nul=bytes.indexOf(0),length=nul<0?count:nul;return length===0?'':p.readUtf8String(length);}
const check=Memory.alloc(3);check.writeByteArray([65,0,255]);
if(text(check,3)!=='A'||text(check,0)!=='')throw new Error('Terminator self-check');
function metadata(p){
 if(p.isNull())return null;const out={};
 for(const [name,key] of Object.entries(keys)){
  const x=find(p,key),count=Number(x[4].toString());
  out[name]=count===0?null:name==='signature'?(count<=1024?text(x[5],count):'oversize'):count===1?(x[2]===1?x[5].readS32():x[2]===0?x[5].readU8():'wrong-type'):'wrong-count';
 }
 return out;
}
function string(p){if(p.isNull())return null;const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;if(n>1024)throw new Error('String bound');return n===0?'':text(long?p.add(16).readPointer():p.add(1),n);}
const darkroom=policy.getExportByName('_ZN6policy23DeviceSessionPolicyImpl27buildDarkroomConfigOverrideEibNSt3__110shared_ptrI10MiMetadataEE');
const select=engine.getExportByName('_ZN7mialgo217MiaOfflineSession14selectPipelineEPNS_15MiaCreateParamsERNSt3__112basic_stringIcNS3_11char_traitsIcEENS3_9allocatorIcEEEE');
if(!darkroom.equals(policy.base.add(0x1d6f70))||!select.equals(engine.base.add(0x9f960)))throw new Error('Routing ABI guard');
let darkrooms=0,selections=0,errors=0;
const hooks=[Interceptor.attach(darkroom,{
 onEnter(args){try{this.output=this.context.x8;this.operation=args[0].add(0xfc).readU32();this.session=metadata(args[0].add(0x30).readPointer());}catch(e){errors++;send({event:'snapshot-read-error',stage:'darkroom-enter',error:String(e)});}},
 onLeave(){try{const config=this.output.readPointer(),m=config.isNull()?null:metadata(config.add(0x28).readPointer());darkrooms++;send({event:'darkroom-config',operation:this.operation,session:this.session,config:config.toString(),metadata:m});}catch(e){errors++;send({event:'snapshot-read-error',stage:'darkroom-leave',error:String(e)});}}
}),Interceptor.attach(select,{
 onEnter(args){try{this.output=this.context.x8;this.operation=args[1].add(4).readU32();this.metadata=metadata(args[1].add(0x40).readPointer());this.argument=string(args[2]);}catch(e){errors++;send({event:'snapshot-read-error',stage:'select-enter',error:String(e)});}},
 onLeave(){try{selections++;send({event:'snapshot-graph',operation:this.operation,metadata:this.metadata,argument:this.argument,graph:string(this.output)});}catch(e){errors++;send({event:'snapshot-read-error',stage:'select-leave',error:String(e)});}}
})];
send({event:'snapshot-observer-ready'});
stop=()=>{for(const h of hooks)h.detach();return {readOnly:true,darkrooms,selections,errors};};

}
const watcher=Process.attachModuleObserver({onAdded(){if(attempted||!['libcom.xiaomi.metadatautils.so','libmicamera_hal_policy.so','libmialgoengine.so'].every(n=>Process.findModuleByName(n)))return;attempted=true;try{arm();}catch(e){send({event:'snapshot-install-error',error:String(e)});}}});
rpc.exports={stop(){watcher.detach();return stop?stop():{readOnly:true,ready:false,attempted};}};
