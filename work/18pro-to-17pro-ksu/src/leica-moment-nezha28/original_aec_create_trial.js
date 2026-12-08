'use strict';
// Original Create/Destroy with actual HAL lifetime arguments only. No Set/Process and no exposure output writes.
const aecSeen=new Set(),aecResults=[],aecHooks=[];let aecBusy=0,aecStopped=false;
const aecRow=aecSpec.rows.find(r=>r.file==='com.xiaomi.stats.aec.so');
const aecSource=privateFactoryModule(aecRow.path,aecRow.buildId);
const aecTarget=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','79f5549a5f321654097c187903547003');
const aecCreate=new NativeFunction(privateFactoryGuard(aecSource,{va:0x16610,head:aecSpec.createHead}),'int',['pointer','pointer']);
const aecDestroy=new NativeFunction(privateFactoryGuard(aecSource,{va:0x13260,head:aecSpec.destroyHead}),'void',['pointer','pointer']);
function aecAlloc(n){const p=Memory.alloc(n);p.writeByteArray(new Uint8Array(n));return p;}
function aecInstances(){const rows=[];for(let camera=0;camera<8;camera++){const p=aecSource.base.add(0x37e58+0xa8+8*camera).readPointer();if(!p.isNull())rows.push({camera,pointer:p.toString()});}return rows;}
rpc.exports={load(){
 if(aecInstances().length)throw Error('Original AEC instances already exist');
 aecHooks.push(Interceptor.attach(privateFactoryGuard(aecTarget,{va:0x14ee0,head:aecSpec.targetCreateHead}),{
  onEnter(args){
   this.actual=null;if(aecStopped)return;
   const count=args[0].add(8).readU32();if(count>8||count<4)return;
   const base=args[0].readPointer(),rows=[];let info=null,sensor=null;
   for(let i=0;i<count;i++){const row=base.add(16*i),p=row.readPointer(),size=row.add(8).readU32(),type=row.add(12).readU32();rows.push({type,size});
    if(type===3&&size===16&&!p.isNull())info=p;
    if(type===5&&size===128&&!p.isNull()){const n=new Uint8Array(p.readByteArray(128)).indexOf(0);if(n>0)sensor=p.readUtf8String(n);};
   }
   if(!info||!sensor)return;const camera=info.add(4).readU32();
   const names={0:'pandora_sunny_stx9500u_wide_ii',2:'pandora_sunny_ov50m_ultra_i',3:'pandora_ofilm_s5kjn5_tele_ii'};
   if(names[camera]!==sensor||aecSeen.has(camera))return;
   this.actual={list:args[0],out:args[1],info,camera,sensor,rows};
  },onLeave(ret){
   const a=this.actual;if(!a||ret.toInt32()!==0||aecStopped)return;aecBusy++;aecSeen.add(a.camera);
   const result={camera:a.camera,sensor:a.sensor,rows:a.rows,exposureOutputsRouted:false};let object=null;
   try{
    const out=aecAlloc(8);result.status=aecCreate(a.list,out);object=out.readPointer();
    if(result.status!==0||object.isNull())throw Error('Original AEC Create '+result.status);
    for(const [offset,va] of [[0,0xc6b0],[8,0xefd0],[16,0x11850],[32,0x13260]])if(!object.add(offset).readPointer().equals(aecSource.base.add(va)))throw Error('Source AEC public interface');
   }catch(error){result.error=String(error);}
   finally{
    result.remaining=aecInstances();aecResults.push(result);send({event:'original-aec-create-destroy',...result});aecBusy--;
   }
  }
 }));
 aecHooks.push(Interceptor.attach(aecTarget.base.add(0x12100),{onEnter(args){
  const list=args[1],n=list.add(8).readU32();if(n>8)return;const rows=list.readPointer();let camera=null;
  for(let i=0;i<n;i++){const row=rows.add(24*i),data=row.add(8).readPointer();if(row.readU32()===1&&row.add(16).readU32()===16&&!data.isNull())camera=data.add(4).readU32();}
  if(!aecSeen.has(camera))return;const object=aecSource.base.add(0x37e58+0xa8+8*camera).readPointer();
  if(!object.isNull()){aecBusy++;try{aecDestroy(object,list);send({event:'original-aec-real-destroy',camera,remaining:aecInstances()});}finally{aecBusy--;}}
 }}));Interceptor.flush();send({event:'original-aec-create-ready'});return true;
},stop(){
 aecStopped=true;if(aecBusy)throw Error('AEC Create callback active');for(const h of aecHooks)h.detach();Interceptor.flush();
 const remaining=aecInstances();if(remaining.length)throw Error('Original AEC objects remain '+JSON.stringify(remaining));
 return {results:aecResults,remaining,exposureOutputsRouted:false};
}};
