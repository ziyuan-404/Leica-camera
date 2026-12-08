'use strict';
// Bounded shadow execution. Original HAL outputs are never replaced.
const frameObjects=new Map(),frameDone=new Set(),frameModes=new Map(),frameCalls=new Map();
const frameResults=[],frameCounterSlots=[];
const frameCounters=Memory.alloc(16*32);frameCounters.writeByteArray(new Uint8Array(16*32));
let frameCounterCode=null;
const frameCctTrace=Memory.alloc(24),frameCctThunk=Memory.alloc(Process.pageSize);
let frameStopped=false,frameBusy=0;
const frameGet=awbWrapperNative(awbWrapperSource,0x9750,'3f2303d5ff0302d1e81b00fdfdfb03a9','int',['pointer','pointer']);
const frameSet=awbWrapperNative(awbWrapperSource,0x9af0,'3f2303d5ff8302d1e81b00fdfd7b04a9','int',['pointer','pointer']);
const frameProcess=new NativeFunction(privateFactoryGuard(awbWrapperSource,{va:0xa330,head:'3f2303d5ff4302d1e81b00fdfd7b04a9'}),'int',['pointer','pointer','pointer'],{traps:'default'});
function frameAlloc(n){const p=Memory.alloc(n);p.writeByteArray(new Uint8Array(n));return p;}
function frameRows(p){
 const n=p.add(8).readU32();if(n>64)throw Error('Public input count');
 const base=p.readPointer(),rows=[];
 for(let i=0;i<n;i++){const e=base.add(i*16);rows.push({row:e,data:e.readPointer(),size:e.add(8).readU32(),type:e.add(12).readU32()});}
 return rows;
}
function frameIdentity(p,process){
 const rows=frameRows(p),camera=rows.find(r=>r.type===(process?6:16)),request=rows.find(r=>r.type===(process?0:26));
 if(!camera||camera.size!==16||camera.data.isNull())throw Error('Actual CameraInfo required');
 return {rows,camera:camera.data.add(4).readU32(),request:request&&request.size===8&&!request.data.isNull()?request.data.readU64().toString():null};
}
function frameDestroy(object){
 const row=frameAlloc(24),list=frameAlloc(16);
 row.writeU32(1);row.add(8).writePointer(object.info);row.add(16).writeU32(16);
 list.writePointer(row);list.add(8).writeU32(1);awbWrapperDestroy(object.source,list);
 frameObjects.delete(object.target);object.owners=[];
}
function frameSetList(original,identity,module,owners){
 if(module===null)return original;
 const rows=identity.rows,n=rows.length,copy=frameAlloc(n*16),list=frameAlloc(16);
 Memory.copy(copy,original.readPointer(),n*16);list.writePointer(copy);list.add(8).writeU32(n);owners.push(copy,list);
 const index=rows.findIndex(r=>r.type===40);
 if(index<0||rows[index].size!==16)throw Error('Actual OEM Set list required');
 const old=rows[index].data,count=old.add(8).readU32();if(count>32)throw Error('OEM count');
 const children=old.readPointer();
 for(let i=0;i<count;i++)if(children.add(24*i+16).readU32()===23)throw Error('Target unexpectedly contains OEM23');
 const items=frameAlloc((count+1)*24),header=frameAlloc(16),flag=frameAlloc(4);
 Memory.copy(items,children,count*24);
 // Exact source GetAlgoOemSetParamInput rule: module == 256, not a fitted value.
 flag.writeU32(module===256?1:0);
 const extra=items.add(count*24);extra.writePointer(flag);extra.add(8).writeU32(4);extra.add(16).writeU32(23);
 header.writePointer(items);header.add(8).writeU32(count+1);copy.add(index*16).writePointer(header);
 owners.push(items,header,flag);return list;
}
function frameGetList(original){
 const query=original.readU32();if(![2,6,7,8,9,12].includes(query))throw Error('Unverified real Get type '+query);
 const input=frameRows(original.add(8));if(input.filter(r=>r.type!==0xffffffff).some(r=>r.type!==2||r.size!==16))throw Error('Get inputs');
 const count=original.add(32).readU32();if(count!==13)throw Error('Actual Get output slots');
 const list=frameAlloc(40),rows=frameAlloc(13*24),owners=[list,rows],nested=[];
 Memory.copy(list,original,40);Memory.copy(rows,original.add(24).readPointer(),13*24);list.add(24).writePointer(rows);
 for(let i=0;i<13;i++){
  const row=rows.add(i*24),type=row.add(16).readU32(),size=row.add(8).readU32();
  row.add(12).writeU32(0);
  if(type===0xffffffff){row.writePointer(ptr(0));continue;}
  const expected={1:16,4:4,5:604,6:604,7:8,10:92};if(expected[type]!==size)throw Error('Get output ABI '+type+':'+size);
  const data=frameAlloc(size);owners.push(data);row.writePointer(data);
  if(type===1){
   const outRows=frameAlloc(48),gains=frameAlloc(12),cct=frameAlloc(4);owners.push(outRows,gains,cct);
   outRows.writePointer(gains);outRows.add(8).writeU32(12);outRows.add(16).writeU32(1);
   outRows.add(24).writePointer(cct);outRows.add(32).writeU32(4);outRows.add(40).writeU32(2);
   data.writePointer(outRows);data.add(8).writeU32(2);nested.push({gains,cct});
  }
 }
 return {list,owners,nested,query};
}
function frameCounterWrite(slot,value){
 const range=Process.findRangeByAddress(slot);if(!range)throw Error('Counter GOT range');
 if(!Memory.protect(slot,8,'rw-'))throw Error('Counter GOT writable');
 try{slot.writePointer(value);}finally{if(!Memory.protect(slot,8,range.protection))throw Error('Counter GOT restore protection');}
}
function frameCounterInit(){
 const gain=awbWrapperCore.base.add(0x1351ec),flag=awbWrapperCore.base.add(0x20dd64);
 const bindings=[[0x3feae0,gain,'count_gain'],[0x402900,flag,'count_flag']];
 for(const [va,original] of bindings)if(!awbWrapperCore.base.add(va).readPointer().equals(original))throw Error('Original private AWB binding');
 frameCounterCode=new CModule(`
 typedef struct { void *manager; void *algo; unsigned flags, gains, last_flag, reserved; } Row;
 extern Row counters[16];
 extern void original_gain(void *, void *);
 extern void original_flag(void *, unsigned);
 void count_gain(void *p, void *out) { for(int i=0;i<16;i++)if(counters[i].algo==p)counters[i].gains++; original_gain(p,out); }
 void count_flag(void *p, unsigned value) { for(int i=0;i<16;i++)if(counters[i].manager==p){counters[i].flags++;counters[i].last_flag=value;} original_flag(p,value); }
 `,{counters:frameCounters,original_gain:gain,original_flag:flag});
 for(const [va,original,name] of bindings){const slot=awbWrapperCore.base.add(va);frameCounterSlots.push({slot,original});frameCounterWrite(slot,frameCounterCode[name]);}
 const cct=privateFactoryGuard(awbWrapperCore,{va:0x20c460,head:'fd7bbfa9fd03009108f844b948020034'}),slot=awbWrapperCore.base.add(0x3ffe40);
 if(!slot.readPointer().equals(cct))throw Error('Original CCT binding');
 // AArch64 tail-call trace preserves all arguments, LR, and original return value.
 [0x58000110,0xb9000201,0xf900061e,0xf9000a00,0x580000d0,0xd61f0200,0xd503201f,0xd503201f].forEach((word,i)=>frameCctThunk.add(i*4).writeU32(word));
 frameCctThunk.add(32).writePointer(frameCctTrace);frameCctThunk.add(40).writePointer(cct);
 if(!Memory.protect(frameCctThunk,Process.pageSize,'r-x'))throw Error('CCT trace executable');
 frameCounterSlots.push({slot,original:cct});frameCounterWrite(slot,frameCctThunk);

}
rpc.exports={load(){
 frameInitialize();
 const qcom=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','e5af556a7bfd9e1adea21efef7ac64df');
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(qcom,{va:0x155c890,head:'3f2303d5eb2bb86de923016dfd7b02a9'}),{
  onEnter(args){this.actual={self:args[0],request:args[1].add(8).readU64().toString(),camera:args[1].add(0x35c).readU32()};},
  onLeave(){if(frameStopped)return;const a=this.actual,info=a.self.add(0x73650).readPointer();if(info.isNull())return;
   const p=info.add(0xb8).readPointer();if(p.isNull())return;
   frameModes.set(a.camera+':'+a.request,p.readU32());if(frameModes.size>128)frameModes.delete(frameModes.keys().next().value);
  }
 }));
 // Native forwarding counters avoid nested JS Interceptor observation suppression.
 frameCounterInit();
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x8fc0,head:'3f2303d5fd7bbaa9fb0b00f9fa6702a9'}),{
  onEnter(args){this.actual=null;if(frameStopped)return;try{const a=awbWrapperCamera(args[0]);
   if(frameDone.has(a.camera)||[...frameObjects.values()].some(o=>o.camera===a.camera))return;
   this.actual={...a,list:args[0],out:args[1]};
  }catch(error){send({event:'awb-shadow-error',stage:'create-input',error:String(error)});}},
  onLeave(ret){const a=this.actual;if(!a||ret.toInt32()!==0)return;frameBusy++;
   try{const out=frameAlloc(8),status=awbWrapperCreate(a.list,out),source=out.readPointer();
    if(status!==0||source.isNull())throw Error('Source Create '+status);
    const info=frameAlloc(16);Memory.copy(info,a.info,16);
    const object={source,info,camera:a.camera,target:a.out.readPointer().toString(),sets:0,gets:0,getTypes:new Set(),frames:0,owners:[info],ready:null};
    const core=awbWrapperCore.base.add(awbLoadSpec.table+8*a.camera).readPointer(),counter=frameCounters.add(a.camera*32);
    counter.writeByteArray(new Uint8Array(32));counter.writePointer(core.add(16).readPointer());counter.add(8).writePointer(core.add(24).readPointer());
    frameObjects.set(object.target,object);send({event:'awb-shadow-created',camera:a.camera,status});
   }finally{frameBusy--;}
  }
 }));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x8620,head:'3f2303d5ff0302d1fd7b02a9fb1b00f9'}),{
  onEnter(args){this.object=frameObjects.get(args[0].toString());this.list=args[1];},
  onLeave(){const o=this.object;if(!o||frameStopped||o.sets>=240)return;frameBusy++;
   try{const id=frameIdentity(this.list,false);if(id.camera!==o.camera)throw Error('Set camera mismatch');
    const module=frameModes.get(id.camera+':'+id.request)??null,owners=[];
    const list=frameSetList(this.list,id,module,owners),status=frameSet(o.source,list);o.sets++;
    if(status!==0)throw Error('Source Set '+status);
    o.owners.push(...owners); // Source stores borrowed OEM fields until Process/Destroy.
    o.ready={request:id.request,module};
   }catch(error){o.ready=null;send({event:'awb-shadow-error',stage:'set',camera:o.camera,error:String(error)});frameDone.add(o.camera);frameDestroy(o);}
   finally{frameBusy--;}
  }
 }));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x8390,head:'3f2303d5ff4301d1fd7b02a9f65703a9'}),{
  onEnter(args){this.object=frameObjects.get(args[0].toString());this.list=args[1];},
  onLeave(){const o=this.object;if(!o||frameStopped||o.gets>=240)return;frameBusy++;
   try{const copy=frameGetList(this.list),status=frameGet(o.source,copy.list);o.gets++;o.owners.push(...copy.owners);
    if(status!==0)throw Error('Original Get '+status);
    if(!o.getTypes.has(copy.query)){o.getTypes.add(copy.query);send({event:'awb-shadow-get',camera:o.camera,query:copy.query,status,initial:copy.nested.map(r=>({gains:[r.gains.readFloat(),r.gains.add(4).readFloat(),r.gains.add(8).readFloat()],cct:r.cct.readU32()}))});}
   }catch(error){send({event:'awb-shadow-error',stage:'get',camera:o.camera,error:String(error)});frameDone.add(o.camera);frameDestroy(o);}
   finally{frameBusy--;}
  }
 }));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x8d80,head:'3f2303d5ff4301d1fd7b02a9f51b00f9'}),{
  onEnter(args){this.object=frameObjects.get(args[0].toString());this.inputs=args[1];this.targetOutputs=args[2];},
  onLeave(){const o=this.object;if(!o||frameStopped||o.frames>=60||!o.ready||o.ready.module!==256)return;
   frameBusy++;const call={event:'awb-shadow-frame',camera:o.camera,legendGainCalls:0,targetOutputsChanged:false};
   try{const id=frameIdentity(this.inputs,true);if(id.camera!==o.camera||id.request!==o.ready.request)throw Error('Same request identity required');
    call.request=id.request;call.module=o.ready.module;
    const targetCount=this.targetOutputs.add(8).readU32(),targetRows=this.targetOutputs.readPointer();
    if(targetCount>32)throw Error('Target output count');
    for(let i=0;i<targetCount;i++){const row=targetRows.add(24*i),type=row.add(16).readU32(),p=row.readPointer();
     if(type===1&&row.add(8).readU32()===12&&!p.isNull())call.targetGains=[p.readFloat(),p.add(4).readFloat(),p.add(8).readFloat()];
     if(type===2&&row.add(8).readU32()===4&&!p.isNull())call.targetCct=p.readU32();
    }

    const core=awbWrapperCore.base.add(awbLoadSpec.table+8*o.camera).readPointer();
    call.coreManualCct=core.readU32();
    call.managerLegendBefore=core.add(16).readPointer().add(0x194a).readU8();
    const counter=frameCounters.add(o.camera*32),beforeFlags=counter.add(16).readU32(),beforeGains=counter.add(20).readU32();
    // Ask only for native gains/CCT; never expose target output buffers or OEM output pointers.
    const rows=frameAlloc(48),list=frameAlloc(16),gain=frameAlloc(12),cct=frameAlloc(4);
    rows.writePointer(gain);rows.add(8).writeU32(12);rows.add(16).writeU32(1);
    rows.add(24).writePointer(cct);rows.add(32).writeU32(4);rows.add(40).writeU32(2);
    list.writePointer(rows);list.add(8).writeU32(2);
    frameCctTrace.writeByteArray(new Uint8Array(24));
    frameCalls.set(this.threadId,call);call.status=frameProcess(o.source,this.inputs,list);o.frames++;
    call.gains=[gain.readFloat(),gain.add(4).readFloat(),gain.add(8).readFloat()];call.cct=cct.readU32();
    call.written=[rows.add(12).readU32(),rows.add(36).readU32()];
    call.cctSetter=frameCctTrace.add(16).readPointer().equals(core.add(16).readPointer())?{value:frameCctTrace.readU32(),caller:frameCctTrace.add(8).readPointer().sub(awbWrapperCore.base).toString()}:null;
    call.managerLegendAfter=core.add(16).readPointer().add(0x194a).readU8();
    call.legendGainCalls=counter.add(20).readU32()-beforeGains;call.legendFlagCalls=counter.add(16).readU32()-beforeFlags;call.legendFlag=counter.add(24).readU32();
   }catch(error){call.error=String(error);}
   finally{frameCalls.delete(this.threadId);frameResults.push(call);send(call);
    if(o.frames>=60||call.error){frameDone.add(o.camera);frameDestroy(o);}frameBusy--;
   }
  }
 }));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x89c0,head:'3f2303d5ffc301d1fd7b02a9fa6703a9'}),{
  onEnter(args){const o=frameObjects.get(args[0].toString());if(o){frameBusy++;try{frameDestroy(o);}finally{frameBusy--;}}}
 }));
 const result={event:'awb-shadow-ready',provider:Process.id,originalSetProcess:true,onlyModule256:true,maximumFramesPerCamera:60,outputRouting:false};send(result);return result;
},stop(){
 if(frameBusy)throw Error('Native source call active');frameStopped=true;
 for(const o of [...frameObjects.values()])frameDestroy(o);
 if(awbWrapperInstances().length)throw Error('Source objects remain');
 for(const h of awbWrapperHooks)h.detach();Interceptor.flush();
 for(const row of frameCounterSlots)frameCounterWrite(row.slot,row.original);
 if(frameCounterSlots.some(r=>!r.slot.readPointer().equals(r.original)))throw Error('Counter cleanup');
 frameCounterCode.dispose();
 const cacheRoot=awbWrapperCore.base.add(0x36a306);if(cacheRoot.readUtf8String()!=='/data/vendor/lcawb')throw Error('Private cache root changed');
 if(!Memory.protect(cacheRoot,20,'rw-'))throw Error('Cache root restore');cacheRoot.writeUtf8String('/data/vendor/camera');
 if(!Memory.protect(cacheRoot,20,'r--'))throw Error('Cache root restore readonly');
 return {results:frameResults,sourceObjectsRemaining:0,targetOutputsChanged:false,pathRedirects:awbWrapperPaths};
}};
