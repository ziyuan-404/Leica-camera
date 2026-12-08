'use strict';
// Bounded read-only capture of real zoom/AISeg packets, after initialization.
const nestedHooks=[],nestedCounts=new Map();let nestedEntry=null;
function nestedRead(p,n){
 const a=p.and(ptr('0x00ffffffffffffff')),r=Process.findRangeByAddress(a);
 if(a.isNull()||!r||!r.protection.includes('r')||a.add(n).compare(r.base.add(r.size))>0)throw Error('Nested packet range');
 return a;
}
rpc.exports={prepare(){
 const target=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','79f5549a5f321654097c187903547003');
 nestedEntry=privateFactoryGuard(target,{va:nestedSpec.target,head:nestedSpec.targetHead});
},load(){
 if(!nestedEntry)throw Error('Nested observer must validate before other hooks');
 nestedHooks.push(Interceptor.attach(nestedEntry,{onEnter(args){try{
  const list=nestedRead(args[1],16),count=list.add(8).readU32();if(count>128)throw Error('Nested list count');
  const rows=nestedRead(list.readPointer(),count*16);let request=null,camera=null,oem=null;
  for(let i=0;i<count;i++){const row=rows.add(16*i),type=row.add(12).readU32(),size=row.add(8).readU32(),data=row.readPointer();
   if(type===41&&size===8)request=nestedRead(data,8).readU64().toString();
   if(type===20&&size===16)camera=nestedRead(data,16).add(4).readU32();
   if(type===71&&size===224)oem=nestedRead(data,224);
  }
  if(!oem||request===null||camera===null)return;
  const seen=nestedCounts.get(camera)||0;nestedCounts.set(camera,seen+1);if(![0,50,200].includes(seen))return;
  const zoom=oem.add(23*8).readPointer(),seg=oem.add(24*8).readPointer(),record={event:'aec-nested-packet',camera,request,ordinal:seen};
  if(!zoom.isNull())record.zoom=privateFactoryHex(nestedRead(zoom,0x38),0x38);
  if(!seg.isNull())record.segmentation=privateFactoryHex(nestedRead(seg,0x5de4),0x5de4);
  send(record);
 }catch(error){send({event:'aec-nested-error',error:String(error)});}}}));
 send({event:'aec-nested-ready',readOnly:true});return true;
},stop(){for(const h of nestedHooks)h.detach();Interceptor.flush();return {counts:Object.fromEntries(nestedCounts),readOnly:true};}};
