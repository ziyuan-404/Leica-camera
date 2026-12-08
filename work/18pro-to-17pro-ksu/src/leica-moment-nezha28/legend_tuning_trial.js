'use strict';
// Bounded compatibility trial of Nezha.28's updateLegendCustomFeature.
// Original source: libmicamera_adapter.so 0xb91a0..0xb9494.
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
const adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const moduleKey=Memory.allocUtf8String('xiaomi.app.module');
const legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
const symbol='_ZN7adapter30QcomStreamingFeatureSettingDec26updateCustomFeaturePreProcERN4miFs20MiCustomFeatureParamERNS1_15TuningModeParamE';
let calls=0,changed=0;const seen=new Set();
function selector(moduleId,legend){return moduleId===256?(legend===2?8:7):null;}
if(selector(163,2)!==null||selector(256,2)!==8||selector(256,1)!==7||selector(256,null)!==7)throw new Error('Selector check failed');
const hook=Interceptor.attach(adapter.getExportByName(symbol),{
 onEnter(args){this.param=args[1];this.tuning=args[2];},
 onLeave(){try{
  calls++;
  const metadata=this.param.add(0x10).readPointer();if(metadata.isNull())return;
  const mode=find(metadata,moduleKey),legend=find(metadata,legendKey);
  const moduleId=mode[2]===1&&mode[4].toString()==='1'?mode[5].readS32():null;
  const value=legend[2]===0&&legend[4].toString()==='1'?legend[5].readU8():null;
  const profile=selector(moduleId,value);if(profile===null)return;
  const before=Array.from(new Uint8Array(this.tuning.readByteArray(8)));
  this.tuning.writeU8(this.tuning.readU8()|4);
  this.tuning.add(2).writeU8(profile);
  changed++;
  if(!seen.has(profile)){seen.add(profile);send({event:'original-legend-tuning',moduleId,legend:value,profile,before,after:Array.from(new Uint8Array(this.tuning.readByteArray(8)))});}
 }catch(e){send({event:'tuning-error',error:String(e)});}}
});
send({event:'ready',pid:Process.id});
rpc.exports={stop(){hook.detach();return {calls,changed};}};
