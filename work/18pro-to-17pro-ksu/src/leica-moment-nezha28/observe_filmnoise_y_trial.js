'use strict';
// Read-only source Filmnoise call-site observer; no metadata or image writes.
function monopanYShape(s) {
  const {format,width,height,planes,stride,sliceHeight,planeSize}=s;
  if(![1000,2000,2001].includes(format)||![width,height,planes,stride,sliceHeight,planeSize].every(Number.isSafeInteger)||
     width<1||height<1||width>8192||height>8192||planes<1||planes>4||
     (format!==1000&&planes<2)||stride<width||stride>32768||sliceHeight<height||sliceHeight>16384||
     planeSize<stride*height||planeSize>stride*sliceHeight||planeSize>268435456)throw new Error('MiImage Y bounds');
  return s;
}
function monopanYGrid(n) {const count=Math.min(n,64);return Array.from({length:count},(_,i)=>Math.floor((i+0.5)*n/count));}
function monopanYStats(values) {
  if(!values.length||values.length>4096)throw new Error('Y sample count');
  const histogram=Array(256).fill(0);let sum=0,squared=0;
  for(const value of values){if(!Number.isInteger(value)||value<0||value>255)throw new Error('Y sample value');histogram[value]++;sum+=value;squared+=value*value;}
  function quantile(p){const rank=Math.floor((values.length-1)*p);let count=0;for(let i=0;i<256;i++){count+=histogram[i];if(count>rank)return i;}}
  const mean=sum/values.length;
  return {samples:values.length,min:quantile(0),p01:quantile(0.01),p05:quantile(0.05),p50:quantile(0.5),p95:quantile(0.95),p99:quantile(0.99),max:quantile(1),mean,std:Math.sqrt(Math.max(0,squared/values.length-mean*mean))};
}
function monopanYCanonical(value){return '0x'+(BigInt(value)&0x00ffffffffffffffn).toString(16);}
if(typeof Process==='undefined') {
  const assert=require('assert'),shape={format:2000,width:4096,height:3072,planes:2,stride:4224,sliceHeight:3072,planeSize:4224*3072};
  assert.strictEqual(monopanYShape(shape),shape);
  for(const changed of [{format:0},{width:8193},{planes:1},{stride:4095},{sliceHeight:3071},{planeSize:shape.planeSize-1},{height:NaN}])assert.throws(()=>monopanYShape({...shape,...changed}));
  const xs=monopanYGrid(shape.width),ys=monopanYGrid(shape.height);assert.strictEqual(xs.length*ys.length,4096);
  assert.strictEqual(new Set(xs).size,64);assert.strictEqual(new Set(ys).size,64);
  for(const y of ys)for(const x of xs)assert(x>=0&&x<shape.width&&y>=0&&y<shape.height&&y*shape.stride+x<shape.planeSize);
  assert.deepStrictEqual(monopanYGrid(1),[0]);assert.strictEqual(monopanYStats([42,42]).std,0);
  const ramp=monopanYStats(Array.from({length:256},(_,i)=>i));assert.strictEqual(ramp.mean,127.5);assert.strictEqual(ramp.p01,2);assert.strictEqual(ramp.p99,252);
  assert.strictEqual(monopanYCanonical('0xb4000070485869d0'),'0x70485869d0');
  console.log(JSON.stringify({passed:true,shapeCases:8,maximumSamples:4096}));
} else {
  const name='com.xiaomi.plugin.filmnoise.so',id='5c5b9f75f7d8c7de4fc0b06100e36211';
  const sites=[[0x4d78,'60a240f9c01000b4e1830691e2c30491'],[0x5090,'a11640f9b30c0094d903003400e4006f']];
  const pending=new Map(),hooks=[];let installed=false,stopped=false,calls=0,completed=0,errors=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function readable(p,n){
    const address=ptr(monopanYCanonical(p.toString())),range=Process.findRangeByAddress(address);
    if(p.isNull()||!Number.isSafeInteger(n)||n<1||!range||!range.protection.includes('r')||address.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable Y extent');
  }
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);j+=next;}
    }throw new Error('Build ID absent');
  }
  function image(p){
    readable(p,0x70);
    const shape=monopanYShape({format:p.readU32(),width:p.add(4).readU32(),height:p.add(8).readU32(),planes:p.add(0xc).readU32(),stride:p.add(0x10).readU32(),sliceHeight:p.add(0x20).readU32(),planeSize:p.add(0x30).readU32()});
    const plane=p.add(0x40).readPointer();readable(plane,(shape.height-1)*shape.stride+shape.width);
    return {pointer:p.toString(),...shape,plane:plane.toString(),fd:p.add(0x60).readS32()};
  }
  function sample(s){
    const values=[],xs=monopanYGrid(s.width),ys=monopanYGrid(s.height),plane=ptr(s.plane);
    // ponytail: at most 64 rows / 4096 grid samples, never a full-frame dump.
    for(const y of ys){const row=new Uint8Array(plane.add(y*s.stride).readByteArray(s.width));for(const x of xs)values.push(row[x]);}
    return monopanYStats(values);
  }
  function fail(stage,e){errors++;send({event:'filmnoise-y-error',stage,error:String(e)});}
  function install(m){
    if(installed||stopped)return;const own=[];
    try{
      if(buildId(m)!==id)throw new Error('Wrong source Filmnoise Build ID');
      for(const [offset,bytes] of sites)if(hex(m.base.add(offset),16)!==bytes)throw new Error('Filmnoise call-site guard '+offset.toString(16));
      own.push(Interceptor.attach(m.base.add(0x4d78),{onEnter(){
        if(stopped||calls>=2)return;const thread=Process.getCurrentThreadId();
        try{
          readable(this.context.x19.add(0x140),8);const handle=this.context.x19.add(0x140).readPointer();if(handle.isNull())return;
          const call=++calls;if(pending.has(thread))throw new Error('Nested Filmnoise call');
          const input=image(this.context.sp.add(0x1a0)),output=image(this.context.sp.add(0x130));
          readable(this.context.x20.add(0x48),4);
          const state={call,thread,plugin:this.context.x19.toString(),request:this.context.x20.toString(),requestWord48:this.context.x20.add(0x48).readU32(),handle:handle.toString(),input,output,inputY:sample(input)};
          pending.set(thread,state);send({event:'filmnoise-y-before',...state});
        }catch(e){fail('before',e);}
      }}));
      own.push(Interceptor.attach(m.base.add(0x5090),{onEnter(){
        const thread=Process.getCurrentThreadId(),state=pending.get(thread);if(!state)return;pending.delete(thread);
        try{
          const output=image(ptr(state.output.pointer));if(['format','width','height','planes','stride','sliceHeight','planeSize','plane','fd'].some(key=>output[key]!==state.output[key]))throw new Error('Output MiImage changed shape');
          const outputY=sample(output);completed++;
          send({event:'filmnoise-y-after',call:state.call,thread,request:state.request,requestWord48:state.requestWord48,status:this.context.x24.toInt32(),inputY:state.inputY,output,outputY,deltaMean:outputY.mean-state.inputY.mean});
        }catch(e){fail('after',e);}
      }}));
      hooks.push(...own);installed=true;send({event:'filmnoise-y-ready',module:m.name,path:m.path,buildId:id,sites:sites.map(x=>x[0]),maximumCalls:2,maximumSamples:4096,readOnly:true,metadataObserved:false,toneQueriesObserved:false});
    }catch(e){for(const hook of own)hook.detach();fail('install',e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(m.name!==name)return;setImmediate(()=>{const current=Process.findModuleByName(name);if(current&&current.base.equals(m.base))install(current);});}});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const hook of hooks)hook.detach();return {readOnly:true,installed,calls,completed,errors,pending:pending.size,maximumCalls:2,metadataObserved:false,toneQueriesObserved:false};}};
}
