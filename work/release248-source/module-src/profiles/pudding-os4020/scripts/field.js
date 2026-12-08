const aecApi=(()=>{
// Original 168-byte PreExposureTimeParam pool; no exposure fitting.
let liveQueryThunk,liveSceneKey,liveQueryAddress,liveSceneName;
function aecPoolImports(){
 const pool=privateFactoryModule('/odm/lib64/libmicamGlobalPool.so','2ea86aa4aebfdebf2d4aea7169843212');
 const __rw=poolWeakRelease(pool,MEM);
 if(__rw.count!==1)throw Error('Unique pool C++ runtime');
 const release=[{name:'_ZNSt3__119__shared_weak_count14__release_weakEv',address:__rw.address}];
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

'use strict';
function aecEiImports(){
 const core=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','8101e929f6796471e07e8b23e28d1eb4');
 const query=new NativeFunction(privateFactoryGuard(core,{va:0x351870,head:'5f2403d52300805266c44a1400000000'}),'int',['pointer','pointer','pointer']);
 const tag=Memory.alloc(4);
 if(query(Memory.allocUtf8String('com.xiaomi.camera.eiParams'),Memory.allocUtf8String('loficEnable'),tag)||tag.readU32()===0xffffffff){tag.writeU32(0xffffffff);send({event:'aec-ei-unregistered',semantics:'original calloc-zero; no request read'});}
 const moduleTag=Memory.alloc(4);
 if(query(Memory.allocUtf8String('xiaomi.app'),Memory.allocUtf8String('module'),moduleTag)||moduleTag.readU32()===0xffffffff)throw Error('Actual camera module tag absent');
 return {module_tag:moduleTag,lofic_tag:tag,request_data:privateFactoryGuard(core,{va:0x1597900,head:'3f2303d5ff4301d1fd7b01a9f85f02a9'})};
}

'use strict';
// Explicit load only. Original DSOs and native ProviderManager constructors own providers.
const privateFactoryRetained=[],privateFactoryHandles=[],privateFactoryProviders=new Map();
let privateFactoryLoaded=false,privateFactoryAttempted=false;
let privateFactoryRouteEntries=null;
let privateFactoryManagerEntries=null;
const privateFactoryScopes=new Map(),privateFactoryHooks=[];
function privateFactoryChoice(scope,name){
 if(!scope||![0,1].includes(scope.type))return null;
 if(scope.module===256&&scope.operation===0x8001&&[1,2].includes(scope.legend)&&[
  'com.xiaomi.plugin.mileicafilter','com.xiaomi.plugin.filmnoise','com.xiaomi.plugin.legendST',
  'com.xiaomi.plugin.offcammfnr','com.xiaomi.plugin.offcamformatconvertor','com.xiaomi.plugin.offcamjpeg'
 ].includes(name))return name+'.nezha28';
 return scope.module===167&&scope.operation===0x9008&&name==='com.xiaomi.plugin.mileicafilter'?name+'.hongkong':null;
}
function privateFactoryHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
function privateFactoryId(m){
 const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw Error('ELF64 LE');
 const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
 if(off>4096||size!==56||count>32)throw Error('ELF headers bound');
 for(let i=0;i<count;i++){
  const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw Error('ELF note bound');
  for(let j=0;j+12<=n;){
   const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw Error('ELF malformed note');
   if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return privateFactoryHex(p.add(16),d);
   j+=next;
  }
 }
 throw Error('Build ID absent');
}
const MEM={u8:n=>ptr(n).readU8(),u16:n=>ptr(n).readU16(),u32:n=>ptr(n).readU32(),u64:n=>Number(ptr(n).readU64()),ptr:n=>ptr(n),cstr:(n,m)=>{let s='';for(let i=0;i<m;i++){const b=ptr(n).add(i).readU8();if(!b)break;s+=String.fromCharCode(b);}return s}};
// S1: targeted resolution of the pool's C++ weak-count release shim.
//
// Replaces the full import-table walk in aecPoolImports():
//     const release=pool.enumerateImports().filter(x=>x.name==='_ZNSt3...release_weakEv');
// with a direct read of the pool module's own relocation entry for that symbol,
// i.e. the same value Module.enumerateImports() would have reported for it.
//
// Symbol ownership stays inside the private pool module: the value read is the
// pool's own GOT slot, not a global lookup by name.
//
// First device attempt returned count 0 with no error while the same code found
// the symbol offline, so the dynamic pointer-tag convention is now DECIDED BY
// RESULT rather than guessed from an address-range heuristic: both conventions
// are tried and the one that actually resolves the target name is used.  If
// neither resolves it, count is 0 and the caller keeps A's original error path;
// malformed input still throws explicitly.  `debug` reports what was seen so a
// failed convention on device can be explained instead of guessed at.
//
// Structural failures throw explicitly (never a silent fallback / fake ready).
function poolWeakRelease(module, mem) {
  const TARGET = '_ZNSt3__119__shared_weak_count14__release_weakEv';
  const bn = Number(module.base), size = module.size;
  const A = o => bn + o;

  if (mem.u32(A(0)) !== 0x464c457f || mem.u8(A(4)) !== 2 || mem.u8(A(5)) !== 1) throw Error('Pool ELF64 LE');
  const phoff = mem.u64(A(32)), phes = mem.u16(A(54)), phn = mem.u16(A(56));
  if (phes !== 56 || !phn || phn > 64) throw Error('Pool ELF headers bound');
  if (phoff + phn * phes > size) throw Error('Pool program headers bound');

  let dyn = 0, dynsz = 0;
  for (let i = 0; i < phn; i++) {
    const ph = A(phoff + i * phes);
    if (mem.u32(ph) !== 2) continue;
    dyn = A(mem.u64(ph + 16));                 // PT_DYNAMIC p_vaddr is module-relative
    dynsz = mem.u64(ph + 32);
  }
  if (!dyn || dynsz < 16 || dynsz > size) throw Error('Pool PT_DYNAMIC');

  // Raw tag values, uninterpreted.
  const raw = new Map();
  for (let o = 0; o < dynsz; o += 16) {
    const t = mem.u64(dyn + o);
    if (!t) break;
    raw.set(t, mem.u64(dyn + o + 8));
  }
  if (!raw.size) throw Error('Pool empty dynamic');
  if ((raw.get(11) || 24) !== 24) throw Error('Pool symbol entry size');

  const seen = [];
  const attempt = (conv) => {
    // conv 'absolute': tag values are already runtime addresses.
    // conv 'relative': tag values are module-relative vaddrs.
    const fix = v => (conv === 'absolute' ? v : bn + v);
    const symtab = fix(raw.get(6) || 0), strtab = fix(raw.get(5) || 0);
    if (!symtab || !strtab) throw Error('Pool dynamic tables');
    const tabs = [];
    if (raw.get(23) && raw.get(2)) tabs.push({ a: fix(raw.get(23)), sz: raw.get(2), ent: raw.get(20) === 7 ? 24 : 16, rela: raw.get(20) === 7 });
    if (raw.get(7) && raw.get(8)) tabs.push({ a: fix(raw.get(7)), sz: raw.get(8), ent: raw.get(9) || 24, rela: true });
    if (raw.get(17) && raw.get(18)) tabs.push({ a: fix(raw.get(17)), sz: raw.get(18), ent: raw.get(19) || 16, rela: false });
    if (!tabs.length) throw Error('Pool relocation tables');

    let count = 0, address = null, scanned = 0;
    for (const t of tabs) {
      if (t.ent !== (t.rela ? 24 : 16)) throw Error('Pool relocation entry size');
      if (t.sz % t.ent) throw Error('Pool relocation table size');
      for (let o = 0; o < t.sz; o += t.ent) {
        scanned++;
        const sym = Math.floor(mem.u64(t.a + o + 8) / 4294967296);
        if (!sym || sym > 100000) continue;
        // Elf64_Sym.st_name is an offset into .dynstr, not a string.
        const stanza = mem.u32(symtab + sym * 24);
        if (!stanza || stanza > 0x100000) continue;
        const nm = mem.cstr(strtab + stanza, 256);
        if (seen.length < 4 && nm) seen.push(conv[0] + ':' + nm.slice(0, 28));
        if (nm !== TARGET) continue;
        // r_offset is the slot's virtual address; the resolved import address
        // Module.enumerateImports() reports is the slot's CONTENT.
        const slot = mem.u64(t.a + o);
        count++; address = mem.ptr(mem.u64(A(slot)));
      }
    }
    return { count, address, tables: tabs.length, scanned, conv };
  };

  const errs = [];
  let best = null;
  for (const conv of ['absolute', 'relative']) {
    try { const r = attempt(conv); if (!best || r.count > best.count) best = r; if (r.count) return r; }
    catch (e) { errs.push(conv + ':' + e.message); }
  }
  if (best) { best.raw = { jmprel: String(raw.get(23)), pltrelsz: String(raw.get(2)), strtab: String(raw.get(5)), symtab: String(raw.get(6)) }; best.bn = String(bn); best.size = size; best.seen = seen.join(','); best.errs = errs.join('|'); return best; }
  throw Error('Pool relocation parse failed ' + errs.join('|'));
}

function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}

const aecSpec={"rows": [{"file": "libmiaec.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmiaec.so", "buildId": "60149ae6182948ddcd9305302ba38bd5d7908f7c", "sha256": "ed4306004513155c95e08260c789e9b0f704b758617d2699027f5ec8b27c10f0"}, {"file": "com.xiaomi.stats.aec.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/com.xiaomi.stats.aec.so", "buildId": "67800205035694d8d125f9fd7e787a7b", "sha256": "017911ccc31b66e211ca2aa5b058ace608ab5e4b7e120d5437fa66a6d2466c68"}, {"file": "libmituning_datacenter.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmituning_datacenter.so", "buildId": "a79ce2a2139af77388a5d0777fd249e4", "sha256": "ac2fe5407da3ee11a39c8560e31c1fe2518b2182619c29121f51f8246cc933db"}, {"file": "libmituning_datacenter_base.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmituning_datacenter_base.so", "buildId": "3e302bff584f2e0eef756ed4d5fede4058cde37a", "sha256": "43461244ae4e2ae9a1ce1727cc2cfcdf4f71bda9b08d26d8f49c49055a54ead6"}, {"file": "libmituning_utils.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libmituning_utils.so", "buildId": "487a877269a70b3fa1fb39486e685902ae887b59", "sha256": "8bca33e0064ed6b056d1a44f07b648eb097d8f35e404a9b1db1b73ab19be07d4"}, {"file": "libprotobuf-cpp-full-21.12.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/libprotobuf-cpp-full-21.12.so", "buildId": "fd55f0df59881c2a56bb0424133404a1", "sha256": "9f41431b783d0ee0c73df0d25fe66693c77d4ad04270ced4a72140a88bc6f747"}], "entryHead": "f657bda9f44f01a9fd7b02a9fd830091", "interfaceHead": "3f2303d5fd7bbea9f44f01a9fd030091", "createHead": "3f2303d5fd7bbaa9fc6f01a9fa6702a9", "destroyHead": "3f2303d5ffc301d1fd7b01a9fc6f02a9"};


const aecShadowCodeIsolationInputSHA256="f9caa75cec8a3045d208659e193453cafe531cd0e62aa7dad2d19a78533f3683";
const aecShadowCodeSensorAdmissionInputSHA256="5a1940ffdd9c5f2ab2027a80efa6f2096c8fa2b6d90a4dc091458ea38bcd8968";
const aecShadowCode="#include <stdint.h>\n#include <string.h>\n#include <stddef.h>\n#include <float.h>\n/* Exact device-profile sensor names; admission only, original List untouched. */\nstatic int sensor_allowed(unsigned camera,const char *sensor){\n static const char *const allowed[4][3]={{\"pudding_ofilm_ovx9500_wide_ii\",\"pudding_sunny_ovx9500_wide_i\",0},{0},{\"pudding_aac_ov50m_ultra_ii\",\"pudding_sunny_ov50m_ultra_i\",0},{\"pudding_ofilm_s5kjn5_tele_ii\",\"pudding_sunny_s5kjn5_tele_i\",0}};\n unsigned i;if(camera>=4||!sensor)return 0;\n for(i=0;i<3&&allowed[camera][i];i++)if(!strncmp(sensor,allowed[camera][i],128))return 1;\n return 0;\n}\n\ntypedef struct {void *data;unsigned size,type;} Input;\ntypedef struct {void *data;unsigned size,written,type,pad;} Output;\ntypedef struct {void *rows;unsigned count,pad;} List;\ntypedef struct {unsigned query,pad;List inputs,outputs;} Get;\ntypedef struct {void *data;unsigned capacity,stride,count,written;} ExposureList;\nstatic unsigned plain_output_size(unsigned type){switch(type){case 0:return 1168;case 2:return 20;case 3:return 8;case 5:return 92;case 9:return 216;case 13:return 388;default:return 0;}}\nstatic int plain_guards(const unsigned char *p,unsigned size){unsigned i;if(!size||size>1168)return 0;for(i=0;i<32;i++)if(p[i]!=0xa5||p[size+32+i]!=0xa5)return 0;return 1;}\nstatic int exposure_contract(const ExposureList *p){return p&&p->data&&p->capacity==3&&p->stride==40;}\nstatic int exposure_guards(const unsigned char *p){unsigned i;for(i=0;i<32;i++)if(p[i]!=0xa5||p[152+i]!=0xa5)return 0;return 1;}\nstatic int camera_from(List *list,unsigned type,unsigned *camera){\n unsigned i;Input*r;if(!list||!list->rows||list->count>128)return 0;r=list->rows;\n for(i=0;i<list->count;i++)if(r[i].type==type&&r[i].size==16&&r[i].data){*camera=((unsigned*)r[i].data)[1];return *camera==0||*camera==2||*camera==3;}\n return 0;\n}\n/* Bounded ABI trial only: unverified nested payloads/source-only inputs stay absent.\n   AISeg keeps its original raw labels: both producers use the 0x5de4-byte\n   header/4800 labels/4800 confidences contract. The original consumer chooses\n   the label conversion from the real SettingsManager flag (observed as zero).\n   Default build observes only. Explicit bounded trials below may route verified\n   outputs; this does not establish all Get queries or snapshot strategy. */\nstatic int copy_set(List *list,Input *rows,void **oem,List *copy){\n unsigned i,j;Input*r;\n if(!list||!list->rows||list->count>128)return 0;\n r=list->rows;memcpy(rows,r,list->count*sizeof(Input));memset(oem,0,31*sizeof(void*));\n for(i=0;i<list->count;i++)if(r[i].type==71){\n  void **old=r[i].data;if(r[i].size!=224||!old)return 0;\n  for(j=0;j<28;j++)if(j!=23)oem[j<7?j:j+1]=old[j];\n  rows[i].data=oem;rows[i].size=248;\n }\n *copy=(List){rows,list->count,0};return 1;\n}\n/* Fixed-optics target: pass the real zero sentinel through the source's\n   early-return branch. Reject nonzero optical-zoom payloads until the extra\n   MasterLive fields have a verified producer; never invent future zoom. */\nstatic int copy_fixed_zoom(const void *target,unsigned char *source){\n float zoom;if(!target)return 1;memcpy(&zoom,(const char*)target+0x18,4);\n if(zoom!=0.0f)return 0;memset(source,0,0x50);memcpy(source,target,0x38);return 1;\n}\nstatic unsigned original_lofic_input(unsigned prior,const void *data){if(data)memcpy(&prior,data,4);return prior;}\nstatic int valid_pre_exp(const unsigned char *p){int32_t count;memcpy(&count,p,4);return count>=0&&count<=16;}\nstatic int guards(unsigned char *buffer){unsigned i;for(i=0;i<32;i++)if(buffer[i]!=0xa5||buffer[1544+i]!=0xa5)return 0;return 1;}\nstatic int set_request(List*list,uint64_t*request){\n unsigned i;Input*r;if(!list||!list->rows||list->count>128)return 0;r=list->rows;\n for(i=0;i<list->count;i++)if(r[i].type==41&&r[i].size==8&&r[i].data){*request=*(uint64_t*)r[i].data;return *request!=0;}return 0;\n}\n/* These layouts are pinned by check_aec_output_contract.py. Keep target-owned\n   fields the source serializer does not write; source-only tail starts at zero. */\nstatic void seed_control(unsigned char *source,const unsigned char *target){\n memcpy(source,target,0x5c4);memset(source+0x5c4,0,1512-0x5c4);memcpy(source+0x5d0,target+0x5c4,20);\n}\nstatic void copy_control(unsigned char *target,const unsigned char *source){\n memcpy(target,source,0x5c4);memcpy(target+0x5c4,source+0x5d0,20);\n}\nstatic int valid_exposure_values(const unsigned char *p){\n unsigned i,type;uint64_t ns;float gain;for(i=0;i<3;i++){memcpy(&type,p+i*40,4);memcpy(&ns,p+i*40+8,8);memcpy(&gain,p+i*40+16,4);if(type!=i||!ns||!(gain>0&&gain<=FLT_MAX))return 0;}return 1;\n}\n#define AEC_PREVIEW_ROUTE 2\n#ifndef CHECK\n#include <gum/guminterceptor.h>\n#include <glib.h>\ntypedef struct {uint64_t request;unsigned valid,antibanding,module,mode_valid;} Producer;\ntypedef struct {GMutex mutex;void *source,*target;unsigned creates,sets,frames,errors,failed,last_status,written,initialized,history_skips,paired,antibanding,producer_matches,producer_misses,pre_reads,pre_misses,pre_valid;unsigned exposure_frames,exposure_written;ExposureList exposure_list;unsigned char exposure_buffer[184],target_exposure[120];Output process_outputs[8];unsigned char plain_buffers[6][1232];unsigned plain_frames,plain_mask,lofic_matches,lofic_misses,lofic;unsigned module,mode_ready,routed;unsigned char pre_exp[168],zoom[0x50];Input rows[128];void *oem[31];List copied;unsigned char buffer[1576],target_control[1496];Output output;List outputs;} Camera;\ntypedef struct {GMutex mutex;unsigned active,stopped;Producer producers[8][64],ei[8][64];unsigned lofic[8];Camera cameras[8];} State;\ntypedef struct {void*a0,*a1,*a2;unsigned active;} Call;\nextern State state;\nextern void *source_table[8];\nextern int original_create(List*,void**);\nextern int original_set(void*,List*);\nextern int original_get(void*,Get*);\nextern void *original_history(void*,unsigned char);\nextern int original_process(void*,List*,List*);\nextern void original_destroy(void*,List*);\nextern void *pool_instance(void);\nextern void pool_query(void*,void*,void*,int,void*);\nextern void *pool_query_address;\nextern void shared_release(void*);\nextern int pool_lock(void*);\nextern int pool_unlock(void*);\nextern void *pre_exp_key;\nextern unsigned lofic_tag;\nextern unsigned module_tag;\nextern int request_data(void*,unsigned*,void**,uint64_t*,uint64_t);\nstatic int read_pre_exp(unsigned char *value){\n void *shared[2]={0,0},*pool,*node,*data;int ok=0;\n pool_query(shared,pool_instance(),&pre_exp_key,-1,pool_query_address);pool=shared[0];\n if(pool&&((unsigned(*)(void*))(*(void***)pool)[0])(pool)==0x10000a8u){\n  if(!pool_lock((char*)pool+8)){\n   if(*(void**)((char*)pool+0x48)&&(node=*(void**)((char*)pool+0x38))&&(data=*(void**)((char*)node+0x18))){if(valid_pre_exp(data)){memcpy(value,data,168);ok=1;}}\n   pool_unlock((char*)pool+8);\n  }\n }\n if(shared[1])shared_release(shared[1]);return ok;\n}\nstatic Call *call(GumInvocationContext *ic){return gum_invocation_context_get_listener_invocation_data(ic,sizeof(Call));}\nstatic Camera *find(void*target){unsigned i;for(i=0;i<8;i++)if(target&&state.cameras[i].target==target)return &state.cameras[i];return 0;}\nvoid enter(GumInvocationContext *ic){Call*c=call(ic);if(!c)return;memset(c,0,sizeof(*c));g_mutex_lock(&state.mutex);if(!state.stopped){state.active++;c->active=1;}g_mutex_unlock(&state.mutex);if(c->active){c->a0=gum_invocation_context_get_nth_argument(ic,0);c->a1=gum_invocation_context_get_nth_argument(ic,1);c->a2=gum_invocation_context_get_nth_argument(ic,2);}}\nstatic void finish(Call*c){if(c&&c->active){g_mutex_lock(&state.mutex);state.active--;g_mutex_unlock(&state.mutex);c->active=0;}}\nvoid hal_leave(GumInvocationContext *ic){\n Call*q=call(ic);unsigned camera,tag,module=0,known=0;uint64_t request,offset=0;void*data=0;Producer*p;unsigned char*self;\n if(!q||!q->active)return;if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;\n self=q->a0;camera=*(unsigned*)(self+0x910);request=*(uint64_t*)(self+0x8e8);\n if((camera==0||camera==2||camera==3)&&request){\n  tag=module_tag|0x08000000u;if(!request_data(*(void**)(self+8),&tag,&data,&offset,1)&&data){memcpy(&module,data,4);known=1;}\n  g_mutex_lock(&state.mutex);p=&state.producers[camera][request%64];*p=(Producer){request,1,*(unsigned char*)(self+0x8484),module,known};g_mutex_unlock(&state.mutex);\n }done:finish(q);\n}\n/* Same original semantics: calloc state starts at zero; only a present input\n   replaces it. No scene/exposure value is synthesized when the tag is absent. */\nvoid ei_leave(GumInvocationContext *ic){\n Call*q=call(ic);unsigned camera,tag;uint64_t request,offset=0;void*data=0;unsigned char*self;int status;\n if(!q||!q->active)return;if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;\n self=q->a0;camera=*(unsigned*)(self+0x910);request=*(uint64_t*)(self+0x8e8);\n if(camera!=0&&camera!=2&&camera!=3)goto done;\n if(lofic_tag==0xffffffffu){g_mutex_lock(&state.mutex);state.ei[camera][request%64]=(Producer){request,1,state.lofic[camera]};g_mutex_unlock(&state.mutex);goto done;}\n tag=lofic_tag|0x08000000u;status=request_data(*(void**)(self+8),&tag,&data,&offset,1);\n if(!status){g_mutex_lock(&state.mutex);state.lofic[camera]=original_lofic_input(state.lofic[camera],data);\n state.ei[camera][request%64]=(Producer){request,1,state.lofic[camera]};g_mutex_unlock(&state.mutex);}\n done:finish(q);\n}\nvoid create_leave(GumInvocationContext *ic){\n Call*q=call(ic);Camera*c;List*list;Input*rows;unsigned camera,i;const char*sensor=0;\n if(!q||!q->active)return;if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;\n list=q->a0;if(list->count!=6||!camera_from(list,3,&camera))goto done;rows=list->rows;\n for(i=0;i<6;i++)if(rows[i].type==5&&rows[i].size==128)sensor=rows[i].data;\n if(!sensor_allowed(camera,sensor))goto done;\n c=&state.cameras[camera];g_mutex_lock(&c->mutex);\n if(c->source&&c->target!=*(void**)q->a1){c->failed=1;c->errors++;goto unlock;}\n g_mutex_lock(&state.mutex);memset(state.producers[camera],0,sizeof(state.producers[camera]));memset(state.ei[camera],0,sizeof(state.ei[camera]));state.lofic[camera]=0;g_mutex_unlock(&state.mutex);\n /* The bounded observation budget belongs to this object, not a previous mode. */\n c->sets=c->frames=c->initialized=c->exposure_frames=c->plain_frames=0;\n c->mode_ready=0;c->module=0;c->paired=0;c->pre_valid=0;c->target=*(void**)q->a1;c->last_status=original_create(list,&c->source);\n if(c->last_status||!c->source||c->source!=source_table[camera]){c->failed=1;c->errors++;}else c->creates++;\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid set_leave(GumInvocationContext *ic){\n Call*q=call(ic);Camera*c;List*list;uint64_t request;unsigned camera;Producer p;if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);if(!c->source||c->failed)goto unlock;\n list=q->a1;c->mode_ready=0;c->module=0;c->paired=0;if(!copy_set(list,c->rows,c->oem,&c->copied)){c->errors++;c->failed=1;goto unlock;}\n {unsigned i;Input*r=list->rows;for(i=0;i<list->count;i++)if(r[i].type==71){\n  void**old=r[i].data;if(!copy_fixed_zoom(old[23],c->zoom)){c->failed=1;c->errors++;goto unlock;}\n  if(old[23])c->oem[24]=c->zoom;\n }}\n if(camera_from(list,20,&camera)&&set_request(list,&request)&&c==&state.cameras[camera]){\n  g_mutex_lock(&state.mutex);p=state.producers[camera][request%64];g_mutex_unlock(&state.mutex);\n  if(p.valid&&p.request==request){c->module=p.module;c->mode_ready=p.mode_valid;c->antibanding=p.antibanding;c->oem[29]=&c->antibanding;c->producer_matches++;}else {c->mode_ready=0;c->producer_misses++;}\n  g_mutex_lock(&state.mutex);p=state.ei[camera][request%64];g_mutex_unlock(&state.mutex);\n  if(p.valid&&p.request==request){c->lofic=p.antibanding;c->oem[30]=&c->lofic;c->lofic_matches++;}else c->lofic_misses++;\n }\n if(read_pre_exp(c->pre_exp)){c->pre_valid=1;c->pre_reads++;}else c->pre_misses++;\n if(c->pre_valid)c->oem[7]=c->pre_exp;\n c->last_status=original_set(c->source,&c->copied);c->sets++;if(c->last_status){c->errors++;c->failed=1;}\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid get_leave(GumInvocationContext *ic){\n Call*q=call(ic);Camera*c;Get*g,copy;if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g=q->a1;if(!g||g->query!=1)goto done;\n g_mutex_lock(&c->mutex);if(!c->source||c->failed)goto unlock;\n c->paired=0;memset(c->buffer,0xa5,sizeof(c->buffer));memset(c->buffer+32,0,1512);\n c->output=(Output){c->buffer+32,1512,0,0,0};copy=*g;copy.outputs=(List){&c->output,1,0};\n c->last_status=original_get(c->source,&copy);\n if(c->last_status||!guards(c->buffer)||c->output.written!=1512){c->failed=1;c->errors++;}\n else c->initialized++;\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid process_leave(GumInvocationContext *ic){\n Call*q=call(ic);Camera*c;unsigned camera;if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);if(!c->source||c->failed||!c->mode_ready||c->module!=256||c->sets<2||!c->initialized)goto unlock;\n if(!camera_from(q->a1,8,&camera)||c!=&state.cameras[camera]){c->errors++;c->failed=1;goto unlock;}\n {void*engine=*(void**)((char*)c->source+40);void*flow=engine?*(void**)((char*)engine+0xa8):0;void*center=flow?*(void**)((char*)flow+0x10):0;\n if(!center||!original_history(center,0)){c->history_skips++;goto unlock;}}\n memset(c->buffer,0xa5,sizeof(c->buffer));memset(c->buffer+32,0,1512);\n {List*l=q->a2;unsigned i;if(l&&l->rows&&l->count<=128){Output*r=l->rows;for(i=0;i<l->count;i++)if(r[i].type==1&&r[i].size==1496&&r[i].written==1496&&r[i].data)seed_control(c->buffer+32,r[i].data);}}\n c->process_outputs[0]=(Output){c->buffer+32,1512,0,1,0};c->outputs=(List){c->process_outputs,1,0};\n {List*list=q->a2;unsigned i;if(list&&list->rows&&list->count<=128){Output*r=list->rows;\n  for(i=0;i<list->count;i++)if(r[i].type==4){ExposureList*e=r[i].data;\n   if(r[i].size!=24||r[i].written!=24||!exposure_contract(e)||e->count!=3||e->written!=32){c->failed=1;c->errors++;goto unlock;}\n   memcpy(c->target_exposure,e->data,120);memset(c->exposure_buffer,0xa5,184);memset(c->exposure_buffer+32,0,120);\n   c->exposure_list=(ExposureList){c->exposure_buffer+32,3,40,0,0};\n   c->process_outputs[1]=(Output){&c->exposure_list,24,0,4,0};c->outputs.count=2;break;\n  }\n }}\n {List*list=q->a2;unsigned i,n=0,mask=0;if(list&&list->rows&&list->count<=128){Output*r=list->rows;\n  for(i=0;i<list->count;i++){unsigned size=plain_output_size(r[i].type);if(!size)continue;\n   if(n>=6||(mask&(1u<<r[i].type))||r[i].size!=size||!r[i].data){c->failed=1;c->errors++;goto unlock;}\n   mask|=1u<<r[i].type;memset(c->plain_buffers[n],0xa5,1232);memcpy(c->plain_buffers[n]+32,r[i].data,size);\n   c->process_outputs[c->outputs.count++]=(Output){c->plain_buffers[n++]+32,size,0,r[i].type,0};\n  }\n }}\n c->last_status=original_process(c->source,q->a1,&c->outputs);c->frames++;c->written=c->process_outputs[0].written;\n if(c->outputs.count>=2&&c->process_outputs[1].type==4){c->exposure_written=c->process_outputs[1].written;if(!exposure_guards(c->exposure_buffer)||c->exposure_written!=24||c->exposure_list.count!=3||c->exposure_list.written!=32){c->failed=1;c->errors++;}else c->exposure_frames++;}\n {unsigned i,n=0,mask=0;for(i=1;i<c->outputs.count;i++){Output*r=&c->process_outputs[i];if(!plain_output_size(r->type))continue;\n  if(!plain_guards(c->plain_buffers[n++],r->size)||r->written!=r->size){c->failed=1;c->errors++;}else mask|=1u<<r->type;\n }c->plain_mask=mask;if(mask&&!c->failed)c->plain_frames++;}\n if(c->last_status||!guards(c->buffer)||c->written!=1512){c->failed=1;c->errors++;}\n else {List*list=q->a2;unsigned i;c->paired=0;if(list&&list->rows&&list->count<=128){Output*r=list->rows;for(i=0;i<list->count;i++)if(r[i].type==1&&r[i].size==1496&&r[i].written==1496&&r[i].data){memcpy(c->target_control,r[i].data,1496);c->paired=c->frames;break;}}}\n /* Bounded preview experiment only. Full output/config routing is not claimed. */\n if(AEC_PREVIEW_ROUTE&&(camera==0||camera==2||camera==3)&&c->mode_ready&&c->module==256&&!c->failed&&c->paired==c->frames&&c->exposure_frames==c->frames&&valid_exposure_values(c->exposure_buffer+32)){\n  List*l=q->a2;Output*r=l->rows,*frame=0;ExposureList*exposure=0;unsigned i;\n  for(i=0;i<l->count;i++){if(r[i].type==1&&r[i].size==1496&&r[i].written==1496)frame=&r[i];if(r[i].type==4&&r[i].size==24&&r[i].written==24&&exposure_contract(r[i].data))exposure=r[i].data;}\n  if(frame&&frame->data&&exposure){\n   unsigned j,ready=1;\n   /* Mode 2 also keeps the original state/statistics outputs coherent with\n      exposure. Validate every destination before writing any of this frame. */\n   if(AEC_PREVIEW_ROUTE==2)for(j=0;j<c->outputs.count;j++)if(plain_output_size(c->process_outputs[j].type)){\n    Output*o=&c->process_outputs[j];unsigned matches=0;for(i=0;i<l->count;i++)if(r[i].type==o->type&&r[i].data&&r[i].size==o->size&&r[i].written==o->size)matches++;\n    if(matches!=1)ready=0;\n   }\n   if(ready){\n    copy_control(frame->data,c->buffer+32);memcpy(exposure->data,c->exposure_buffer+32,120);exposure->count=3;exposure->written=32;\n    if(AEC_PREVIEW_ROUTE==2)for(j=0;j<c->outputs.count;j++)if(plain_output_size(c->process_outputs[j].type))for(i=0;i<l->count;i++)if(r[i].type==c->process_outputs[j].type)memcpy(r[i].data,c->process_outputs[j].data,r[i].size);\n    c->routed++;\n   }\n  }\n }\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid destroy_enter(GumInvocationContext *ic){\n Call*q;List*list;unsigned i,camera=8;Camera*c;enter(ic);q=call(ic);if(!q)return;\n /* Stop blocks new calculations but must still admit the real shutdown callback. */\n if(!q->active){g_mutex_lock(&state.mutex);state.active++;q->active=1;g_mutex_unlock(&state.mutex);q->a1=gum_invocation_context_get_nth_argument(ic,1);}list=q->a1;\n if(!list||!list->rows||list->count>8)goto done;\n for(i=0;i<list->count;i++){unsigned char*r=(unsigned char*)list->rows+24*i;void*p=*(void**)(r+8);if(*(unsigned*)r==1&&*(unsigned*)(r+16)==16&&p)camera=((unsigned*)p)[1];}\n if(camera>=8)goto done;c=&state.cameras[camera];g_mutex_lock(&c->mutex);\n if(c->source){original_destroy(c->source,list);c->source=source_table[camera];if(!c->source)c->target=0;}\n g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid init(void){unsigned i;g_mutex_init(&state.mutex);for(i=0;i<8;i++)g_mutex_init(&state.cameras[i].mutex);}\nunsigned state_size(void){return sizeof(State);}\nunsigned counter(unsigned camera,unsigned field){unsigned value=0;Camera*c;if(camera>=8)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);switch(field){case 0:value=c->creates;break;case 1:value=c->sets;break;case 2:value=c->frames;break;case 3:value=c->errors;break;case 4:value=c->failed;break;case 5:value=c->last_status;break;case 6:value=c->written;break;case 7:value=c->source!=0;break;case 8:value=c->initialized;break;case 9:value=c->history_skips;break;case 10:value=c->producer_matches;break;case 11:value=c->producer_misses;break;case 12:value=c->antibanding;break;case 13:value=c->pre_reads;break;case 14:value=c->pre_misses;break;case 15:value=c->pre_valid?*(unsigned*)c->pre_exp:0;break;case 16:value=c->exposure_frames;break;case 17:value=c->exposure_written;break;case 18:value=c->plain_frames;break;case 19:value=c->plain_mask;break;case 20:value=c->lofic_matches;break;case 21:value=c->lofic_misses;break;case 22:value=c->lofic;break;case 23:value=c->module;break;case 24:value=c->mode_ready;break;case 25:value=c->routed;break;}g_mutex_unlock(&c->mutex);return value;}\nunsigned snapshot(unsigned camera,void*buffer,unsigned size){unsigned frame=0;Camera*c;if(camera>=8||!buffer||size!=3008)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);if(!c->failed&&c->paired==c->frames&&c->paired){memcpy(buffer,c->buffer+32,1512);memcpy((unsigned char*)buffer+1512,c->target_control,1496);frame=c->paired;}g_mutex_unlock(&c->mutex);return frame;}\nunsigned exposures(unsigned camera,void*buffer,unsigned size){unsigned frame=0;Camera*c;if(camera>=8||!buffer||size!=240)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);if(!c->failed&&c->exposure_frames){memcpy(buffer,c->exposure_buffer+32,120);memcpy((unsigned char*)buffer+120,c->target_exposure,120);frame=c->exposure_frames;}g_mutex_unlock(&c->mutex);return frame;}\nunsigned stop(void){unsigned i,result=0;g_mutex_lock(&state.mutex);state.stopped=1;result=state.active;g_mutex_unlock(&state.mutex);for(i=0;i<8;i++)if(source_table[i])result++;return result;}\n#else\n#include <assert.h>\nint main(void){\n unsigned camera,info[4]={0,3,3,7};Input row={info,16,8},rows[128];List list={&row,1,0},copy;\n unsigned char buffer[1576];void *old[28],*oem[31];unsigned i;uint64_t request=37,actual=0;\n {unsigned char target[1496],source[1512],roundtrip[1496];for(i=0;i<1496;i++)target[i]=(unsigned char)(i*37+11);seed_control(source,target);copy_control(roundtrip,source);assert(!memcmp(target,roundtrip,1496));for(i=0x5c4;i<0x5d0;i++)assert(!source[i]);source[0x5d0]=42;copy_control(roundtrip,source);assert(roundtrip[0x5c4]==42);}\n {unsigned char p[120]={0};uint64_t ns=10000000;float gain=2;for(i=0;i<3;i++){memcpy(p+i*40,&i,4);memcpy(p+i*40+8,&ns,8);memcpy(p+i*40+16,&gain,4);}assert(valid_exposure_values(p));memset(p+8,0,8);assert(!valid_exposure_values(p));}\n {unsigned value=3;assert(original_lofic_input(0,0)==0);assert(original_lofic_input(1,0)==1);assert(original_lofic_input(0,&value)==3);}\n assert(plain_output_size(0)==1168&&plain_output_size(13)==388&&!plain_output_size(4)&&!plain_output_size(1));memset(buffer,0xa5,sizeof(buffer));assert(plain_guards(buffer,1168));buffer[1200]=0;assert(!plain_guards(buffer,1168));assert(!plain_guards(buffer,1169));\n {unsigned char raw[0x38]={0},copy[0x50];float z=1.0f;assert(copy_fixed_zoom(raw,copy));assert(!memcmp(raw,copy,sizeof(raw)));for(i=0x38;i<0x50;i++)assert(copy[i]==0);memcpy(raw+0x18,&z,4);assert(!copy_fixed_zoom(raw,copy));assert(copy_fixed_zoom(0,copy));}\n assert(sizeof(ExposureList)==24);{ExposureList e={buffer,3,40,0,0};assert(exposure_contract(&e));e.stride=32;assert(!exposure_contract(&e));e.stride=40;e.capacity=2;assert(!exposure_contract(&e));assert(!exposure_contract(0));memset(buffer,0xa5,sizeof(buffer));assert(exposure_guards(buffer));buffer[152]=0;assert(!exposure_guards(buffer));}\n assert(sizeof(Input)==16&&sizeof(Output)==24&&sizeof(List)==16&&sizeof(Get)==40);\n assert(camera_from(&list,8,&camera)&&camera==3);assert(!camera_from(&list,3,&camera));\n assert(copy_set(&list,rows,oem,&copy));assert(copy.rows==rows&&rows[0].data==info);\n for(i=0;i<28;i++)old[i]=(void*)(uintptr_t)(i+1);\n row=(Input){old,224,71};assert(copy_set(&list,rows,oem,&copy));\n assert(rows[0].size==248&&rows[0].data==oem&&row.size==224&&row.data==old);\n for(i=0;i<7;i++)assert(oem[i]==old[i]);\n assert(!oem[7]&&oem[8]==old[7]&&!oem[24]&&oem[25]==old[24]&&!oem[29]&&!oem[30]);\n assert(oem[28]==old[27]);row.size=216;assert(!copy_set(&list,rows,oem,&copy));\n row=(Input){&request,8,41};assert(set_request(&list,&actual)&&actual==37);request=0;assert(!set_request(&list,&actual));row.size=24;assert(!set_request(&list,&actual));\n list.count=129;assert(!copy_set(&list,rows,oem,&copy));assert(!copy_set(0,rows,oem,&copy));\n memset(buffer,0,sizeof(buffer));assert(valid_pre_exp(buffer));{int32_t n=16;memcpy(buffer,&n,4);assert(valid_pre_exp(buffer));n=17;memcpy(buffer,&n,4);assert(!valid_pre_exp(buffer));n=-1;memcpy(buffer,&n,4);assert(!valid_pre_exp(buffer));}\n memset(buffer,0xa5,sizeof(buffer));assert(guards(buffer));buffer[1544]=0;assert(!guards(buffer));return 0;\n}\n#endif\n";
const aecShadowSpec=[{"kind": "create", "target": 85728, "targetHead": "3f2303d5fd7bbaa9fc6f01a9fa6702a9", "source": 91664, "sourceHead": "3f2303d5fd7bbaa9fc6f01a9fa6702a9"}, {"kind": "set", "target": 67536, "targetHead": "3f2303d5e923b96dfd7b01a9fc6f02a9", "source": 71760, "sourceHead": "3f2303d5eb2bb86de923016dfd7b02a9"}, {"kind": "process", "target": 50080, "targetHead": "3f2303d5eb2bb86de923016dfd7b02a9", "source": 50864, "sourceHead": "3f2303d5ef3bb66ded33016deb2b026d"}, {"kind": "destroy", "target": 73984, "targetHead": "3f2303d5ffc301d1fd7b01a9fc6f02a9", "source": 78432, "sourceHead": "3f2303d5ffc301d1fd7b01a9fc6f02a9"}, {"kind": "get", "target": 57824, "targetHead": "3f2303d5ea0f18fce923016dfd7b02a9", "source": 61392, "sourceHead": "3f2303d5ed33b76deb2b016de923026d"}];

const state=Memory.alloc(262144);state.writeByteArray(new Uint8Array(262144));let cm=null,timer=null;const hooks=[];
const sourceRow=aecSpec.rows.find(r=>r.file==='com.xiaomi.stats.aec.so'),source=privateFactoryModule(sourceRow.path,sourceRow.buildId),target=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.aec.so','567fa40b77f3890f78fa27a5a510341d');
function remaining(){const a=[];for(let i=0;i<8;i++){const p=source.base.add(0x37f00+8*i).readPointer();if(!p.isNull())a.push({camera:i,pointer:p.toString()});}return a;}
let counter=null;let snapshot=null;let exposures=null;function controls(){
 const result=[];for(const camera of [0,2,3]){const p=Memory.alloc(3008),frame=snapshot(camera,p,3008);if(frame)result.push({camera,frame,source:privateFactoryHex(p,1512),target:privateFactoryHex(p.add(1512),1496)});const e=Memory.alloc(240),ef=exposures(camera,e,240);if(ef)result.push({camera,exposureFrame:ef,sourceExposure:privateFactoryHex(e,120),targetExposure:privateFactoryHex(e.add(120),120)});}return result;
}
function stats(){return [0,2,3].map(camera=>({camera,values:Array.from({length:26},(_,field)=>counter(camera,field))}));}
rpc.exports={load(){
 if(remaining().length)throw Error('AEC source objects exist');const imports={state,source_table:source.base.add(0x37f00)};
 for(const s of aecShadowSpec)imports['original_'+s.kind]=privateFactoryGuard(source,{va:s.source,head:s.sourceHead});
 const coreRow=aecSpec.rows.find(r=>r.file==='libmiaec.so');imports.original_history=privateFactoryGuard(privateFactoryModule(coreRow.path,coreRow.buildId),{"va": 1240532, "head": "ffc300d1f44f01a9fd7b02a9fd830091"});
 Object.assign(imports,aecPoolImports(),aecEiImports());cm=new CModule(aecShadowCode,imports);if(new NativeFunction(cm.state_size,'uint',[])()>262144)throw Error('AEC state allocation');new NativeFunction(cm.init,'void',[])();counter=new NativeFunction(cm.counter,'uint',['uint','uint']);snapshot=new NativeFunction(cm.snapshot,'uint',['uint','pointer','uint']);exposures=new NativeFunction(cm.exposures,'uint',['uint','pointer','uint']);
 for(const s of aecShadowSpec)hooks.push(Interceptor.attach(privateFactoryGuard(target,{va:s.target,head:s.targetHead}),s.kind==='destroy'?{onEnter:cm.destroy_enter}:{onEnter:cm.enter,onLeave:cm[s.kind+'_leave']}));
 const producer=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','8101e929f6796471e07e8b23e28d1eb4');
 hooks.push(Interceptor.attach(privateFactoryGuard(producer,{va:0x1438290,head:'3f2303d5eb2bb86de923016dfd7b02a9'}),{onEnter:cm.enter,onLeave:cm.hal_leave}));
 hooks.push(Interceptor.attach(privateFactoryGuard(producer,{va:0x158ada0,head:'3f2303d5ec0f17fceb2b016de923026d'}),{onEnter:cm.enter,onLeave:cm.ei_leave}));
 Interceptor.flush();timer=setInterval(()=>send({event:'aec-shadow-stats',stats:stats()}),10000);send({event:'aec-shadow-ready',debugFrameQuota:false,sourceControlBytes:1512,targetControlBytes:1496,previewCoherentOutputsTrial:true,fixedOpticsOnly:true,omittedSourceOem:[]});return true;
},async stop(){
 if(timer)clearInterval(timer);const stop=new NativeFunction(cm.stop,'uint',[]);let busy=stop();for(let i=0;busy&&i<1000;i++){await new Promise(resolve=>setTimeout(resolve,10));busy=stop();}if(busy)throw Error('AEC callbacks or objects remain '+busy);
 for(const h of hooks)h.detach();Interceptor.flush();const result={stats:stats(),controls:controls(),remaining:remaining(),previewCoherentOutputsTrial:true,fixedOpticsOnly:true,omittedSourceOem:[]};cm.dispose();return result;
}};

return rpc.exports;})();
const keysApi=(()=>{
'use strict';
// Forward the original key selection and record both request and matched key.
let keyModule=null,keyState=null,keySlot=null,keyOriginal=null,keyProtection=null;
const keyLimit=1024;
function keyLibrary(name){const a=Process.enumerateModules().filter(m=>m.path.includes('/official-aec/lib/')&&m.name===name);if(a.length!==1)throw Error('AEC private module '+name);return a[0];}
function keyHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
rpc.exports={load(){
 const dc=keyLibrary('libmituning_datacenter.so'),base=keyLibrary('libmituning_datacenter_base.so');
 keyOriginal=base.base.add(0x34860);keySlot=dc.base.add(0x64038);
 if(keyHex(keyOriginal,16)!=='ff8303d1fc6f08a9fa6709a9f85f0aa9'||!keySlot.readPointer().equals(keyOriginal))throw Error('AEC GetTuningDataKey identity');
 keyState=Memory.alloc(32+128*keyLimit);keyState.writeByteArray(new Uint8Array(32+128*keyLimit));
 keyModule=new CModule(`
 #include <stdint.h>
 #include <string.h>
 #include <glib.h>
 extern unsigned char state[];
 extern uintptr_t original(void*,void*,void*,void*);
 void init(void){g_mutex_init((GMutex*)state);}
 uintptr_t capture(void*a,void*input,void*info,void*output){
  unsigned i,j;unsigned char*r=0,*s=(unsigned char*)info+24;uintptr_t result;
  const char*name=(s[0]&1)?*(char**)(s+16):(char*)s+1;
  g_mutex_lock((GMutex*)state);i=(*(unsigned*)(state+16))++;g_mutex_unlock((GMutex*)state);
  if(i<1024){r=state+32+128*i;memcpy(r,input,28);for(j=0;j<63&&name[j];j++)r[56+j]=name[j];}
  int32_t style_key[7];
  /* Private shadow AEC only; physical sensor and all other module keys stay actual. */
  if(strcmp(name,"AEC_Stylization")==0 && ((int32_t*)input)[0]==1 && ((int32_t*)input)[2]==7){
   memcpy(style_key,input,28);style_key[0]=37;input=style_key;
  }
  result=original(a,input,info,output);
  /* Private original AEC only: target tele mode1 lacks the source tele mode4 M9 key.
     Keep actual sensor metadata; retry only an exact generic fallback of AEC_Arbitration. */
  if(strcmp(name,"AEC_Arbitration")==0 && ((int32_t*)input)[0]==1 && ((int32_t*)input)[2]==7){
   int generic=1;int32_t key[7],matched[7];uintptr_t retry;
   for(j=0;j<7;j++)if(((int32_t*)output)[j]!=-1)generic=0;
   if(generic){memcpy(key,input,28);key[0]=4;memset(matched,255,28);
    retry=original(a,key,info,matched);
    if(matched[0]==4 && matched[2]==7){memcpy(output,matched,28);result=retry;}
   }
  }
  if(r)memcpy(r+28,output,28);return result;
 }
 `,{state:keyState,original:keyOriginal});new NativeFunction(keyModule.init,'void',[])();
 keyProtection=Process.findRangeByAddress(keySlot).protection;if(!Memory.protect(keySlot,8,'rw-'))throw Error('AEC key slot protect');keySlot.writePointer(keyModule.capture);Memory.protect(keySlot,8,keyProtection);return true;
},stop(){
 Memory.protect(keySlot,8,'rw-');keySlot.writePointer(keyOriginal);Memory.protect(keySlot,8,keyProtection);
 const count=keyState.add(16).readU32(),rows=[];
 for(let i=0;i<Math.min(count,keyLimit);i++){const p=keyState.add(32+128*i);rows.push({input:Array.from({length:7},(_,j)=>p.add(j*4).readS32()),matched:Array.from({length:7},(_,j)=>p.add(28+j*4).readS32()),module:p.add(56).readUtf8String()});}
 return {count,rows,styleKeyCompatibilityTrial:true};
}};

return rpc.exports;})();
rpc.exports={load(){keysApi.load();try{return aecApi.load();}catch(error){keysApi.stop();throw error;}},async stop(){try{return {aec:await aecApi.stop()};}finally{send({event:'aec-key-selection',...keysApi.stop()});}}};

