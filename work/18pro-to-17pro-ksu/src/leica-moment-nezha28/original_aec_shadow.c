#include <stdint.h>
#include <string.h>
#include <stddef.h>
#include <float.h>
typedef struct {void *data;unsigned size,type;} Input;
typedef struct {void *data;unsigned size,written,type,pad;} Output;
typedef struct {void *rows;unsigned count,pad;} List;
typedef struct {unsigned query,pad;List inputs,outputs;} Get;
typedef struct {void *data;unsigned capacity,stride,count,written;} ExposureList;
static unsigned plain_output_size(unsigned type){switch(type){case 0:return 1168;case 2:return 20;case 3:return 8;case 5:return 92;case 9:return 216;case 13:return 388;default:return 0;}}
static int plain_guards(const unsigned char *p,unsigned size){unsigned i;if(!size||size>1168)return 0;for(i=0;i<32;i++)if(p[i]!=0xa5||p[size+32+i]!=0xa5)return 0;return 1;}
static int exposure_contract(const ExposureList *p){return p&&p->data&&p->capacity==3&&p->stride==40;}
static int exposure_guards(const unsigned char *p){unsigned i;for(i=0;i<32;i++)if(p[i]!=0xa5||p[152+i]!=0xa5)return 0;return 1;}
static int camera_from(List *list,unsigned type,unsigned *camera){
 unsigned i;Input*r;if(!list||!list->rows||list->count>128)return 0;r=list->rows;
 for(i=0;i<list->count;i++)if(r[i].type==type&&r[i].size==16&&r[i].data){*camera=((unsigned*)r[i].data)[1];return *camera==0||*camera==2||*camera==3;}
 return 0;
}
/* Bounded ABI trial only: unverified nested payloads/source-only inputs stay absent.
   AISeg keeps its original raw labels: both producers use the 0x5de4-byte
   header/4800 labels/4800 confidences contract. The original consumer chooses
   the label conversion from the real SettingsManager flag (observed as zero).
   Default build observes only. Explicit bounded trials below may route verified
   outputs; this does not establish all Get queries or snapshot strategy. */
static int copy_set(List *list,Input *rows,void **oem,List *copy){
 unsigned i,j;Input*r;
 if(!list||!list->rows||list->count>128)return 0;
 r=list->rows;memcpy(rows,r,list->count*sizeof(Input));memset(oem,0,31*sizeof(void*));
 for(i=0;i<list->count;i++)if(r[i].type==71){
  void **old=r[i].data;if(r[i].size!=224||!old)return 0;
  for(j=0;j<28;j++)if(j!=23)oem[j<7?j:j+1]=old[j];
  rows[i].data=oem;rows[i].size=248;
 }
 *copy=(List){rows,list->count,0};return 1;
}
/* Fixed-optics target: pass the real zero sentinel through the source's
   early-return branch. Reject nonzero optical-zoom payloads until the extra
   MasterLive fields have a verified producer; never invent future zoom. */
static int copy_fixed_zoom(const void *target,unsigned char *source){
 float zoom;if(!target)return 1;memcpy(&zoom,(const char*)target+0x18,4);
 if(zoom!=0.0f)return 0;memset(source,0,0x50);memcpy(source,target,0x38);return 1;
}
static unsigned original_lofic_input(unsigned prior,const void *data){if(data)memcpy(&prior,data,4);return prior;}
static int valid_pre_exp(const unsigned char *p){int32_t count;memcpy(&count,p,4);return count>=0&&count<=16;}
static int guards(unsigned char *buffer){unsigned i;for(i=0;i<32;i++)if(buffer[i]!=0xa5||buffer[1544+i]!=0xa5)return 0;return 1;}
static int set_request(List*list,uint64_t*request){
 unsigned i;Input*r;if(!list||!list->rows||list->count>128)return 0;r=list->rows;
 for(i=0;i<list->count;i++)if(r[i].type==41&&r[i].size==8&&r[i].data){*request=*(uint64_t*)r[i].data;return *request!=0;}return 0;
}
/* These layouts are pinned by check_aec_output_contract.py. Keep target-owned
   fields the source serializer does not write; source-only tail starts at zero. */
