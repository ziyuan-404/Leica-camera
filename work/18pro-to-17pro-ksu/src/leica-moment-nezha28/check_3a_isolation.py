#!/usr/bin/env python3
"""Run the transformed native callbacks with counted OEM stubs, offline only."""
import json
import subprocess
import tempfile
from pathlib import Path
from prepare_3a_isolation import embedded, transform_awb, transform_field

ROOT = Path(__file__).resolve().parents[2]
RESUME = ROOT / 'evidence/leica-moment-nezha28/resume-20261010'
STUBS = r'''
#include <assert.h>
typedef int GMutex;
static void g_mutex_lock(GMutex *p){(void)p;}
static void g_mutex_unlock(GMutex *p){(void)p;}
static void g_mutex_init(GMutex *p){*p=0;}
typedef struct {void *args[3];unsigned char data[64];} GumInvocationContext;
static void *gum_invocation_context_get_listener_invocation_data(GumInvocationContext *p,unsigned n){assert(n<=64);return p->data;}
static void *gum_invocation_context_get_nth_argument(GumInvocationContext *p,unsigned n){return p->args[n];}
static void *gum_invocation_context_get_return_value(GumInvocationContext *p){(void)p;return 0;}
'''
COMMON = r'''
State state;
static unsigned set_calls,get_calls,process_calls,set_status;
int original_create(List*a,void**b){(void)a;(void)b;return 0;}
int original_set(void*a,List*b){(void)a;(void)b;set_calls++;return set_status;}
int original_process(void*a,List*b,List*c){(void)a;(void)b;process_calls++;Output*r=c->rows;for(unsigned i=0;i<c->count;i++){memset(r[i].data,0,r[i].size);r[i].written=r[i].size;}return 0;}
void original_destroy(void*a,List*b){(void)a;(void)b;}
void *pool_query_address;
void *pool_instance(void){return 0;}
void pool_query(void*a,void*b,void*c,int d,void*e){(void)a;(void)b;(void)c;(void)d;(void)e;}
void shared_release(void*a){(void)a;}
int pool_lock(void*a){(void)a;return 0;}
int pool_unlock(void*a){(void)a;return 0;}
static void invoke(GumInvocationContext *ic,void(*f)(GumInvocationContext*),void*target,void*in,void*out){memset(ic,0,sizeof(*ic));ic->args[0]=target;ic->args[1]=in;ic->args[2]=out;enter(ic);f(ic);assert(state.active==0);}
'''
AWB = r'''
void *scene_key;
void power_create(void*a,void*b){(void)a;(void)b;}
void power_destroy(void*a){(void)a;}
unsigned power_flag(void*a){(void)a;return 0;}
int original_get(void*a,Get*b){(void)a;(void)b;get_calls++;return 0;}
int main(void){
 init();Camera*c=&state.cameras[0];c->target=c;c->source=c;c->info[1]=0;
 uint32_t info[4]={0};uint64_t request=7;List oem={0};
 Input rows[]={{info,16,16},{&request,8,26},{&oem,16,40}};List list={rows,3,0};GumInvocationContext ic;
 for(unsigned module=0;module<=256;module+=module?93:163){
  unsigned before=set_calls;state.modes[0][7]=(Mode){7,module,1};invoke(&ic,set_leave,c,&list,0);
  assert(set_calls==before+1&&c->ready&&c->module==module&&!c->failed);
 }
 assert(set_calls==3);
 state.modes[0][7]=(Mode){135,256,1};invoke(&ic,set_leave,c,&list,0);assert(!c->ready&&set_calls==4);
 state.modes[0][7]=(Mode){7,256,0};invoke(&ic,set_leave,c,&list,0);assert(!c->ready&&set_calls==5);
 Output outputs[13];for(unsigned i=0;i<13;i++)outputs[i]=(Output){0,0,0,0xffffffffu,0};Input input={info,16,2};Get get={2,0,{&input,1,0},{outputs,13,0}};
 invoke(&ic,get_leave,c,&get,0);assert(get_calls==1);
 state.modes[0][7]=(Mode){7,256,1};invoke(&ic,set_leave,c,&list,0);invoke(&ic,get_leave,c,&get,0);assert(get_calls==2&&set_calls==6);
 state.modes[0][7]=(Mode){7,163,1};invoke(&ic,set_leave,c,&list,0);invoke(&ic,get_leave,c,&get,0);assert(get_calls==3&&c->module==163);
 state.modes[0][7]=(Mode){7,256,1};invoke(&ic,set_leave,c,&list,0);assert(set_calls==8&&c->ready&&!c->failed);
 return 0;
}
'''
AEC = r'''
void *source_table[8],*pre_exp_key;unsigned lofic_tag,module_tag;
int request_data(void*a,unsigned*b,void**c,uint64_t*d,uint64_t e){(void)a;(void)b;(void)c;(void)d;(void)e;return -1;}
void *original_history(void*a,unsigned char b){(void)b;return a;}
int original_get(void*a,Get*b){(void)a;get_calls++;Output*r=b->outputs.rows;memset(r->data,0,r->size);r->written=r->size;return 0;}
int main(void){
 init();Camera*c=&state.cameras[0];unsigned char source[48]={0},engine[176]={0},flow[32]={0};void*p=engine;memcpy(source+40,&p,8);p=flow;memcpy(engine+0xa8,&p,8);p=c;memcpy(flow+0x10,&p,8);c->source=source;c->target=c;
 uint32_t info[4]={0};uint64_t request=7;Input rows[]={{info,16,20},{&request,8,41}};List list={rows,2,0};Get get={1,0,{0},{0}};GumInvocationContext ic;
 /* Original cold Get-before-Set lifecycle remains intact. */
 invoke(&ic,get_leave,c,&get,0);assert(c->initialized==1&&get_calls==1);
 for(unsigned module=0;module<=256;module+=module?93:163){
  unsigned before=set_calls;state.producers[0][7]=(Producer){7,1,0,module,1};invoke(&ic,set_leave,c,&list,0);
  assert(set_calls==before+1&&c->mode_ready&&c->module==module&&!c->failed);
  if(module!=256){rows[0].type=8;List out={0};c->sets=2;invoke(&ic,process_leave,c,&list,&out);assert(process_calls==0);rows[0].type=20;}
 }
 assert(set_calls==3&&c->mode_ready&&c->module==256);
 rows[0].type=8;List out={0};invoke(&ic,process_leave,c,&list,&out);assert(process_calls==1);
 rows[0].type=20;state.producers[0][7]=(Producer){71,1,0,256,1};invoke(&ic,set_leave,c,&list,0);assert(!c->mode_ready&&!c->module&&!c->paired&&set_calls==4);
 rows[0].type=8;invoke(&ic,process_leave,c,&list,&out);assert(process_calls==1);
 rows[0].type=20;state.producers[0][7]=(Producer){7,1,0,163,1};invoke(&ic,set_leave,c,&list,0);invoke(&ic,get_leave,c,&get,0);assert(get_calls==2&&c->module==163);
 rows[0].type=8;invoke(&ic,process_leave,c,&list,&out);assert(process_calls==1);
 rows[0].type=20;state.producers[0][7]=(Producer){7,1,0,256,1};invoke(&ic,set_leave,c,&list,0);
 rows[0].type=8;invoke(&ic,process_leave,c,&list,&out);assert(process_calls==2&&!c->failed);
 /* An attempted but failed source Set retains the original failure guard. */
 rows[0].type=20;set_status=1;invoke(&ic,set_leave,c,&list,0);assert(c->failed);
 invoke(&ic,get_leave,c,&get,0);assert(get_calls==2);
 return 0;
}
'''


