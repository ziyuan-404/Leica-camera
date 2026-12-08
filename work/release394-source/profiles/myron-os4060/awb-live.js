const awbPart=(()=>{'use strict';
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
 return null;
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
function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}

const awbLoadSpec={"rows": [{"file": "libawbcore.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/cct-semantic-source/odm/lib64/camera/components/libawbcore.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libawbcore.so", "sha256": "a7a693e2f42b6c010bffd3fec37b71716d29c059cfe6e96ef35e02bed85c1749", "buildId": "fcb3c5d9b18652086052dd375b6a711dacfde8b5", "bytes": 4237320}, {"file": "com.xiaomi.stats.awb.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/cct-semantic-source/odm/lib64/camera/components/com.xiaomi.stats.awb.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/com.xiaomi.stats.awb.so", "sha256": "b929d774e4ed8733bed615a662b03b45dc40e7e6fad2585ef54f4906324b59ed", "buildId": "2430677333d35c71da550ba4210e9708", "bytes": 101472}, {"file": "libaiawb.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libaiawb.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libaiawb.so", "sha256": "6d1495b781ae8e9dc39b2f36515a390979f088cc6d525f74e9e4a2cb6f5a28c8", "buildId": "25b56ee7c29491cec5d13bbb6df77d6e20f97000", "bytes": 12594864}, {"file": "libmituning_datacenter.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libmituning_datacenter.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_datacenter.so", "sha256": "ac2fe5407da3ee11a39c8560e31c1fe2518b2182619c29121f51f8246cc933db", "buildId": "a79ce2a2139af77388a5d0777fd249e4", "bytes": 433448}, {"file": "libmituning_datacenter_base.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libmituning_datacenter_base.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_datacenter_base.so", "sha256": "43461244ae4e2ae9a1ce1727cc2cfcdf4f71bda9b08d26d8f49c49055a54ead6", "buildId": "3e302bff584f2e0eef756ed4d5fede4058cde37a", "bytes": 526648}, {"file": "libmituning_utils.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/odm/lib64/libmituning_utils.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libmituning_utils.so", "sha256": "8bca33e0064ed6b056d1a44f07b648eb097d8f35e404a9b1db1b73ab19be07d4", "buildId": "487a877269a70b3fa1fb39486e685902ae887b59", "bytes": 182504}, {"file": "libprotobuf-cpp-full-21.12.so", "source": "/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/phone-integration/official-strategy-source/vendor/lib64/libprotobuf-cpp-full-21.12.so", "path": "/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libprotobuf-cpp-full-21.12.so", "sha256": "9f41431b783d0ee0c73df0d25fe66693c77d4ad04270ced4a72140a88bc6f747", "buildId": "fd55f0df59881c2a56bb0424133404a1", "bytes": 2284384}], "slots": [{"offset": 16, "name": "_Z9AWBCreateP16MiAWBCreateParam", "va": 2025636}, {"offset": 24, "name": "_Z11AWBGetParamP13MiAWBGetParam", "va": 2025124}, {"offset": 32, "name": "_Z11AWBSetParamP13MiAWBSetParam", "va": 2024908}, {"offset": 40, "name": "_Z10AWBProcessP17MiAWBProcessInputP18MiAWBProcessOutput", "va": 2025340}, {"offset": 48, "name": "_Z10AWBDestroyP17MiAWBDestroyParam", "va": 2026432}], "table": 4861304};
'use strict';
// Only original Create/Destroy, using a live target Create invocation's parameters.
// No SetParam, Process, AWB output routing, gain writes, or synthetic camera frames.
const awbWrapperOwners=[],awbWrapperHooks=[],awbWrapperSeen=new Set(),awbWrapperResults=[];
let awbWrapperStopped=false,awbWrapperBusy=0,awbWrapperPaths=0;
const awbWrapperModule=(name)=>{
 const row=awbLoadSpec.rows.find(r=>r.file===name);return privateFactoryModule(row.path,row.buildId);
};
const awbWrapperCore=awbWrapperModule('libawbcore.so'),awbWrapperSource=awbWrapperModule('com.xiaomi.stats.awb.so');
const awbWrapperTarget=privateFactoryModule('/odm/lib64/camera/components/com.xiaomi.stats.awb.so','68a911e4e217e454bb2ab1177575932c');
const awbWrapperNative=(m,va,head,result,args)=>new NativeFunction(privateFactoryGuard(m,{va,head}),result,args);
const awbWrapperCreate=awbWrapperNative(awbWrapperSource,0xa6d0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9','int',['pointer','pointer']);
const awbWrapperDestroy=awbWrapperNative(awbWrapperSource,0x9f70,'3f2303d5ffc301d1fd7b02a9fa6703a9','void',['pointer','pointer']);
function awbWrapperInstances(){
 const table=awbWrapperCore.base.add(awbLoadSpec.table),rows=[];
 for(let i=0;i<16;i++){const p=table.add(8*i).readPointer();if(!p.isNull())rows.push({camera:i,pointer:p.toString()});}return rows;
}
function awbWrapperCamera(list){
 const n=list.add(8).readU32();if(n!==8)throw Error('Actual eight Create params required');
 const rows=list.readPointer();let info=null,sensor=null;
 for(let i=0;i<n;i++){
  const row=rows.add(i*16),type=row.add(12).readU32();
  if(type===5){if(row.add(8).readU32()!==16)throw Error('CameraInfo ABI');info=row.readPointer();}
  if(type===7){
   if(row.add(8).readU32()!==128)throw Error('SensorName ABI');
   const p=row.readPointer(),n=new Uint8Array(p.readByteArray(128)).indexOf(0);
   if(n<1)throw Error('Bounded actual sensor name');sensor=p.readUtf8String(n);
  }
 }
 if(!info||info.isNull()||!sensor)throw Error('Actual camera/sensor missing');
 const camera=info.add(4).readU32();
 const expected={"0": ["myron_aac_ovx9500_wide_ii", "myron_sunny_ovx9500_wide_i"], "2": ["myron_aac_ov50m_ultra_i"], "3": ["myron_aac_s5kjn5_tele_ii", "myron_semco_s5kjn5_tele_i"]};
 if(!expected[camera]||!expected[camera].includes(sensor))throw Error('Unverified actual sensor identity');
 return {camera,info,sensor};
}
// Myron OS4050 only. Inline before frameInitialize in that profile's awb-live.js.
// Keep the donor library's existing mismatch fallback for two empty curves.
// There is no per-frame JS callback and no fabricated AWB tuning or output.
const myronAwbCurveSpec = Object.freeze({
  path: '/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libawbcore.so',
  buildId: 'fcb3c5d9b18652086052dd375b6a711dacfde8b5',
  offset: 0x1651bc,
  original: '080109cb49010bcb1f0109ebe1050054',
  patched: '080109eb49010bcb001149fae1050054'
});
let myronAwbCurveSite = null;
function myronAwbCurveBytes(hex) {
  return Uint8Array.from(hex.match(/../g), pair => parseInt(pair, 16));
}
function myronAwbCurveGuardInstall(core) {
  if (core.path !== myronAwbCurveSpec.path || privateFactoryId(core) !== myronAwbCurveSpec.buildId)
    throw Error('Myron AWB curve library identity');
  const site = core.base.add(myronAwbCurveSpec.offset);
  if (myronAwbCurveSite !== null) {
    if (!site.equals(myronAwbCurveSite) || privateFactoryHex(site, 16) !== myronAwbCurveSpec.patched)
      throw Error('Myron AWB curve ownership');
    return;
  }
  if (privateFactoryHex(site, 16) !== myronAwbCurveSpec.original)
    throw Error('Myron AWB curve instruction guard');
  // SUBS records length==0. CCMP compares the two lengths only if nonzero;
  // otherwise NZCV=0 makes the untouched B.NE take the original fallback.
  // Nonempty matching curves keep the original flags and interpolation path.
  Memory.patchCode(site, 16, code => code.writeByteArray(myronAwbCurveBytes(myronAwbCurveSpec.patched)));
  if (privateFactoryHex(site, 16) !== myronAwbCurveSpec.patched) {
    Memory.patchCode(site, 16, code => code.writeByteArray(myronAwbCurveBytes(myronAwbCurveSpec.original)));
    throw Error('Myron AWB curve patch failed');
  }
  myronAwbCurveSite = site;
  send({event: 'myron-awb-empty-curve-guard-ready', offset: myronAwbCurveSpec.offset,
        fallback: 0x165284, originalNonemptyPath: true});
}
function myronAwbCurveGuardRestore() {
  if (myronAwbCurveSite === null) return;
  if (privateFactoryHex(myronAwbCurveSite, 16) !== myronAwbCurveSpec.patched)
    throw Error('Myron AWB curve restore ownership');
  Memory.patchCode(myronAwbCurveSite, 16,
    code => code.writeByteArray(myronAwbCurveBytes(myronAwbCurveSpec.original)));
  if (privateFactoryHex(myronAwbCurveSite, 16) !== myronAwbCurveSpec.original)
    throw Error('Myron AWB curve restore failed');
  myronAwbCurveSite = null;
}

function frameInitialize(){
 send({event:'native-awb-stage',stage:'fresh-check'});
 if(awbWrapperStopped||awbWrapperHooks.length||awbWrapperInstances().length)throw Error('Fresh private original AWB required');
  myronAwbCurveGuardInstall(awbWrapperCore);
 // Same native table destination used by the source ChiAWBAlgorithmEntry.
 send({event:'native-awb-stage',stage:'core-entry'});
 awbWrapperNative(awbWrapperCore,0x1eee1c,'f44fbea9fd7b01a9fd430091b4100090','void',['pointer'])(awbWrapperSource.base.add(0x18010));
 send({event:'native-awb-stage',stage:'core-table-check'});
 for(const row of awbLoadSpec.slots)if(!awbWrapperSource.base.add(0x18010+row.offset).readPointer().equals(awbWrapperCore.base.add(row.va)))throw Error('Source wrapper core table');
 const table=awbWrapperTarget.base.add(0x18060),query=table.add(0x20).readPointer();
 const owner=Process.findModuleByAddress(query);if(!owner||owner.path!=='/odm/lib64/hw/camera.qcom.core.so'||privateFactoryId(owner)!=='77dc5f7f3a0798b5705cdd2e57092d86')throw Error('Actual CHI vendor-tag query/core identity '+JSON.stringify(owner&&{path:owner.path,offset:query.sub(owner.base).toString()}));
 send({event:'native-awb-stage',stage:'set-interface'});
 awbWrapperNative(awbWrapperSource,0xacd0,'3f2303d5ff0301d1fd7b02a9f44f03a9','void',['pointer'])(table);
 if(privateFactoryHex(awbWrapperSource.base.add(0x180c0),48)!==privateFactoryHex(table,48))throw Error('Original SetInterface copied real target CHI');

 send({event:'native-awb-stage',stage:'cache-root'});
 const cacheRoot=awbWrapperCore.base.add(0x36a306);
 if(!['/data/vendor/camera','/data/vendor/lcawb'].includes(cacheRoot.readUtf8String()))throw Error('Original warm root');
 if(!Memory.protect(cacheRoot,20,'rw-'))throw Error('Private warm root writable');
 cacheRoot.writeUtf8String('/data/vendor/lcawb');
 if(!Memory.protect(cacheRoot,20,'r--'))throw Error('Private warm root readonly');
}

const liveExtraSpec={"powerId": "cc4ccaf8aef93b678908ef997b876186", "poolId": "2ea86aa4aebfdebf2d4aea7169843212", "cppIds": ["ada37e5198285720b02f7d77fd27626c7782fe29", "3c55e736843ec0ef5373038263fc7da706a01eba"]};
const liveCodeIsolationInputSHA256="cb25eda812585ae0101d517b62212fd388dba316ba75b701d6ea65b24f5793b7";
const liveCodeSensorAdmissionInputSHA256="524516aecb81df69bda441158b41c4b0d7f51f6ada7c566e49c579aeddda0957";
const liveCode="#include <stdint.h>\n#include <string.h>\n#include <stddef.h>\n\n/* AWB_MODE_SESSION_SCOPE_V1 */\nenum { MODE_CAMERA_COUNT=16, MODE_RING_SIZE=128 };\n/* Exact device-profile sensor names; admission only, original List untouched. */\nstatic int sensor_allowed(unsigned camera,const char *sensor){\n static const char *const allowed[4][3]={{\"myron_aac_ovx9500_wide_ii\",\"myron_sunny_ovx9500_wide_i\",0},{0},{\"myron_aac_ov50m_ultra_i\",0},{\"myron_aac_s5kjn5_tele_ii\",\"myron_semco_s5kjn5_tele_i\",0}};\n unsigned i;if(camera>=4||!sensor)return 0;\n for(i=0;i<3&&allowed[camera][i];i++)if(!strncmp(sensor,allowed[camera][i],128))return 1;\n return 0;\n}\n\ntypedef struct { uint64_t request; unsigned module,valid; } Mode;\n/* Helpers do not lock: production callers hold state.mutex; lifecycle callers\n * first hold the owning Camera mutex, matching set_leave's lock order. */\nstatic void mode_ring_clear(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera){\n if(camera<MODE_CAMERA_COUNT)memset(modes[camera],0,sizeof(modes[camera]));\n}\nstatic void mode_ring_publish(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera,uint64_t request,unsigned module){\n if(camera<MODE_CAMERA_COUNT)modes[camera][request%MODE_RING_SIZE]=(Mode){request,module,1};\n}\nstatic int mode_ring_lookup(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera,uint64_t request,unsigned *module){\n Mode m;if(camera>=MODE_CAMERA_COUNT||!request||!module)return 0;\n m=modes[camera][request%MODE_RING_SIZE];*module=m.module;return m.valid&&m.request==request;\n}\n\n\ntypedef struct { void *data; uint32_t size,type; } Input;\ntypedef struct { void *data; uint32_t size,written,type,pad; } Output;\ntypedef struct { void *rows; uint32_t count,pad; } List;\ntypedef struct { uint32_t type,pad; List inputs,outputs; } Get;\n/* Translate the two original wrapper contracts, not algorithm values.\n * Source QSeg tail=0 identifies the target producer's QSeg (not MIseg) path.\n * The target spectral consumer explicitly zeros the four absent fields;\n * preserve that hardware meaning and move its real mode from 0x78 to 0x88.\n * Source-only AI bypass/ASD tuning inputs are read from original runtime objects. */\ntypedef struct {Output rows[33];List list;uint64_t seg[38407];uint32_t spectral[2][35];unsigned legend;} OemCopy;\nstatic int copy_oem(List *old,OemCopy *copy,unsigned module){\n static const unsigned sizes[21]={160,16,4,48004,204,4,4,307248,124,124,28,12,4,8,128,8,16,16,4,1168,28};\n unsigned i,seen=0;Output *rows;\n if(!old||old->count>32||(!old->rows&&old->count))return 0;\n rows=old->rows;\n for(i=0;i<old->count;i++){\n  unsigned type=rows[i].type;copy->rows[i]=rows[i];\n  if(type==0xffffffffu)continue;\n  if(type>20||rows[i].size!=sizes[type]||(seen&(1u<<type)))return 0;\n  seen|=1u<<type;copy->rows[i].type=type<13?type:type<19?type+1:type+2;\n  if(type==7){\n   copy->rows[i].size=307256;\n   if(rows[i].data){memcpy(copy->seg,rows[i].data,307248);memset((char*)copy->seg+307248,0,8);copy->rows[i].data=copy->seg;}\n  }else if(type==8||type==9){\n   unsigned *out=copy->spectral[type-8];copy->rows[i].size=140;\n   if(rows[i].data){memcpy(out,rows[i].data,120);memset(out+30,0,16);memcpy(out+34,(char*)rows[i].data+120,4);copy->rows[i].data=out;}\n  }\n }\n copy->legend=module==256;copy->rows[old->count]=(Output){&copy->legend,4,0,23,0};\n copy->list=(List){copy->rows,old->count+1,0};return 1;\n}\nstatic int identity(List *list,int process,unsigned *camera,uint64_t *request) {\n  unsigned i,found=0; Input *r;\n  if(!list||!list->rows||list->count>64)return 0;\n  r=list->rows; *request=0;\n  for(i=0;i<list->count;i++){\n    if(r[i].type==(process?6:16)&&r[i].size==16&&r[i].data){*camera=((uint32_t*)r[i].data)[1];found=1;}\n    if(r[i].type==(process?0:26)&&r[i].size==8&&r[i].data)*request=*(uint64_t*)r[i].data;\n  }\n  return found&&(*camera==0||*camera==2||*camera==3);\n}\nstatic int output_slots(List *list,Output **gain,Output **cct,Output **ccm){\n  unsigned i;Output *r;\n  if(!list||!list->rows||list->count>32)return 0;\n  *gain=*cct=*ccm=0;r=list->rows;\n  for(i=0;i<list->count;i++){\n    if(r[i].type==1&&r[i].size==12&&r[i].data)*gain=&r[i];\n    if(r[i].type==2&&r[i].size==4&&r[i].data)*cct=&r[i];\n    if(r[i].type==10&&r[i].size==212&&r[i].data)*ccm=&r[i];\n  }\n  return *gain&&*cct&&*ccm;\n}\nstatic int valid_color(Output *outputs,float *gains,unsigned cct,unsigned *ccm){\n return outputs[0].written==12&&outputs[1].written==4&&outputs[2].written==212&&gains[0]>0&&gains[0]<32&&gains[1]>0&&gains[1]<32&&gains[2]>0&&gains[2]<32&&cct>=1000&&cct<=50000&&ccm[0]<=4;\n}\nstatic void copy_color(Output *g,Output *t,Output *matrix,float *gains,unsigned *cct,unsigned *ccm){\n memcpy(g->data,gains,12);g->written=12;memcpy(t->data,cct,4);t->written=4;memcpy(matrix->data,ccm,212);matrix->written=212;\n}\ntypedef struct {Get get;Output rows[13],nested[3];List list;uint64_t storage[13][76];float gains[3];unsigned cct,ccm[53];} GetCopy;\nstatic int copy_get(Get *original,GetCopy *copy,unsigned camera){\n unsigned i,found=0;Input *in;Output *out;\n if(!original||!(original->type==2||original->type==6||original->type==7||original->type==8||original->type==9||original->type==12)||original->inputs.count>64||!original->inputs.rows||original->outputs.count!=13||!original->outputs.rows)return 0;\n in=original->inputs.rows;out=original->outputs.rows;\n for(i=0;i<original->inputs.count;i++)if(in[i].type!=0xffffffffu){if(in[i].type!=2||in[i].size!=16||!in[i].data||((unsigned*)in[i].data)[1]!=camera)return 0;found=1;}\n if(!found)return 0;\n memset(copy,0,sizeof(*copy));copy->get=*original;copy->get.outputs.rows=copy->rows;\n for(i=0;i<13;i++){\n  unsigned type=out[i].type,size=out[i].size,expected=0;copy->rows[i]=out[i];copy->rows[i].written=0;copy->rows[i].data=0;\n  if(type==0xffffffffu)continue;\n  switch(type){case 1:expected=16;break;case 4:expected=4;break;case 5:case 6:expected=604;break;case 7:expected=8;break;case 10:expected=92;break;default:return 0;}\n  if(size!=expected||!out[i].data)return 0;\n  copy->rows[i].data=copy->storage[i];\n  if(type==1){\n   copy->nested[0]=(Output){copy->gains,12,0,1,0};copy->nested[1]=(Output){&copy->cct,4,0,2,0};copy->nested[2]=(Output){copy->ccm,212,0,10,0};\n   copy->list=(List){copy->nested,3,0};copy->rows[i].data=&copy->list;\n  }\n }\n return 1;\n}\n#ifndef CHECK\n#include <gum/guminterceptor.h>\n#include <glib.h>\ntypedef struct {\n GMutex mutex;void *target,*source;uint32_t info[4];\n unsigned ready,module,flag,failed,creates,sets,gets,frames,routed,errors,get_routed,get_valid;\n unsigned power_ready,bypass,scene,scene_reads,scene_misses;uint64_t power[69];\n uint64_t request;\n Input set_rows[64];List set_list;OemCopy oem;\n float gains[3];unsigned cct;uint32_t ccm[53];Output outputs[3];List output_list;\n GetCopy get_copy;\n} Camera;\ntypedef struct { GMutex mutex;unsigned stopped,active,route;Mode modes[16][128];Camera cameras[16]; } State;\ntypedef struct { void *a0,*a1,*a2;unsigned active; } Invocation;\nextern State state;\nextern int original_create(List*,void**);\nextern int original_set(void*,List*);\nextern int original_get(void*,Get*);\nextern int original_process(void*,List*,List*);\nextern void original_destroy(void*,List*);\nextern void power_create(void*,void*);\nextern void power_destroy(void*);\nextern unsigned power_flag(void*);\nextern void *pool_instance(void);\nextern void pool_query(void*,void*,void*,int,void*);\nextern void *pool_query_address;\nextern void shared_release(void*);\nextern int pool_lock(void*);\nextern int pool_unlock(void*);\nextern void *scene_key;\nstatic int read_scene(unsigned *value){\n void *shared[2]={0,0},*pool,*node,*data;int ok=0;\n pool_query(shared,pool_instance(),&scene_key,-1,pool_query_address);pool=shared[0];\n if(pool&&((unsigned(*)(void*))(*(void***)pool)[0])(pool)==0x1000008u){\n  if(!pool_lock((char*)pool+8)){\n   if(*(void**)((char*)pool+0x48)&&(node=*(void**)((char*)pool+0x38))&&(data=*(void**)((char*)node+0x18))){*value=*(unsigned*)data;ok=1;}\n   pool_unlock((char*)pool+8);\n  }\n }\n if(shared[1])shared_release(shared[1]);return ok;\n}\nstatic Invocation *inv(GumInvocationContext *ic){return gum_invocation_context_get_listener_invocation_data(ic,sizeof(Invocation));}\nstatic void finish(Invocation *q){if(q&&q->active){g_mutex_lock(&state.mutex);state.active--;g_mutex_unlock(&state.mutex);q->active=0;}}\nvoid enter(GumInvocationContext *ic){\n Invocation *q=inv(ic);if(!q)return;memset(q,0,sizeof(*q));\n g_mutex_lock(&state.mutex);if(!state.stopped){q->active=1;state.active++;}g_mutex_unlock(&state.mutex);\n if(q->active){q->a0=gum_invocation_context_get_nth_argument(ic,0);q->a1=gum_invocation_context_get_nth_argument(ic,1);q->a2=gum_invocation_context_get_nth_argument(ic,2);}\n}\nstatic Camera *find(void *target){unsigned i;for(i=0;i<16;i++)if(state.cameras[i].target==target&&target)return &state.cameras[i];return 0;}\nvoid oem_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);unsigned camera,*module;uint64_t request;void *info;\n if(!q||!q->active)return;\n camera=*(unsigned*)((char*)q->a1+0x35c);request=*(uint64_t*)((char*)q->a1+8);\n info=*(void**)((char*)q->a0+0x73650);\n if(camera<16&&info&&(module=*(unsigned**)((char*)info+0xb8))){\n  g_mutex_lock(&state.mutex);mode_ring_publish(state.modes,camera,request,*module);g_mutex_unlock(&state.mutex);\n }\n finish(q);\n}\nvoid create_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);List *list;Input *rows;Camera *c;unsigned i,camera=16;void *info=0;const char *sensor=0;\n if(!q||!q->active)return;\n if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;\n list=q->a0;if(!list||list->count!=8||!list->rows)goto done;rows=list->rows;\n for(i=0;i<8;i++){if(rows[i].type==5&&rows[i].size==16)info=rows[i].data;if(rows[i].type==7&&rows[i].size==128)sensor=rows[i].data;}\n if(!info||!sensor)goto done;camera=((unsigned*)info)[1];\n if(!sensor_allowed(camera,sensor))goto done;\n c=&state.cameras[camera];g_mutex_lock(&c->mutex);\n if(c->source){c->errors++;g_mutex_unlock(&c->mutex);goto done;}\n g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);g_mutex_unlock(&state.mutex);\n c->target=*(void**)q->a1;memcpy(c->info,info,16);c->ready=c->failed=0;\n if(original_create(list,&c->source)||!c->source){c->failed=1;c->errors++;}else{\n  unsigned char name[24]={10,'A','I','A','W','B',0};\n  memset(c->power,0,sizeof(c->power));power_create(c->power,name);c->power_ready=1;c->creates++;\n }\n g_mutex_unlock(&c->mutex);\n done:finish(q);\n}\nvoid set_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);Camera *c;List *list,*use;Input *r;unsigned camera,i,known=0,module=0;uint64_t request;\n if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);if(!c->source||c->failed)goto unlock;\n list=q->a1;if(!identity(list,0,&camera,&request)||c->info[1]!=camera){c->failed=1;c->errors++;goto unlock;}\n if(request){g_mutex_lock(&state.mutex);known=mode_ring_lookup(state.modes,camera,request,&module);g_mutex_unlock(&state.mutex);}\n use=list;r=list->rows;\n {\n  memcpy(c->set_rows,r,list->count*sizeof(Input));c->set_list.rows=c->set_rows;c->set_list.count=list->count;use=&c->set_list;\n  for(i=0;i<list->count;i++)if(r[i].type==40)break;\n  if(i==list->count){if(known){c->failed=1;c->errors++;goto unlock;}}else{\n  if(r[i].size!=16||!r[i].data){c->failed=1;c->errors++;goto unlock;}\n  if(!copy_oem(r[i].data,&c->oem,module)){c->failed=1;c->errors++;goto unlock;}\n  c->set_rows[i].data=&c->oem.list;\n  if(c->oem.list.count>31){c->failed=1;c->errors++;goto unlock;}\n  c->bypass=power_flag(c->power)==2;\n  c->oem.rows[c->oem.list.count++]=(Output){&c->bypass,4,0,13,0};\n  if(read_scene(&c->scene)){c->scene_reads++;c->oem.rows[c->oem.list.count++]=(Output){&c->scene,4,0,20,0};}else c->scene_misses++;\n  }\n }\n if(original_set(c->source,use)){c->failed=1;c->errors++;}else{c->sets++;c->ready=known;c->module=module;c->request=request;}\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid process_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);Camera *c;unsigned camera;uint64_t request;Output *g,*t,*matrix;int status;\n if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);if(!c->source||c->failed||!c->ready||c->module!=256)goto unlock;\n if(!identity(q->a1,1,&camera,&request)||camera!=c->info[1]||request!=c->request){c->errors++;goto unlock;}\n c->outputs[0]=(Output){c->gains,12,0,1,0};c->outputs[1]=(Output){&c->cct,4,0,2,0};c->outputs[2]=(Output){c->ccm,212,0,10,0};\n c->output_list=(List){c->outputs,3,0};status=original_process(c->source,q->a1,&c->output_list);c->frames++;\n if(status||!valid_color(c->outputs,c->gains,c->cct,c->ccm)||!output_slots(q->a2,&g,&t,&matrix)){\n  c->failed=1;c->errors++;goto unlock;\n }\n if(!state.route)goto unlock;\n copy_color(g,t,matrix,c->gains,&c->cct,c->ccm);c->routed++;\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid get_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);Camera *c;Get *original;GetCopy *copy;Output *rows,*g,*t,*matrix;unsigned i;\n if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);\n if(c->source&&!c->failed){\n  original=q->a1;copy=&c->get_copy;\n  if(!copy_get(original,copy,c->info[1])||original_get(c->source,&copy->get)){c->failed=1;c->errors++;}\n  else{\n   c->gets++;\n   if(original->type==2&&c->ready&&c->module==256&&valid_color(copy->nested,copy->gains,copy->cct,copy->ccm)){\n    c->get_valid++;rows=original->outputs.rows;\n    for(i=0;i<original->outputs.count;i++)if(rows[i].type==1&&rows[i].size==16&&rows[i].data&&output_slots(rows[i].data,&g,&t,&matrix)){\n     if(state.route){copy_color(g,t,matrix,copy->gains,&copy->cct,copy->ccm);c->get_routed++;}break;\n    }\n   }\n  }\n }\n g_mutex_unlock(&c->mutex);done:finish(q);\n}\nstatic void destroy(unsigned camera,Camera *c){\n struct {unsigned type,pad;void *data;unsigned size,pad2;} row={1,0,c->info,16,0};List list={&row,1,0};\n if(c->source)original_destroy(c->source,&list);if(c->power_ready){power_destroy(c->power);c->power_ready=0;}c->source=c->target=0;c->ready=0;\n g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);g_mutex_unlock(&state.mutex);\n}\nvoid destroy_enter(GumInvocationContext *ic){\n Invocation *q;Camera *c;enter(ic);q=inv(ic);if(!q||!q->active)return;\n c=find(q->a0);if(c){unsigned camera=(unsigned)(c-state.cameras);g_mutex_lock(&c->mutex);destroy(camera,c);g_mutex_unlock(&c->mutex);}finish(q);\n}\nvoid set_route(unsigned value){state.route=value==1;}\nvoid init(void){unsigned i;g_mutex_init(&state.mutex);for(i=0;i<16;i++)g_mutex_init(&state.cameras[i].mutex);}\nunsigned state_size(void){return sizeof(State);}\nunsigned invocation_size(void){return sizeof(Invocation);}\nunsigned counter(unsigned camera,unsigned field){\n Camera *c;unsigned result=0;if(camera>=16)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);\n switch(field){case 0:result=c->creates;break;case 1:result=c->sets;break;case 2:result=c->frames;break;case 3:result=c->routed;break;case 4:result=c->errors;break;case 5:result=c->cct;break;case 6:result=c->source!=0;break;case 7:result=c->failed;break;case 8:result=c->gets;break;case 9:result=c->get_valid;break;case 10:result=c->get_routed;break;case 11:result=c->scene_reads;break;case 12:result=c->scene_misses;break;case 13:result=c->bypass;break;case 14:result=c->scene;break;}\n g_mutex_unlock(&c->mutex);return result;\n}\nunsigned stop(void){\n unsigned i,active;g_mutex_lock(&state.mutex);state.stopped=1;active=state.active;g_mutex_unlock(&state.mutex);if(active)return active;\n for(i=0;i<16;i++){g_mutex_lock(&state.cameras[i].mutex);destroy(i,&state.cameras[i]);g_mutex_unlock(&state.cameras[i].mutex);}return 0;\n}\n#else\n#include <assert.h>\nint main(void){\n uint32_t camera[4]={1,2,3,7};uint64_t request=849,id;unsigned physical;\n Input rows[2]={{camera,16,6},{&request,8,0}};List in={rows,2,0};\n assert(identity(&in,1,&physical,&id)&&physical==2&&id==849);camera[1]=1;assert(!identity(&in,1,&physical,&id));camera[1]=2;\n float gains[3]={1,1,1};unsigned cct=5000,ccm[53]={0};Output rows2[3]={{gains,12,0,1,0},{&cct,4,0,2,0},{ccm,212,0,10,0}},*a,*b,*c;List out={rows2,3,0};\n assert(sizeof(Input)==16&&sizeof(Output)==24&&sizeof(List)==16&&sizeof(Get)==40);\n assert(output_slots(&out,&a,&b,&c)&&a==rows2&&b==rows2+1&&c==rows2+2);rows2[2].size=216;assert(!output_slots(&out,&a,&b,&c));\n assert(!valid_color(rows2,gains,cct,ccm));copy_color(rows2,rows2+1,rows2+2,gains,&cct,ccm);assert(valid_color(rows2,gains,cct,ccm));gains[0]=0;assert(!valid_color(rows2,gains,cct,ccm));gains[0]=1;\n {GetCopy copy;Output outputs[13];Input input={camera,16,2};Get query={2,0,{&input,1,0},{outputs,13,0}};List nested={rows2,3,0};unsigned i;\n  for(i=0;i<13;i++)outputs[i]=(Output){0,0,0,0xffffffffu,0};outputs[1]=(Output){&nested,16,0,1,0};\n  assert(copy_get(&query,&copy,2));assert(copy.get.outputs.rows!=outputs&&copy.rows[1].data!=&nested);copy.gains[0]=42;assert(outputs[1].data==&nested);\n  assert(!copy_get(&query,&copy,3));query.type=255;assert(!copy_get(&query,&copy,2));query.type=2;outputs[1].size=8;assert(!copy_get(&query,&copy,2));\n }\n {static OemCopy copy;static unsigned char seg[307248];unsigned spectral[31];Output row[21];List old={row,21,0};unsigned i;\n  static const unsigned sizes[21]={160,16,4,48004,204,4,4,307248,124,124,28,12,4,8,128,8,16,16,4,1168,28};\n  for(i=0;i<307248;i++)seg[i]=(unsigned char)(i%251);\n  for(i=0;i<31;i++)spectral[i]=i+100;\n  for(i=0;i<21;i++)row[i]=(Output){0,sizes[i],0,i,0};row[7].data=seg;row[8].data=row[9].data=spectral;\n  assert(copy_oem(&old,&copy,256));assert(copy.list.count==22&&copy.legend==1);\n  for(i=0;i<21;i++)assert(copy.rows[i].type==(i<13?i:i<19?i+1:i+2));\n  assert(copy.rows[7].size==307256&&copy.rows[8].size==140&&copy.rows[9].size==140);\n  assert(!memcmp(copy.seg,seg,307248));for(i=307248;i<307256;i++)assert(((unsigned char*)copy.seg)[i]==0);\n  assert(!memcmp(copy.spectral[0],spectral,120)&&copy.spectral[0][34]==spectral[30]);\n  for(i=30;i<34;i++)assert(copy.spectral[0][i]==0&&copy.spectral[1][i]==0);\n  copy.spectral[0][0]=0;assert(spectral[0]==100);assert(copy_oem(&old,&copy,163)&&copy.legend==0);\n  row[20].type=23;assert(!copy_oem(&old,&copy,256));row[20].type=19;assert(!copy_oem(&old,&copy,256));row[20].type=20;\n  row[8].size=140;assert(!copy_oem(&old,&copy,256));row[8].size=124;old.count=33;assert(!copy_oem(&old,&copy,256));\n }\n return 0;\n}\n#endif\n";
const liveState=Memory.alloc(8388608);liveState.writeByteArray(new Uint8Array(8388608));
let liveQueryThunk=null,liveSceneKey=null,liveQueryAddress=null,liveSceneName=null;
let liveCodeModule=null,liveTimer=null,liveCounter=null;
function liveStats(){return [0,2,3].map(camera=>({camera,values:Array.from({length:15},(_,f)=>liveCounter(camera,f))}));}
rpc.exports={load(){
 frameInitialize();
 send({event:'native-awb-stage',stage:'pool-resolution'});
 const power=privateFactoryModule('/vendor/lib64/libcameraopt.so',liveExtraSpec.powerId);
 const pool=privateFactoryModule('/odm/lib64/libmicamGlobalPool.so',liveExtraSpec.poolId);
 const release=pool.enumerateImports().filter(x=>x.name==='_ZNSt3__119__shared_weak_count14__release_weakEv');
 if(release.length!==1)throw Error('Unique pool C++ runtime');
 const cpp=Process.findModuleByAddress(release[0].address);
 if(!cpp||!liveExtraSpec.cppIds.includes(privateFactoryId(cpp)))throw Error('Pool C++ ABI');
 liveQueryThunk=Memory.alloc(Process.pageSize);
 // AAPCS64 C++ non-trivial shared_ptr return: x8=out, shift the three arguments.
 Memory.patchCode(liveQueryThunk,24,p=>p.writeByteArray([0x5f,0x24,0x03,0xd5,0xe8,0x03,0x00,0xaa,0xe0,0x03,0x01,0xaa,0xe1,0x03,0x02,0xaa,0xe2,0x03,0x03,0x2a,0x80,0x00,0x1f,0xd6]));
 if(!Memory.protect(liveQueryThunk,Process.pageSize,'r-x'))throw Error('C++ return thunk executable');
 liveSceneName=Memory.allocUtf8String('xiaomi.ai.asd.algoSceneDetectedTuning');
 liveSceneKey=Memory.alloc(24);liveSceneKey.writeU64(41);liveSceneKey.add(8).writeU64(37);liveSceneKey.add(16).writePointer(liveSceneName);
 liveQueryAddress=Memory.alloc(Process.pointerSize);liveQueryAddress.writePointer(pool.getExportByName('_ZN15micamGlobalPool10PoolManger9queryPoolERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEi'));

 const source=(va,head)=>privateFactoryGuard(awbWrapperSource,{va,head});
 send({event:'native-awb-stage',stage:'callback-compile'});
 liveCodeModule=new CModule(liveCode,{state:liveState,
 power_create:privateFactoryGuard(power,{va:0xd5230,head:'3f2303d5fd7bbea9f44f01a9fd030091'}),
 power_destroy:privateFactoryGuard(power,{va:0xd52e4,head:'3f2303d5fd7bbea9f30b00f9fd030091'}),
 power_flag:privateFactoryGuard(power,{va:0xd5598,head:'3f2303d5fd7bbea9f30b00f9fd030091'}),
 pool_instance:pool.getExportByName('_ZN15micamGlobalPool10PoolManger11getInstanceEv'),
 pool_query:liveQueryThunk,pool_query_address:liveQueryAddress,scene_key:liveSceneKey,
 shared_release:cpp.getExportByName('_ZNSt3__119__shared_weak_count16__release_sharedEv'),
 pool_lock:Process.getModuleByName('libc.so').getExportByName('pthread_mutex_lock'),
 pool_unlock:Process.getModuleByName('libc.so').getExportByName('pthread_mutex_unlock'),
 original_create:source(0xa6d0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9'),
 original_set:source(0x9af0,'3f2303d5ff8302d1e81b00fdfd7b04a9'),
 original_get:source(0x9750,'3f2303d5ff0302d1e81b00fdfdfb03a9'),
 original_process:source(0xa330,'3f2303d5ff4302d1e81b00fdfd7b04a9'),
 original_destroy:source(0x9f70,'3f2303d5ffc301d1fd7b02a9fa6703a9')});
 send({event:'native-awb-stage',stage:'callback-init'});
 if(new NativeFunction(liveCodeModule.state_size,'uint',[])()>8388608)throw Error('State allocation');
 new NativeFunction(liveCodeModule.init,'void',[])();
 liveCounter=new NativeFunction(liveCodeModule.counter,'uint',['uint','uint']);
 send({event:'native-awb-stage',stage:'hook-install'});
 const qcom=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','77dc5f7f3a0798b5705cdd2e57092d86');
 for(const [m,va,head,leave] of [
 [qcom,0x1558890,'3f2303d5eb2bb86de923016dfd7b02a9','oem_leave'],
 [awbWrapperTarget,0x8fc0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9','create_leave'],
 [awbWrapperTarget,0x8620,'3f2303d5ff0302d1fd7b02a9fb1b00f9','set_leave'],
 [awbWrapperTarget,0x8390,'3f2303d5ff4301d1fd7b02a9f65703a9','get_leave'],
 [awbWrapperTarget,0x8d80,'3f2303d5ff4301d1fd7b02a9f51b00f9','process_leave']])
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(m,{va,head}),{onEnter:liveCodeModule.enter,onLeave:liveCodeModule[leave]}));
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x89c0,head:'3f2303d5ffc301d1fd7b02a9fa6703a9'}),{onEnter:liveCodeModule.destroy_enter}));
 send({event:'native-awb-stage',stage:'hook-flush'});
 Interceptor.flush();liveTimer=setInterval(()=>send({event:'native-awb-stats',stats:liveStats()}),5000);
 send({event:'native-awb-stage',stage:'callbacks-ready'});
 send({event:'native-awb-ready',routing:false});return true;
},selectmode(value){new NativeFunction(liveCodeModule.set_route,'void',['uint'])(value);return {routing:value===1};},async stop(){
 if(liveTimer)clearInterval(liveTimer);
 const stop=new NativeFunction(liveCodeModule.stop,'uint',[]);let busy=stop();
 for(let i=0;busy&&i<100;i++){await new Promise(resolve=>setTimeout(resolve,10));busy=stop();}
 if(busy)throw Error('Native AWB callbacks active '+busy);
 const stats=liveStats();for(const h of awbWrapperHooks)h.detach();Interceptor.flush();
 const remaining=awbWrapperInstances();if(remaining.length)throw Error('Source objects remain '+JSON.stringify(remaining));
 myronAwbCurveGuardRestore();
 const root=awbWrapperCore.base.add(0x36a306);if(!Memory.protect(root,20,'rw-'))throw Error('Root protect');root.writeUtf8String('/data/vendor/camera');Memory.protect(root,20,'r--');
 liveCodeModule.dispose();return {stats,remaining};
}};

