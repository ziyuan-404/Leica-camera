'use strict';
// Independent source-manager queries only; never route an ISP request.
const captureToneNames=['tmc202_sw_v2','gtm133_ofe_v2','ltm21_ofe_v2','gamma152_ofe_v2','tdl13_ipe_v2','ltm21_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','cv122_ipe_v2'];
function captureToneModes(profile,stage,submode){return [[0,0],[1,1],[2,1],[3,profile],[4,stage],[5,submode],[6,0],[7,0]];}
if(typeof Process==='undefined') {
  const assert=require('assert');assert.strictEqual(new Set(captureToneNames).size,9);
  assert.deepStrictEqual(captureToneModes(8,51,112),[[0,0],[1,1],[2,1],[3,8],[4,51],[5,112],[6,0],[7,0]]);
  assert.strictEqual(captureToneModes(7,36,118)[3][1],7);assert.strictEqual(captureToneModes(8,36,88)[5][1],88);
  console.log(JSON.stringify({passed:true,names:9,profiles:2,paths:3,expectedQueries:54,pipelineChanged:false}));
} else {
  const core=Process.getModuleByName('camera.qcom.core.so'),iq=Process.getModuleByName('libhwliqinterface2.so');
  for(const [m,off] of [[core,0x5fa520],[iq,0x204240]]){
    const p=m.base.add(off);if(p.readU32()!==0xd503233f||p.add(0x28).readU32()!==0xaa0403fc||p.add(0x30).readU32()!==0x2a0303f5||p.add(0x34).readU32()!==0xaa0203f6)throw new Error('GetModule ABI guard');
  }
  if(core.base.add(0x15f53d4).readU32()!==0xf900801f)throw new Error('Manager layout guard');
  const prefix='_ZN4CamX17TuningDataManager';
  function fn(suffix,ret,types){return new NativeFunction(core.getExportByName(prefix+suffix),ret,types);}
  const ctor=fn('C2Ev','void',['pointer']),init=fn('10InitializeEPNS_27TuningDataManagerCreateInfoE','int',['pointer','pointer']);
  const load=fn('17LoadTunedDataFileEPKc','int',['pointer','pointer']),parse=fn('19CreateTunedModeTreeEv','int',['pointer']);
  const treeOf=fn('12GetChromatixEv','pointer',['pointer']),dtor=fn('D2Ev','void',['pointer']);
  const getters=[core.base.add(0x5fa520),iq.base.add(0x204240)].map(p=>new NativeFunction(p,'pointer',['pointer','pointer','pointer','uint','pointer']));
  const object=Memory.alloc(0x110),info=Memory.alloc(4),results=[];let destroyed=false;
  object.writeByteArray(new Uint8Array(0x110));info.writeU32(0);ctor(object);
  try{
    if(init(object,info)!==0||load(object,Memory.allocUtf8String('/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin'))!==0||parse(object)!==0)throw new Error('Source parse failed');
    const tree=treeOf(object);if(tree.isNull()||tree.add(0x18).readU8()!==1)throw new Error('Invalid source tree');
    for(const profile of [7,8])for(const [stage,submode] of [[51,112],[36,118],[36,88]]){
      const modes=captureToneModes(profile,stage,submode),nativeModes=Memory.alloc(64);
      for(let i=0;i<8;i++){nativeModes.add(i*8).writeU32(modes[i][0]);nativeModes.add(i*8+4).writeU32(modes[i][1]);}
      for(const name of captureToneNames){
        const key=Memory.allocUtf8String(name),a=getters[0](tree,key,nativeModes,8,ptr(0));if(a.isNull())throw new Error('Source module missing '+profile+':'+stage+':'+submode+':'+name);
        const b=getters[1](tree,key,nativeModes,8,a);if(!a.equals(b))throw new Error('Cross-library module mismatch '+name);
        const vtable=a.readPointer(),module=Process.findModuleByAddress(vtable);
        const result={profile,name,modes,module:a.toString(),vtableModule:module&&module.name,vtableOffset:module?vtable.sub(module.base).toString():null,header68:Array.from(new Uint8Array(a.add(0x68).readByteArray(64))),crossLibraryMatch:true};
        results.push(result);send({event:'original-capture-tone-module',...result});
      }
    }
  }finally{dtor(object);destroyed=true;}
  if(results.length!==54)throw new Error('Expected 54 capture tone queries');
  send({event:'original-capture-tone-ready',queries:results.length,managersDestroyed:destroyed,pipelineChanged:false});
  rpc.exports={stop(){return {queries:results.length,results,managersDestroyed:destroyed,pipelineChanged:false};}};
}
