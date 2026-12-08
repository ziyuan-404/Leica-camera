'use strict';
// Read-only: compare the actual snapshot callback owner with the preview ASD owner.
const adapter=privateFactoryModule('/odm/lib64/libmicamera_adapter.so','f4102df939c721f23ee9691c3afe5222');
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const keys=['xiaomi.app.module','com.xiaomi.sessionparams.legendMode','xiaomi.ai.asd.SmartAE'].map(name=>({name,p:Memory.allocUtf8String(name)}));
function metadata(p){if(p.isNull())return null;return keys.map(k=>{const v=find(p,k.p),n=Number(v[4].toString());return {name:k.name,type:v[2],count:n,head:n&&n<=4096?privateFactoryHex(v[5],Math.min(n*(v[2]===1?4:1),32)):null};});}
let calls=0,errors=0;const h=Interceptor.attach(adapter.base.add(0x7bf88),{
 onEnter(args){try{if(++calls>12)return;this.out=args[3];const cb=args[0].add(0x58).readPointer(),owner=Process.findModuleByAddress(cb);this.record={call:calls,sensor:args[1].toInt32(),request:args[4].toUInt32(),callback:cb.toString(),owner:owner?owner.path:null,offset:owner?cb.sub(owner.base).toString():null,input:privateFactoryHex(args[2],0xe0),metadata:metadata(args[5].readPointer())};send({event:'smartae-snapshot-enter',...this.record});}catch(e){errors++;send({event:'smartae-snapshot-error',error:String(e)});}},
 onLeave(ret){if(!this.record)return;send({event:'smartae-snapshot-return',call:this.record.call,status:ret.toInt32(),outputHead:privateFactoryHex(this.out,64)});}
});send({event:'smartae-snapshot-observer-ready',readOnly:true});rpc.exports={stop(){h.detach();return {calls,errors,readOnly:true};}};
