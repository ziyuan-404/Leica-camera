'use strict';
// Actual Android ELF is data only. Synthetic call objects do not prove runtime policy.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert'),crypto=require('crypto');
const root=path.resolve(__dirname,'../..'),ev=path.join(root,'evidence/leica-moment-nezha28');
const scriptPath=path.join(__dirname,'observe_dsac_policy_trial.js'),source=fs.readFileSync(scriptPath,'utf8'),api=require(scriptPath);
const elf=fs.readFileSync(path.join(ev,'phone-integration/target-libcom.xiaomi.dsac.so')),sha=x=>crypto.createHash('sha256').update(x).digest('hex');
assert.equal(sha(elf),api.spec.sha256);
const phoff=Number(elf.readBigUInt64LE(32)),phsize=elf.readUInt16LE(54),phcount=elf.readUInt16LE(56),segments=[];
for(let i=0;i<phcount;i++){const p=phoff+i*phsize;if(elf.readUInt32LE(p)===1)segments.push({off:Number(elf.readBigUInt64LE(p+8)),va:Number(elf.readBigUInt64LE(p+16)),filesz:Number(elf.readBigUInt64LE(p+32)),memsz:Number(elf.readBigUInt64LE(p+40))});}
const image=Buffer.alloc(Math.max(...segments.map(s=>s.va+s.memsz)));for(const s of segments)elf.copy(image,s.va,s.off,s.off+s.filesz);
for(const e of api.spec.entries)assert.equal(image.subarray(e.va,e.va+16).toString('hex'),e.head);
const cases=[];function test(name,run){run();cases.push(name);}
function fixture(options={}){
 const moduleData=Buffer.from(image),heap=Buffer.alloc(0x4000),moduleBase=0x10000000n,heapBase=0x20000000n,hooks=[],sent=[],timers=[];
 let reads=0,heapFreed=false,watcherDetaches=0,hookDetaches=0;
 class Pointer{
  constructor(v){this.v=BigInt.asUintN(64,v instanceof Pointer?v.v:BigInt(v));}
  add(n){return new Pointer(this.v+BigInt(n));}sub(n){return new Pointer(this.v-new Pointer(n).v);}and(n){return new Pointer(this.v&new Pointer(n).v);}
  compare(n){const b=new Pointer(n).v;return this.v<b?-1:this.v>b?1:0;}equals(n){return this.compare(n)===0;}isNull(){return this.v===0n;}
  toString(){return '0x'+this.v.toString(16);}toUInt32(){return Number(this.v&0xffffffffn);}strip(){return this;}
  readU8(){return bytes(this,1).readUInt8();}readU16(){return bytes(this,2).readUInt16LE();}readU32(){return bytes(this,4).readUInt32LE();}
  readU64(){return bytes(this,8).readBigUInt64LE();}readPointer(){return new Pointer(this.readU64());}
  readByteArray(n){return Uint8Array.from(bytes(this,n)).buffer;}
 }
 const ptr=v=>new Pointer(v),untag=p=>p.v&0x00ffffffffffffffn,module={base:ptr(moduleBase),size:moduleData.length,path:api.spec.path,name:'libcom.xiaomi.dsac.so'};
 function bytes(p,n){reads++;const v=untag(p);if(v>=moduleBase&&v+BigInt(n)<=moduleBase+BigInt(moduleData.length))return moduleData.subarray(Number(v-moduleBase),Number(v-moduleBase)+n);if(!heapFreed&&v>=heapBase&&v+BigInt(n)<=heapBase+BigInt(heap.length))return heap.subarray(Number(v-heapBase),Number(v-heapBase)+n);throw new Error('invalid fixture read');}
 function range(p){const v=untag(p);if(v>=moduleBase&&v<moduleBase+BigInt(moduleData.length))return {base:ptr(moduleBase),size:moduleData.length,protection:options.noExecute?'r--':'r-x'};if(!heapFreed&&v>=heapBase&&v<heapBase+BigInt(heap.length))return {base:ptr(heapBase),size:heap.length,protection:'rw-'};return null;}
 const hp=x=>ptr(heapBase+BigInt(x)),tag=x=>ptr(0xb400000000000000n|hp(x).v),wu=(x,v)=>heap.writeUInt32LE(v,x),wp=(x,v)=>heap.writeBigUInt64LE(new Pointer(v).v,x);
 wu(0x200,9);heap[0x204]=1;heap[0x205]=1;wp(0x208,0x123456789abcdef0n);wp(0x218,0xdeadbeefn);wu(0x224,1);wu(0x228,0x8001);
 wu(0x300,0);wp(0x400,tag(0x600));wp(0x408,0xdeadbeefn);wp(0x6a8,0x1122334455667788n);wu(0x6c8,4);wu(0x1118,1);heap[0x110c]=1;
 if(options.mutate)options.mutate(moduleData);if(options.wrongPath)module.path='/odm/lib64/lib-unrelated.so';
 const context={Process:{arch:'arm64',pointerSize:8,findRangeByAddress:range,findModuleByAddress(p){const v=untag(p);return v>=moduleBase&&v<moduleBase+BigInt(moduleData.length)?module:null;},attachModuleObserver(callbacks){callbacks.onAdded(module);return {detach(){watcherDetaches++;}};}},ptr,Uint8Array,send:x=>sent.push(JSON.parse(JSON.stringify(x))),setTimeout:fn=>(timers.push(fn),timers.length),clearTimeout(){},Interceptor:{attach(p,callbacks){if(options.failAttachAt===hooks.length)throw new Error('partial install fixture');const h={p,callbacks,detach(){hookDetaches++;}};hooks.push(h);return h;}},rpc:{exports:{}}};
 vm.createContext(context);vm.runInContext(source,context,{filename:scriptPath});for(const fn of timers)fn();
 function enter(kind,args){const spec=api.spec.entries.find(e=>e.kind===kind),hook=hooks.find(h=>h.p.equals(moduleBase+BigInt(spec.va)));assert(hook);const call={threadId:7,returnAddress:ptr(moduleBase+0x100n)};hook.callbacks.onEnter.call(call,args);return ret=>hook.callbacks.onLeave.call(call,ptr(ret));}
 return {context,hooks,sent,ptr,hp,tag,wu,wp,heap,enter,reads:()=>reads,free:()=>{heapFreed=true;},watcherDetaches:()=>watcherDetaches,hookDetaches:()=>hookDetaches};
}
test('actual target identity and six whole entries install',()=>{const f=fixture();assert.equal(f.hooks.length,6);assert(f.sent.some(x=>x.event==='dsac-policy-original-ready'));});
test('SupportInfo fields are copied as actual raw values with no metadata dereference',()=>{const f=fixture(),leave=f.enter('mask',[f.tag(0x1000),f.tag(0x200)]);leave(0x4080);const row=f.sent.find(x=>x.event==='dsac-policy-original-return');assert.equal(row.support.sceneTypeU32,1);assert.equal(row.support.operationU32,0x8001);assert.equal(row.support.frameIdRawU64,'1311768467463790320');assert.equal(row.support.metadataAddress,'0xdeadbeef');assert.equal(row.maskU32,0x4080);});
test('original delay return and caller-owned policy after value are observed without writes',()=>{const f=fixture(),leave=f.enter('storageDelay',[f.hp(0x1000),f.hp(0x300)]);f.wu(0x300,5);leave(600000);const row=f.sent.find(x=>x.event==='dsac-policy-original-return');assert.equal(row.policyBeforeRawU32,0);assert.equal(row.policyAfterRawU32,5);assert.equal(row.delayReturnUnsigned,600000);});
test('Loading shared_ptr target and raw task/category are read at entry only',()=>{const f=fixture(),leave=f.enter('loading',[f.tag(0x1000),f.tag(0x400)]);const row=f.sent.find(x=>x.event==='dsac-policy-original-enter');assert.equal(row.task.taskIdRawU64,'1234605616436508552');assert.equal(row.task.storageCategoryRawU32,4);assert.equal(row.loadingState.cameraTopRawU8,1);const before=f.reads();f.free();leave(0);assert.equal(f.reads(),before);});
test('algoDelay observes true original bool and unsigned mask',()=>{const f=fixture(),leave=f.enter('algoDelay',[f.hp(0x1000),f.ptr(0xffffffff)]);leave(1);const row=f.sent.find(x=>x.event==='dsac-policy-original-return');assert.equal(row.maskU32,0xffffffff);assert.equal(row.originalBool,true);});
test('cancel is observation only and performs no private callback invocation',()=>{const f=fixture(),leave=f.enter('cancel',[f.hp(0x1000)]);leave(0);const row=f.sent.find(x=>x.event==='dsac-policy-original-return');assert.equal(row.kind,'cancel');assert.equal(row.returnChanged,false);assert.equal(row.schedulerChanged,false);});
test('timer records before state and original policy output',()=>{const f=fixture(),leave=f.enter('timer',[f.hp(0x1000),f.hp(0x300)]);f.wu(0x300,5);leave(0);const row=f.sent.find(x=>x.event==='dsac-policy-original-return');assert.equal(row.loadingState.delayStateRawU32,1);assert.equal(row.policyAfterRawU32,5);});
test('misaligned SupportInfo is rejected before native data reads',()=>{const f=fixture(),before=f.reads(),leave=f.enter('mask',[f.hp(0x1000),f.hp(0x201)]);assert.equal(f.reads(),before);leave(1);assert(f.sent.some(x=>x.event==='dsac-policy-observer-error'));});
test('claimed support span crossing readable range is rejected',()=>{const f=fixture(),before=f.reads(),leave=f.enter('mask',[f.hp(0x1000),f.hp(0x3ff0)]);assert.equal(f.reads(),before);leave(0);});
test('fixed16 detail cap preserves counters and does zero further native reads',()=>{const f=fixture();for(let i=0;i<16;i++)f.enter('mask',[f.hp(0x1000),f.hp(0x200)])(0);const before=f.reads();f.free();for(let i=0;i<4;i++)f.enter('mask',[f.hp(0x1000),f.ptr(1)])(0);assert.equal(f.reads(),before);const c=f.context.rpc.exports.stop().counts.entries.mask;assert.equal(c.calls,20);assert.equal(c.returns,20);assert.equal(c.details,16);assert.equal(c.readErrors,0);});
test('stop during outstanding policy call performs no native reads or detach',()=>{const f=fixture(),leave=f.enter('timer',[f.hp(0x1000),f.hp(0x300)]),before=f.reads();f.free();const result=f.context.rpc.exports.stop();leave(0);assert.equal(f.reads(),before);assert.equal(result.retainedListeners,6);assert.equal(result.detachRequested,0);assert.equal(f.hookDetaches(),0);assert.equal(f.watcherDetaches(),1);const second=f.context.rpc.exports.stop();assert.equal(second.counts.activeCalls,0);assert.equal(f.watcherDetaches(),1);});
test('wrong module path performs no identity work or attach',()=>{const f=fixture({wrongPath:true});assert.equal(f.hooks.length,0);assert.equal(f.reads(),0);});
test('wrong BuildID refuses all hooks',()=>{const f=fixture({mutate:b=>{const i=b.indexOf(Buffer.from(api.spec.buildId,'hex'));assert(i>0);b[i]^=1;}});assert.equal(f.hooks.length,0);});
test('changed head or non-executable span refuses all hooks',()=>{const f=fixture({mutate:b=>{b[api.spec.entries[5].va]^=1;}});assert.equal(f.hooks.length,0);assert.equal(fixture({noExecute:true}).hooks.length,0);});
test('partial installation retains listeners until provider restart',()=>{const f=fixture({failAttachAt:3});assert.equal(f.hooks.length,3);const result=f.context.rpc.exports.stop();assert.equal(result.retainedListeners,3);assert.equal(result.fullyDetached,false);assert.equal(f.hookDetaches(),0);});
test('source contains no replacement/writes/native calls or stop-time native memory work',()=>{assert.equal((source.match(/Interceptor\.attach\(/g)||[]).length,1);assert(!/new NativeFunction|NativeCallback|Interceptor\.replace|\.write(?:Pointer|U32|U64|ByteArray)|Memory\.(?:write|copy|patchCode)|ret\.replace/.test(source));assert(!source.includes('listener.detach('));const stop=source.slice(source.lastIndexOf('stop(){if(!state.stopped)'));assert(!/readPointer|readByteArray|findModule|findRange|buildId\(|send\(/.test(stop.slice(0,stop.indexOf('rpc.exports'))));});
const result={passed:true,hostOnly:true,nativeExecuted:false,phoneOperations:false,syntheticMetadataIsPipelineProof:false,observerSha256:sha(Buffer.from(source)),targetElfSha256:sha(elf),cases,actualRuntimePolicyProven:false};
fs.writeFileSync(path.join(ev,'dsac-policy-observer-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
