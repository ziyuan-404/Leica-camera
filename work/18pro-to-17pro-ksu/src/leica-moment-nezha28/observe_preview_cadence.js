'use strict';
// Bounded native-only timestamps: no JS callback, dumpsys or logging per frame.
const capacity=8192,state=Memory.alloc(64+capacity*32);
state.writeByteArray(new Uint8Array(64+capacity*32));
const cm=new CModule(`
#include <stdint.h>
#include <string.h>
#include <glib.h>
#include <gum/guminterceptor.h>
typedef struct {long sec,nsec;} Timespec;
extern int clock_gettime(int,Timespec*);
typedef struct {uint64_t surface,ns,duration,ok;} Frame;
typedef struct {GMutex lock;unsigned count,overflow;Frame frames[8192];} State;
typedef struct {uint64_t surface,start;} Call;
extern State state;
uint64_t now(void){Timespec t;return clock_gettime(1,&t)?0:(uint64_t)t.sec*1000000000+t.nsec;}
void init(void){g_mutex_init(&state.lock);}
void enter(GumInvocationContext*ic){Call*c=gum_invocation_context_get_listener_invocation_data(ic,sizeof(Call));c->surface=(uintptr_t)gum_invocation_context_get_nth_argument(ic,1);c->start=now();}
void leave(GumInvocationContext*ic){Call*c=gum_invocation_context_get_listener_invocation_data(ic,sizeof(Call));uint64_t end=now();g_mutex_lock(&state.lock);if(state.count<8192)state.frames[state.count++]=(Frame){c->surface,end,end-c->start,(uintptr_t)gum_invocation_context_get_return_value(ic)};else state.overflow++;g_mutex_unlock(&state.lock);}
unsigned copy(void*out){unsigned n;g_mutex_lock(&state.lock);n=state.count;memcpy(out,state.frames,n*sizeof(Frame));g_mutex_unlock(&state.lock);return n;}
unsigned overflow(void){return state.overflow;}
`,{state,clock_gettime:Module.getGlobalExportByName('clock_gettime')});
new NativeFunction(cm.init,'void',[])();
const egl=Process.getModuleByName('libEGL.so');
const hook=Interceptor.attach(egl.getExportByName('eglSwapBuffers'),{onEnter:cm.enter,onLeave:cm.leave});
send({event:'preview-cadence-ready',pid:Process.id,metric:'EGL swap completion; separate from sensor frame delivery'});
rpc.exports={stop(){hook.detach();Interceptor.flush();const out=Memory.alloc(capacity*32),n=new NativeFunction(cm.copy,'uint',['pointer'])(out),rows=[];for(let i=0;i<n;i++){const p=out.add(i*32);rows.push([p.readU64().toString(),p.add(8).readU64().toString(),p.add(16).readU64().toString(),p.add(24).readU64().toString()]);}const overflow=new NativeFunction(cm.overflow,'uint',[])();cm.dispose();return {rows,overflow,metric:'EGL swap completion; no per-frame JavaScript'};}};
