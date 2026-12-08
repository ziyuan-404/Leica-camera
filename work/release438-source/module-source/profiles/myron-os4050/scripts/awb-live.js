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
 const owner=Process.findModuleByAddress(query);if(!owner||owner.path!=='/odm/lib64/hw/camera.qcom.core.so'||privateFactoryId(owner)!=='c2375cdf57bb93826dda597c6c1238b0')throw Error('Actual CHI vendor-tag query '+JSON.stringify(owner&&{path:owner.path,offset:query.sub(owner.base).toString()}));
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
const liveCode="#include <stdint.h>\n#include <string.h>\n#include <stddef.h>\n\n/* AWB_MODE_SESSION_SCOPE_V1 */\nenum { MODE_CAMERA_COUNT=16, MODE_RING_SIZE=128 };\n/* Exact device-profile sensor names; admission only, original List untouched. */\nstatic int sensor_allowed(unsigned camera,const char *sensor){\n static const char *const allowed[4][3]={{\"myron_aac_ovx9500_wide_ii\",\"myron_sunny_ovx9500_wide_i\",0},{0},{\"myron_aac_ov50m_ultra_i\",0},{\"myron_aac_s5kjn5_tele_ii\",\"myron_semco_s5kjn5_tele_i\",0}};\n unsigned i;if(camera>=4||!sensor)return 0;\n for(i=0;i<3&&allowed[camera][i];i++)if(!strncmp(sensor,allowed[camera][i],128))return 1;\n return 0;\n}\n\ntypedef struct { uint64_t request; unsigned module,valid; } Mode;\n/* Helpers do not lock: production callers hold state.mutex; lifecycle callers\n * first hold the owning Camera mutex, matching set_leave's lock order. */\nstatic void mode_ring_clear(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera){\n if(camera<MODE_CAMERA_COUNT)memset(modes[camera],0,sizeof(modes[camera]));\n}\nstatic void mode_ring_publish(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera,uint64_t request,unsigned module){\n if(camera<MODE_CAMERA_COUNT)modes[camera][request%MODE_RING_SIZE]=(Mode){request,module,1};\n}\nstatic int mode_ring_lookup(Mode modes[MODE_CAMERA_COUNT][MODE_RING_SIZE],unsigned camera,uint64_t request,unsigned *module){\n Mode m;if(camera>=MODE_CAMERA_COUNT||!request||!module)return 0;\n m=modes[camera][request%MODE_RING_SIZE];*module=m.module;return m.valid&&m.request==request;\n}\n\n\ntypedef struct { void *data; uint32_t size,type; } Input;\ntypedef struct { void *data; uint32_t size,written,type,pad; } Output;\ntypedef struct { void *rows; uint32_t count,pad; } List;\ntypedef struct { uint32_t type,pad; List inputs,outputs; } Get;\n/* Translate the two original wrapper contracts, not algorithm values.\n * Source QSeg tail=0 identifies the target producer's QSeg (not MIseg) path.\n * The target spectral consumer explicitly zeros the four absent fields;\n * preserve that hardware meaning and move its real mode from 0x78 to 0x88.\n * Source-only AI bypass/ASD tuning inputs are read from original runtime objects. */\ntypedef struct {Output rows[33];List list;uint64_t seg[38407];uint32_t spectral[2][35];unsigned legend;} OemCopy;\nstatic int copy_oem(List *old,OemCopy *copy,unsigned module,unsigned auto_style){\n static const unsigned sizes[21]={160,16,4,48004,204,4,4,307248,124,124,28,12,4,8,128,8,16,16,4,1168,28};\n unsigned i,seen=0;Output *rows;\n if(!old||old->count>32||(!old->rows&&old->count))return 0;\n rows=old->rows;\n for(i=0;i<old->count;i++){\n  unsigned type=rows[i].type;copy->rows[i]=rows[i];\n  if(type==0xffffffffu)continue;\n  if(type>20||rows[i].size!=sizes[type]||(seen&(1u<<type)))return 0;\n  seen|=1u<<type;copy->rows[i].type=type<13?type:type<19?type+1:type+2;\n  if(type==7){\n   copy->rows[i].size=307256;\n   if(rows[i].data){memcpy(copy->seg,rows[i].data,307248);memset((char*)copy->seg+307248,0,8);copy->rows[i].data=copy->seg;}\n  }else if(type==8||type==9){\n   unsigned *out=copy->spectral[type-8];copy->rows[i].size=140;\n   if(rows[i].data){memcpy(out,rows[i].data,120);memset(out+30,0,16);memcpy(out+34,(char*)rows[i].data+120,4);copy->rows[i].data=out;}\n  }\n }\n copy->legend=module==256&&!auto_style;copy->rows[old->count]=(Output){&copy->legend,4,0,23,0};\n copy->list=(List){copy->rows,old->count+1,0};return 1;\n}\nstatic int identity(List *list,int process,unsigned *camera,uint64_t *request) {\n  unsigned i,found=0; Input *r;\n  if(!list||!list->rows||list->count>64)return 0;\n  r=list->rows; *request=0;\n  for(i=0;i<list->count;i++){\n    if(r[i].type==(process?6:16)&&r[i].size==16&&r[i].data){*camera=((uint32_t*)r[i].data)[1];found=1;}\n    if(r[i].type==(process?0:26)&&r[i].size==8&&r[i].data)*request=*(uint64_t*)r[i].data;\n  }\n  return found&&(*camera==0||*camera==2||*camera==3);\n}\nstatic int output_slots(List *list,Output **gain,Output **cct,Output **ccm){\n  unsigned i;Output *r;\n  if(!list||!list->rows||list->count>32)return 0;\n  *gain=*cct=*ccm=0;r=list->rows;\n  for(i=0;i<list->count;i++){\n    if(r[i].type==1&&r[i].size==12&&r[i].data)*gain=&r[i];\n    if(r[i].type==2&&r[i].size==4&&r[i].data)*cct=&r[i];\n    if(r[i].type==10&&r[i].size==212&&r[i].data)*ccm=&r[i];\n  }\n  return *gain&&*cct&&*ccm;\n}\nstatic int valid_color(Output *outputs,float *gains,unsigned cct,unsigned *ccm){\n return outputs[0].written==12&&outputs[1].written==4&&outputs[2].written==212&&gains[0]>0&&gains[0]<32&&gains[1]>0&&gains[1]<32&&gains[2]>0&&gains[2]<32&&cct>=1000&&cct<=50000&&ccm[0]<=4;\n}\nstatic void copy_color(Output *g,Output *t,Output *matrix,float *gains,unsigned *cct,unsigned *ccm){\n memcpy(g->data,gains,12);g->written=12;memcpy(t->data,cct,4);t->written=4;memcpy(matrix->data,ccm,212);matrix->written=212;\n}\ntypedef struct {Get get;Output rows[13],nested[3];List list;uint64_t storage[13][76];float gains[3];unsigned cct,ccm[53];} GetCopy;\nstatic int copy_get(Get *original,GetCopy *copy,unsigned camera){\n unsigned i,found=0;Input *in;Output *out;\n if(!original||!(original->type==2||original->type==6||original->type==7||original->type==8||original->type==9||original->type==12)||original->inputs.count>64||!original->inputs.rows||original->outputs.count!=13||!original->outputs.rows)return 0;\n in=original->inputs.rows;out=original->outputs.rows;\n for(i=0;i<original->inputs.count;i++)if(in[i].type!=0xffffffffu){if(in[i].type!=2||in[i].size!=16||!in[i].data||((unsigned*)in[i].data)[1]!=camera)return 0;found=1;}\n if(!found)return 0;\n memset(copy,0,sizeof(*copy));copy->get=*original;copy->get.outputs.rows=copy->rows;\n for(i=0;i<13;i++){\n  unsigned type=out[i].type,size=out[i].size,expected=0;copy->rows[i]=out[i];copy->rows[i].written=0;copy->rows[i].data=0;\n  if(type==0xffffffffu)continue;\n  switch(type){case 1:expected=16;break;case 4:expected=4;break;case 5:case 6:expected=604;break;case 7:expected=8;break;case 10:expected=92;break;default:return 0;}\n  if(size!=expected||!out[i].data)return 0;\n  copy->rows[i].data=copy->storage[i];\n  if(type==1){\n   copy->nested[0]=(Output){copy->gains,12,0,1,0};copy->nested[1]=(Output){&copy->cct,4,0,2,0};copy->nested[2]=(Output){copy->ccm,212,0,10,0};\n   copy->list=(List){copy->nested,3,0};copy->rows[i].data=&copy->list;\n  }\n }\n return 1;\n}\n#ifndef CHECK\n#include <gum/guminterceptor.h>\n#include <glib.h>\ntypedef struct {\n GMutex mutex;void *target,*source;uint32_t info[4];\n unsigned ready,module,flag,failed,auto_style,auto_color_valid,auto_routed,creates,sets,gets,frames,routed,errors,get_routed,get_valid;\n unsigned power_ready,bypass,scene,scene_reads,scene_misses;uint64_t power[69];\n uint64_t request;\n Input set_rows[64];List set_list;OemCopy oem;\n float gains[3];unsigned cct;uint32_t ccm[53];Output outputs[3];List output_list;\n GetCopy get_copy;\n} Camera;\ntypedef struct { GMutex mutex;unsigned stopped,active,route,transport_health;Mode modes[16][128];Camera cameras[16]; } State;\ntypedef struct { void *a0,*a1,*a2;unsigned active; } Invocation;\nextern State state;\ntypedef char awb_transport_state_bound[(sizeof(State)<=8388608u)?1:-1];\nstatic int t124_lookup_style(uint32_t camera,uint64_t request,uint32_t *style);\nstatic void t124_clear_style(uint32_t camera);\nuint32_t t130_health_set(uint32_t value){\n if(value>1)return 0;g_mutex_lock(&state.mutex);state.transport_health=value;g_mutex_unlock(&state.mutex);return 1;\n}\nstatic uint32_t t130_health_get(void){\n uint32_t value;g_mutex_lock(&state.mutex);value=state.transport_health;g_mutex_unlock(&state.mutex);return value;\n}\nextern int original_create(List*,void**);\nextern int original_set(void*,List*);\nextern int original_get(void*,Get*);\nextern int original_process(void*,List*,List*);\nextern void original_destroy(void*,List*);\nextern void power_create(void*,void*);\nextern void power_destroy(void*);\nextern unsigned power_flag(void*);\nextern void *pool_instance(void);\nextern void pool_query(void*,void*,void*,int,void*);\nextern void *pool_query_address;\nextern void shared_release(void*);\nextern int pool_lock(void*);\nextern int pool_unlock(void*);\nextern void *scene_key;\nstatic int read_scene(unsigned *value){\n void *shared[2]={0,0},*pool,*node,*data;int ok=0;\n pool_query(shared,pool_instance(),&scene_key,-1,pool_query_address);pool=shared[0];\n if(pool&&((unsigned(*)(void*))(*(void***)pool)[0])(pool)==0x1000008u){\n  if(!pool_lock((char*)pool+8)){\n   if(*(void**)((char*)pool+0x48)&&(node=*(void**)((char*)pool+0x38))&&(data=*(void**)((char*)node+0x18))){*value=*(unsigned*)data;ok=1;}\n   pool_unlock((char*)pool+8);\n  }\n }\n if(shared[1])shared_release(shared[1]);return ok;\n}\nstatic Invocation *inv(GumInvocationContext *ic){return gum_invocation_context_get_listener_invocation_data(ic,sizeof(Invocation));}\nstatic void finish(Invocation *q){if(q&&q->active){g_mutex_lock(&state.mutex);state.active--;g_mutex_unlock(&state.mutex);q->active=0;}}\nvoid enter(GumInvocationContext *ic){\n Invocation *q=inv(ic);if(!q)return;memset(q,0,sizeof(*q));\n g_mutex_lock(&state.mutex);if(!state.stopped){q->active=1;state.active++;}g_mutex_unlock(&state.mutex);\n if(q->active){q->a0=gum_invocation_context_get_nth_argument(ic,0);q->a1=gum_invocation_context_get_nth_argument(ic,1);q->a2=gum_invocation_context_get_nth_argument(ic,2);}\n}\nstatic Camera *find(void *target){unsigned i;for(i=0;i<16;i++)if(state.cameras[i].target==target&&target)return &state.cameras[i];return 0;}\nvoid oem_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);unsigned camera,*module;uint64_t request;void *info;\n if(!q||!q->active)return;\n camera=*(unsigned*)((char*)q->a1+0x35c);request=*(uint64_t*)((char*)q->a1+8);\n info=*(void**)((char*)q->a0+0x73650);\n if(camera<16&&info&&(module=*(unsigned**)((char*)info+0xb8))){\n  g_mutex_lock(&state.mutex);mode_ring_publish(state.modes,camera,request,*module);g_mutex_unlock(&state.mutex);\n }\n finish(q);\n}\nvoid create_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);List *list;Input *rows;Camera *c;unsigned i,camera=16;void *info=0;const char *sensor=0;\n if(!q||!q->active)return;\n if((uintptr_t)gum_invocation_context_get_return_value(ic))goto done;\n list=q->a0;if(!list||list->count!=8||!list->rows)goto done;rows=list->rows;\n for(i=0;i<8;i++){if(rows[i].type==5&&rows[i].size==16)info=rows[i].data;if(rows[i].type==7&&rows[i].size==128)sensor=rows[i].data;}\n if(!info||!sensor)goto done;camera=((unsigned*)info)[1];\n if(!sensor_allowed(camera,sensor))goto done;\n c=&state.cameras[camera];g_mutex_lock(&c->mutex);\n if(c->source){c->errors++;g_mutex_unlock(&c->mutex);goto done;}\n g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);t124_clear_style(camera);g_mutex_unlock(&state.mutex);\n c->target=*(void**)q->a1;memcpy(c->info,info,16);c->ready=c->failed=c->auto_style=c->auto_color_valid=0;\n if(original_create(list,&c->source)||!c->source){c->failed=1;c->errors++;}else{\n  unsigned char name[24]={10,'A','I','A','W','B',0};\n  memset(c->power,0,sizeof(c->power));power_create(c->power,name);c->power_ready=1;c->creates++;\n }\n g_mutex_unlock(&c->mutex);\n done:finish(q);\n}\nvoid set_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);Camera *c;List *list,*use;Input *r;unsigned camera,i,known=0,module=0,style=0,auto_style=0;uint64_t request;\n if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);if(c->auto_style)c->ready=0;\n c->auto_style=c->auto_color_valid=0;if(!c->source||c->failed)goto unlock;\n list=q->a1;if(!identity(list,0,&camera,&request)||c->info[1]!=camera){c->failed=1;c->errors++;goto unlock;}\n if(request){\n  g_mutex_lock(&state.mutex);\n  known=mode_ring_lookup(state.modes,camera,request,&module);\n  auto_style=state.transport_health&&known&&module==256&&t124_lookup_style(camera,request,&style)&&style==3;\n  g_mutex_unlock(&state.mutex);\n }\n use=list;r=list->rows;\n {\n  memcpy(c->set_rows,r,list->count*sizeof(Input));c->set_list.rows=c->set_rows;c->set_list.count=list->count;use=&c->set_list;\n  for(i=0;i<list->count;i++)if(r[i].type==40)break;\n  if(i==list->count){if(known){c->failed=1;c->errors++;goto unlock;}}else{\n  if(r[i].size!=16||!r[i].data){c->failed=1;c->errors++;goto unlock;}\n  if(!copy_oem(r[i].data,&c->oem,module,auto_style)){c->failed=1;c->errors++;goto unlock;}\n  c->set_rows[i].data=&c->oem.list;\n  if(c->oem.list.count>31){c->failed=1;c->errors++;goto unlock;}\n  c->bypass=power_flag(c->power)==2;\n  c->oem.rows[c->oem.list.count++]=(Output){&c->bypass,4,0,13,0};\n  if(read_scene(&c->scene)){c->scene_reads++;c->oem.rows[c->oem.list.count++]=(Output){&c->scene,4,0,20,0};}else c->scene_misses++;\n  }\n }\n if(original_set(c->source,use)){c->failed=1;c->errors++;}else{c->sets++;c->ready=known;c->module=module;c->request=request;c->auto_style=auto_style;}\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid process_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);Camera *c;unsigned camera;uint64_t request;Output *g,*t,*matrix;int status;\n if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);c->auto_color_valid=0;\n if(!c->source||c->failed||!c->ready||c->module!=256||(c->auto_style&&!t130_health_get()))goto unlock;\n if(!identity(q->a1,1,&camera,&request)||camera!=c->info[1]||request!=c->request){c->errors++;goto unlock;}\n c->outputs[0]=(Output){c->gains,12,0,1,0};c->outputs[1]=(Output){&c->cct,4,0,2,0};c->outputs[2]=(Output){c->ccm,212,0,10,0};\n c->output_list=(List){c->outputs,3,0};status=original_process(c->source,q->a1,&c->output_list);c->frames++;\n if(status||!valid_color(c->outputs,c->gains,c->cct,c->ccm)||!output_slots(q->a2,&g,&t,&matrix)){\n  c->failed=1;c->errors++;goto unlock;\n }\n if(c->auto_style){if(!t130_health_get())goto unlock;c->auto_color_valid=1;}\n if(!state.route)goto unlock;\n float cooled[3]={ c->gains[0]*0.892f, c->gains[1], c->gains[2]*1.153f }; copy_color(g,t,matrix,c->auto_style?c->gains:cooled,&c->cct,c->ccm);c->routed++;if(c->auto_style)c->auto_routed++;\n unlock:g_mutex_unlock(&c->mutex);done:finish(q);\n}\nvoid get_leave(GumInvocationContext *ic){\n Invocation *q=inv(ic);Camera *c;Get *original;GetCopy *copy;Output *rows,*g,*t,*matrix;unsigned i;\n if(!q||!q->active)return;c=find(q->a0);if(!c)goto done;\n g_mutex_lock(&c->mutex);\n if(c->source&&!c->failed){\n  original=q->a1;copy=&c->get_copy;\n  if(!copy_get(original,copy,c->info[1])||original_get(c->source,&copy->get)){c->failed=1;c->errors++;}\n  else{\n   c->gets++;\n   if(original->type==2&&c->ready&&c->module==256&&\n      (!c->auto_style||(c->auto_color_valid&&t130_health_get()))&&valid_color(copy->nested,copy->gains,copy->cct,copy->ccm)){\n    c->get_valid++;rows=original->outputs.rows;\n    for(i=0;i<original->outputs.count;i++)if(rows[i].type==1&&rows[i].size==16&&rows[i].data&&output_slots(rows[i].data,&g,&t,&matrix)){\n     if(state.route){float cooled[3]={ copy->gains[0]*0.892f, copy->gains[1], copy->gains[2]*1.153f }; copy_color(g,t,matrix,c->auto_style?copy->gains:cooled,&copy->cct,copy->ccm);c->get_routed++;}break;\n    }\n   }\n  }\n }\n g_mutex_unlock(&c->mutex);done:finish(q);\n}\nstatic void destroy(unsigned camera,Camera *c){\n struct {unsigned type,pad;void *data;unsigned size,pad2;} row={1,0,c->info,16,0};List list={&row,1,0};\n if(c->source)original_destroy(c->source,&list);if(c->power_ready){power_destroy(c->power);c->power_ready=0;}c->source=c->target=0;c->ready=c->auto_style=c->auto_color_valid=0;\n g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);t124_clear_style(camera);g_mutex_unlock(&state.mutex);\n}\nvoid destroy_enter(GumInvocationContext *ic){\n Invocation *q;Camera *c;enter(ic);q=inv(ic);if(!q||!q->active)return;\n c=find(q->a0);if(c){unsigned camera=(unsigned)(c-state.cameras);g_mutex_lock(&c->mutex);destroy(camera,c);g_mutex_unlock(&c->mutex);}finish(q);\n}\nvoid set_route(unsigned value){state.route=value==1;}\nvoid init(void){unsigned i;g_mutex_init(&state.mutex);for(i=0;i<16;i++)g_mutex_init(&state.cameras[i].mutex);}\nunsigned state_size(void){return sizeof(State);}\nunsigned invocation_size(void){return sizeof(Invocation);}\nunsigned counter(unsigned camera,unsigned field){\n Camera *c;unsigned result=0;if(camera>=16)return 0;c=&state.cameras[camera];g_mutex_lock(&c->mutex);\n switch(field){case 0:result=c->creates;break;case 1:result=c->sets;break;case 2:result=c->frames;break;case 3:result=c->routed;break;case 4:result=c->errors;break;case 5:result=c->cct;break;case 6:result=c->source!=0;break;case 7:result=c->failed;break;case 8:result=c->gets;break;case 9:result=c->get_valid;break;case 10:result=c->get_routed;break;case 11:result=c->scene_reads;break;case 12:result=c->scene_misses;break;case 13:result=c->bypass;break;case 14:result=c->scene;break;case 15:result=c->auto_routed;break;}\n g_mutex_unlock(&c->mutex);return result;\n}\nunsigned stop(void){\n unsigned i,active;g_mutex_lock(&state.mutex);state.stopped=1;active=state.active;g_mutex_unlock(&state.mutex);if(active)return active;\n for(i=0;i<16;i++){g_mutex_lock(&state.cameras[i].mutex);destroy(i,&state.cameras[i]);g_mutex_unlock(&state.cameras[i].mutex);}return 0;\n}\n#else\n#include <assert.h>\nint main(void){\n uint32_t camera[4]={1,2,3,7};uint64_t request=849,id;unsigned physical;\n Input rows[2]={{camera,16,6},{&request,8,0}};List in={rows,2,0};\n assert(identity(&in,1,&physical,&id)&&physical==2&&id==849);camera[1]=1;assert(!identity(&in,1,&physical,&id));camera[1]=2;\n float gains[3]={1,1,1};unsigned cct=5000,ccm[53]={0};Output rows2[3]={{gains,12,0,1,0},{&cct,4,0,2,0},{ccm,212,0,10,0}},*a,*b,*c;List out={rows2,3,0};\n assert(sizeof(Input)==16&&sizeof(Output)==24&&sizeof(List)==16&&sizeof(Get)==40);\n assert(output_slots(&out,&a,&b,&c)&&a==rows2&&b==rows2+1&&c==rows2+2);rows2[2].size=216;assert(!output_slots(&out,&a,&b,&c));\n assert(!valid_color(rows2,gains,cct,ccm));copy_color(rows2,rows2+1,rows2+2,gains,&cct,ccm);assert(valid_color(rows2,gains,cct,ccm));gains[0]=0;assert(!valid_color(rows2,gains,cct,ccm));gains[0]=1;\n {GetCopy copy;Output outputs[13];Input input={camera,16,2};Get query={2,0,{&input,1,0},{outputs,13,0}};List nested={rows2,3,0};unsigned i;\n  for(i=0;i<13;i++)outputs[i]=(Output){0,0,0,0xffffffffu,0};outputs[1]=(Output){&nested,16,0,1,0};\n  assert(copy_get(&query,&copy,2));assert(copy.get.outputs.rows!=outputs&&copy.rows[1].data!=&nested);copy.gains[0]=42;assert(outputs[1].data==&nested);\n  assert(!copy_get(&query,&copy,3));query.type=255;assert(!copy_get(&query,&copy,2));query.type=2;outputs[1].size=8;assert(!copy_get(&query,&copy,2));\n }\n {static OemCopy copy;static unsigned char seg[307248];unsigned spectral[31];Output row[21];List old={row,21,0};unsigned i;\n  static const unsigned sizes[21]={160,16,4,48004,204,4,4,307248,124,124,28,12,4,8,128,8,16,16,4,1168,28};\n  for(i=0;i<307248;i++)seg[i]=(unsigned char)(i%251);\n  for(i=0;i<31;i++)spectral[i]=i+100;\n  for(i=0;i<21;i++)row[i]=(Output){0,sizes[i],0,i,0};row[7].data=seg;row[8].data=row[9].data=spectral;\n  assert(copy_oem(&old,&copy,256,0));assert(copy.list.count==22&&copy.legend==1);\n  assert(copy_oem(&old,&copy,256,1)&&copy.legend==0);\n  assert(copy_oem(&old,&copy,256,0)&&copy.legend==1);\n  for(i=0;i<21;i++)assert(copy.rows[i].type==(i<13?i:i<19?i+1:i+2));\n  assert(copy.rows[7].size==307256&&copy.rows[8].size==140&&copy.rows[9].size==140);\n  assert(!memcmp(copy.seg,seg,307248));for(i=307248;i<307256;i++)assert(((unsigned char*)copy.seg)[i]==0);\n  assert(!memcmp(copy.spectral[0],spectral,120)&&copy.spectral[0][34]==spectral[30]);\n  for(i=30;i<34;i++)assert(copy.spectral[0][i]==0&&copy.spectral[1][i]==0);\n  copy.spectral[0][0]=0;assert(spectral[0]==100);assert(copy_oem(&old,&copy,163,0)&&copy.legend==0);\n  row[20].type=23;assert(!copy_oem(&old,&copy,256,0));row[20].type=19;assert(!copy_oem(&old,&copy,256,0));row[20].type=20;\n  row[8].size=140;assert(!copy_oem(&old,&copy,256,0));row[8].size=124;old.count=33;assert(!copy_oem(&old,&copy,256,0));\n }\n return 0;\n}\n#endif\n";
const t57CoreSpec=Object.freeze({sha256:'036b42b5a9155fed51f841f9ce8c3e291063d3ca39081f7419786ee00ff81cec',buildId:'c2375cdf57bb93826dda597c6c1238b0',oem:{va:0x1558890,head:'3f2303d5eb2bb86de923016dfd7b02a9'},resolver:{va:0x34d870,head:'5f2403d52300805266c44a1400000000'},tagType:{va:0x351a50,head:'5f2403d54003f836499b00b0281146b9'},queryListed:{va:0x1596260,head:'3f2303d5ff4302d1fd7b03a9fc6f04a9'}});
const liveCodeT57=String.raw`
#include <stdint.h>
#include <stddef.h>

enum { T57_ROW_SIZE=24, T57_RING_SIZE=128, T57_CAMERA_COUNT=16, T57_INPUT_MODIFIER=0x08000000u };
enum { T57_UNRESOLVED=1, T57_UNREGISTERED=2, T57_NOT_BYTE=3, T57_NO_ENTRY=4, T57_DEFAULT=5, T57_KNOWN_VALUE=6, T57_UNKNOWN_VALUE=7 };
typedef struct { uint32_t tag,offset,retry,word12; void *data; } T57Row;
typedef struct { T57Row *begin,*end,*capacity; } T57Vector;
typedef struct { uint64_t sequence,request; uint32_t camera; uint8_t value,status; uint16_t reserved; } T57Record;
typedef struct { T57Record records[T57_RING_SIZE]; uint32_t next,count,enabled,word12; uint64_t sequence; } T57State;
typedef char t57_assert_row_size[(sizeof(T57Row)==T57_ROW_SIZE)?1:-1];
typedef char t57_assert_row_data_offset[(offsetof(T57Row,data)==16)?1:-1];
typedef char t57_assert_vector_size[(sizeof(T57Vector)==24)?1:-1];
typedef char t57_assert_record_size[(sizeof(T57Record)==24)?1:-1];
typedef char t57_assert_state_size[(sizeof(T57State)==3096)?1:-1];

#ifdef T57_HELPERS_ONLY
static T57State t57State;
#else
extern T57State t57State;
#endif

static int t57_gate_argument(uint32_t value){ return value<=1; }
static int t57_registry_is_byte(uint8_t type){ return type==0; }
static void t57_row_init(T57Row *row,uint32_t rawTag){
 if(!row)return;row->tag=rawTag;row->offset=0;row->retry=0;row->word12=0;row->data=0;
}
static uint8_t t57_decode_byte(uint8_t type,const uint8_t *data,uint8_t *value){
 if(value)*value=0;
 if(type==255)return T57_UNREGISTERED;
 if(type!=0)return T57_NOT_BYTE;
 if(!data||!value)return T57_NO_ENTRY;
 *value=*data;
 if(*value==0)return T57_DEFAULT;
 if(*value<=3)return T57_KNOWN_VALUE;
 return T57_UNKNOWN_VALUE;
}
static void t57_record_push(T57State *state,uint32_t camera,uint64_t request,uint8_t value,uint8_t status){
 if(!state||camera>=T57_CAMERA_COUNT||!request)return;
 state->records[state->next]=(T57Record){++state->sequence,request,camera,value,status,0};
 state->next=(state->next+1)%T57_RING_SIZE;if(state->count<T57_RING_SIZE)state->count++;
}
static int t57_record_read(const T57State *state,uint32_t index,T57Record *out){
 uint32_t first,slot;if(!state||!out||state->count>T57_RING_SIZE||index>=state->count)return 0;
 first=(state->next+T57_RING_SIZE-state->count)%T57_RING_SIZE;slot=(first+index)%T57_RING_SIZE;*out=state->records[slot];return 1;
}
static uint32_t t57_record_snapshot(const T57State *state,T57Record *out,uint32_t capacity){
 uint32_t first,i;if(!state||!out||state->count>T57_RING_SIZE||capacity<state->count)return 0;
 first=(state->next+T57_RING_SIZE-state->count)%T57_RING_SIZE;
 for(i=0;i<state->count;i++)out[i]=state->records[(first+i)%T57_RING_SIZE];
 return state->count;
}

static int t124_lookup_style(uint32_t camera,uint64_t request,uint32_t *style){
 uint32_t i,slot;T57Record *record;
 if(camera>=T57_CAMERA_COUNT||!request||!style||t57State.count>T57_RING_SIZE)return 0;
 for(i=0;i<t57State.count;i++){
  slot=(t57State.next+T57_RING_SIZE-1-i)%T57_RING_SIZE;record=&t57State.records[slot];
  if(record->camera==camera&&record->request==request){
   if(record->status!=T57_KNOWN_VALUE||record->value<1||record->value>3)return 0;
   *style=record->value;return 1;
  }
 }
 return 0;
}
/* Caller holds state.mutex; invalidate only this camera's recycled request IDs. */
static void t124_clear_style(uint32_t camera){
 uint32_t i;if(camera>=T57_CAMERA_COUNT)return;
 for(i=0;i<T57_RING_SIZE;i++)if(t57State.records[i].camera==camera){t57State.records[i].request=0;t57State.records[i].value=0;t57State.records[i].status=0;}
}
#ifdef T57_HELPERS_ONLY
#include <assert.h>
int main(void){
 T57Row row;T57Record out;uint8_t value=0,data;
 assert(sizeof(row)==24&&offsetof(T57Row,data)==16&&sizeof(T57Vector)==24&&sizeof(T57Record)==24&&sizeof(T57State)==3096);
 assert(t57State.enabled==0&&t57_gate_argument(0)&&t57_gate_argument(1)&&!t57_gate_argument(2));
 t57_row_init(&row,0x81cb0017u);assert(row.tag==0x81cb0017u&&row.offset==0&&row.retry==0&&row.word12==0&&row.data==0);
 assert(t57_registry_is_byte(0)&&!t57_registry_is_byte(1)&&!t57_registry_is_byte(255));
 assert(t57_decode_byte(255,0,&value)==T57_UNREGISTERED);
 assert(t57_decode_byte(1,0,&value)==T57_NOT_BYTE);
 assert(t57_decode_byte(0,0,&value)==T57_NO_ENTRY);
 data=0;assert(t57_decode_byte(0,&data,&value)==T57_DEFAULT&&value==0);
 data=3;assert(t57_decode_byte(0,&data,&value)==T57_KNOWN_VALUE&&value==3);
 data=4;assert(t57_decode_byte(0,&data,&value)==T57_UNKNOWN_VALUE&&value==4);
 t57State.next=t57State.count=t57State.enabled=t57State.word12=0;t57State.sequence=0;
 {uint32_t style=0;uint64_t full=0x100000001ull;
  t57_record_push(&t57State,0,full,1,T57_KNOWN_VALUE);
  assert(t124_lookup_style(0,full,&style)&&style==1);
  t57_record_push(&t57State,0,0x200000001ull,2,T57_KNOWN_VALUE);
  assert(t124_lookup_style(0,full,&style)&&style==1);
  t57_record_push(&t57State,0,full,3,T57_KNOWN_VALUE);
  assert(t124_lookup_style(0,full,&style)&&style==3);
  t57_record_push(&t57State,0,full,0,T57_DEFAULT);
  assert(!t124_lookup_style(0,full,&style));
  t57_record_push(&t57State,0,full,4,T57_KNOWN_VALUE);
  assert(!t124_lookup_style(0,full,&style));
  assert(!t124_lookup_style(1,full,&style));
  assert(!t124_lookup_style(0,0,&style));
  t57_record_push(&t57State,0,full,1,T57_KNOWN_VALUE);
  t57_record_push(&t57State,1,full,2,T57_KNOWN_VALUE);
  t124_clear_style(0);assert(!t124_lookup_style(0,full,&style));
  assert(t124_lookup_style(1,full,&style)&&style==2);
 }
 t57State.next=t57State.count=t57State.enabled=t57State.word12=0;t57State.sequence=0;
 for(uint32_t i=1;i<=130;i++)t57_record_push(&t57State,2,i,(uint8_t)(i%4),T57_KNOWN_VALUE);
 assert(t57State.count==128&&t57State.next==2&&t57State.sequence==130);
 assert(t57_record_read(&t57State,0,&out)&&out.sequence==3&&out.request==3&&out.camera==2);
 assert(t57_record_read(&t57State,127,&out)&&out.sequence==130&&out.request==130);
 assert(!t57_record_read(&t57State,128,&out));
 {T57Record copy[T57_RING_SIZE];assert(t57_record_snapshot(&t57State,copy,T57_RING_SIZE)==128&&copy[0].sequence==3&&copy[127].sequence==130);assert(!t57_record_snapshot(&t57State,copy,127));}
 t57_record_push(&t57State,16,131,1,T57_KNOWN_VALUE);assert(t57State.count==128&&t57State.sequence==130);
 t57_record_push(&t57State,2,0,1,T57_KNOWN_VALUE);assert(t57State.count==128&&t57State.sequence==130);
 return 0;
}
#else
#if !defined(CHECK)
#include <gum/guminterceptor.h>
#include <glib.h>
/* Public BTI-c wrapper +0x34d870: 3 args; wrapper supplies ABI w3=1. */
typedef struct {
 int (*resolver)(const char *,const char *,uint32_t *);
 uint8_t (*tag_type)(uint32_t);
 void (*query)(void *,T57Vector *);
} LegendRequestApis;
extern LegendRequestApis legendRequestApis;
extern State state;

static void t57_record_live(uint32_t camera,uint64_t request,uint8_t value,uint8_t status){
 g_mutex_lock(&state.mutex);t57_record_push(&t57State,camera,request,value,status);g_mutex_unlock(&state.mutex);
}
static void t57_query_oem(Invocation *q){
 uint32_t camera,rawTag=0xffffffffu;uint64_t request;int resolverStatus;uint8_t value=0,status=T57_UNRESOLVED,type;T57Row row;T57Vector vector;
 if(!legendRequestApis.resolver||!legendRequestApis.tag_type||!legendRequestApis.query||
    !q||!q->active||!q->a0||!q->a1||((uintptr_t)q->a0&7)||((uintptr_t)q->a1&7))return;
 camera=*(uint32_t *)((char *)q->a1+0x35c);request=*(uint64_t *)((char *)q->a1+8);
 if(camera>=T57_CAMERA_COUNT||!request)return;
 void *modeInfo=*(void **)((char *)q->a0+0x73650);
 if(!modeInfo)return;
 uint32_t *module=*(uint32_t **)((char *)modeInfo+0xb8);
 if(!module||*module!=256)return;
 resolverStatus=legendRequestApis.resolver("com.xiaomi.sessionparams","legendMode",&rawTag);
 if(resolverStatus==0&&rawTag!=0xffffffffu){
  type=legendRequestApis.tag_type(rawTag);
  if(t57_registry_is_byte(type)){
   t57_row_init(&row,rawTag|T57_INPUT_MODIFIER);vector.begin=&row;vector.end=&row+1;vector.capacity=vector.end;
   legendRequestApis.query((char *)q->a0+0x73680,&vector);
   status=t57_decode_byte(type,(const uint8_t *)row.data,&value);
  }else status=t57_decode_byte(type,0,&value);
 }
 t57_record_live(camera,request,value,status);
}
void stock_preview_observer(GumInvocationContext *ic){(void)ic;}
void oem_leave_t57(GumInvocationContext *ic){
 Invocation *q=inv(ic);int enabled=0;
 if(q&&q->active){g_mutex_lock(&state.mutex);enabled=t57State.enabled==1&&!state.stopped&&state.transport_health;g_mutex_unlock(&state.mutex);if(enabled)t57_query_oem(q);}
 oem_leave(ic);
}
uint32_t legend_diag_set(uint32_t enabled){
 if(!t57_gate_argument(enabled))return 0;g_mutex_lock(&state.mutex);if(enabled&&state.stopped){g_mutex_unlock(&state.mutex);return 0;}t57State.enabled=enabled;g_mutex_unlock(&state.mutex);return 1;
}
uint32_t legend_diag_enabled(void){uint32_t value;g_mutex_lock(&state.mutex);value=t57State.enabled;g_mutex_unlock(&state.mutex);return value;}
uint32_t legend_diag_snapshot(T57Record *out,uint32_t capacity){uint32_t count;g_mutex_lock(&state.mutex);count=t57_record_snapshot(&t57State,out,capacity);g_mutex_unlock(&state.mutex);return count;}
#endif
#endif
`;
const liveState=Memory.alloc(8388608);liveState.writeByteArray(new Uint8Array(8388608));
const t57StateSize=3096,t57StateMemory=Memory.alloc(t57StateSize);t57StateMemory.writeByteArray(new Uint8Array(t57StateSize));
const legendRequestApis=Memory.alloc(3*Process.pointerSize);
legendRequestApis.writeByteArray(new Uint8Array(3*Process.pointerSize));
let m10rBridgeReady=false;
let liveQueryThunk=null,liveSceneKey=null,liveQueryAddress=null,liveSceneName=null;
let liveCodeModule=null,liveTimer=null,liveCounter=null;

