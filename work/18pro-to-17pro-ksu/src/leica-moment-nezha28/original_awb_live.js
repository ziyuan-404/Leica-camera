const liveState=Memory.alloc(8388608);liveState.writeByteArray(new Uint8Array(8388608));
let liveQueryThunk=null,liveSceneKey=null,liveQueryAddress=null,liveSceneName=null;
let liveCodeModule=null,liveTimer=null,liveCounter=null;
function liveStats(){return [0,2,3].map(camera=>({camera,values:Array.from({length:15},(_,f)=>liveCounter(camera,f))}));}
rpc.exports={load(){
 frameInitialize();
 const power=privateFactoryModule('/vendor/lib64/libcameraopt.so',liveExtraSpec.powerId);
 const pool=privateFactoryModule('/odm/lib64/libmicamGlobalPool.so',liveExtraSpec.poolId);
 const release=pool.enumerateImports().filter(x=>x.name==='_ZNSt3__119__shared_weak_count14__release_weakEv');
 if(release.length!==1)throw Error('Unique pool C++ runtime');
 const cpp=Process.findModuleByAddress(release[0].address);
 if(!cpp||!liveExtraSpec.cppIds.includes(privateFactoryId(cpp)))throw Error('Pool C++ ABI');
 liveQueryThunk=Memory.alloc(Process.pageSize);
 // AAPCS64 C++ non-trivial shared_ptr return: x8=out, shift the three arguments.
 Memory.patchCode(liveQueryThunk,24,p=>p.writeByteArray([0x5f,0x24,0x03,0xd5,0xe8,0x03,0x00,0xaa,0xe0,0x03,0x01,0xaa,0xe1,0x03,0x02,0xaa,0xe2,0x03,0x03,0x2a,0x80,0x00,0x1f,0xd6]));
 if(!Memory.protect(liveQueryThunk,Process.pageSize,'r-x'))throw Error('C++ return thunk executable');
 liveSceneName=Memory.allocUtf8String('xiaomi.ai.asd.algoSceneDetectedTuning');
 liveSceneKey=Memory.alloc(24);liveSceneKey.writeU64(41);liveSceneKey.add(8).writeU64(37);liveSceneKey.add(16).writePointer(liveSceneName);
 liveQueryAddress=Memory.alloc(Process.pointerSize);liveQueryAddress.writePointer(pool.getExportByName('_ZN15micamGlobalPool10PoolManger9queryPoolERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEi'));

 const source=(va,head)=>privateFactoryGuard(awbWrapperSource,{va,head});
 liveCodeModule=new CModule(liveCode,{state:liveState,
 power_create:privateFactoryGuard(power,{va:0xd5230,head:'3f2303d5fd7bbea9f44f01a9fd030091'}),
 power_destroy:privateFactoryGuard(power,{va:0xd52e4,head:'3f2303d5fd7bbea9f30b00f9fd030091'}),
 power_flag:privateFactoryGuard(power,{va:0xd5598,head:'3f2303d5fd7bbea9f30b00f9fd030091'}),
 pool_instance:pool.getExportByName('_ZN15micamGlobalPool10PoolManger11getInstanceEv'),
 pool_query:liveQueryThunk,pool_query_address:liveQueryAddress,scene_key:liveSceneKey,
 shared_release:cpp.getExportByName('_ZNSt3__119__shared_weak_count16__release_sharedEv'),
 pool_lock:Process.getModuleByName('libc.so').getExportByName('pthread_mutex_lock'),
 pool_unlock:Process.getModuleByName('libc.so').getExportByName('pthread_mutex_unlock'),
 original_create:source(0xa6d0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9'),
 original_set:source(0x9af0,'3f2303d5ff8302d1e81b00fdfd7b04a9'),
 original_get:source(0x9750,'3f2303d5ff0302d1e81b00fdfdfb03a9'),
 original_process:source(0xa330,'3f2303d5ff4302d1e81b00fdfd7b04a9'),
 original_destroy:source(0x9f70,'3f2303d5ffc301d1fd7b02a9fa6703a9')});
 if(new NativeFunction(liveCodeModule.state_size,'uint',[])()>8388608)throw Error('State allocation');
 new NativeFunction(liveCodeModule.init,'void',[])();
 liveCounter=new NativeFunction(liveCodeModule.counter,'uint',['uint','uint']);
 const qcom=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','e5af556a7bfd9e1adea21efef7ac64df');
 for(const [m,va,head,leave] of [
 [qcom,0x155c890,'3f2303d5eb2bb86de923016dfd7b02a9','oem_leave'],
 [awbWrapperTarget,0x8fc0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9','create_leave'],
 [awbWrapperTarget,0x8620,'3f2303d5ff0302d1fd7b02a9fb1b00f9','set_leave'],
 [awbWrapperTarget,0x8390,'3f2303d5ff4301d1fd7b02a9f65703a9','get_leave'],
 [awbWrapperTarget,0x8d80,'3f2303d5ff4301d1fd7b02a9f51b00f9','process_leave']])
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(m,{va,head}),{onEnter:liveCodeModule.enter,onLeave:liveCodeModule[leave]}));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x89c0,head:'3f2303d5ffc301d1fd7b02a9fa6703a9'}),{onEnter:liveCodeModule.destroy_enter}));
 Interceptor.flush();liveTimer=setInterval(()=>send({event:'native-awb-stats',stats:liveStats()}),5000);
 send({event:'native-awb-ready',routing:false});return true;
},selectmode(value){new NativeFunction(liveCodeModule.set_route,'void',['uint'])(value);return {routing:value===1};},async stop(){
 if(liveTimer)clearInterval(liveTimer);
 const stop=new NativeFunction(liveCodeModule.stop,'uint',[]);let busy=stop();
 for(let i=0;busy&&i<100;i++){await new Promise(resolve=>setTimeout(resolve,10));busy=stop();}
 if(busy)throw Error('Native AWB callbacks active '+busy);
 const stats=liveStats();for(const h of awbWrapperHooks)h.detach();Interceptor.flush();
 const remaining=awbWrapperInstances();if(remaining.length)throw Error('Source objects remain '+JSON.stringify(remaining));
 const root=awbWrapperCore.base.add(0x36a306);if(!Memory.protect(root,20,'rw-'))throw Error('Root protect');root.writeUtf8String('/data/vendor/camera');Memory.protect(root,20,'r--');
 liveCodeModule.dispose();return {stats,remaining};
}};
