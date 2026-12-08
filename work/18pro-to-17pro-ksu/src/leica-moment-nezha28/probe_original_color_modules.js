'use strict';
// Native parsing/query only. No sensor tree, metadata or pipeline is changed.
const core=Process.getModuleByName('camera.qcom.core.so');
const iq=Process.getModuleByName('libhwliqinterface2.so');
for(const [m,off] of [[core,0x5fa520],[iq,0x204240]]){
 const p=m.base.add(off);
 if(p.readU32()!==0xd503233f||p.add(0x28).readU32()!==0xaa0403fc||p.add(0x30).readU32()!==0x2a0303f5||p.add(0x34).readU32()!==0xaa0203f6)throw new Error('GetModule ABI guard');
}
if(core.base.add(0x15f53d4).readU32()!==0xf900801f)throw new Error('Manager layout guard');
const prefix='_ZN4CamX17TuningDataManager';
function fn(suffix,ret,types){return new NativeFunction(core.getExportByName(prefix+suffix),ret,types);}
const ctor=fn('C2Ev','void',['pointer']),init=fn('10InitializeEPNS_27TuningDataManagerCreateInfoE','int',['pointer','pointer']);
const load=fn('17LoadTunedDataFileEPKc','int',['pointer','pointer']),parse=fn('19CreateTunedModeTreeEv','int',['pointer']);
const treeOf=fn('12GetChromatixEv','pointer',['pointer']),dtor=fn('D2Ev','void',['pointer']);
const getters=[core.base.add(0x5fa520),iq.base.add(0x204240)].map(p=>new NativeFunction(p,'pointer',['pointer','pointer','pointer','uint','pointer']));
const names=['cv122_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','tdl13_ipe_v2','ltm21_ipe_v2','ltm21_ofe_v2','tmc202_sw_v2'];
const object=Memory.alloc(0x110),info=Memory.alloc(4),results=[];
object.writeByteArray(new Uint8Array(0x110));info.writeU32(0);ctor(object);
try{
 if(init(object,info)!==0||load(object,Memory.allocUtf8String('/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin'))!==0||parse(object)!==0)throw new Error('Source parse failed');
 const tree=treeOf(object);if(tree.isNull()||tree.add(0x18).readU8()!==1)throw new Error('Invalid source tree');
 for(const profile of [7,8]){
  const modes=Memory.alloc(64);
  for(let i=0;i<8;i++){modes.add(8*i).writeU32(i);modes.add(8*i+4).writeU32(i===1?1:i===3?profile:i===4?36:0);}
  for(const name of names){
   const key=Memory.allocUtf8String(name),a=getters[0](tree,key,modes,8,ptr(0));
   if(a.isNull())throw new Error('Source module missing '+profile+':'+name);
   // Same previous parameter as the original caller: balances the first query.
   const b=getters[1](tree,key,modes,8,a);
   if(!a.equals(b))throw new Error('Cross-library module mismatch');
   const result={profile,name,module:a.toString(),vtable:a.readPointer().sub(core.base).toString(),header:Array.from(new Uint8Array(a.add(0x68).readByteArray(64))),crossLibraryMatch:true};
   results.push(result);send({event:'original-color-module',...result});
  }
 }
}finally{dtor(object);}
if(results.length!==14)throw new Error('Expected 14 original color modules');
rpc.exports={stop(){return {results,managersDestroyed:true,pipelineChanged:false};}};
