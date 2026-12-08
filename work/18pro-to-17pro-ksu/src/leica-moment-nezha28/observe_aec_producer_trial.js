'use strict';
// Read real producer fields; never change metadata, algorithm inputs, or output.
const producerHooks=[],producerCounts=new Map();
function producerRead(p,n){
 const a=p.and(ptr('0x00ffffffffffffff')),r=Process.findRangeByAddress(a);
 if(!r||!r.protection.includes('r')||a.add(n).compare(r.base.add(r.size))>0)throw Error('Producer range');
 return a;
}
rpc.exports={load(){
 const core=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','e5af556a7bfd9e1adea21efef7ac64df');
 for(const spec of producerSpecs){
  producerHooks.push(Interceptor.attach(privateFactoryGuard(core,spec),{onEnter(args){this.self=args[0];},onLeave(ret){
   try{
    if(ret.toInt32()!==0)return;
    const p=producerRead(this.self,0x8488),key=spec.kind+':'+p,seen=producerCounts.get(key)||0;
    producerCounts.set(key,seen+1);if(seen>=4&&(seen%100!==0||seen>700))return;
    send({event:'aec-producer',kind:spec.kind,ordinal:seen,self:p.toString(),request:p.add(0x8e8).readU64().toString(),
      cameraHeader:privateFactoryHex(p.add(0x90c),16),antibanding:p.add(0x8484).readU8(),
      halBlock:privateFactoryHex(p.add(0x8428),112)});
   }catch(error){send({event:'aec-producer-error',error:String(error)});}
  }}));
 }
 const settings=privateFactoryModule('/odm/lib64/libcamxsettingsmanager.so','877e7103041363f142a3555a6ce5f5f6');
 const instance=new NativeFunction(privateFactoryGuard(settings,settingsSpecs.instance),'pointer',[])();
 const getter=producerRead(instance,8).readPointer().add(16).readPointer();
 if(!getter.equals(privateFactoryGuard(settings,settingsSpecs.getter)))throw Error('Settings getter identity');
 const data=new NativeFunction(getter,'pointer',['pointer'])(instance);
 send({event:'aec-settings',staticSettings:data.toString(),sourceSegmentationFlagOffset:0x9ec,value:producerRead(data,0x9f0).add(0x9ec).readU32()});
 send({event:'aec-producer-ready',readOnly:true});return true;
},stop(){for(const h of producerHooks)h.detach();Interceptor.flush();return {calls:Object.fromEntries(producerCounts),readOnly:true};}};