(function(){const previous=rpc.exports;
'use strict';
// Serialize source preview publication for the target metadata ABI.
// Snapshot routing is handled separately by route_asd_snapshot.js.
// Source algorithm, native history and global pools stay in the source layout.
const smartaeSourceSize=3468,smartaeTargetSize=3464,smartaeInsertedAt=0x494;
function smartaePack(bytes){
 if(bytes.length!==smartaeSourceSize)throw Error('Source SmartAE output size');
 const out=new Uint8Array(smartaeTargetSize);
 out.set(bytes.subarray(0,smartaeInsertedAt));out.set(bytes.subarray(smartaeInsertedAt+4),smartaeInsertedAt);return out;
}
function smartaeUnpack(bytes){
 if(bytes.length!==smartaeTargetSize)throw Error('Target SmartAE output size');
 const out=new Uint8Array(smartaeSourceSize);
 out.set(bytes.subarray(0,smartaeInsertedAt));out.set(bytes.subarray(smartaeInsertedAt),smartaeInsertedAt+4);return out;
}
if(typeof Process==='undefined'){
 const assert=require('assert'),bytes=Uint8Array.from({length:3464},(_,i)=>(i*37)&255);
 assert.deepStrictEqual(smartaePack(smartaeUnpack(bytes)),bytes);
 assert.throws(()=>smartaePack(bytes));assert.throws(()=>smartaeUnpack(new Uint8Array(3468)));
 assert.deepStrictEqual(Array.from(smartaeUnpack(bytes).subarray(0x494,0x498)),[0,0,0,0]);
 console.log('SmartAE serialization bounds and every-byte roundtrip passed');
}else{
 const source=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so','8085dd2a77246b371f2c457983fb2fcc');
 const hooks=[],counts={metadata:0,errors:0};
 const update=source.enumerateImports().filter(i=>i.name==='_ZN10MiMetadata6updateEjPKhm');
 if(update.length!==1)throw Error('ASD byte metadata update import');
 const owner=Process.findModuleByAddress(update[0].address);
 if(!owner||owner.path!=='/odm/lib64/libcom.xiaomi.metadatautils.so')throw Error('Metadata copy owner');
 privateFactoryGuard(source,{va:0x7c80c,head:'88ab97526202088b83b18152668d0094'});
 hooks.push(Interceptor.attach(update[0].address,{
  onEnter(args){
   this.scratch=null;
   if(!this.returnAddress.equals(source.base.add(0x7c81c)))return;
   if(args[3].toUInt32()!==3468)throw Error('Source SmartAE metadata length');
   this.scratch=Memory.alloc(3464);this.scratch.writeByteArray(smartaePack(new Uint8Array(args[2].readByteArray(3468))));
   args[2]=this.scratch;args[3]=ptr(3464);counts.metadata++;
  },onLeave(){this.scratch=null;}
 }));
 send({event:'smartae-output-abi-ready',source:3468,target:3464,insertedAt:0x494,sourceAlgorithmUnchanged:true});
 rpc.exports={stop(){for(const h of hooks)h.detach();return counts;}};
}

const metadata=rpc.exports;rpc.exports={load:()=>previous.load(),selectmode:v=>previous.selectmode(v),async stop(){const awb=await previous.stop();return {awb,metadata:metadata.stop()};}};})();