static void seed_control(unsigned char *source,const unsigned char *target){
 memcpy(source,target,0x5c4);memset(source+0x5c4,0,1512-0x5c4);memcpy(source+0x5d0,target+0x5c4,20);
}
static void copy_control(unsigned char *target,const unsigned char *source){
 memcpy(target,source,0x5c4);memcpy(target+0x5c4,source+0x5d0,20);
}
static int valid_exposure_values(const unsigned char *p){
 unsigned i,type;uint64_t ns;float gain;for(i=0;i<3;i++){memcpy(&type,p+i*40,4);memcpy(&ns,p+i*40+8,8);memcpy(&gain,p+i*40+16,4);if(type!=i||!ns||!(gain>0&&gain<=FLT_MAX))return 0;}return 1;
}
#define AEC_PREVIEW_ROUTE 0
#ifndef CHECK
#include <gum/guminterceptor.h>
#include <glib.h>
typedef struct {uint64_t request;unsigned valid,antibanding,module,mode_valid;} Producer;
typedef struct {GMutex mutex;void *source,*target;unsigned creates,sets,frames,errors,failed,last_status,written,initialized,history_skips,paired,antibanding,producer_matches,producer_misses,pre_reads,pre_misses,pre_valid;unsigned exposure_frames,exposure_written;ExposureList exposure_list;unsigned char exposure_buffer[184],target_exposure[120];Output process_outputs[8];unsigned char plain_buffers[6][1232];unsigned plain_frames,plain_mask,lofic_matches,lofic_misses,lofic;unsigned module,mode_ready,routed;unsigned char pre_exp[168],zoom[0x50];Input rows[128];void *oem[31];List copied;unsigned char buffer[1576],target_control[1496];Output output;List outputs;} Camera;
typedef struct {GMutex mutex;unsigned active,stopped;Producer producers[8][64],ei[8][64];unsigned lofic[8];Camera cameras[8];} State;
typedef struct {void*a0,*a1,*a2;unsigned active;} Call;
extern State state;
extern void *source_table[8];
extern int original_create(List*,void**);
extern int original_set(void*,List*);
extern int original_get(void*,Get*);
extern void *original_history(void*,unsigned char);
extern int original_process(void*,List*,List*);
extern void original_destroy(void*,List*);
extern void *pool_instance(void);
extern void pool_query(void*,void*,void*,int,void*);
extern void *pool_query_address;
extern void shared_release(void*);
extern int pool_lock(void*);
extern int pool_unlock(void*);
extern void *pre_exp_key;
extern unsigned lofic_tag;
extern unsigned module_tag;
extern int request_data(void*,unsigned*,void**,uint64_t*,uint64_t);
static int read_pre_exp(unsigned char *value){
 void *shared[2]={0,0},*pool,*node,*data;int ok=0;
 pool_query(shared,pool_instance(),&pre_exp_key,-1,pool_query_address);pool=shared[0];
 if(pool&&((unsigned(*)(void*))(*(void***)pool)[0])(pool)==0x10000a8u){
  if(!pool_lock((char*)pool+8)){
   if(*(void**)((char*)pool+0x48)&&(node=*(void**)((char*)pool+0x38))&&(data=*(void**)((char*)node+0x18))){if(valid_pre_exp(data)){memcpy(value,data,168);ok=1;}}
   pool_unlock((char*)pool+8);
  }
 }
 if(shared[1])shared_release(shared[1]);return ok;
}
static Call *call(GumInvocationContext *ic){return gum_invocation_context_get_listener_invocation_data(ic,sizeof(Call));}
static Camera *find(void*target){unsigned i;for(i=0;i<8;i++)if(target&&state.cameras[i].target==target)return &state.cameras[i];return 0;}
void enter(GumInvocationContext *ic){Call*c=call(ic);if(!c)return;memset(c,0,sizeof(*c));g_mutex_lock(&state.mutex);if(!state.stopped){state.active++;c->active=1;}g_mutex_unlock(&state.mutex);if(c->active){c->a0=gum_invocation_context_get_nth_argument(ic,0);c->a1=gum_invocation_context_get_nth_argument(ic,1);c->a2=gum_invocation_context_get_nth_argument(ic,2);}}
static void finish(Call*c){if(c&&c->active){g_mutex_lock(&state.mutex);state.active--;g_mutex_unlock(&state.mutex);c->active=0;}}
void hal_leave(GumInvocationContext *ic){
 Call*q=call(ic);unsigned camera,tag,module=0,known=0;uint64_t request,offset=0;void*data=0;Producer*p;unsigned char*self;
 if(!q||!q->active)return;if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;
 self=q->a0;camera=*(unsigned*)(self+0x910);request=*(uint64_t*)(self+0x8e8);
 if((camera==0||camera==2||camera==3)&&request){
  tag=module_tag|0x08000000u;if(!request_data(*(void**)(self+8),&tag,&data,&offset,1)&&data){memcpy(&module,data,4);known=1;}
  g_mutex_lock(&state.mutex);p=&state.producers[camera][request%64];*p=(Producer){request,1,*(unsigned char*)(self+0x8484),module,known};g_mutex_unlock(&state.mutex);
 }done:finish(q);
}
/* Same original semantics: calloc state starts at zero; only a present input
   replaces it. No scene/exposure value is synthesized when the tag is absent. */
