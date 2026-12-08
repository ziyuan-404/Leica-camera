'use strict';
// Host-only: maps original ELF bytes as data and runs observer callbacks on synthetic layouts.
// Does not execute any Android ELF, access ADB, or validate a real capture.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert'),crypto=require('crypto');
const root=path.resolve(__dirname,'../..'),ev=path.join(root,'evidence/leica-moment-nezha28');
const scriptPath=path.join(__dirname,'observe_chi_jpeg_property_trial.js'),elfPath=path.join(ev,'phone-integration/target-camera.qcom.core.so');
const source=fs.readFileSync(scriptPath,'utf8'),elf=fs.readFileSync(elfPath),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
assert.equal(sha(elf),'07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a');
const phoff=Number(elf.readBigUInt64LE(32)),phsize=elf.readUInt16LE(54),phcount=elf.readUInt16LE(56),segments=[];
for(let i=0;i<phcount;i++){const p=phoff+i*phsize;if(elf.readUInt32LE(p)===1)segments.push({off:Number(elf.readBigUInt64LE(p+8)),va:Number(elf.readBigUInt64LE(p+16)),filesz:Number(elf.readBigUInt64LE(p+32)),memsz:Number(elf.readBigUInt64LE(p+40))});}
const image=Buffer.alloc(Math.max(...segments.map(s=>s.va+s.memsz)));for(const s of segments)elf.copy(image,s.va,s.off,s.off+s.filesz);
const expectedGuards=[
  [0x395530,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],[0x39c7f0,'5f2403d5611200b43f2303d5fd7bbca9'],
  [0x398454,'3c1e198b3913039b800740fd201700fd985340b9381b00b9'],[0x39850c,'9f6100711022cc1a0802090a2c6a34b8'],
  [0x398544,'4fab4994261340f9c400148b800400f9'],[0x39c890,'006878f8e1031f2ae2031faae3031f2ae49a4994c01240f9']
];
for(const [va,hex] of expectedGuards)assert.equal(image.subarray(va,va+hex.length/2).toString('hex'),hex);
assert.equal((source.match(/Interceptor\.attach\(/g)||[]).length,2);
assert(!/NativeFunction|Memory\.write|writePointer|replace\(/.test(source));
function fixture(mutate){
  const moduleData=Buffer.from(image),heap=Buffer.alloc(0x4000),moduleBase=0x10000000n,heapBase=0x20000000n;
  const hooks=[],sent=[],timers=[];let reads=0,heapFreed=false;
  class Pointer{
    constructor(value){this.v=BigInt.asUintN(64,value instanceof Pointer?value.v:BigInt(value));}
    add(n){return new Pointer(this.v+BigInt(n));}sub(n){return new Pointer(this.v-new Pointer(n).v);}and(n){return new Pointer(this.v&new Pointer(n).v);}
    compare(n){const b=new Pointer(n).v;return this.v<b?-1:this.v>b?1:0;}equals(n){return this.compare(n)===0;}isNull(){return this.v===0n;}strip(){return this;}
    toString(){return '0x'+this.v.toString(16);}readU8(){return bytes(this,1).readUInt8();}readU16(){return bytes(this,2).readUInt16LE();}
    readU32(){return bytes(this,4).readUInt32LE();}readU64(){return bytes(this,8).readBigUInt64LE();}readPointer(){return new Pointer(this.readU64());}
    readByteArray(n){const b=bytes(this,n);return Uint8Array.from(b).buffer;}
  }
  const ptr=v=>new Pointer(v),module={base:ptr(moduleBase),path:'/odm/lib64/hw/camera.qcom.core.so',name:'camera.qcom.core.so'};
  function bytes(p,n){reads++;const value=p.v;if(value>=moduleBase&&value+BigInt(n)<=moduleBase+BigInt(moduleData.length))return moduleData.subarray(Number(value-moduleBase),Number(value-moduleBase)+n);if(!heapFreed&&value>=heapBase&&value+BigInt(n)<=heapBase+BigInt(heap.length))return heap.subarray(Number(value-heapBase),Number(value-heapBase)+n);throw new Error('fixture invalid read '+p);}
  function range(p){if(p.v>=moduleBase&&p.v<moduleBase+BigInt(moduleData.length))return {base:ptr(moduleBase),size:moduleData.length,protection:'r-x'};if(!heapFreed&&p.v>=heapBase&&p.v<heapBase+BigInt(heap.length))return {base:ptr(heapBase),size:heap.length,protection:'rw-'};return null;}
  function hp(offset){return ptr(heapBase+BigInt(offset));}function tagged(offset){return ptr(0xb400000000000000n|hp(offset).v);}
  function wp(offset,value){heap.writeBigUInt64LE(new Pointer(value).v,offset);}function wu(offset,value){heap.writeUInt32LE(value,offset);}
  Buffer.from('JPEG1-fixture\0').copy(heap,0x100);
  wu(0x204,2);wp(0x208,tagged(0x300));wu(0x308,65537);wu(0x30c,0); // excluded JPEG0
  wp(0x380,tagged(0x500));wu(0x388,65537);wu(0x38c,1);wu(0x3d0,1);
  wu(0x500,1);wp(0x508,tagged(0x600));Buffer.from('JPEG\0').copy(heap,0x600);
  wu(0x700,2);wp(0x708,tagged(0x800));wu(0x828,65537);wu(0x82c,0);
  wu(0x870,1);wp(0x878,tagged(0xa00));wu(0x880,65537);wu(0x884,1);
  wu(0xa00,1);wp(0xa08,tagged(0xb00));Buffer.from('JPEG\0').copy(heap,0xb00);
  if(mutate)mutate(moduleData);
  const context={Process:{arch:'arm64',pointerSize:8,findRangeByAddress:range,findModuleByAddress(p){return p.v>=moduleBase&&p.v<moduleBase+BigInt(moduleData.length)?module:null;},attachModuleObserver(callbacks){callbacks.onAdded(module);return {detach(){}};}},ptr,Uint8Array,send:x=>sent.push(JSON.parse(JSON.stringify(x))),setTimeout:fn=>(timers.push(fn),timers.length),clearTimeout(){},Interceptor:{attach(p,callbacks){const h={p,callbacks,detached:false,detach(){this.detached=true;}};hooks.push(h);return h;}},rpc:{exports:{}}};
  vm.createContext(context);vm.runInContext(source,context,{filename:scriptPath});for(const t of timers)t();
  return {hooks,sent,hp,tagged,wp,wu,heap,context,getReads:()=>reads,freeHeap:()=>{heapFreed=true;},callCreate(){const h=hooks.find(h=>h.p.equals(moduleBase+0x395530n)),call={threadId:7,returnAddress:ptr(moduleBase+0x100n)};h.callbacks.onEnter.call(call,[ptr(0),hp(0x100),tagged(0x200)]);h.callbacks.onLeave.call(call,tagged(0x700));},enterDestroy(){const h=hooks.find(h=>h.p.equals(moduleBase+0x39c7f0n)),call={threadId:8,returnAddress:ptr(moduleBase+0x200n)};h.callbacks.onEnter.call(call,[ptr(0),tagged(0x700)]);return ()=>h.callbacks.onLeave.call(call);}};
}
const good=fixture();assert.equal(good.hooks.length,2);assert(good.sent.find(x=>x.event==='chi-jpeg-property-observer-ready'));
good.callCreate();const created=good.sent.find(x=>x.event==='chi-jpeg-property-created');assert.equal(created.created.jpegNodes.length,1);assert.equal(created.created.jpegNodes[0].index,1);assert.equal(created.created.jpegNodes[0].properties[0].valueText,'JPEG');assert.equal(created.ownership[0].properties[0].valuePointerDistinct,true);assert.equal(created.ownership[0].properties[0].valueBytesEqual,true);
let leave=good.enterDestroy();assert.equal(good.sent.find(x=>x.event==='chi-jpeg-property-destroy-enter').comparison.changed,false);const before=good.getReads();good.freeHeap();leave();assert.equal(good.getReads(),before);assert.equal(good.context.rpc.exports.stop().unreturnedDescriptors.length,0);
const corrupted=fixture();corrupted.callCreate();corrupted.wp(0xa08,corrupted.tagged(0xb01));leave=corrupted.enterDestroy();const bad=corrupted.sent.find(x=>x.event==='chi-jpeg-property-destroy-enter');assert(bad.current.jpegNodes[0].properties[0].readError.includes('misaligned'));assert(bad.comparison.changes.includes('node[0].property[0].valuePointer'));assert(bad.comparison.changed);leave();
const numeric=fixture();numeric.wu(0x500,6);numeric.wu(0xa00,6);Buffer.from('123456789\0').copy(numeric.heap,0xb00);numeric.callCreate();const small=numeric.sent.find(x=>x.event==='chi-jpeg-property-created').created.jpegNodes[0].properties[0];assert.equal(small.valueHex,'31323334');assert.equal(small.terminated,false);assert.equal(small.readBound,4);
const refused=fixture(b=>{b[0x398454]^=1;});assert.equal(refused.hooks.length,0);assert(refused.sent.find(x=>x.event==='chi-jpeg-property-observer-error').error.includes('Core code guard'));
const wrongId=fixture(b=>{const i=b.indexOf(Buffer.from('e5af556a7bfd9e1adea21efef7ac64df','hex'));assert(i>0);b[i]^=1;});assert.equal(wrongId.hooks.length,0);assert(wrongId.sent.find(x=>x.event==='chi-jpeg-property-observer-error').error.includes('Build ID'));
const bounded=fixture();bounded.wu(0x204,129);bounded.wu(0x700,129);bounded.callCreate();assert(!bounded.sent.find(x=>x.event==='chi-jpeg-property-created'));assert(bounded.context.rpc.exports.stop().counts.errors>=2);
const result={passed:true,hostOnly:true,androidElfExecuted:false,adbUsed:false,observerSha256:sha(Buffer.from(source)),coreSha256:sha(elf),elfCodeGuards:expectedGuards.length,cases:['two guarded function entries only','exact ELF guard bytes','JPEG1 filtering and raw/internal layout','tagged heap pointers','separate owned value pointer with matching bytes','unchanged create/destroy comparison','no native read after destroy returns','misaligned value captured without dereference','numeric4 bounded read','changed code refuses all hooks','wrong Build ID refuses all hooks','excess node count bounded'],captureValidated:false};
fs.writeFileSync(path.join(ev,'chi-jpeg-property-observer-checks.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
