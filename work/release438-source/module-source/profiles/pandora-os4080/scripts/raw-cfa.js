'use strict';
// Full CFA tile-layout. Only verified-core pandora/popsicle main M9 RAWs.
const sdkPath='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_rawembedder.so';
const aispPath='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_aisp.so';
const buildId='4f 4f f6 a1 e5 5f a6 c8 ab 7d aa 69 47 29 29 b9 8d 0d fe 6f';
const specs=[[0x1aa2c,'ff0305d1fc5711a9f44f12a9fd7b13a9'],[0x477ec,'fc6fbaa9fa6701a9f85f02a9f65703a9'],[0x1a73c,'ff8305d1fc5f12a9f65713a9f44f14a9'],[0x4b4d0,'e80f19fcfc6f01a9fa6702a9f85f03a9'],[0x44450,'fc0f1af8fa6701a9f85f02a9f65703a9']];
const nativeSourceSHA256='7326d0269d5644bc2af30f9068618a6284761c98a3d660cf36541cb7d4afcd55';
const savedOutputContracts=[{"sensorType":1,"sensorMode":0,"rawType":0,"width":4096,"height":3072,"savedOutputBayer":2,"transform":"phase-shift"},{"sensorType":1,"sensorMode":2,"rawType":0,"width":4096,"height":3072,"savedOutputBayer":2,"transform":"phase-shift"},{"sensorType":2,"sensorMode":0,"rawType":0,"width":4096,"height":3072,"savedOutputBayer":1,"transform":"phase-shift-x"}];
const nativeSource="#include <stdint.h>\n#include <stddef.h>\n\n/* Full CFA tile-layout: [R,Gr;Gb,B] -> [B,Gb;Gr,R], all samples exact. */\nint raw_cfa_full_tile(uint8_t *p, size_t size, unsigned width, unsigned height, size_t stride) {\n    if (!p || !width || !height || width > 16384 || height > 16384 || width % 4 || height % 2) return 0;\n    size_t packed = (size_t)(width / 4) * 5;\n    if (stride < packed || stride > size || height > size / stride) return 0;\n    for (unsigned y = 0; y < height; y += 2) {\n        uint8_t *a = p + (size_t)y * stride, *b = a + stride;\n        for (size_t g = 0; g < packed; g += 5) {\n            uint8_t a0=a[g],a1=a[g+1],a2=a[g+2],a3=a[g+3],at=a[g+4],bt=b[g+4];\n            a[g]=b[g+1];a[g+1]=b[g];a[g+2]=b[g+3];a[g+3]=b[g+2];\n            b[g]=a1;b[g+1]=a0;b[g+2]=a3;b[g+3]=a2;\n            a[g+4]=(uint8_t)(((bt&0x33)<<2)|((bt&0xcc)>>2));\n            b[g+4]=(uint8_t)(((at&0x33)<<2)|((at&0xcc)>>2));\n        }\n    }\n    return 1;\n}\n\n#ifdef TEST_RAW_CFA\n#include <assert.h>\n#include <string.h>\n#include <stdio.h>\nstatic unsigned get(const uint8_t *p, unsigned x) { size_t g=(x/4)*5; unsigned i=x%4; return ((unsigned)p[g+i]<<2)|((p[g+4]>>(2*i))&3); }\nstatic void put(uint8_t *p, unsigned x, unsigned v) {size_t g=(x/4)*5; unsigned i=x%4;p[g+i]=(uint8_t)(v>>2);p[g+4]=(uint8_t)((p[g+4]&~(3u<<(2*i)))|((v&3)<<(2*i)));}\nint main(void) {\n    uint8_t frame[4*12], before[sizeof frame]; memset(frame,0xa5,sizeof frame);\n    for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++)put(frame+y*12,x,(y*173+x*97+3)%1024);\n    memcpy(before,frame,sizeof frame); assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12));\n    for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++) {\n        unsigned sx=x^1,sy=y^1;\n        assert(get(frame+y*12,x)==get(before+sy*12,sx));\n    }\n    for(unsigned y=0;y<4;y++)assert(!memcmp(frame+y*12+10,before+y*12+10,2));\n    assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12)); assert(!memcmp(before,frame,sizeof frame));\n    assert(!raw_cfa_full_tile(frame,sizeof frame,6,4,12));assert(!raw_cfa_full_tile(frame,sizeof frame,8,3,12));\n    assert(!raw_cfa_full_tile(frame,sizeof frame,8,4,9));assert(!raw_cfa_full_tile(frame,47,8,4,12));assert(!memcmp(before,frame,sizeof frame));\n    for(unsigned low=0;low<256;low++){ uint8_t v[10]={0,0,0,0,(uint8_t)low,0,0,0,0,(uint8_t)(255-low)},q[10];memcpy(q,v,10);assert(raw_cfa_full_tile(v,10,4,2,5));for(unsigned y=0;y<2;y++)for(unsigned x=0;x<4;x++){unsigned sx=x^1,sy=y^1;assert(get(v+y*5,x)==get(q+sy*5,sx));}}\n    puts(\"PASS: full CFA tile-layout MIPI10, all channel samples/low bits/padding preserved, invalid bounds refused, involution verified\");\n}\n#endif\n\n#include <stdint.h>\n#include <stddef.h>\n\n/* Apply a one-pixel source offset on the requested axes; edges use reflect101. */\nstatic int raw_cfa_phase_shift_axes(uint8_t *p, size_t size, unsigned width,\n                                    unsigned height, size_t stride,\n                                    unsigned dx, unsigned dy) {\n    if (!p || dx > 1 || dy > 1 || width < 4 || width > 16384 || width % 4 ||\n        height < 2 || height > 16384 || height % 2) return 0;\n    size_t packed = (size_t)(width / 4) * 5;\n    if (stride < packed || stride > size || height > size / stride) return 0;\n\n    if (dy) {\n        /* Shift rows upward; swapping the last two supplies reflected bottom. */\n        for (unsigned y = 0; y < height - 2; y++) {\n            uint8_t *dst = p + (size_t)y * stride;\n            const uint8_t *src = dst + stride;\n            for (size_t i = 0; i < packed; i++) dst[i] = src[i];\n        }\n        uint8_t *penultimate = p + (size_t)(height - 2) * stride;\n        uint8_t *last = penultimate + stride;\n        for (size_t i = 0; i < packed; i++) {\n            uint8_t sample = penultimate[i];\n            penultimate[i] = last[i];\n            last[i] = sample;\n        }\n    }\n\n    if (dx) {\n        /* Shift rows left-to-right in MIPI10 groups with one-group lookahead. */\n        for (unsigned y = 0; y < height; y++) {\n            uint8_t *row = p + (size_t)y * stride;\n            for (size_t g = 0; g < packed; g += 5) {\n                uint8_t *group = row + g;\n                uint8_t p1 = group[1], p2 = group[2], p3 = group[3], low = group[4];\n                uint8_t next0, nextLow0;\n                if (g + 5 < packed) {\n                    next0 = row[g + 5];\n                    nextLow0 = (uint8_t)(row[g + 9] & 0x03);\n                } else {\n                    next0 = p2;\n                    nextLow0 = (uint8_t)((low >> 4) & 0x03);\n                }\n                group[0] = p1;\n                group[1] = p2;\n                group[2] = p3;\n                group[3] = next0;\n                group[4] = (uint8_t)(((low >> 2) & 0x3f) | (nextLow0 << 6));\n            }\n        }\n    }\n    return 1;\n}\n\n/* Preserve the original XY phase-shift export and byte behavior. */\nint raw_cfa_phase_shift(uint8_t *p, size_t size, unsigned width,\n                        unsigned height, size_t stride) {\n    return raw_cfa_phase_shift_axes(p, size, width, height, stride, 1, 1);\n}\n\n/* Popsicle ultra-wide saved-output correction: source(x+1,y), reflect101 at right. */\nint raw_cfa_phase_shift_x(uint8_t *p, size_t size, unsigned width,\n                          unsigned height, size_t stride) {\n    return raw_cfa_phase_shift_axes(p, size, width, height, stride, 1, 0);\n}\n";
const rawpackPairSource=String.raw`#include <stdint.h>
#include <stddef.h>

#define MODE15_PHASES 16u
#define MODE15_PRE_WORDS 80u
#define MODE15_RESULT_WORDS 92u
#define MODE15_MAX_DIM 16384u
#define MODE15_MAX_BYTES (128u * 1024u * 1024u)

static int mode15_shape_ok(uint32_t width, uint32_t height, size_t stride,
                           size_t bytes, size_t bytes_per_row) {
    if (width < 4 || width > MODE15_MAX_DIM || (width & 3u) ||
        !height || height > MODE15_MAX_DIM || !stride ||
        stride < bytes_per_row || stride > MODE15_MAX_BYTES ||
        !bytes || bytes > MODE15_MAX_BYTES || height > bytes / stride)
        return 0;
    return 1;
}

/* Five bounded aggregates per 4x4 phase: count, sum, sum-of-squares, min, max.
   No sample values, image bytes, or content hashes are exported. */
int mode15_probe_measure(const uint16_t *raw16, size_t raw_bytes,
                         uint32_t width, uint32_t height, size_t raw_stride,
                         uint64_t *summary) {
    if (!summary) return 0;
    volatile uint64_t *summary_init = summary;
    for (unsigned i = 0; i < MODE15_PRE_WORDS; ++i) summary_init[i] = 0;
    if (!raw16 || ((uintptr_t)raw16 & 1u) || (raw_stride & 1u) ||
        !mode15_shape_ok(width, height, raw_stride, raw_bytes,
                         (size_t)width * sizeof(uint16_t))) return 0;

    uint16_t minv[MODE15_PHASES], maxv[MODE15_PHASES];
    volatile uint16_t *min_init = minv;
    volatile uint16_t *max_init = maxv;
    for (unsigned p = 0; p < MODE15_PHASES; ++p) {
        min_init[p] = 0xffffu;
        max_init[p] = 0;
    }
    for (uint32_t y = 0; y < height; ++y) {
        const uint16_t *row = (const uint16_t *)((const uint8_t *)raw16 + (size_t)y * raw_stride);
        for (uint32_t x = 0; x < width; ++x) {
            const unsigned phase = ((y & 3u) << 2) | (x & 3u);
            const uint16_t value = row[x];
            const unsigned base = phase * 5u;
            ++summary[base];
            summary[base + 1u] += value;
            summary[base + 2u] += (uint64_t)value * value;
            if (value < minv[phase]) minv[phase] = value;
            if (value > maxv[phase]) maxv[phase] = value;
        }
    }
    for (unsigned p = 0; p < MODE15_PHASES; ++p) {
        summary[p * 5u + 3u] = minv[p];
        summary[p * 5u + 4u] = maxv[p];
    }
    return 1;
}

static uint16_t mode15_unpack10(const uint8_t *row, uint32_t x) {
    const uint32_t group = x >> 2;
    const uint32_t lane = x & 3u;
    const uint8_t *p = row + (size_t)group * 5u;
    return (uint16_t)(((uint16_t)p[lane] << 2) | ((p[4] >> (lane * 2u)) & 3u));
}

/* Result words 0..79 are five counters per phase (count, mismatches,
   max-error, normalized sum, normalized sum-of-squares). Words 80..86 count
   same-index RAW16 values matching each right-shift 0..6. Word 87 counts
   changed pre/post phases, 88 counts post values above 10 bits, 89 total,
   90 total mismatches, 91 global maximum absolute error. */
int mode15_probe_compare(const uint64_t *before,
                         const uint16_t *normalized16, size_t raw_bytes,
                         const uint8_t *mipi10, size_t mipi_bytes,
                         uint32_t width, uint32_t height,
                         size_t raw_stride, size_t mipi_stride,
                         uint64_t *result) {
    if (!result) return 0;
    volatile uint64_t *result_init = result;
    for (unsigned i = 0; i < MODE15_RESULT_WORDS; ++i) result_init[i] = 0;
    if (!before || !normalized16 || !mipi10 || ((uintptr_t)normalized16 & 1u) ||
        (raw_stride & 1u)) return 0;
    const size_t raw_row_bytes = (size_t)width * sizeof(uint16_t);
    const size_t mipi_row_bytes = (size_t)(width / 4u) * 5u;
    if (!mode15_shape_ok(width, height, raw_stride, raw_bytes, raw_row_bytes) ||
        !mode15_shape_ok(width, height, mipi_stride, mipi_bytes, mipi_row_bytes)) return 0;

    uint16_t minv[MODE15_PHASES], maxv[MODE15_PHASES];
    volatile uint16_t *min_init = minv;
    volatile uint16_t *max_init = maxv;
    for (unsigned p = 0; p < MODE15_PHASES; ++p) {
        min_init[p] = 0xffffu;
        max_init[p] = 0;
    }
    uint64_t above10bit = 0, total = 0, total_mismatch = 0, global_max_error = 0;
    for (uint32_t y = 0; y < height; ++y) {
        const uint16_t *raw_row = (const uint16_t *)((const uint8_t *)normalized16 + (size_t)y * raw_stride);
        const uint8_t *packed_row = mipi10 + (size_t)y * mipi_stride;
        for (uint32_t x = 0; x < width; ++x) {
            const unsigned phase = ((y & 3u) << 2) | (x & 3u);
            const uint16_t raw = raw_row[x];
            const uint16_t packed = mode15_unpack10(packed_row, x);
            const uint32_t error = raw > packed ? (uint32_t)(raw - packed) : (uint32_t)(packed - raw);
            const unsigned base = phase * 5u;
            ++result[base];
            result[base + 3u] += raw;
            result[base + 4u] += (uint64_t)raw * raw;
            if (raw < minv[phase]) minv[phase] = raw;
            if (raw > maxv[phase]) maxv[phase] = raw;
            if (raw > 1023u) ++above10bit;
            if (raw != packed) {
                ++result[base + 1u];
                ++total_mismatch;
                if (error > result[base + 2u]) result[base + 2u] = error;
            }
            if (error > global_max_error) global_max_error = error;
            if (raw == packed) {
                ++result[80u];
                if (raw == 0)
                    for (unsigned shift = 1; shift <= 6; ++shift) ++result[80u + shift];
            } else {
                for (unsigned shift = 1; shift <= 6; ++shift)
                    if ((raw >> shift) == packed) ++result[80u + shift];
            }
            ++total;
        }
    }
    uint64_t changed_phases = 0;
    for (unsigned p = 0; p < MODE15_PHASES; ++p) {
        const unsigned base = p * 5u;
        if (before[base] != result[base] ||
            before[base + 1u] != result[base + 3u] ||
            before[base + 2u] != result[base + 4u] ||
            before[base + 3u] != minv[p] ||
            before[base + 4u] != maxv[p]) ++changed_phases;
    }
    result[87] = changed_phases;
    result[88] = above10bit;
    result[89] = total;
    result[90] = total_mismatch;
    result[91] = global_max_error;
    return 1;
}`;
const cm=new CModule(nativeSource+'\n'+rawpackPairSource);
const mode15Measure=new NativeFunction(cm.mode15_probe_measure,'int',['pointer','ulong','uint','uint','ulong','pointer']);
const mode15Compare=new NativeFunction(cm.mode15_probe_compare,'int',['pointer','pointer','ulong','pointer','ulong','uint','uint','ulong','ulong','pointer']);
const swap=new NativeFunction(cm.raw_cfa_full_tile,'int',['pointer','ulong','uint','uint','ulong']);
const phaseShift=new NativeFunction(cm.raw_cfa_phase_shift,'int',['pointer','ulong','uint','uint','ulong']);
const phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x,'int',['pointer','ulong','uint','uint','ulong']);
const prop=new NativeFunction(Module.getGlobalExportByName('__system_property_get'),'int',['pointer','pointer']);
const propName=Memory.allocUtf8String('ro.product.device'),propValue=Memory.alloc(128);
const coreIds={"pandora":"e3 a2 87 eb 46 e3 0f ff d5 ec 38 7c f6 bb fd 85"};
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
const stats={runs:0,converted:0,rejected:0,skipped:0,mode15Pairs:0,mode15Refused:0};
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
function refuseMode15(stage,e){stats.mode15Refused++;emit({event:'raw-cfa-mode15-pair-refused',stage,reason:String(e.message||e)});}
const tbiMask=ptr('0x00ffffffffffffff');
function describeMode15(object,owner){
 need(!object.isNull()&&!owner.isNull(),'mode15 null buffer/owner');
 const dims=shape(object),data=object.add(0x28).readPointer(),fd=object.add(0x30).readS32(),owners=Number(owner.add(8).readS64().toString())+1;
 need(dims.every(v=>Number.isSafeInteger(v)&&v>0&&v<=16384),'mode15 shape bounds');
 const bytes=dims[0]*dims[1]*2;need(bytes<=128*1024*1024&&!data.isNull()&&fd>=0,'mode15 buffer bounds/fd');
 const lookup=data.and(tbiMask),range=Process.findRangeByAddress(lookup),last=Process.findRangeByAddress(lookup.add(bytes-1));
 need(range&&last&&last.base.equals(range.base)&&range.protection.includes('r')&&lookup.compare(range.base)>=0&&lookup.add(bytes).compare(range.base.add(range.size))<=0,'mode15 readable mapped span');
 return{object,owner,dims,data,fd,bytes,owners};
}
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
    // Pandora main mode2 reuses the verified 238 XY saved-output contract; keep exact runtime rawType and shape gates.
    // Every caller, physical Bayer, codec and output ownership guard below remains required.
   const diagnosticMode15=actualDevice==='pandora'&&p.sensorType===1&&p.sensorMode===15&&p.rawType===0&&p.width===4096&&p.height===3072;
   this.diagnosticMode15=diagnosticMode15;
   if((!(actualDevice==='pandora'&&((p.sensorType===1&&(p.sensorMode===0||p.sensorMode===2))||(p.sensorType===2&&p.sensorMode===0)))&&!diagnosticMode15)||p.rawType!==0||p.width!==4096||p.height!==3072){skip('unsupported sensor/lens/mode/dimensions');return;}
   const savedOutputContract=actualDevice==='pandora'?savedOutputContracts.find(r=>r.sensorType===p.sensorType&&r.sensorMode===p.sensorMode&&r.rawType===p.rawType&&r.width===p.width&&r.height===p.height)||null:null;
   if(s.add(0x444).readS32()!==4096||s.add(0x440).readS32()!==3072||s.add(0x400).readS32()!==4096){skip('unsupported run dimensions/stride');return;}
   need(s.add(0x454).readS32()===0,'physical RGGB');
   need(s.add(0xa8).readPointer().isNull()&&s.add(0xb8).readPointer().isNull(),'unexpected encoder/decoder path');
   const black=Array.from({length:4},(_,i)=>s.add(0x404+4*i).readS32()),white=Array.from({length:4},(_,i)=>s.add(0x414+4*i).readS32());
   emit({event:'raw-cfa-input-levels',capture:id,black,white});
   // RawPack owns normalization. The lossless tile permutation does not require
   // equal channel levels; high ISO produces legitimate per-channel rounding.
   need(black.every((v,i)=>Number.isInteger(v)&&Number.isInteger(white[i])&&v>=0&&v<white[i]&&white[i]<=65535),'valid original RAW16 black/white channels');
   this.run={id,self:s,sensorType:p.sensorType,sensorMode:p.sensorMode,savedOutputContract,diagnosticMode15,black:black[0],white:white[0],converted:false,mode15PairStarted:false,claim:null};runs.set(thread,this.run);stats.runs++;
  }catch(e){if(this.diagnosticMode15)refuseMode15('run',e);else reject('run',e);}
 },onLeave(){if(!this.run)return;const c=this.run;if(c.claim)claims.delete(c.claim);if(runs.get(this.thread)===c)runs.delete(this.thread);}}));
 hooks.push(Interceptor.attach(m.base.add(0x44450),{onEnter(args){
  if(stopped||!armed)return;
  const thread=Process.getCurrentThreadId(),c=runs.get(thread);if(!c)return;
  try{
   need(!c.converted&&this.returnAddress.equals(m.base.add(0x4bf24)),'unique RawPack caller');
   need(args[0].equals(c.self.add(0x98).readPointer()),'RawPack owner');
   need(args[2].toInt32()===c.black&&args[3].toInt32()===c.white,'RawPack matches original run black/white arguments');
   const raw=args[0],input=c.diagnosticMode15?describeMode15(raw.add(0x20).readPointer(),raw.add(0x28).readPointer()):describe(raw.add(0x20).readPointer(),raw.add(0x28).readPointer()),output=c.diagnosticMode15?describeMode15(raw.add(0x30).readPointer(),raw.add(0x38).readPointer()):describe(raw.add(0x30).readPointer(),raw.add(0x38).readPointer());
   need(input.dims[0]===3072&&input.dims[1]===4096&&input.bytes===25165824,'RAW16 shape');
   need(output.dims[0]===3072&&output.dims[1]===2560&&output.bytes===15728640,'MIPI10 shape');
   need(!input.object.equals(output.object)&&input.fd!==output.fd&&(input.data.compare(output.data.add(output.bytes))>=0||output.data.compare(input.data.add(input.bytes))>=0),'distinct nonoverlapping RAW buffers');
   need(output.object.equals(c.self.add(0x1a8).readPointer())&&output.owner.equals(c.self.add(0x1b0).readPointer()),'pipeline owns packed output');
   need(output.owners===2,'output reference contract: '+output.owners+' holders, expected pipeline + RawPack');
   if(c.diagnosticMode15&&c.mode15PairStarted){refuseMode15('pack-enter',Error('mode15 RawPack pair already observed'));return;}
   const key=output.fd+':'+output.data;need(!claims.has(key),'output concurrently claimed');claims.add(key);c.claim=key;
   if(c.diagnosticMode15){
    const before=Memory.alloc(80*8);
    need(mode15Measure(input.data,input.bytes,input.dims[1],input.dims[0],input.dims[1]*2,before)===1,'mode15 pre-normalization bounded sample');
    c.mode15PairStarted=true;
    this.contract={c,raw,input,output,diagnosticMode15:true,before};
   }else this.contract={c,raw,input,output,diagnosticMode15:false};
  }catch(e){if(c.diagnosticMode15)refuseMode15('pack-enter',e);else reject('pack-enter',e);}
 },onLeave(ret){
  if(stopped||!armed||!this.contract)return;
  const q=this.contract;
  try{
   need(ret.toInt32()===0,'RawPack completed synchronously with success');need(runs.get(Process.getCurrentThreadId())===q.c,'RawPack active run changed');need(!q.c.converted,'already transformed');
   const now=q.diagnosticMode15?describeMode15(q.raw.add(0x30).readPointer(),q.raw.add(0x38).readPointer()):describe(q.raw.add(0x30).readPointer(),q.raw.add(0x38).readPointer());
   need(now.object.equals(q.output.object)&&now.owner.equals(q.output.owner)&&now.data.equals(q.output.data)&&now.fd===q.output.fd&&now.bytes===q.output.bytes&&now.owners===2,'packed output ownership changed');
   need(q.c.self.add(0x454).readS32()===0,'physical CFA changed');
   if(q.diagnosticMode15){
    need(q.input.object.equals(q.raw.add(0x20).readPointer())&&q.input.owner.equals(q.raw.add(0x28).readPointer()),'mode15 RAW16 shared ownership changed');
    const inputNow=describeMode15(q.raw.add(0x20).readPointer(),q.raw.add(0x28).readPointer());
    need(inputNow.object.equals(q.input.object)&&inputNow.owner.equals(q.input.owner)&&inputNow.data.equals(q.input.data)&&inputNow.fd===q.input.fd&&inputNow.bytes===q.input.bytes&&inputNow.dims[0]===q.input.dims[0]&&inputNow.dims[1]===q.input.dims[1],'mode15 normalized RAW16 buffer changed');
    const result=Memory.alloc(92*8);
    need(mode15Compare(q.before,inputNow.data,inputNow.bytes,now.data,now.bytes,inputNow.dims[1],inputNow.dims[0],inputNow.dims[1]*2,now.dims[1]*2,result)===1,'mode15 bounded normalized-to-MIPI comparison');
    const words=Array.from({length:92},(_,i)=>Number(result.add(i*8).readU64().toString()));
    const phaseCounts=[],phaseMismatches=[],phaseMaxError=[];
    for(let phase=0;phase<16;phase++){const base=phase*5;phaseCounts.push(words[base]);phaseMismatches.push(words[base+1]);phaseMaxError.push(words[base+2]);}
    emit({event:'raw-cfa-mode15-pair',capture:q.c.id,sensorType:q.c.sensorType,sensorMode:q.c.sensorMode,rawType:0,width:inputNow.dims[1],height:inputNow.dims[0],raw16Bytes:inputNow.bytes,raw16StrideBytes:inputNow.dims[1]*2,mipi10Bytes:now.bytes,mipi10StrideBytes:now.dims[1]*2,phaseCounts,phaseMismatchCounts:phaseMismatches,phaseMaxError,sameIndexRightShiftMatches:words.slice(80,87),prePostChangedPhaseCount:words[87],postValuesAbove10bit:words[88],sampleCount:words[89],mismatchCount:words[90],maxAbsoluteError:words[91],probeModifiedInput:false,rawpackNormalizationObserved:words[87]>0,outputTransformed:false});
    stats.mode15Pairs++;
    return;
   }
   const isUltra=q.c.sensorType===2;const isMainMode0=actualDevice==='pandora'&&q.c.sensorType===1&&q.c.sensorMode===0;const hasSavedPhaseShift=q.c.savedOutputContract&&q.c.savedOutputContract.transform==='phase-shift';const isMainPhaseShift=isMainMode0||!!hasSavedPhaseShift;const transform=isUltra?phaseShiftX:(isMainPhaseShift?phaseShift:swap);const start=Date.now();need(transform(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');
   q.c.converted=true;stats.converted++;
   const outputBayer=q.c.savedOutputContract?q.c.savedOutputContract.savedOutputBayer:(isUltra?1:2);
   emit({event:'raw-cfa-layout-converted',capture:q.c.id,sensorType:q.c.sensorType,sensorMode:q.c.sensorMode,inputCfa:'RGGB',outputCfa:['RGGB','GRBG','BGGR','GBRG'][outputBayer],byteCount:now.bytes,fd:now.fd,outputHolders:now.owners,durationMs:Date.now()-start,layout:isUltra?'phase shift X':(isMainPhaseShift?'phase shift XY':'full CFA tile-layout'),allSampleValuesPreserved:!isUltra&&!isMainPhaseShift,phaseOffset:isUltra?[1,0]:(isMainPhaseShift?[1,1]:null),edgePolicy:isUltra||isMainPhaseShift?'reflect101':null,interiorSamplesExact:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true});
  }catch(e){if(this.contract&&this.contract.diagnosticMode15)refuseMode15('pack-leave',e);else reject('pack-leave',e);}
 }}));
 emit({event:'raw-cfa-layout-ready',pid:Process.id,scope,armed,persistent:true,waitingSource:false,mode15DiagnosticOnly:true});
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
