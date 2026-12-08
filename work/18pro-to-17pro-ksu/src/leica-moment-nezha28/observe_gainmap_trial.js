'use strict';
// Read-only target B2Y observation. No native calls, dlopen, metadata writes or graph edits.
const targetB2Y={name:'com.xiaomi.plugin.offcamb2y.so',id:'a6ccbe212027b8231792086ddae128a2',entries:{
  gate:[0x2555c,'3f2303d5ff0306d1fd7b12a9fc6f13a9'],
  smartAERead:[0x2566c,'146544b99f3e0071a86d005428008052'],
  ultraHDR:[0x27308,'3f2303d5ff8301d1fd7b03a9f52300f9'],
  request:[0x2c624,'3f2303d5fd7bbea9f44f01a9fd030091']
}};
function boundedNameLength(tag,longLength){
  const n=(tag&1)?longLength:tag>>>1;
  if(!Number.isSafeInteger(n)||n<0||n>256)throw new Error('Instance name bound');
  return n;
}
function vectorCount(bytes){
  if(!Number.isSafeInteger(bytes)||bytes<0||bytes%0x110!==0||bytes>0x110*256)throw new Error('ImageParams vector bound');
  return bytes/0x110;
}
function ruleCheck(){
  if(boundedNameLength(8,999)!==4||boundedNameLength(1,33)!==33||vectorCount(0)!==0||vectorCount(0x440)!==4)throw new Error('GainMap observer rule');
  for(const n of [-1,1,0x110*257]){let rejected=false;try{vectorCount(n);}catch(_){rejected=true;}if(!rejected)throw new Error('Vector bound rule');}
  let rejected=false;try{boundedNameLength(1,257);}catch(_){rejected=true;}if(!rejected)throw new Error('Name bound rule');
  return {passed:true,cases:8};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 ABI required');
  const hooks=[],gateThreads=new Map(),counts={gates:0,smartAEReads:0,ultraHDRReads:0,requests:0,errors:0};
  let stopped=false,ready=false,attempted=false,sequence=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function name(object){
    const p=object.add(0xb8),tag=p.readU8(),n=boundedNameLength(tag,(tag&1)?Number(p.add(8).readU64()):0);
    if(n===0)return '';const data=(tag&1)?p.add(16).readPointer():p.add(1);
    const bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0),length=nul<0?n:nul;
    return length===0?'':data.readUtf8String(length);
  }
  function error(stage,e){counts.errors++;send({event:'gainmap-observer-error',stage,error:String(e)});}
  function currentGate(){const stack=gateThreads.get(Process.getCurrentThreadId());return stack&&stack[stack.length-1];}
  function nextNode(node,end){
    const right=node.add(8).readPointer();let p=node;
    if(!right.isNull()){
      p=right;for(let i=0;i<64;i++){const left=p.readPointer();if(left.isNull())return p;p=left;}
    }else{
      for(let i=0;i<64;i++){const parent=p.add(16).readPointer();if(parent.equals(end)||!parent.add(8).readPointer().equals(p))return parent;p=parent;}
    }
    throw new Error('Port map iterator bound');
  }
  function ports(map){
    const size=Number(map.add(16).readU64());if(!Number.isSafeInteger(size)||size<0||size>64)throw new Error('Port map size bound');
    const end=map.add(8),items=[],seen=new Set();let node=map.readPointer();
    for(let i=0;i<size;i++){
      if(node.isNull()||node.equals(end)||seen.has(node.toString()))throw new Error('Port map iterator shape');
      seen.add(node.toString());const begin=node.add(0x28).readPointer(),finish=node.add(0x30).readPointer();
      const count=vectorCount(Number(finish.sub(begin).toString())),samples=[];
      for(let j=0;j<Math.min(count,2);j++){
        const image=begin.add(j*0x110);
        samples.push({headWords:Array.from({length:4},(_,k)=>image.add(k*4).readU32()),metadata40:image.add(0x40).readPointer().toString(),metadata50:image.add(0x50).readPointer().toString()});
      }
      items.push({port:node.add(0x20).readU32(),buffers:count,samples});node=nextNode(node,end);
    }
    if(!node.equals(end))throw new Error('Port map size mismatch');return {size,ports:items};
  }
  function install(m){
    if(stopped||attempted||m.name!==targetB2Y.name)return;attempted=true;
    try{
      if(buildId(m)!==targetB2Y.id)throw new Error('Wrong target B2Y identity');
      const entries={};for(const [key,[offset,bytes]] of Object.entries(targetB2Y.entries)){
        const p=m.base.add(offset);if(hex(p,16)!==bytes)throw new Error('Wrong target B2Y entry '+key);entries[key]=p;
      }
      hooks.push(Interceptor.attach(entries.gate,{
        onEnter(args){
          this.thread=Process.getCurrentThreadId();this.frame={id:++sequence,thread:this.thread,object:args[0].toString(),algotype:null,ultraHDR:null};
          const stack=gateThreads.get(this.thread)||[];stack.push(this.frame);gateThreads.set(this.thread,stack);counts.gates++;
          try{this.frame.instance=name(args[0]);this.frame.metadata=args[1].add(0x18).readPointer().toString();send({event:'gainmap-b2y-gate-enter',...this.frame});}catch(e){error('gate-enter',e);}
        },
        onLeave(ret){
          try{send({event:'gainmap-b2y-gate-return',...this.frame,enabled:(ret.toInt32()&1)!==0,rawReturn:ret.toInt32()});}
          finally{const stack=gateThreads.get(this.thread);if(stack){stack.pop();if(stack.length===0)gateThreads.delete(this.thread);}}
        }
      }));
      hooks.push(Interceptor.attach(entries.smartAERead,{onEnter(){
        const frame=currentGate();if(!frame)return;
        try{const blob=this.context.x8;frame.algotype=blob.add(0x464).readU32();counts.smartAEReads++;send({event:'gainmap-b2y-smartae',...frame,key:'xiaomi.ai.asd.SmartAE',blob:blob.toString(),offset:0x464});}catch(e){error('smartae-read',e);}
      }}));
      hooks.push(Interceptor.attach(entries.ultraHDR,{
        onEnter(){this.frame=currentGate();},
        onLeave(ret){if(!this.frame)return;this.frame.ultraHDR=(ret.toInt32()&1)!==0;counts.ultraHDRReads++;send({event:'gainmap-b2y-ultrahdr',...this.frame,key:'com.xiaomi.ultraHDR.enabled',enabled:this.frame.ultraHDR});}
      }));
      hooks.push(Interceptor.attach(entries.request,{
        onEnter(args){
          this.detail={id:++sequence,thread:Process.getCurrentThreadId(),object:args[0].toString(),request:args[1].toString()};this.started=Date.now();counts.requests++;
          try{this.detail.instance=name(args[0]);this.detail.input=ports(args[1]);this.detail.output=ports(args[1].add(0x18));send({event:'gainmap-b2y-request-enter',...this.detail});}catch(e){error('request-enter',e);}
        },
        onLeave(ret){send({event:'gainmap-b2y-request-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started});}
      }));
      ready=true;send({event:'gainmap-observer-ready',readOnly:true,nativeCalls:false,loadsNoPlugins:true,module:m.name,buildId:targetB2Y.id,hooks:hooks.length,ruleCheck:ruleCheck()});
    }catch(e){for(const h of hooks)h.detach();hooks.length=0;error('install',e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(m.name!==targetB2Y.name)return;setImmediate(()=>{
    if(stopped)return;const current=Process.findModuleByName(m.name);if(current&&current.base.equals(m.base))install(current);
  });}});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {readOnly:true,ready,attempted,counts};}};
}
