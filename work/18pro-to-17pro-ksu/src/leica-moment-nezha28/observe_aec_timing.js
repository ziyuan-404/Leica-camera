const privateFactoryRetained=[];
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
function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}



const specs=[{"name": "target-set", "path": "/odm/lib64/camera/components/com.xiaomi.stats.aec.so", "id": "79f5549a5f321654097c187903547003", "va": 67536}, {"name": "target-process", "path": "/odm/lib64/camera/components/com.xiaomi.stats.aec.so", "id": "79f5549a5f321654097c187903547003", "va": 50080}, {"name": "target-get", "path": "/odm/lib64/camera/components/com.xiaomi.stats.aec.so", "id": "79f5549a5f321654097c187903547003", "va": 57824}, {"name": "source-set", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/com.xiaomi.stats.aec.so", "id": "67800205035694d8d125f9fd7e787a7b", "va": 71760}, {"name": "source-process", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/com.xiaomi.stats.aec.so", "id": "67800205035694d8d125f9fd7e787a7b", "va": 50864}, {"name": "source-get", "path": "/data/vendor/camera/leica-moment-nezha28/official-aec/lib/com.xiaomi.stats.aec.so", "id": "67800205035694d8d125f9fd7e787a7b", "va": 61392}];
const state=Memory.alloc(1024*1024);state.writeByteArray(new Uint8Array(1024*1024));
const cm=new CModule("\n#include <stdint.h>\n#include <string.h>\n#include <glib.h>\n#include <gum/guminterceptor.h>\ntypedef struct {long sec,nsec;} Timespec;extern int clock_gettime(int,Timespec*);\ntypedef struct {uint64_t kind,self,ns,duration,status;} Row;\ntypedef struct {GMutex lock;unsigned count,overflow;Row rows[16384];} State;\ntypedef struct {uint64_t kind,self,start;} Call;extern State state;\nuint64_t now(void){Timespec t;return clock_gettime(1,&t)?0:(uint64_t)t.sec*1000000000+t.nsec;}\nvoid init(void){g_mutex_init(&state.lock);}\nvoid begin(GumInvocationContext*ic,unsigned kind){Call*c=gum_invocation_context_get_listener_invocation_data(ic,sizeof(Call));c->kind=kind;c->self=(uintptr_t)gum_invocation_context_get_nth_argument(ic,0);c->start=now();}\nvoid leave(GumInvocationContext*ic){Call*c=gum_invocation_context_get_listener_invocation_data(ic,sizeof(Call));uint64_t end=now();g_mutex_lock(&state.lock);if(state.count<16384)state.rows[state.count++]=(Row){c->kind,c->self,end,end-c->start,(uintptr_t)gum_invocation_context_get_return_value(ic)};else state.overflow++;g_mutex_unlock(&state.lock);}\nunsigned copy(void*out){unsigned n;g_mutex_lock(&state.lock);n=state.count;memcpy(out,state.rows,n*sizeof(Row));g_mutex_unlock(&state.lock);return n;}\nunsigned overflow(void){return state.overflow;}\nvoid enter0(GumInvocationContext*ic){begin(ic,0);}\nvoid enter1(GumInvocationContext*ic){begin(ic,1);}\nvoid enter2(GumInvocationContext*ic){begin(ic,2);}\nvoid enter3(GumInvocationContext*ic){begin(ic,3);}\nvoid enter4(GumInvocationContext*ic){begin(ic,4);}\nvoid enter5(GumInvocationContext*ic){begin(ic,5);}\n",{state,clock_gettime:Module.getGlobalExportByName('clock_gettime')});
new NativeFunction(cm.init,'void',[])();
const hooks=specs.map((s,i)=>Interceptor.attach(privateFactoryModule(s.path,s.id).base.add(s.va),{onEnter:cm['enter'+i],onLeave:cm.leave}));
send({event:'aec-timing-ready',monoNs:new NativeFunction(cm.now,'uint64',[])().toString(),wallMs:Date.now()});
rpc.exports={stop(){hooks.forEach(h=>h.detach());Interceptor.flush();const out=Memory.alloc(16384*40),n=new NativeFunction(cm.copy,'uint',['pointer'])(out),rows=[];for(let i=0;i<n;i++){const p=out.add(i*40);rows.push(Array.from({length:5},(_,j)=>p.add(j*8).readU64().toString()));}const overflow=new NativeFunction(cm.overflow,'uint',[])();cm.dispose();return {specs,rows,overflow,readOnly:true};}};
