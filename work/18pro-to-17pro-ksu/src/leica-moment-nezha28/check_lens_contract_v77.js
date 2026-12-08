'use strict';
// Host execution of the actual v75 callbacks and manager helper; no Android code runs.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const source=fs.readFileSync(path.join(__dirname,'legend_color_tuning_lens_contract_v77_trial.js'),'utf8');
const sourceSpecs=vm.runInNewContext(source.match(/const sourceSpecs=(\[[\s\S]*?\n\]);/)[1]);
let cases=0;
function fixture(){
 const blocks=[],sent=[];let next=0x100000n,reads=0,rangeChecks=0,callbacks,snapshotCalls=0,options={};
 class Pointer{
  constructor(v){this.v=BigInt(v instanceof Pointer?v.v:v);}add(n){return new Pointer(this.v+BigInt(n));}and(v){return new Pointer(this.v&new Pointer(v).v);}
  compare(v){v=new Pointer(v).v;return this.v<v?-1:this.v>v?1:0;}equals(v){return this.compare(v)===0;}isNull(){return this.v===0n;}toString(){return '0x'+this.v.toString(16);}toUInt32(){return Number(this.v&0xffffffffn);}
  readU8(){return bytes(this,1).readUInt8();}readU16(){return bytes(this,2).readUInt16LE();}readU32(){return bytes(this,4).readUInt32LE();}readPointer(){return new Pointer(bytes(this,8).readBigUInt64LE());}
  writeByteArray(v){Buffer.from(new Uint8Array(v)).copy(bytes(this,v.byteLength));return this;}
  writeU32(v){bytes(this,4).writeUInt32LE(v);return this;}
  readByteArray(n){return Uint8Array.from(bytes(this,n)).buffer;}
  readUtf8String(n){const available=block(this).data.length-Number(this.v-block(this).address),b=bytes(this,n===undefined?available:n),i=b.indexOf(0);if(n!==undefined&&i>=0)throw new Error('Frida exact-length NUL rejection');return b.subarray(0,i<0?b.length:i).toString();}
 }
 function block(p,n=1){return blocks.find(x=>p.v>=x.address&&p.v+BigInt(n)<=x.address+BigInt(x.data.length));}
 function bytes(p,n){reads++;const b=block(p,n);if(!b)throw new Error('Unmapped host read');return b.data.subarray(Number(p.v-b.address),Number(p.v-b.address)+n);}
 function alloc(n){const p=new Pointer(next);next+=BigInt((n+15)&~15);blocks.push({address:p.v,data:Buffer.alloc(n)});return p;}
 function pointer(p,v){bytes(p,8).writeBigUInt64LE(new Pointer(v).v);}
 function str(s){const p=alloc(128);Buffer.from(s+'\0').copy(bytes(p,128));return p;}
 const core={base:new Pointer(0x100000000n)},iq={base:new Pointer(0x200000000n)};
 const sourceTrees={wide:new Pointer(0x300000000n),ultra:new Pointer(0x310000000n),tele:new Pointer(0x320000000n)};
 const targets={wide:new Pointer(0x400000000n),ultra:new Pointer(0x500000000n),tele:new Pointer(0x600000000n),front:new Pointer(0x700000000n)};
 function cv(id,badType=false){const p=alloc(0xd0);pointer(p,badType?0xdead:core.base.add(0x1612230));pointer(p.add(8),str('cv122_ipe_v2'));bytes(p.add(0x20),2).writeUInt16LE(1);bytes(p.add(0x22),2).writeUInt16LE(2);p.add(0x24).writeU32(2);p.add(0x68).writeU32(id);return p;}
 function row(lens,tree=targets[lens]){return {index:0,manager:'0x1230',tree:tree.toString(),nullTree:false,stablePointers:true,absolutePath:true,storedModuleName:sourceSpecs.find(r=>r.lens===lens)?.targetFile||'/odm/lib64/camera/'+lens+'.bin'};}
 let snapshot={stableRegistry:true,readOnly:true,nativeCalls:false,rows:['wide','ultra','tele','front'].map(lens=>row(lens))};
 const native=[];
 const context={core,iq,sourceTrees,sourceSpecs,sourceManagers:[],address:iq.base.add(0x204240),ptr:v=>new Pointer(v),Uint8Array,
  Process:{findRangeByAddress(p){rangeChecks++;const b=block(p);return b?{base:new Pointer(b.address),size:b.data.length,protection:'rw-'}:null;}},
  Interceptor:{attach(p,c){callbacks=c;return {}; }},send:x=>sent.push(JSON.parse(JSON.stringify(x))),rpc:{exports:{}},
  calloc(a,b){native.push('calloc');return options.allocateFail?new Pointer(0):alloc(a*b);},
  Memory:{alloc,allocUtf8String:str},ctor(){native.push('ctor');},init(){native.push('init');return options.initFail?-1:0;},load(){native.push('load');return options.loadFail?-1:0;},parse(){native.push('parse');return options.parseFail?-1:0;},treeOf(){native.push('treeOf');if(options.nullTree)return new Pointer(0);const p=alloc(0x80);bytes(p.add(0x18),1)[0]=options.invalidTree?0:1;return p;}};
 const compiled=source.slice(source.indexOf('const lensContractSpec='),source.indexOf('for(const [key,m]'))+
  source.slice(source.indexOf('const lensContractRows='),source.indexOf('const prefix='))+source.slice(source.indexOf('let changed='));
 vm.createContext(context);vm.runInContext(compiled,context);
 function query(owner,name='cv122_ipe_v2',profile=8,module=cv(8),stage=7,sensor=1){
  const modes=alloc(64);[[0,0],[1,sensor],[2,0],[3,profile],[4,stage],[5,0],[6,0],[7,0]].forEach(([k,v],i)=>{modes.add(i*8).writeU32(k);modes.add(i*8+4).writeU32(v);});
  const args=[owner,str(name),modes,new Pointer(8),new Pointer(0)],before=args.map(p=>p.toString()),beforeModes=Buffer.from(bytes(modes,64)),frame={};callbacks.onEnter.call(frame,args);callbacks.onLeave.call(frame,module);
  assert.deepStrictEqual([args[1],args[3],args[4]].map(p=>p.toString()),[before[1],before[3],before[4]]);assert.deepStrictEqual(bytes(modes,64),beforeModes);
  if(owner.equals(targets.tele)&&args[0].equals(sourceTrees.tele)){assert(!args[2].equals(modes));const expected=Buffer.from(beforeModes);expected.writeUInt32LE(sensor===1?4:15,12);assert.deepStrictEqual(bytes(args[2],64),expected);}else assert(args[2].equals(modes));cases++;return args[0];
 }
 function registry(){context.nezha28SensorTuningRegistry={snapshot(){snapshotCalls++;if(snapshot instanceof Error)throw snapshot;return snapshot;}};}
 function helper(){vm.runInContext(source.slice(source.indexOf('const sourceManagers=[];'),source.indexOf('const sourceSpecs=')),context);}
 return {context,targets,sourceTrees,sent,native,query,registry,row,cv,helper,Pointer,options:o=>{options=o;},snapshot:s=>{snapshot=s;},get snapshotCalls(){return snapshotCalls;},get reads(){return reads;},get rangeChecks(){return rangeChecks;}};
}
const f=fixture();
assert(f.query(f.targets.wide).equals(f.targets.wide));assert.strictEqual(f.snapshotCalls,0); // Registry not ready: no first-tree fallback.
f.registry();
assert(f.query(f.targets.ultra,'cv122_ipe_v2',8,f.cv(519)).equals(f.sourceTrees.ultra)); // Cold start on UW.
let selected=f.sent.filter(r=>r.event==='lens-contract-cv-selection').at(-1);assert.strictEqual(selected.role,'ultra-source');assert.strictEqual(selected.moduleId,519);assert.strictEqual(selected.argumentsChanged,true);
assert(f.query(f.targets.wide,'cv122_ipe_v2',8,f.cv(632)).equals(f.sourceTrees.wide));
for(const profile of [7,8])for(const name of ['cv122_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','tdl13_ipe_v2','ltm21_ipe_v2','ltm21_ofe_v2','tmc202_sw_v2','gtm133_ofe_v2','gamma152_ofe_v2'])assert(f.query(f.targets.ultra,name,profile).equals(f.sourceTrees.ultra));
assert.strictEqual(f.snapshotCalls,2); // Cache hit: no per-IQ registry scan.
for(const profile of [7,8])for(const sensor of [1,8])for(const name of sourceSpecs.length===3?['cv122_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','tdl13_ipe_v2','ltm21_ipe_v2','ltm21_ofe_v2','tmc202_sw_v2','gtm133_ofe_v2','gamma152_ofe_v2']:[])assert(f.query(f.targets.tele,name,profile,f.cv(2130),7,sensor).equals(f.sourceTrees.tele));
for(const sensor of [0,2,4,15,99])assert(f.query(f.targets.tele,'cv122_ipe_v2',8,f.cv(8),7,sensor).equals(f.targets.tele));
assert(f.query(f.targets.tele,'cv122_ipe_v2',8,f.cv(8),1,1).equals(f.targets.tele));
assert(f.query(f.targets.tele,'cv122_ipe_v2',0).equals(f.targets.tele));
assert.strictEqual(f.snapshotCalls,3);
const mapping=vm.runInContext('sourceQueryModes',f.context),valid=[[0,0],[1,1],[2,0],[3,8],[4,7],[5,0],[6,0],[7,0]];
for(const change of [x=>x.pop(),x=>x[0][1]=1,x=>x[1][0]=2,x=>x[2][1]=1,x=>x[5][1]=1]){const bad=valid.map(r=>r.slice());change(bad);assert.strictEqual(mapping('tele',bad),null);cases++;}
assert.deepStrictEqual(valid,[[0,0],[1,1],[2,0],[3,8],[4,7],[5,0],[6,0],[7,0]]);
for(const lens of ['front'])assert(f.query(f.targets[lens]).equals(f.targets[lens]));
assert(f.query(f.targets.ultra,'cv122_ipe_v2',8,f.cv(8),7,4).equals(f.targets.ultra));
const beforeDenied=f.rangeChecks,beforeSnapshots=f.snapshotCalls;assert(f.query(f.targets.ultra,'lsc51_ofe_v2').equals(f.targets.ultra));assert.strictEqual(f.rangeChecks,beforeDenied);assert.strictEqual(f.snapshotCalls,beforeSnapshots);
assert(f.query(f.targets.ultra,'cv122_ipe_v2',0).equals(f.targets.ultra));
for(const kind of ['empty','stale','unproven','ambiguous','duplicateFile','error']){
 const bad=new f.Pointer(0x800000000n+BigInt(cases)*0x1000n),r=f.row('ultra',bad);
 const snapshot={stableRegistry:true,readOnly:true,nativeCalls:false,rows:[r]};
 if(kind==='empty')snapshot.rows=[];if(kind==='stale')r.stablePointers=false;if(kind==='unproven')r.storedModuleName='/unproven.bin';if(kind==='ambiguous')snapshot.rows.push({...r});if(kind==='duplicateFile')snapshot.rows.push({...r,tree:'0xf000'});
 f.snapshot(kind==='error'?new Error('Registry changed'):snapshot);assert(f.query(bad).equals(bad));const calls=f.snapshotCalls;assert(f.query(bad).equals(bad));assert.strictEqual(f.snapshotCalls,calls);
}
// Exercise the exact shared manager helper, including partial owner retention.
f.helper();f.context.sourceTuningManager('wide','/source-wide');f.context.sourceTuningManager('ultra','/source-ultra');
const beforeStop=f.reads,beforeNative=f.native.length,stop=f.context.rpc.exports.stop();assert.strictEqual(f.reads,beforeStop);assert.strictEqual(f.native.length,beforeNative);assert.strictEqual(stop.errors,1);assert.strictEqual(stop.retainedSourceManagers.length,2);assert.strictEqual(stop.registryBindings.length,3);assert.strictEqual(stop.targetTree,f.targets.wide.toString());assert.strictEqual(stop.changedByLens.wide,1);assert.strictEqual(stop.changedByLens.ultra,19);assert.strictEqual(stop.detachRequested,0);assert(stop.requiresProviderRestartBeforeScriptUnload);
let n=f.sent.length;assert(f.query(f.targets.ultra).equals(f.targets.ultra));assert.strictEqual(f.sent.length,n);
for(const option of ['allocateFail','initFail','loadFail','parseFail','nullTree','invalidTree']){
 const x=fixture();x.helper();x.options({[option]:true});assert.throws(()=>x.context.sourceTuningManager('ultra','/source-ultra'));const s=x.context.rpc.exports.stop();assert.strictEqual(s.retainedSourceManagers.length,option==='allocateFail'?0:1);assert.strictEqual(s.detachRequested,0);cases++;
}
assert(!/writeFloat|\.replace\(|\.detach\(|D2Ev|args\[[134]\]\s*=/.test(source));
console.log(JSON.stringify({passed:true,cases,originalModeBytesUnchanged:true,privateTeleQueryCopy:true,teleSourceSensorMap:{1:4,8:15},registryNotReadySkips:true,coldStartUltraRoutesUltra:true,wideRequiresRegistry:true,unsupportedTeleModesFrontAndUnprovenSkip:true,nineToneModulesBothProfiles:true,registryCachedOncePerTree:true,partialOwnersRetained:true,stopCacheOnly:true}));