let liveLegendLogCount=0,liveLegendLastSequence='0',liveLegendScratch=null;
const liveLegendLastStatus=new Int16Array(16),liveLegendLastValue=new Int16Array(16),liveLegendKnownCount=new Uint8Array(16),liveLegendOtherCount=new Uint8Array(16);
liveLegendLastStatus.fill(-1);liveLegendLastValue.fill(-1);
function liveStats(){return [0,2,3].map(camera=>({camera,values:Array.from({length:15},(_,f)=>liveCounter(camera,f))}));}
function decimalU64Greater(a,b){return a.length!==b.length?a.length>b.length:a>b;}
function legendResult(status){return ['invalid','unresolved','unregistered','not-byte','no-entry','default','known-byte','unknown-value'][status]||'unknown-status';}
function liveLegendSample(){
 if(!liveCodeModule||!liveLegendScratch||liveLegendLogCount>=24)return;
 const count=new NativeFunction(liveCodeModule.legend_diag_snapshot,'uint',['pointer','uint'])(liveLegendScratch,128);
 if(count>128)return;
 let last=liveLegendLastSequence;
 for(let i=0;i<count&&liveLegendLogCount<24;i++){
  const row=liveLegendScratch.add(i*24),sequence=row.readU64().toString();
  if(!decimalU64Greater(sequence,last))continue;
  last=sequence;
  const camera=row.add(16).readU32(),value=row.add(20).readU8(),status=row.add(21).readU8();
  if(camera!==0&&camera!==2&&camera!==3)continue;
  if(liveLegendLastStatus[camera]===status&&liveLegendLastValue[camera]===value)continue;
  liveLegendLastStatus[camera]=status;liveLegendLastValue[camera]=value;
  if(status===6&&value>=1&&value<=3){if(liveLegendKnownCount[camera]>=6)continue;liveLegendKnownCount[camera]++;}
  else{if(liveLegendOtherCount[camera]>=2)continue;liveLegendOtherCount[camera]++;}
  send({event:'legend-oem-query',camera,request:row.add(8).readU64().toString(),legend:value,stage:'oem-query-raw-class0',result:legendResult(status)});
  liveLegendLogCount++;
 }
 liveLegendLastSequence=last;
}
const t104Spec=Object.freeze({"path":"/odm/lib64/libcamxmetadata.so","buildId":"b7b02de74db38ce3ebe469c181dac9e5","getInput":{"symbol":"_ZN18ChiMetadataManager8GetInputEPK11ChiMetadatajii","va":219200,"size":16,"head":"5f2403d5e50300aa000040f901020114"},"frameworkVptr":491544,"frameworkGetTag":{"symbol":"_ZNK19FrameworkMetaBuffer6GetTagEjR16ChiMetadataEntryij","va":189264,"size":196,"head":"3f2303d5ff8301d1fd7b03a9f65704a9"},"nativeSetTag":{"symbol":"_ZN16NativeMetaBuffer6SetTagEjPKvjji","va":429552,"size":476,"head":"3f2303d5ff0302d1fd7b04a9f85f05a9","slot":88},"nativeVptr":492784,"nativeCopy":{"symbol":"_ZN16NativeMetaBuffer4CopyEP11ChiMetadatajii","va":423616,"size":3684,"head":"3f2303d5fd7bbaa9fc6f01a9fa6702a9","slot":176},"nativeGetTag":{"symbol":"_ZNK16NativeMetaBuffer6GetTagEjR16ChiMetadataEntryij","va":445728,"size":780,"head":"3f2303d5ff8301d1fd7b01a9fa6702a9"}});
const t104ExplicitObserver=true;
let t104Identity={ready:false,moduleRaw:null,legendRaw:null};
let t104Hook=null,t104Enabled=false,t104Active=0,t104Examined=0,t104Eligible=0,t104Errors=0,t104SummaryCount=0,t104VtableRefused=0,t104FirstUnknownVptr=null,t104RefusalSummarySent=false,t104Cap=null;
let t104ModuleGetTag=null,t104NativeGetTag=null;
let t104MetadataModule=null;
function t104GuardApi(module,spec){
 const address=module.getExportByName(spec.symbol);
 if(!address.equals(module.base.add(spec.va))||Memory.queryProtection(address)!=='r-x'||privateFactoryHex(address,16)!==spec.head)throw Error('GetInput API identity '+spec.symbol);
 return address;
}
function t104ResolveGetTag(object,module){
 if(object.isNull()||!object.and(ptr(7)).isNull())return null;
 const vptr=object.readPointer();let expected,method;
 if(vptr.equals(module.base.add(t104Spec.frameworkVptr))){expected=t104Spec.frameworkGetTag;method=t104ModuleGetTag;}
 else if(vptr.equals(module.base.add(t104Spec.nativeVptr))){expected=t104Spec.nativeGetTag;method=t104NativeGetTag;}
 else{t104RefuseVptr(vptr,true);return null;}
 const address=vptr.add(8).readPointer();
 if(!address.equals(module.base.add(expected.va))||!method){t104RefuseVptr(vptr,false);return null;}
 return method;
}
function t104RefuseVptr(vptr,unknown){t104VtableRefused++;if(unknown&&t104FirstUnknownVptr===null)t104FirstUnknownVptr=vptr.toString();}
function t104Empty(status){return {s:status,g:null,t:null,c:null,v:null};}
function t104ReadTag(object,raw,type,module){
 if(object.isNull())return t104Empty('n');
 try{
  const getTag=t104ResolveGetTag(object,module);if(!getTag)return t104Empty('v');
  const entry=Memory.alloc(32);entry.writeByteArray(new Uint8Array(32));entry.writeU32(raw);
  const status=getTag(object,raw,entry,0,0);if(status!==0)return t104Empty(status);
  const tag=entry.readU32(),actualType=entry.add(24).readU8(),count=entry.add(16).readU32(),data=entry.add(8).readPointer();
  let value=null;
  if(tag===raw&&actualType===type&&count===1&&!data.isNull()&&(type===0||data.and(ptr(3)).isNull()))value=type===1?data.readS32():data.readU8();
  return {s:status,g:tag,t:actualType,c:count,v:value};
 }catch(_){t104Errors++;return t104Empty('e');}
}
function t104ReadPair(object,module){
 if(object.isNull())return {m:t104Empty('n'),l:t104Empty('n')};
 return {m:t104ReadTag(object,t104Identity.moduleRaw,1,module),l:t104ReadTag(object,t104Identity.legendRaw,0,module)};
}
function t104Emit(event,context,output,pair){
 const result=JSON.stringify([context.q,context.f32,context.a3,context.a4,context.input,output,
  t104Identity.moduleRaw,[context.read.m.s,context.read.m.t,context.read.m.c,context.read.m.v],
  t104Identity.legendRaw,[context.read.l.s,context.read.l.t,context.read.l.c,context.read.l.v],pair]);
 if(result.length>200){t104Errors++;return;}
 try{send({event,result});}catch(_){t104Errors++;}
}
function t104Enter(args,module){
 t104Active++;this.t104=null;
 if(!t104Enabled)return;
 if(t104Examined>=1024){t104Cap='examined';return;}
 if(t104Eligible>=24){t104Cap='eligible';return;}
 t104Examined++;
  if(t104Examined>=1024)t104Cap='examined';
 try{
  const input=args[1];this.t104={q:t104Examined,f32:args[2].toUInt32(),a3:args[3].toInt32(),a4:args[4].toInt32(),input:input.toString(),read:t104ReadPair(input,module)};
 }catch(_){t104Errors++;this.t104=null;}
}
function t104Leave(retval,module){
 try{
  const context=this.t104;if(!context)return;
  const outputRead=t104ReadPair(retval,module),source256=context.read.m.v===256,output256=outputRead.m.v===256;
  if(!source256&&!output256)return;
  if(t104Eligible>=24){t104Cap='eligible';return;}
  t104Eligible++;const saved=context.read;
  t104Emit('awb-input-copy-entry',context,retval.toString(),source256&&output256);
  context.read=outputRead;t104Emit('awb-input-copy-leave',context,retval.toString(),source256&&output256);context.read=saved;
  if(t104Eligible>=24)t104Cap='eligible';
 }catch(_){t104Errors++;}
 finally{this.t104=null;t104Active--;}
}
const T119_TP_THUNK_BYTES=Object.freeze([0x5f,0x24,0x03,0xd5,0x40,0xd0,0x3b,0xd5,0xc0,0x03,0x5f,0xd6,0x1f,0x20,0x03,0xd5]);
function t119InspectTls(qcom,descriptor){
 if(!descriptor.and(ptr('0x7')).isNull())throw Error('T119 TLS descriptor alignment');
 privateFactoryGuard(qcom,{va:0x4292d0,head:'3f2303d5ffc304d1fd7b0da9fc6f0ea9'});
 privateFactoryGuard(qcom,{va:0x418420,head:'3f2303d5e923b96dfd7b01a9fc6f02a9'});
 if(privateFactoryHex(qcom.base.add(0x42931c),20)!=='409300b001ec44f90060279120003fd65b6b60f8')throw Error('T119 TLS getter sequence');
 if(privateFactoryHex(qcom.base.add(0x4184a0),16)!=='c09300d001ec44f90060279120003fd6')throw Error('T119 TLS writer sequence');
 const resolver=descriptor.readPointer();if(resolver.isNull())throw Error('T119 TLS resolver null');
 const owner=Process.findModuleByAddress(resolver);if(!owner||owner.path!=='/apex/com.android.runtime/bin/linker64')throw Error('T119 TLS resolver owner');
 if(Memory.queryProtection(resolver)!=='r-x')throw Error('T119 TLS resolver protection');
 return resolver;
}
function t119MakeTpThunk(){
 const thunk=Memory.alloc(Process.pageSize);Memory.patchCode(thunk,16,p=>p.writeByteArray(T119_TP_THUNK_BYTES));
 if(!Memory.protect(thunk,Process.pageSize,'r-x')||Memory.queryProtection(thunk)!=='r-x'||privateFactoryHex(thunk,16)!=='5f2403d540d03bd5c0035fd61f2003d5')throw Error('T119 TP thunk readback');
 return thunk;
}

