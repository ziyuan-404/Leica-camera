// Public packet isolation check; does not call camera/native functions.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const heap=Buffer.alloc(65536);let next=16;
class P{
 constructor(n){this.n=n;}
 add(n){return new P(this.n+n);}isNull(){return this.n===0;}
 readPointer(){return new P(Number(heap.readBigUInt64LE(this.n)));}
 writePointer(p){heap.writeBigUInt64LE(BigInt(p.n),this.n);}
 readU32(){return heap.readUInt32LE(this.n);}writeU32(n){heap.writeUInt32LE(n,this.n);}
 readU64(){return heap.readBigUInt64LE(this.n);}
 writeByteArray(a){Buffer.from(a).copy(heap,this.n);}
}
const Memory={alloc(n){assert(next+n<heap.length);const p=new P(next);next+=n;return p;},copy(to,from,n){heap.copy(heap,to.n,from.n,from.n+n);}};
const source=fs.readFileSync(__dirname+'/original_awb_frames_trial.js','utf8');
const context={Memory,Uint8Array,Error,ptr:n=>new P(n)};vm.createContext(context);
vm.runInContext(source.slice(source.indexOf('function frameAlloc'),source.indexOf('rpc.exports=')),context);
const a=context.frameAlloc;
function packet(type,size,data){const r=a(16);r.writePointer(data);r.add(8).writeU32(size);r.add(12).writeU32(type);return r;}
const info=a(16);info.add(4).writeU32(2);
const request=a(8);request.writeU32(849);
const child=a(24),value=a(4);value.writeU32(123);child.writePointer(value);child.add(8).writeU32(4);child.add(16).writeU32(7);
const oem=a(16);oem.writePointer(child);oem.add(8).writeU32(1);
const rows=a(48),list=a(16);list.writePointer(rows);list.add(8).writeU32(3);
[packet(16,16,info),packet(26,8,request),packet(40,16,oem)].forEach((r,i)=>Memory.copy(rows.add(16*i),r,16));
const end=next,before=Buffer.from(heap.subarray(0,end)),id=context.frameIdentity(list,false);
assert.equal(id.camera,2);assert.equal(id.request,'849');
for(const module of [163,167,256]){
 const owners=[],copy=context.frameSetList(list,id,module,owners),copied=context.frameRows(copy);
 const header=copied[2].data,extra=header.readPointer().add(24);
 assert.equal(header.add(8).readU32(),2);assert.equal(extra.add(16).readU32(),23);
 assert.equal(extra.add(8).readU32(),4);assert.equal(extra.readPointer().readU32(),module===256?1:0);
 assert(heap.subarray(0,end).equals(before));assert(owners.length===5);
}
assert.strictEqual(context.frameSetList(list,id,null,[]),list);
child.add(16).writeU32(23);assert.throws(()=>context.frameSetList(list,id,256,[]),/unexpectedly contains/);
list.add(8).writeU32(65);assert.throws(()=>context.frameRows(list),/count/);
const evidence=__dirname+'/../../evidence/leica-moment-nezha28/resume-20261009/awb-get-contract-device2/messages.jsonl';
const queries=fs.readFileSync(evidence,'utf8').trim().split('\n').map(x=>JSON.parse(x).payload).filter(x=>x&&x.kind==='get');
assert.equal(queries.length,6);
for(const fixture of queries){
 const request=a(40),inputs=a(fixture.inputs.count*16),outputs=a(13*24);
 request.writeU32(fixture.queryType);request.add(8).writePointer(inputs);request.add(16).writeU32(fixture.inputs.count);request.add(24).writePointer(outputs);request.add(32).writeU32(13);
 for(const [records,base,stride] of [[fixture.inputs.rows,inputs,16],[fixture.outputsBefore.rows,outputs,24]])records.forEach((r,i)=>{
  const row=base.add(i*stride),data=r.size?a(r.size):new P(0);if(r.head)data.writeByteArray(Buffer.from(r.head,'hex'));
  row.writePointer(data);row.add(8).writeU32(r.size);row.add(stride===16?12:16).writeU32(r.type);
 });
 const limit=next,saved=Buffer.from(heap.subarray(0,limit)),copy=context.frameGetList(request);
 assert.equal(copy.query,fixture.queryType);assert.notEqual(copy.list.add(24).readPointer().n,outputs.n);
 for(let i=0;i<13;i++){const row=copy.list.add(24).readPointer().add(i*24);if(row.add(16).readU32()!==0xffffffff){assert.notEqual(row.readPointer().n,outputs.add(i*24).readPointer().n);row.readPointer().writeU32(42);}}
 assert(heap.subarray(0,limit).equals(saved));
 request.writeU32(255);assert.throws(()=>context.frameGetList(request),/Unverified/);
}
console.log(JSON.stringify({passed:true,officialModeCases:3,originalPacketUnchanged:true,duplicateAndOverflowRejected:true,nativeCalls:0,realGetQueryFixtures:queries.length}));
