'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path'),crypto=require('crypto');
const here=__dirname,filename='legend_pruner_vtable_trial.js',source=fs.readFileSync(path.join(here,filename),'utf8');
const api=require('./'+filename),cases=[];
function test(name,run){run();cases.push(name);}
function fixture(options={}){
  const original={id:'original'},entry={id:'selector'},events=[],state={targetPrepared:false,publicationAttempted:false,published:false,protectionRestored:false};
  let actual=options.wrongInitially?entry:original,reads=0;
  const slot={readPointer(){reads++;if(options.changeBeforePublish&&reads===2)actual=entry;return {equals:p=>actual===p};},
    writePointer(p){events.push('write');actual=p;if(options.writeThrows)throw Error('write uncertainty');if(options.badReadback)actual=original;}};
  const setTarget=p=>{events.push('set-original');assert.strictEqual(p,original);return options.targetReject?-1:0;};
  const protect=(_p,_n,mode)=>{events.push('protect-'+mode);if(mode==='rw-')return !options.protectReject;return !options.restoreReject;};
  const run=()=>api.publish(slot,original,entry,setTarget,protect,{},4096,'r--',state);
  return {run,events,state,getActual:()=>actual,original,entry};
}
test('valid publication configures direct original before the one data write',()=>{const f=fixture();assert.strictEqual(f.run(),f.state);assert.deepEqual(f.events,['set-original','protect-rw-','write','protect-r--']);assert(f.state.published&&f.state.protectionRestored);assert.strictEqual(f.getActual(),f.entry);});
test('wrong original slot rejects before native configure or protection change',()=>{const f=fixture({wrongInitially:true});assert.throws(f.run,/slot changed/);assert.deepEqual(f.events,[]);});
test('native configure rejection prevents publication',()=>{const f=fixture({targetReject:true});assert.throws(f.run,/rejected/);assert.deepEqual(f.events,['set-original']);assert(!f.state.publicationAttempted);});
test('write protection refusal keeps slot original',()=>{const f=fixture({protectReject:true});assert.throws(f.run,/write protection/);assert.strictEqual(f.getActual(),f.original);assert(f.state.targetPrepared&&!f.state.publicationAttempted);});
test('slot recheck after permission change rejects competing publication and restores protection',()=>{const f=fixture({changeBeforePublish:true});assert.throws(f.run,/before publish/);assert.deepEqual(f.events,['set-original','protect-rw-','protect-r--']);assert(!f.state.publicationAttempted&&f.state.protectionRestored);});
test('uncertain write records ownership before write and still restores permissions',()=>{const f=fixture({writeThrows:true});assert.throws(f.run,/uncertainty/);assert(f.state.publicationAttempted&&!f.state.published&&f.state.protectionRestored);assert.strictEqual(f.getActual(),f.entry);});
test('readback mismatch rejects while preserving recorded publication ownership',()=>{const f=fixture({badReadback:true});assert.throws(f.run,/readback/);assert(f.state.published&&f.state.protectionRestored);});
test('failed permission restore rejects without rolling back or losing the retained slot',()=>{const f=fixture({restoreReject:true});assert.throws(f.run,/restore rejected/);assert(f.state.published&&!f.state.protectionRestored);assert.strictEqual(f.getActual(),f.entry);});
test('all eight original exact caller/name route cases remain',()=>{for(const [n,lr,want] of [['legendsnapshot',0x170b90,true],['legendmonopansnapshot',0x170b90,true],['snapshot',0x170b90,false],['legendmonopansnapshot.extra',0x170b90,false],['legendsnapshot\0',0x170b90,false],['legendsnapshot',0x170aec,false],['',0x170b90,false],['LegendSnapshot',0x170b90,false]])assert.equal(api.route(n,lr),want);});
test('stop disables pinned selector, retains all owners, never reads/restores target or detaches listeners',()=>{
  const start=source.indexOf('    stop(){'),end=source.indexOf('\n    // END provider-restart ownership stop',start),method=source.slice(start,end);
  const body=`let legendPrunerStopped=false,legendPrunerLoaded=true;const owner={};const legendPrunerHandles=[{file:'target',handle:owner}],legendPrunerRetained=[owner];let detachRegistry=0,disabled=0;let legendPrunerWatcher={detach(){detachRegistry++;}};const legendPrunerDisable=()=>{disabled++;return 0;};const legendPrunerSync=()=>({active:0});const legendPrunerHook={published:true,publicationAttempted:true,slot:new Proxy({}, {get(){throw Error('stale target read');}})};const legendPrunerSourceObserver={detach(){throw Error('listener detach');}};const stop=({${method}}).stop;const a=stop(),b=stop();return {a,b,disabled,detachRegistry,retained:legendPrunerRetained[0]===owner&&legendPrunerHandles[0].handle===owner};`;
  const r=new Function(body)();assert.equal(r.disabled,2);assert.equal(r.detachRegistry,1);assert(r.retained);assert(r.a.routingDisabled&&r.a.sourceObserverRetained&&!r.a.fullyDetached&&!r.a.targetSlotRestored);assert(r.a.requiresProviderRestartBeforeScriptUnload);assert.equal(r.a.stopListenerDetachRequested,0);assert(!r.a.stopTargetReads&&!r.a.stopTargetWrites);
});
test('all source algorithms, guards, loading and observer bodies restore exactly to baseline',()=>{
  const baseline=fs.readFileSync(path.join(here,'legend_pruner_custom_trial.js'),'utf8');
  let restored=source.replace('      // Source APIs resolve first. Module notification only schedules installation;\n      // the deferred installer retains the existing exact target copy with NOLOAD.','      // The source API is fully resolved before observing target loads. The observer\n      // only attaches to already-loaded code; it never invokes a native loader.').replace('// Ponytail full: same native Final selector, published through one guarded data slot.','// Ponytail full: select the complete original source Final for exact M3/M9 only.');
  restored=restored.replace(/\/\/ BEGIN guarded native Final vtable publication candidate\.[\s\S]*?\/\/ END guarded native Final vtable publication candidate\.\n/,'');
  const baseAttach=baseline.slice(baseline.indexOf('      function attachTarget(target){'),baseline.indexOf('      const targetModules='));
  restored=restored.replace(/      \/\/ BEGIN one guarded target vtable data-slot installation \(no target code patch\)\.[\s\S]*?      \/\/ END one guarded target vtable data-slot installation \(no target code patch\)\.\n/,baseAttach);
  const stopStart=baseline.indexOf('    stop(){'),baseStop=baseline.slice(stopStart,baseline.indexOf('\n    }\n  };',stopStart)+6);
  restored=restored.replace(/    \/\/ BEGIN provider-restart ownership stop: no uncertain module reads or code\/data restoration\.[\s\S]*?    \/\/ END provider-restart ownership stop: no uncertain module reads or code\/data restoration\./,baseStop);
  restored=restored.replaceAll('targetArmed:legendPrunerHook!==null&&legendPrunerHook.armed===true,targetInstallFailed:legendPrunerHook!==null&&legendPrunerHook.armed!==true,','targetArmed:legendPrunerHook!==null,');
  assert.equal(restored,baseline);assert(!source.includes('Interceptor.replaceFast'));assert(!source.includes('Interceptor.revert'));assert(!source.includes('Interceptor.flush'));assert(!source.includes('legendPrunerSourceObserver.detach'));
  assert.equal((source.match(/targetArmed:legendPrunerHook!==null&&legendPrunerHook.armed===true/g)||[]).length,2);
  assert(source.indexOf('state.armed=true;')>source.indexOf('try{legendPrunerPublishSlot(slot,'));
  assert(source.includes("const targetHandle=load(legendPrunerText(target.path),6,ptr(0))"));assert(source.includes("if(!resolvedFinal.equals(finalAddress))throw new Error('Target native handle resolves another Final copy')"));
});
const result={passed:true,hostOnly:true,nativeExecuted:false,cases,spec:api.spec,exactInverse:true,
  candidateSha256:crypto.createHash('sha256').update(source).digest('hex'),
  limits:['NOLOAD visibility, handle symbol identity and single slot route require actual phone acceptance.','Target slot store and page protection are trial mutations; concurrent module changes are not synchronized by JS.','C selector exception paths may leave active counters nonzero; no handle is closed even when active is zero.','Source observer still uses one existing Gum entry hook and remains strongly retained until owned provider restart.']};
fs.writeFileSync(path.resolve(here,'../../evidence/leica-moment-nezha28/pruner-vtable-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
