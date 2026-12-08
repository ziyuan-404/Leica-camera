'use strict';
// Recover only existing shadow objects, using the next real target shutdown list.
const cleanupRow=aecSpec.rows.find(r=>r.file==='com.xiaomi.stats.aec.so');
const cleanupSource=privateFactoryModule(cleanupRow.path,cleanupRow.buildId);
const cleanupTarget=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','79f5549a5f321654097c187903547003');
const cleanupDestroy=new NativeFunction(privateFactoryGuard(cleanupSource,{va:0x13260,head:aecSpec.destroyHead}),'void',['pointer','pointer']);
let cleanupHook=null,cleanupBusy=0;
function cleanupRemaining(){const result=[];for(let camera=0;camera<8;camera++){const p=cleanupSource.base.add(0x37f00+8*camera).readPointer();if(!p.isNull())result.push({camera,pointer:p.toString()});}return result;}
rpc.exports={load(){
 cleanupHook=Interceptor.attach(privateFactoryGuard(cleanupTarget,{va:0x12100,head:'3f2303d5ffc301d1fd7b01a9fc6f02a9'}),{onEnter(args){
  const list=args[1],n=list.add(8).readU32();if(n>8)return;const rows=list.readPointer();
  for(let i=0;i<n;i++){const row=rows.add(24*i),data=row.add(8).readPointer();if(row.readU32()!==1||row.add(16).readU32()!==16||data.isNull())continue;
   const camera=data.add(4).readU32();if(![0,2,3].includes(camera))return;
   const object=cleanupSource.base.add(0x37f00+8*camera).readPointer();if(object.isNull())return;
   cleanupBusy++;try{cleanupDestroy(object,list);send({event:'original-aec-cleaned-real-shutdown',camera,remaining:cleanupRemaining()});}finally{cleanupBusy--;}return;
  }
 }});Interceptor.flush();const remaining=cleanupRemaining();send({event:'original-aec-cleanup-ready',remaining});return remaining;
},stop(){if(cleanupBusy||cleanupRemaining().length)throw Error('Original AEC cleanup incomplete');cleanupHook.detach();Interceptor.flush();return {remaining:[],exposureOutputsRouted:false};}};
