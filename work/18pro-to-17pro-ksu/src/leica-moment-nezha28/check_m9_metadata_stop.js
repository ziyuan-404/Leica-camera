'use strict';
// Host-only stop lifecycle check; no Android metadata or native pipeline is simulated.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const source=fs.readFileSync(path.join(__dirname,'observe_m9_metadata_trial.js'),'utf8');
let observerDetaches=0,enumerations=0;
const context={Process:{arch:'arm64',pointerSize:8,attachModuleObserver(){return {detach(){observerDetaches++;}};},enumerateModules(){enumerations++;throw new Error('Stop must not inspect modules or query registry');}},rpc:{exports:{}},send(){},NativeFunction(){throw new Error('Stop must not invoke native APIs');}};
vm.runInNewContext(source,context);
const result=context.rpc.exports.stop();
assert.equal(observerDetaches,1);assert.equal(enumerations,0);assert.equal(result.stopNativeQueryPerformed,false);
assert.equal(result.finalQuery,null);assert.equal(result.lastEntrySourceWrapper,null);assert.equal(result.counts.errors,0);
assert.throws(()=>context.rpc.exports.query(),/Observer stopped/);
const output={passed:true,hostOnly:true,stopNativeCalls:0,stopModuleReads:0,cachedSnapshotMayBeNull:true,androidExecuted:false};
fs.writeFileSync(path.resolve(__dirname,'../../evidence/leica-moment-nezha28/phone-integration/m9-metadata-stop-host-check.json'),JSON.stringify(output,null,2)+'\n');
console.log(JSON.stringify(output));