const t119CoreApi=Object.freeze({getSlot:{va:0x37a1c0,head:'3f2303d5fd7bbca9fc0b00f9f65702a9'},getTag:{va:0x3ed330,head:'3f2303d5ff8302d1fd7b04a9fc6f05a9'},getMeta:{va:0x3ebab0,head:'5f2403d5080c40f9090940b928050051'}});
const t119ExplicitObserver=true;
const t121ExplicitForward=true;
let t121ForwardEnabled=false,t121SetTagFn=null,t121ByteValues=null,t121Attempts=0,t121Eligible=0,t121Skipped=0,t121Errors=0,t121LogCount=0,t121SummaryCount=0,t119TagKnown=0,t119TagMissing=0;
const t130ExplicitTransport=true;
const t130NativeSpec=Object.freeze({sha256:'226516c02a97b681b6bc82167b0a7eaba969559ae07eea6a391deec8d071fc01',buildId:'b7b02de74db38ce3ebe469c181dac9e5',vptr:0x784f0,deleteTag:{symbol:'_ZN16NativeMetaBuffer9DeleteTagEji',va:0x6c9e0,head:'3f2303d5fd7bbba9fc0b00f9f85f02a9',slot:0x70},d1:{symbol:'_ZN16NativeMetaBufferD1Ev',va:0x63fa0,head:'3f2303d5fd7bbea9f44f01a9fd030091'},reset:{symbol:'_ZN16NativeMetaBuffer5ResetEv',va:0x643d0,head:'3f2303d5ffc301d1fd7b01a9fc6f02a9'},release:{symbol:'_ZN16NativeMetaBuffer16ReleaseReferenceEji',va:0x71850,head:'3f2303d5ff8301d1fd7b02a9f71b00f9'}});
let t130Owned=null,t130LifecycleHooks=[],t130LifecycleReady=false,t130LifecycleActive=0,t130HealthSet=null,t130DeleteTagFn=null,t130Healthy=false,t130Generation=0,t130Errors=0,t130ErrorLogged=false,t130Deletes=0,t130DeleteMissing=0,t130Cleanups=0,t130Writes=0,t130SummaryCount=0,t130ContinuousEventSent=false;
let t119Enabled=false,t119HookOem=null,t119Published=null,t119Core=null,t119GetSlot=null,t119GetTag=null,t119GetMeta=null,t119TlsDescriptor=null,t119TlsResolver=null,t119ReadTp=null,t119TpThunk=null;
let t119BaselineOemProof=null;
let t119InputExamined=0,t119InputPublished=0,t119PublishLogs=0,t119OemExamined=0,t119OemEligible=0,t119OrdinarySkips=0,t119Pairs=0,t119Misses=0,t119Unstable=0,t119Errors=0,t119InputActive=0,t119OemActive=0,t119Generation=0,t119LogCount=0,t119ReasonLogs=0,t119SummaryCount=0,t119Cap=null,t119EmptyString=null;
function t119Pointer(p,alignment){return !!p&&!p.isNull()&&p.and(ptr(alignment-1)).isNull();}
function t119Add(p,offset,alignment){
 if(!t119Pointer(p,8))throw Error('T119 base pointer');const out=p.add(offset);
 if(!out.sub(offset).equals(p)||!t119Pointer(out,alignment))throw Error('T119 field pointer');return out;
}
function t119CoreRx(p,module){
 if(!t119Pointer(p,4)||Memory.queryProtection(p)!=='r-x')return false;
 const owner=Process.findModuleByAddress(p);return !!owner&&owner.base.equals(module.base)&&owner.path===module.path;
}
function t119GuardCore(module,spec){
 const p=privateFactoryGuard(module,spec);if(Memory.queryProtection(p)!=='r-x')throw Error('T119 core API is not RX '+spec.va.toString(16));return p;
}
function t119RefAggregate(object){return (object.add(0x180).readU32()+object.add(0x1a0).readU32()+object.add(0x1a4).readU32())>>>0;}
function t119NativeObject(object){
 if(!t119Pointer(object,8)||!t104MetadataModule)return null;
 if(t104ResolveGetTag(object,t104MetadataModule)!==t104NativeGetTag)return null;
 const uid=object.add(0x19c).readU32(),category=object.add(0x28).readU32(),refs=t119RefAggregate(object);
 if((uid&0x80000000)===0||refs<=0)return null;
 return {address:object.toString(),uid,category,refs};
}
function t119MapKey(address,uid){return address+'|'+String(uid>>>0);}
function t119InvalidateAddress(address){
 if(!t119Published)return;const prefix=address+'|';for(const key of t119Published.keys())if(key.startsWith(prefix))t119Published.delete(key);
}
function t130Health(value,reason){
 const next=!!value;t130Healthy=next;
 if(t130HealthSet){try{if(t130HealthSet(next?1:0)!==1){t130Healthy=false;throw Error('C health setter rejected');}}catch(_){t130Healthy=false;}}
 if(!t130Healthy&&t119Published)t119Published.clear();
 if(m10rBridgeReady&&!t130Healthy){m10rBridgeReady=false;send({event:'m10r-awb-bridge-down',pid:Process.id});}
 if(!next&&!t130ErrorLogged&&reason){t130ErrorLogged=true;try{send({event:'awb-transport-health-t130',result:JSON.stringify({on:0,reason:String(reason).slice(0,72)})});}catch(_){}}
 return t130Healthy;
}
function t130Fail(reason){t130Errors++;t130Health(false,reason);t121ForwardEnabled=false;t123WriterEnabled=false;}
function t130ModuleRow(object){return t104ReadTag(object,t104Identity.moduleRaw,1,t104MetadataModule);}
function t130ValidModule(row){return !!row&&row.s===0&&row.g===t104Identity.moduleRaw&&row.t===1&&row.c===1&&Number.isInteger(row.v);}
function t130ValidLegend(row){return !!row&&row.s===0&&row.g===t104Identity.legendRaw&&row.t===0&&row.c===1&&Number.isInteger(row.v)&&row.v>=0&&row.v<=255;}
function t130OwnedFor(identity){
 if(!identity||!t130Owned)return null;const row=t130Owned.get(identity.address);if(!row)return null;
 if(row.uid!==(identity.uid>>>0)){t130Owned.delete(identity.address);return null;}return {address:identity.address,uid:row.uid,style:row.style,generation:row.generation};
}
function t130OwnedStill(row){if(!row||!t130Owned)return false;const current=t130Owned.get(row.address);return !!current&&current.uid===row.uid&&current.style===row.style&&current.generation===row.generation;}
function t130Remember(identity,style){
 if(!t130Healthy||!identity||identity.refs<=0||identity.category!==0||![1,2,3].includes(style)||!t130Owned)return false;
 const old=t130Owned.get(identity.address);if(old&&old.uid===(identity.uid>>>0)&&old.style===style)return true;
 if(!old&&t130Owned.size>=8192){t130Fail('owned-map-cap');return false;}
 t130Owned.set(identity.address,{uid:identity.uid>>>0,style,generation:++t130Generation});t130Writes++;return true;
}
function t130ClearAddress(address){if(t119Published)t119InvalidateAddress(address);if(t130Owned)t130Owned.delete(address);}
function t130NativeIdentity(object){
 const row=t122NativeSnapshot(object);if(!row||(row.uid&0x80000000)===0||row.uid===0xffffffff)return null;return row;
}
function t130ModuleStable(object,identity,expected){
 const after=t130NativeIdentity(object),module=t130ModuleRow(object);
 return !!after&&after.address===identity.address&&after.uid===identity.uid&&after.category===identity.category&&after.refs>0&&t130ValidModule(module)&&module.v===expected;
}
function t130CleanOwned(object,identity,moduleBefore,hints,reason){
 if(!t130Healthy||!identity||identity.refs<=0)return false;
 let own=t130OwnedFor(identity);const validHints=[];
 if(own)validHints.push(own);
 for(const hint of hints||[]){
  const captured=!!hint&&typeof hint.address==='string'&&Number.isInteger(hint.uid)&&hint.uid!==0xffffffff&&(hint.uid&0x80000000)!==0&&Number.isInteger(hint.generation)&&hint.generation>0&&hint.style>=1&&hint.style<=3;
  if(captured&&(hint.address!==identity.address||t130OwnedStill(hint))&&!validHints.some(x=>x.address===hint.address&&x.uid===hint.uid&&x.style===hint.style&&x.generation===hint.generation))validHints.push(hint);
 }
 if(!validHints.length)return true;
 if(identity.category!==0){if(own&&own.uid===identity.uid)t130Owned.delete(identity.address);return true;}
 if(!t130ValidModule(moduleBefore)){t130Fail('cleanup-module-before');return false;}
 let before;try{before=t104ReadTag(object,t104Identity.legendRaw,0,t104MetadataModule);}catch(_){t130Fail('cleanup-tag-before');return false;}
 if(before.s===6&&before.g===null&&before.t===null&&before.c===null&&before.v===null){if(own&&own.uid===identity.uid)t130Owned.delete(identity.address);return true;}
 if(!t130ValidLegend(before)){t130Fail('cleanup-tag-shape');return false;}
 if(!validHints.some(x=>x.style===before.v)){
  if(own&&own.uid===identity.uid)t130Owned.delete(identity.address);return true;
 }
 if(!t130DeleteTagFn){t130Fail('delete-api-unavailable');return false;}
 let rv;try{rv=t130DeleteTagFn(object,t104Identity.legendRaw,1);}catch(_){t130Fail('delete-exception');return false;}
 let after;try{after=t104ReadTag(object,t104Identity.legendRaw,0,t104MetadataModule);}catch(_){after=t104Empty('e');}
 const stable=t130ModuleStable(object,identity,moduleBefore.v),afterId=t130NativeIdentity(object);
 const absent=after.s===6&&after.g===null&&after.t===null&&after.c===null&&after.v===null;
 if((rv!==0&&rv!==6)||!absent||!stable||!afterId||afterId.address!==identity.address||afterId.uid!==identity.uid||afterId.category!==identity.category){t130Fail('delete-readback');return false;}
 if(own&&own.uid===identity.uid)t130Owned.delete(identity.address);t130Deletes++;t130Cleanups++;
 return true;
}
function t130InstallLifecycle(){
 if(!t130ExplicitTransport||!t104MetadataModule||!t104NativeGetTag)throw Error('T130 metadata helpers unavailable');
 const module=t104MetadataModule,deleteSpec=t130NativeSpec.deleteTag;
 if(privateFactoryId(module)!==t130NativeSpec.buildId)throw Error('T130 metadata Build ID');
 function guard(spec){const address=module.getExportByName(spec.symbol);if(!address.equals(module.base.add(spec.va))||Memory.queryProtection(address)!=='r-x'||privateFactoryHex(address,16)!==spec.head)throw Error('T130 API guard '+spec.symbol);return address;}
 const deleteAddress=guard(deleteSpec),deleteSlot=module.base.add(t130NativeSpec.vptr+deleteSpec.slot).readPointer();
 const slotAddress=module.base.add(t130NativeSpec.vptr+deleteSpec.slot),slotProtection=Memory.queryProtection(slotAddress);if(!t119Pointer(slotAddress,8)||!slotProtection||slotProtection.indexOf('r')<0||!deleteSlot.equals(deleteAddress)||!t119CoreRx(deleteSlot,module))throw Error('T130 DeleteTag vtable slot');
 const setAddress=t104GuardApi(module,t104Spec.nativeSetTag),setSlot=module.base.add(t104Spec.nativeVptr+t104Spec.nativeSetTag.slot).readPointer();if(!setSlot.equals(setAddress))throw Error('T130 SetTag vtable slot');
 const specs=[['d1',t130NativeSpec.d1],['reset',t130NativeSpec.reset],['release',t130NativeSpec.release]].map(([kind,spec])=>[kind,guard(spec)]);
 t130DeleteTagFn=new NativeFunction(deleteSlot,'int',['pointer','uint','int']);t130Owned=new Map();t130Generation=t130Errors=t130Deletes=t130DeleteMissing=t130Cleanups=t130Writes=t130SummaryCount=0;t130ErrorLogged=false;t130LifecycleActive=0;t130LifecycleReady=false;t130ContinuousEventSent=false;
 const hooks=[];
 try{
  for(const [kind,address] of specs)hooks.push(Interceptor.attach(address,{
   onEnter(args){
    this.t130LifeBusy=false;this.t130Release=null;if(!t130LifecycleReady)return;t130LifecycleActive++;this.t130LifeBusy=true;
    try{const object=args[0];if(!t119Pointer(object,8))return;const addressKey=object.toString();
     if(kind==='d1'||kind==='reset'){t130ClearAddress(addressKey);return;}
     const identity=t130NativeIdentity(object);if(!identity||identity.refs<=0)return;const key=t119MapKey(identity.address,identity.uid),row=t119Published&&t119Published.get(key);
     if(row&&row.address===identity.address&&row.uid===identity.uid)this.t130Release={key,generation:row.generation};
    }catch(_){if(kind==='release')this.t130Release=null;}
   },
   onLeave(retval){
    try{if(kind==='release'&&this.t130Release&&retval.toUInt32()===0){const current=t119Published&&t119Published.get(this.t130Release.key);if(current&&current.generation===this.t130Release.generation)t119Published.delete(this.t130Release.key);}}
    catch(_){this.t130Release=null;}
    finally{this.t130Release=null;if(this.t130LifeBusy){this.t130LifeBusy=false;t130LifecycleActive--;}}
   }
  }));
  Interceptor.flush();t130LifecycleHooks=hooks;t130LifecycleReady=true;return true;
 }catch(error){t130LifecycleReady=false;for(const hook of hooks)hook.detach();if(hooks.length)Interceptor.flush();t130LifecycleHooks=[];t130Fail('lifecycle-install');throw error;}
}
async function t130StopLifecycle(){
 t130LifecycleReady=false;t130Health(false,'stop');
 for(let i=0;t130LifecycleActive&&i<100;i++)await new Promise(resolve=>setTimeout(resolve,10));
 if(t130LifecycleActive)throw Error('T130 lifecycle callbacks active '+t130LifecycleActive);
 for(const hook of t130LifecycleHooks)hook.detach();if(t130LifecycleHooks.length)Interceptor.flush();t130LifecycleHooks=[];
 if(t119Published)t119Published.clear();if(t130Owned)t130Owned.clear();
}
function t130Summary(){
 if(!t130LifecycleHooks.length||t130SummaryCount>=4)return;
 const result=JSON.stringify({h:t130Healthy?1:0,p:t119InputPublished,c:t122CopyQualified,w:t130Writes,d:t130Deletes,e:t130Errors,a:t130LifecycleActive,m:t119Published?t119Published.size:0,o:t130Owned?t130Owned.size:0});
 if(result.length<=200){try{send({event:'awb-transport-summary-t130',result});t130SummaryCount++;}catch(_){t130Errors++;}}
}
function t130ContinuousProbe(){
 if(t130ContinuousEventSent||!t130Healthy||!liveCounter)return;
 const p=t119InputPublished,c=t122CopyQualified,f=liveCounter(0,2),r=liveCounter(0,3);
 if(p<=1024||c<=1024||f<=1024||r<=1024)return;
 const result=JSON.stringify({h:1,p,c,f,r,si:t121Attempts,ci:t123Attempts,d:t130Deletes,e:t130Errors,m:t119Published?t119Published.size:0,o:t130Owned?t130Owned.size:0});
 if(result.length>200)return;
 try{send({event:'awb-transport-continuous-t130',result});t130ContinuousEventSent=true;}catch(_){}
}
function t119Emit(event,fields){
 if(t119LogCount>=98)return;const result=JSON.stringify(fields);if(result.length>200){t119Errors++;return;}
 try{send({event,result});t119LogCount++;}catch(_){t119Errors++;}
}
function t119Refuse(reason,context){
 t119Misses++;if(t119ReasonLogs>=24)return;t119ReasonLogs++;
 t119Emit('awb-object-slot-reason',{n:context&&context.pairSeq||0,q:context&&context.request||'0',r:String(reason).slice(0,48)});
}
function t119Disable(reason){
 const wasEnabled=t119Enabled;t119Enabled=false;t119Cap=reason;if(t119Published)t119Published.clear();t130Fail(reason);
 if(wasEnabled)t119Emit('awb-object-slot-cap',{cap:reason,ie:t119InputExamined,oe:t119OemExamined});
}
function t119WellTypedModule(pair){return !!pair&&pair.m.s===0&&pair.m.g===t104Identity.moduleRaw&&pair.m.t===1&&pair.m.c===1&&Number.isInteger(pair.m.v);}
function t119StrictModule(pair){return t119WellTypedModule(pair)&&pair.m.v===256;}
function t119StrictSourceStyle(pair,a3,a4){
 if(!t119StrictModule(pair)||a3!==1||a4!==1||pair.l.s!==0||pair.l.g!==t104Identity.legendRaw||pair.l.t!==0||pair.l.c!==1||![1,2,3].includes(pair.l.v))return null;return pair.l.v;
}
function t121SourceStyle(pair,a3,a4){
 if(!t119StrictModule(pair)||a3!==1||a4!==1||pair.l.s!==0||pair.l.g!==t104Identity.legendRaw||pair.l.t!==0||pair.l.c!==1||![1,2,3].includes(pair.l.v))return null;
 return pair.l.v;
}
function t121Log(context,output,style,rv,before,after){
 if(t121LogCount>=24)return;
 try{
  const result=JSON.stringify([context.seq,output.toString(),style,rv,[before.l.s,before.l.v],after?[after.l.s,after.l.v]:null]);
  if(result.length>200){t121Errors++;t121ForwardEnabled=false;return;}
  send({event:'awb-input-forward-t121',result});t121LogCount++;
 }catch(_){t121Errors++;t121ForwardEnabled=false;}
}
function t121Forward(context,retval,module){
 try{
  if(!t130Healthy||!t119Enabled||!t121ForwardEnabled||!context)return;
  const style=t121SourceStyle(context.source,context.a3,context.a4);if(style===null)return;
  if(!retval||retval.isNull()||!retval.and(ptr(7)).isNull())return;
  const vptr=retval.readPointer();
  if(!vptr.equals(module.base.add(t104Spec.nativeVptr))||!vptr.add(t104Spec.nativeSetTag.slot).readPointer().equals(module.base.add(t104Spec.nativeSetTag.va)))return;
  const identityBefore=t130NativeIdentity(retval);if(!identityBefore||identityBefore.refs<=0)return;
  const before=t104ReadPair(retval,module);
  if(before.m.s!==0||before.m.g!==t104Identity.moduleRaw||before.m.t!==1||before.m.c!==1||before.m.v!==256)return;
  t121Eligible++;
  if(before.l.s===1){t121Skipped++;return;}
  if(before.l.s===0&&before.l.g===t104Identity.legendRaw&&before.l.t===0&&before.l.c===1&&before.l.v===style){t121Skipped++;return;}
  const missing=before.l.s===6&&before.l.g===null&&before.l.t===null&&before.l.c===null&&before.l.v===null;
  const different=before.l.s===0&&before.l.g===t104Identity.legendRaw&&before.l.t===0&&before.l.c===1&&Number.isInteger(before.l.v)&&before.l.v>=0&&before.l.v<=255&&before.l.v!==style;
  if(!missing&&!different){t121Skipped++;return;}
  const data=t121ByteValues[style-1];if(!data){t121Errors++;t130Fail('input-setter-unavailable');t121ForwardEnabled=false;return;}
  t121Attempts++;let rv;
  try{rv=t121SetTagFn(retval,t104Identity.legendRaw,data,1,0,-1);}
  catch(_){t121Errors++;t121Log(context,retval,style,'e',before,null);t130Fail('input-set-exception');t121ForwardEnabled=false;return;}
  let after;
  try{after=t104ReadPair(retval,module);}
  catch(_){t121Errors++;t121Log(context,retval,style,rv,before,null);t130Fail('input-readback-exception');t121ForwardEnabled=false;return;}
  t121Log(context,retval,style,rv,before,after);
  const identityAfter=t130NativeIdentity(retval);if(rv!==0||after.m.s!==0||after.m.g!==t104Identity.moduleRaw||after.m.t!==1||after.m.c!==1||after.m.v!==256||after.l.s!==0||after.l.g!==t104Identity.legendRaw||after.l.t!==0||after.l.c!==1||after.l.v!==style||!identityAfter||identityAfter.address!==identityBefore.address||identityAfter.uid!==identityBefore.uid||identityAfter.refs<=0){t121Errors++;t130Fail('input-set-readback');t121ForwardEnabled=false;}else t130Remember(identityAfter,style);
 }catch(_){t121Errors++;t130Fail('input-forward-exception');t121ForwardEnabled=false;}
}
function t121Summary(){
 if(!t121ExplicitForward||!t119HookOem||t121SummaryCount>=4)return;
 const result=JSON.stringify({eligible:t121Eligible,attempts:t121Attempts,skipped:t121Skipped,errors:t121Errors,enabled:t121ForwardEnabled,logs:t121LogCount});
 if(result.length<=200){try{send({event:'awb-input-forward-t121-summary',result});t121SummaryCount++;}catch(_){t121Errors++;}}
}

