'use strict';
// Read-only payload observation at the private source protobuf boundary.
const keep=[], slots=[]; let cm=null, state=null;
function moduleNamed(name){
 const rows=Process.enumerateModules().filter(m=>m.path.includes('/official-awb/lib/')&&m.name===name);
 if(rows.length!==1)throw Error('Private module identity '+name);return rows[0];
}
function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
function report(){
 const n=Math.min(state.readU32(),256), rows=[];
 for(let i=0;i<n;i++){
  const p=state.add(8+256*i);rows.push({key:hex(p,28),module:p.add(28).readUtf8String(),bytes:p.add(96).readU32(),hash:p.add(104).readU64().toString(16),prefix:hex(p.add(112),128),parsed:p.add(240).readU32()});
 }
 return {count:state.readU32(),rows};
}
rpc.exports={load(){
 const dc=moduleNamed('libmituning_datacenter.so'),base=moduleNamed('libmituning_datacenter_base.so'),pb=moduleNamed('libprotobuf-cpp-full-21.12.so');
 const get=base.base.add(0x34afc),parse=pb.getExportByName('_ZN6google8protobuf11MessageLite14ParseFromArrayEPKvi');
 if(hex(get,16)!=='ff4301d1f85f01a9f65702a9f44f03a9')throw Error('GetTuningData head');
 const specs=[[dc.base.add(0x64040),get,'capture_get'],[base.base.add(0x835a8),parse,'capture_parse']];
 for(const [slot,expected] of specs)if(!slot.readPointer().equals(expected))throw Error('Private import mismatch '+slot);
 state=Memory.alloc(8+256*256);state.writeByteArray(new Uint8Array(8+256*256));
 const contexts=Memory.alloc(64*16+32);contexts.writeByteArray(new Uint8Array(64*16+32));
 cm=new CModule(`
 #include <stdint.h>
 #include <string.h>
 #include <glib.h>
 extern unsigned char state[],contexts[];
 extern uintptr_t thread_self(void);
 extern void *actual_get(void*,void*,void*,void*);
 extern int actual_parse(void*,const void*,int);
 typedef struct {uintptr_t thread;unsigned char *record;} Context;
 static GMutex *lock(void){return (GMutex*)contexts;}
 static Context *rows(void){return (Context*)(contexts+32);}
 void init(void){g_mutex_init(lock());}
 void *capture_get(void*a,void*key,void*info,void*desc){
  unsigned i,j,slot=64;unsigned char*r=0,*previous=0;void *result;uintptr_t thread=thread_self();
  g_mutex_lock(lock());i=(*(unsigned*)state)++;
  if(i<256){r=state+8+256*i;for(j=0;j<64;j++)if(rows()[j].thread==thread){slot=j;break;}
   if(slot==64)for(j=0;j<64;j++)if(!rows()[j].thread){slot=j;break;}
   if(slot<64){previous=rows()[slot].record;rows()[slot].thread=thread;rows()[slot].record=r;}}
  g_mutex_unlock(lock());
  if(r){unsigned char*s=(unsigned char*)info+24;const char*name=(s[0]&1)?*(char**)(s+16):(char*)s+1;
   memcpy(r,key,28);for(j=0;j<63&&name[j];j++)r[28+j]=name[j];}
  result=actual_get(a,key,info,desc);
  if(slot<64){g_mutex_lock(lock());rows()[slot].record=previous;if(!previous)rows()[slot].thread=0;g_mutex_unlock(lock());}
  return result;
 }
 int capture_parse(void*a,const void*data,int n){
  unsigned j;unsigned char*r=0;uintptr_t thread=thread_self();uint64_t hash=14695981039346656037ULL;int result;
  g_mutex_lock(lock());for(j=0;j<64;j++)if(rows()[j].thread==thread){r=rows()[j].record;break;}g_mutex_unlock(lock());
  if(r&&data&&n>0&&n<=1048576){*(unsigned*)(r+96)=n;memcpy(r+112,data,n<128?n:128);
   for(j=0;j<(unsigned)n;j++){hash^=((const unsigned char*)data)[j];hash*=1099511628211ULL;}*(uint64_t*)(r+104)=hash;}
  result=actual_parse(a,data,n);if(r)*(unsigned*)(r+240)=result;return result;
 }
 `,{state,contexts,thread_self:Process.getModuleByName('libc.so').getExportByName('pthread_self'),actual_get:get,actual_parse:parse});
 new NativeFunction(cm.init,'void',[])();keep.push(state,contexts,cm);
 for(const [slot,original,name] of specs){const protection=Process.findRangeByAddress(slot).protection;if(!Memory.protect(slot,8,'rw-'))throw Error('Protect');slot.writePointer(cm[name]);Memory.protect(slot,8,protection);slots.push({slot,original,protection});}
 send({event:'selected-tuning-ready'});return true;
},stop(){
 // Caller stops the camera before removal; no source algorithm or files changed.
 for(const s of slots){Memory.protect(s.slot,8,'rw-');s.slot.writePointer(s.original);Memory.protect(s.slot,8,s.protection);}
 const result=report();send({event:'selected-tuning-result',...result});return result;
}};
