#include <stdint.h>
#include <string.h>
#include <stddef.h>

enum { MODE_CAMERA_COUNT=16, MODE_RING_SIZE=128 };
typedef struct { uint64_t request; unsigned module,valid; } Mode;
/* Helpers do not lock: production callers hold state.mutex; lifecycle callers
 * first hold the owning Camera mutex, matching set_leave's lock order. */
static void mode_ring_clear(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera){
 if(camera<MODE_CAMERA_COUNT)memset(modes[camera],0,sizeof(modes[camera]));
}
static void mode_ring_publish(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera,uint64_t request,unsigned module){
 if(camera<MODE_CAMERA_COUNT)modes[camera][request%MODE_RING_SIZE]=(Mode){request,module,1};
}
static int mode_ring_lookup(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera,uint64_t request,unsigned *module){
 Mode m;if(camera>=MODE_CAMERA_COUNT||!request||!module)return 0;
 m=modes[camera][request%MODE_RING_SIZE];*module=m.module;return m.valid&&m.request==request;
}

typedef struct { void *data; uint32_t size,type; } Input;
typedef struct { void *data; uint32_t size,written,type,pad; } Output;
typedef struct { void *rows; uint32_t count,pad; } List;
typedef struct { uint32_t type,pad; List inputs,outputs; } Get;
/* Translate the two original wrapper contracts, not algorithm values.
 * Source QSeg tail=0 identifies the target producer's QSeg (not MIseg) path.
 * The target spectral consumer explicitly zeros the four absent fields;
 * preserve that hardware meaning and move its real mode from 0x78 to 0x88.
 * Source-only AI bypass/ASD tuning inputs are read from original runtime objects. */
