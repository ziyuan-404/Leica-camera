'use strict';
// Target engine owns 0x50-byte PreProcessInfo; Nezha offcam reads 0x58 bytes.
// Keep the real algorithm and original argument; use target C2/D2 for an owned clone.
const engineSpec={name:'libmialgoengine.so',id:'4005a05d8f264351c50719b41e5ebb60',
  copy:0x111b20,copyHead:'3f2303d5fd7bbca9f85f01a9f65702a9',
  destroy:0x111ca0,destroyHead:'3f2303d5fd7bbea9f44f01a9fd030091',
  requestMapCopy:0x1548c0,requestMapCopyHead:'3f2303d5ff8302d1fd7b04a9fc6f05a9',
  requestDestroy:0x10ac30,requestDestroyHead:'3f2303d5fd7bbda9f50b00f9f44f02a9'};
const pluginSpecs={
  'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',preProcess:0x2e064,request:0x32724},
  'com.xiaomi.plugin.offcammfnr.so':{id:'c2ad6a0b1e2026909ce3e89479173aec',preProcess:0x33dc0,request:0x38480},
  'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',preProcess:0x27b4c,request:0x20548,requestHead:'3f2303d5ffc304d1eb2b0b6de9230c6d'}
};
const sourceHead='3f2303d5e923b96dfd7b01a9fc6f02a9';
const requestHead='3f2303d5fd7bbaa9fc6f01a9fa6702a9';
const vectorSpec={module:'com.xiaomi.plugin.offcamformatconvertor.so',copy:0x2985c,head:'3f2303d5ff4302d1fd7b05a9f85f06a9'};
function stringCount(begin,end){
  const bytes=end-begin;
  if(!Number.isSafeInteger(bytes)||bytes<0||bytes%24!==0||bytes>24*4096)throw new Error('Request string vector bound');
  return bytes/24;
}
function ruleCheck(){
  const assert=(ok)=>{if(!ok)throw new Error('PreProcess ABI rule');};
  assert(engineSpec.copy!==engineSpec.destroy);
  assert(Object.keys(pluginSpecs).length===3);
  for(const s of Object.values(pluginSpecs))assert(s.id.length===32&&s.preProcess%4===0);
  // The extra owner must fit beyond, and never overwrite, the target's raw pointer.
  const bytes=new Uint8Array(0x58);bytes.fill(0xa5,0,0x50);bytes.fill(0,0x50);
  assert(bytes.length===0x58&&bytes[0x48]===0xa5&&bytes[0x4f]===0xa5&&bytes[0x50]===0&&bytes[0x57]===0);
  assert(stringCount(0,0)===0&&stringCount(0x100,0x148)===3);
  for(const pair of [[2,1],[0,1],[0,24*4097]]){let rejected=false;try{stringCount(...pair);}catch(_){rejected=true;}assert(rejected);}
  return {passed:true,cases:10};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 ABI required');
  let engine=null,copy=null,destroy=null,requestMapCopy=null,requestDestroy=null,vectorCopy=null,stopRequested=false,stopped=false,active=0,errors=0;
  const hooks=[],installed=new Set(),requestInstalled=new Set(),counts={enter:0,bridged:0,returned:0,privateNonNull:0,sourceCallerSkipped:0,requestEnter:0,requestBridged:0,requestReturned:0,requestPrivateNonNull:0};
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function error(stage,e){errors++;send({event:'offcam-preprocess-abi-error',stage,error:String(e)});}
  function mapShape(p,offset){
    const map=p.add(offset),begin=map.readPointer(),root=map.add(8).readPointer(),count=Number(map.add(16).readU64());
    if(!Number.isSafeInteger(count)||count<0||count>4096)throw new Error('Port map count bound');
    if(count===0){if(!root.isNull()||!begin.equals(map.add(8)))throw new Error('Empty map sentinel');}
    else if(root.isNull()||!root.add(16).readPointer().equals(map.add(8))||begin.equals(map.add(8)))throw new Error('Map root sentinel');
    return count;
  }
  function finishStop(){
    if(!stopRequested||active!==0||stopped)return;
    stopped=true;for(const h of hooks)h.detach();hooks.length=0;
  }
  function readyEngine(m){
    if(buildId(m)!==engineSpec.id)throw new Error('Wrong target engine identity');
    if(hex(m.base.add(engineSpec.copy),16)!==engineSpec.copyHead||hex(m.base.add(engineSpec.destroy),16)!==engineSpec.destroyHead)throw new Error('Wrong target C2/D2 entry');
    if(hex(m.base.add(engineSpec.requestMapCopy),16)!==engineSpec.requestMapCopyHead||hex(m.base.add(engineSpec.requestDestroy),16)!==engineSpec.requestDestroyHead)throw new Error('Wrong target request clone/destroy entry');
    engine=m;
    copy=new NativeFunction(m.base.add(engineSpec.copy),'void',['pointer','pointer']);
    destroy=new NativeFunction(m.base.add(engineSpec.destroy),'void',['pointer']);
    requestMapCopy=new NativeFunction(m.base.add(engineSpec.requestMapCopy),'void',['pointer','pointer','pointer']);
    requestDestroy=new NativeFunction(m.base.add(engineSpec.requestDestroy),'void',['pointer']);
    send({event:'offcam-preprocess-abi-engine-ready',module:m.name,buildId:engineSpec.id,copy:engineSpec.copy,destroy:engineSpec.destroy});
  }
  // BEGIN JPEG_REQUEST_DIAGNOSTIC: read-only, existing whole-entry hook only.
  const jpegRequestDiagnostics={seen:0,logged:0,errors:0,limit:8,filterChanged:false};
  function diagnosticModule(address){
    const m=Process.findModuleByAddress(address);
    return m?{name:m.name,path:m.path,base:m.base.toString(),offset:address.sub(m.base).toString(),targetEngine:m.base.equals(engine.base)}:null;
  }
  function diagnosticWord(request,offset){
    if(request.isNull())return {read:false,reason:'null-request'};
    const field=request.add(offset),canonical=field.and(ptr('0x00ffffffffffffff'));
    if(!canonical.and(ptr(7)).isNull())return {read:false,reason:'unaligned',address:field.toString()};
    const range=Process.findRangeByAddress(canonical);
    if(!range||!range.protection.includes('r')||!Number.isSafeInteger(range.size)||range.size<8||
      canonical.compare(range.base)<0||canonical.add(8).compare(range.base.add(range.size))>0)
      return {read:false,reason:'unreadable-8-byte-span',address:field.toString()};
    // Only range lookup removes the allocation tag; the actual read preserves it.
    return {read:true,address:field.toString(),value:field.readPointer().toString()};
  }
  function observeJpegRequest(m,entry,args,rawReturn){
    if(m.name!=='com.xiaomi.plugin.offcamjpeg.so')return;
    jpegRequestDiagnostics.seen++;
    if(jpegRequestDiagnostics.logged>=jpegRequestDiagnostics.limit)return;
    jpegRequestDiagnostics.logged++;
    try{
      const rawModule=diagnosticModule(rawReturn),stripAvailable=typeof rawReturn.strip==='function';
      const stripped=stripAvailable?rawReturn.strip():null,strippedModule=stripped?diagnosticModule(stripped):null;
      const originalFilterAllows=!!(rawModule&&rawModule.targetEngine);
      send({event:'offcam-jpeg-request-caller-diagnostic',sequence:jpegRequestDiagnostics.seen,
        thread:Process.getCurrentThreadId(),installedModule:{name:m.name,path:m.path,base:m.base.toString(),buildId:pluginSpecs[m.name].id},
        entry:entry.toString(),currentEntryModule:diagnosticModule(entry),engineBase:engine.base.toString(),
        rawReturn:rawReturn.toString(),rawCaller:rawModule,stripAvailable,
        strippedReturn:stripped?stripped.toString():null,strippedCaller:strippedModule,
        originalFilterAllows,skipReason:originalFilterAllows?null:(rawModule?'raw-caller-other-module':'raw-caller-unmapped'),
        stripWouldAllow:!!(strippedModule&&strippedModule.targetEngine),filterChanged:false,
        request:args[1].toString(),privatePointer70:diagnosticWord(args[1],0x70),
        adjacentWord78:diagnosticWord(args[1],0x78),
        adjacentWord78Meaning:'outside target 0x78-byte request; adjacent word, not a validated target field',
        readsOnly:true,metadataWrite:false});
    }catch(e){
      jpegRequestDiagnostics.errors++;
      try{send({event:'offcam-jpeg-request-caller-diagnostic-error',sequence:jpegRequestDiagnostics.seen,error:String(e),filterChanged:false});}catch(_){}
    }
  }
  // END JPEG_REQUEST_DIAGNOSTIC
  function addRequestPlugin(m){
    if(stopRequested||requestInstalled.has(m.name)||!pluginSpecs[m.name]||!vectorCopy)return;
    try{
      const spec=pluginSpecs[m.name],entry=m.base.add(spec.request);
      if(buildId(m)!==spec.id||hex(entry,16)!==(spec.requestHead||requestHead))throw new Error('Wrong source request identity/entry');
      const h=Interceptor.attach(entry,{
        onEnter(args){
          counts.requestEnter++;
          observeJpegRequest(m,entry,args,this.returnAddress); // JPEG_REQUEST_DIAGNOSTIC_CALL
          const caller=Process.findModuleByAddress(this.returnAddress);
          if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}
          let constructed=false;
          try{
            const original=args[1],inputCount=mapShape(original,0),outputCount=mapShape(original,0x18);
            const begin=original.add(0x30).readPointer(),end=original.add(0x38).readPointer();
            const names=stringCount(0,Number(end.sub(begin).toString()));
            const shadow=Memory.alloc(0x80);shadow.writeByteArray(new Uint8Array(0x80));
            shadow.writePointer(shadow.add(8));shadow.add(0x18).writePointer(shadow.add(0x20));
            this.shadow=shadow;constructed=true;
            Memory.copy(shadow.add(0x48),original.add(0x48),0x30);
            requestMapCopy(shadow,original.readPointer(),original.add(8));
            requestMapCopy(shadow.add(0x18),original.add(0x18).readPointer(),original.add(0x20));
            vectorCopy(shadow.add(0x30),begin,end,names);
            if(mapShape(shadow,0)!==inputCount||mapShape(shadow,0x18)!==outputCount||
              stringCount(0,Number(shadow.add(0x38).readPointer().sub(shadow.add(0x30).readPointer()).toString()))!==names||
              !shadow.add(0x70).readPointer().equals(original.add(0x70).readPointer())||!shadow.add(0x78).readPointer().isNull())throw new Error('Target request clone shape mismatch');
            const privatePtr=shadow.add(0x70).readPointer(),operation=args[0].add(0x8c).readU32();
            this.detail={module:m.name,thread:Process.getCurrentThreadId(),caller:this.returnAddress.sub(engine.base).toString(),original:original.toString(),shadow:shadow.toString(),inputCount,outputCount,names,operation,privatePointer:privatePtr.toString(),privateOwner:'0x0'};
            if(!privatePtr.isNull())counts.requestPrivateNonNull++;
            this.started=Date.now();this.requestBridged=true;active++;counts.requestBridged++;args[1]=shadow;
            send({event:'offcam-request-abi-enter',...this.detail});
          }catch(e){
            if(constructed)try{requestDestroy(this.shadow);}catch(cleanup){error('request-clone-cleanup',cleanup);}
            this.shadow=null;error('request-bridge-'+m.name,e);
          }
        },
        onLeave(ret){
          if(!this.requestBridged)return;
          try{
            send({event:'offcam-request-abi-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started});
            requestDestroy(this.shadow);counts.requestReturned++;
          }catch(e){error('request-destroy-'+m.name,e);}
          finally{this.shadow=null;active--;finishStop();}
        }
      });
      hooks.push(h);requestInstalled.add(m.name);
      send({event:'offcam-request-abi-module-ready',module:m.name,buildId:spec.id,offset:spec.request});
    }catch(e){error('request-install-'+m.name,e);}
  }
  function readyRequestClones(){
    if(!vectorCopy){
      const m=Process.findModuleByName(vectorSpec.module);if(!m)return;
      if(buildId(m)!==pluginSpecs[m.name].id||hex(m.base.add(vectorSpec.copy),16)!==vectorSpec.head)throw new Error('Wrong source string vector clone identity/entry');
      vectorCopy=new NativeFunction(m.base.add(vectorSpec.copy),'void',['pointer','pointer','pointer','uint64']);
    }
    for(const name of Object.keys(pluginSpecs)){const m=Process.findModuleByName(name);if(m)addRequestPlugin(m);}
  }
  function addPlugin(m){
    if(stopRequested||installed.has(m.name)||!pluginSpecs[m.name])return;
    try{
      if(!engine){const e=Process.findModuleByName(engineSpec.name);if(!e)throw new Error('Target engine absent');readyEngine(e);}
      const s=pluginSpecs[m.name],entry=m.base.add(s.preProcess);
      if(buildId(m)!==s.id||hex(entry,16)!==sourceHead)throw new Error('Wrong source plugin identity/entry');
      const h=Interceptor.attach(entry,{
        onEnter(args){
          counts.enter++;
          // Source V1 can call its own preProcess with a correct 0x58 object.
          const caller=Process.findModuleByAddress(this.returnAddress);
          if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}
          let constructed=false;
          try{
            const original=args[1],inputCount=mapShape(original,0),outputCount=mapShape(original,0x18);
            const shadow=Memory.alloc(0x58);shadow.add(0x50).writePointer(ptr(0));
            this.shadow=shadow;
            copy(shadow,original);constructed=true;
            shadow.add(0x50).writePointer(ptr(0));
            if(mapShape(shadow,0)!==inputCount||mapShape(shadow,0x18)!==outputCount||
              !shadow.add(0x30).readPointer().equals(original.add(0x30).readPointer())||
              !shadow.add(0x38).readPointer().equals(original.add(0x38).readPointer())||
              !shadow.add(0x40).readPointer().equals(original.add(0x40).readPointer())||
              !shadow.add(0x48).readPointer().equals(original.add(0x48).readPointer()))throw new Error('Target clone shape mismatch');
            const privatePtr=shadow.add(0x48).readPointer(),operation=args[0].add(0x8c).readU32();
            this.detail={module:m.name,thread:Process.getCurrentThreadId(),caller:this.returnAddress.sub(engine.base).toString(),original:original.toString(),shadow:shadow.toString(),inputCount,outputCount,operation,privatePointer:privatePtr.toString(),privateOwner:'0x0'};
            if(!privatePtr.isNull())counts.privateNonNull++;
            this.started=Date.now();this.bridged=true;active++;counts.bridged++;args[1]=shadow;
            send({event:'offcam-preprocess-abi-enter',...this.detail});
          }catch(e){
            if(constructed)try{destroy(this.shadow);}catch(cleanup){error('clone-cleanup',cleanup);}
            this.shadow=null;error('bridge-'+m.name,e);
          }
        },
        onLeave(ret){
          if(!this.bridged)return;
          try{
            send({event:'offcam-preprocess-abi-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started});
            destroy(this.shadow);counts.returned++;
          }catch(e){error('destroy-'+m.name,e);}
          finally{this.shadow=null;active--;finishStop();}
        }
      });
      hooks.push(h);installed.add(m.name);
      send({event:'offcam-preprocess-abi-module-ready',module:m.name,path:m.path,buildId:s.id,offset:s.preProcess});
    }catch(e){error('install-'+m.name,e);}
  }
  // Validate the clone implementation before installing any source hook.
  const currentEngine=Process.findModuleByName(engineSpec.name);
  if(!currentEngine)throw new Error('Target engine must already be loaded');
  readyEngine(currentEngine);
  const watcher=Process.attachModuleObserver({onAdded(m){setImmediate(()=>{
    if(stopRequested)return;const current=Process.findModuleByName(m.name);if(current&&current.base.equals(m.base)){
      addPlugin(current);if(pluginSpecs[m.name])try{readyRequestClones();}catch(e){error('request-clones-ready',e);}
    }
  });}});
  send({event:'offcam-preprocess-abi-ready',loadsNoPlugins:true,originalAlgorithm:true,ruleCheck:ruleCheck(),privatePointerLifetime:'borrowed; M3 trial only, M9 retention still requires validation'});
  rpc.exports={stop(){stopRequested=true;watcher.detach();finishStop();return {stopped,deferred:!stopped,active,errors,counts,installed:Array.from(installed),requestInstalled:Array.from(requestInstalled),imageQualityAccepted:false,jpegRequestDiagnostics};}};
}
