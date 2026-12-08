'use strict';
// Bounded read-only public ABI capture before attempting source Set/Process.
const packetSeen=new Map(),packetHooks=[],packetResults=[];
function packetList(list,stride,getInput=false){
 const count=list.add(8).readU32();if(count>128)throw Error('AEC packet count '+count);
 const base=list.readPointer(),rows=[];if(count&&base.isNull())throw Error('Null AEC rows');
 for(let i=0;i<count;i++){
  const p=base.add(i*stride),data=p.add(getInput?8:0).readPointer(),size=p.add(getInput?16:8).readU32(),type=p.add(getInput?0:(stride===16?12:16)).readU32();
  if(type===0xffffffff)continue;
  const row={type,size,pointer:data.toString()};
  if(!data.isNull()&&size&&size<=1048576){row.head=privateFactoryHex(data,Math.min(size,32));
   if(size===16){const child=data.readPointer(),n=data.add(8).readU32(),range=Process.findRangeByAddress(child);
    if(n>0&&n<=64&&range&&range.protection.includes('r'))row.possibleNested={pointer:child.toString(),count:n,head:privateFactoryHex(child,Math.min(n*24,96))};
   }
  }
  if(stride===16&&type===2&&size===24&&!data.isNull()){
   const count=data.add(16).readU32(),selector=data.add(8).readPointer();
   if(count>0&&count<=32&&!selector.isNull())row.tuningSelector={count,head:privateFactoryHex(selector,count*8)};
  }
  if(stride===16&&type===71&&size===224&&!data.isNull()){
   row.oem=[];
   for(let j=0;j<28;j++){
    const child=data.add(j*8).readPointer(),entry={index:j,pointer:child.toString()};
    if(!child.isNull()){
     const address=child.and(ptr('0x00ffffffffffffff')),range=Process.findRangeByAddress(address);
     if(range&&range.protection.includes('r')){
      const available=Number(range.base.add(range.size).sub(address));
      entry.head=privateFactoryHex(address,Math.min(96,available));
     }
    }
    row.oem.push(entry);
   }
  }
  if(stride===24&&!getInput)row.written=p.add(12).readU32();rows.push(row);
 }
 return {count,rows};
}
rpc.exports={load(){
 const target=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','79f5549a5f321654097c187903547003');
 for(const spec of packetSpecs){
  packetHooks.push(Interceptor.attach(privateFactoryGuard(target,spec),{onEnter(args){
   this.actual=null;
   try{
    const key=args[0].toString()+':'+spec.kind,seen=packetSeen.get(key)||0;if(seen>=12)return;
    const row={kind:spec.kind,self:args[0].toString(),ordinal:seen};
    if(spec.kind==='get'){row.query=args[1].readU32();row.inputs=packetList(args[1].add(8),24,true);row.outputs=packetList(args[1].add(24),24);this.out=args[1].add(24);}
    else{row.inputs=packetList(args[1],16);if(spec.kind==='process'){row.outputs=packetList(args[2],24);this.out=args[2];}}
    packetSeen.set(key,seen+1);this.actual=row;
   }catch(error){send({event:'aec-packet-error',error:String(error),kind:spec.kind});}
  },onLeave(ret){
   if(!this.actual)return;try{this.actual.status=ret.toInt32();if(this.out)this.actual.after=packetList(this.out,24);packetResults.push(this.actual);send({event:'aec-public-packet',...this.actual});}catch(error){send({event:'aec-packet-error',error:String(error)});}
  }}));
 }
 send({event:'aec-packets-ready'});return true;
},stop(){for(const h of packetHooks)h.detach();Interceptor.flush();return {records:packetResults.length,readOnly:true};}};