typedef struct {Output rows[33];List list;uint64_t seg[38407];uint32_t spectral[2][35];unsigned legend;} OemCopy;
static int copy_oem(List *old,OemCopy *copy,unsigned module){
 static const unsigned sizes[21]={160,16,4,48004,204,4,4,307248,124,124,28,12,4,8,128,8,16,16,4,1168,28};
 unsigned i,seen=0;Output *rows;
 if(!old||old->count>32||(!old->rows&&old->count))return 0;
 rows=old->rows;
 for(i=0;i<old->count;i++){
  unsigned type=rows[i].type;copy->rows[i]=rows[i];
  if(type==0xffffffffu)continue;
  if(type>20||rows[i].size!=sizes[type]||(seen&(1u<<type)))return 0;
  seen|=1u<<type;copy->rows[i].type=type<13?type:type<19?type+1:type+2;
  if(type==7){
   copy->rows[i].size=307256;
   if(rows[i].data){memcpy(copy->seg,rows[i].data,307248);memset((char*)copy->seg+307248,0,8);copy->rows[i].data=copy->seg;}
  }else if(type==8||type==9){
   unsigned *out=copy->spectral[type-8];copy->rows[i].size=140;
   if(rows[i].data){memcpy(out,rows[i].data,120);memset(out+30,0,16);memcpy(out+34,(char*)rows[i].data+120,4);copy->rows[i].data=out;}
  }
 }
 copy->legend=module==256;copy->rows[old->count]=(Output){&copy->legend,4,0,23,0};
 copy->list=(List){copy->rows,old->count+1,0};return 1;
}
static int identity(List *list,int process,unsigned *camera,uint64_t *request) {
  unsigned i,found=0; Input *r;
  if(!list||!list->rows||list->count>64)return 0;
  r=list->rows; *request=0;
  for(i=0;i<list->count;i++){
    if(r[i].type==(process?6:16)&&r[i].size==16&&r[i].data){*camera=((uint32_t*)r[i].data)[1];found=1;}
    if(r[i].type==(process?0:26)&&r[i].size==8&&r[i].data)*request=*(uint64_t*)r[i].data;
  }
  return found&&(*camera==0||*camera==2||*camera==3);
}
static int output_slots(List *list,Output **gain,Output **cct,Output **ccm){
  unsigned i;Output *r;
  if(!list||!list->rows||list->count>32)return 0;
  *gain=*cct=*ccm=0;r=list->rows;
  for(i=0;i<list->count;i++){
    if(r[i].type==1&&r[i].size==12&&r[i].data)*gain=&r[i];
    if(r[i].type==2&&r[i].size==4&&r[i].data)*cct=&r[i];
    if(r[i].type==10&&r[i].size==212&&r[i].data)*ccm=&r[i];
  }
  return *gain&&*cct&&*ccm;
}
static int valid_color(Output *outputs,float *gains,unsigned cct,unsigned *ccm){
 return outputs[0].written==12&&outputs[1].written==4&&outputs[2].written==212&&gains[0]>0&&gains[0]<32&&gains[1]>0&&gains[1]<32&&gains[2]>0&&gains[2]<32&&cct>=1000&&cct<=50000&&ccm[0]<=4;
}
static void copy_color(Output *g,Output *t,Output *matrix,float *gains,unsigned *cct,unsigned *ccm){
 memcpy(g->data,gains,12);g->written=12;memcpy(t->data,cct,4);t->written=4;memcpy(matrix->data,ccm,212);matrix->written=212;
}
typedef struct {Get get;Output rows[13],nested[3];List list;uint64_t storage[13][76];float gains[3];unsigned cct,ccm[53];} GetCopy;
static int copy_get(Get *original,GetCopy *copy,unsigned camera){
 unsigned i,found=0;Input *in;Output *out;
 if(!original||!(original->type==2||original->type==6||original->type==7||original->type==8||original->type==9||original->type==12)||original->inputs.count>64||!original->inputs.rows||original->outputs.count!=13||!original->outputs.rows)return 0;
 in=original->inputs.rows;out=original->outputs.rows;
 for(i=0;i<original->inputs.count;i++)if(in[i].type!=0xffffffffu){if(in[i].type!=2||in[i].size!=16||!in[i].data||((unsigned*)in[i].data)[1]!=camera)return 0;found=1;}
 if(!found)return 0;
 memset(copy,0,sizeof(*copy));copy->get=*original;copy->get.outputs.rows=copy->rows;
 for(i=0;i<13;i++){
  unsigned type=out[i].type,size=out[i].size,expected=0;copy->rows[i]=out[i];copy->rows[i].written=0;copy->rows[i].data=0;
  if(type==0xffffffffu)continue;
  switch(type){case 1:expected=16;break;case 4:expected=4;break;case 5:case 6:expected=604;break;case 7:expected=8;break;case 10:expected=92;break;default:return 0;}
  if(size!=expected||!out[i].data)return 0;
  copy->rows[i].data=copy->storage[i];
  if(type==1){
   copy->nested[0]=(Output){copy->gains,12,0,1,0};copy->nested[1]=(Output){&copy->cct,4,0,2,0};copy->nested[2]=(Output){copy->ccm,212,0,10,0};
   copy->list=(List){copy->nested,3,0};copy->rows[i].data=&copy->list;
  }
 }
 return 1;
}
#ifndef CHECK
#include <gum/guminterceptor.h>
#include <glib.h>
typedef struct {
 GMutex mutex;void *target,*source;uint32_t info[4];
 unsigned ready,module,flag,failed,creates,sets,gets,frames,routed,errors,get_routed,get_valid;
 unsigned power_ready,bypass,scene,scene_reads,scene_misses;uint64_t power[69];
 uint64_t request;
 Input set_rows[64];List set_list;OemCopy oem;
 float gains[3];unsigned cct;uint32_t ccm[53];Output outputs[3];List output_list;
 GetCopy get_copy;
} Camera;
typedef struct { GMutex mutex;unsigned stopped,active,route;Mode modes[16][128];Camera cameras[16]; } State;
typedef struct { void *a0,*a1,*a2;unsigned active; } Invocation;
extern State state;
extern int original_create(List*,void**);
extern int original_set(void*,List*);
extern int original_get(void*,Get*);
extern int original_process(void*,List*,List*);
extern void original_destroy(void*,List*);
extern void power_create(void*,void*);
extern void power_destroy(void*);
extern unsigned power_flag(void*);
extern void *pool_instance(void);
extern void pool_query(void*,void*,void*,int,void*);
extern void *pool_query_address;
extern void shared_release(void*);
extern int pool_lock(void*);
extern int pool_unlock(void*);
extern void *scene_key;
static int read_scene(unsigned *value){
 void *shared[2]={0,0},*pool,*node,*data;int ok=0;
 pool_query(shared,pool_instance(),&scene_key,-1,pool_query_address);pool=shared[0];
 if(pool&&((unsigned(*)(void*))(*(void***)pool)[0])(pool)==0x1000008u){
  if(!pool_lock((char*)pool+8)){
   if(*(void**)((char*)pool+0x48)&&(node=*(void**)((char*)pool+0x38))&&(data=*(void**)((char*)node+0x18))){*value=*(unsigned*)data;ok=1;}
   pool_unlock((char*)pool+8);
  }
 }
 if(shared[1])shared_release(shared[1]);return ok;
}
static Invocation *inv(GumInvocationContext *ic){return gum_invocation_context_get_listener_invocation_data(ic,sizeof(Invocation));}
static void finish(Invocation *q){if(q&&q->active){g_mutex_lock(&state.mutex);state.active--;g_mutex_unlock(&state.mutex);q->active=0;}}
void enter(GumInvocationContext *ic){
 Invocation *q=inv(ic);if(!q)return;memset(q,0,sizeof(*q));
 g_mutex_lock(&state.mutex);if(!state.stopped){q->active=1;state.active++;}g_mutex_unlock(&state.mutex);
 if(q->active){q->a0=gum_invocation_context_get_nth_argument(ic,0);q->a1=gum_invocation_context_get_nth_argument(ic,1);q->a2=gum_invocation_context_get_nth_argument(ic,2);}
}
static Camera *find(void *target){unsigned i;for(i=0;i<16;i++)if(state.cameras[i].target==target&&target)return &state.cameras[i];return 0;}
void oem_leave(GumInvocationContext *ic){
 Invocation *q=inv(ic);unsigned camera,*module;uint64_t request;void *info;
 if(!q||!q->active)return;
 camera=*(unsigned*)((char*)q->a1+0x35c);request=*(uint64_t*)((char*)q->a1+8);
 info=*(void**)((char*)q->a0+0x73650);
 if(camera<16&&info&&(module=*(unsigned**)((char*)info+0xb8))){
  g_mutex_lock(&state.mutex);mode_ring_publish(state.modes,camera,request,*module);g_mutex_unlock(&state.mutex);
 }
 finish(q);
}
void create_leave(GumInvocationContext *ic){
 Invocation *q=inv(ic);List *list;Input *rows;Camera *c;unsigned i,camera=16;void *info=0;const char *sensor=0;
 static const char *names[4]={"pandora_sunny_stx9500u_wide_ii",0,"pandora_sunny_ov50m_ultra_i","pandora_ofilm_s5kjn5_tele_ii"};
 if(!q||!q->active)return;
 if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;
 list=q->a0;if(!list||list->count!=8||!list->rows)goto done;rows=list->rows;
 for(i=0;i<8;i++){if(rows[i].type==5&&rows[i].size==16)info=rows[i].data;if(rows[i].type==7&&rows[i].size==128)sensor=rows[i].data;}
 if(!info||!sensor)goto done;camera=((unsigned*)info)[1];
 if(camera>3||!names[camera]||strncmp(sensor,names[camera],128))goto done;
 c=&state.cameras[camera];g_mutex_lock(&c->mutex);
 if(c->source){c->errors++;g_mutex_unlock(&c->mutex);goto done;}
 g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);g_mutex_unlock(&state.mutex);
 c->target=*(void**)q->a1;memcpy(c->info,info,16);c->ready=c->failed=0;
 if(original_create(list,&c->source)||!c->source){c->failed=1;c->errors++;}else{
  unsigned char name[24]={10,'A','I','A','W','B',0};
  memset(c->power,0,sizeof(c->power));power_create(c->power,name);c->power_ready=1;c->creates++;
 }
 g_mutex_unlock(&c->mutex);
 done:finish(q);
}
void set_leave(GumInvocationContext *ic){
 Invocation *q=inv(ic);Camera *c;List *list,*use;Input *r;unsigned camera,i,known=0,module=0;uint64_t request;
 if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;
 g_mutex_lock(&c->mutex);if(!c->source||c->failed)goto unlock;
 list=q->a1;if(!identity(list,0,&camera,&request)||c->info[1]!=camera){c->failed=1;c->errors++;goto unlock;}
 if(request){g_mutex_lock(&state.mutex);known=mode_ring_lookup(state.modes,camera,request,&module);g_mutex_unlock(&state.mutex);}
 use=list;r=list->rows;
 {
  memcpy(c->set_rows,r,list->count*sizeof(Input));c->set_list.rows=c->set_rows;c->set_list.count=list->count;use=&c->set_list;
  for(i=0;i<list->count;i++)if(r[i].type==40)break;
  if(i==list->count){if(known){c->failed=1;c->errors++;goto unlock;}}else{
  if(r[i].size!=16||!r[i].data){c->failed=1;c->errors++;goto unlock;}
  if(!copy_oem(r[i].data,&c->oem,module)){c->failed=1;c->errors++;goto unlock;}
  c->set_rows[i].data=&c->oem.list;
  if(c->oem.list.count>31){c->failed=1;c->errors++;goto unlock;}
  c->bypass=power_flag(c->power)==2;
  c->oem.rows[c->oem.list.count++]=(Output){&c->bypass,4,0,13,0};
  if(read_scene(&c->scene)){c->scene_reads++;c->oem.rows[c->oem.list.count++]=(Output){&c->scene,4,0,20,0};}else c->scene_misses++;
  }
 }
 if(original_set(c->source,use)){c->failed=1;c->errors++;}else{c->sets++;c->ready=known;c->module=module;c->request=request;}
 unlock:g_mutex_unlock(&c->mutex);done:finish(q);
}
void process_leave(GumInvocationContext *ic){
 Invocation *q=inv(ic);Camera *c;unsigned camera;uint64_t request;Output *g,*t,*matrix;int status;
 if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;
 g_mutex_lock(&c->mutex);if(!c->source||c->failed||!c->ready||c->module!=256)goto unlock;
 if(!identity(q->a1,1,&camera,&request)||camera!=c->info[1]||request!=c->request){c->errors++;goto unlock;}
 c->outputs[0]=(Output){c->gains,12,0,1,0};c->outputs[1]=(Output){&c->cct,4,0,2,0};c->outputs[2]=(Output){c->ccm,212,0,10,0};
 c->output_list=(List){c->outputs,3,0};status=original_process(c->source,q->a1,&c->output_list);c->frames++;
 if(status||!valid_color(c->outputs,c->gains,c->cct,c->ccm)||!output_slots(q->a2,&g,&t,&matrix)){
  c->failed=1;c->errors++;goto unlock;
 }
 if(!state.route)goto unlock;
 copy_color(g,t,matrix,c->gains,&c->cct,c->ccm);c->routed++;
 unlock:g_mutex_unlock(&c->mutex);done:finish(q);
}
void get_leave(GumInvocationContext *ic){
 Invocation *q=inv(ic);Camera *c;Get *original;GetCopy *copy;Output *rows,*g,*t,*matrix;unsigned i;
 if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;
 g_mutex_lock(&c->mutex);
 if(c->source&&!c->failed){
  original=q->a1;copy=&c->get_copy;
  if(!copy_get(original,copy,c->info[1])||original_get(c->source,&copy->get)){c->failed=1;c->errors++;}
  else{
   c->gets++;
   if(original->type==2&&c->ready&&c->module==256&&valid_color(copy->nested,copy->gains,copy->cct,copy->ccm)){
    c->get_valid++;rows=original->outputs.rows;
    for(i=0;i<original->outputs.count;i++)if(rows[i].type==1&&rows[i].size==16&&rows[i].data&&output_slots(rows[i].data,&g,&t,&matrix)){
     if(state.route){copy_color(g,t,matrix,copy->gains,&copy->cct,copy->ccm);c->get_routed++;}break;
    }
   }
  }
 }
 g_mutex_unlock(&c->mutex);done:finish(q);
}
static void destroy(unsigned camera,Camera *c){
 struct {unsigned type,pad;void *data;unsigned size,pad2;} row={1,0,c->info,16,0};List list={&row,1,0};
 if(c->source)original_destroy(c->source,&list);if(c->power_ready){power_destroy(c->power);c->power_ready=0;}c->source=c->target=0;c->ready=0;
 g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);g_mutex_unlock(&state.mutex);
}
void destroy_enter(GumInvocationContext *ic){
 Invocation *q;Camera *c;enter(ic);q=inv(ic);if(!q||!q->active)return;
 c=find(q->a0);if(c){unsigned camera=(unsigned)(c-state.cameras);g_mutex_lock(&c->mutex);destroy(camera,c);g_mutex_unlock(&c->mutex);}finish(q);
}
void set_route(unsigned value){state.route=value==1;}
void init(void){unsigned i;g_mutex_init(&state.mutex);for(i=0;i<16;i++)g_mutex_init(&state.cameras[i].mutex);}
unsigned state_size(void){return sizeof(State);}
unsigned invocation_size(void){return sizeof(Invocation);}
unsigned counter(unsigned camera,unsigned field){
 Camera *c;unsigned result=0;if(camera>=16)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);
 switch(field){case 0:result=c->creates;break;case 1:result=c->sets;break;case 2:result=c->frames;break;case 3:result=c->routed;break;case 4:result=c->errors;break;case 5:result=c->cct;break;case 6:result=c->source!=0;break;case 7:result=c->failed;break;case 8:result=c->gets;break;case 9:result=c->get_valid;break;case 10:result=c->get_routed;break;case 11:result=c->scene_reads;break;case 12:result=c->scene_misses;break;case 13:result=c->bypass;break;case 14:result=c->scene;break;}
 g_mutex_unlock(&c->mutex);return result;
}
unsigned stop(void){
 unsigned i,active;g_mutex_lock(&state.mutex);state.stopped=1;active=state.active;g_mutex_unlock(&state.mutex);if(active)return active;
 for(i=0;i<16;i++){g_mutex_lock(&state.cameras[i].mutex);destroy(i,&state.cameras[i]);g_mutex_unlock(&state.cameras[i].mutex);}return 0;
}
#else
#include <assert.h>
int main(void){
 uint32_t camera[4]={1,2,3,7};uint64_t request=849,id;unsigned physical;
 {Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],before[MODE_CAMERA_COUNT][MODE_RING_SIZE];unsigned module=0,i;int ready;
  memset(modes,0,sizeof(modes));
  /* A previous M9 session published module 256 for request 77. */
  mode_ring_publish(modes,2,77,256);assert(mode_ring_lookup(modes,2,77,&module)&&module==256);
  mode_ring_publish(modes,1,77,163);
  /* New wrapper create/destroy boundaries invalidate only this camera. */
  mode_ring_clear(modes,2);module=999;assert(!mode_ring_lookup(modes,2,77,&module)&&module==0);
  assert(mode_ring_lookup(modes,1,77,&module)&&module==163);
  ready=mode_ring_lookup(modes,2,77,&module)&&module==256;assert(!ready);
  /* The real current-session OEM publisher restores M9 eligibility. */
  mode_ring_publish(modes,2,77,256);ready=mode_ring_lookup(modes,2,77,&module)&&module==256;assert(ready);
  /* A colliding ring slot cannot match a different full request ID. */
  mode_ring_publish(modes,2,205,163);module=999;assert(!mode_ring_lookup(modes,2,77,&module)&&module==163);
  assert(mode_ring_lookup(modes,2,205,&module)&&module==163);
  mode_ring_clear(modes,2);assert(!mode_ring_lookup(modes,2,205,&module));
  assert(mode_ring_lookup(modes,1,77,&module)&&module==163);
  memset(modes,0,sizeof(modes));
  for(i=0;i<MODE_CAMERA_COUNT;i++){mode_ring_publish(modes,i,9000+i,256+i);assert(mode_ring_lookup(modes,i,9000+i,&module)&&module==256+i);}
  for(i=0;i<MODE_CAMERA_COUNT;i++){mode_ring_clear(modes,i);assert(!mode_ring_lookup(modes,i,9000+i,&module));}
  memset(modes,0x5a,sizeof(modes));memcpy(before,modes,sizeof(modes));
  mode_ring_clear(modes,16);mode_ring_clear(modes,UINT32_MAX);mode_ring_publish(modes,16,77,256);
  assert(!mode_ring_lookup(modes,16,77,&module));assert(!memcmp(modes,before,sizeof(modes)));
 }
 Input rows[2]={{camera,16,6},{&request,8,0}};List in={rows,2,0};
 assert(identity(&in,1,&physical,&id)&&physical==2&&id==849);camera[1]=1;assert(!identity(&in,1,&physical,&id));camera[1]=2;
 float gains[3]={1,1,1};unsigned cct=5000,ccm[53]={0};Output rows2[3]={{gains,12,0,1,0},{&cct,4,0,2,0},{ccm,212,0,10,0}},*a,*b,*c;List out={rows2,3,0};
 assert(sizeof(Input)==16&&sizeof(Output)==24&&sizeof(List)==16&&sizeof(Get)==40);
 assert(output_slots(&out,&a,&b,&c)&&a==rows2&&b==rows2+1&&c==rows2+2);rows2[2].size=216;assert(!output_slots(&out,&a,&b,&c));
 assert(!valid_color(rows2,gains,cct,ccm));copy_color(rows2,rows2+1,rows2+2,gains,&cct,ccm);assert(valid_color(rows2,gains,cct,ccm));gains[0]=0;assert(!valid_color(rows2,gains,cct,ccm));gains[0]=1;
 {GetCopy copy;Output outputs[13];Input input={camera,16,2};Get query={2,0,{&input,1,0},{outputs,13,0}};List nested={rows2,3,0};unsigned i;
  for(i=0;i<13;i++)outputs[i]=(Output){0,0,0,0xffffffffu,0};outputs[1]=(Output){&nested,16,0,1,0};
  assert(copy_get(&query,&copy,2));assert(copy.get.outputs.rows!=outputs&&copy.rows[1].data!=&nested);copy.gains[0]=42;assert(outputs[1].data==&nested);
  assert(!copy_get(&query,&copy,3));query.type=255;assert(!copy_get(&query,&copy,2));query.type=2;outputs[1].size=8;assert(!copy_get(&query,&copy,2));
 }
 {static OemCopy copy;static unsigned char seg[307248];unsigned spectral[31];Output row[21];List old={row,21,0};unsigned i;
  static const unsigned sizes[21]={160,16,4,48004,204,4,4,307248,124,124,28,12,4,8,128,8,16,16,4,1168,28};
  for(i=0;i<307248;i++)seg[i]=(unsigned char)(i%251);
  for(i=0;i<31;i++)spectral[i]=i+100;
  for(i=0;i<21;i++)row[i]=(Output){0,sizes[i],0,i,0};row[7].data=seg;row[8].data=row[9].data=spectral;
  assert(copy_oem(&old,&copy,256));assert(copy.list.count==22&&copy.legend==1);
  for(i=0;i<21;i++)assert(copy.rows[i].type==(i<13?i:i<19?i+1:i+2));
  assert(copy.rows[7].size==307256&&copy.rows[8].size==140&&copy.rows[9].size==140);
  assert(!memcmp(copy.seg,seg,307248));for(i=307248;i<307256;i++)assert(((unsigned char*)copy.seg)[i]==0);
  assert(!memcmp(copy.spectral[0],spectral,120)&&copy.spectral[0][34]==spectral[30]);
  for(i=30;i<34;i++)assert(copy.spectral[0][i]==0&&copy.spectral[1][i]==0);
  copy.spectral[0][0]=0;assert(spectral[0]==100);assert(copy_oem(&old,&copy,163)&&copy.legend==0);
  row[20].type=23;assert(!copy_oem(&old,&copy,256));row[20].type=19;assert(!copy_oem(&old,&copy,256));row[20].type=20;
  row[8].size=140;assert(!copy_oem(&old,&copy,256));row[8].size=124;old.count=33;assert(!copy_oem(&old,&copy,256));
 }
 return 0;
}
#endif
