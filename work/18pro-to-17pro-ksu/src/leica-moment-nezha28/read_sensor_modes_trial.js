'use strict';
// Synchronous read-only enumeration through the target HAL's own getter.
// This deployed adapter has no mapped PT_NOTE Build ID. Check its full file SHA
// before attaching, and guard both exact entries here before any native call.
const sensorModeModules=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/hw/com.qti.chi.override.so');
if(sensorModeModules.length!==1)throw Error('Target CHI module identity');
const sensorModeModule=sensorModeModules[0];
rpc.exports={load(){
 const instance=new NativeFunction(privateFactoryGuard(sensorModeModule,{va:0x4cf680,head:'3f2303d5fd7bbea9f30b00f9fd030091'}),'pointer',[])();
 if(instance.isNull())throw Error('Target ExtensionModule absent');
 const getter=new NativeFunction(privateFactoryGuard(sensorModeModule,{va:0x538910,head:'5f2403d5087044b91f01016b09060054'}),'int',['pointer','uint','pointer','pointer']);
 const physicalCount=instance.add(0x470).readU32();
 if(physicalCount<1||physicalCount>16)throw Error('Physical camera count bound');
 const cameras=[];
 for(let camera=0;camera<physicalCount;camera++){
  const count=Memory.alloc(4),address=Memory.alloc(8);count.writeU32(0);address.writePointer(ptr(0));
  const status=getter(instance,camera,count,address),n=count.readU32(),base=address.readPointer().and(ptr('0x00ffffffffffffff')),modes=[];
  if(status!==0){cameras.push({camera,status});continue;}
  if(n<1||n>128||base.isNull())throw Error('Sensor mode table bound');
  const range=Process.findRangeByAddress(base);
  if(!range||!range.protection.includes('r')||base.add(n*0x800).compare(range.base.add(range.size))>0)throw Error('Sensor mode table range');
  for(let i=0;i<n;i++){
   const p=base.add(i*0x800);
   modes.push({row:i,size:p.readU32(),index:p.add(4).readU32(),width:p.add(0x14).readU32(),height:p.add(0x18).readU32(),fps:p.add(0x38).readU32(),remosaicType:p.add(0x4c).readU32(),raw:privateFactoryHex(p,0x800)});
  }
  cameras.push({camera,status,count:n,modes});
 }
 send({event:'target-physical-sensor-modes',provider:Process.id,cameras,readOnly:true});
 return {cameras:cameras.map(({camera,status,count})=>({camera,status,count})),readOnly:true};
},stop(){return {readOnly:true,hooksInstalled:0,metadataWritten:false};}};