const t122ExplicitCopy=true;
let t123WriterEnabled=false,t123WriterDepth=0,t123Evaluated=0,t123Attempts=0,t123Success=0,t123Already3=0,t123Missing=0,t123Different=0,t123Unsupported=0,t123CategorySkipped=0,t123Errors=0,t123Logs=0,t123SummaryCount=0,t123SummaryCap=null;
let t122CopyHooks=[],t122CopyEnabled=false,t122CopySeen=0,t122CopyQualified=0,t122CopyActive=0,t122CopyErrors=0,t122CopySummaryCount=0,t122CopyLogCount=0,t122CopySeq=0,t122CopyCap=null,t122CopyCapPending=false;
function t122NativeSnapshot(object){
 if(!t119Pointer(object,8)||!t104MetadataModule||t104ResolveGetTag(object,t104MetadataModule)!==t104NativeGetTag)return null;
 return {address:object.toString(),uid:object.add(0x19c).readU32(),category:object.add(0x28).readU32(),refs:t119RefAggregate(object)};
}
function t123ReadRow(row,raw,type){
 return !!row&&row.s===0&&row.g===raw&&row.t===type&&row.c===1&&Number.isInteger(row.v)&&(type!==0||(row.v>=0&&row.v<=255));
}
function t123StopWriter(reason){t123WriterEnabled=false;if(!t123SummaryCap)t123SummaryCap=reason;}
function t123MaybeForwardLegend(call,destination,destinationSnapshot){
 if(!t130Healthy||!t123WriterEnabled||!t119Enabled)return false;
 if(destinationSnapshot.category!==0){t123CategorySkipped++;return false;}
 if(!Number.isInteger(call.sourceStyle)||![1,2,3].includes(call.sourceStyle)){t123Unsupported++;return false;}
 t123Evaluated++;
 let before,rv=null,after=null,afterModule=null,sourceStable=false,destinationStable=false,success=false,why='unsupported';
 try{before=t104ReadTag(destination,t104Identity.legendRaw,0,t104MetadataModule);}catch(_){t123Errors++;t123StopWriter('before-read');t130Fail('copy-tag-read');return false;}
 const missing=before.s===6&&before.g===null&&before.t===null&&before.c===null&&before.v===null;
 const different=t123ReadRow(before,t104Identity.legendRaw,0)&&before.v!==call.sourceStyle;
 if(t123ReadRow(before,t104Identity.legendRaw,0)&&before.v===call.sourceStyle){t123Already3++;return false;}
 if(missing)t123Missing++;else if(different)t123Different++;
 if(!missing&&!different){t123Unsupported++;if(before.s===1||before.s==='e'){t123StopWriter('before-read');t130Fail('copy-tag-read');}return false;}
 if(!t121SetTagFn||!t121ByteValues||!t121ByteValues[call.sourceStyle-1]){t123Errors++;t123StopWriter('setter-unavailable');t130Fail('copy-setter-unavailable');return false;}
 t123Attempts++;why='setter';t123WriterDepth++;
 try{rv=t121SetTagFn(destination,t104Identity.legendRaw,t121ByteValues[call.sourceStyle-1],1,0,-1);}
 catch(_){t123Errors++;why='setter-exception';t130Fail('copy-setter-exception');}
 finally{t123WriterDepth--;}
 try{after=t104ReadTag(destination,t104Identity.legendRaw,0,t104MetadataModule);afterModule=t104ReadTag(destination,t104Identity.moduleRaw,1,t104MetadataModule);}
 catch(_){t123Errors++;why='readback-exception';t130Fail('copy-readback-exception');}
 try{
  const sourceAfter=t130NativeIdentity(call.source),sourceRow=t119Published&&t119Published.get(t119MapKey(call.sourceAddress,call.sourceUid));
  let sourceModule=null;if(sourceAfter&&sourceAfter.address===call.sourceAddress&&sourceAfter.uid===call.sourceUid&&sourceAfter.refs>0&&sourceRow&&sourceRow.generation===call.sourceGeneration&&sourceRow.uid===call.sourceUid&&sourceRow.style===call.sourceStyle&&sourceRow.module===256)sourceModule=t130ModuleRow(call.source);
  sourceStable=!!sourceModule&&t130ValidModule(sourceModule)&&sourceModule.v===256;
  const destinationAfter=t130NativeIdentity(destination);
  destinationStable=!!destinationAfter&&destinationAfter.address===destinationSnapshot.address&&destinationAfter.uid===destinationSnapshot.uid&&destinationAfter.category===0&&destinationAfter.refs>0&&t123ReadRow(afterModule,t104Identity.moduleRaw,1)&&afterModule.v===256;
  success=rv===0&&t123ReadRow(after,t104Identity.legendRaw,0)&&after.v===call.sourceStyle&&sourceStable&&destinationStable;
  if(success){t123Success++;why='readback-ok';if(!t130Remember(destinationAfter,call.sourceStyle)){success=false;why='owner-record';}}
 }catch(_){t123Errors++;why='identity-readback';t130Fail('copy-identity-readback');}
 if(!success){t123Errors++;t123StopWriter(why);t130Fail('copy-readback-failed');}
 t123Log(call,destinationSnapshot,before,rv,after,success,why);return success;
}
function t123Log(call,destination,before,rv,after,success,why){
 if(t123Logs>=24)return;
 try{const result=JSON.stringify([call.copySeq,call.sourceGeneration,destination.address,destination.uid,destination.category,call.sourceStyle,[before&&before.s,before&&before.v],rv,after&&[after.s,after.v],success?1:0,why]);if(result.length>200){t123Errors++;return;}send({event:'awb-copy-destination-forward-t123',result});t123Logs++;}
 catch(_){t123Errors++;}
}

