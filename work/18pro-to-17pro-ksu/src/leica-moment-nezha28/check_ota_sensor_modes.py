#!/usr/bin/env python3
"""Pin source sensor observer ABI to original mangled symbols and machine stores."""
import hashlib
import io
from elftools.elf.elffile import ELFFile
import json
import struct
import subprocess
from pathlib import Path
from check_legend_preview_original import elf
ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'src/nezha28-native/odm/lib64'
PRIVATE='/data/vendor/camera/leica-moment-nezha28/raw-original-100/'
PROCESSOR=[('aispAlgoRun','_ZN17AispAlgoProcessor11aispAlgoRunEPvP16AllinOnePrivData',0x46404,2,1),('setStartParam','_ZN17AispAlgoProcessor13setStartParamEP14AispStatusInfoP16AllinOnePrivDataPv',0x2ca54,2,3),('setFrameParam','_ZN17AispAlgoProcessor13setFrameParamEP14AispStatusInfoP16AllinOnePrivDatajPv',0x38a1c,2,4),('getAIspSensorMode','_ZN17AispAlgoProcessor17getAIspSensorModeEiP16AllinOnePrivDataPv',0x4b298,2,3),('checkInputParamValid','_ZN17AispAlgoProcessor20checkInputParamValidEP16AllinOnePrivData',0x4771c,1,None)]
HELPER=[('GetTuningSensorMode','19GetTuningSensorMode','Pi',0x3a8f8,'int'),('GetCurSensorMode','16GetCurSensorMode','Pi',0x42b38,'int'),('GetXiaomiSensorModeType','23GetXiaomiSensorModeType','PN8miholder16MISENSORMODETYPEE',0x424f8,'int'),('GetSensorMetaDataSensorModeInfo','31GetSensorMetaDataSensorModeInfo','PN8miholder14SensorModeInfoE',0x3f15c,'info')]
def main():
 specs=[];evidence=[]
 for role,file,sha,bid in [('processor','libaispalgoprocessor.so','5b4f8167d5ecab5954ad39d869b236f08e9fe2f521163fc0f7cc2ae79a863010','4ce3594706ef1905483e91f605432e04'),('helper','libmetadataHelper.so',None,None),('sdk','libmialgo_aisp.so','4d4cd95448c63576095e9848d9643cf4366f7df8e08eb317653288cef0f54836','3a38120c601401c00bcc8ef4d8f82f257226422f')]:
  im=elf(SRC/file);symbols=dict(im[2]);digest=hashlib.sha256(im[0]).hexdigest()
  if sha:assert digest==sha and im[1]==bid
  obj=ELFFile(io.BytesIO(im[0]))
  def file_offset(va):
   seg=next(s for s in obj.iter_segments() if s['p_type']=='PT_LOAD' and s['p_vaddr']<=va and va+32<=s['p_vaddr']+s['p_filesz'])
   at=seg['p_offset']+va-seg['p_vaddr']
   assert im[0][at:at+32]==im[4](va,32)
   return at
  entries=[]
  if role=='processor':
   for kind,symbol,va,priv,raw in PROCESSOR:
    assert symbols[symbol]==va
    row=dict(kind=kind,symbol=symbol,va=va,privArg=priv,fileOffset=file_offset(va),head=im[4](va,32).hex())
    if raw is not None:row['rawArg']=raw
    entries.append(row)
   assert im[4](0x483dc,4)==bytes.fromhex('40030012'), 'checkInputParamValid returns w26 & 1 bool'
   for va,raw,label in [(0x47760,'08628b52','check priv string base 23312'),(0x478d4,'762f44b9','check frame count at base+1068 = priv+24380'),(0x5c43c,'88b08952','sensor predicate expected list base 19844'),(0x5c448,'970e8052','sensor predicate actual field +116'),(0x5c460,'28b36df9','sensor predicate actual array pointer priv+23392'),(0x5c468,'b48643b8','expected list stride56'),(0x5c46c,'166977b8','actual array indexed sensor mode'),(0x5c5c4,'08788b52','actual frame stride23488'),(0x2d734,'00ad07b9','start caller stores enum at priv+1964'),(0x3d654,'a07600b9','frame caller stores enum at frame+116'),(0x464d8,'f303002a','AIspRun caller consumes raw w0 return')]:
    assert im[4](va,4).hex()==raw,(hex(va),im[4](va,4).hex())
    evidence.append(dict(va=hex(va),bytes=raw,meaning=label))
   evidence.append(dict(va='0x483dc',word='0x12000340',meaning='checkInputParamValid returns boolean w26 & 1; raw 1 is last-check bool; accumulated earlier errors may still exist'))
  elif role=='sdk':
   va=symbols['AIspRun'];assert va==0xa1a04
   entries.append(dict(kind='AIspRun',symbol='AIspRun',va=va,fileOffset=file_offset(va),head=im[4](va,32).hex()))
  else:
   for kind,name,suffix,va,out in HELPER:
    symbol='_ZN10metahelper18QcomMetadataHelper'+name+'ENSt3__110shared_ptrI10MiMetadataEE'+suffix
    assert symbols[symbol]==va
    entries.append(dict(kind=kind,symbol=symbol,va=va,output=out,fileOffset=file_offset(va),head=im[4](va,32).hex()))
   smart='_ZN10metahelper18metadataHelperBase14GetSmartAeInfoENSt3__110shared_ptrI10MiMetadataEEPN10MI_SMARTAE17SmartAEProcOutputE'
   assert symbols[smart]==0x19f38
   entries.append(dict(kind='GetSmartAeInfo',symbol=smart,va=0x19f38,output='none',fileOffset=file_offset(0x19f38),head=im[4](0x19f38,32).hex()))
   entries.append(dict(kind='SmartAeFindReturn',va=0x18648,fileOffset=file_offset(0x18648),head=im[4](0x18648,32).hex(),instructionOnly=True))
   assert im[4](0x18638,24).hex()=='e803009102000014e103042a39b60094ea2341a9e90315aa'
   evidence.append(dict(va='0x18638..0x18648',meaning='find(uint) hidden aggregate return destination is SP; after BL at18644, SP+16 count and SP+24 data are consumed by original instruction18648. Observer reads only returned32-byte metadata descriptor in GetSmartAeInfo thread scope.'))
   # x2 is preserved as x20/x19; original success branch writes each observed out.
   for va,word,label in [(0x3a928,0xaa0203f4,'Tuning out x2 to x20'),(0x3abb4,0xb9000288,'Tuning int out store'),(0x42b68,0xaa0203f4,'Current out x2 to x20'),(0x42df4,0xb9000288,'Current int out store'),(0x4252c,0xaa0203f3,'Xiaomi enum out x2 to x19'),(0x429e4,0xb9000268,'Xiaomi enum 32bit store'),(0x3f178,0xaa0203f4,'SensorModeInfo out x2 to x20'),(0x3f328,0xfd002281,'SensorModeInfo doubleword +64 store'),(0x3f32c,0x3d800e80,'SensorModeInfo 16byte +48 store')]:
    assert im[4](va,4)==struct.pack('<I',word),(hex(va),im[4](va,4).hex())
    evidence.append(dict(va=hex(va),word=hex(word),meaning=label))
  specs.append(dict(role=role,path=(PRIVATE+file if role!='helper' else '/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/'+file),bytes=len(im[0]),sha256=digest,buildId=im[1],entries=entries))
 template=Path(__file__).with_name('observe_ota_sensor_modes.js')
 text=template.read_text();assert text.count('/*SPEC*/null')==1
 output=ROOT.parents[1]/'work/stability210-20261015/probe.js'
 output.parent.mkdir(exist_ok=True)
 output.write_text(text.replace('/*SPEC*/null',json.dumps(specs,separators=(',',':'))))
 subprocess.run(['node','--check',str(output)],check=True)
 subprocess.run(['node','-e',"""const fs=require('fs'),vm=require('vm'),assert=require('assert');let detached=0;const context={NativeFunction:function(){return()=>{}},Module:{getGlobalExportByName:()=>0},Memory:{allocUtf8String:s=>s},Process:{attachModuleObserver:o=>{o.onAdded({path:'/odm/lib64/libmetadataHelper.so'});return{detach(){detached++}}}},rpc:{exports:{}},send(){},Interceptor:{flush(){}},setTimeout};vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),context);assert.equal(context.rpc.exports.status().installed,0);context.rpc.exports.stop().then(r=>{assert(r.fullyDetached&&r.readOnly);assert.equal(detached,1);assert(vm.runInNewContext("sensorSpanWithin('0xb400000000001ffc',4,'0x1000',4096)",context));for(const test of ["sensorSpanWithin('0xb400000000001ffc',5,'0x1000',4096)","sensorSpanWithin('0xb400000000000fff',4,'0x1000',4096)","sensorSpanWithin('0xb400000000000000',4,'0x0',4096)","sensorSpanWithin('0xb400000000001000',-1,'0x1000',4096)"])assert(!vm.runInNewContext(test,context));console.log('observer non-source rejection, empty-stop, tagged pointer bounds and negative checks passed')});""",str(output)],check=True)
 report=dict(readOnly=True,sourceFiles=specs,abiEvidence=evidence,abi='AArch64 C++ nonstatic this=x0; nontrivial shared_ptr by value is indirect x1; out pointer x2. Processor args follow exact mangled declarations; raw Pv addresses are not dereferenced.',entryAttestation='Full frozen-file SHA256 and explicit ELF PT_LOAD VA-to-file-offset 32-byte guards; mapped BuildID/exportVA; record live entry bytes and permit an already installed hook chain without claiming live code equals file.',limitations=['SensorModeInfo only bytes +48..+71 are read; no invented field labels.','No diagnostic calls into camera functions.','Return is raw signed w0; only checkInputParamValid has statically proven rawCheckReturnBool; this is not accumulated validation success, helper success is status zero.'])
 output.with_suffix('.abi.json').write_text(json.dumps(report,indent=2)+'\n')
 print(output)
if __name__=='__main__':main()
