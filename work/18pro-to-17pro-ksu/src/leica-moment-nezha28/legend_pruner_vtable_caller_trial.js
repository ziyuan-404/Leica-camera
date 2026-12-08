'use strict';
// Ponytail full: same native Final selector, published through one guarded data slot.
// Explicit RPC load; never invoke the loader from loader/interceptor callbacks.
const LEGEND_PRUNER_ROOT='/data/vendor/camera/leica-moment-nezha28/m9-runtime';
const LEGEND_PRUNER_ENGINE_ID='4005a05d8f264351c50719b41e5ebb60';
const LEGEND_PRUNER_TARGET_ID='588a1d0e6fb12c85b4965a9c6953bb72';
const LEGEND_PRUNER_SOURCE_ID='30642adbe0c90d1e7786bf5ed493b1bc';
const LEGEND_PRUNER_WRAPPER_ID='1e4324525c32df80ae4613d9f2a0210d';
const LEGEND_FINAL_SELECTOR_ID='a3cd2c6dc0cfafd3ffedb353ea4817ecfa5a858e';
const LEGEND_FINAL_SELECTOR_SHA='5148d2a54f9a48325a92bce461c777883344226e3b8f988cf04c89c14ac11a39';
function legendPrunerRoute(name,relativeReturn){
  return relativeReturn===0x170b90&&(name==='legendsnapshot'||name==='legendmonopansnapshot');
}
function legendPrunerRuleCheck(){
  const cases=[['legendsnapshot',0x170b90,true],['legendmonopansnapshot',0x170b90,true],
    ['snapshot',0x170b90,false],['legendmonopansnapshot.extra',0x170b90,false],
    ['legendsnapshot\0',0x170b90,false],['legendsnapshot',0x170aec,false],
    ['',0x170b90,false],['LegendSnapshot',0x170b90,false]];
  for(const [name,ret,want] of cases)if(legendPrunerRoute(name,ret)!==want)throw new Error('Legend pruner route '+name);
  return {passed:true,cases:cases.length};
}
// BEGIN guarded native Final vtable publication candidate.
const legendPrunerVtableSpec={vtable:0x64008,addressPoint:0x64018,slot:0x64048,methodOffset:0x30,original:0x5ba0c,vtableGot:0x644f0,
  targetBuildId:LEGEND_PRUNER_TARGET_ID,engineCaller:0x170b90,slotRelocationType:257};
