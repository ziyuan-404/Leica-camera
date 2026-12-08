'use strict';
// Host-only lifecycle/ABI mocks; no Android ELF executes and no phone is accessed.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert'),crypto=require('crypto');
const filename=path.join(__dirname,'probe_lens_contract_source_modes_v73.js'),source=fs.readFileSync(filename,'utf8'),api=require(filename),spec=api.spec;
const root=path.resolve(__dirname,'../..'),P=path.join(root,'evidence/leica-moment-nezha28/phone-integration');
function fixture(options={}){
 const definitions={},heap=[],sent=[],native=[];let next=0x300000000n,reads=0;
 for(const [key,index] of [['core',0],['iq',1]]){
  const b=fs.readFileSync(path.join(P,'target-'+spec[key].name)),base=0x100000000n+BigInt(index)*0x100000000n,segments=[];
  const off=Number(b.readBigUInt64LE(32)),sz=b.readUInt16LE(54),n=b.readUInt16LE(56);
  for(let i=0;i<n;i++){const p=off+i*sz;if(b.readUInt32LE(p)===1)segments.push({off:Number(b.readBigUInt64LE(p+8)),va:Number(b.readBigUInt64LE(p+16)),file:Number(b.readBigUInt64LE(p+32)),size:Number(b.readBigUInt64LE(p+40)),flags:b.readUInt32LE(p+4)});}
  definitions[key]={b,base,segments,size:Math.max(...segments.map(s=>s.va+s.size)),path:spec[key].path,name:spec[key].name};
 }
 class Pointer{
  constructor(v){this.v=BigInt.asUintN(64,v instanceof Pointer?v.v:BigInt(v));}add(n){return new Pointer(this.v+BigInt(n));}sub(n){return new Pointer(this.v-new Pointer(n).v);}and(n){return new Pointer(this.v&new Pointer(n).v);}strip(){return this;}
  compare(n){const v=new Pointer(n).v;return this.v<v?-1:this.v>v?1:0;}equals(n){return this.compare(n)===0;}isNull(){return this.v===0n;}toString(){return '0x'+this.v.toString(16);}
  readU8(){return bytes(this,1).readUInt8();}readU16(){return bytes(this,2).readUInt16LE();}readU32(){return bytes(this,4).readUInt32LE();}readU64(){return bytes(this,8).readBigUInt64LE();}readPointer(){return new Pointer(this.readU64());}
  readByteArray(n){return Uint8Array.from(bytes(this,n)).buffer;}readUtf8String(n){let b=bytes(this,n===undefined?block(this).length-Number(this.v-block(this).address):n);if(n===undefined)b=b.subarray(0,b.indexOf(0)>=0?b.indexOf(0):b.length);if(n!==undefined&&b.includes(0))throw new Error('Frida exact-length NUL rejection');return b.toString('utf8');}
  writeU32(v){bytes(this,4).writeUInt32LE(v);return this;}
 }
 const ptr=v=>new Pointer(v);
 function block(p){return heap.find(x=>p.v>=x.address&&p.v<x.address+BigInt(x.length));}
 function bytes(p,n){reads++;for(const m of Object.values(definitions)){const va=Number(p.v-m.base);const s=m.segments.find(s=>va>=s.va&&va+n<=s.va+s.size);if(s){const delta=va-s.va;if(delta+n>s.file)return Buffer.alloc(n);return m.b.subarray(s.off+delta,s.off+delta+n);}}
  const h=block(p);if(h&&p.v+BigInt(n)<=h.address+BigInt(h.length))return h.data.subarray(Number(p.v-h.address),Number(p.v-h.address)+n);throw new Error('Invalid host read '+p+' '+n);}
 function alloc(n){const address=next;next+=BigInt((n+15)&~15);const item={address,length:n,data:Buffer.alloc(n)};heap.push(item);return ptr(address);}
 function range(p){for(const m of Object.values(definitions)){const va=Number(p.v-m.base),s=m.segments.find(s=>va>=s.va&&va<s.va+s.size);if(s)return {base:ptr(m.base+BigInt(s.va)),size:s.size,protection:(s.flags&4?'r':'-')+(s.flags&2?'w':'-')+(s.flags&1?'x':'-')};}const h=block(p);return h?{base:ptr(h.address),size:h.length,protection:'rw-'}:null;}
 const modules={};for(const [key,m] of Object.entries(definitions)){modules[key]={base:ptr(m.base),path:options.badPath&&key==='iq'?'/wrong.so':m.path,name:m.name,size:m.size,getExportByName(name){const row=spec.exports.find(x=>'_ZN4CamX17TuningDataManager'+x[0]===name);if(!row)throw new Error('Unknown export');return ptr(m.base+BigInt(row[1]));}};}
 if(options.badHead){const m=definitions.core,s=m.segments.find(s=>spec.exports[1][1]>=s.va&&spec.exports[1][1]<s.va+s.file);m.b=Buffer.from(m.b);m.b[s.off+spec.exports[1][1]-s.va]^=1;}
 const callocAddress=ptr(0x7fff0001n),trees=new Map();
 function NativeFunction(address,ret,types){return (...args)=>{
  native.push({address:address.toString(),ret,types:[...types]});
  if(address.equals(callocAddress))return alloc(Number(args[0])*Number(args[1]));
  const row=spec.exports.find(x=>address.equals(modules.core.base.add(x[1])));
  if(row){assert.deepStrictEqual([...types],row[4]);const suffix=row[0];if(suffix==='C2Ev')return;
   if(suffix.startsWith('10Initialize'))return options.initFailure?-1:0;
   if(suffix.startsWith('17Load'))return options.loadFailure?-1:0;
   if(suffix.startsWith('19Create'))return options.parseFailure?-1:0;
   if(suffix.startsWith('12Get')){const key=args[0].toString();if(!trees.has(key)){const tree=alloc(0xe00);bytes(tree.add(0x18),1)[0]=1;trees.set(key,tree);}return trees.get(key);}
  }
  if(spec.queries.some(([key,va])=>address.equals(modules[key].base.add(va)))){
   assert.deepStrictEqual([...types],['pointer','pointer','pointer','uint','pointer']);assert.strictEqual(args[3],8);
   if(!args[4].isNull()){if(options.mismatchQuery){const h=block(args[4]);assert(h);heap.splice(heap.indexOf(h),1);return alloc(0xc0);}return args[4];}if(options.nullQuery)return ptr(0);const name=args[1].readUtf8String(),result=alloc(0xc0);bytes(result,8).writeBigUInt64LE((options.badType?ptr(0xdead):modules.core.base.add(spec.expectedVtables[name])).v);bytes(result.add(0x68),4).writeUInt32LE(0xa55a1234);return result;
  }throw new Error('Unexpected native operation '+address);
 };}
 const context={Process:{arch:'arm64',pointerSize:8,getModuleByName(name){const m=Object.values(modules).find(m=>m.name===name);assert(m);return m;},findModuleByAddress(p){return Object.values(modules).find(m=>p.v>=m.base.v&&p.v<m.base.v+BigInt(m.size))||null;},findRangeByAddress:range},Module:{getGlobalExportByName(name){assert.strictEqual(name,'calloc');return callocAddress;}},NativeFunction,Memory:{alloc,allocUtf8String(s){const b=Buffer.from(s+'\0'),p=alloc(b.length);b.copy(bytes(p,b.length));return p;}},ptr,Uint8Array,send:x=>sent.push(JSON.parse(JSON.stringify(x))),rpc:{exports:{}}};
 vm.createContext(context);vm.runInContext(source,context,{filename});return {context,sent,native,get reads(){return reads;}};
}
let cases=0;function test(f){f();cases++;}
test(()=>{assert.deepStrictEqual(spec.names,['cv122_ipe_v2']);assert.deepStrictEqual(spec.lenses.map(l=>l.sensorModes),[[1,4],[1,4,15]]);assert.strictEqual(spec.contexts.length,2);assert.deepStrictEqual(api.modes(8,spec.contexts[0],spec.lenses[1],4),[[0,0],[1,4],[2,0],[3,8],[4,7],[5,0],[6,0],[7,0]]);});
test(()=>{assert.deepStrictEqual(api.modes(7,spec.contexts[1],spec.lenses[1],15),[[0,0],[1,15],[2,0],[3,7],[4,0],[5,0],[6,0],[7,0]]);assert.throws(()=>api.modes(0,spec.contexts[0],spec.lenses[0],1));assert.throws(()=>api.modes(7,{}));assert.throws(()=>api.modes(7,spec.contexts[0],spec.lenses[0],15));assert.throws(()=>api.modes(7,spec.contexts[0],{},1));});
test(()=>{const f=fixture();assert.strictEqual(f.native.length,0);const load=f.context.rpc.exports.load();assert.strictEqual(load.queries,20);const q=f.sent.filter(x=>x.event==='original-lens-tone-module');assert.strictEqual(q.length,20);assert(q.every(x=>x.crossLibraryMatch&&x.expectedVtableMatches&&x.moduleId===0xa55a1234));assert.deepStrictEqual(q.map(x=>[x.lens,x.sensorMode,x.profile,x.modes]),spec.lenses.flatMap(l=>l.sensorModes.flatMap(m=>[7,8].flatMap(p=>spec.contexts.map(c=>[l.lens,m,p,api.modes(p,c,l,m)])))));const before=f.native.length,reads=f.reads,s=f.context.rpc.exports.stop();assert.strictEqual(s.retainedManagers.length,2);assert.strictEqual(s.managersDestroyed,false);assert.strictEqual(s.stopNativeCalls,false);assert.strictEqual(f.native.length,before);assert.strictEqual(f.reads,reads);assert.strictEqual(s.release,'owned-provider-restart');});
test(()=>{const f=fixture();f.context.rpc.exports.load();const before=f.native.length;f.context.rpc.exports.load();assert.strictEqual(f.native.length,before);f.context.rpc.exports.stop();f.context.rpc.exports.load();assert.strictEqual(f.native.length,before);});
test(()=>{const f=fixture({badPath:true});assert.throws(()=>f.context.rpc.exports.load(),/identity/);assert.strictEqual(f.native.length,0);});
test(()=>{const f=fixture({badHead:true});assert.throws(()=>f.context.rpc.exports.load(),/export\/head/);assert.strictEqual(f.native.length,0);});
for(const opt of ['initFailure','loadFailure','parseFailure'])test(()=>{const f=fixture({[opt]:true});const load=f.context.rpc.exports.load();assert.strictEqual(load.errors.length,2);const before=f.native.length,reads=f.reads,s=f.context.rpc.exports.stop();assert.strictEqual(s.retainedManagers.length,2);assert(s.retainedManagers.every(x=>x.error));assert.strictEqual(f.native.length,before);assert.strictEqual(f.reads,reads);});
test(()=>{const f=fixture({nullQuery:true});f.context.rpc.exports.load();const s=f.context.rpc.exports.stop();assert.strictEqual(s.queries,20);assert(s.results.every(x=>x.module==='0x0'&&!x.crossLibraryMatch));});
test(()=>{const f=fixture({mismatchQuery:true});f.context.rpc.exports.load();const s=f.context.rpc.exports.stop();assert.strictEqual(s.queries,20);assert.strictEqual(s.errors.length,0);assert(s.results.every(x=>!x.crossLibraryMatch&&x.secondModule!==x.module&&x.header68===undefined&&x.vtable===undefined));});
test(()=>{const f=fixture({badType:true});f.context.rpc.exports.load();const s=f.context.rpc.exports.stop();assert.strictEqual(s.queries,20);assert(s.results.every(x=>x.crossLibraryMatch&&!x.expectedVtableMatches&&x.header68===undefined&&x.moduleId===undefined));});
test(()=>{assert(!/Interceptor|\.replace\(|D2Ev|\bfree\b/.test(source));const stop=source.split('rpc.exports={load,stop()')[1].split('send({event:')[0];assert(!/NativeFunction|\.read|\bfunctions\[|\.detach\(/.test(stop));});
const result={passed:true,hostOnly:true,androidElfExecuted:false,phoneAccess:false,cases,sourceSha256:crypto.createHash('sha256').update(source).digest('hex'),queries:20,typedGetterCalls:40,noNativeCallsBeforeExplicitLoad:true,stopCacheOnly:true,partialOwnersRetained:true,requiresOwnedRestartBeforeScriptUnload:true,limitations:['Synthetic tree inventory is empty; actual source profile nodes and module existence require native execution.','No target sensor/tree matching or routing is tested.']};
fs.writeFileSync(path.join(P,'lens_contract-source-modes-v73-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
