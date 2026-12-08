'use strict';
// Port of Nezha.28 capture updateLegendCustomFeature at 0xa7ee0..0xa8214.
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const moduleKey=Memory.allocUtf8String('xiaomi.app.module'),legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
function bytesFor(before,legend,raw,component){
 const out=before.slice();out[0]=0xf4;out[2]=legend===2?8:7;
 if(legend===1&&!raw){if(component.includes('FormatConvertorInstancePreRawEmbeder'))out[4]=0xbc;if(component.includes('FormatConvertorInstance'))out[3]=0x24;}
 return out;
}
const sample=[0x78,1,0,3,4,5,6,7];
if(JSON.stringify(bytesFor(sample,2,false,''))!==JSON.stringify([0xf4,1,8,3,4,5,6,7])||bytesFor(sample,1,true,'FormatConvertorInstance')[3]!==3||bytesFor(sample,1,false,'FormatConvertorInstance')[3]!==0x24||bytesFor(sample,1,false,'FormatConvertorInstancePreRawEmbeder')[4]!==0xbc||sample[0]!==0x78)throw new Error('Capture selector check');
const hooks=[];let calls=0,changed=0,errors=0;
for(const [stage,offset] of [['PreProc',0x98a84],['PostProc',0x98414]]){
 const symbol='_ZN7adapter28QcomCaptureFeatureSettingDec'+(stage==='PreProc'?'26':'27')+'updateCustomFeature'+stage+'ERN4miFs20MiCustomFeatureParamEbRNS1_15TuningModeParamE';
 const address=adapter.getExportByName(symbol);if(!address.equals(adapter.base.add(offset))||address.readU32()!==0xd503233f)throw new Error('Capture ABI guard');
 hooks.push(Interceptor.attach(address,{
  onEnter(args){this.param=args[1];this.raw=args[2].toInt32()!==0;this.tuning=args[3];},
  onLeave(){try{
   calls++;const metadata=this.param.add(0x10).readPointer();if(metadata.isNull())return;
   const mode=find(metadata,moduleKey),legend=find(metadata,legendKey);
   const moduleId=mode[2]===1&&mode[4].toString()==='1'?mode[5].readS32():null;
   const value=legend[2]===0&&legend[4].toString()==='1'?legend[5].readU8():null;
   if(moduleId!==256||(value!==1&&value!==2))return;
   let component='';
   if(value===1&&!this.raw){const s=this.param.add(0x80),long=(s.readU8()&1)!==0,len=long?Number(s.add(8).readU64()):s.readU8()>>>1;if(len>512)throw new Error('Component string bound');component=(long?s.add(16).readPointer():s.add(1)).readUtf8String(len);}
   const before=Array.from(new Uint8Array(this.tuning.readByteArray(8))),after=bytesFor(before,value,this.raw,component);
   this.tuning.writeByteArray(after);changed++;
   if(changed<=32)send({event:'original-legend-capture-tuning',stage,moduleId,legend:value,raw:this.raw,component,before,after});
  }catch(e){errors++;send({event:'capture-tuning-error',error:String(e)});}}
 }));
}
send({event:'capture-tuning-ready'});
rpc.exports={stop(){for(const hook of hooks)hook.detach();return {calls,changed,errors};}};
