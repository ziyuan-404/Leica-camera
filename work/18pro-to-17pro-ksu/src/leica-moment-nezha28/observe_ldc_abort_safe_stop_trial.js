'use strict';
// Read-only target LDC V1, bionic abort, and provider libc++ throw observation.
// No native calls, export lookup, image reads, metadata edits, or return changes.
const ldcAbortSpecs={
  'com.xiaomi.plugin.ldc.so':{path:'/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.ldc.so',id:'337c85bb76b81a78e63a2708e65461b0',sha:'d03e456a1d8a9d9c000ca25d4329d7f33e9bf98ace0787e826ff5e6a522e5ec2',stage:'ldc-v1',va:0xebbc,head:'3f2303d5eb2bb86de923016dfd7b02a9'},
  'libc.so':{path:'/apex/com.android.runtime/lib64/bionic/libc.so',id:'48c4b18304acf519b26457ccbc3d435f',sha:'b963b539545b64aa8fbcaed3228d04bcb6466bfd47055aa16e4ccdcadfdc461e',stage:'abort',va:0x7bd70,head:'3f2303d5ffc302d1fd7b08a9f54b00f9'},
  'libc++.so':{path:'/vendor/lib64/libc++.so',id:'ada37e5198285720b02f7d77fd27626c7782fe29',sha:'2267f93b8b3c9d1967f1833d5f71c7312213c43bb291250cf772800763037fb9',stage:'cxa-throw',va:0x7f264,head:'3f2303d5fd7bbea9f30b00f9fd030091'}
};
// These original blocks execute only after the native key-0 checks fail.
// They remain observable when Frida already instruments bionic abort itself.
const ldcAssertSpecs=[
  {va:0xed28,side:'input',head:'a0ffffd000bc1d91022e0094e0031f2a'},
  {va:0xee84,side:'output',head:'a0ffffd000bc1d91ab2d0094e0031f2a'}
];
function ldcAssertSide(va){const spec=ldcAssertSpecs.find(s=>s.va===va);if(!spec)throw new Error('Unknown LDC assertion site');return spec.side;}
function ldcHookKey(stage,base){return stage+'@'+base.toString();}
// BEGIN LDC_STOP_MAPPING_DIAGNOSTIC: mapping queries only; no code reads or native calls.
function ldcStopMappingSnapshot(records,process,parsePointer){
  const limit=16,rows=[];
  function owner(p){const m=process.findModuleByAddress(p);return m?{path:m.path,name:m.name,base:m.base.toString()}:null;}
  for(const hook of records.slice(0,limit)){
    const row={stage:hook.stage,installedPath:hook.modulePath,moduleBase:hook.moduleBase,
      installedBuildId:hook.moduleBuildId,entry:hook.entry.toString()};
    try{
      row.currentBaseOwner=owner(parsePointer(hook.moduleBase));
      row.currentEntryOwner=owner(hook.entry);
      const range=process.findRangeByAddress(hook.entry);
      row.entryMapped=!!range;
      row.currentRange=range?{base:range.base.toString(),size:range.size,protection:range.protection}:null;
      row.entryExecutable=!!range&&range.protection.includes('x');
      row.moduleIdentityMatches=!!row.currentBaseOwner&&!!row.currentEntryOwner&&
        row.currentBaseOwner.base===hook.moduleBase&&row.currentBaseOwner.path===hook.modulePath&&
        row.currentEntryOwner.base===hook.moduleBase&&row.currentEntryOwner.path===hook.modulePath;
      row.currentBuildIdRead=false;
    }catch(e){row.queryError=String(e);}
    rows.push(row);
  }
  return {readOnly:true,nativeCalls:false,codeBytesRead:false,maximumRows:limit,
    originalHookCount:records.length,omitted:Math.max(0,records.length-limit),rows};
}
// END LDC_STOP_MAPPING_DIAGNOSTIC
// BEGIN LDC_SAFE_STOP: uncertain listeners remain strongly owned until provider restart.
function ldcDetachMappedHooks(records,retained,process,parsePointer){
  const summary={maximumChecked:16,total:records.length,detachRequested:0,retained:0,rows:[]};
  for(let index=0;index<records.length;index++){
    const hook=records[index];let row={stage:hook.stage,moduleBase:hook.moduleBase,entry:hook.entry.toString(),action:'retained'};
    try{
      if(index>=16)throw new Error('Hook check bound');
      const snapshot=ldcStopMappingSnapshot([hook],process,parsePointer);row={...snapshot.rows[0],action:'retained'};
      if(row.queryError)throw new Error(row.queryError);
      if(!row.moduleIdentityMatches||!row.entryMapped||!row.entryExecutable||!row.currentRange.protection.includes('r'))throw new Error('Current module/path/base or RX entry mismatch');
      const endRange=process.findRangeByAddress(hook.entry.add(15));
      if(!endRange||endRange.base.toString()!==row.currentRange.base||endRange.size!==row.currentRange.size||endRange.protection!==row.currentRange.protection)throw new Error('Entry patch span crosses current RX range');
      hook.listener.detach();summary.detachRequested++;row.action='detach-requested';
    }catch(e){retained.push(hook);summary.retained++;row.reason=String(e);}
    if(index<16)summary.rows.push(row);
  }
  summary.omitted=Math.max(0,records.length-16);summary.retainedTotal=retained.length;
  summary.fullyDetached=retained.length===0;summary.restoration='provider-restart';
  summary.requiresProviderRestartBeforeScriptUnload=true;
  return summary;
}
// END LDC_SAFE_STOP
function ldcNameLength(tag,longLength){const n=(tag&1)?longLength:tag>>>1;if(!Number.isSafeInteger(n)||n<0||n>256)throw new Error('Name bound');return n;}
function ldcVectorCount(bytes){if(!Number.isSafeInteger(bytes)||bytes<0||bytes%0x110||bytes>0x110*256)throw new Error('ImageParams vector bound');return bytes/0x110;}
function ldcMapCount(n){if(!Number.isSafeInteger(n)||n<0||n>32)throw new Error('Port map bound');return n;}
function ldcAbortRuleCheck(){
  if(ldcNameLength(8,999)!==4||ldcNameLength(1,256)!==256||ldcVectorCount(0)!==0||ldcVectorCount(0x220)!==2||ldcMapCount(32)!==32)throw new Error('LDC rules');
  let cases=5;for(const [fn,n] of [[ldcVectorCount,-1],[ldcVectorCount,1],[ldcVectorCount,0x110*257],[ldcMapCount,33],[ldcMapCount,-1]]){let rejected=false;try{fn(n);}catch(_){rejected=true;}if(!rejected)throw new Error('Missing bound');cases++;}
  let rejected=false;try{ldcNameLength(1,257);}catch(_){rejected=true;}if(!rejected)throw new Error('Missing name bound');
  if(ldcAssertSide(0xed28)!=='input'||ldcAssertSide(0xee84)!=='output')throw new Error('LDC assertion mapping');
  rejected=false;try{ldcAssertSide(0xed2c);}catch(_){rejected=true;}if(!rejected)throw new Error('Unknown assertion accepted');
  if(ldcHookKey('ldc-v1','0x1000')===ldcHookKey('ldc-v1','0x2000')||ldcHookKey('ldc-v1','0x1000')!==ldcHookKey('ldc-v1','0x1000'))throw new Error('Reload hook identity');
  return {passed:true,cases:cases+5};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ldcAbortRuleCheck()));
