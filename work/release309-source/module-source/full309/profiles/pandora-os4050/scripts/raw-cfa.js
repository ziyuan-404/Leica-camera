'use strict';
// Full CFA tile-layout. Only verified-core pandora/popsicle main M9 RAWs.
const sdkPath='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_rawembedder.so';
const aispPath='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_aisp.so';
const buildId='4f 4f f6 a1 e5 5f a6 c8 ab 7d aa 69 47 29 29 b9 8d 0d fe 6f';
const specs=[[0x1aa2c,'ff0305d1fc5711a9f44f12a9fd7b13a9'],[0x477ec,'fc6fbaa9fa6701a9f85f02a9f65703a9'],[0x1a73c,'ff8305d1fc5f12a9f65713a9f44f14a9'],[0x4b4d0,'e80f19fcfc6f01a9fa6702a9f85f03a9'],[0x44450,'fc0f1af8fa6701a9f85f02a9f65703a9']];
const nativeSourceSHA256='109dde06b6d1ae990bb0e5f8b9dca33baac5e76246bf956d796a9dd98abc33c0';
const savedOutputContracts=[{"sensorType":1,"sensorMode":0,"rawType":0,"width":4096,"height":3072,"savedOutputBayer":2,"transform":"phase-shift"},{"sensorType":2,"sensorMode":0,"rawType":0,"width":4096,"height":3072,"savedOutputBayer":1,"transform":"phase-shift-x"}];
const nativeSource="#include <stdint.h>\n#include <stddef.h>\n\n/* Full CFA tile-layout: [R,Gr;Gb,B] -> [B,Gb;Gr,R], all samples exact. */\nint raw_cfa_full_tile(uint8_t *p, size_t size, unsigned width, unsigned height, size_t stride) {\n    if (!p || !width || !height || width > 16384 || height > 16384 || width % 4 || height % 2) return 0;\n    size_t packed = (size_t)(width / 4) * 5;\n    if (stride < packed || stride > size || height > size / stride) return 0;\n    for (unsigned y = 0; y < height; y += 2) {\n        uint8_t *a = p + (size_t)y * stride, *b = a + stride;\n        for (size_t g = 0; g < packed; g += 5) {\n            uint8_t a0=a[g],a1=a[g+1],a2=a[g+2],a3=a[g+3],at=a[g+4],bt=b[g+4];\n            a[g]=b[g+1];a[g+1]=b[g];a[g+2]=b[g+3];a[g+3]=b[g+2];\n            b[g]=a1;b[g+1]=a0;b[g+2]=a3;b[g+3]=a2;\n            a[g+4]=(uint8_t)(((bt&0x33)<<2)|((bt&0xcc)>>2));\n            b[g+4]=(uint8_t)(((at&0x33)<<2)|((at&0xcc)>>2));\n        }\n    }\n    return 1;\n}\n\n#ifdef TEST_RAW_CFA\n#include <assert.h>\n#include <string.h>\n#include <stdio.h>\nstatic unsigned get(const uint8_t *p, unsigned x) { size_t g=(x/4)*5; unsigned i=x%4; return ((unsigned)p[g+i]<<2)|((p[g+4]>>(2*i))&3); }\nstatic void put(uint8_t *p, unsigned x, unsigned v) {size_t g=(x/4)*5; unsigned i=x%4;p[g+i]=(uint8_t)(v>>2);p[g+4]=(uint8_t)((p[g+4]&~(3u<<(2*i)))|((v&3)<<(2*i)));}\nint main(void) {\n    uint8_t frame[4*12], before[sizeof frame]; memset(frame,0xa5,sizeof frame);\n    for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++)put(frame+y*12,x,(y*173+x*97+3)%1024);\n    memcpy(before,frame,sizeof frame); assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12));\n    for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++) {\n        unsigned sx=x^1,sy=y^1;\n        assert(get(frame+y*12,x)==get(before+sy*12,sx));\n    }\n    for(unsigned y=0;y<4;y++)assert(!memcmp(frame+y*12+10,before+y*12+10,2));\n    assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12)); assert(!memcmp(before,frame,sizeof frame));\n    assert(!raw_cfa_full_tile(frame,sizeof frame,6,4,12));assert(!raw_cfa_full_tile(frame,sizeof frame,8,3,12));\n    assert(!raw_cfa_full_tile(frame,sizeof frame,8,4,9));assert(!raw_cfa_full_tile(frame,47,8,4,12));assert(!memcmp(before,frame,sizeof frame));\n    for(unsigned low=0;low<256;low++){ uint8_t v[10]={0,0,0,0,(uint8_t)low,0,0,0,0,(uint8_t)(255-low)},q[10];memcpy(q,v,10);assert(raw_cfa_full_tile(v,10,4,2,5));for(unsigned y=0;y<2;y++)for(unsigned x=0;x<4;x++){unsigned sx=x^1,sy=y^1;assert(get(v+y*5,x)==get(q+sy*5,sx));}}\n    puts(\"PASS: full CFA tile-layout MIPI10, all channel samples/low bits/padding preserved, invalid bounds refused, involution verified\");\n}\n#endif\n\n#include <stdint.h>\n#include <stddef.h>\n\n/* Apply a one-pixel source offset on the requested axes; edges use reflect101. */\nstatic int raw_cfa_phase_shift_axes(uint8_t *p, size_t size, unsigned width,\n                                    unsigned height, size_t stride,\n                                    unsigned dx, unsigned dy) {\n    if (!p || dx > 1 || dy > 1 || width < 4 || width > 16384 || width % 4 ||\n        height < 2 || height > 16384 || height % 2) return 0;\n    size_t packed = (size_t)(width / 4) * 5;\n    if (stride < packed || stride > size || height > size / stride) return 0;\n\n    if (dy) {\n        /* Shift rows upward; swapping the last two supplies reflected bottom. */\n        for (unsigned y = 0; y < height - 2; y++) {\n            uint8_t *dst = p + (size_t)y * stride;\n            const uint8_t *src = dst + stride;\n            for (size_t i = 0; i < packed; i++) dst[i] = src[i];\n        }\n        uint8_t *penultimate = p + (size_t)(height - 2) * stride;\n        uint8_t *last = penultimate + stride;\n        for (size_t i = 0; i < packed; i++) {\n            uint8_t sample = penultimate[i];\n            penultimate[i] = last[i];\n            last[i] = sample;\n        }\n    }\n\n    if (dx) {\n        /* Shift rows left-to-right in MIPI10 groups with one-group lookahead. */\n        for (unsigned y = 0; y < height; y++) {\n            uint8_t *row = p + (size_t)y * stride;\n            for (size_t g = 0; g < packed; g += 5) {\n                uint8_t *group = row + g;\n                uint8_t p1 = group[1], p2 = group[2], p3 = group[3], low = group[4];\n                uint8_t next0, nextLow0;\n                if (g + 5 < packed) {\n                    next0 = row[g + 5];\n                    nextLow0 = (uint8_t)(row[g + 9] & 0x03);\n                } else {\n                    next0 = p2;\n                    nextLow0 = (uint8_t)((low >> 4) & 0x03);\n                }\n                group[0] = p1;\n                group[1] = p2;\n                group[2] = p3;\n                group[3] = next0;\n                group[4] = (uint8_t)(((low >> 2) & 0x3f) | (nextLow0 << 6));\n            }\n        }\n    }\n    return 1;\n}\n\n/* Preserve the original XY phase-shift export and byte behavior. */\nint raw_cfa_phase_shift(uint8_t *p, size_t size, unsigned width,\n                        unsigned height, size_t stride) {\n    return raw_cfa_phase_shift_axes(p, size, width, height, stride, 1, 1);\n}\n\n/* Popsicle ultra-wide saved-output correction: source(x+1,y), reflect101 at right. */\nint raw_cfa_phase_shift_x(uint8_t *p, size_t size, unsigned width,\n                          unsigned height, size_t stride) {\n    return raw_cfa_phase_shift_axes(p, size, width, height, stride, 1, 0);\n}\n";
const cm=new CModule(nativeSource);
const swap=new NativeFunction(cm.raw_cfa_full_tile,'int',['pointer','ulong','uint','uint','ulong']);
const phaseShift=new NativeFunction(cm.raw_cfa_phase_shift,'int',['pointer','ulong','uint','uint','ulong']);
const phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x,'int',['pointer','ulong','uint','uint','ulong']);
const prop=new NativeFunction(Module.getGlobalExportByName('__system_property_get'),'int',['pointer','pointer']);
const propName=Memory.allocUtf8String('ro.product.device'),propValue=Memory.alloc(128);
const coreIds={"pandora":"07 90 aa e2 2d 4c 0d f1 c6 e9 88 7d 92 ce 05 6f"};
prop(propName,propValue);const actualDevice=propValue.readCString();
if(!Object.prototype.hasOwnProperty.call(coreIds,actualDevice))throw Error('CFA requires verified actual device');
const scope=actualDevice+' main/ultra M9 CFA candidate';
const hooks=[],apiCalls=new Map(),runs=new Map(),profiles=new Map(),claims=new Set(),skipReasons=new Set();let stopped=false,armed=false,installed=false,sequence=0,broken=false;
const logWrite=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);
const logTag=Memory.allocUtf8String('LeicaFlavor'),errorTag=Memory.allocUtf8String('LeicaGammaAudit');
function emit(event,error){send(event);logWrite(error?6:4,error?errorTag:logTag,Memory.allocUtf8String(JSON.stringify(event)));}
function skip(reason){stats.skipped++;if(!skipReasons.has(reason)){skipReasons.add(reason);emit({event:'raw-cfa-layout-skip',reason});}}
const core=Process.enumerateModules().find(m=>m.path==='/odm/lib64/hw/camera.qcom.core.so');
need(core&&Memory.scanSync(core.base,0x1000,coreIds[actualDevice]).length===1,'actual target core build ID');
const stats={runs:0,converted:0,rejected:0,skipped:0};
const hex=(p,n)=>Array.from(new Uint8Array(p.readByteArray(n)),v=>v.toString(16).padStart(2,'0')).join('');
function need(ok,label){if(!ok)throw Error(label);}
function shape(p){const b=p.add(0x10).readPointer(),e=p.add(0x18).readPointer();need(e.sub(b).toUInt32()===16,'shape length');return[Number(b.readU64().toString()),Number(b.add(8).readU64().toString())];}
function describe(object,owner){
 need(!object.isNull()&&!owner.isNull(),'null buffer/owner');
 const dims=shape(object),data=object.add(0x28).readPointer(),fd=object.add(0x30).readS32(),owners=Number(owner.add(8).readS64().toString())+1;
 need(dims.every(v=>Number.isSafeInteger(v)&&v>0&&v<=16384),'shape bounds');
 const bytes=dims[0]*dims[1]*2;need(bytes<=128*1024*1024&&!data.isNull()&&fd>=0,'buffer bounds/fd');
 const r=Process.findRangeByAddress(data),last=Process.findRangeByAddress(data.add(bytes-1));
 need(r&&last&&r.base.equals(last.base)&&r.protection.includes('w')&&data.add(bytes).compare(r.base.add(r.size))<=0,'CPU writable mapped span');
 return{object,owner,dims,data,fd,bytes,owners};
}
function reject(stage,e,extra){broken=true;armed=false;stats.rejected++;emit({event:'raw-cfa-layout-refused',stage,reason:String(e.message||e),...extra},true);}
function install(m){
 if(stopped||installed||m.path!==sdkPath)return;
 need(Memory.scanSync(m.base,0x1000,buildId).length===1,'SDK build ID');
 for(const[va,head]of specs)need(hex(m.base.add(va),16)===head,'SDK code guard '+va.toString(16));
 installed=true;
 hooks.push(Interceptor.attach(m.base.add(0x1aa2c),{onLeave(){profiles.clear();}}));
 hooks.push(Interceptor.attach(m.base.add(0x477ec),{onEnter(args){
  this.self=args[0];const p=args[3];profiles.delete(this.self.toString());
  try{this.profile={sensorType:p.add(24).readS32(),sensorMode:p.add(28).readS32(),rawType:p.add(0x2ae8).readS32(),width:p.add(8).readS32(),height:p.add(12).readS32()};}
  catch(e){reject('init-ABI',e);}
 },onLeave(ret){
  if(!this.profile)return;if(ret.toInt32()===0)profiles.set(this.self.toString(),this.profile);
 }}));
 hooks.push(Interceptor.attach(m.base.add(0x1a73c),{onEnter(){
  if(stopped||!armed)return;
  const caller=Process.findModuleByAddress(this.returnAddress);
  if(!caller||caller.path!==aispPath||!this.returnAddress.sub(caller.base).equals(ptr(0xdb640)))return;
  this.thread=Process.getCurrentThreadId();if(apiCalls.has(this.thread)){reject('api',Error('nested API run'));return;}
  this.id=++sequence;apiCalls.set(this.thread,this.id);this.registered=true;
 },onLeave(){if(this.registered)apiCalls.delete(this.thread);}}));
 hooks.push(Interceptor.attach(m.base.add(0x4b4d0),{onEnter(args){
  if(stopped||!armed)return;
  const thread=Process.getCurrentThreadId(),id=apiCalls.get(thread);if(!id)return;
  this.thread=thread;
  try{
   need(this.returnAddress.equals(m.base.add(0x1a770)),'Ellc run caller');need(!runs.has(thread),'nested Ellc run');
   const s=args[0],p=profiles.get(s.toString());
   if(!p){reject('run',Error('missing real StartParam profile'));return;}
    // Only exact OS4.0.5.0 mode0 main/ultra saved-output contracts are admitted.
    // Every caller, physical Bayer, codec and output ownership guard below remains required.
   if(!(actualDevice==='pandora'&&((p.sensorType===1&&p.sensorMode===0)||(p.sensorType===2&&p.sensorMode===0)))||p.rawType!==0||p.width!==4096||p.height!==3072){skip('unsupported sensor/lens/mode/dimensions');return;}
   const savedOutputContract=actualDevice==='pandora'?savedOutputContracts.find(r=>r.sensorType===p.sensorType&&r.sensorMode===p.sensorMode&&r.rawType===p.rawType&&r.width===p.width&&r.height===p.height)||null:null;
   if(s.add(0x444).readS32()!==4096||s.add(0x440).readS32()!==3072||s.add(0x400).readS32()!==4096){skip('unsupported run dimensions/stride');return;}
   need(s.add(0x454).readS32()===0,'physical RGGB');
   need(s.add(0xa8).readPointer().isNull()&&s.add(0xb8).readPointer().isNull(),'unexpected encoder/decoder path');
   const black=Array.from({length:4},(_,i)=>s.add(0x404+4*i).readS32()),white=Array.from({length:4},(_,i)=>s.add(0x414+4*i).readS32());
   emit({event:'raw-cfa-input-levels',capture:id,black,white});
   // RawPack owns normalization. The lossless tile permutation does not require
   // equal channel levels; high ISO produces legitimate per-channel rounding.
   need(black.every((v,i)=>Number.isInteger(v)&&Number.isInteger(white[i])&&v>=0&&v<white[i]&&white[i]<=65535),'valid original RAW16 black/white channels');
   this.run={id,self:s,sensorType:p.sensorType,sensorMode:p.sensorMode,savedOutputContract,black:black[0],white:white[0],converted:false,claim:null};runs.set(thread,this.run);stats.runs++;
  }catch(e){reject('run',e);}
 },onLeave(){if(!this.run)return;const c=this.run;if(c.claim)claims.delete(c.claim);if(runs.get(this.thread)===c)runs.delete(this.thread);}}));
 hooks.push(Interceptor.attach(m.base.add(0x44450),{onEnter(args){
  if(stopped||!armed)return;
  const thread=Process.getCurrentThreadId(),c=runs.get(thread);if(!c)return;
  try{
   need(!c.converted&&this.returnAddress.equals(m.base.add(0x4bf24)),'unique RawPack caller');
   need(args[0].equals(c.self.add(0x98).readPointer()),'RawPack owner');
   need(args[2].toInt32()===c.black&&args[3].toInt32()===c.white,'RawPack matches original run black/white arguments');
   const raw=args[0],input=describe(raw.add(0x20).readPointer(),raw.add(0x28).readPointer()),output=describe(raw.add(0x30).readPointer(),raw.add(0x38).readPointer());
   need(input.dims[0]===3072&&input.dims[1]===4096&&input.bytes===25165824,'RAW16 shape');
   need(output.dims[0]===3072&&output.dims[1]===2560&&output.bytes===15728640,'MIPI10 shape');
   need(!input.object.equals(output.object)&&input.fd!==output.fd&&(input.data.compare(output.data.add(output.bytes))>=0||output.data.compare(input.data.add(input.bytes))>=0),'distinct nonoverlapping RAW buffers');
   need(output.object.equals(c.self.add(0x1a8).readPointer())&&output.owner.equals(c.self.add(0x1b0).readPointer()),'pipeline owns packed output');
   need(output.owners===2,'output reference contract: '+output.owners+' holders, expected pipeline + RawPack');
   const key=output.fd+':'+output.data;need(!claims.has(key),'output concurrently claimed');claims.add(key);c.claim=key;
   this.contract={c,raw,input,output};
  }catch(e){reject('pack-enter',e);}
 },onLeave(ret){
  if(stopped||!armed||!this.contract)return;
  const q=this.contract;
  try{
   need(ret.toInt32()===0,'RawPack completed synchronously with success');need(runs.get(Process.getCurrentThreadId())===q.c,'RawPack active run changed');need(!q.c.converted,'already transformed');
   const now=describe(q.raw.add(0x30).readPointer(),q.raw.add(0x38).readPointer());
   need(now.object.equals(q.output.object)&&now.owner.equals(q.output.owner)&&now.data.equals(q.output.data)&&now.fd===q.output.fd&&now.bytes===q.output.bytes&&now.owners===2,'packed output ownership changed');
   need(q.c.self.add(0x454).readS32()===0,'physical CFA changed');
   const isUltra=q.c.sensorType===2;const isMainMode0=actualDevice==='pandora'&&q.c.sensorType===1&&q.c.sensorMode===0;const hasSavedPhaseShift=q.c.savedOutputContract&&q.c.savedOutputContract.transform==='phase-shift';const isMainPhaseShift=isMainMode0||!!hasSavedPhaseShift;const transform=isUltra?phaseShiftX:(isMainPhaseShift?phaseShift:swap);const start=Date.now();need(transform(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');
   q.c.converted=true;stats.converted++;
   const outputBayer=q.c.savedOutputContract?q.c.savedOutputContract.savedOutputBayer:(isUltra?1:2);
   emit({event:'raw-cfa-layout-converted',capture:q.c.id,sensorType:q.c.sensorType,sensorMode:q.c.sensorMode,inputCfa:'RGGB',outputCfa:['RGGB','GRBG','BGGR','GBRG'][outputBayer],byteCount:now.bytes,fd:now.fd,outputHolders:now.owners,durationMs:Date.now()-start,layout:isUltra?'phase shift X':(isMainPhaseShift?'phase shift XY':'full CFA tile-layout'),allSampleValuesPreserved:!isUltra&&!isMainPhaseShift,phaseOffset:isUltra?[1,0]:(isMainPhaseShift?[1,1]:null),edgePolicy:isUltra||isMainPhaseShift?'reflect101':null,interiorSamplesExact:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true});
  }catch(e){reject('pack-leave',e);}
 }}));
 emit({event:'raw-cfa-layout-ready',pid:Process.id,scope,armed,persistent:true,waitingSource:false});
}
function safeInstall(m){try{install(m);}catch(e){reject('source-ABI',e);}}
for(const m of Process.enumerateModules())safeInstall(m);
const observer=Process.attachModuleObserver({onAdded(m){safeInstall(m);}});
rpc.exports={
 load(){need(!stopped&&!broken&&runs.size===0&&apiCalls.size===0,'cannot arm CFA candidate');armed=true;return{armed,persistent:true,waitingSource:!installed,scope};},
 status(){return{installed,armed,stopped,broken,...stats,inFlight:runs.size+apiCalls.size};},
 stop(){const inFlight=runs.size+apiCalls.size;if(inFlight)return{stopped:false,reason:'in-flight',inFlight};stopped=true;armed=false;observer.detach();for(const h of hooks)h.detach();profiles.clear();claims.clear();return{stopped,...stats,inFlight:0};}
};

try { send({event:'__leica_ready__',result:rpc.exports.load()}); }
catch(error) { send({event:'__leica_failed__',error:String(error),stack:error.stack}); }
