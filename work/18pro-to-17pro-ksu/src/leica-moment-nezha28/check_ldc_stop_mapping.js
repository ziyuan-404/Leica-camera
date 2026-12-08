'use strict';
const fs=require('fs'),path=require('path'),vm=require('vm'),crypto=require('crypto');
const dir=__dirname,base=fs.readFileSync(path.join(dir,'observe_ldc_abort_trial.js'),'utf8');
const candidate=fs.readFileSync(path.join(dir,'observe_ldc_abort_stop_mapping_trial.js'),'utf8');
const begin=candidate.indexOf('// BEGIN LDC_STOP_MAPPING_DIAGNOSTIC:');
const end=candidate.indexOf('// END LDC_STOP_MAPPING_DIAGNOSTIC\n',begin)+'// END LDC_STOP_MAPPING_DIAGNOSTIC\n'.length;
let restored=(candidate.slice(0,begin)+candidate.slice(end))
 .replace('hooks.push({moduleBase:m.base.toString(),modulePath:m.path,moduleBuildId:ldcAbortSpecs[m.name].id,entry:p,stage,listener:Interceptor.attach(p,listener)});','hooks.push({moduleBase:m.base.toString(),stage,listener:Interceptor.attach(p,listener)});')
 .replace("rpc.exports={stop(){const stopMapping=ldcStopMappingSnapshot(hooks,Process,ptr);send({event:'ldc-stop-mapping-before-detach',stopMapping,sendMayFlushPendingInterceptorTransactions:true});stopped=true;watcher.detach();","rpc.exports={stop(){stopped=true;watcher.detach();")
 .replace('imageQualityAccepted:false,stopMapping};}};','imageQualityAccepted:false};}};');
if(restored!==base)throw Error('Unexpected non-diagnostic changes');
const ctx={console:{log(){}}};vm.runInNewContext(candidate,ctx);
const snap=ctx.ldcStopMappingSnapshot;
const pointer=s=>Object.freeze({toString(){return s;},readPointer(){throw Error('forbidden code read');},readByteArray(){throw Error('forbidden code read');}});
const hook={stage:'ldc-v1',modulePath:'/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.ldc.so',moduleBase:'0x1000',moduleBuildId:'verified-original-id',entry:pointer('0x1bbc'),listener:{detach(){throw Error('forbidden detach');}}};
const owner={name:'com.xiaomi.plugin.ldc.so',path:hook.modulePath,base:pointer('0x1000')};
const range={base:pointer('0x1000'),size:0x1000,protection:'r-x'};
let cases=0;
function assert(v){if(!v)throw Error('LDC stop mapping rule');}
let r=snap([hook],{findModuleByAddress(){return owner;},findRangeByAddress(){return range;}},pointer);
assert(r.rows[0].moduleIdentityMatches&&r.rows[0].entryMapped&&r.rows[0].entryExecutable&&!r.rows[0].currentBuildIdRead);cases++;
r=snap([hook],{findModuleByAddress(){return null;},findRangeByAddress(){return null;}},pointer);
assert(!r.rows[0].moduleIdentityMatches&&!r.rows[0].entryMapped&&!r.rows[0].entryExecutable);cases++;
r=snap([hook],{findModuleByAddress(){return {...owner,path:'/other/reused.so'};},findRangeByAddress(){return range;}},pointer);
assert(!r.rows[0].moduleIdentityMatches&&r.rows[0].entryMapped);cases++;
r=snap([hook],{findModuleByAddress(){return owner;},findRangeByAddress(){return null;}},pointer);
assert(r.rows[0].moduleIdentityMatches&&!r.rows[0].entryMapped);cases++;
let calls=0;r=snap([hook,hook],{findModuleByAddress(){if(calls++===0)throw Error('query failure');return owner;},findRangeByAddress(){return range;}},pointer);
assert(r.rows[0].queryError&&r.rows[1].entryMapped);cases++;
r=snap(Array.from({length:17},()=>hook),{findModuleByAddress(){return owner;},findRangeByAddress(){return range;}},pointer);
assert(r.rows.length===16&&r.originalHookCount===17&&r.omitted===1&&r.maximumRows===16&&!r.nativeCalls&&!r.codeBytesRead);cases++;
console.log(JSON.stringify({passed:true,cases,originalObserverInverseRestored:true,codeReads:0,detachesBySnapshot:0,
 candidateSha256:crypto.createHash('sha256').update(candidate).digest('hex'),
 limit:'Host mapping snapshots only; cannot establish runtime detach success, mprotect errno or failed page; send can flush prior transactions.'}));