else{
  ldcAbortRuleCheck();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const hooks=[],retainedHooks=[],installed=new Set(),active=new Map(),last=new Map(),timers=new Set();
  const counts={requests:0,returns:0,assertions:0,missingInput0:0,missingOutput0:0,aborts:0,throws:0,throwsSuppressed:0,errors:0};let stopped=false,sequence=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);j+=next;}}
    throw new Error('Build ID absent');
  }
  function error(stage,e){counts.errors++;send({event:'ldc-abort-observer-error',stage,error:String(e)});}
  function name(p){const tag=p.readU8(),n=ldcNameLength(tag,(tag&1)?Number(p.add(8).readU64()):0);if(!n)return '';const data=(tag&1)?p.add(16).readPointer():p.add(1),bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0);return nul===0?'':data.readUtf8String(nul<0?n:nul);}
  function cString(p){const range=Process.findRangeByAddress(p);if(!range||!range.protection.includes('r'))throw new Error('Type name unreadable');const n=Math.min(256,Number(range.base.add(range.size).sub(p).toString())),bytes=new Uint8Array(p.readByteArray(n)),nul=bytes.indexOf(0);if(nul<0)throw new Error('Type name bound');return nul===0?'':p.readUtf8String(nul);}
  function address(p){const result={raw:p.toString()};try{p=p.strip();}catch(_){}result.address=p.toString();try{const m=Process.findModuleByAddress(p);if(m){result.path=m.path;result.offset=p.sub(m.base).toString();}}catch(e){result.readError=String(e);}return result;}
  function nextNode(node,end){let p=node;const right=node.add(8).readPointer();if(!right.isNull()){p=right;for(let i=0;i<64;i++){const left=p.readPointer();if(left.isNull())return p;p=left;}}else{for(let i=0;i<64;i++){const parent=p.add(16).readPointer();if(parent.equals(end)||!parent.add(8).readPointer().equals(p))return parent;p=parent;}}throw new Error('Port iterator bound');}
  function ports(map){
    const size=ldcMapCount(Number(map.add(16).readU64())),end=map.add(8),items=[],seen=new Set();let node=map.readPointer();
    for(let i=0;i<size;i++){if(node.isNull()||node.equals(end)||seen.has(node.toString()))throw new Error('Port iterator shape');seen.add(node.toString());const begin=node.add(0x28).readPointer(),finish=node.add(0x30).readPointer(),count=ldcVectorCount(Number(finish.sub(begin).toString())),samples=[];
      for(let j=0;j<Math.min(count,2);j++){const image=begin.add(j*0x110);samples.push({address:image.toString(),format:image.readU32(),width:image.add(4).readU32(),height:image.add(8).readU32(),headU32AtC:image.add(0xc).readU32(),metadata40:image.add(0x40).readPointer().toString(),metadata50:image.add(0x50).readPointer().toString()});}
      items.push({port:node.add(0x20).readU32(),buffers:count,samples});node=nextNode(node,end);}
    if(!node.equals(end))throw new Error('Port map size mismatch');return {address:map.toString(),size,ports:items};
  }
  function trace(context){try{return Thread.backtrace(context,Backtracer.ACCURATE).slice(0,32).map(address);}catch(e){return {readError:String(e)};}}
  function stack(context){
    const result={sp:context.sp.toString(),maxBytes:0x1000,words:[],framePointers:[]};
    try{const range=Process.findRangeByAddress(context.sp);if(!range||!range.protection.includes('r'))throw new Error('Stack unreadable');const remaining=Number(range.base.add(range.size).sub(context.sp).toString()),n=Math.min(0x1000,remaining);for(let i=0;i+8<=n;i+=8)result.words.push(context.sp.add(i).readPointer().toString());}catch(e){result.stackReadError=String(e);}
    try{let fp=context.x29;const seen=new Set();for(let i=0;i<16;i++){const key=fp.toString();if(seen.has(key)||fp.compare(context.sp)<0||Number(fp.sub(context.sp).toString())>0x10000)break;seen.add(key);const parent=fp.readPointer(),lr=fp.add(8).readPointer();result.framePointers.push({fp:key,parent:parent.toString(),lr:address(lr)});if(parent.compare(fp)<=0)break;fp=parent;}}catch(e){result.fpReadError=String(e);}
    return result;
  }
  function keepHook(m,stage,p,listener){
    hooks.push({moduleBase:m.base.toString(),modulePath:m.path,moduleBuildId:ldcAbortSpecs[m.name].id,entry:p,stage,listener:Interceptor.attach(p,listener)});
    installed.add(ldcHookKey(stage,m.base));
  }
  function removeHooks(m){
    const base=m.base.toString();
    for(let i=hooks.length-1;i>=0;i--)if(hooks[i].moduleBase===base){
      const hook=hooks.splice(i,1)[0];installed.delete(ldcHookKey(hook.stage,base));
      try{hook.listener.detach();}catch(e){error('unload-hook-'+hook.stage,e);}
    }
    for(const [thread,items] of active)if(items.some(item=>item.moduleBase===base))active.delete(thread);
    for(const [thread,item] of last)if(item.moduleBase===base)last.delete(thread);
    send({event:'ldc-abort-observer-module-removed',path:m.path,base});
  }
  function installAssertions(m,spec){
    for(const site of ldcAssertSpecs){
      const stage='ldc-assert-'+site.side,p=m.base.add(site.va);
      if(installed.has(ldcHookKey(stage,m.base)))continue;
      if(hex(p,16)!==site.head)throw new Error('Wrong entry '+stage);
      keepHook(m,stage,p,{onEnter(){
        const thread=this.threadId,pending=active.get(thread),current=pending&&pending[pending.length-1],request=this.context.x20;
        counts.assertions++;counts[site.side==='input'?'missingInput0':'missingOutput0']++;
        const item={event:'ldc-original-port0-assertion',side:ldcAssertSide(site.va),assertedMissingPort:0,site:address(p),thread,
          request:request.toString(),ldcActive:current||null,lastLdcOnThread:last.get(thread)||null,
          requestMatchesActive:!!current&&current.request===request.toString(),backtrace:trace(this.context)};
        for(const [key,map] of [['input',request],['output',request.add(0x18)]])try{item[key]=ports(map);}catch(e){item[key+'ReadError']=String(e);counts.errors++;}
        send(item);
      }});
      send({event:'ldc-abort-observer-module-ready',stage,path:m.path,base:m.base.toString(),buildId:spec.id,sourceFileSha256:spec.sha,entry:p.toString(),readOnly:true});
    }
  }
  function install(m){
    const spec=ldcAbortSpecs[m.name];if(stopped||!spec||m.path!==spec.path||installed.has(ldcHookKey(spec.stage,m.base)))return;
    try{if(buildId(m)!==spec.id)throw new Error('Wrong identity '+spec.stage);const p=m.base.add(spec.va);if(hex(p,16)!==spec.head)throw new Error('Wrong entry '+spec.stage);
      const listener=spec.stage==='ldc-v1'?{
        onEnter(args){this.thread=this.threadId;this.started=Date.now();this.detail={id:++sequence,thread:this.thread,moduleBase:m.base.toString(),object:args[0].toString(),request:args[1].toString(),caller:address(this.returnAddress)};counts.requests++;const pending=active.get(this.thread)||[];pending.push(this.detail);active.set(this.thread,pending);last.set(this.thread,this.detail);if(last.size>64)last.delete(last.keys().next().value);
          for(const [key,read] of [['instance',()=>name(args[0].add(0x88))],['input',()=>ports(args[1])],['output',()=>ports(args[1].add(0x18))],['requestU32At48',()=>args[1].add(0x48).readU32()],['timestamp58',()=>args[1].add(0x58).readU64().toString()]])try{this.detail[key]=read();}catch(e){this.detail[key+'ReadError']=String(e);counts.errors++;}
          this.detail.metadataContentRead=false;this.detail.instanceIsOriginalGraphNodeName=true;send({event:'ldc-original-v1-enter',...this.detail});},
        onLeave(ret){counts.returns++;send({event:'ldc-original-v1-return',...this.detail,status:ret.toInt32(),rawReturn:ret.toString(),elapsedMs:Date.now()-this.started});const pending=active.get(this.thread);if(pending){pending.pop();if(!pending.length)active.delete(this.thread);}}
      }:{onEnter(args){
        const abort=spec.stage==='abort';if(abort)counts.aborts++;else{counts.throws++;if(counts.throws>32){counts.throwsSuppressed++;return;}}
        const thread=this.threadId,pending=active.get(thread),current=pending&&pending[pending.length-1];const item={event:abort?'ldc-observed-abort':'ldc-observed-cxa-throw',thread,caller:address(this.returnAddress),ldcActive:current||null,lastLdcOnThread:last.get(thread)||null,backtrace:trace(this.context),stack:stack(this.context)};
        if(!abort){item.exception=args[0].toString();item.typeInfo=args[1].toString();item.destructor=address(args[2]);try{item.typeName=cString(args[1].add(8).readPointer());}catch(e){item.typeNameReadError=String(e);}}
        send(item);
      }};
      keepHook(m,spec.stage,p,listener);send({event:'ldc-abort-observer-module-ready',stage:spec.stage,path:m.path,base:m.base.toString(),buildId:spec.id,sourceFileSha256:spec.sha,entry:p.toString(),readOnly:true});
      if(spec.stage==='ldc-v1')installAssertions(m,spec);
    }catch(e){error('install-'+spec.stage,e);}
  }
  // No lookup/interception inside the synchronous loader notification.
  const watcher=Process.attachModuleObserver({onAdded(m){if(!ldcAbortSpecs[m.name]||m.path!==ldcAbortSpecs[m.name].path)return;const timer=setTimeout(()=>{timers.delete(timer);if(stopped)return;const current=Process.findModuleByAddress(m.base);if(current&&current.base.equals(m.base))install(current);},100);timers.add(timer);},onRemoved(m){if(!stopped&&ldcAbortSpecs[m.name]&&m.path===ldcAbortSpecs[m.name].path)removeHooks(m);}});
  send({event:'ldc-abort-observer-ready',readOnly:true,nativeCalls:false,exportLookup:false,waitsForOriginalPlugins:true,ruleCheck:ldcAbortRuleCheck()});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();const detachSummary=ldcDetachMappedHooks(hooks,retainedHooks,Process,ptr);hooks.length=0;return {readOnly:true,counts,installed:Array.from(installed),active:Array.from(active.entries()),detachSummary,imageQualityAccepted:false};}};
}
