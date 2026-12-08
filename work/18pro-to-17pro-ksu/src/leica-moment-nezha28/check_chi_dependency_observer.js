'use strict';
// Host-only bounded snapshots and callback checks. Android ELF files are read as bytes only.
const fs=require('fs'),path=require('path'),assert=require('assert'),vm=require('vm'),crypto=require('crypto');
const scriptPath=path.join(__dirname,'observe_chi_dependency_trial.js'),source=fs.readFileSync(scriptPath,'utf8'),api=require(scriptPath);
const evidence=path.resolve(__dirname,'../../evidence/leica-moment-nezha28'),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const elfNames=['target-com.qti.chi.override.so','target-libchifeature2.so','chi-legend-tags.so'];
const images=elfNames.map((name,index)=>{
  const file=fs.readFileSync(path.join(evidence,'phone-integration',name));assert.equal(sha(file),index===2?api.specs[0].taggedIdentity.sha256:api.specs[index].sha256);
  const segments=[],off=Number(file.readBigUInt64LE(32)),size=file.readUInt16LE(54),count=file.readUInt16LE(56);
  for(let i=0;i<count;i++){const ph=off+i*size;if(file.readUInt32LE(ph)===1)segments.push({off:Number(file.readBigUInt64LE(ph+8)),va:Number(file.readBigUInt64LE(ph+16)),filesz:Number(file.readBigUInt64LE(ph+32)),memsz:Number(file.readBigUInt64LE(ph+40))});}
  const image=Buffer.alloc(Math.max(...segments.map(s=>s.va+s.memsz)));for(const s of segments)file.copy(image,s.va,s.off,s.off+s.filesz);
  for(const [va,hex] of api.guards)assert.equal(image.subarray(va,va+hex.length/2).toString('hex'),hex,name+' guard '+va.toString(16));return image;
});
assert.equal((source.match(/Interceptor\.attach\(/g)||[]).length,2);assert(!/NativeFunction|writePointer|Memory\.write|Interceptor\.replace/.test(source));
function fixture(mutate,patchEntrypoints=false,tagPatchedOverride=false){
  const heap=Buffer.alloc(0x5000),heapBase=0x30000000n,baseValues=[0x10000000n,0x18000000n],data=[Buffer.from(images[tagPatchedOverride?2:0]),Buffer.from(images[1])];
  const hooks=[],sent=[],timers=[];let reads=0,freed=false;
  class Pointer{
    constructor(value){this.v=BigInt.asUintN(64,value instanceof Pointer?value.v:BigInt(value));}
    add(n){return new Pointer(this.v+BigInt(n));}sub(n){return new Pointer(this.v-new Pointer(n).v);}and(n){return new Pointer(this.v&new Pointer(n).v);}
    compare(n){const other=new Pointer(n).v;return this.v<other?-1:this.v>other?1:0;}equals(n){return this.compare(n)===0;}isNull(){return this.v===0n;}strip(){return this;}
    toString(){return '0x'+this.v.toString(16);}toUInt32(){return Number(BigInt.asUintN(32,this.v));}toInt32(){return Number(BigInt.asIntN(32,this.v));}
    readU8(){return bytes(this,1).readUInt8();}readU16(){return bytes(this,2).readUInt16LE();}readU32(){return bytes(this,4).readUInt32LE();}readS32(){return bytes(this,4).readInt32LE();}
    readU64(){return bytes(this,8).readBigUInt64LE();}readS64(){return bytes(this,8).readBigInt64LE();}readPointer(){return new Pointer(this.readU64());}readByteArray(n){return Uint8Array.from(bytes(this,n)).buffer;}
  }
  const ptr=v=>new Pointer(v),hp=off=>ptr(heapBase+BigInt(off)),tag=off=>ptr(0xb400000000000000n|hp(off).v);
  const modules=api.specs.map((spec,i)=>({path:spec.path,base:ptr(baseValues[i]),size:data[i].length}));
  function bytes(p,n){reads++;for(let i=0;i<data.length;i++)if(p.v>=baseValues[i]&&p.v+BigInt(n)<=baseValues[i]+BigInt(data[i].length))return data[i].subarray(Number(p.v-baseValues[i]),Number(p.v-baseValues[i])+n);if(!freed&&p.v>=heapBase&&p.v+BigInt(n)<=heapBase+BigInt(heap.length))return heap.subarray(Number(p.v-heapBase),Number(p.v-heapBase)+n);throw new Error('unreadable '+p);}
  function range(p){for(let i=0;i<data.length;i++)if(p.v>=baseValues[i]&&p.v<baseValues[i]+BigInt(data[i].length))return {base:ptr(baseValues[i]),size:data[i].length,protection:'r-x'};if(!freed&&p.v>=heapBase&&p.v<heapBase+BigInt(heap.length))return {base:ptr(heapBase),size:heap.length,protection:'rw-'};return null;}
  function moduleAt(p){return modules.find(m=>p.v>=m.base.v&&p.v<m.base.v+BigInt(m.size))||null;}
  const wp=(off,value)=>heap.writeBigUInt64LE(ptr(value).v,off),u8=(off,value)=>heap.writeUInt8(value,off),u32=(off,value)=>heap.writeUInt32LE(value>>>0,off);
  // request -> requestInfo -> one process sequence, one session/pipeline/config.
  u8(0x138,1);wp(0x128,tag(0x180));wp(0x188,tag(0x200));u32(0x22c,0);u32(0x230,0);u32(0x234,-1);wp(0x238,tag(0x300));wp(0x300,tag(0x400));
  Buffer.from('Yuv2Yuv\0').copy(heap,0x402);u8(0x482,1);wp(0x488,tag(0x600));u8(0x601,1);wp(0x608,tag(0x700));u32(0x704,3);wp(0x708,tag(0x900));
  u8(0x900,1);wp(0x908,tag(0xa00));u8(0x910,1);wp(0x918,tag(0xb00));u8(0xa00,2);wp(0xa08,tag(0xc00));wp(0xc00,tag(0xd00));wp(0xc08,tag(0xd20));
  wp(0xe00-0x28,tag(0x200));heap.writeBigInt64LE(-8n,0xe00-0x20);
  if(mutate)mutate(data,heap);
  const reader={raw:p=>ptr(p).toString(),key:p=>'0x'+(ptr(p).v&0x00ffffffffffffffn).toString(16),add:(p,n)=>ptr(p).add(n),isNull:p=>ptr(p).isNull(),check(p,n,align){p=ptr(p).and(ptr('0x00ffffffffffffff'));if(p.isNull()||p.v%BigInt(align))throw new Error('null/misaligned '+p);const r=range(p);if(!r||p.v+BigInt(n)>r.base.v+BigInt(r.size))throw new Error('unreadable '+p);return p;},u8:p=>ptr(p).readU8(),u32:p=>ptr(p).readU32(),i32:p=>ptr(p).readS32(),pointer:p=>ptr(p).readPointer(),i64Number:p=>Number(ptr(p).readS64()),bytes:(p,n)=>Uint8Array.from(bytes(ptr(p),n))};
  let watcher;
  const context={Process:{arch:'arm64',pointerSize:8,findRangeByAddress:range,findModuleByAddress:moduleAt,attachModuleObserver(callbacks){watcher=callbacks;for(const m of modules)callbacks.onAdded(m);return {detach(){}};}},ptr,Uint8Array,send:x=>sent.push(JSON.parse(JSON.stringify(x))),setTimeout:fn=>(timers.push(fn),timers.length),clearTimeout(){},Interceptor:{attach(p,callbacks){const hook={p,callbacks,detached:false,detach(){this.detached=true;}};hooks.push(hook);if(patchEntrypoints){const m=moduleAt(p),i=modules.indexOf(m);data[i][Number(p.v-m.base.v)]^=255;}return hook;}},rpc:{exports:{}}};
  vm.createContext(context);vm.runInContext(source,context,{filename:scriptPath});for(const fn of timers)fn();
  return {heap,reader,hp,tag,wp,u8,u32,hooks,sent,context,modules,watcher,getReads:()=>reads,free:()=>{freed=true;},populate(moduleIndex=1,callerIndex=0,callerOffset=0x2c6090){const hook=hooks.find(h=>h.p.equals(baseValues[moduleIndex]+0x2c6a90n)),call={threadId:7,returnAddress:ptr(baseValues[callerIndex]+BigInt(callerOffset)),context:{fp:tag(0xe00)}};hook.callbacks.onEnter.call(call,[ptr(0),tag(0x900),ptr(0),ptr(1)]);hook.callbacks.onLeave.call(call,ptr(0));},destroy(moduleIndex=0){const hook=hooks.find(h=>h.p.equals(baseValues[moduleIndex]+0x2c0b60n)),call={threadId:8,returnAddress:ptr(baseValues[0]+0x2be1c8n)};hook.callbacks.onEnter.call(call,[tag(0x100),ptr(0),ptr(0)]);return ()=>hook.callbacks.onLeave.call(call);}};
}
const cases=[];function check(name,fn){fn();cases.push(name);}
check('two independently guarded target copies',()=>{const f=fixture();assert.equal(f.hooks.length,4);assert.equal(f.sent.filter(x=>x.event==='chi-dependency-observer-ready').length,2);});
check('pure bounded config snapshot and pointer-array values',()=>{const f=fixture(),snap=api.config(f.reader,f.tag(0x900));assert.equal(snap.dependencyCount,1);assert.equal(snap.dependencies[0].numPorts,2);assert.equal(snap.dependencies[0].ports.length,2);assert.equal(snap.dependencies[0].ports[1],f.hp(0xd20).toString());});
check('signed -8 caller frame resolves first sequence without x0',()=>{const f=fixture(),snap=api.populateSequence(f.reader,f.tag(0xe00),f.tag(0x900));assert.equal(snap.name,'Yuv2Yuv');assert.equal(snap.configs.length,1);f.populate();assert(f.sent.find(x=>x.event==='chi-dependency-populated'));});
check('caller recheck excludes entries already patched by its own Interceptor',()=>{const f=fixture(null,true);f.populate(1,0);assert(f.sent.find(x=>x.event==='chi-dependency-populated'));});
check('cross-copy allocation and destruction identity with unchanged fields',()=>{const f=fixture();f.populate(1,0);f.destroy()();const row=f.sent.find(x=>x.event==='chi-dependency-destroy-enter');assert.equal(row.comparisons[0].changed,false);assert.equal(row.comparisons[0].populateModule.path,api.specs[1].path);assert.equal(row.module.path,api.specs[0].path);});
check('destroy return never reads freed native memory',()=>{const f=fixture();f.populate();const leave=f.destroy(),reads=f.getReads();f.free();leave();assert.equal(f.getReads(),reads);assert.equal(f.context.nezha28ChiDependencyObserver.stop().unreturnedConfigs.length,0);});
check('misaligned damaged port-array pointer recorded without dereference',()=>{const f=fixture();f.populate();f.wp(0xa08,f.tag(0xc0f));f.destroy();const row=f.sent.find(x=>x.event==='chi-dependency-destroy-enter');assert(row.current.configs[0].dependencies[0].readError.includes('misaligned'));assert.equal(row.comparisons[0].changed,true);});
check('unreadable port-array pointer recorded without dereference',()=>{const f=fixture();f.wp(0xa08,0x7fff0000n);assert(api.config(f.reader,f.tag(0x900)).dependencies[0].readError.includes('unreadable'));});
check('excess numPorts refuses pointer-array reads',()=>{const f=fixture();f.u8(0xa00,9);assert(api.config(f.reader,f.tag(0x900)).dependencies[0].readError.includes('numPorts bound'));});
check('excess dependency/internal/session/pipeline counts bounded',()=>{for(const off of [0x900,0x910]){const f=fixture();f.u8(off,9);assert(api.config(f.reader,f.tag(0x900)).readError.includes('bound'));}for(const off of [0x482,0x601]){const f=fixture();f.u8(off,9);assert.throws(()=>api.sequence(f.reader,f.tag(0x400),null),/bound/);}});
check('wrong and unterminated stage names skipped',()=>{const f=fixture();Buffer.from('Other\0').copy(f.heap,0x402);assert.equal(api.sequence(f.reader,f.tag(0x400),null),null);f.heap.fill(65,0x402,0x482);assert.equal(api.sequence(f.reader,f.tag(0x400),null),null);});
check('invalid request and sequence indices refused',()=>{const f=fixture();for(const args of [[8,0],[0,-1],[0,8],[1,0],[0,1]])assert.throws(()=>api.destroySequence(f.reader,f.tag(0x100),...args),/bound|outside/);f.u32(0x22c,9);assert.throws(()=>api.destroySequence(f.reader,f.tag(0x100),0,0),/bound/);});
check('caller frame offset overflow and alignment refused',()=>{const f=fixture();for(const off of [-16n,56n,1n]){f.heap.writeBigInt64LE(off,0xe00-0x20);assert.throws(()=>api.populateSequence(f.reader,f.tag(0xe00),f.tag(0x900)),/bound|alignment/);}});
check('unrecognized populate caller skipped',()=>{const f=fixture();f.populate(1,0,0x2c6094);assert(!f.sent.find(x=>x.event==='chi-dependency-populated'));assert.equal(f.context.nezha28ChiDependencyObserver.stop().counts.skippedCaller,1);});
check('changed guard refuses only affected module and no partial hooks',()=>{const f=fixture(data=>{data[0][0x2c6070]^=1;});assert.equal(f.hooks.length,2);assert(f.sent.find(x=>x.event==='chi-dependency-error').error.includes('code guard'));});
check('invalid caller module guard refuses cross-copy populate read',()=>{const f=fixture(data=>{data[0][0x2c5d8c]^=1;});f.populate(1,0);assert(!f.sent.find(x=>x.event==='chi-dependency-populated'));assert(f.sent.find(x=>x.stage==='populate-enter'));});
check('wrong Build ID refuses affected module',()=>{const f=fixture(data=>{const i=data[1].indexOf(Buffer.from(api.specs[1].buildId,'hex'));assert(i>0);data[1][i]^=1;});assert.equal(f.hooks.length,2);assert(f.sent.find(x=>x.event==='chi-dependency-error').error.includes('Build ID'));});
check('maximum eight observations per phase',()=>{const f=fixture();for(let i=0;i<12;i++)f.populate();for(let i=0;i<12;i++)f.destroy()();assert.equal(f.sent.filter(x=>x.event==='chi-dependency-populated').length,8);assert.equal(f.sent.filter(x=>x.event==='chi-dependency-destroy-enter').length,8);});
check('module removal detaches only its own listeners',()=>{const f=fixture();f.watcher.onRemoved(f.modules[0]);assert.equal(f.hooks.filter(h=>h.detached).length,2);f.populate(1,1);assert(f.sent.find(x=>x.event==='chi-dependency-populated'));});
check('actual tagged override with removed PT_NOTE positively identified',()=>{const f=fixture(null,false,true);assert.equal(f.hooks.length,4);const ready=f.sent.find(x=>x.event==='chi-dependency-observer-ready'&&x.module.path===api.specs[0].path);assert.equal(ready.module.variant,'tagged-full-PHDR-retained-GNU-note');assert.equal(ready.module.sourceSha256,api.specs[0].taggedIdentity.sha256);});
check('tagged actual caller across copies and patched entrypoints remains matched',()=>{const f=fixture(null,true,true);f.populate(1,0);f.destroy(0)();const row=f.sent.find(x=>x.event==='chi-dependency-populated');assert.equal(row.caller.identity.variant,'tagged-full-PHDR-retained-GNU-note');assert.equal(f.sent.find(x=>x.event==='chi-dependency-destroy-enter').comparisons[0].changed,false);});
check('tagged ELF header alteration refuses fallback',()=>{const f=fixture(data=>{data[0][8]^=1;},false,true);assert.equal(f.hooks.length,2);assert(f.sent.find(x=>x.event==='chi-dependency-error').error.includes('identity mismatch'));});
check('tagged complete PHDR alteration refuses fallback',()=>{const f=fixture(data=>{data[0][64+56+4]^=1;},false,true);assert.equal(f.hooks.length,2);assert(f.sent.find(x=>x.event==='chi-dependency-error').error.includes('identity mismatch'));});
check('tagged retained GNU note alteration refuses fallback',()=>{const f=fixture(data=>{data[0][0x308]^=1;},false,true);assert.equal(f.hooks.length,2);assert(f.sent.find(x=>x.event==='chi-dependency-error').error.includes('identity mismatch'));});
check('tagged source still needs all original code guards',()=>{const f=fixture(data=>{data[0][0x2c1114]^=1;},false,true);assert.equal(f.hooks.length,2);assert(f.sent.find(x=>x.event==='chi-dependency-error').error.includes('code guard'));});

const result={passed:true,hostOnly:true,adbUsed:false,androidElfExecuted:false,captureValidated:false,observerSha256:sha(Buffer.from(source)),modules:api.specs,codeGuardsPerModule:api.guards.length,pureRules:api.rules(),cases};
fs.writeFileSync(path.join(evidence,'chi-dependency-observer-checks.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