function t122CopyEnter(args){
 this.t122Copy=null;if(t123WriterDepth>0||!t122CopyEnabled||!t119Enabled||!t130Healthy||!t104MetadataModule)return;
 t122CopySeen++;t122CopyActive++;const frame={active:true,qualified:false};this.t122Copy=frame;
 try{
  const destination=args[0],source=args[1];if(!t119Pointer(destination,8)){frame.reason='destination-pointer';return;}
  frame.destination=destination;frame.destinationAddress=destination.toString();frame.destinationSnapshot=t122NativeSnapshot(destination);
  if(!frame.destinationSnapshot)return;
  frame.destinationOwned=t130OwnedFor(frame.destinationSnapshot);
  if(!t119Pointer(source,8)){frame.reason='source-pointer';return;}
  frame.source=source;frame.sourceAddress=source.toString();
  if(frame.sourceAddress===frame.destinationAddress){frame.selfCopy=true;return;}
  frame.nonSelfCopy=true;
  frame.sourceSnapshot=t122NativeSnapshot(source);if(frame.sourceSnapshot)frame.sourceOwned=t130OwnedFor(frame.sourceSnapshot);
  const identity=frame.sourceSnapshot;
  if(identity&&identity.refs>0){
   const key=t119MapKey(identity.address,identity.uid),saved=t119Published&&t119Published.get(key);
   if(saved&&saved.uid===identity.uid&&saved.address===identity.address&&saved.module===256&&[1,2,3].includes(saved.style)){
    const sourceModule=t130ModuleRow(source),current=t119Published&&t119Published.get(key);
    if(t130ValidModule(sourceModule)&&sourceModule.v===256&&current&&current.generation===saved.generation&&current.style===saved.style&&current.module===256){
     frame.qualified=true;frame.copySeq=++t122CopySeq;frame.sourceUid=identity.uid;frame.sourceGeneration=saved.generation;frame.sourceStyle=saved.style;
    }
   }
  }
  frame.caller=this.returnAddress?this.returnAddress.toString():null;
  frame.flags=[args[2].toUInt32(),args[3].toInt32(),args[4].toInt32()];
  if(frame.qualified)t122CopyQualified++;
 }catch(_){t122CopyErrors++;frame.reason='copy-enter';t130Fail('copy-enter');}
}
function t122CopyLeave(retval){
 const call=this.t122Copy;if(!call)return;
 let ret=null,destinationSnapshot=null,destinationNative=0,destinationUid=null,destinationCategory=null,destinationRefs=null,destinationGeneration=0,published=false,reason=call.reason||null;
 try{
  if(call.selfCopy){reason='self-copy';return;}
  ret=retval.toInt32();
  destinationSnapshot=t130NativeIdentity(call.destination);destinationNative=destinationSnapshot?1:0;
  const entry=call.destinationSnapshot;
  if(!destinationSnapshot||!entry||destinationSnapshot.address!==call.destinationAddress||destinationSnapshot.uid!==entry.uid||destinationSnapshot.category!==entry.category||destinationSnapshot.refs<=0){if(call.sourceOwned||call.destinationOwned)t130Fail('copy-destination-identity');reason='destination-identity';return;}
  if(ret!==0){if(call.sourceOwned||call.destinationOwned)t130Fail('copy-ret-owned');reason='copy-ret';return;}
  if(!t130Healthy)return;
  if(call.nonSelfCopy&&call.destinationAddress&&t119Published)t119InvalidateAddress(call.destinationAddress);
  destinationUid=destinationSnapshot.uid;destinationCategory=destinationSnapshot.category;destinationRefs=destinationSnapshot.refs;
  const moduleBefore=t130ModuleRow(call.destination);
  if(!t130ValidModule(moduleBefore)){if(call.sourceOwned||call.destinationOwned)t130Fail('copy-module-read');reason='module-read';return;}
  const sourceSnapshot=call.source?t130NativeIdentity(call.source):null;
  const sourceKey=sourceSnapshot?t119MapKey(sourceSnapshot.address,sourceSnapshot.uid):null;
  const sourceRow=sourceKey&&t119Published&&t119Published.get(sourceKey);
  let sourceStable=!!call.qualified&&!!sourceSnapshot&&sourceSnapshot.address===call.sourceAddress&&sourceSnapshot.uid===call.sourceUid&&sourceSnapshot.refs>0&&!!sourceRow&&sourceRow.generation===call.sourceGeneration&&sourceRow.uid===call.sourceUid&&sourceRow.style===call.sourceStyle&&sourceRow.module===256;
  if(sourceStable){const now=t130ModuleRow(call.source);sourceStable=t130ValidModule(now)&&now.v===256;}
  const destinationNow=t130NativeIdentity(call.destination),moduleNow=t130ModuleRow(call.destination);
  if(!destinationNow||destinationNow.address!==destinationSnapshot.address||destinationNow.uid!==destinationSnapshot.uid||destinationNow.category!==destinationSnapshot.category||destinationNow.refs<=0||!t130ValidModule(moduleNow)||moduleNow.v!==moduleBefore.v){if(call.sourceOwned||call.destinationOwned)t130Fail('copy-unstable-destination');reason='destination-unstable';return;}
  if(sourceStable&&moduleBefore.v===256){
   call.sourceStyle=sourceRow.style;
   const forwarded=t123MaybeForwardLegend(call,call.destination,destinationSnapshot);
   if(!t130Healthy)return;
   const destLegend=t104ReadTag(call.destination,t104Identity.legendRaw,0,t104MetadataModule);
   if(t130ValidLegend(destLegend)&&destLegend.v===call.sourceStyle&&call.sourceOwned&&call.sourceOwned.style===call.sourceStyle&&t130OwnedStill(call.sourceOwned))t130Remember(destinationSnapshot,call.sourceStyle);
   if(t119Published&&t119Published.size>=2048){t130Fail('active-map-cap');reason='active-map-cap';return;}
   destinationGeneration=++t119Generation;t119Published.set(t119MapKey(destinationSnapshot.address,destinationSnapshot.uid),{address:destinationSnapshot.address,uid:destinationSnapshot.uid,category:destinationSnapshot.category,style:call.sourceStyle,module:256,refs:destinationSnapshot.refs,generation:destinationGeneration});published=true;reason=forwarded?'forwarded':'source-published';
  }else{
   t130CleanOwned(call.destination,destinationSnapshot,moduleBefore,[call.destinationOwned,call.sourceOwned],'copy-unmarked');reason='unmarked-cleanup';
  }
  if(call.qualified||call.sourceOwned||call.destinationOwned)t122Log(call,ret,destinationNative,destinationUid,destinationCategory,destinationRefs,destinationGeneration,published,reason);
 }catch(_){t122CopyErrors++;if(call.sourceOwned||call.destinationOwned)t130Fail('copy-leave');reason='copy-leave';}
 finally{this.t122Copy=null;t122CopyActive--;}
}

function t122Log(call,ret,destinationNative,destinationUid,destinationCategory,destinationRefs,destinationGeneration,published,reason){
 if(t122CopyLogCount>=24)return;
 try{
  const src=JSON.stringify([call.copySeq,call.caller,call.sourceAddress,call.sourceUid,call.sourceGeneration,call.flags,call.sourceStyle,reason]);
  const dst=JSON.stringify([call.copySeq,call.sourceAddress,call.destinationAddress,call.sourceUid,destinationUid,call.sourceGeneration,destinationGeneration,destinationNative,destinationCategory,destinationRefs,ret,published?1:0,reason]);
  if(src.length>200||dst.length>200){t122CopyErrors++;return;}
  send({event:'awb-copy-source-t122',result:src});send({event:'awb-copy-destination-t122',result:dst});t122CopyLogCount++;
 }catch(_){t122CopyErrors++;}
}
function t122Install(){
 if(!t122ExplicitCopy||!t119Enabled||!t104Hook||!t104Enabled||!t104MetadataModule)return false;
 let hook=null;
 try{
  const spec=t104Spec.nativeCopy,address=t104MetadataModule.getExportByName(spec.symbol);
  if(!address.equals(t104MetadataModule.base.add(spec.va))||Memory.queryProtection(address)!=='r-x'||privateFactoryHex(address,16)!==spec.head)throw Error('Native Copy API identity');
  const slot=t104MetadataModule.base.add(t104Spec.nativeVptr+spec.slot).readPointer();if(!slot.equals(address))throw Error('Native Copy vtable slot identity');
  t123WriterEnabled=false;t123WriterDepth=0;t123Evaluated=t123Attempts=t123Success=t123Already3=t123Missing=t123Different=t123Unsupported=t123CategorySkipped=t123Errors=t123Logs=t123SummaryCount=0;t123SummaryCap=null;t122CopySeen=t122CopyQualified=t122CopyActive=t122CopyErrors=t122CopySummaryCount=t122CopyLogCount=t122CopySeq=0;t122CopyCap=null;t122CopyCapPending=false;
  hook=Interceptor.attach(address,{onEnter(args){t122CopyEnter.call(this,args);},onLeave(retval){t122CopyLeave.call(this,retval);}});
  Interceptor.flush();t122CopyHooks=[hook];t123WriterEnabled=t122ExplicitCopy&&t121ForwardEnabled&&t121SetTagFn!==null&&t121ByteValues!==null;t122CopyEnabled=true;
  send({event:'awb-copy-marker-ready-t122',result:'{"native":true,"functionalCap":false,"logCap":24}'});return true;
 }catch(error){
  t123StopWriter('install-failed');t122CopyEnabled=false;if(hook)hook.detach();if(hook)Interceptor.flush();t122CopyHooks=[];
  send({event:'awb-copy-marker-rejected-t122',result:JSON.stringify({reason:String(error).slice(0,120)})});return false;
 }
}
function t123Summary(){
 if(!t122CopyHooks.length||t123SummaryCount>=4)return;
 const result=JSON.stringify([t123Evaluated,t123Already3,t123Missing,t123Different,t123Attempts,t123Unsupported,t123CategorySkipped,t123Errors,t123Success,t123WriterEnabled?1:0,t123SummaryCap]);
 if(result.length<=200){try{send({event:'awb-copy-destination-summary-t123',result});t123SummaryCount++;}catch(_){t123Errors++;}}
}

