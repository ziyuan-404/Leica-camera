'use strict';
const fs=require('fs'),vm=require('vm'),path=require('path'),crypto=require('crypto');
const dir=__dirname,old=fs.readFileSync(path.join(dir,'legend_color_tuning_nine_trial.js'),'utf8'),source=fs.readFileSync(path.join(dir,'legend_color_tuning_skipped_trial.js'),'utf8');
function assert(x,m){if(!x)throw Error(m);}
const oldSkip='if(!args[0].equals(targetTree)){skippedTree++;return;}',newSkip=`if(!args[0].equals(targetTree)){
   skippedTree++;
   if(name==='cv122_ipe_v2'&&skippedSelections.size<16){
    const selection={name,profile,modes,targetTree:args[0].toString()},key=JSON.stringify(selection);
    if(!skippedSelections.has(key)){skippedSelections.add(key);this.skippedSelection={...selection,wallMs:Date.now()};}
   }
   return;
  }`;
const newLeave=`onLeave(result){
  if(this.skippedSelection)send({event:'target-color-skipped',...this.skippedSelection,module:result.toString(),moduleRead:false,argumentsChanged:false});
  if(this.selection){`;
assert(source.replace('const seen=new Set();\nconst skippedSelections=new Set();','const seen=new Set();').replace(newSkip,oldSkip).replace(newLeave,'onLeave(result){if(this.selection){')===old,'full inverse');
let hook,events=[];const sandbox={Set,Date,JSON,Error,send:x=>events.push(x),Interceptor:{attach:(a,h)=>{hook=h;return{};}}};
vm.createContext(sandbox);
const callbacks=source.slice(source.indexOf('const hook=Interceptor.attach(address,{'),source.indexOf("send({event:'color-routing-ready'"));
vm.runInContext(`const address={};const allowed=new Set(['cv122_ipe_v2','cc15_ipe_v2']);const tree={equals:()=>false,toString:()=> 'source'};let targetTree=null,changed=0,errors=0,skippedTree=0;const seen=new Set(),skippedSelections=new Set();function profileOf(m){const f=m.find(x=>x[0]===3);return f&&(f[1]===7||f[1]===8)?f[1]:null;}\n${callbacks}\nglobalThis.stats=()=>({changed,errors,skippedTree,distinct:skippedSelections.size});`,sandbox);
function ptr(s){return {equals:b=>b&&s===b.toString(),toString:()=>s,readU32:()=>{throw Error('Unexpected module dereference');},isNull:()=>s==='0x0'};}
function run(t,profile=8,kind1=1,name='cv122_ipe_v2',result='original'){
 const modes=[[0,0],[1,kind1],[2,0],[3,profile],[4,7],[5,0],[6,0],[7,0]],flat=modes.flat();
 const a=[ptr(t),{readUtf8String:()=>name},{add:n=>({readU32:()=>flat[n/4]})},{toUInt32:()=>8}],original=a[0],ctx={};
 hook.onEnter.call(ctx,a);hook.onLeave.call(ctx,ptr(result));return {args:a,original,ctx};
}
assert(run('wide').args[0].toString()==='source','wide routed');assert(events[0].event==='original-color-selected','wide original event');
let r=run('ultra');assert(r.args[0]===r.original,'skipped no argument change');assert(events[1].event==='target-color-skipped'&&events[1].module==='original'&&!events[1].moduleRead,'pointer only');assert(events[1].modes[1][1]===1,'full modes');
run('ultra');assert(events.length===2,'dedupe');run('ultra',8,2);assert(events.length===3,'kind1 independent');run('ultra',8,2,'cc15_ipe_v2');assert(events.length===3,'cv only');run('ultra',0,2);assert(events.length===3,'nonlegend ignored');run('tele',8,3,'cv122_ipe_v2','0x0');assert(events.at(-1).module==='0x0','null pointer honestly reported');
for(let i=0;i<30;i++)run('tree'+i,8,3);
assert(sandbox.stats().distinct===16&&events.filter(x=>x.event==='target-color-skipped').length===16,'16 cap');assert(sandbox.stats().errors===0,'no errors');
assert((source.match(/Interceptor.attach/g)||[]).length===1,'no new hook');
console.log(JSON.stringify({passed:true,cases:11,fullInverse:true,noNewHook:true,sourceSha256:crypto.createHash('sha256').update(source).digest('hex'),stats:sandbox.stats()}));
