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
  result=original(a,input,info,output);if(r)memcpy(r+28,output,28);return result;
 }
 `,{state:keyState,original:keyOriginal});new NativeFunction(keyModule.init,'void',[])();
 keyProtection=Process.findRangeByAddress(keySlot).protection;if(!Memory.protect(keySlot,8,'rw-'))throw Error('AEC key slot protect');keySlot.writePointer(keyModule.capture);Memory.protect(keySlot,8,keyProtection);return true;
},stop(){
 Memory.protect(keySlot,8,'rw-');keySlot.writePointer(keyOriginal);Memory.protect(keySlot,8,keyProtection);
 const count=keyState.add(16).readU32(),rows=[];
 for(let i=0;i<Math.min(count,keyLimit);i++){const p=keyState.add(32+128*i);rows.push({input:Array.from({length:7},(_,j)=>p.add(j*4).readS32()),matched:Array.from({length:7},(_,j)=>p.add(28+j*4).readS32()),module:p.add(56).readUtf8String()});}
 return {count,rows,readOnly:true};
}};