function t122Summary(){
 if(!t122CopyHooks.length||t122CopySummaryCount>=4)return;
 const result=JSON.stringify({seen:t122CopySeen,qualified:t122CopyQualified,active:t122CopyActive,errors:t122CopyErrors,logs:t122CopyLogCount,cap:t122CopyCap});
 if(result.length<=200){try{send({event:'awb-copy-marker-summary-t122',result});t122CopySummaryCount++;}catch(_){t122CopyErrors++;}}
}
async function t122Stop(){
 t123StopWriter('stop');t122CopyEnabled=false;await t119Stop();
 for(let i=0;t122CopyActive&&i<100;i++)await new Promise(resolve=>setTimeout(resolve,10));
 if(t122CopyActive)throw Error('T122 Copy observer active '+t122CopyActive);
 for(const hook of t122CopyHooks)hook.detach();if(t122CopyHooks.length)Interceptor.flush();t122CopyHooks=[];
}

function t119InputEnter(args,sourceRead){
 this.t119=null;if(!t119Enabled||!t130Healthy)return;
 t119InputActive++;const seq=++t119InputExamined;
 try{const input=args[1],source=sourceRead||t104ReadPair(input,t104MetadataModule);this.t119={seq,input:input.toString(),a3:args[3].toInt32(),a4:args[4].toInt32(),source,active:true};}
 catch(_){t119Errors++;this.t119={seq,source:null,active:true};t119Refuse('input-read',null);}
}
function t119InputLeave(retval){
 const context=this.t119;if(context)t121Forward.call(this,context,retval,t104MetadataModule);if(!context)return;
 try{
  if(!t119Enabled||!t130Healthy)return;
  context.outputAddress=retval&&!retval.isNull()?retval.toString():null;
  if(context.outputAddress)t119InvalidateAddress(context.outputAddress);
  const object=t119NativeObject(retval);if(!object){t119Refuse('output-object',null);return;}
  const output=t104ReadPair(retval,t104MetadataModule),identity=t130NativeIdentity(retval),owned=t130OwnedFor(identity);
  if(!identity||identity.refs<=0)return;
  const style=t119StrictSourceStyle(context.source,context.a3,context.a4);
  if(style===null||!t119StrictModule(output)){
   if(owned)t130CleanOwned(retval,identity,output.m,[owned],'input-unclassified');
   if(t119WellTypedModule(context.source)&&context.source.m.v!==256)t119OrdinarySkips++;
   else t119Refuse(style===null?'source-not-byte-style':'output-module',null);
   return;
  }
  if(!t119Published)throw Error('T119 map not initialized');
  if(t119Published.size>=2048){t119Disable('active-map-cap');return;}
  const row={address:identity.address,uid:identity.uid,category:identity.category,style,module:256,refs:identity.refs,generation:++t119Generation};
  t119Published.set(t119MapKey(row.address,row.uid),row);t119InputPublished++;
  if(t119PublishLogs<24){t119Emit('awb-object-publication',{n:context.seq,a:row.address,u:row.uid,c:row.category,r:row.refs,s:row.style,m:row.module,g:row.generation});t119PublishLogs++;}
 }catch(_){t119Errors++;t119Refuse('input-exception',null);if(context.outputAddress)t119InvalidateAddress(context.outputAddress);t130Fail('input-publication');}
 finally{this.t119=null;t119InputActive--;}
}

function t119TlsRequest(){
 const tp=t119ReadTp(),offset=t119TlsResolver(t119TlsDescriptor),address=tp.add(offset);
 if(!t119Pointer(address,8))throw Error('T119 TLS slot alignment');return address.readU64().toString();
}
function t119CallCore(target,result,args){return new NativeFunction(target,result,args);}
function t119OEMEnter(args){
 this.t119oem=null;if(!t119Enabled)return;
 if(t119OemEligible>=24)return;
 t119OemActive++;const examined=++t119OemExamined;
 try{
  const cmi=args[0],stats=args[1];if(!t119Pointer(cmi,8)||!t119Pointer(stats,8))throw Error('OEM arguments');
  const camera=t119Add(stats,0x35c,4).readU32(),requestValue=t119Add(stats,8,8).readU64(),request=requestValue.toString();
  if((camera!==0&&camera!==2&&camera!==3)||request==='0'||t119OemEligible>=24){this.t119oem={active:true,examined,skip:true};return;}
  this.t119oem={active:true,examined,cmi,stats,camera,request,requestValue};
 }catch(_){t119Errors++;t119Refuse('oem-entry',null);this.t119oem={active:true,examined,skip:true};}
}
let t126ControlCount=0,t126ControlErrors=0;
function t119OEMLeave(){
 const context=this.t119oem;if(!context)return;
 try{
  if(!t119Enabled||context.skip)return;
  const tlsBefore=t119TlsRequest();if(tlsBefore!==context.request){t119Refuse('tls-before',context);return;}
  const manager=t119Add(context.cmi,0x73680,8),owner=manager.readPointer();if(!t119Pointer(owner,8))throw Error('CMI owner');
  const ownerVtable=owner.readPointer();if(!t119Pointer(ownerVtable,8))throw Error('owner vtable');
  const ownerCall=ownerVtable.readPointer();if(!t119CoreRx(ownerCall,t119Core))throw Error('owner vtable target');
  const node=t119CallCore(ownerCall,'pointer',['pointer'])(owner);if(!t119Pointer(node,8))throw Error('owner node');
  const nodeSelector=t119Add(node,0x59c4,4).readU32(),pipeline=t119Add(node,0xa70,8).readPointer();if(nodeSelector!==0xffffffff||!t119Pointer(pipeline,8)){t119Refuse('node-selector-pipeline',context);return;}
  const pipelineVtable=pipeline.readPointer();if(!t119Pointer(pipelineVtable,8))throw Error('pipeline vtable');
  const pipelineCall=t119Add(pipelineVtable,0x68,8).readPointer();if(!t119CoreRx(pipelineCall,t119Core))throw Error('pipeline vtable target');
  const pipelineBefore=t119CallCore(pipelineCall,'uint',['pointer'])(pipeline),pipelineCheck=t119CallCore(pipelineCall,'uint',['pointer'])(pipeline);
  if(pipelineBefore!==pipelineCheck){t119Unstable++;t119Refuse('pipeline-before',context);return;}
  const pool=t119Add(node,0xb90,8).readPointer();if(!t119Pointer(pool,8))throw Error('class-1 pool');
  const slot=t119GetSlot(pool,context.requestValue);if(!t119Pointer(slot,8)){t119Refuse('slot-null',context);return;}
  const slotBefore=slot.readU64().toString();if(slotBefore!==context.request){t119Refuse('slot-id-before',context);return;}
  const moduleRaw=t104Identity.moduleRaw>>>0,tagData=t119GetTag(slot,(moduleRaw&0x83ffffff)>>>0,t119EmptyString,0);
  if(tagData.isNull()||!t119Pointer(tagData,4)){t119Refuse('module-control-missing',context);return;}
  if(tagData.readU32()!==256){t119OrdinarySkips++;return;}
  if(t119OemEligible>=24)return;
  context.pairSeq=++t119OemEligible;
  const out=Memory.alloc(Process.pointerSize);out.writePointer(ptr(0));const metaStatus=t119GetMeta(slot,out);
  if(metaStatus!==0){t119Refuse('getmeta-status-'+metaStatus,context);return;}
  const object=out.readPointer(),identity=t119NativeObject(object);if(!identity){t119Refuse('native-object',context);return;}
  const key=t119MapKey(identity.address,identity.uid),saved=t119Published&&t119Published.get(key);
  let legendStatus='error',legendValue=null;try{const legendData=t119GetTag(slot,((t104Identity.legendRaw>>>0)&0x83ffffff)>>>0,t119EmptyString,0);if(legendData.isNull())legendStatus='missing';else{legendValue=legendData.readU8();legendStatus='present';}}catch(_){t119Errors++;}
  let t126Mode=t104Empty('e'),t126Lock=t104Empty('e');try{t126Mode=t104ReadTag(object,0x1000b,0,t104MetadataModule);t126Lock=t104ReadTag(object,0x1000a,0,t104MetadataModule);}catch(_){t126ControlErrors++;}
  const tlsAfter=t119TlsRequest(),slotAfter=slot.readU64().toString(),pipelineAfter=t119CallCore(pipelineCall,'uint',['pointer'])(pipeline);
  const outAgain=Memory.alloc(Process.pointerSize);outAgain.writePointer(ptr(0));const metaAgain=t119GetMeta(slot,outAgain),objectAgain=metaAgain===0?outAgain.readPointer():ptr(0),identityAgain=t119NativeObject(objectAgain);
  if(slotAfter!==context.request||tlsAfter!==context.request||pipelineAfter!==pipelineBefore||!identityAgain||identityAgain.address!==identity.address||identityAgain.uid!==identity.uid||identityAgain.category!==identity.category){t119Unstable++;t119Refuse('unstable',context);return;}
  if(t126ControlCount<24){const result=JSON.stringify([context.pairSeq,context.camera,context.request,[t126Mode.s,t126Mode.g,t126Mode.t,t126Mode.c,t126Mode.v],[t126Lock.s,t126Lock.g,t126Lock.t,t126Lock.c,t126Lock.v]]);if(result.length<=200){try{send({event:'awb-request-controls-t126',result});t126ControlCount++;}catch(_){t126ControlErrors++;}}else t126ControlErrors++;}
  if(legendStatus==='present')t119TagKnown++;else if(legendStatus==='missing')t119TagMissing++;
  const current=t119Published&&t119Published.get(key),hit=!!saved&&!!current&&current.generation===saved.generation;
  if(hit)t119Pairs++;else t119Misses++;
  if(t119LogCount<98){
   t119Emit('awb-object-slot-scope',{pairSeq:context.pairSeq,c:context.camera,ns:nodeSelector,q:context.request,t:tlsAfter,i:slotBefore+'/'+slotAfter,p:pipelineBefore+'/'+pipelineAfter});
   t119Emit('awb-object-slot-object',{pairSeq:context.pairSeq,q:context.request,a:identity.address,u:identity.uid,c:identity.category,l:[legendStatus,legendValue],r:identity.refs+'/'+identityAgain.refs,g:hit?saved.generation:0,s:hit?saved.style:0,h:hit?1:0});
  }
 }catch(error){t119Errors++;t119Refuse(String(error&&error.message||'oem-exception').slice(0,48),context);}
 finally{this.t119oem=null;t119OemActive--;}
}
function t119Summary(){
 if(!t119ExplicitObserver||!t119HookOem||t119SummaryCount>=4)return;
 const fields={ie:t119InputExamined,ip:t119InputPublished,oe:t119OemExamined,op:t119OemEligible,ordinary:t119OrdinarySkips,hit:t119Pairs,miss:t119Misses,unstable:t119Unstable,errors:t119Errors,tk:t119TagKnown,tm:t119TagMissing,ia:t119InputActive,oa:t119OemActive,map:t119Published?t119Published.size:0,cap:t119Cap};
 const result=JSON.stringify(fields);if(result.length<=200){try{send({event:'awb-object-slot-summary',result});t119SummaryCount++;}catch(_){t119Errors++;}}
}
async function t119Stop(){
 t121ForwardEnabled=false;
 t119Enabled=false;
 await t104Stop();
 for(let i=0;(t119InputActive||t119OemActive)&&i<100;i++)await new Promise(resolve=>setTimeout(resolve,10));
 if(t119InputActive||t119OemActive)throw Error('T119 observer active '+t119InputActive+'/'+t119OemActive);
 if(t119HookOem)t119HookOem.detach();
 t119HookOem=null;Interceptor.flush();if(t119Published)t119Published.clear();
}
function t119Install(qcom){
 if(!t119ExplicitObserver)return false;
 let oemHook=null;
 try{
  if(!t104Identity.ready||!t104MetadataModule||!t104NativeGetTag||!t104Hook||!t104Enabled)throw Error('T119 T104 identity/helpers unavailable');
  if(t121ExplicitForward){const setTag=t104GuardApi(t104MetadataModule,t104Spec.nativeSetTag),nativeVptr=t104MetadataModule.base.add(t104Spec.nativeVptr);if(!nativeVptr.add(t104Spec.nativeSetTag.slot).readPointer().equals(setTag))throw Error('Native SetTag slot identity');t121SetTagFn=new NativeFunction(setTag,'int',['pointer','uint','pointer','uint','uint','int']);t121ByteValues=Object.freeze([1,2,3].map(value=>{const data=Memory.alloc(1);data.writeU8(value);return data;}));}
  t119Core=qcom;
  const slotAddress=t119GuardCore(qcom,t119CoreApi.getSlot),tagAddress=t119GuardCore(qcom,t119CoreApi.getTag),metaAddress=t119GuardCore(qcom,t119CoreApi.getMeta);
  t119GetSlot=t119CallCore(slotAddress,'pointer',['pointer','uint64']);
  t119GetTag=t119CallCore(tagAddress,'pointer',['pointer','uint','pointer','uint']);
  t119GetMeta=t119CallCore(metaAddress,'int',['pointer','pointer']);
  t119TlsDescriptor=qcom.base.add(0x16929d8);const resolver=t119InspectTls(qcom,t119TlsDescriptor);t119TpThunk=t119MakeTpThunk();
  t119TlsResolver=new NativeFunction(resolver,'int64',['pointer']);t119ReadTp=new NativeFunction(t119TpThunk,'pointer',[]);
  t119EmptyString=Memory.allocUtf8String('');
  t119Published=new Map();t119InputExamined=t119InputPublished=t119PublishLogs=t119OemExamined=t119OemEligible=t119OrdinarySkips=t119Pairs=t119Misses=t119Unstable=t119Errors=t119InputActive=t119OemActive=t119Generation=t119LogCount=t119ReasonLogs=t119SummaryCount=0;t119Cap=null;t119TagKnown=t119TagMissing=0;t121Attempts=t121Eligible=t121Skipped=t121Errors=t121LogCount=t121SummaryCount=0;
  const proof=t119BaselineOemProof,oemSpec=t57CoreSpec.oem,oem=qcom.base.add(oemSpec.va);
  if(!proof||!proof.base||!proof.base.equals(qcom.base)||!proof.address||!proof.address.equals(oem)||proof.expectedHead!==oemSpec.head||!proof.listener||!awbWrapperHooks.includes(proof.listener)||Memory.queryProtection(oem)!=='r-x'||typeof proof.postHead!=='string'||proof.postHead.length!==32||privateFactoryHex(oem,16)!==proof.postHead)throw Error('T119 OEM baseline hook proof');
  oemHook=Interceptor.attach(oem,{onEnter:liveCodeModule.stock_preview_observer,
    onLeave:liveCodeModule.stock_preview_observer});
  send({event:'stock-preview-metadata-ready',legendModule:256});
  Interceptor.flush();t119HookOem=oemHook;t121ForwardEnabled=t121ExplicitForward&&t121SetTagFn!==null&&t121ByteValues!==null;t119Enabled=true;
  send({event:'awb-object-slot-ready',result:JSON.stringify({getSlot:'0x37a1c0',getTag:'0x3ed330',getMeta:'0x3ebab0',tls:true,cap:24})});return true;
 }catch(error){
  t121ForwardEnabled=false;t119Enabled=false;if(oemHook)oemHook.detach();Interceptor.flush();
  if(t119Published)t119Published.clear();t119HookOem=null;
  send({event:'awb-object-slot-rejected',result:JSON.stringify({reason:String(error).slice(0,140)})});return false;
 }
}

