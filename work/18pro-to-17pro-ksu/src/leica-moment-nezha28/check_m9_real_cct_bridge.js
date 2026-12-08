'use strict';
// Host control-flow/bounds check only, not native metadata or original producer proof.
const assert=require('assert'),fs=require('fs'),vm=require('vm'),path=require('path');
const candidate=require('./bridge_m9_real_cct_trial.js').candidate;
function reading(cct){return {metadata:'0x4000',owner:'0x5000',values:[{kind:'realCCT',present:false,type:6,count:0},{kind:'oldAWBCCT',present:true,type:1,count:1,typedScalarKind:'int32',typedScalar:cct,rawU32:cct},{kind:'oldAWB',present:true,type:0,availableBytes:888,qcomFirst16:{allThreeGainsFinitePositive:true,cctRawU32At0c:cct}}]};}
for(const cct of [4001,6061,7100])assert.equal(candidate(reading(cct)),cct);
for(const change of [x=>x.values[0].present=true,x=>x.values[1].type=2,x=>x.values[1].count=2,x=>x.values[1].typedScalar=0,x=>x.values[2].availableBytes=8,x=>x.values[2].qcomFirst16.allThreeGainsFinitePositive=false,x=>x.values[2].qcomFirst16.cctRawU32At0c++]){const x=reading(6061);change(x);assert.throws(()=>candidate(x));}
let memory=0,reads=0,writes=0,nextCct=4001;const logs=[];
class Pointer{constructor(n){this.n=BigInt(n);}and(p){return new Pointer(this.n&p.n);}add(n){return new Pointer(this.n+BigInt(n));}sub(p){return new Pointer(this.n-p.n);}compare(p){return this.n<p.n?-1:this.n>p.n?1:0;}isNull(){return this.n===0n;}readU32(){return memory;}writeU32(v){writes++;memory=v;}}
const context={Process:{arch:'arm64',pointerSize:8,findRangeByAddress(){return {base:new Pointer(0x1000),size:4096,protection:'rw-'};}},ptr:n=>new Pointer(n),send:x=>logs.push(x),rpc:{exports:{}},nezha28CCTContractObserver:{readForCompatibility(pair,c){reads++;assert.equal(pair,'live-pair');assert.equal(c.callerOffset,0x9810);return reading(nextCct++);}}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'bridge_m9_real_cct_trial.js'),'utf8'),context);
const bridge=context.nezha28CCTCompatibilityBridge,output=new Pointer(0x1100),c={kind:'cct',callerOffset:0x9810,helperThis:'owned-source-helper',thread:1};
function ret(status){return {toInt32(){return status;},replace(n){status=n;}};}
for(let i=1;i<=20;i++){memory=0;const r=ret(-1);bridge.afterOriginal('live-pair',output,r,{...c,sequence:i});assert.equal(r.toInt32(),0);assert.equal(memory,4000+i);}
assert.equal(reads,20);assert.equal(writes,20);assert.equal(logs.filter(x=>x.event==='m9-cct-compatibility-applied').length,2);
memory=7777;bridge.afterOriginal('live-pair',output,ret(0),{...c,sequence:21});assert.equal(memory,7777);assert.equal(reads,20);
bridge.afterOriginal('live-pair',output,ret(-1),{...c,callerOffset:0x9814,sequence:22});assert.equal(writes,20);
const stopped=bridge.stop();assert.equal(stopped.processingLimit,null);assert.equal(stopped.counts.applied,20);assert.equal(stopped.counts.traceSuppressed,18);
bridge.afterOriginal('live-pair',output,ret(-1),{...c,sequence:23});assert.equal(writes,20);
const result={passed:true,hostOnly:true,nativeExecuted:false,metadataFakeUsedAsPipelineProof:false,guardCases:7,continuousRequests:20,appliedAfter16:true,detailedLogs:2,successfulOriginalPreserved:true,stoppedNoWrite:true};
fs.writeFileSync(path.resolve(__dirname,'../../evidence/leica-moment-nezha28/phone-integration/m9-real-cct-bridge-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