return rpc.exports;})();
const snapshotPart=(()=>{'use strict';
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
 return null;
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
function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}

'use strict';
// Only cross-version output serialization changes. Source algorithm/state stay native.
const smartaeSourceSize=3468,smartaeTargetSize=3464,smartaeInsertedAt=0x494;
function smartaePack(bytes){
 if(bytes.length!==smartaeSourceSize)throw Error('Source SmartAE output size');
 const out=new Uint8Array(smartaeTargetSize);
 out.set(bytes.subarray(0,smartaeInsertedAt));out.set(bytes.subarray(smartaeInsertedAt+4),smartaeInsertedAt);return out;
}
function smartaeUnpack(bytes){
 if(bytes.length!==smartaeTargetSize)throw Error('Target SmartAE output size');
 const out=new Uint8Array(smartaeSourceSize);
 out.set(bytes.subarray(0,smartaeInsertedAt));out.set(bytes.subarray(smartaeInsertedAt),smartaeInsertedAt+4);return out;
}

const snapshotRouteSpec={"sourceId": "8085dd2a77246b371f2c457983fb2fcc", "targetId": "a91bf334b9ac487c82fadeb7737d02a5", "sourceHead": "3f2303d5ff8301d1fd7b02a9f85f03a9", "targetHead": "3f2303d5ff8301d1fd7b02a9f85f03a9"};
'use strict';
// Pair the independent source preview ASD with its own original snapshot decision.
// Serialize only its returned output; do not rewrite preview metadata globally.
function routeSourceSnapshot(module,legend,caller){return module===256&&(legend===1||legend===2||legend===3)&&caller;}
if(typeof Process==='undefined'){
 const assert=require('assert');assert(routeSourceSnapshot(256,1,true));assert(routeSourceSnapshot(256,2,true));assert(routeSourceSnapshot(256,3,true));
 for(const v of [[163,1,true],[167,2,true],[163,3,true],[256,0,true],[256,4,true],[256,1,false],[256,3,false],[256,null,true]])assert(!routeSourceSnapshot(...v));
 console.log('Snapshot route scope cases passed');
}else{
 const target=privateFactoryModule('/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so',snapshotRouteSpec.targetId);
 const source=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so',snapshotRouteSpec.sourceId);
 const adapter=privateFactoryModule('/odm/lib64/libmicamera_adapter.so','d93718a2902f26da56e12c9f8b7c81d3');
 const to=target.getExportByName('ASD_GetSnapShotDecide'),from=source.getExportByName('ASD_GetSnapShotDecide');
 if(!to.equals(target.base.add(0x7e130))||!from.equals(source.base.add(0x82808)))throw Error('ASD snapshot export identity');
 privateFactoryGuard(target,{va:0x7e130,head:snapshotRouteSpec.targetHead});
 privateFactoryGuard(source,{va:0x82808,head:snapshotRouteSpec.sourceHead});
 const signature=['int','pointer','pointer','uint','pointer'];
 const original=new NativeFunction(to,'int',signature),decision=new NativeFunction(from,'int',signature);
 const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
 const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const moduleKey=Memory.allocUtf8String('xiaomi.app.module'),legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
 function scalar(p,key,type){const x=find(p,key);return Number(x[4].toString())===1&&x[2]===type?(type===1?x[5].readS32():x[5].readU8()):null;}
 const counts={source:0,target:0,success:0,errors:0};
 const replacement=new NativeCallback(function(sensor,input,output,request,metadata){
  let eligible=false;
  try{const m=metadata.readPointer();eligible=!m.isNull()&&routeSourceSnapshot(scalar(m,moduleKey,1),scalar(m,legendKey,0),this.returnAddress.equals(adapter.base.add(0x7c1ec)));}
  catch(e){counts.errors++;send({event:'asd-snapshot-route-error',error:String(e)});}
  if(!eligible){counts.target++;return original(sensor,input,output,request,metadata);}
  const scratch=Memory.alloc(3468);scratch.writeByteArray(smartaeUnpack(new Uint8Array(output.readByteArray(3464))));
  const result=decision(sensor,input,scratch,request,metadata);counts.source++;
  if(result){output.writeByteArray(smartaePack(new Uint8Array(scratch.readByteArray(3468))));counts.success++;}
  send({event:'asd-source-snapshot-decision',sensor,request,result,outputHead:privateFactoryHex(scratch,64),counts:{...counts}});return result;
 },'int',signature);
 Interceptor.replace(to,replacement);
 send({event:'asd-snapshot-route-ready',module:256,legends:[1,2,3],previewMetadataUnchanged:true,originalDecision:true});
 rpc.exports={stop(){Interceptor.revert(to);Interceptor.flush();return counts;}};
}

return rpc.exports;})();
rpc.exports={load(){return awbPart.load();},selectmode(v){return awbPart.selectmode(v);},async stop(){return {awb:await awbPart.stop(),snapshot:snapshotPart.stop()};}};

recv('leica-start',()=>{setImmediate(async()=>{try{
  let ready=false;
  for(let i=0;i<1200;i++){
    const targets=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/camera/components/com.xiaomi.stats.awb.so');
    const query=targets.length===1?targets[0].base.add(0x18080).readPointer():ptr(0);
    const owner=query.isNull()?null:Process.findModuleByAddress(query);
    if(owner&&owner.path==='/odm/lib64/hw/camera.qcom.core.so'&&Memory.scanSync(owner.base,0x1000,'77 dc 5f 7f 3a 07 98 b5 70 5c dd 2e 57 09 2d 86').length===1){ready=true;break;}
    await new Promise(resolve=>setTimeout(resolve,250));
  }
  if(!ready)throw Error('Original CHI interface not ready after 300s; open Camera and complete first-use guide');
  send({event:'native-awb-stage',stage:'native-load'});
  const result=await rpc.exports.load();
  send({event:'native-awb-stage',stage:'native-loaded'});
  await rpc.exports.selectmode(1);
  send({event:'__leica_ready__',result});
}catch(error){send({event:'__leica_failed__',error:String(error),stack:error.stack});}});});