void ei_leave(GumInvocationContext *ic){
 Call*q=call(ic);unsigned camera,tag;uint64_t request,offset=0;void*data=0;unsigned char*self;int status;
 if(!q||!q->active)return;if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;
 self=q->a0;camera=*(unsigned*)(self+0x910);request=*(uint64_t*)(self+0x8e8);
 if(camera!=0&&camera!=2&&camera!=3)goto done;
 if(lofic_tag==0xffffffffu){g_mutex_lock(&state.mutex);state.ei[camera][request%64]=(Producer){request,1,state.lofic[camera]};g_mutex_unlock(&state.mutex);goto done;}
 tag=lofic_tag|0x08000000u;status=request_data(*(void**)(self+8),&tag,&data,&offset,1);
 if(!status){g_mutex_lock(&state.mutex);state.lofic[camera]=original_lofic_input(state.lofic[camera],data);
 state.ei[camera][request%64]=(Producer){request,1,state.lofic[camera]};g_mutex_unlock(&state.mutex);}
 done:finish(q);
}
void create_leave(GumInvocationContext *ic){
 Call*q=call(ic);Camera*c;List*list;Input*rows;unsigned camera,i;const char*sensor=0;
 static const char*names[4]={"pandora_sunny_stx9500u_wide_ii",0,"pandora_sunny_ov50m_ultra_i","pandora_ofilm_s5kjn5_tele_ii"};
 if(!q||!q->active)return;if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;
 list=q->a0;if(list->count!=6||!camera_from(list,3,&camera))goto done;rows=list->rows;
 for(i=0;i<6;i++)if(rows[i].type==5&&rows[i].size==128)sensor=rows[i].data;
 if(!sensor||strncmp(sensor,names[camera],128))goto done;
 c=&state.cameras[camera];g_mutex_lock(&c->mutex);
 if(c->source&&c->target!=*(void**)q->a1){c->failed=1;c->errors++;goto unlock;}
 g_mutex_lock(&state.mutex);memset(state.producers[camera],0,sizeof(state.producers[camera]));memset(state.ei[camera],0,sizeof(state.ei[camera]));state.lofic[camera]=0;g_mutex_unlock(&state.mutex);
 /* The bounded observation budget belongs to this object, not a previous mode. */
 c->sets=c->frames=c->initialized=c->exposure_frames=c->plain_frames=0;
 c->paired=0;c->pre_valid=0;c->target=*(void**)q->a1;c->last_status=original_create(list,&c->source);
 if(c->last_status||!c->source||c->source!=source_table[camera]){c->failed=1;c->errors++;}else c->creates++;
 unlock:g_mutex_unlock(&c->mutex);done:finish(q);
}
void set_leave(GumInvocationContext *ic){
 Call*q=call(ic);Camera*c;List*list;uint64_t request;unsigned camera;Producer p;if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;
 g_mutex_lock(&c->mutex);if(!c->source||c->failed||c->sets>=1000)goto unlock;
 list=q->a1;if(!copy_set(list,c->rows,c->oem,&c->copied)){c->errors++;c->failed=1;goto unlock;}
 {unsigned i;Input*r=list->rows;for(i=0;i<list->count;i++)if(r[i].type==71){
  void**old=r[i].data;if(!copy_fixed_zoom(old[23],c->zoom)){c->failed=1;c->errors++;goto unlock;}
  if(old[23])c->oem[24]=c->zoom;
 }}
 if(camera_from(list,20,&camera)&&set_request(list,&request)&&c==&state.cameras[camera]){
  g_mutex_lock(&state.mutex);p=state.producers[camera][request%64];g_mutex_unlock(&state.mutex);
  if(p.valid&&p.request==request){c->module=p.module;c->mode_ready=p.mode_valid;c->antibanding=p.antibanding;c->oem[29]=&c->antibanding;c->producer_matches++;}else {c->mode_ready=0;c->producer_misses++;}
  g_mutex_lock(&state.mutex);p=state.ei[camera][request%64];g_mutex_unlock(&state.mutex);
  if(p.valid&&p.request==request){c->lofic=p.antibanding;c->oem[30]=&c->lofic;c->lofic_matches++;}else c->lofic_misses++;
 }
 if(read_pre_exp(c->pre_exp)){c->pre_valid=1;c->pre_reads++;}else c->pre_misses++;
 if(c->pre_valid)c->oem[7]=c->pre_exp;
 c->last_status=original_set(c->source,&c->copied);c->sets++;if(c->last_status){c->errors++;c->failed=1;}
 unlock:g_mutex_unlock(&c->mutex);done:finish(q);
}
void get_leave(GumInvocationContext *ic){
 Call*q=call(ic);Camera*c;Get*g,copy;if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;
 g=q->a1;if(!g||g->query!=1)goto done;
 g_mutex_lock(&c->mutex);if(!c->source||c->failed)goto unlock;
 c->paired=0;memset(c->buffer,0xa5,sizeof(c->buffer));memset(c->buffer+32,0,1512);
 c->output=(Output){c->buffer+32,1512,0,0,0};copy=*g;copy.outputs=(List){&c->output,1,0};
 c->last_status=original_get(c->source,&copy);
 if(c->last_status||!guards(c->buffer)||c->output.written!=1512){c->failed=1;c->errors++;}
 else c->initialized++;
 unlock:g_mutex_unlock(&c->mutex);done:finish(q);
}
void process_leave(GumInvocationContext *ic){
 Call*q=call(ic);Camera*c;unsigned camera;if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;
 g_mutex_lock(&c->mutex);if(!c->source||c->failed||c->sets<2||!c->initialized||c->frames>=120)goto unlock;
 if(!camera_from(q->a1,8,&camera)||c!=&state.cameras[camera]){c->errors++;c->failed=1;goto unlock;}
 {void*engine=*(void**)((char*)c->source+40);void*flow=engine?*(void**)((char*)engine+0xa8):0;void*center=flow?*(void**)((char*)flow+0x10):0;
 if(!center||!original_history(center,0)){c->history_skips++;goto unlock;}}
 memset(c->buffer,0xa5,sizeof(c->buffer));memset(c->buffer+32,0,1512);
 {List*l=q->a2;unsigned i;if(l&&l->rows&&l->count<=128){Output*r=l->rows;for(i=0;i<l->count;i++)if(r[i].type==1&&r[i].size==1496&&r[i].written==1496&&r[i].data)seed_control(c->buffer+32,r[i].data);}}
 c->process_outputs[0]=(Output){c->buffer+32,1512,0,1,0};c->outputs=(List){c->process_outputs,1,0};
 {List*list=q->a2;unsigned i;if(list&&list->rows&&list->count<=128){Output*r=list->rows;
  for(i=0;i<list->count;i++)if(r[i].type==4){ExposureList*e=r[i].data;
   if(r[i].size!=24||r[i].written!=24||!exposure_contract(e)||e->count!=3||e->written!=32){c->failed=1;c->errors++;goto unlock;}
   memcpy(c->target_exposure,e->data,120);memset(c->exposure_buffer,0xa5,184);memset(c->exposure_buffer+32,0,120);
   c->exposure_list=(ExposureList){c->exposure_buffer+32,3,40,0,0};
   c->process_outputs[1]=(Output){&c->exposure_list,24,0,4,0};c->outputs.count=2;break;
  }
 }}
 {List*list=q->a2;unsigned i,n=0,mask=0;if(list&&list->rows&&list->count<=128){Output*r=list->rows;
  for(i=0;i<list->count;i++){unsigned size=plain_output_size(r[i].type);if(!size)continue;
   if(n>=6||(mask&(1u<<r[i].type))||r[i].size!=size||!r[i].data){c->failed=1;c->errors++;goto unlock;}
   mask|=1u<<r[i].type;memset(c->plain_buffers[n],0xa5,1232);memcpy(c->plain_buffers[n]+32,r[i].data,size);
   c->process_outputs[c->outputs.count++]=(Output){c->plain_buffers[n++]+32,size,0,r[i].type,0};
  }
 }}
 c->last_status=original_process(c->source,q->a1,&c->outputs);c->frames++;c->written=c->process_outputs[0].written;
 if(c->outputs.count>=2&&c->process_outputs[1].type==4){c->exposure_written=c->process_outputs[1].written;if(!exposure_guards(c->exposure_buffer)||c->exposure_written!=24||c->exposure_list.count!=3||c->exposure_list.written!=32){c->failed=1;c->errors++;}else c->exposure_frames++;}
 {unsigned i,n=0,mask=0;for(i=1;i<c->outputs.count;i++){Output*r=&c->process_outputs[i];if(!plain_output_size(r->type))continue;
  if(!plain_guards(c->plain_buffers[n++],r->size)||r->written!=r->size){c->failed=1;c->errors++;}else mask|=1u<<r->type;
 }c->plain_mask=mask;if(mask&&!c->failed)c->plain_frames++;}
 if(c->last_status||!guards(c->buffer)||c->written!=1512){c->failed=1;c->errors++;}
 else {List*list=q->a2;unsigned i;c->paired=0;if(list&&list->rows&&list->count<=128){Output*r=list->rows;for(i=0;i<list->count;i++)if(r[i].type==1&&r[i].size==1496&&r[i].written==1496&&r[i].data){memcpy(c->target_control,r[i].data,1496);c->paired=c->frames;break;}}}
 /* Bounded preview experiment only. Full output/config routing is not claimed. */
 if(AEC_PREVIEW_ROUTE&&camera==0&&c->mode_ready&&c->module==256&&!c->failed&&c->paired==c->frames&&c->exposure_frames==c->frames&&valid_exposure_values(c->exposure_buffer+32)){
  List*l=q->a2;Output*r=l->rows,*frame=0;ExposureList*exposure=0;unsigned i;
  for(i=0;i<l->count;i++){if(r[i].type==1&&r[i].size==1496&&r[i].written==1496)frame=&r[i];if(r[i].type==4&&r[i].size==24&&r[i].written==24&&exposure_contract(r[i].data))exposure=r[i].data;}
  if(frame&&frame->data&&exposure){
   unsigned j,ready=1;
   /* Mode 2 also keeps the original state/statistics outputs coherent with
      exposure. Validate every destination before writing any of this frame. */
   if(AEC_PREVIEW_ROUTE==2)for(j=0;j<c->outputs.count;j++)if(plain_output_size(c->process_outputs[j].type)){
    Output*o=&c->process_outputs[j];unsigned matches=0;for(i=0;i<l->count;i++)if(r[i].type==o->type&&r[i].data&&r[i].size==o->size&&r[i].written==o->size)matches++;
    if(matches!=1)ready=0;
   }
   if(ready){
    copy_control(frame->data,c->buffer+32);memcpy(exposure->data,c->exposure_buffer+32,120);exposure->count=3;exposure->written=32;
    if(AEC_PREVIEW_ROUTE==2)for(j=0;j<c->outputs.count;j++)if(plain_output_size(c->process_outputs[j].type))for(i=0;i<l->count;i++)if(r[i].type==c->process_outputs[j].type)memcpy(r[i].data,c->process_outputs[j].data,r[i].size);
    c->routed++;
   }
  }
 }
 unlock:g_mutex_unlock(&c->mutex);done:finish(q);
}
void destroy_enter(GumInvocationContext *ic){
 Call*q;List*list;unsigned i,camera=8;Camera*c;enter(ic);q=call(ic);if(!q)return;
 /* Stop blocks new calculations but must still admit the real shutdown callback. */
 if(!q->active){g_mutex_lock(&state.mutex);state.active++;q->active=1;g_mutex_unlock(&state.mutex);q->a1=gum_invocation_context_get_nth_argument(ic,1);}list=q->a1;
 if(!list||!list->rows||list->count>8)goto done;
 for(i=0;i<list->count;i++){unsigned char*r=(unsigned char*)list->rows+24*i;void*p=*(void**)(r+8);if(*(unsigned*)r==1&&*(unsigned*)(r+16)==16&&p)camera=((unsigned*)p)[1];}
 if(camera>=8)goto done;c=&state.cameras[camera];g_mutex_lock(&c->mutex);
 if(c->source){original_destroy(c->source,list);c->source=source_table[camera];if(!c->source)c->target=0;}
 g_mutex_unlock(&c->mutex);done:finish(q);
}
void init(void){unsigned i;g_mutex_init(&state.mutex);for(i=0;i<8;i++)g_mutex_init(&state.cameras[i].mutex);}
unsigned state_size(void){return sizeof(State);}
unsigned counter(unsigned camera,unsigned field){unsigned value=0;Camera*c;if(camera>=8)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);switch(field){case 0:value=c->creates;break;case 1:value=c->sets;break;case 2:value=c->frames;break;case 3:value=c->errors;break;case 4:value=c->failed;break;case 5:value=c->last_status;break;case 6:value=c->written;break;case 7:value=c->source!=0;break;case 8:value=c->initialized;break;case 9:value=c->history_skips;break;case 10:value=c->producer_matches;break;case 11:value=c->producer_misses;break;case 12:value=c->antibanding;break;case 13:value=c->pre_reads;break;case 14:value=c->pre_misses;break;case 15:value=c->pre_valid?*(unsigned*)c->pre_exp:0;break;case 16:value=c->exposure_frames;break;case 17:value=c->exposure_written;break;case 18:value=c->plain_frames;break;case 19:value=c->plain_mask;break;case 20:value=c->lofic_matches;break;case 21:value=c->lofic_misses;break;case 22:value=c->lofic;break;case 23:value=c->module;break;case 24:value=c->mode_ready;break;case 25:value=c->routed;break;}g_mutex_unlock(&c->mutex);return value;}
unsigned snapshot(unsigned camera,void*buffer,unsigned size){unsigned frame=0;Camera*c;if(camera>=8||!buffer||size!=3008)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);if(!c->failed&&c->paired==c->frames&&c->paired){memcpy(buffer,c->buffer+32,1512);memcpy((unsigned char*)buffer+1512,c->target_control,1496);frame=c->paired;}g_mutex_unlock(&c->mutex);return frame;}
unsigned exposures(unsigned camera,void*buffer,unsigned size){unsigned frame=0;Camera*c;if(camera>=8||!buffer||size!=240)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);if(!c->failed&&c->exposure_frames){memcpy(buffer,c->exposure_buffer+32,120);memcpy((unsigned char*)buffer+120,c->target_exposure,120);frame=c->exposure_frames;}g_mutex_unlock(&c->mutex);return frame;}
unsigned stop(void){unsigned i,result=0;g_mutex_lock(&state.mutex);state.stopped=1;result=state.active;g_mutex_unlock(&state.mutex);for(i=0;i<8;i++)if(source_table[i])result++;return result;}
#else
#include <assert.h>
int main(void){
 unsigned camera,info[4]={0,3,3,7};Input row={info,16,8},rows[128];List list={&row,1,0},copy;
 unsigned char buffer[1576];void *old[28],*oem[31];unsigned i;uint64_t request=37,actual=0;
 {unsigned char target[1496],source[1512],roundtrip[1496];for(i=0;i<1496;i++)target[i]=(unsigned char)(i*37+11);seed_control(source,target);copy_control(roundtrip,source);assert(!memcmp(target,roundtrip,1496));for(i=0x5c4;i<0x5d0;i++)assert(!source[i]);source[0x5d0]=42;copy_control(roundtrip,source);assert(roundtrip[0x5c4]==42);}
 {unsigned char p[120]={0};uint64_t ns=10000000;float gain=2;for(i=0;i<3;i++){memcpy(p+i*40,&i,4);memcpy(p+i*40+8,&ns,8);memcpy(p+i*40+16,&gain,4);}assert(valid_exposure_values(p));memset(p+8,0,8);assert(!valid_exposure_values(p));}
 {unsigned value=3;assert(original_lofic_input(0,0)==0);assert(original_lofic_input(1,0)==1);assert(original_lofic_input(0,&value)==3);}
 assert(plain_output_size(0)==1168&&plain_output_size(13)==388&&!plain_output_size(4)&&!plain_output_size(1));memset(buffer,0xa5,sizeof(buffer));assert(plain_guards(buffer,1168));buffer[1200]=0;assert(!plain_guards(buffer,1168));assert(!plain_guards(buffer,1169));
 {unsigned char raw[0x38]={0},copy[0x50];float z=1.0f;assert(copy_fixed_zoom(raw,copy));assert(!memcmp(raw,copy,sizeof(raw)));for(i=0x38;i<0x50;i++)assert(copy[i]==0);memcpy(raw+0x18,&z,4);assert(!copy_fixed_zoom(raw,copy));assert(copy_fixed_zoom(0,copy));}
 assert(sizeof(ExposureList)==24);{ExposureList e={buffer,3,40,0,0};assert(exposure_contract(&e));e.stride=32;assert(!exposure_contract(&e));e.stride=40;e.capacity=2;assert(!exposure_contract(&e));assert(!exposure_contract(0));memset(buffer,0xa5,sizeof(buffer));assert(exposure_guards(buffer));buffer[152]=0;assert(!exposure_guards(buffer));}
 assert(sizeof(Input)==16&&sizeof(Output)==24&&sizeof(List)==16&&sizeof(Get)==40);
 assert(camera_from(&list,8,&camera)&&camera==3);assert(!camera_from(&list,3,&camera));
 assert(copy_set(&list,rows,oem,&copy));assert(copy.rows==rows&&rows[0].data==info);
 for(i=0;i<28;i++)old[i]=(void*)(uintptr_t)(i+1);
 row=(Input){old,224,71};assert(copy_set(&list,rows,oem,&copy));
 assert(rows[0].size==248&&rows[0].data==oem&&row.size==224&&row.data==old);
 for(i=0;i<7;i++)assert(oem[i]==old[i]);
 assert(!oem[7]&&oem[8]==old[7]&&!oem[24]&&oem[25]==old[24]&&!oem[29]&&!oem[30]);
 assert(oem[28]==old[27]);row.size=216;assert(!copy_set(&list,rows,oem,&copy));
 row=(Input){&request,8,41};assert(set_request(&list,&actual)&&actual==37);request=0;assert(!set_request(&list,&actual));row.size=24;assert(!set_request(&list,&actual));
 list.count=129;assert(!copy_set(&list,rows,oem,&copy));assert(!copy_set(0,rows,oem,&copy));
 memset(buffer,0,sizeof(buffer));assert(valid_pre_exp(buffer));{int32_t n=16;memcpy(buffer,&n,4);assert(valid_pre_exp(buffer));n=17;memcpy(buffer,&n,4);assert(!valid_pre_exp(buffer));n=-1;memcpy(buffer,&n,4);assert(!valid_pre_exp(buffer));}
 memset(buffer,0xa5,sizeof(buffer));assert(guards(buffer));buffer[1544]=0;assert(!guards(buffer));return 0;
}
#endif
