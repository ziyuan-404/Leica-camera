'use strict';
// Pair the independent source preview ASD with its own original snapshot decision.
// Serialize only its returned output; do not rewrite preview metadata globally.
function routeSourceSnapshot(module,legend,caller){return module===256&&(legend===1||legend===2)&&caller;}
if(typeof Process==='undefined'){
 const assert=require('assert');assert(routeSourceSnapshot(256,1,true));assert(routeSourceSnapshot(256,2,true));
 for(const v of [[163,1,true],[167,2,true],[256,0,true],[256,1,false],[256,null,true]])assert(!routeSourceSnapshot(...v));
 console.log('Snapshot route scope cases passed');
}else{
 const target=privateFactoryModule('/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so',snapshotRouteSpec.targetId);
 const source=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so',snapshotRouteSpec.sourceId);
 const adapter=privateFactoryModule('/odm/lib64/libmicamera_adapter.so','f4102df939c721f23ee9691c3afe5222');
 const to=target.getExportByName('ASD_GetSnapShotDecide'),from=source.getExportByName('ASD_GetSnapShotDecide');
 if(!to.equals(target.base.add(0x7e138))||!from.equals(source.base.add(0x82808)))throw Error('ASD snapshot export identity');
 privateFactoryGuard(target,{va:0x7e138,head:snapshotRouteSpec.targetHead});
 privateFactoryGuard(source,{va:0x82808,head:snapshotRouteSpec.sourceHead});
 const signature=['int','pointer','pointer','uint','pointer'];
 const original=new NativeFunction(to,'int',signature),decision=new NativeFunction(from,'int',signature);
 const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
 const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const moduleKey=Memory.allocUtf8String('xiaomi.app.module'),legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
 function scalar(p,key,type){const x=find(p,key);return Number(x[4].toString())===1&&x[2]===type?(type===1?x[5].readS32():x[5].readU8()):null;}
 const counts={source:0,target:0,success:0,errors:0};
 const replacement=new NativeCallback(function(sensor,input,output,request,metadata){
  let eligible=false;
  try{const m=metadata.readPointer();eligible=!m.isNull()&&routeSourceSnapshot(scalar(m,moduleKey,1),scalar(m,legendKey,0),this.returnAddress.equals(adapter.base.add(0x7c1dc)));}
  catch(e){counts.errors++;send({event:'asd-snapshot-route-error',error:String(e)});}
  if(!eligible){counts.target++;return original(sensor,input,output,request,metadata);}
  const scratch=Memory.alloc(3468);scratch.writeByteArray(smartaeUnpack(new Uint8Array(output.readByteArray(3464))));
  const result=decision(sensor,input,scratch,request,metadata);counts.source++;
  if(result){output.writeByteArray(smartaePack(new Uint8Array(scratch.readByteArray(3468))));counts.success++;}
  send({event:'asd-source-snapshot-decision',sensor,request,result,outputHead:privateFactoryHex(scratch,64),counts:{...counts}});return result;
 },'int',signature);
 Interceptor.replace(to,replacement);
 send({event:'asd-snapshot-route-ready',module:256,legends:[1,2],previewMetadataUnchanged:true,originalDecision:true});
 rpc.exports={stop(){Interceptor.revert(to);Interceptor.flush();return counts;}};
}
