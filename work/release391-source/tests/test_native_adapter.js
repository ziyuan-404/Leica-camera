const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root='/Volumes/d/18pm_camera/';
const elf=fs.readFileSync(root+'work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.mialgoallinone.so');
class Pointer {
 constructor(i){this.i=i;} add(n){return new Pointer(this.i+Number(n));} equals(p){return this.i===p.i;}
 readU8(){return elf.readUInt8(this.i)} readU16(){return elf.readUInt16LE(this.i)} readU32(){return elf.readUInt32LE(this.i)} readU64(){return elf.readBigUInt64LE(this.i)}
 readByteArray(n){const b=elf.subarray(this.i,this.i+n);return b.buffer.slice(b.byteOffset,b.byteOffset+b.length)}
}
const syms={'_ZN20MiAlgoAllinOnePlugin25initMialgoAiAllinOneParasEP10CreateInfo':0x25f8c,'_ZN20MiAlgoAllinOnePlugin9isEnabledE9MiaParams':0x26218,'_ZN20MiAlgoAllinOnePlugin7destroyEv':0x437b4};
const exact='/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so';
for(const profile of ['popsicle','pudding','myron']){
 const file=root+'work/remote-multidevice391-20261104/profiles/'+profile+'-os4060/scripts/native.js';const src=fs.readFileSync(file,'utf8');
 const start=src.indexOf('// Exact Nezha .28 source-AIO adapter.');const end=src.indexOf('rpc.exports={load(){const values=trialLoads.map(load=>load());',start);assert(start>0&&end>start);
 assert(src.indexOf('trialStops.push([\'m10r_bokeh_source_aio.js\'')<end);assert(src.indexOf('MiAlgoAllInOnePlugin',start)===-1);
 for(const broken of [false,true]){
  const loads=[],stops=[],sent=[],attached=[];
  const module={path:exact,base:new Pointer(0),size:elf.length,getExportByName(n){if(broken)throw Error('missing export');assert(n in syms,n);return new Pointer(syms[n])}};
  const ctx={trialLoads:loads,trialStops:stops,Process:{enumerateModules:()=>[module]},Interceptor:{attach(p,h){const o={p,h,detached:false,detach(){this.detached=true}};attached.push(o);return o}},send:x=>sent.push(x),ptr:x=>new Pointer(Number(x)),console,Uint8Array,Number,Array,Set,Error};
  vm.runInNewContext(src.slice(start,end),ctx);assert.equal(loads.length,1);
  if(broken){assert.throws(()=>loads[0](),/missing export/);assert.equal(stops.length,0);assert(sent.some(x=>x.event==='legend-aio-source-disabled'));}
  else {const r=loads[0]();assert(r.installed);assert.equal(attached.length,3);assert.equal(stops.length,1);stops[0][1]();assert(attached.every(x=>x.detached));}
 }
 console.log('PASS '+profile+': exact source ELF/exports, callback scope, failure closed, hook cleanup');
}
