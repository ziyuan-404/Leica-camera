'use strict';
/*PURE_UNPACK*/
const bridgeSpec=/*BRIDGE_SPEC*/null;
function bridgeAction(tag,type,count){return tag!==2169569324||type!==0?'reject':count===3464?'expand':count===3468?'pass':'reject';}
// Each original helper invocation owns its scratch until its own original return.
function enterScope(stacks,tid,scope){let stack=stacks.get(tid);if(!stack){stack=[];stacks.set(tid,stack);}if(stack.length>=32)throw Error('scope nesting bound');stack.push(scope);}
function leaveScope(stacks,tid,scope){const stack=stacks.get(tid);if(!stack||stack[stack.length-1]!==scope)throw Error('scope nesting order');stack.pop();if(!stack.length)stacks.delete(tid);scope.scratch=[];}
if(typeof Process==='undefined'){
 module.exports={smartaeUnpack,smartaePack,bridgeAction,enterScope,leaveScope};
}else{
 const states=new Map(),hooks=[];
 const stats={calls:0,active:0,finds:0,converted:0,already3468:0,rejected:0,errors:0,stopped:false,fullyDetached:false};
 const log=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);
 const logTag=Memory.allocUtf8String('LeicaSmartAeBridge');let reports=0;
 function emit(row){if(reports++<80)log(4,logTag,Memory.allocUtf8String(JSON.stringify({timeMs:Date.now(),pid:Process.id,thread:Process.getCurrentThreadId(),...row})));}
 function hex(bytes){return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');}
 function span(p,n,write=false){const a=p.and(ptr('0x00ffffffffffffff')),r=Process.findRangeByAddress(a);if(!r||a.isNull()||!r.protection.includes('r')||(write&&!r.protection.includes('w'))||a.compare(r.base)<0||a.add(n).compare(r.base.add(r.size))>0)throw Error('memory span');return p;}
 const matches=Process.enumerateModules().filter(m=>m.path===bridgeSpec.path);if(matches.length!==1)throw Error('exact source helper path/singleton');
 const helper=matches[0],file=new File(helper.path,'rb');let bytes;try{bytes=file.readBytes(bridgeSpec.bytes+1);}finally{file.close();}
 if(bytes.byteLength!==bridgeSpec.bytes||Checksum.compute('sha256',bytes)!==bridgeSpec.sha256)throw Error('source helper file SHA256');
 if(Memory.scanSync(helper.base,0x1000,bridgeSpec.buildId.match(/../g).join(' ')).length!==1)throw Error('source helper mapped BuildID');
 const attestations=bridgeSpec.entries.map(e=>{if((e.symbol&&!helper.getExportByName(e.symbol).equals(helper.base.add(e.va)))||hex(bytes.slice(e.fileOffset,e.fileOffset+32))!==e.head)throw Error('frozen entry guard');const liveHead=hex(span(helper.base.add(e.va),32).readByteArray(32));return {kind:e.kind,fileHead:e.head,liveHead,liveEntryMatchesFile:liveHead===e.head};});
 function reject(reason){stats.rejected++;if(stats.rejected<=8)emit({event:'smartae-helper-bridge-rejected',reason});}
 try{
  hooks.push(Interceptor.attach(helper.base.add(0x19f38),{
   onEnter(args){
    if(stats.stopped)return;
    this.scope={id:++stats.calls,scratch:[],converted:false};this.tid=Process.getCurrentThreadId();
    try{enterScope(states,this.tid,this.scope);this.entered=true;stats.active++;}
    catch(error){stats.errors++;emit({event:'smartae-helper-bridge-error',error:String(error)});}
   },
   onLeave(ret){if(!this.entered)return;try{leaveScope(states,this.tid,this.scope);}catch(error){stats.errors++;emit({event:'smartae-helper-bridge-error',error:String(error)});}finally{stats.active--;}}
  }));
  hooks.push(Interceptor.attach(helper.base.add(0x18648),{onEnter(){
   if(stats.stopped)return;
   const stack=states.get(Process.getCurrentThreadId()),scope=stack&&stack[stack.length-1];if(!scope)return;
   stats.finds++;
   try{
    const descriptor=span(this.context.sp,32,true),tag=descriptor.readU32(),type=descriptor.add(8).readS32(),count=Number(descriptor.add(16).readU64().toString()),data=descriptor.add(24).readPointer();
    const action=bridgeAction(tag,type,count);
    if(action==='reject'){reject('tag/type/count '+[tag,type,count].join('/'));return;}
    if(action==='pass'){stats.already3468++;return;}
    if(scope.converted){reject('second expansion within helper scope');return;}
    const original=new Uint8Array(span(data,3464).readByteArray(3464));
    const scratch=Memory.alloc(3468);scratch.writeByteArray(smartaeUnpack(original));
    // Keep the allocation rooted before publishing its pointer to the native copy.
    scope.scratch.push(scratch);
    try{descriptor.add(24).writePointer(scratch);descriptor.add(16).writeU64(3468);}
    catch(error){descriptor.add(24).writePointer(data);descriptor.add(16).writeU64(count);throw error;}
    scope.converted=true;stats.converted++;
    if(stats.converted<=24)emit({event:'smartae-helper-local-expanded',id:scope.id,tag,type,inputCount:count,outputCount:3468,metadataUnchanged:true,scopeHeldUntilOriginalReturn:true,sourceOnlyInsertedWord:0});
   }catch(error){stats.errors++;emit({event:'smartae-helper-bridge-error',error:String(error)});}
  }}));
 }catch(error){for(const h of hooks)h.detach();Interceptor.flush();throw error;}
 rpc.exports={stats(){return {...stats,threadScopes:states.size,hooks:hooks.length,attestations};},async stop(){stats.stopped=true;for(let i=0;stats.active&&i<200;i++)await new Promise(resolve=>setTimeout(resolve,10));if(stats.active)return {...stats,requiresRemainLoaded:true};for(const h of hooks.splice(0))h.detach();Interceptor.flush();states.clear();stats.fullyDetached=true;return {...stats,threadScopes:states.size};}};
 send({event:'__leica_ready__',result:{trial:true,helper:helper.path,hooks:hooks.length,originalMetadataUnchanged:true,onlyReturnedLocalDescriptorChanged:true,sourceOnlyInsertedWord:0,attestations}});
}
