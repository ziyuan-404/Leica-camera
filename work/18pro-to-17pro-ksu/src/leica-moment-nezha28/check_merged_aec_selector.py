#!/usr/bin/env python3
"""Execute the delivered C selector against missing, generic and exact OEM keys."""
from pathlib import Path
import subprocess,tempfile
here=Path(__file__).resolve().parent
p=here.parents[1]/'evidence/leica-moment-nezha28/resume-20261010/evening-color/field-tele-aec.js'
s=p.read_text();s=s[s.index('const keysApi='):]
c=s.split('keyModule=new CModule(`',1)[1].split('`,{state:keyState',1)[0]
c=c.replace('#include <glib.h>', 'typedef int GMutex;\nvoid g_mutex_init(GMutex*p){}\nvoid g_mutex_lock(GMutex*p){}\nvoid g_mutex_unlock(GMutex*p){}')
c+='''
#include <assert.h>
unsigned char state[32+128*1024];
static int exact,source_present=1,calls,last;
uintptr_t original(void*a,void*input,void*info,void*output){
 int32_t*k=input,*out=output;unsigned char*s=(unsigned char*)info+24;const char*name=(char*)s+1;
 calls++;last=k[0];memset(output,255,28);
 if(exact || (source_present && k[0]==4 && k[2]==7) || (!strcmp(name,"AEC_Stylization")&&k[0]==37&&k[2]==7)){memcpy(out,k,28);return 42;}
 return 9;
}
static uintptr_t run(const char*name,int sensor,int feature,int32_t*out){
 unsigned char info[64]={0};int32_t in[7]={sensor,-1,feature,-1,-1,-1,-1},before[7];
 info[24]=strlen(name)*2;strcpy((char*)info+25,name);memcpy(before,in,28);calls=0;
 uintptr_t r=capture(0,in,info,out);assert(!memcmp(in,before,28));return r;
}
int main(void){int32_t out[7];
 assert(run("AEC_Arbitration",1,7,out)==42&&calls==2&&out[0]==4&&out[2]==7);
 exact=1;assert(run("AEC_Arbitration",1,7,out)==42&&calls==1&&out[0]==1);exact=0;
 source_present=0;assert(run("AEC_Arbitration",1,7,out)==9&&calls==2&&out[0]==-1);source_present=1;
 assert(run("AEC_Arbitration",1,8,out)==9&&calls==1);
 assert(run("AEC_Arbitration",2,7,out)==9&&calls==1);
 assert(run("AEC_Other",1,7,out)==9&&calls==1);
 assert(run("AEC_Stylization",1,7,out)==42&&calls==1&&last==37);
 return 0;}
'''
with tempfile.TemporaryDirectory() as d:
 src=Path(d)/'check.c';src.write_text(c);exe=Path(d)/'check'
 subprocess.run(['clang','-std=c11',str(src),'-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True)
print('PASS: tele fallback, exact-key preservation, missing source, M3/other scope, immutable input and main M9 stylization')
