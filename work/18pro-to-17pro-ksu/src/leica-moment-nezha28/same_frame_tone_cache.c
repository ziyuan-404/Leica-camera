#include <stdint.h>
#include <string.h>
static int different(const void*a,const void*b,unsigned n){const unsigned char*x=a,*y=b;unsigned i;for(i=0;i<n;i++)if(x[i]!=y[i])return 1;return 0;}
#define SLOT_COUNT 256
#define MAX_TONE 5392
typedef struct {uint64_t timestamp;uint32_t focal,mask,conflict;unsigned char data[2][MAX_TONE];} Slot;
typedef struct {unsigned cursor,stored,hits,misses,conflicts;Slot slots[SLOT_COUNT];} State;
static unsigned tone_size(unsigned which){return which==0?4104:which==1?5392:0;}
static Slot* find_slot(State*s,uint64_t ts,uint32_t focal){unsigned i;for(i=0;i<SLOT_COUNT;i++)if(s->slots[i].timestamp==ts&&s->slots[i].focal==focal)return &s->slots[i];return 0;}
static void cache_put(State*s,uint64_t ts,uint32_t focal,unsigned which,const void*data,unsigned count){Slot*p;unsigned bit;if(!ts||!focal||which>1||!data||count!=tone_size(which))return;bit=1u<<which;p=find_slot(s,ts,focal);if(!p){p=&s->slots[s->cursor++%SLOT_COUNT];memset(p,0,sizeof(*p));p->timestamp=ts;p->focal=focal;}if((p->mask&bit)&&different(p->data[which],data,count)){p->conflict|=bit;s->conflicts++;return;}memcpy(p->data[which],data,count);p->mask|=bit;s->stored++;}
static unsigned cache_get(State*s,uint64_t ts,uint32_t focal,unsigned which,void*out,unsigned capacity){Slot*p;unsigned size=tone_size(which);if(!ts||!focal||!size||capacity<size||!out){s->misses++;return 0;}p=find_slot(s,ts,focal);if(!p||!(p->mask&(1u<<which))||(p->conflict&(1u<<which))){s->misses++;return 0;}memcpy(out,p->data[which],size);s->hits++;return size;}
#ifndef CHECK
#include <glib.h>
#include <gum/guminterceptor.h>
typedef struct {uint64_t index;uint32_t tag;uint8_t type,pad[3];uint64_t count;void*data;} Entry;
extern unsigned char state[],lock[];
extern unsigned tags[];
extern int find_entry(void*,uint32_t,Entry*);
unsigned state_size(void){return sizeof(State);}
void init(void){memset(state,0,sizeof(State));g_mutex_init((GMutex*)lock);}
void capture(GumInvocationContext*ic){void*raw=gum_invocation_context_get_nth_argument(ic,1);Entry t,f,e;unsigned i;uint64_t ts;uint32_t focal;if(!raw||find_entry(raw,0xe0010,&t)||t.type!=3||t.count!=1||!t.data||find_entry(raw,0x80002,&f)||f.type!=2||f.count!=1||!f.data)return;memcpy(&ts,t.data,8);memcpy(&focal,f.data,4);for(i=0;i<2;i++)if(!find_entry(raw,tags[i],&e)&&e.type==0&&e.count==tone_size(i)&&e.data){g_mutex_lock((GMutex*)lock);cache_put((State*)state,ts,focal,i,e.data,e.count);g_mutex_unlock((GMutex*)lock);}}
unsigned lookup(uint64_t ts,unsigned focal,unsigned which,void*out,unsigned capacity){unsigned n;g_mutex_lock((GMutex*)lock);n=cache_get((State*)state,ts,focal,which,out,capacity);g_mutex_unlock((GMutex*)lock);return n;}
unsigned counter(unsigned i){unsigned v=0;g_mutex_lock((GMutex*)lock);if(i<5)v=((unsigned*)state)[i];g_mutex_unlock((GMutex*)lock);return v;}
#else
#include <assert.h>
static State s;
int main(void){unsigned char a[MAX_TONE],b[MAX_TONE];unsigned i;memset(a,17,sizeof(a));cache_put(&s,123,0x40d3d70a,0,a,4104);assert(cache_get(&s,123,0x40d3d70a,0,b,sizeof(b))==4104&&!memcmp(a,b,4104));assert(!cache_get(&s,124,0x40d3d70a,0,b,sizeof(b)));assert(!cache_get(&s,123,0x40247ae1,0,b,sizeof(b)));assert(!cache_get(&s,123,0x40d3d70a,1,b,sizeof(b)));assert(!cache_get(&s,123,0x40d3d70a,0,b,4103));a[100]++;cache_put(&s,123,0x40d3d70a,0,a,4104);assert(!cache_get(&s,123,0x40d3d70a,0,b,sizeof(b)));cache_put(&s,123,0x40d3d70a,1,a,5392);assert(cache_get(&s,123,0x40d3d70a,1,b,sizeof(b))==5392&&!memcmp(a,b,5392));for(i=1;i<=SLOT_COUNT;i++)cache_put(&s,1000+i,0x40d3d70a,0,a,4104);assert(!cache_get(&s,123,0x40d3d70a,1,b,sizeof(b)));assert(cache_get(&s,1000+SLOT_COUNT,0x40d3d70a,0,b,sizeof(b))==4104);return 0;}
#endif
