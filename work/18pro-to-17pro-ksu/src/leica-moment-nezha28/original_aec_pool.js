// Original 168-byte PreExposureTimeParam pool; no exposure fitting.
let liveQueryThunk,liveSceneKey,liveQueryAddress,liveSceneName;
function aecPoolImports(){
 const pool=privateFactoryModule('/odm/lib64/libmicamGlobalPool.so','2ea86aa4aebfdebf2d4aea7169843212');
 const release=pool.enumerateImports().filter(x=>x.name==='_ZNSt3__119__shared_weak_count14__release_weakEv');
 if(release.length!==1)throw Error('Unique pool C++ runtime');
 const cpp=Process.findModuleByAddress(release[0].address);
 if(!cpp||!['ada37e5198285720b02f7d77fd27626c7782fe29','3c55e736843ec0ef5373038263fc7da706a01eba'].includes(privateFactoryId(cpp)))throw Error('Pool C++ ABI');
 liveQueryThunk=Memory.alloc(Process.pageSize);
 // AAPCS64 C++ non-trivial shared_ptr return: x8=out, shift the three arguments.
 Memory.patchCode(liveQueryThunk,24,p=>p.writeByteArray([0x5f,0x24,0x03,0xd5,0xe8,0x03,0x00,0xaa,0xe0,0x03,0x01,0xaa,0xe1,0x03,0x02,0xaa,0xe2,0x03,0x03,0x2a,0x80,0x00,0x1f,0xd6]));
 if(!Memory.protect(liveQueryThunk,Process.pageSize,'r-x'))throw Error('C++ return thunk executable');
 liveSceneName=Memory.allocUtf8String('xiaomi.ai.asd.PreExposureTimeParam');
 liveSceneKey=Memory.alloc(24);liveSceneKey.writeU64(41);liveSceneKey.add(8).writeU64(34);liveSceneKey.add(16).writePointer(liveSceneName);
 liveQueryAddress=Memory.alloc(Process.pointerSize);liveQueryAddress.writePointer(pool.getExportByName('_ZN15micamGlobalPool10PoolManger9queryPoolERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEi'));

 return {
 pool_instance:pool.getExportByName('_ZN15micamGlobalPool10PoolManger11getInstanceEv'),
 pool_query:liveQueryThunk,pool_query_address:liveQueryAddress,pre_exp_key:liveSceneKey,
 shared_release:cpp.getExportByName('_ZNSt3__119__shared_weak_count16__release_sharedEv'),
 pool_lock:Process.getModuleByName('libc.so').getExportByName('pthread_mutex_lock'),
 pool_unlock:Process.getModuleByName('libc.so').getExportByName('pthread_mutex_unlock'),
};
}