const t125ExplicitObserve=true;
let t125Enabled=false,t125Hooks=[],t125Busy=0,t125Handles=null,t125Threads=null;
let t125SetSequence=0,t125PairSequence=0,t125Set0=0,t125Set1=0,t125SetBad=0,t125ProcessMatched=0,t125ProcessMissed=0,t125OverrideCount=0,t125Errors=0,t125SummaryCount=0,t125Cap=null,t125LogCount=0;
function t125Readable(p,alignment){
 if(!p||p.isNull()||!p.and(ptr(alignment-1)).isNull()||typeof Memory.queryProtection!=='function')return false;
 const protection=Memory.queryProtection(p);return typeof protection==='string'&&protection.indexOf('r')>=0;
}
function t125AlignedPointer(p,alignment){return !!p&&!p.isNull()&&p.and(ptr(alignment-1)).isNull();}
function t125HandleKey(p){if(!p||p.isNull())throw Error('handle');const key=p.toString();if(key==='0x0')throw Error('handle-null');return key;}
function t125ReadList(list,stride){
 if(!t125Readable(list,8))throw Error('list');const rows=list.readPointer(),count=list.add(8).readU32();
 if(count>64||(count&&(!t125Readable(rows,8)||stride<16||stride>24)))throw Error('list-bounds');
 return {rows,count,stride};
}
function t125ReadIdentity(list,cameraType,requestType){
 const parsed=t125ReadList(list,16);let camera=null,request=null,cameras=0,requests=0;
 for(let i=0;i<parsed.count;i++){
  const row=parsed.rows.add(i*16),data=row.readPointer(),size=row.add(8).readU32(),type=row.add(12).readU32();
  if(type===cameraType){if(++cameras!==1||size!==16||!t125Readable(data,4))throw Error('camera-row');camera=data.add(4).readU32();}
  if(type===requestType){if(++requests!==1||size!==8||!t125Readable(data,8))throw Error('request-row');request=data.readU64().toString();}
 }
 if(cameras!==1||requests!==1||camera===null||request===null||request==='0'||![0,2,3].includes(camera))throw Error('identity');
 return {camera,request};
}
function t125ReadSet(list){
 const parsed=t125ReadList(list,16);let identity=null,oem=null,identities=0,oems=0;
 for(let i=0;i<parsed.count;i++){
  const row=parsed.rows.add(i*16),data=row.readPointer(),size=row.add(8).readU32(),type=row.add(12).readU32();
  if(type===16){if(++identities!==1||size!==16||!t125Readable(data,4))throw Error('set-camera');identity=identity||{};identity.camera=data.add(4).readU32();}
  else if(type===26){if(!identity)identity={};if(identity.request!==undefined||size!==8||!t125Readable(data,8))throw Error('set-request');identity.request=data.readU64().toString();}
  else if(type===40){if(++oems!==1||size!==16||!t125Readable(data,8))throw Error('set-oem');oem=data;}
 }
 if(identities!==1||oems!==1||!identity||identity.request===undefined||!requestValid(identity.request)||![0,2,3].includes(identity.camera))throw Error('set-identity');
 const outputs=t125ReadList(oem,24);if(outputs.count>33)throw Error('set-output-bounds');let flag=null,found=0;
 for(let i=0;i<outputs.count;i++){
  const row=outputs.rows.add(i*24),data=row.readPointer(),size=row.add(8).readU32(),type=row.add(16).readU32();
  if(type===23){if(++found!==1||size!==4||!t125Readable(data,4))throw Error('legend-output');flag=data.readU32();}
 }
 if(found!==1||(flag!==0&&flag!==1))throw Error('legend-flag');
 return {camera:identity.camera,request:identity.request,flag};
}
function requestValid(value){return typeof value==='string'&&/^[0-9]+$/.test(value)&&value!=='0';}
function t125InvalidateHandle(key){
 if(t125Handles)t125Handles.delete(key);
 if(t125Threads)for(const stack of t125Threads.values())for(let i=0;i<stack.length;i++)if(stack[i]&&stack[i].handle===key)stack[i]=null;
}
function t125SetEnter(args){
 this.t125Set=null;this.t125SetBusy=false;if(!t125Enabled)return;
 t125Busy++;this.t125SetBusy=true;
 try{const key=t125HandleKey(args[0]);t125InvalidateHandle(key);const value=t125ReadSet(args[1]);this.t125Set={key,...value};}
 catch(_){t125SetBad++;this.t125Set=null;}
}
function t125SetLeave(retval){
 try{
  const value=this.t125Set;if(!t125Enabled||!value||retval.toInt32()!==0)return;
  if(!t125Handles.has(value.key)&&t125Handles.size>=16){t125Enabled=false;t125Cap='handles';t125Handles.clear();return;}
  const seq=++t125SetSequence;t125Handles.set(value.key,{camera:value.camera,request:value.request,flag:value.flag,seq});
  if(value.flag===0)t125Set0++;else t125Set1++;
 }catch(_){t125Errors++;}
 finally{this.t125Set=null;if(this.t125SetBusy){this.t125SetBusy=false;t125Busy--;}}
}
function t125DestroyEnter(args){
 this.t125DestroyBusy=false;if(!t125Enabled)return;t125Busy++;this.t125DestroyBusy=true;
 try{t125InvalidateHandle(t125HandleKey(args[0]));}catch(_){t125Errors++;}
}
function t125DestroyLeave(){if(this.t125DestroyBusy){this.t125DestroyBusy=false;t125Busy--;}}
function t125ThreadStack(tid,create){
 let stack=t125Threads.get(tid);if(!stack&&create){if(t125Threads.size>=16)throw Error('thread-cap');stack=[];t125Threads.set(tid,stack);}return stack||null;
}
function t125ProcessEnter(args){
 this.t125Process=null;this.t125ProcessBusy=false;if(!t125Enabled)return;
 t125Busy++;this.t125ProcessBusy=true;
 try{
  if(t125ProcessMatched>=24){t125Enabled=false;t125Cap='scopes';this.t125Process={tid:String(Process.getCurrentThreadId()),pushed:false};return;}
  const tid=String(Process.getCurrentThreadId()),stack=t125ThreadStack(tid,true);
  if(stack.length>=8)throw Error('nesting-cap');
  let scope=null;
  try{
   const key=t125HandleKey(args[0]),identity=t125ReadIdentity(args[1],6,0),saved=t125Handles.get(key);
   if(saved&&saved.camera===identity.camera&&saved.request===identity.request){scope={handle:key,camera:identity.camera,request:identity.request,flag:saved.flag,setSeq:saved.seq,pairSeq:++t125PairSequence,tid};t125ProcessMatched++;}
   else t125ProcessMissed++;
  }catch(_){t125ProcessMissed++;}
  stack.push(scope);this.t125Process={tid,pushed:true};
 }catch(_){t125Errors++;t125Enabled=false;t125Cap='scope';this.t125Process={tid:String(Process.getCurrentThreadId()),pushed:false};}
}
function t125ProcessLeave(){
 try{
  const call=this.t125Process;if(!call||!call.pushed)return;
  const stack=t125Threads.get(call.tid);if(!stack||!stack.length){t125Errors++;t125Enabled=false;t125Cap='scope-pop';return;}
  stack.pop();if(!stack.length)t125Threads.delete(call.tid);
 }catch(_){t125Errors++;t125Enabled=false;t125Cap='scope-pop';}
 finally{this.t125Process=null;if(this.t125ProcessBusy){this.t125ProcessBusy=false;t125Busy--;}}
}
function t125OverrideEnter(args){
 this.t125OverrideBusy=false;if(!t125Enabled)return;t125Busy++;this.t125OverrideBusy=true;
 try{
  if(t125OverrideCount>=24){t125Enabled=false;t125Cap='overrides';return;}
  const tid=String(Process.getCurrentThreadId()),stack=t125Threads.get(tid),scope=stack&&stack.length?stack[stack.length-1]:null;
  if(!scope){t125ProcessMissed++;return;}
  const self=args[0];if(!t125AlignedPointer(self,8))throw Error('override-self');
  const manager=self.add(0x10).readPointer();if(!t125AlignedPointer(manager,8))throw Error('override-manager');
  const flag=manager.add(0x194a).readU8(),mode=manager.add(0x4f4).readU32();if(flag>1)throw Error('override-flag');
  t125OverrideCount++;
  if(t125LogCount<24){const result=JSON.stringify([scope.pairSeq,scope.camera,scope.request,scope.setSeq,scope.flag,flag,mode,scope.tid]);if(result.length>200)throw Error('override-log-bound');send({event:'awb-source-flag-override-t125',result});t125LogCount++;}
 }catch(_){t125Errors++;}
}
function t125OverrideLeave(){if(this.t125OverrideBusy){this.t125OverrideBusy=false;t125Busy--;}}
function t125Summary(){
 if(!t125ExplicitObserve||!t125Hooks.length||t125SummaryCount>=4)return;
 const result=JSON.stringify({s0:t125Set0,s1:t125Set1,sbad:t125SetBad,pm:t125ProcessMatched,miss:t125ProcessMissed,ov:t125OverrideCount,e:t125Errors,a:t125Busy,on:t125Enabled?1:0,cap:t125Cap});
 if(result.length<=200){try{send({event:'awb-source-flag-summary-t125',result});t125SummaryCount++;}catch(_){t125Errors++;}}
}
function t125Install(){
 if(!t125ExplicitObserve||!t104Hook||!t104Enabled||!t104Identity.ready)return false;
 const specs=[
  [awbWrapperSource,0x9af0,'3f2303d5ff8302d1e81b00fdfd7b04a9','set'],
  [awbWrapperSource,0xa330,'3f2303d5ff4302d1e81b00fdfd7b04a9','process'],
  [awbWrapperSource,0x9f70,'3f2303d5ffc301d1fd7b02a9fa6703a9','destroy'],
  [awbWrapperCore,0x1f4714,'ff0302d1f72300f9f65705a9f44f06a9','override']
 ];
 const addresses=[];let hooks=[];
 try{
  for(const [module,va,head,kind] of specs){const address=privateFactoryGuard(module,{va,head});if(Memory.queryProtection(address)!=='r-x')throw Error('entry-protection-'+kind);addresses.push([address,kind]);}
  t125Handles=new Map();t125Threads=new Map();t125Busy=t125SetSequence=t125PairSequence=t125Set0=t125Set1=t125SetBad=t125ProcessMatched=t125ProcessMissed=t125OverrideCount=t125Errors=t125SummaryCount=t125LogCount=0;t125Cap=null;
  for(const [address,kind] of addresses){
   if(kind==='set')hooks.push(Interceptor.attach(address,{onEnter(args){t125SetEnter.call(this,args);},onLeave(retval){t125SetLeave.call(this,retval);}}));
   else if(kind==='process')hooks.push(Interceptor.attach(address,{onEnter(args){t125ProcessEnter.call(this,args);},onLeave(){t125ProcessLeave.call(this);}}));
   else if(kind==='destroy')hooks.push(Interceptor.attach(address,{onEnter(args){t125DestroyEnter.call(this,args);},onLeave(){t125DestroyLeave.call(this);}}));
   else hooks.push(Interceptor.attach(address,{onEnter(args){t125OverrideEnter.call(this,args);},onLeave(){t125OverrideLeave.call(this);}}));
  }
  Interceptor.flush();t125Hooks=hooks;t125Enabled=true;send({event:'awb-source-flag-ready-t125',result:'{"hooks":4,"readonly":true,"cap":24}'});return true;
 }catch(error){
  t125Enabled=false;for(const hook of hooks)hook.detach();if(hooks.length)Interceptor.flush();t125Hooks=[];if(t125Handles)t125Handles.clear();if(t125Threads)t125Threads.clear();
  send({event:'awb-source-flag-rejected-t125',result:JSON.stringify({reason:String(error).slice(0,120)})});return false;
 }
}
async function t125Stop(){
 t125Enabled=false;
 for(let i=0;t125Busy&&i<100;i++)await new Promise(resolve=>setTimeout(resolve,10));
 if(t125Busy)throw Error('T125 callbacks active '+t125Busy);
 for(const hook of t125Hooks)hook.detach();if(t125Hooks.length)Interceptor.flush();t125Hooks=[];
 if(t125Handles)t125Handles.clear();if(t125Threads)t125Threads.clear();
}

