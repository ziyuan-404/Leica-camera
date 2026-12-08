'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path');
const api=require('./observe_legend_preview_original_trial.js'),cases=[];
function test(name,run){run();cases.push(name);}
test('only exact source preview mode1 legends1or2 selects details',()=>{
  for(const mode of [0,1,2,3,-1,NaN])for(const legend of [0,1,2,3,-1,NaN])
    assert.equal(api.selected(mode,legend),mode===1&&(legend===1||legend===2));
});
test('all mode/legend counts collapse into fixed12 buckets',()=>{
  const buckets=new Set();for(const mode of [0,1,2,3,-1,NaN,999])for(const legend of [0,1,2,3,-1,NaN,999])buckets.add(api.bucket(mode,legend));
  assert.equal(buckets.size,12);assert.equal(api.bucket(1,2),'preview:2');assert.equal(api.bucket(0,1),'snapshot:1');
});
test('two details per kind and selected legend without ordinary-mode consumption',()=>{
  const budget={};for(const kind of ['enabled','v1','candy'])for(const legend of [1,2]){
    for(let i=0;i<8;i++)assert.equal(api.claimDetail(budget,kind,0,legend),false);
    assert(api.claimDetail(budget,kind,1,legend));assert(api.claimDetail(budget,kind,1,legend));
    assert.equal(api.claimDetail(budget,kind,1,legend),false);
  }assert.equal(Object.keys(budget).length,6);assert(Object.values(budget).every(n=>n===2));
});
test('ordinary or unknown legends never create detail keys',()=>{
  const budget={};for(let i=0;i<100;i++)for(const legend of [0,3,999,NaN])assert.equal(api.claimDetail(budget,'v1',1,legend),false);
  assert.deepEqual(budget,{});
});
test('restart-only stop strongly retains every listener, no native read/detach',()=>{
  const listener=new Proxy({}, {get(){throw new Error('Native/listener access forbidden');}}),hooks=[{listener},{listener},{listener}];
  const state={stopped:false,hooks,counts:{calls:3}},result=api.stopState(state);
  assert(state.stopped);assert.strictEqual(state.hooks,hooks);assert.equal(hooks.length,3);
  assert.equal(result.retainedListeners,3);assert.equal(result.detachRequested,0);assert.equal(result.fullyDetached,false);
  assert.equal(result.stopNativeReads,false);assert.equal(result.stopNativeCalls,false);assert(result.requiresProviderRestartBeforeScriptUnload);
});
test('repeated stop preserves references and returned counts are copied',()=>{
  const hook={},state={hooks:[hook],counts:{entries:{v1:{calls:5}}}};
  const first=api.stopState(state);first.counts.entries.v1.calls=999;
  assert.equal(api.stopState(state).counts.entries.v1.calls,5);assert.strictEqual(state.hooks[0],hook);
});
test('zero installed listener honestly reports fullyDetached with restart policy',()=>{
  const result=api.stopState({hooks:[],counts:{}});assert(result.fullyDetached);assert(result.requiresProviderRestartBeforeScriptUnload);
});
test('source-scoped three entries only and no writes/replacement/native call',()=>{
  const source=fs.readFileSync(path.join(__dirname,'observe_legend_preview_original_trial.js'),'utf8');
  assert.deepEqual(api.spec.entries.map(x=>x.kind),['enabled','v1','candy']);
  assert.equal((source.match(/Interceptor\.attach\(/g)||[]).length,1);
  assert(!/new NativeFunction|NativeCallback|Interceptor\.replace|\.write(?:Pointer|U32|ByteArray)|Memory\.(?:write|copy|patchCode)|Module\.getGlobal/.test(source));
  assert(!source.includes('listener.detach('));assert(source.includes('v2Hooked:false'));
  const stop=source.slice(source.lastIndexOf('stop(){if(!state.stopped)'));
  assert(!/readPointer|readByteArray|findModule|findRange|buildId\(|send\(/.test(stop.slice(0,stop.indexOf('rpc.exports'))));
});
test('FNV byte hash is stable and bounded specification matches source identities',()=>{
  assert.equal(api.hash([97,98,99]),0x1a47e90b);assert.equal(api.spec.v2.size,0x16c);
  assert.equal(api.spec.vptr,0x208b8);assert.equal(api.spec.createFilterGot,0x20ed8);assert.equal(api.spec.algorithm.createFilter,0xa0a80);
});
const result={passed:true,hostOnly:true,nativeExecuted:false,metadataFakeUsedAsPipelineProof:false,cases};
fs.writeFileSync(path.resolve(__dirname,'../../evidence/leica-moment-nezha28/preview-original-host-check.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
