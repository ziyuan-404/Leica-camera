'use strict';
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
const adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const moduleKey=Memory.allocUtf8String('xiaomi.app.module');
const legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
const hooks=[];let configured=0;
const configure=adapter.enumerateExports().filter(e=>e.name.includes('AdapterDeviceSession16configureStreamsE'));
if(configure.length!==1)throw new Error('Configure export not unique');
hooks.push(Interceptor.attach(configure[0].address,{
 onEnter(args){
  try{
   const metadata=args[1].add(0x20).readPointer();if(metadata.isNull())return;
   const mode=find(metadata,moduleKey), legend=find(metadata,legendKey);
   const moduleId=mode[2]===1&&mode[4].toString()==='1'?mode[5].readS32():null;
   const value=legend[2]===0&&legend[4].toString()==='1'?legend[5].readU8():null;
   configured++;send({event:'original-session-params',metadata:metadata.toString(),moduleId,legend:value,modeType:mode[2],legendCount:legend[4].toString()});
  }catch(e){send({event:'session-read-error',error:String(e)});}
 }
}));
send({event:'ready',pid:Process.id});
rpc.exports={stop(){for(const h of hooks)h.detach();return {configured};}};
