'use strict';
const fs=require('fs'),path=require('path'),vm=require('vm'),crypto=require('crypto');
const sourcePath=path.join(__dirname,'observe_ldc_abort_safe_stop_trial.js');
const source=fs.readFileSync(sourcePath,'utf8');
const baseline=fs.readFileSync(path.join(__dirname,'observe_ldc_abort_trial.js'),'utf8');
let reversed=source.replace(/\/\/ BEGIN LDC_STOP_MAPPING_DIAGNOSTIC:[\s\S]*?\/\/ END LDC_STOP_MAPPING_DIAGNOSTIC\n/,'')
  .replace(/\/\/ BEGIN LDC_SAFE_STOP:[\s\S]*?\/\/ END LDC_SAFE_STOP\n/,'')
  .replace('const hooks=[],retainedHooks=[],installed=new Set()','const hooks=[],installed=new Set()')
  .replace('moduleBase:m.base.toString(),modulePath:m.path,moduleBuildId:ldcAbortSpecs[m.name].id,entry:p,stage,listener:', 'moduleBase:m.base.toString(),stage,listener:');
const originalStop=baseline.slice(baseline.indexOf('  rpc.exports={stop(){'),baseline.lastIndexOf('\n}'));
reversed=reversed.slice(0,reversed.indexOf('  rpc.exports={stop(){'))+originalStop+reversed.slice(reversed.lastIndexOf('\n}'));
if(reversed!==baseline)throw new Error('Candidate inverse differs from baseline');
const context=vm.createContext({console:{log(){}}});vm.runInContext(source,context);
const api=vm.runInContext('({ldcDetachMappedHooks,ldcAbortRuleCheck})',context);
class Pointer{
  constructor(value){this.value=BigInt(value);}
  toString(){return '0x'+this.value.toString(16);}
  add(offset){return new Pointer(this.value+BigInt(offset));}
  readByteArray(){throw new Error('Forbidden code read');}
  readPointer(){throw new Error('Forbidden native read');}
}
const ptr=x=>new Pointer(x);
const modulePath='/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.ldc.so';
function fixture(mode){
  let detached=0;
  const listener={detach(){if(mode==='detach-error')throw new Error('detach failure');detached++;}};
  const hook={moduleBase:'0x1000',modulePath,moduleBuildId:'historic-only',entry:ptr('0x1100'),stage:'ldc-v1',listener};
  const process={
    findModuleByAddress(){return {base:ptr('0x1000'),name:'ldc.so',path:mode==='reused'?'/new/module.so':modulePath};},
    findRangeByAddress(p){
      if(mode==='query-error')throw new Error('range query failure');
      if(mode==='unmapped'||(mode==='span'&&p.value===0x110fn))return null;
      return {base:ptr('0x1000'),size:4096,protection:mode==='non-rx'?'r--':'r-x'};
    }
  };
  return {hook,process,detached:()=>detached};
}
const cases=[];
for(const mode of ['mapped','unmapped','reused','query-error','span','non-rx','detach-error']){
  const f=fixture(mode),retained=[],out=api.ldcDetachMappedHooks([f.hook],retained,f.process,ptr);
  const safe=mode==='mapped';
  if(f.detached()!==(safe?1:0)||out.detachRequested!==(safe?1:0)||out.retained!==(safe?0:1))throw new Error('Wrong disposition '+mode);
  if(out.fullyDetached!==safe||!out.requiresProviderRestartBeforeScriptUnload)throw new Error('Wrong restoration report '+mode);
  if(!safe&&retained[0]!==f.hook)throw new Error('Listener strong ownership lost '+mode);
  const again=api.ldcDetachMappedHooks([],retained,f.process,ptr);
  if(again.retainedTotal!==retained.length||again.fullyDetached!==safe)throw new Error('Retained ownership lost on repeat '+mode);
  cases.push({mode,detachRequested:out.detachRequested,retained:out.retained,fullyDetached:out.fullyDetached});
}
const f=fixture('mapped'),retained=[],many=Array.from({length:17},()=>({...f.hook}));
const bound=api.ldcDetachMappedHooks(many,retained,f.process,ptr);
if(f.detached()!==16||bound.retained!==1||bound.rows.length!==16||retained[0]!==many[16])throw new Error('Bound/strong ownership');
cases.push({mode:'bound',detachRequested:bound.detachRequested,retained:bound.retained});
const result={passed:true,cases,inverseBaselineExact:true,ruleCheck:api.ldcAbortRuleCheck(),
  candidateSha256:crypto.createHash('sha256').update(source).digest('hex'),
  limits:['Host fixtures do not prove Frida commit success or eliminate module-unmap races after checking.',
          'Only stop changes; original removeHooks(onRemoved) detach remains a separate lifecycle risk.',
          'Module identity means current cached path/base plus actual RX range; fresh Build ID/generation is not read.',
          'Retained listeners require the owned provider to restart before script unload; they are intentionally not fully detached.']};
fs.writeFileSync(path.join(__dirname,'../../evidence/leica-moment-nezha28/ldc-safe-stop-check.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