def main():
    inputs = [RESUME / 'ksu110/module/scripts', RESUME / 's1s2/scripts']
    inputs += [ROOT / f'evidence/install-20261011/device-bundles/{d}/adapted/scripts-candidate' for d in ('pudding', 'popsicle')]
    with tempfile.TemporaryDirectory(prefix='3a-isolation-') as temporary:
        folder = Path(temporary)
        checked = 0
        for base in inputs:
            for filename, name, transform, harness in [('awb-live.js','liveCode',transform_awb,AWB),('field.js','aecShadowCode',transform_field,AEC)]:
                path = base / filename
                if not path.exists() and filename == 'field.js':
                    path = base / 'field.js.s1cand'
                if not path.exists():
                    continue
                text = path.read_text()
                result = transform(text)
                _, before = embedded(text, name)
                _, after = embedded(result, name)
                assert 'original_create(list,&c->source)' in after
                if name == 'liveCode':
                    assert after == before, 'AWB lifecycle changed'
                else:
                    start = before.index('void get_leave');end = before.index('void process_leave', start)
                    assert before[start:end] in after, 'AEC Get lifecycle changed'
                # No sensor table, create lifetime, original policy or pixel
                # serializer may change as part of execution isolation.
                assert before[before.index('static const char *names') if 'static const char *names' in before else before.index('static const char*names'):].split(';',1)[0] in after
                try:
                    transform(result)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Double application accepted')
                # Test an exact request-gate producer contract, not unrelated
                # whitespace or a sensor-specific string.
                broken = text.replace('use=list;r=list->rows;' if name=='liveCode' else 'c->paired=0;c->pre_valid=0;c->target=', 'changed-contract', 1)
                try:
                    transform(broken)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Unknown input contract accepted')
                js = folder / 'candidate.js';js.write_text(result)
                subprocess.run(['node','--check',str(js)],check=True)
                # Test actual native functions, not a Python model of guards.
                native = after.replace('#include <gum/guminterceptor.h>','').replace('#include <glib.h>','')
                source = folder / 'check.c';source.write_text(STUBS + native + COMMON + harness)
                executable = folder / 'check'
                subprocess.run(['cc','-std=c11','-fsanitize=address,undefined',str(source),'-o',str(executable)],check=True)
                subprocess.run([str(executable)],check=True)
                checked += 1
        assert checked >= 6, 'Protected template or device-bundle inputs missing'
        print(json.dumps({'passed':True,'protectedInputs':checked,'nativeCallbacksExecuted':True,'deviceAccess':False,'vendorElfExecuted':False}))


if __name__ == '__main__':
    main()