function legendPrunerPublishSlot(slot,original,entry,setTarget,protect,page,pageSize,protection,state){
  if(!slot.readPointer().equals(original))throw new Error('Original Final slot changed before configure');
  if(setTarget(original)!==0)throw new Error('Native original Final rejected');
  state.targetPrepared=true;
  if(!protect(page,pageSize,'rw-'))throw new Error('Final slot page write protection rejected');
  let failure=null;
  try{
    if(!slot.readPointer().equals(original))throw new Error('Original Final slot changed before publish');
    state.publicationAttempted=true; // Keep ownership even if the write throws after changing memory.
    slot.writePointer(entry);state.published=true;
    if(!slot.readPointer().equals(entry))throw new Error('Final slot publication readback');
  }catch(e){failure=e;}
  try{state.protectionRestored=protect(page,pageSize,protection)===true;}
  catch(e){state.protectionRestored=false;if(!failure)failure=e;}
  if(!state.protectionRestored&&!failure)failure=new Error('Final slot original page protection restore rejected');
  if(failure)throw failure;
  return state;
}
if(typeof module!=='undefined'&&module.exports)module.exports={spec:legendPrunerVtableSpec,publish:legendPrunerPublishSlot,route:legendPrunerRoute};
// END guarded native Final vtable publication candidate.
if(typeof Process==='undefined')console.log(JSON.stringify(legendPrunerRuleCheck()));
else{
  legendPrunerRuleCheck();
  const legendPrunerRetained=[],legendPrunerHandles=[];
  const legendPrunerCounts={targetCalls:0,selected:0,completed:0,skipped:0,errors:0,active:0,observedSourceEntries:0,observedSourceReturns:0};
  let legendPrunerAttempted=false,legendPrunerLoaded=false,legendPrunerStopped=false,legendPrunerHook=null,legendPrunerWatcher=null;
  let legendPrunerSourceObserver=null,legendPrunerDisable=null,legendPrunerCounterAddress=null;
  function legendPrunerText(s){const p=Memory.allocUtf8String(s);legendPrunerRetained.push(p);return p;}
  function legendPrunerHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function legendPrunerId(module){
    const b=module.base;
    if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64 LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF header bounds');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF note bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('Malformed ELF note');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return legendPrunerHex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent '+module.path);
  }
  function legendPrunerModule(path,id){
    const found=Process.enumerateModules().filter(m=>m.path===path);
    if(found.length!==1||legendPrunerId(found[0])!==id)throw new Error('Exact module path/ID '+path);
    return found[0];
  }
  function legendPrunerGuard(module,id,offset,bytes){
    const address=module.base.add(offset);
    if(legendPrunerId(module)!==id||legendPrunerHex(address,16)!==bytes)throw new Error('Exact entry guard '+module.path+' '+offset.toString(16));
    return address;
  }
  function legendPrunerString(p){
    if(p.isNull())throw new Error('Null pipeline string');
    const first=p.readU8(),long=(first&1)!==0,n=long?Number(p.add(8).readU64()):first>>>1;
    if(!Number.isInteger(n)||n<0||n>192)throw new Error('Pipeline string bound');
    return n===0?'':(long?p.add(16).readPointer():p.add(1)).readUtf8String(n);
  }
  function legendPrunerState(args){
    if(args.slice(1).some(p=>p.isNull()))throw new Error('Null original pruner argument');
    const metadata=args[2].readPointer(),owner=args[2].add(8).readPointer();
    if(metadata.isNull())throw new Error('Null original metadata');
    const begin=args[3].readPointer(),end=args[3].add(8).readPointer(),bytes=Number(end.sub(begin));
    if(!Number.isSafeInteger(bytes)||bytes<0||bytes%24!==0||bytes>24*4096)throw new Error('Disabled node vector bound');
    const through=Number(args[4].add(16).readU64()),disabledPorts=Number(args[5].add(16).readU64());
    if(!Number.isSafeInteger(through)||through<0||through>4096||!Number.isSafeInteger(disabledPorts)||disabledPorts<0||disabledPorts>4096)
      throw new Error('Original pruner map bound');
    return {metadata:metadata.toString(),metadataOwner:owner.toString(),disabledNodes:bytes/24,throughPaths:through,disabledPorts};
  }
  function legendPrunerSync(){
    if(legendPrunerCounterAddress)for(const [i,key] of ['targetCalls','selected','completed','skipped','active'].entries()){
      const n=Number(legendPrunerCounterAddress.add(i*8).readU64());if(!Number.isSafeInteger(n))throw new Error('Native counter bound');legendPrunerCounts[key]=n;
    }
    return {...legendPrunerCounts};
  }
  rpc.exports={
    load(){
      if(legendPrunerAttempted||legendPrunerStopped)throw new Error('Load once; restart provider before retry/unload');
      legendPrunerAttempted=true;
      const engine=legendPrunerModule('/odm/lib64/libmialgoengine.so',LEGEND_PRUNER_ENGINE_ID);
      legendPrunerGuard(engine,LEGEND_PRUNER_ENGINE_ID,0x170b8c,'c0023fd6fbef40f97b0100b461230091');
      legendPrunerGuard(engine,LEGEND_PRUNER_ENGINE_ID,0x170b90,'fbef40f97b0100b46123009100008092');
      const libdl=Module.load('libdl_android.so');
      const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
      const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
      const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
      const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
      function lastError(){const p=error();return p.isNull()?'no dlerror':p.readCString();}
      const directory=LEGEND_PRUNER_ROOT+'/lib';
      const namespace=create(legendPrunerText('nezha28_legend_pruner_trial'),legendPrunerText(directory),legendPrunerText(''),1,legendPrunerText(LEGEND_PRUNER_ROOT),ptr(0));
      if(namespace.isNull())throw new Error('Namespace create: '+lastError());
      const shared=['libc.so','libm.so','libdl.so','liblog.so','libz.so','libcutils.so','libutils.so','libcamera_metadata.so',
        'libcom.xiaomi.pluginutils.so','libcom.xiaomi.metadatautils.so','libcom.xiaomi.debug.so','com.xiaomi.camdfx.so','libcamlog.so',
        'libcom.xiaomi.cam.miexifmgr.so','libcameraopt_stub.so','libc++.so','libOpenCL.so','libcdsprpc.so','libmicamera_adapter.so'];
      if(!link(namespace,ptr(0),legendPrunerText(shared.join(':'))))throw new Error('Namespace link: '+lastError());
      const ext=Memory.alloc(48);legendPrunerRetained.push(ext);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(namespace);
      for(const file of ['libmetatagwrapper.so','libmialgoengine_custom.so','libnezha28_legend_final_selector.so']){
        const handle=load(legendPrunerText(directory+'/'+file),2,ext);
        if(handle.isNull())throw new Error('Private load '+file+': '+lastError());
        legendPrunerHandles.push({file,handle});
      }
      legendPrunerModule(directory+'/libmetatagwrapper.so',LEGEND_PRUNER_WRAPPER_ID);
      const source=legendPrunerModule(directory+'/libmialgoengine_custom.so',LEGEND_PRUNER_SOURCE_ID);
      const getInstanceAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x126a4,'3f2303d5fd7bbea9f30b00f9fd030091');
      const getPrunerAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x149c8,'3f2303d5fd7bbea9f30b00f9fd030091');
      const legendAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x510ec,'3f2303d5ffc303d1fd7b09a9fc6f0aa9');
      const sourceFinalAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x64e4c,'3f2303d5ff4302d1fd7b04a9f92b00f9');
      const sourceFinalCallees=[];
      for(const [name,got,va] of [['UltraHDR',0x68818,0x54d60],['SuperHD',0x68810,0x52678],['Legend',0x68808,0x510ec]]){
        const actual=source.base.add(got).readPointer(),expected=source.base.add(va);
        if(!actual.equals(expected))throw new Error('Source Final callee interposition '+name);
        sourceFinalCallees.push({name,got:source.base.add(got).toString(),actual:actual.toString()});
      }
      const getInstance=new NativeFunction(getInstanceAddress,'pointer',[]);
      const getPruner=new NativeFunction(getPrunerAddress,'pointer',['pointer']);
      const manager=getInstance();
      if(!manager.equals(source.base.add(0x6c008))||!manager.readPointer().equals(source.base.add(0x68140)))throw new Error('Source manager singleton/vptr');
      const pruner=getPruner(manager);
      if(pruner.isNull()||!pruner.readPointer().equals(source.base.add(0x68180))||!manager.add(8).readPointer().equals(pruner))throw new Error('Source pruner factory/vptr');
      const selector=legendPrunerModule(directory+'/libnezha28_legend_final_selector.so',LEGEND_FINAL_SELECTOR_ID);
      const prepareAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x449c,'800100b4e80300aa1f0440f200008012');
      const setTargetAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x44fc,'200100b41f2003d56813041008fddfc8');
      const selectAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x4544,'fd7bbea9f30b00f9fd030091ff2003d5');
      const disableAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x46c4,'4800009008611e911ffd9fc848000090');
      const statsAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x46e0,'4000009000801e911f2003d5c0035fd6');
      const prepare=new NativeFunction(prepareAddress,'int',['pointer','pointer','pointer']);
      const setTarget=new NativeFunction(setTargetAddress,'int',['pointer']);
      legendPrunerDisable=new NativeFunction(disableAddress,'uint64',[]);
      const stats=new NativeFunction(statsAddress,'pointer',[]);
      if(prepare(engine.base.add(0x170b90),sourceFinalAddress,pruner)!==0)throw new Error('Native Final prepare rejected');
      legendPrunerCounterAddress=stats();if(legendPrunerCounterAddress.isNull())throw new Error('Native counter address');
      legendPrunerRetained.push(engine,source,selector,manager,pruner,prepare,setTarget,stats,legendPrunerDisable);
      legendPrunerSourceObserver=Interceptor.attach(sourceFinalAddress,{
        onEnter(args){
          this.selected=false;
          try{if(!args[0].equals(pruner))return;const name=legendPrunerString(args[1]);if(!legendPrunerRoute(name,0x170b90))return;
            this.name=name;this.started=Date.now();this.thread=this.threadId;this.arguments=Array.from({length:6},(_,i)=>ptr(args[i]));this.before=legendPrunerState(this.arguments);this.selected=true;legendPrunerCounts.observedSourceEntries++;
            send({event:'legend-pruner-source-final-enter',mode:'complete-source-final',name,thread:this.thread,caller:this.returnAddress.toString(),sourceFinal:sourceFinalAddress.toString(),arguments:this.arguments.map(p=>p.toString()),before:this.before,counts:legendPrunerSync()});
          }catch(e){legendPrunerCounts.errors++;send({event:'legend-pruner-read-error',stage:'source-final-enter',error:String(e)});}
        },
        onLeave(){if(!this.selected)return;try{legendPrunerCounts.observedSourceReturns++;send({event:'legend-pruner-source-return',mode:'complete-source-final',name:this.name,thread:this.thread,sourceReturnType:'void',sourcePruner:pruner.toString(),sourceFunction:sourceFinalAddress.toString(),arguments:this.arguments.map(p=>p.toString()),before:this.before,afterSource:legendPrunerState(this.arguments),elapsedMs:Date.now()-this.started,counts:legendPrunerSync()});}
          catch(e){legendPrunerCounts.errors++;send({event:'legend-pruner-read-error',stage:'source-final-return',error:String(e)});}}
      });
      // Source APIs resolve first. Module notification only schedules installation;
      // the deferred installer retains the existing exact target copy with NOLOAD.
      // BEGIN one guarded target vtable data-slot installation (no target code patch).
      function attachTarget(target){
        if(legendPrunerStopped||legendPrunerHook||target.path!=='/odm/lib64/libmialgoengine_custom.so')return;
        const finalAddress=legendPrunerGuard(target,LEGEND_PRUNER_TARGET_ID,0x5ba0c,'3f2303d5ff0302d1fd7b03a9f92300f9');
        legendPrunerGuard(engine,LEGEND_PRUNER_ENGINE_ID,0x170b6c,'3b0340f9761b40f9e1430a91e2430791');
        legendPrunerGuard(target,LEGEND_PRUNER_TARGET_ID,0x5fdc8,'280000b0087942f9600600f908410091');
        if(!target.base.add(legendPrunerVtableSpec.vtableGot).readPointer().equals(target.base.add(legendPrunerVtableSpec.vtable)))throw new Error('Target pruner factory vtable interposition');
        const slot=target.base.add(legendPrunerVtableSpec.slot),pageSize=Process.pageSize;
        if(!Number.isSafeInteger(pageSize)||pageSize<4096||pageSize>65536||(pageSize&(pageSize-1))!==0)throw new Error('Final slot page size');
        if(!slot.and(ptr(7)).isNull())throw new Error('Final slot alignment');
        const page=slot.and(ptr(pageSize-1).not()),range=Process.findRangeByAddress(slot);
        if(!range||!range.protection.includes('r')||range.protection.includes('x')||page.compare(range.base)<0||
            page.add(pageSize).compare(range.base.add(range.size))>0||slot.add(8).compare(range.base.add(range.size))>0)
          throw new Error('Final vtable slot readable data page');
        const owner=Process.findModuleByAddress(slot),functionOwner=Process.findModuleByAddress(finalAddress),code=Process.findRangeByAddress(finalAddress);
        if(!owner||!owner.base.equals(target.base)||owner.path!==target.path||!functionOwner||!functionOwner.base.equals(target.base)||
            functionOwner.path!==target.path||!code||!code.protection.includes('r')||!code.protection.includes('x')||
            finalAddress.add(16).compare(code.base.add(code.size))>0||!slot.readPointer().equals(finalAddress))
          throw new Error('Exact Final slot/function owner');
        // RTLD_NOW|RTLD_NOLOAD: retain this exact already-loaded target module; never introduce another copy.
        // BEGIN caller-bound NOLOAD: exact target Final anchors its own linker namespace.
        const callerLoader=Module.findGlobalExportByName('__loader_dlopen');
        if(callerLoader===null)throw new Error('No original caller-bound loader');
        const platformDl=legendPrunerModule('/apex/com.android.runtime/lib64/bionic/libdl.so','43bc85b43a74828fb4551ddc0b85d870');
        const platformDlopen=platformDl.getExportByName('dlopen');
        if(!platformDl||!legendPrunerGuard(platformDl,'43bc85b43a74828fb4551ddc0b85d870',0x401c,'3f2303d5fd7bbfa9fd030091ff2003d5').equals(platformDlopen))
          throw new Error('Original platform dlopen owner/ABI');
        legendPrunerGuard(platformDl,'43bc85b43a74828fb4551ddc0b85d870',0x402c,'e2031eaaa2000094fd7bc1a8bf2303d5');
        if(!platformDl.base.add(0x8140).readPointer().equals(callerLoader))throw new Error('Original platform caller loader GOT');
        const callerLoad=new NativeFunction(callerLoader,'pointer',['pointer','int','pointer']);
        const targetHandle=callerLoad(legendPrunerText(target.path),6,finalAddress);
        // END caller-bound NOLOAD: exact target Final anchors its own linker namespace.
        if(targetHandle.isNull())throw new Error('Target NOLOAD native lifetime pin: '+lastError());
        legendPrunerHandles.push({file:'target-custom-NOLOAD',handle:targetHandle});
        const dlsym=new NativeFunction(Module.getGlobalExportByName('dlsym'),'pointer',['pointer','pointer']);
        const resolvedFinal=dlsym(targetHandle,legendPrunerText('_ZN7mialgo223QcomPrunerCustomization14customizeFinalERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEENS1_10shared_ptrI10MiMetadataEERNS1_6vectorIS7_NS5_IS7_EEEERNS1_3mapIS7_NSD_INS_11throughPathENS5_ISI_EEEENS1_4lessIS7_EENS5_INS1_4pairIS8_SK_EEEEEERNSH_IS7_NS1_3setINS_11disablePortENSL_IST_EENS5_IST_EEEESM_NS5_INSN_IS8_SW_EEEEEE'));
        if(!resolvedFinal.equals(finalAddress))throw new Error('Target native handle resolves another Final copy');
        const pinned=legendPrunerModule(target.path,LEGEND_PRUNER_TARGET_ID);
        if(!pinned.base.equals(target.base)||!slot.readPointer().equals(finalAddress))throw new Error('Pinned target module/slot changed');
        legendPrunerRetained.push(target,pinned,slot,finalAddress,selectAddress,targetHandle,dlsym,resolvedFinal,callerLoad,platformDl,callerLoader);
        const state={slot,address:finalAddress,original:finalAddress,entry:selectAddress,targetPrepared:false,
          publicationAttempted:false,published:false,armed:false,protectionRestored:false,nativeHandle:targetHandle};
        legendPrunerHook=state; // Ownership is recorded before any slot write, including partial failures.
        try{legendPrunerPublishSlot(slot,finalAddress,selectAddress,setTarget,Memory.protect,page,pageSize,range.protection,state);}
        catch(e){legendPrunerDisable();throw e;}
        state.armed=true;
        send({event:'legend-pruner-target-armed',mode:'complete-source-final',targetPath:target.path,targetBuildId:LEGEND_PRUNER_TARGET_ID,
          targetFinal:finalAddress.toString(),targetVtableAddressPoint:target.base.add(legendPrunerVtableSpec.addressPoint).toString(),
          targetFinalSlot:slot.toString(),slotOffset:legendPrunerVtableSpec.methodOffset,nativeSelector:selectAddress.toString(),
          targetNativeHandle:targetHandle.toString(),targetHandleFinal:resolvedFinal.toString(),noLoadCallerBound:true,noLoadFlags:6,
          namespaceAnchor:{path:target.path,base:target.base.toString(),va:'0x5ba0c',address:finalAddress.toString()},targetOriginalIsDirect:true,targetCodePatched:false,protectionRestored:state.protectionRestored});
      }
      // END one guarded target vtable data-slot installation (no target code patch).
      const targetModules=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/libmialgoengine_custom.so');
      if(targetModules.length>1)throw new Error('Duplicate exact target custom path');
      if(targetModules.length===1)attachTarget(targetModules[0]);
      else legendPrunerWatcher=Process.attachModuleObserver({onAdded(m){
        if(m.path!=='/odm/lib64/libmialgoengine_custom.so')return;
        setTimeout(()=>{
          if(legendPrunerStopped||legendPrunerHook)return;
          try{attachTarget(legendPrunerModule('/odm/lib64/libmialgoengine_custom.so',LEGEND_PRUNER_TARGET_ID));}
          catch(e){legendPrunerCounts.errors++;send({event:'legend-pruner-target-arm-error',error:String(e)});}
        },100);
      }});
      legendPrunerLoaded=true;
      const result={event:'legend-pruner-loaded',pid:Process.id,namespace:namespace.toString(),sourcePath:source.path,sourceBuildId:LEGEND_PRUNER_SOURCE_ID,
        sourceSha256:'515972608e35302dc12bddbe99d9e4b2831b73c957ef1e8c063ad516f27dd500',targetPath:'/odm/lib64/libmialgoengine_custom.so',targetArmed:legendPrunerHook!==null&&legendPrunerHook.armed===true,targetInstallFailed:legendPrunerHook!==null&&legendPrunerHook.armed!==true,waitingForTarget:legendPrunerHook===null,
        expectedCallerReturn:engine.base.add(0x170b90).toString(),sourceManager:manager.toString(),sourcePruner:pruner.toString(),sourceLegend:legendAddress.toString(),sourceFinal:sourceFinalAddress.toString(),sourceFinalCallees,
        selectorPath:selector.path,selectorBuildId:LEGEND_FINAL_SELECTOR_ID,selectorSha256:LEGEND_FINAL_SELECTOR_SHA,
        exactPipelines:['legendsnapshot','legendmonopansnapshot'],usesCompleteSourceFinalForLegend:true,preservesTargetFinalForOtherPipelines:true,appendsNoRules:true,requiresProviderRestartBeforeScriptUnload:true};
      send(result);return result;
    },
    snapshot(){return {loaded:legendPrunerLoaded,stopped:legendPrunerStopped,targetArmed:legendPrunerHook!==null&&legendPrunerHook.armed===true,targetInstallFailed:legendPrunerHook!==null&&legendPrunerHook.armed!==true,counts:legendPrunerSync(),residentHandles:legendPrunerHandles.map(h=>h.file)};},
    // BEGIN provider-restart ownership stop: no uncertain module reads or code/data restoration.
    stop(){
      legendPrunerStopped=true;if(legendPrunerWatcher){legendPrunerWatcher.detach();legendPrunerWatcher=null;}
      const activeAtDisable=legendPrunerDisable?legendPrunerDisable().toString():null;
      return {loaded:legendPrunerLoaded,stopped:true,activeAtDisable,routingDisabled:legendPrunerDisable!==null,
        counts:legendPrunerSync(),countsOwner:'pinned-native-selector',targetCodePatched:false,slotPublished:legendPrunerHook!==null&&legendPrunerHook.published,
        slotPublicationAttempted:legendPrunerHook!==null&&legendPrunerHook.publicationAttempted,
        targetSlotRestored:false,sourceObserverRetained:legendPrunerSourceObserver!==null,fullyDetached:false,
        retainedNativeHandles:legendPrunerHandles.length,residentHandles:legendPrunerHandles.map(h=>h.file),
        requiresProviderRestartBeforeScriptUnload:legendPrunerHandles.length>0,imageQualityAccepted:false,
        stopNativeReadsOnlyPinnedSelectorCounters:true,stopTargetReads:false,stopTargetWrites:false,stopListenerDetachRequested:0};
    }
    // END provider-restart ownership stop: no uncertain module reads or code/data restoration.
  };
  send({event:'legend-pruner-ready',loadsNothingUntilRpcLoad:true,ruleCheck:legendPrunerRuleCheck()});
}