const sgApi=rpc.exports;let sgSlot,sgOriginal,sgProtection,sgModule,sgState,sgTimer;
function sgStats(){return {event:'style-direct-counter',count:sgState.add(16).readU32(),enabled:sgState.add(20).readU32(),input0:sgState.add(24).readFloat(),input1:sgState.add(28).readFloat(),scale:sgState.add(32).readFloat()};}
rpc.exports={async load(){const r=await sgApi.load();const m=Process.enumerateModules().find(m=>m.path.includes('/official-aec/lib/')&&m.name==='libmiaec.so');sgSlot=m.base.add(0x33b688);sgOriginal=sgSlot.readPointer();if(!sgOriginal.equals(m.base.add(0x1bd408)))throw Error('Style GOT identity');sgState=Memory.alloc(64);sgState.writeByteArray(new Uint8Array(64));sgModule=new CModule(`
#include <stdint.h>
#include <glib.h>
extern unsigned char state[];
extern float original(void*,float,float);
void init(void){g_mutex_init((GMutex*)state);}
float capture(void*self,float a,float b){float r=original(self,a,b);unsigned char*t=*(unsigned char**)((unsigned char*)self+24);g_mutex_lock((GMutex*)state);(*(unsigned*)(state+16))++;*(unsigned*)(state+20)=t[0x67c8];*(float*)(state+24)=a;*(float*)(state+28)=b;*(float*)(state+32)=r;g_mutex_unlock((GMutex*)state);return r;}
`,{state:sgState,original:sgOriginal});new NativeFunction(sgModule.init,'void',[])();sgProtection=Process.findRangeByAddress(sgSlot).protection;Memory.protect(sgSlot,8,'rw-');sgSlot.writePointer(sgModule.capture);Memory.protect(sgSlot,8,sgProtection);sgTimer=null;return r;},async stop(){clearInterval(sgTimer);Memory.protect(sgSlot,8,'rw-');sgSlot.writePointer(sgOriginal);Memory.protect(sgSlot,8,sgProtection);send(sgStats());return await sgApi.stop();}};

