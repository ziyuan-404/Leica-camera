'use strict';
// RAW10 4096x3072 plus container overhead; only the observed target cap changes.
function legendJpegCapacity(old){return old===19042336?Math.ceil((old+4096*3072*10/8+65536)/4096)*4096:old;}
if(typeof Process==='undefined'){
 const assert=require('node:assert/strict');
 assert.equal(legendJpegCapacity(19042336),34840576);
 assert.ok(34840576>=19042336+15728640+65536);
 for(const old of [0,34840576,24000000])assert.equal(legendJpegCapacity(old),old);
 console.log('Legend JPEG capacity checks passed');
}else{

const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEj'),['uint','uint','int','uint','uint64','pointer'],['pointer','uint']);
const update=new NativeFunction(meta.getExportByName('_ZN10MiMetadata6updateEjPKim'),'int',['pointer','uint','pointer','ulong']);
const resolve=new NativeFunction(meta.getExportByName('_ZN10MiMetadata14getTagFromNameEPKcPj'),'int',['pointer','pointer']);
const name=new NativeFunction(Module.getGlobalExportByName('get_camera_metadata_tag_name'),'pointer',['uint']);
const output=Memory.alloc(4);output.writeU32(0xffffffff);
if(resolve(Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode'),output)!==0)throw new Error('Legend tag absent');
const legend=output.readU32();const keys=[];
for(let t=0xc0000;t<0xc0100;t++){const p=name(t);if(!p.isNull()&&['availableSessionKeys','availableRequestKeys'].includes(p.readCString()))keys.push(t);}
if(keys.length!==2)throw new Error('Cannot resolve platform key list');
const originals=new Map(),retained=[],hooks=[];
const entry=Process.enumerateModules().flatMap(m=>m.enumerateExports()).filter(e=>e.type==='function'&&e.name.includes('getCameraCharacteristicsERNSt3__110shared_ptrI10MiMetadataEE'));
if(entry.length<1)throw new Error('Characteristic export absent');
for(const symbol of entry)hooks.push(Interceptor.attach(symbol.address,{
 onEnter(args){this.out=args[1];},
 onLeave(result){if(result.toInt32()!==0)return;try{
  const object=this.out.readPointer();if(object.isNull())return;
  // Framework owns final JPEG gralloc; advertise RAW10 capacity before it allocates.
  const jpegTag=0x70008,jpeg=find(object,jpegTag);
  if(jpeg[2]===1&&Number(jpeg[4].toString())===1&&jpeg[5].readS32()===19042336){
   const size=Memory.alloc(4);size.writeS32(legendJpegCapacity(19042336));retained.push(size);
   const status=update(object,jpegTag,size,1);
   send({event:'legend-jpeg-static-capacity',old:19042336,next:34840576,status});
  }

  for(const key of keys){
   const item=find(object,key),count=Number(item[4]);if(item[2]!==1||count<1||count>4096)throw new Error('Bad characteristic list');
   const values=[];for(let i=0;i<count;i++)values.push(item[5].add(4*i).readU32());
   if(values.includes(legend))continue;
   const id=object.toString()+':'+key;
   if(!originals.has(id)){const before=Memory.alloc(4*count);before.writeByteArray(item[5].readByteArray(4*count));originals.set(id,{object,key,before,count});}
   const after=Memory.alloc(4*(count+1));for(let i=0;i<count;i++)after.add(4*i).writeU32(values[i]);after.add(4*count).writeU32(legend);retained.push(after);
   const status=update(object,key,after,count+1),check=find(object,key);
   send({event:'legend-characteristic-added',key,oldCount:count,newCount:check[4].toString(),status,legend});
  }
 }catch(e){send({event:'characteristic-error',error:String(e)});}}
}));
send({event:'ready',legend,keys,entries:entry.map(e=>e.name)});
// Saved characteristics are borrowed MiMetadata pointers, without shared_ptr ownership.
// This candidate is only for a runner that restarts the provider after stop.
// Detach hooks; provider restart restores session keys without reading stale objects.
rpc.exports={stop(){for(const h of hooks.splice(0))h.detach();return {restored:[],savedKeyLists:originals.size,characteristicsNativeAccessAtStop:false,restoration:'provider-restart',providerRestartRequired:true};}};

}
