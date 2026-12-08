'use strict';
// Execute the actual reader against synthetic memory. This is reader/guard QA,
// not source algorithm, metadata or device-pipeline validation.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(__dirname+'/observe_dips_planes_trial.js','utf8');
function fixture(){
 const base=0x100000n,bytes=Buffer.alloc(0x20000),events=[];let reads=0;
 class P{
  constructor(value){this.v=value instanceof P?value.v:BigInt(value);}
  add(n){return new P(this.v+BigInt(n));}sub(n){return new P(this.v-new P(n).v);}compare(n){return this.v===new P(n).v?0:this.v>new P(n).v?1:-1;}
  isNull(){return this.v===0n;}equals(n){return this.v===new P(n).v;}toString(){return '0x'+this.v.toString(16);}
  index(n){const offset=Number(this.v-base);assert(offset>=0&&offset+n<=bytes.length);return offset;}
  readU32(){return bytes.readUInt32LE(this.index(4));}readS32(){return bytes.readInt32LE(this.index(4));}
  readU64(){return bytes.readBigUInt64LE(this.index(8));}readPointer(){return new P(this.readU64());}
  readByteArray(n){reads++;const i=this.index(n);return Uint8Array.from(bytes.subarray(i,i+n)).buffer;}
 }
 const p=n=>new P(n),at=offset=>p(base+BigInt(offset));
 function u32(offset,value){bytes.writeUInt32LE(value,offset);}function pointer(offset,value){bytes.writeBigUInt64LE(p(value).v,offset);}
 for(const [map,node,image] of [[0x100,0x1000,0x2000],[0x118,0x1100,0x2200]]){
  pointer(map,at(node));pointer(map+8,at(node));pointer(map+16,1);pointer(node+16,at(map+8));pointer(node+0x28,at(image));pointer(node+0x30,at(image+0x110));
  for(const [off,value] of [[0,35],[4,8],[8,8],[0x38,8],[0x3c,8],[0x70,2],[0x74,10],[0x78,11]])u32(image+off,value);
  pointer(image+0x80,at(image===0x2000?0x8000:0xa000));pointer(image+0x88,at(image===0x2000?0x9000:0xb000));
 }
 u32(0x404,8);u32(0x408,8);u32(0x40c,8);u32(0x410,1);
 for(const [off,value] of [[0,at(0x8000)],[8,at(0x9000)],[0x18,at(0xa000)],[0x20,at(0xb000)]])pointer(0x500+off,value);
 for(const [off,value] of [[0x10,10],[0x14,11],[0x28,10],[0x2c,11]])u32(0x500+off,value);
 bytes.fill(64,0x8000,0x8040);bytes.fill(128,0x9000,0x9020);bytes.fill(80,0xa000,0xa040);bytes.fill(144,0xb000,0xb020);
 const context={Process:{findRangeByAddress(address){return address.compare(at(0))>=0&&address.compare(at(bytes.length))<0?{base:at(0),size:bytes.length,protection:'rw-'}:null;}},ptr:p,send:event=>events.push(event),rpc:{},Uint8Array,BigInt};
 vm.createContext(context);vm.runInContext(source,context);
 const api=context.nezha28DipsPlaneObserver;
 function begin(){const v1=api.enter('legendST-process-v1',[at(0),at(0x100)],7);assert(v1);const init=api.enter('DIPS-Init',[at(0x700),at(0x400)],7);assert(init);api.leave('DIPS-Init',init,0);return v1;}
 return {api,events,at,u32,pointer,begin,get reads(){return reads;},stop:()=>context.rpc.exports.stop()};
}
const f=fixture(),v1=f.begin(),run=f.api.enter('DIPS-Run',[f.at(0x700),f.at(0x500)],7);assert(run);assert.strictEqual(run.input.Y.mean,64);assert.strictEqual(run.input.chromaByte0.mean,128);
f.api.leave('DIPS-Run',run,0);f.api.leave('legendST-process-v1',v1,0);const after=f.events.find(e=>e.event==='dips-plane-after');assert(after);assert.strictEqual(after.output.Y.mean,80);assert.strictEqual(after.output.chromaByte1.mean,144);assert.strictEqual(after.deltaYMean,16);assert.strictEqual(f.api.snapshot().pendingFrames,0);
const second=f.begin(),r2=f.api.enter('DIPS-Run',[f.at(0x700),f.at(0x500)],7);assert(r2);f.api.leave('DIPS-Run',r2,0);f.api.leave('legendST-process-v1',second,0);assert.strictEqual(f.api.enter('legendST-process-v1',[f.at(0),f.at(0x100)],7),null);assert.strictEqual(f.api.snapshot().completed,2);assert(f.stop().stopped);
const mismatch=fixture();mismatch.begin();mismatch.u32(0x510,99);assert.strictEqual(mismatch.api.enter('DIPS-Run',[mismatch.at(0x700),mismatch.at(0x500)],7),null);assert.strictEqual(mismatch.reads,0);assert.strictEqual(mismatch.api.snapshot().errors,1);
const overrun=fixture();overrun.pointer(0x2080,overrun.at(0x1fff0));overrun.pointer(0x500,overrun.at(0x1fff0));overrun.begin();assert.strictEqual(overrun.api.enter('DIPS-Run',[overrun.at(0x700),overrun.at(0x500)],7),null);assert.strictEqual(overrun.reads,0);
const unknown=fixture();unknown.u32(0x2000,54);unknown.begin();assert.strictEqual(unknown.api.enter('DIPS-Run',[unknown.at(0x700),unknown.at(0x500)],7),null);assert.strictEqual(unknown.reads,0);
const failed=fixture();failed.begin();const r3=failed.api.enter('DIPS-Run',[failed.at(0x700),failed.at(0x500)],7);failed.api.leave('DIPS-Run',r3,-1);assert(!failed.events.some(e=>e.event==='dips-plane-after'));assert.strictEqual(failed.api.snapshot().completed,0);
console.log(JSON.stringify({passed:true,actualReaderExecuted:true,cases:6,algorithmOrDevicePipelineValidated:false}));
