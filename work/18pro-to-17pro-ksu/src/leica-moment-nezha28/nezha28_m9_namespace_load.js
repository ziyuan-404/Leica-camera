'use strict';
// Explicit rpc.load/register only. No ModuleObserver or JS native-loader replacement.
const M9_ROOT='/data/vendor/camera/leica-moment-nezha28/m9-runtime';
const HELPER_ORIGINAL='/odm/lib64/libmetadataHelper.so';
const HELPER_PATH_HEX='2f6f646d2f6c696236342f6c69626d6574616461746148656c7065722e736f00';
const PLUGIN_ORIGINAL='/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so';
const SHIM_ID='b7674f701f631626149b952aa56f82d23e4b1658';
const SHIM_SHA256='8a41d498129374c83d116e9ca2dd875163d30786a932e095719d30e2becfedd8';
const QNN=[['libQnnHtp.so','044fa30a8c20befb','QnnInterface_getProviders'],
  ['libQnnSystem.so','ccf07da702264f01','QnnSystemInterface_getProviders'],
  ['libQnnHtpV81Stub.so','28c6bd2fd3fb1082','stubLoadTransportFuncs']];
const HELPER_CALLS=[{call:0xc2a4,returned:0xc2a8,bl:0x940004c7,flagsAt:0xc294},
  {call:0xaed8,returned:0xaedc,bl:0x940009ba,flagsAt:0xaed4}];