const fieldAec=rpc.exports;
const toneCacheCode="#include <stdint.h>\n#include <string.h>\nstatic int different(const void*a,const void*b,unsigned n){const unsigned char*x=a,*y=b;unsigned i;for(i=0;i<n;i++)if(x[i]!=y[i])return 1;return 0;}\n#define SLOT_COUNT 256\n#define MAX_TONE 5392\ntypedef struct {uint64_t timestamp;uint32_t focal,mask,conflict;unsigned char data[2][MAX_TONE];} Slot;\ntypedef struct {unsigned cursor,stored,hits,misses,conflicts;Slot slots[SLOT_COUNT];} State;\nstatic unsigned tone_size(unsigned which){return which==0?4104:which==1?5392:0;}\nstatic Slot* find_slot(State*s,uint64_t ts,uint32_t focal){unsigned i;for(i=0;i<SLOT_COUNT;i++)if(s->slots[i].timestamp==ts&&s->slots[i].focal==focal)return &s->slots[i];return 0;}\nstatic void cache_put(State*s,uint64_t ts,uint32_t focal,unsigned which,const void*data,unsigned count){Slot*p;unsigned bit;if(!ts||!focal||which>1||!data||count!=tone_size(which))return;bit=1u<<which;p=find_slot(s,ts,focal);if(!p){p=&s->slots[s->cursor++%SLOT_COUNT];memset(p,0,sizeof(*p));p->timestamp=ts;p->focal=focal;}if((p->mask&bit)&&different(p->data[which],data,count)){p->conflict|=bit;s->conflicts++;return;}memcpy(p->data[which],data,count);p->mask|=bit;s->stored++;}\nstatic unsigned cache_get(State*s,uint64_t ts,uint32_t focal,unsigned which,void*out,unsigned capacity){Slot*p;unsigned size=tone_size(which);if(!ts||!focal||!size||capacity<size||!out){s->misses++;return 0;}p=find_slot(s,ts,focal);if(!p||!(p->mask&(1u<<which))||(p->conflict&(1u<<which))){s->misses++;return 0;}memcpy(out,p->data[which],size);s->hits++;return size;}\n#ifndef CHECK\n#include <glib.h>\n#include <gum/guminterceptor.h>\ntypedef struct {uint64_t index;uint32_t tag;uint8_t type,pad[3];uint64_t count;void*data;} Entry;\nextern unsigned char state[],lock[];\nextern unsigned tags[];\nextern int find_entry(void*,uint32_t,Entry*);\nunsigned state_size(void){return sizeof(State);}\nvoid init(void){memset(state,0,sizeof(State));g_mutex_init((GMutex*)lock);}\nvoid capture(GumInvocationContext*ic){void*raw=gum_invocation_context_get_nth_argument(ic,1);Entry t,f,e;unsigned i;uint64_t ts;uint32_t focal;if(!raw||find_entry(raw,0xe0010,&t)||t.type!=3||t.count!=1||!t.data||find_entry(raw,0x80002,&f)||f.type!=2||f.count!=1||!f.data)return;memcpy(&ts,t.data,8);memcpy(&focal,f.data,4);for(i=0;i<2;i++)if(!find_entry(raw,tags[i],&e)&&e.type==0&&e.count==tone_size(i)&&e.data){g_mutex_lock((GMutex*)lock);cache_put((State*)state,ts,focal,i,e.data,e.count);g_mutex_unlock((GMutex*)lock);}}\nunsigned lookup(uint64_t ts,unsigned focal,unsigned which,void*out,unsigned capacity){unsigned n;g_mutex_lock((GMutex*)lock);n=cache_get((State*)state,ts,focal,which,out,capacity);g_mutex_unlock((GMutex*)lock);return n;}\nunsigned counter(unsigned i){unsigned v=0;g_mutex_lock((GMutex*)lock);if(i<5)v=((unsigned*)state)[i];g_mutex_unlock((GMutex*)lock);return v;}\n#else\n#include <assert.h>\nstatic State s;\nint main(void){unsigned char a[MAX_TONE],b[MAX_TONE];unsigned i;memset(a,17,sizeof(a));cache_put(&s,123,0x40d3d70a,0,a,4104);assert(cache_get(&s,123,0x40d3d70a,0,b,sizeof(b))==4104&&!memcmp(a,b,4104));assert(!cache_get(&s,124,0x40d3d70a,0,b,sizeof(b)));assert(!cache_get(&s,123,0x40247ae1,0,b,sizeof(b)));assert(!cache_get(&s,123,0x40d3d70a,1,b,sizeof(b)));assert(!cache_get(&s,123,0x40d3d70a,0,b,4103));a[100]++;cache_put(&s,123,0x40d3d70a,0,a,4104);assert(!cache_get(&s,123,0x40d3d70a,0,b,sizeof(b)));cache_put(&s,123,0x40d3d70a,1,a,5392);assert(cache_get(&s,123,0x40d3d70a,1,b,sizeof(b))==5392&&!memcmp(a,b,5392));for(i=1;i<=SLOT_COUNT;i++)cache_put(&s,1000+i,0x40d3d70a,0,a,4104);assert(!cache_get(&s,123,0x40d3d70a,1,b,sizeof(b)));assert(cache_get(&s,1000+SLOT_COUNT,0x40d3d70a,0,b,sizeof(b))==4104);return 0;}\n#endif\n";

