'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path'),crypto=require('crypto'),child=require('child_process');
const here=__dirname,name='legend_pruner_vtable_caller_trial.js',source=fs.readFileSync(path.join(here,name),'utf8');
const baseline=fs.readFileSync(path.join(here,'legend_pruner_vtable_trial.js'),'utf8'),api=require('./'+name),baseApi=require('./legend_pruner_vtable_trial.js');
const cases=[];function test(name,fn){fn();cases.push(name);}
const begin='        // BEGIN caller-bound NOLOAD: exact target Final anchors its own linker namespace.',end='        // END caller-bound NOLOAD: exact target Final anchors its own linker namespace.';
const block=source.slice(source.indexOf(begin),source.indexOf(end)+end.length);
function fixture(options={}){
  const calls=[],finalAddress={kind:'exact-target-final'},handle={kind:'native-handle'},originalLoader={kind:'original-loader'},wrongLoader={kind:'wrong-loader'},publicAddress={equals:p=>p===publicAddress};
  const target={path:'/odm/lib64/libmialgoengine_custom.so'};
  const platformDl={base:{add(offset){assert.equal(offset,0x8140);return {readPointer:()=>({equals:p=>p===(options.wrongGot?wrongLoader:originalLoader)})};}},getExportByName(n){assert.equal(n,'dlopen');return publicAddress;}};
  const Module={findGlobalExportByName(n){assert.equal(n,'__loader_dlopen');return options.missing?null:originalLoader;}};
  const legendPrunerModule=(p,id)=>{assert.equal(p,'/apex/com.android.runtime/lib64/bionic/libdl.so');assert.equal(id,'43bc85b43a74828fb4551ddc0b85d870');return platformDl;};
  const legendPrunerGuard=(m,id,va,head)=>{assert.strictEqual(m,platformDl);assert.equal(id,'43bc85b43a74828fb4551ddc0b85d870');calls.push({guard:va,head});return publicAddress;};
  function NativeFunction(p,result,args){assert.strictEqual(p,originalLoader);assert.equal(result,'pointer');assert.deepEqual(args,['pointer','int','pointer']);return (file,flags,caller)=>{calls.push({file,flags,caller});return handle;};}
  const legendPrunerText=s=>({text:s});
  const run=()=>new Function('Module','legendPrunerModule','legendPrunerGuard','NativeFunction','legendPrunerText','target','finalAddress',block+'\nreturn targetHandle;')(Module,legendPrunerModule,legendPrunerGuard,NativeFunction,legendPrunerText,target,finalAddress);
  return {run,calls,handle,finalAddress};
}
test('actual caller block passes NOLOAD6 and exact target Final address without changing it',()=>{const f=fixture();assert.strictEqual(f.run(),f.handle);const call=f.calls.find(r=>r.file);assert.equal(call.file.text,'/odm/lib64/libmialgoengine_custom.so');assert.equal(call.flags,6);assert.strictEqual(call.caller,f.finalAddress);assert.deepEqual(f.calls.filter(r=>r.guard).map(r=>r.guard),[0x401c,0x402c]);});
test('missing caller loader rejects before any loader or data-slot invocation',()=>{const f=fixture({missing:true});assert.throws(f.run,/No original caller-bound loader/);assert.deepEqual(f.calls,[]);});
test('actual libdl GOT mismatch rejects before invoking caller loader',()=>{const f=fixture({wrongGot:true});assert.throws(f.run,/caller loader GOT/);assert(!f.calls.some(r=>r.file));});
test('exact inverse enumerates only caller-bound pin, strong references, anchor report and NUL diagnostic',()=>{
  const restored=source.replace(block,"        const targetHandle=load(legendPrunerText(target.path),6,ptr(0));")
    .replace('targetHandle,dlsym,resolvedFinal,callerLoad,platformDl,callerLoader);','targetHandle,dlsym,resolvedFinal);')
    .replace("targetHandleFinal:resolvedFinal.toString(),noLoadCallerBound:true,noLoadFlags:6,\n          namespaceAnchor:{path:target.path,base:target.base.toString(),va:'0x5ba0c',address:finalAddress.toString()},targetOriginalIsDirect:true,",'targetHandleFinal:resolvedFinal.toString(),targetOriginalIsDirect:true,')
    .replace("return p.isNull()?'no dlerror':p.readCString()","return p.isNull()?'no dlerror':p.readCString(2048)");
  assert.equal(restored,baseline);assert.equal(api.publish.toString(),baseApi.publish.toString());assert.equal(api.route.toString(),baseApi.route.toString());assert.deepEqual(api.spec,baseApi.spec);
  const stop=s=>s.slice(s.indexOf('    // BEGIN provider-restart ownership stop'),s.indexOf('    // END provider-restart ownership stop'));
  assert.equal(stop(source),stop(baseline));assert(source.includes("if(targetHandle.isNull())throw new Error('Target NOLOAD native lifetime pin: '+lastError())"));assert(source.includes("if(!resolvedFinal.equals(finalAddress))throw new Error('Target native handle resolves another Final copy')"));
});
// Identical publication/stop bodies retain all original rejection, partial ownership and strong-reference tests.
const inherited=child.spawnSync(process.execPath,[path.join(here,'check_legend_pruner_vtable.js')],{encoding:'utf8'});assert.equal(inherited.status,0,inherited.stderr);const inheritedResult=JSON.parse(inherited.stdout.trim().split('\n').at(-1));assert.equal(inheritedResult.cases.length,11);
const result={passed:true,hostOnly:true,nativeExecuted:false,candidateSha256:crypto.createHash('sha256').update(source).digest('hex'),cases,inheritedIdenticalPublicationStopCases:inheritedResult.cases,exactInverseToB909:true,
  limits:['The real linker namespace lookup still requires device validation; NULL never loads or selects another copy.','Global dlopen may be a provider wrapper; platform ABI guards use the exact libdl module export and its GOT.']};
fs.writeFileSync(path.resolve(here,'../../evidence/leica-moment-nezha28/pruner-vtable-caller-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