function redirectHelper(path,relativeReturn,flags){return path===HELPER_ORIGINAL&&flags===0x102&&HELPER_CALLS.some(site=>site.returned===relativeReturn);}
function helperPathBytes(value){return value===HELPER_PATH_HEX;}
function redirectPlugin(path,relativeReturn){return path===PLUGIN_ORIGINAL&&relativeReturn===0x28180;}
function ruleCheck(){
  for(const site of HELPER_CALLS)if(!redirectHelper(HELPER_ORIGINAL,site.returned,0x102))throw new Error('Original helper caller');
  for(const pair of [[HELPER_ORIGINAL,0xaee0,0x102],[HELPER_ORIGINAL,0xc2ac,0x102],
      ['/vendor/lib64/libmetadataHelper.so',0xaedc,0x102],['/odm/lib64/libmicamera_adapter.so',0xc2a8,0x102],
      [HELPER_ORIGINAL,0xc2a8,2],[HELPER_ORIGINAL,0xaedc,0x100],[HELPER_ORIGINAL+'.extra',0xc2a8,0x102]])
    if(redirectHelper(...pair))throw new Error('Redirect scope');
  if(!redirectPlugin(PLUGIN_ORIGINAL,0x28180))throw new Error('Original plugin caller');
  for(const pair of [[PLUGIN_ORIGINAL,0x28184],[PLUGIN_ORIGINAL+'.extra',0x28180],['/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so',0x28180]])
    if(redirectPlugin(...pair))throw new Error('Plugin redirect scope');
  if(!helperPathBytes(HELPER_PATH_HEX))throw new Error('Exact helper bytes');
  for(const wrong of [HELPER_PATH_HEX.slice(0,-2)+'01','00'+HELPER_PATH_HEX.slice(2),HELPER_PATH_HEX+'00'])
    if(helperPathBytes(wrong))throw new Error('Exact helper NUL/bytes bound');
  return {passed:true,cases:17};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  const retained=[],handles=[],observations=[],counts={};
  let loaded=false,stopped=false,errors=0,loaderState=null,bridge=null;
  function ctext(s){const p=Memory.allocUtf8String(s);retained.push(p);return p;}
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(module){
    const b=module.base;
    if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64 LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF note bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('Malformed note');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent '+module.path);
  }
  function guard(module,id,va,bytes){
    if(buildId(module)!==id||hex(module.base.add(va),16)!==bytes)throw new Error('Exact ELF/entry guard '+module.path+' '+va.toString(16));
    return module.base.add(va);
  }
  function exactModule(path,id){
    const found=Process.enumerateModules().filter(m=>m.path===path);
    if(found.length!==1||buildId(found[0])!==id)throw new Error('Private module path/identity '+path);
    return found[0];
  }
  function globalQnn(){return Process.enumerateModules().filter(m=>m.name.startsWith('libQnn')&&!m.path.startsWith(M9_ROOT+'/'))
    .map(m=>({path:m.path,base:m.base.toString(),id:buildId(m)}));}
  function helperIdentity(plugin,helper,metatag){
    const rows=[],risks=[];
    function owner(address){const m=Process.findModuleByAddress(address);return m?{path:m.path,base:m.base.toString(),va:address.sub(m.base).toString()}:null;}
    function check(module,va,expectedModule,expectedVa,label){
      const address=module.base.add(va),actual=address.readPointer(),expected=expectedModule.base.add(expectedVa),matches=actual.equals(expected);
      rows.push({label,address:address.toString(),actual:actual.toString(),owner:owner(actual),expected:expected.toString(),matches});
      if(!matches)risks.push(label);
    }
    check(plugin,0x10b48,plugin,0x14198,'ST client guard GOT');
    check(plugin,0x10b50,plugin,0x14180,'ST client GOT');
    for(const [va,target,label] of [[0x48ff8,0x48758,'Qcom vtable GOT'],[0x49000,0x48cc8,'manager vtable GOT'],
        [0x49008,0x4535c,'manager destructor GOT'],[0x49010,0x48cf8,'helper owner vtable GOT'],
        [0x49158,0x45340,'manager constructor GOT'],[0x49048,0x183d0,'GetMetaData GOT'],
        [0x48790,0x1a344,'GetAndroidJpegOrientation slot'],[0x48a28,0x277dc,'GetRealCCT slot'],
        [0x48a30,0x2a73c,'GetImgName slot'],[0x48ae0,0x3be10,'GetAECFrameControl slot'],
        [0x48ce8,0x453f8,'manager Init slot'],[0x48cf0,0x45404,'manager GetMetadataHelper slot']])
      check(helper,va,helper,target,label);
    if(!metatag||metatag.path!==M9_ROOT+'/lib/libmetatagwrapper.so'||buildId(metatag)!=='1e4324525c32df80ae4613d9f2a0210d')
      risks.push('source MetaTagWrapper identity');
    if(metatag){
      check(helper,0x49078,metatag,0x8448,'source MetaTagWrapper getInstance GOT');
      check(helper,0x49080,metatag,0x8a10,'source MetaTagWrapper lookup GOT');
    }
    const client=plugin.base.add(0x14180),manager=client.add(8).readPointer(),active=client.add(16).readS32();
    const state={address:client.toString(),guard:plugin.base.add(0x14198).readU64().toString(),
      handle:client.readPointer().toString(),manager:manager.toString(),managerOwner:owner(manager),active};
    if(active!==0){
      if(active!==1||!manager.equals(helper.base.add(0x4c468)))risks.push('ST client already uses another manager');
      else{
        check(helper,0x4c468,helper,0x48cd8,'live manager vptr');
        const object=manager.add(8).readPointer();state.helperObject=object.toString();
        if(!object.isNull()){
          const vptr=object.readPointer();state.helperVptr=vptr.toString();state.helperVptrOwner=owner(vptr);
          if(!vptr.equals(helper.base.add(0x48768)))risks.push('live helper vptr');
        }
      }
    }
    return {event:'m9-source-helper-identity',passed:risks.length===0,risks,rows,sourceClient:state,readonly:true};
  }
  function string(p){
    if(p.isNull())throw new Error('Null string');
    const first=p.readU8(),long=(first&1)!==0,n=long?Number(p.add(8).readU64()):first>>>1;
    if(!Number.isInteger(n)||n<0||n>192)throw new Error('Bounded factory string');
    return n===0?'':(long?p.add(16).readPointer():p.add(1)).readUtf8String(n);
  }
  function swapGot(address,expected,replacement){
    const range=Process.findRangeByAddress(address);
    if(!range||range.protection.includes('x')||address.add(8).compare(range.base.add(range.size))>0||
        address.toUInt32()%8!==0||!address.readPointer().equals(expected))throw new Error('Exact GOT pointer/range guard');
    const page=address.sub(address.toUInt32()%Process.pageSize),protection=range.protection;
    if(!Memory.protect(page,Process.pageSize,'rw-'))throw new Error('GOT temporary RW denied');
    try{
      if(!address.readPointer().equals(expected))throw new Error('GOT changed before write');
      address.writePointer(replacement);
    }finally{if(!Memory.protect(page,Process.pageSize,protection))throw new Error('GOT original protection restore failed');}
    if(!address.readPointer().equals(replacement))throw new Error('GOT write did not persist');
    return {page:page.toString(),originalProtection:protection,restoredProtection:Process.findRangeByAddress(address).protection};
  }
  function bridgeStats(){
    if(!bridge)return null;
    const labels=['total','privateAttempts','privateSuccess','privateFailure','forwarded','active'];
    const read=offset=>Object.fromEntries(labels.map((name,i)=>[name,bridge.stats.add((i+offset)*8).readU64().toString()]));
    return {...read(0),helper:read(6)};
  }
  function observe(module,id,label,va,bytes,argc){
    const address=guard(module,id,va,bytes);
    observations.push(Interceptor.attach(address,{
      onEnter(args){this.arguments=Array.from({length:argc},(_,i)=>args[i].toString());this.started=Date.now();
        this.caller=this.returnAddress.toString();counts[label+':enter']=(counts[label+':enter']||0)+1;
        send({event:'m9-original-enter',label,thread:this.threadId,caller:this.caller,arguments:this.arguments});
        this.planeObserver=globalThis.nezha28DipsPlaneObserver;
        if(this.planeObserver)this.planeState=this.planeObserver.enter(label,args,this.threadId);},
      onLeave(ret){const status=ret.toInt32();counts[label+':'+status]=(counts[label+':'+status]||0)+1;
        send({event:'m9-original-return',label,thread:this.threadId,caller:this.caller,status,rawReturn:ret.toString(),
          elapsedMs:Date.now()-this.started,arguments:this.arguments});
        if(this.planeObserver)this.planeObserver.leave(label,this.planeState,status);}
    }));
  }
  rpc.exports={
    load(mode='private'){
      if(stopped)throw new Error('Trial already stopped');
      if(loaded)throw new Error('Namespace already loaded; never register duplicate providers');
      if(mode!=='private'&&mode!=='shared')throw new Error('QNN mode must be private or shared');
      const engine=Process.getModuleByName('libmialgoengine.so');
      if(engine.path!=='/odm/lib64/libmialgoengine.so'||buildId(engine)!=='4005a05d8f264351c50719b41e5ebb60')throw new Error('Current target engine identity');
      const before=globalQnn();
      // Resolve platform APIs here, outside every native loader/onAdded callback.
      const libdl=Module.load('libdl_android.so');
      const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
      const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
      const dlopenAddress=Module.getGlobalExportByName('dlopen');
      const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
      const symbol=new NativeFunction(Module.getGlobalExportByName('dlsym'),'pointer',['pointer','pointer']);
      const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
      function lastError(){const p=error();return p.isNull()?'no dlerror':p.readCString(2048);}
      const directory=M9_ROOT+'/lib';
      // Empty shared-mode search path prevents private QNN copies from shadowing the linked original runtime.
      const ns=create(ctext('nezha28_m9_original_trial'),ctext(mode==='shared'?'':directory),ctext(''),1,ctext(M9_ROOT),ptr(0));
      if(ns.isNull())throw new Error('Namespace: '+lastError());
      const shared=['libc.so','libm.so','libdl.so','liblog.so','libz.so','libcutils.so','libutils.so','libcamera_metadata.so',
        'libcom.xiaomi.pluginutils.so','libcom.xiaomi.metadatautils.so','libcom.xiaomi.debug.so','com.xiaomi.camdfx.so','libcamlog.so',
        'libcom.xiaomi.cam.miexifmgr.so','libcameraopt_stub.so','libc++.so','libOpenCL.so','libcdsprpc.so','libmicamera_adapter.so'];
      if(mode==='shared')shared.push(...QNN.map(row=>row[0]));
      if(!link(ns,ptr(0),ctext(shared.join(':'))))throw new Error('Namespace link: '+lastError());
      const ext=Memory.alloc(48);retained.push(ext);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);
      const qnnOrigins=[];
      for(const [file,id,entry] of QNN){
        const path=mode==='shared'?file:directory+'/'+file,handle=load(ctext(path),2,ext);
        if(handle.isNull())throw new Error('QNN '+mode+' load '+file+': '+lastError());
        handles.push({file,handle});
        const expectedPath=(mode==='shared'?'/odm/lib64':directory)+'/'+file,module=exactModule(expectedPath,id);
        const address=symbol(handle,ctext(entry));
        if(address.isNull()||!Process.findModuleByAddress(address)?.base.equals(module.base))throw new Error('Actual QNN handle origin '+file);
        qnnOrigins.push({file,path:module.path,base:module.base.toString(),id,entry,entryAddress:address.toString()});
      }
      const privateFiles=mode==='shared'?['libc++_shared.so','libmialgo_utils.so','libLMSceneSeg.so',
        'libmetatagwrapper.so','libmetadataHelper.so','libmialgo_styletrans.so','com.xiaomi.plugin.legendST.so']:
        ['libmetadataHelper.so','com.xiaomi.plugin.legendST.so'];
      for(const file of privateFiles){
        const handle=load(ctext(directory+'/'+file),2,ext);
        if(handle.isNull())throw new Error('Private load '+file+': '+lastError());
        handles.push({file,handle});
      }
      const pluginId='610bba80296baa57f128bbc721436157',styleId='f785fa644b7e5d83b1d047efa44b742743b34934';
      const plugin=exactModule(directory+'/com.xiaomi.plugin.legendST.so',pluginId);
      const helper=exactModule(directory+'/libmetadataHelper.so','f104c12664f3260b6238fe1901654a59');
      // The customizer namespace may also map the same original wrapper path; follow this helper's actual import.
      const metatag=Process.findModuleByAddress(helper.base.add(0x49078).readPointer());
      const style=exactModule(directory+'/libmialgo_styletrans.so',styleId);
      const connect=guard(plugin,pluginId,0x8160,'3f2303d5fd7bbea9f30b00f9fd030091');
      const getInstance=guard(helper,'f104c12664f3260b6238fe1901654a59',0x45960,'3f2303d5fd7bbea9f30b00f9fd030091');
      for(const site of HELPER_CALLS)if(plugin.base.add(site.call).readU32()!==site.bl||plugin.base.add(site.flagsAt).readU32()!==0x52802041)
        throw new Error('Original absolute dlopen callsite/flags '+site.call.toString(16));
      const originalPathHex=hex(plugin.base.add(0x32df),HELPER_ORIGINAL.length+1);
      if(!helperPathBytes(originalPathHex))throw new Error('Original absolute helper path bytes '+originalPathHex);
      observe(plugin,pluginId,'legendST-initialize',0x8c00,'3f2303d5fd7bbea9f44f01a9fd030091',3);
      observe(plugin,pluginId,'legendST-process-v1',0x9288,'3f2303d5fd7bbaa9fc6f01a9fa6702a9',2);
      observe(style,styleId,'DIPS-Init',0x474358,'fd7bbaa9fc6f01a9fa6702a9f85f03a9',2);
      observe(style,styleId,'DIPS-Run',0x4751d4,'ff4306d1fd7b14a9fcab00f9f85f16a9',2);
      observe(style,styleId,'DIPS-Unit',0x474e94,'ff4305d1fd7b11a9fc5f12a9f65713a9',1);
      const after=globalQnn();
      if(mode==='private'&&JSON.stringify(before)!==JSON.stringify(after))throw new Error('Default QNN identity changed');
      if(mode==='shared'){
        for(const prior of before)if(!after.some(item=>JSON.stringify(item)===JSON.stringify(prior)))throw new Error('Existing default QNN changed');
        for(const item of after)if(!before.some(prior=>JSON.stringify(item)===JSON.stringify(prior))&&
            !qnnOrigins.some(origin=>origin.path===item.path&&origin.base===item.base&&origin.id===item.id))throw new Error('Unrelated default QNN added');
        if(Process.enumerateModules().some(module=>QNN.some(row=>row[0]===module.name)&&module.path.startsWith(M9_ROOT+'/')))
          throw new Error('Private QNN shadowed shared runtime');
      }
      const helperBindings=helperIdentity(plugin,helper,metatag);send(helperBindings);
      loaded=true;
      loaderState={engine,plugin,pluginId,helper,metatag,connect,ext,load,dlopenAddress,directory,mode};
      const result={event:'m9-namespace-loaded',pid:Process.id,namespace:ns.toString(),privateRoot:M9_ROOT,
        pluginBase:plugin.base.toString(),miviconnect:connect.toString(),sourceHelperGetInstance:getInstance.toString(),
        handle:handles.find(h=>h.file===plugin.name).handle.toString(),qnnMode:mode,qnnOrigins,globalQnnBefore:before,globalQnnAfter:after,
        helperBindings,registered:false,graphTested:false,dipsExecuted:false,requiresProviderRestartBeforeScriptUnload:true};
      send(result);return result;
    },
    register(){
      if(stopped||!loaded||bridge)throw new Error('Load once before arming factory once');
      const s=loaderState,utils=Process.getModuleByName('libcom.xiaomi.pluginutils.so');
      const helperBindings=helperIdentity(s.plugin,s.helper,s.metatag);send(helperBindings);
      if(!helperBindings.passed)throw new Error('Source helper identity rejected: '+helperBindings.risks.join(', '));
      if(utils.path!=='/odm/lib64/libcom.xiaomi.pluginutils.so')throw new Error('Target pluginutils path');
      const utilsId='38901992031c2fd9a124c8ea8c6a9853';
      const originalDLibrary=guard(utils,utilsId,0x28138,'3f2303d5fd7bbca9f70b00f9f65702a9');
      const confirm=guard(utils,utilsId,0x2c860,'3f2303d5ff8302d1fd7b04a9fc6f05a9');
      const getProvider=guard(s.engine,'4005a05d8f264351c50719b41e5ebb60',0xcaa70,'3f2303d5ff4303d1fd7b07a9fc6f08a9');
      if(utils.base.add(0x2817c).readU32()!==0x94017405)throw new Error('Original DLibrary dlopen BL');
      const got=utils.base.add(0x89418),original=got.readPointer();
      if(!original.equals(s.dlopenAddress))throw new Error('Original dlopen GOT identity');
      const helperGot=s.plugin.base.add(0x10d20),helperOriginal=helperGot.readPointer();
      if(!helperOriginal.equals(s.dlopenAddress))throw new Error('Original source ST dlopen GOT identity');
      // Resolve every platform helper before the shim is reachable from native loader callers.
      const callerLoader=Module.findGlobalExportByName('__loader_dlopen');
      if(callerLoader===null)throw new Error('No __loader_dlopen; refuse namespace-losing fallback');
      const namespaceLoader=Module.getGlobalExportByName('android_dlopen_ext');
      const shimPath=s.directory+'/libnezha28_m9_dlopen_shim.so';
      const handle=s.load(ctext(shimPath),2,s.ext);
      if(handle.isNull())throw new Error('Native GOT shim did not load');
      handles.push({file:'libnezha28_m9_dlopen_shim.so',handle});
      const shim=exactModule(shimPath,SHIM_ID);
      const configureAddress=guard(shim,SHIM_ID,0x4478,'e80300aa00008012880200b4610200b4');
      const entry=guard(shim,SHIM_ID,0x4520,'fd7bbea9f44f01a9ff2003d553000090');
      const helperEntry=guard(shim,SHIM_ID,0x4658,'fd7bbea9f30b00f9ff2003d553000090');
      const disableAddress=guard(shim,SHIM_ID,0x47b8,'4800009008a122911ffd9fc848000090');
      const statsAddress=guard(shim,SHIM_ID,0x47e0,'4000009000c02291c0035fd600000000');
      const configure=new NativeFunction(configureAddress,'int',['pointer','pointer','pointer','pointer','pointer','pointer']);
      const disable=new NativeFunction(disableAddress,'uint64',[]),readStats=new NativeFunction(statsAddress,'pointer',[]);
      const expectedReturn=utils.base.add(0x28180);
      const helperReturns=HELPER_CALLS.map(site=>s.plugin.base.add(site.returned));
      if(configure(expectedReturn,...helperReturns,s.ext,callerLoader,namespaceLoader)!==0)throw new Error('Native shim configure rejected');
      bridge={got,original,entry,helperGot,helperOriginal,helperEntry,disable,stats:readStats(),gotRestored:true,helperGotRestored:true};
      // Observe original source/target code only; registration, confirmation and provider selection remain native.
      observe(s.plugin,s.pluginId,'legendST-miviconnect',0x8160,'3f2303d5fd7bbea9f30b00f9fd030091',1);
      const factoryThreads=new Map();
      observations.push(Interceptor.attach(getProvider,{
        onEnter(args){
          this.selected=false;
          try{if(string(args[1])!=='com.xiaomi.plugin.legendST')return;
            this.selected=true;this.self=args[0];this.manager=args[0].add(0xa0);
            this.previous=factoryThreads.get(this.threadId);factoryThreads.set(this.threadId,this.manager.toString());
            counts['legendST-original-factory:enter']=(counts['legendST-original-factory:enter']||0)+1;
            send({event:'m9-original-factory-enter',self:this.self.toString(),pluginManager:this.self.add(0x88).toString(),providerManager:this.manager.toString()});
          }catch(e){errors++;send({event:'m9-factory-read-error',error:String(e)});}
        },
        onLeave(ret){if(!this.selected)return;
          try{const vptr=ret.isNull()?ptr(0):ret.readPointer(),sourceProvider=vptr.equals(s.plugin.base.add(0x10790));
            counts['legendST-original-provider:'+sourceProvider]=(counts['legendST-original-provider:'+sourceProvider]||0)+1;
            send({event:'m9-original-factory-return',provider:ret.toString(),vptr:vptr.toString(),expectedSourceVptr:s.plugin.base.add(0x10790).toString(),sourceProvider});
          }catch(e){errors++;send({event:'m9-provider-read-error',error:String(e)});}
          finally{if(this.previous===undefined)factoryThreads.delete(this.threadId);else factoryThreads.set(this.threadId,this.previous);}
        }
      }));
      observations.push(Interceptor.attach(confirm,{
        onEnter(args){this.selected=factoryThreads.get(this.threadId)===args[0].toString();this.manager=args[0];},
        onLeave(ret){if(!this.selected)return;const raw=ret.toInt32();counts['legendST-original-confirm:'+raw]=(counts['legendST-original-confirm:'+raw]||0)+1;
          send({event:'m9-original-confirm-return',providerManager:this.manager.toString(),rawReturn:raw});}
      }));
      observations.push(Interceptor.attach(originalDLibrary,{
        onEnter(args){this.selected=false;try{this.selected=string(args[0])===PLUGIN_ORIGINAL;}catch(_){}},
        onLeave(ret){if(!this.selected)return;try{send({event:'m9-original-dlibrary-return',wrapper:ret.toString(),handle:ret.isNull()?null:ret.readPointer().toString()});}
          catch(e){errors++;send({event:'m9-dlibrary-read-error',error:String(e)});}}
      }));
      const helperProtection=swapGot(helperGot,helperOriginal,helperEntry);
      bridge.helperGotRestored=false;
      const protection=swapGot(got,original,entry);
      bridge.gotRestored=false;
      const result={event:'m9-original-factory-armed',pid:Process.id,gotAddress:got.toString(),gotOriginal:original.toString(),gotReplacement:entry.toString(),
        expectedReturnAddress:expectedReturn.toString(),exactOriginalPath:PLUGIN_ORIGINAL,privatePluginPath:s.directory+'/com.xiaomi.plugin.legendST.so',
        helperGotAddress:helperGot.toString(),helperGotOriginal:helperOriginal.toString(),helperGotReplacement:helperEntry.toString(),
        exactHelperReturnAddresses:helperReturns.map(p=>p.toString()),exactHelperPath:HELPER_ORIGINAL,helperFlags:0x102,helperProtection,
        helperUsesExplicitSourceNamespace:true,globalDlopenJsHook:false,
        shimBuildId:SHIM_ID,shimSha256:SHIM_SHA256,protection,registered:false,registrationArmed:true,usesRealDLibraryCache:true,
        usesOriginalMiviconnectAndConfirm:true,requiresProviderRestartBeforeScriptUnload:true};
      send(result);return result;
    },
    snapshot(){return {loaded,stopped,errors,counts,bridge:bridgeStats(),gotRestored:bridge?bridge.gotRestored:null,
      helperGotRestored:bridge?bridge.helperGotRestored:null,
      helperBindings:loaderState?helperIdentity(loaderState.plugin,loaderState.helper,loaderState.metatag):null};},
    stop(){stopped=true;
      if(bridge)bridge.disable();
      if(bridge&&!bridge.gotRestored){swapGot(bridge.got,bridge.entry,bridge.original);bridge.gotRestored=true;}
      if(bridge&&!bridge.helperGotRestored){swapGot(bridge.helperGot,bridge.helperEntry,bridge.helperOriginal);bridge.helperGotRestored=true;}
      for(const h of observations)h.detach();observations.length=0;
      // The parent must restart provider before unloading code/namespace handles still held by camera objects.
      return {loaded,errors,counts,residentHandles:handles.map(h=>h.file),globalDlopenJsHook:false,
        bridge:bridgeStats(),gotRestored:bridge?bridge.gotRestored:null,helperGotRestored:bridge?bridge.helperGotRestored:null,
        requiresProviderRestartBeforeScriptUnload:handles.length>0,
        graphTested:false,imageQualityAccepted:false};}
  };
  send({event:'m9-namespace-trial-ready',loadsNothingUntilRpcLoad:true,ruleCheck:ruleCheck()});
}