function t104Install(){
 if(!t104ExplicitObserver)return false;
 if(!t104Identity.ready){send({event:'awb-input-copy-rejected',result:'{"reason":"T100 identity not ready"}'});return false;}
 let owned=null;
 try{
  t104MetadataModule=privateFactoryModule(t104Spec.path,t104Spec.buildId);const module=t104MetadataModule;
  if(typeof Memory.queryProtection!=='function')throw Error('Memory.queryProtection unavailable');
  const getInput=t104GuardApi(module,t104Spec.getInput);
  for(const [spec,target] of [[t104Spec.frameworkGetTag,'framework'],[t104Spec.nativeGetTag,'native']]){
   const address=module.getExportByName(spec.symbol);
   if(!address.equals(module.base.add(spec.va))||Memory.queryProtection(address)!=='r-x'||privateFactoryHex(address,16)!==spec.head)throw Error('GetTag API identity '+target);
   const fn=new NativeFunction(address,'int',['pointer','uint','pointer','int','uint']);
   if(target==='framework')t104ModuleGetTag=fn;else t104NativeGetTag=fn;
  }
  t130InstallLifecycle();
  owned=Interceptor.attach(getInput,{onEnter(args){t104Enter.call(this,args,module);t119InputEnter.call(this,args,this.t104&&this.t104.read);},onLeave(retval){try{t119InputLeave.call(this,retval);}finally{t104Leave.call(this,retval,module);}}});
  Interceptor.flush();t104Hook=owned;t104Enabled=true;
  send({event:'awb-input-copy-ready',result:JSON.stringify({module:t104Identity.moduleRaw,legend:t104Identity.legendRaw,cap:24,examined:1024})});
  return true;
 }catch(error){
  t104Enabled=false;if(owned){owned.detach();Interceptor.flush();}if(t130LifecycleHooks.length){t130LifecycleReady=false;for(const h of t130LifecycleHooks)h.detach();Interceptor.flush();t130LifecycleHooks=[];}t130Health(false,'GetInput-install');
  send({event:'awb-input-copy-rejected',result:JSON.stringify({reason:String(error).slice(0,120)})});return false;
 }
}
function t104Summary(){
 if(!t104Hook||t104SummaryCount>=4)return;
 const result=JSON.stringify({examined:t104Examined,eligible:t104Eligible,cap:t104Cap,errors:t104Errors,active:t104Active,vtableRefused:t104VtableRefused,firstUnknownVptr:t104FirstUnknownVptr});
 if(result.length<=200){try{send({event:'awb-input-copy-summary',result});t104SummaryCount++;}catch(_){}}
 else if(!t104RefusalSummarySent){const bounded=JSON.stringify({examined:t104Examined,eligible:t104Eligible,vtableRefused:t104VtableRefused,firstUnknownVptr:t104FirstUnknownVptr});if(bounded.length<=200){try{send({event:'awb-input-copy-refusal-summary',result:bounded});t104RefusalSummarySent=true;t104SummaryCount++;}catch(_){}}}
}
async function t104Stop(){
 t104Enabled=false;
 for(let i=0;t104Active&&i<100;i++)await new Promise(resolve=>setTimeout(resolve,10));
 if(t104Active)throw Error('GetInput observer active '+t104Active);
 if(t104Hook){const owned=t104Hook;t104Hook=null;owned.detach();Interceptor.flush();}
}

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
 // SHA-256 is host-pinned by check_t57.py; runtime also checks this Build ID and all guarded heads.
 const qcom=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so',t57CoreSpec.buildId);
 let t57VendorResolver,t57TagType,transportAvailable=false;
 try{
  t57VendorResolver=privateFactoryGuard(qcom,t57CoreSpec.resolver);
  t57TagType=privateFactoryGuard(qcom,t57CoreSpec.tagType);
  const t57QueryListed=privateFactoryGuard(qcom,t57CoreSpec.queryListed);
  [t57VendorResolver,t57TagType,t57QueryListed].forEach((p,index)=>legendRequestApis.add(index*Process.pointerSize).writePointer(p));
  transportAvailable=true;
 }catch(error){send({event:'m10r-awb-bridge-unavailable',reason:String(error).slice(0,160)});}
  // T84 BEGIN: read-only global registry identity cross-check; never routes AWB data.
  const t84MetadataSpec=Object.freeze({buildId:'3c38d5e1c4299ddc32bd8cd950c967ff',resolver:{va:0xdfd0,head:'3f2303d5fd7bbca9f70b00f9f65702a9'}});
  function t84ProbeLegendTagIdentity(vendorResolver,tagTypeResolver){
   try{
    const metadata=privateFactoryModule('/odm/lib64/libcom.xiaomi.metadatautils.so',t84MetadataSpec.buildId);
    const resolverAddress=privateFactoryGuard(metadata,t84MetadataSpec.resolver);
    const resolverExport=metadata.getExportByName('_ZN10MiMetadata14getTagFromNameEPKcPj');
    if(!resolverExport.equals(resolverAddress))throw Error('MiMetadata tag resolver export mismatch');
    const queryVendorTagLocation=new NativeFunction(vendorResolver,'int',['pointer','pointer','pointer']);
    const chiGetTagType=new NativeFunction(tagTypeResolver,'uchar',['uint']);
    const getTagFromName=new NativeFunction(resolverAddress,'int',['pointer','pointer']);
    const section=Memory.allocUtf8String('com.xiaomi.sessionparams');
    const name=Memory.allocUtf8String('legendMode');
    const fullName=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
    const chiOutput=Memory.alloc(4),miOutput=Memory.alloc(4);
    chiOutput.writeU32(0xffffffff);miOutput.writeU32(0xffffffff);
    const chiStatus=queryVendorTagLocation(section,name,chiOutput);
    const chiRawTag=chiOutput.readU32();
    const chiType=chiStatus===0&&chiRawTag!==0xffffffff?chiGetTagType(chiRawTag):null;
    const miStatus=getTagFromName(fullName,miOutput);
    const miRawTag=miOutput.readU32();
    const sameID=chiStatus===0&&miStatus===0&&chiRawTag!==0xffffffff&&miRawTag===chiRawTag;
    const fields={chiStatus,chiRawTag,chiType,miStatus,miRawTag,sameID};
    const result=JSON.stringify(fields);
    if(result.length>=200)throw Error('Legend identity result exceeded bound');
    try{send({event:'awb-legend-tag-identity',...fields,result});}catch(_){}
   }catch(error){try{send({event:'awb-legend-tag-identity-error',error:String(error).slice(0,160)});}catch(_){}}
  }
  if(transportAvailable)t84ProbeLegendTagIdentity(t57VendorResolver,t57TagType);
  // T84 END
  // T91 BEGIN: bounded, read-only third-table index/count cross-check.
  function t91ProbeMetaTable(vendorResolver,tagTypeResolver){
   try{
    const spec=Object.freeze({path:'/odm/lib64/libcamxmetadata.so',buildId:'b7b02de74db38ce3ebe469c181dac9e5',
     unique:{symbol:'_ZN16MetaDataInfoUtil19GetUniqueIndexByTagEj',va:0x35050,head:'5f2403d575030114'},
     count:{symbol:'_ZN16MetaDataInfoUtil25GetTotalMetadataTagsCountEv',va:0x352e0,head:'5f2403d5dd020114'}});
    const metadata=privateFactoryModule(spec.path,spec.buildId);
    function guardApi(api){
     const address=metadata.getExportByName(api.symbol),expected=metadata.base.add(api.va);
     if(!address.equals(expected))throw Error('CamX metadata export address '+api.symbol);
     if(typeof Memory.queryProtection!=='function')throw Error('Memory.queryProtection unavailable');
     const protection=Memory.queryProtection(address);if(protection!=='r-x')throw Error('CamX metadata API protection '+protection);
     const head=privateFactoryHex(address,8);if(head!==api.head)throw Error('CamX metadata API head '+api.symbol);
     return address;
    }
    const indexAddress=guardApi(spec.unique),countAddress=guardApi(spec.count);
    const queryVendorTagLocation=new NativeFunction(vendorResolver,'int',['pointer','pointer','pointer']);
    const chiGetTagType=new NativeFunction(tagTypeResolver,'uchar',['uint']);
    const getIndex=new NativeFunction(indexAddress,'uint',['uint']);
    const getCount=new NativeFunction(countAddress,'uint',[]);
    const t100Specs={"GetTagByIndex":{"symbol":"_ZN12MetadataUtil13GetTagByIndexEj","va":"0x4d900","size":416,"head":"3f2303d5fd7bbea9f30b00f9fd030091","return":"uint32","arguments":["uint32"]},"GetSectionName":{"symbol":"_ZN12MetadataUtil14GetSectionNameEj","va":"0x50650","size":64,"head":"5f2403d5a001f836480100b0087545f9","return":"const char*","arguments":["uint32"]},"GetTagName":{"symbol":"_ZN12MetadataUtil10GetTagNameEj","va":"0x50690","size":120,"head":"5f2403d56003f836490100b0297545f9","return":"const char*","arguments":["uint32"]},"GetTypeByTag":{"symbol":"_ZN16MetaDataInfoUtil12GetTypeByTagEj","va":"0x35070","size":456,"head":"3f2303d5ffc300d1fd7b01a9f44f02a9","return":"uint32","arguments":["uint32"]}};
    function t100Api(name,ret){
     const spec=t100Specs[name],address=metadata.getExportByName(spec.symbol);
     if(!address.equals(metadata.base.add(Number(spec.va)))||Memory.queryProtection(address)!=='r-x'||privateFactoryHex(address,spec.head.length/2)!==spec.head)throw Error('T100 API identity '+name);
     return new NativeFunction(address,ret,['uint']);
    }
    const t100Back=t100Api('GetTagByIndex','uint'),t100Section=t100Api('GetSectionName','pointer'),t100Name=t100Api('GetTagName','pointer'),t100Type=t100Api('GetTypeByTag','uint');
    function t100String(pointer,expected){
     if(pointer.isNull())return false;
     const hex=Array.from(expected+'\0',x=>x.charCodeAt(0).toString(16).padStart(2,'0')).join('');
     return privateFactoryHex(pointer,expected.length+1)===hex;
    }

    const legendSection=Memory.allocUtf8String('com.xiaomi.sessionparams'),legendName=Memory.allocUtf8String('legendMode');
    const moduleSection=Memory.allocUtf8String('xiaomi.app'),moduleName=Memory.allocUtf8String('module');
    const legendOut=Memory.alloc(4),moduleOut=Memory.alloc(4);legendOut.writeU32(0xffffffff);moduleOut.writeU32(0xffffffff);
    const legendStatus=queryVendorTagLocation(legendSection,legendName,legendOut),legendRaw=legendOut.readU32();
    const moduleStatus=queryVendorTagLocation(moduleSection,moduleName,moduleOut),moduleRaw=moduleOut.readU32();
    const legendType=legendStatus===0&&legendRaw!==0xffffffff?chiGetTagType(legendRaw):null;
    const moduleType=moduleStatus===0&&moduleRaw!==0xffffffff?chiGetTagType(moduleRaw):null;
    const registry={legendStatus,legendRawTag:legendRaw,legendType,moduleStatus,moduleRawTag:moduleRaw,moduleType};
    const registryResult=JSON.stringify(registry);if(registryResult.length>200)throw Error('registry result exceeds 200');
    send({event:'awb-meta-table-registry',result:registryResult});
    if(legendStatus!==0||legendRaw===0xffffffff||legendType!==0)throw Error('Legend resolver/type guard');
    if(moduleStatus!==0||moduleRaw===0xffffffff||moduleType!==1)throw Error('module resolver/type guard');
    const countBefore=getCount(),moduleIndex=getIndex(moduleRaw),legendIndex=getIndex(legendRaw),countAfter=getCount();
    for(const value of [countBefore,moduleIndex,legendIndex,countAfter])if(!Number.isInteger(value)||value<0||value>0xffffffff)throw Error('invalid uint32 metadata result');
    const countStable=countBefore===countAfter,moduleInRange=moduleIndex<countBefore,legendInRange=legendIndex<countBefore;
    const positiveReady=countStable&&countBefore>0&&moduleInRange;
    const indexResult=JSON.stringify({countBefore,moduleIndex,legendIndex,countAfter,countStable,moduleInRange,legendInRange,positiveReady});
    if(indexResult.length>200)throw Error('index result exceeds 200');
    send({event:'awb-meta-table-index',result:indexResult});
    let t100All=true;
    for(const row of [{stage:'module',raw:moduleRaw,index:moduleIndex,section:'xiaomi.app',name:'module',type:1},{stage:'legend',raw:legendRaw,index:legendIndex,section:'com.xiaomi.sessionparams',name:'legendMode',type:0}]){
     const inRange=countStable&&countBefore>0&&row.index<countBefore;
     const back=inRange?t100Back(row.index):null,type=t100Type(row.raw),section=t100String(t100Section(row.raw),row.section),name=t100String(t100Name(row.raw),row.name);
     const ok=inRange&&back===row.raw&&type===row.type&&section&&name;t100All=t100All&&ok;
     const fields={raw:row.raw,index:row.index,back,type,section,name,ok},result=JSON.stringify(fields);
     if(result.length>200)throw Error('T100 result exceeds bound');
     send({event:'awb-meta-table-identity',stage:row.stage,result});
    }
    const identityCountAfter=getCount();
    const identityReady=t100All&&identityCountAfter===countBefore;
    t104Identity={ready:identityReady,moduleRaw,legendRaw};
    send({event:'awb-meta-table-identity-ready',result:JSON.stringify({all:identityReady,before:countBefore,after:identityCountAfter})});

   }catch(error){try{send({event:'awb-meta-table-probe-error',error:String(error).slice(0,160)});}catch(_){}}
  }
  if(transportAvailable)t91ProbeMetaTable(t57VendorResolver,t57TagType);
  // T91 END
 send({event:'native-awb-stage',stage:'callback-compile'});
 liveCodeModule=new CModule(liveCode+liveCodeT57,{state:liveState,t57State:t57StateMemory,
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
 original_destroy:source(0x9f70,'3f2303d5ffc301d1fd7b02a9fa6703a9'),legendRequestApis});
 send({event:'native-awb-stage',stage:'callback-init'});
 if(new NativeFunction(liveCodeModule.state_size,'uint',[])()>8388608)throw Error('State allocation');
 new NativeFunction(liveCodeModule.init,'void',[])();
 t130HealthSet=new NativeFunction(liveCodeModule.t130_health_set,'uint',['uint']);if(t130HealthSet(0)!==1)throw Error('T130 health init');
 liveCounter=new NativeFunction(liveCodeModule.counter,'uint',['uint','uint']);
 send({event:'native-awb-stage',stage:'hook-install'});
 for(const [m,va,head,leave] of [
 [qcom,t57CoreSpec.oem.va,t57CoreSpec.oem.head,'oem_leave_t57'],
 [awbWrapperTarget,0x8fc0,'3f2303d5fd7bbaa9fb0b00f9fa6702a9','create_leave'],
 [awbWrapperTarget,0x8620,'3f2303d5ff0302d1fd7b02a9fb1b00f9','set_leave'],
 [awbWrapperTarget,0x8390,'3f2303d5ff4301d1fd7b02a9f65703a9','get_leave'],
 [awbWrapperTarget,0x8d80,'3f2303d5ff4301d1fd7b02a9f51b00f9','process_leave']]) {
 const target=privateFactoryGuard(m,{va,head});
 const listener=Interceptor.attach(target,{onEnter:liveCodeModule.enter,onLeave:liveCodeModule[leave]});
 awbWrapperHooks.push(listener);
 if(t119ExplicitObserver&&m===qcom&&va===t57CoreSpec.oem.va&&head===t57CoreSpec.oem.head&&leave==='oem_leave_t57')
  t119BaselineOemProof={base:m.base,address:target,expectedHead:head,listener,postHead:null};
}
 awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget,{va:0x89c0,head:'3f2303d5ffc301d1fd7b02a9fa6703a9'}),{onEnter:liveCodeModule.destroy_enter}));
 send({event:'native-awb-stage',stage:'hook-flush'});
 Interceptor.flush();
 if(t119ExplicitObserver&&t119BaselineOemProof){try{t119BaselineOemProof.postHead=privateFactoryHex(t119BaselineOemProof.address,16);}catch(_){t119BaselineOemProof.postHead=null;}}
 liveLegendScratch=Memory.alloc(128*24);
 if(transportAvailable){
  try{
   if(!t104Install()||!t119Install(qcom)||!t122Install()||!t130LifecycleReady||!t130DeleteTagFn||
      !t121SetTagFn||!t104Hook||!t122CopyHooks.length||!t119HookOem)throw Error('incomplete request transport');
   if(!new NativeFunction(liveCodeModule.legend_diag_set,'uint',['uint'])(1)||!t130Health(1))throw Error('request transport health gate');
  }catch(error){
   t130Health(false,'M10R-startup');
   send({event:'m10r-awb-bridge-unavailable',reason:String(error).slice(0,160)});
  }
 }
 let autoReported=false;liveTimer=setInterval(()=>{send({event:'native-awb-stats',stats:liveStats()});
  if(!autoReported){const frames=[0,2,3].map(camera=>liveCounter(camera,15));
   if(frames.some(Boolean)){send({event:'m10r-awb-auto-frames',pid:Process.id,frames});autoReported=true;}}liveLegendSample();t104Summary();t119Summary();t121Summary();t122Summary();t123Summary();t125Summary();t130Summary();t130ContinuousProbe();},5000);
 send({event:'native-awb-stage',stage:'callbacks-ready'});
 send({event:'native-awb-ready',routing:false});return true;
},selectmode(value){
 new NativeFunction(liveCodeModule.set_route,'void',['uint'])(value);
 if(value===1&&t130Healthy&&!m10rBridgeReady){m10rBridgeReady=true;send({event:'m10r-awb-bridge-ready',pid:Process.id});}
 return {routing:value===1};
},legenddiag(value){
 if(!liveCodeModule)throw Error('AWB CModule is not loaded');
 if(value!==true&&value!==false&&value!==0&&value!==1)throw Error('Legend diagnostic gate must be boolean or 0/1');
 const enabled=value===true||value===1?1:0;
 if(!new NativeFunction(liveCodeModule.legend_diag_set,'uint',['uint'])(enabled))throw Error('Legend diagnostic gate rejected');
 return {enabled:enabled===1,awbRoutingUnchanged:true};
},legendrecords(){
 if(!liveCodeModule)throw Error('AWB CModule is not loaded');
 const capacity=128,slot=Memory.alloc(capacity*24),count=new NativeFunction(liveCodeModule.legend_diag_snapshot,'uint',['pointer','uint'])(slot,capacity),out=[];
 if(count>capacity)throw Error('Legend diagnostic snapshot size');
 for(let i=0;i<count;i++){
  const row=slot.add(i*24);
  out.push({sequence:row.readU64().toString(),request:row.add(8).readU64().toString(),camera:row.add(16).readU32(),value:row.add(20).readU8(),status:row.add(21).readU8()});
 }
 return {enabled:new NativeFunction(liveCodeModule.legend_diag_enabled,'uint',[])()===1,capacity,records:out};
},async stop(){
 t130Health(false,'stop');
 await t125Stop();
 await t122Stop();
 await t130StopLifecycle();
 if(liveCodeModule)new NativeFunction(liveCodeModule.legend_diag_set,'uint',['uint'])(0);
 if(liveTimer)clearInterval(liveTimer);
 const stop=new NativeFunction(liveCodeModule.stop,'uint',[]);let busy=stop();
 for(let i=0;busy&&i<100;i++){await new Promise(resolve=>setTimeout(resolve,10));busy=stop();}
 if(busy)throw Error('Native AWB callbacks active '+busy);
 const stats=liveStats();for(const h of awbWrapperHooks)h.detach();Interceptor.flush();
 const remaining=awbWrapperInstances();if(remaining.length)throw Error('Source objects remain '+JSON.stringify(remaining));
 const root=awbWrapperCore.base.add(0x36a306);if(!Memory.protect(root,20,'rw-'))throw Error('Root protect');root.writeUtf8String('/data/vendor/camera');Memory.protect(root,20,'r--');
 myronAwbCurveGuardRestore();liveCodeModule.dispose();return {stats,remaining};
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
 // Only the ASD module's own GOT slot is redirected: hooking the shared MiMetadata::update
 // entry put a JS round trip on every metadata write in the provider (viewfinder stutter).
 const slot=update[0].slot,original=slot.readPointer();
 if(!original.equals(update[0].address))throw Error('ASD metadata update slot');
 // The wrapper is plain C (no JS runs on the ASD algorithm threads) and stays referenced from
 // globalThis: a collected CModule frees its code while the GOT slot still points at it.
 const smartaeCounts=Memory.alloc(8);
 const smartaeModule=new CModule(`
#include <glib.h>
#include <string.h>
extern int original_update(void *self, unsigned int tag, const unsigned char *data, unsigned long length);
extern int smartae_counts[2];
int smartae_update(void *self, unsigned int tag, const unsigned char *data, unsigned long length){
 unsigned char *out;int result;
 if(length!=3468||data==NULL)return original_update(self,tag,data,length);
 out=g_malloc(3464);
 memcpy(out,data,${smartaeInsertedAt});
 memcpy(out+${smartaeInsertedAt},data+${smartaeInsertedAt}+4,3464-${smartaeInsertedAt});
 result=original_update(self,tag,out,3464);
 g_free(out);smartae_counts[0]++;
 return result;
}
`,{original_update:original,smartae_counts:smartaeCounts});
 globalThis.__leicaSmartaeModule=smartaeModule;
 const wrapper=smartaeModule.smartae_update;
 Object.defineProperty(counts,'metadata',{enumerable:true,get:()=>smartaeCounts.readS32()});
 const writeSlot=value=>{
  const page=slot.and(ptr(Process.pageSize-1).not()),protection=Memory.queryProtection(slot);
  if(!protection.includes('w')&&!Memory.protect(page,Process.pageSize,'rw-'))throw Error('ASD metadata slot protection');
  slot.writePointer(value);
  if(!protection.includes('w'))Memory.protect(page,Process.pageSize,protection);
 };
 writeSlot(wrapper);hooks.push({detach(){writeSlot(original);}});
 send({event:'smartae-output-abi-ready',source:3468,target:3464,insertedAt:0x494,sourceAlgorithmUnchanged:true,scope:'asd-got-native'});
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
    if(owner&&owner.path==='/odm/lib64/hw/camera.qcom.core.so'){ready=true;break;}
    await new Promise(resolve=>setTimeout(resolve,250));
  }
  if(!ready)throw Error('Original CHI interface not ready after 300s; open Camera and complete first-use guide');
  send({event:'native-awb-stage',stage:'native-load'});
  const result=await rpc.exports.load();
  send({event:'native-awb-stage',stage:'native-loaded'});
  await rpc.exports.selectmode(1);
  send({event:'__leica_ready__',result});
}catch(error){send({event:'__leica_failed__',error:String(error),stack:error.stack});}});});
