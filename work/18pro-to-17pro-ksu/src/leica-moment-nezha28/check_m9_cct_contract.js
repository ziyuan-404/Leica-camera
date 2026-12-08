'use strict';
// Host decode/bounds checks only. This does not execute native metadata getters or prove real values.
const assert=require('assert'),fs=require('fs'),path=require('path');
const api=require('./observe_m9_cct_contract_trial.js');
const cases=[];function test(name,f){f();cases.push(name);}
function fixture(bytes){
  const buffer=Buffer.from(bytes),reads={checks:0,bytes:0};
  const reader={key:p=>'0x'+p.toString(16),isNull:p=>p===0,add:(p,n)=>p+n,
    check(p,n){reads.checks++;if(p<1||p+n>buffer.length+1)throw new Error('unreadable');return p;},
    hex:(p,n)=>buffer.subarray(p-1,p-1+n).toString('hex'),u32:p=>(reads.bytes+=4,buffer.readUInt32LE(p-1)),i32:p=>(reads.bytes+=4,buffer.readInt32LE(p-1)),f32:p=>(reads.bytes+=4,buffer.readFloatLE(p-1))};
  return {reader,reads};
}
test('source/target AWB first16 semantics copied without conversion',()=>{const b=Buffer.alloc(16);[2.1,1,1.7].forEach((v,i)=>b.writeFloatLE(v,i*4));b.writeUInt32LE(5200,12);const f=fixture(b),r=api.decode(f.reader,[2153578497,0,0,0,16n,1],'oldAWB');assert.equal(r.qcomFirst16.cctRawU32At0c,5200);assert(r.qcomFirst16.allThreeGainsFinitePositive);assert.equal(r.availableBytes,16);});
test('old CCT typed int32 scalar and raw bits retained',()=>{const b=Buffer.alloc(4);b.writeInt32LE(5200);const f=fixture(b),r=api.decode(f.reader,[2147680262,0,1,0,1n,1],'oldAWBCCT');assert.equal(r.typedScalar,5200);assert.equal(r.typedScalarKind,'int32');assert.equal(r.rawU32,5200);});
test('float scalar is reported as float with no guessed uint conversion',()=>{const b=Buffer.alloc(4);b.writeFloatLE(5100);const f=fixture(b),r=api.decode(f.reader,[1,0,2,0,1n,1],'oldAWBCCT');assert.equal(r.typedScalar,5100);assert.equal(r.typedScalarKind,'float32');assert.notEqual(r.rawU32,5100);});
test('missing entry has no data dereference',()=>{const f=fixture(Buffer.alloc(0)),r=api.decode(f.reader,[0,0,6,0,0n,0],'realCCT');assert.equal(r.present,false);assert.equal(f.reads.checks,0);});
test('short AWB blob is recorded without overread',()=>{const f=fixture(Buffer.alloc(8)),r=api.decode(f.reader,[1,0,0,0,8n,1],'oldAWB');assert.equal(r.decodeSkipped,'short entry');assert.equal(f.reads.checks,0);});
test('oversize count and invalid type refused before data read',()=>{for(const [type,count] of [[0,1048577n],[7,16n]]){const f=fixture(Buffer.alloc(16));assert.throws(()=>api.decode(f.reader,[1,0,type,0,count,1],'oldAWB'),/bound/);assert.equal(f.reads.checks,0);}});
test('unreadable claimed AWB span refused',()=>{const f=fixture(Buffer.alloc(8));assert.throws(()=>api.decode(f.reader,[1,0,0,0,16n,1],'oldAWB'),/unreadable/);});
test('no physical CCT value or ID is synthesized',()=>{assert(api.names.every(x=>typeof x[1]==='string'));assert(!JSON.stringify(api.names).includes('5200'));assert.equal(api.names.length,3);});
const result={passed:true,hostOnly:true,androidNativeExecuted:false,metadataFakeUsedAsPipelineProof:false,cases};
fs.writeFileSync(path.resolve(__dirname,'../../evidence/leica-moment-nezha28/phone-integration/m9-cct-contract-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