let toneCacheModule=null;
const toneState=Memory.alloc(3*1024*1024),toneLock=Memory.alloc(16),toneTags=Memory.alloc(8),toneBuffers=[],toneHooks=[];
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
const nameToTag=new NativeFunction(meta.getExportByName('_ZN10MiMetadata14getTagFromNameEPKcPj'),'int',['pointer','pointer']);
const names=['org.quic.camera.GammaData.OfflineGammaOutput','org.quic.camera.gtminfo.OfflineGTMInfo'];
for(let i=0;i<2;i++){const p=toneTags.add(i*4);p.writeU32(0xffffffff);if(nameToTag(Memory.allocUtf8String(names[i]),p)!==0||p.readU32()===0xffffffff)throw Error('Tone tag unavailable');}
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEj'),['uint','uint','int','uint','uint64','pointer'],['pointer','uint']);
const update=new NativeFunction(meta.getExportByName('_ZN10MiMetadata6updateEjPKhm'),'int',['pointer','uint','pointer','ulong']);
const native=Process.enumerateModules().find(m=>m.path==='/vendor/lib64/libcamera_metadata.so');if(!native)throw Error('Native metadata library');
toneCacheModule=new CModule(toneCacheCode,{state:toneState,lock:toneLock,tags:toneTags,find_entry:native.getExportByName('find_camera_metadata_ro_entry')});
if(new NativeFunction(toneCacheModule.state_size,'uint',[])()>3*1024*1024)throw Error('Tone cache capacity');
new NativeFunction(toneCacheModule.init,'void',[])();
const lookup=new NativeFunction(toneCacheModule.lookup,'uint',['uint64','uint','uint','pointer','uint']);
const counter=new NativeFunction(toneCacheModule.counter,'uint',['uint']);
const ctor=meta.getExportByName('_ZN10MiMetadataC2EPK15camera_metadata9OwnerShipb');if(!ctor.equals(meta.base.add(0xa2e0)))throw Error('Metadata constructor identity');
toneHooks.push(Interceptor.attach(ctor,{onEnter:toneCacheModule.capture}));
let repaired=0,attempts=0,errors=0;const installed=new Set();
const observer=Process.attachModuleObserver({onAdded(m){
 if(m.path!=='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so'||installed.has(m.base.toString()))return;installed.add(m.base.toString());
 for(const f of m.enumerateExports().filter(f=>f.type==='function'&&/GetGammaOutput|GetGTMTable/.test(f.name))){
  const which=f.name.includes('GetGammaOutput')?0:1,tag=toneTags.add(which*4).readU32();
  toneHooks.push(Interceptor.attach(f.address,{onEnter(args){this.report=null;++attempts;try{
   const metadata=args[1].readPointer(),old=find(metadata,tag);if(Number(old[4].toString())>0)return;
   const ts=find(metadata,0xe0010),focal=find(metadata,0x80002);
   if(ts[2]!==3||Number(ts[4].toString())!==1||ts[5].isNull()||focal[2]!==2||Number(focal[4].toString())!==1||focal[5].isNull()){send({event:'tone-frame-rejected',reason:'timestamp/focal absent',name:names[which]});return;}
   const timestamp=ts[5].readU64(),bits=focal[5].readU32(),buffer=Memory.alloc(5392),n=lookup(timestamp,bits,which,buffer,5392);
   this.report={event:'tone-frame-transfer',name:names[which],metadata:metadata.toString(),timestamp:timestamp.toString(),focal:focal[5].readFloat(),bytes:n};
   if(!n){this.report.missingOrAmbiguous=true;return;}
   this.report.updateStatus=update(metadata,tag,buffer,n);const verified=find(metadata,tag);this.report.inputAliased=verified[5].equals(buffer);if(this.report.inputAliased)toneBuffers.push(buffer);this.report.verified=verified[2]===0&&Number(verified[4].toString())===n;
   if(this.report.verified)repaired++;
  }catch(e){errors++;send({event:'tone-frame-error',error:String(e)});}},onLeave(r){if(this.report)send({...this.report,helperStatus:r.toInt32()});}}));
 }
}});
send({event:'tone-frame-trial-ready',scope:'original private M9/M3 helpers; actual timestamp+focal exact; missing tags only',debugHelperQuota:false,noSyntheticValues:true});
rpc.exports={stop(){observer.detach();toneHooks.forEach(h=>h.detach());Interceptor.flush();return {repaired,attempts,errors,cache:['cursor','stored','hits','misses','conflicts'].map((name,i)=>({name,value:counter(i)})),originalPayloadsOnly:true};}};

const fieldTone=rpc.exports;
rpc.exports={load(){return fieldAec.load();},async stop(){const aec=await fieldAec.stop();return {aec,tone:fieldTone.stop()};}};

;(async()=>{try{const result=await rpc.exports.load();send({event:"__leica_ready__",result});}catch(error){send({event:"__leica_failed__",error:String(error),stack:error.stack});}})();
