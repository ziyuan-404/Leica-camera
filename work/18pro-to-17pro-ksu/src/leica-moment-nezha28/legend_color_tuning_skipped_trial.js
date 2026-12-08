'use strict';
// Bounded wide-camera trial. Original typed data only, no copied coefficients.
const core=Process.getModuleByName('camera.qcom.core.so'),iq=Process.getModuleByName('libhwliqinterface2.so');
const address=iq.base.add(0x204240);
if(address.readU32()!==0xd503233f||address.add(0x28).readU32()!==0xaa0403fc||address.add(0x30).readU32()!==0x2a0303f5||address.add(0x34).readU32()!==0xaa0203f6||core.base.add(0x15f53d4).readU32()!==0xf900801f)throw new Error('Native ABI guard');
const allowed=new Set(['cv122_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','tdl13_ipe_v2','ltm21_ipe_v2','ltm21_ofe_v2','tmc202_sw_v2','gtm133_ofe_v2','gamma152_ofe_v2']);
function profileOf(modes){const feature=modes.find(([kind])=>kind===3);return feature&&(feature[1]===7||feature[1]===8)?feature[1]:null;}
if(profileOf([[3,8]])!==8||profileOf([[3,7]])!==7||profileOf([[3,0]])!==null||profileOf([])!==null||allowed.has('lsc51_ofe_v2'))throw new Error('Routing self-check');
const prefix='_ZN4CamX17TuningDataManager';
function fn(suffix,ret,types){return new NativeFunction(core.getExportByName(prefix+suffix),ret,types);}
const ctor=fn('C2Ev','void',['pointer']),init=fn('10InitializeEPNS_27TuningDataManagerCreateInfoE','int',['pointer','pointer']);
const load=fn('17LoadTunedDataFileEPKc','int',['pointer','pointer']),parse=fn('19CreateTunedModeTreeEv','int',['pointer']);
const treeOf=fn('12GetChromatixEv','pointer',['pointer']),dtor=fn('D2Ev','void',['pointer']);
const calloc=new NativeFunction(Module.getGlobalExportByName('calloc'),'pointer',['ulong','ulong']);
const free=new NativeFunction(Module.getGlobalExportByName('free'),'void',['pointer']);
// Native allocation deliberately survives script unloading if ISP keeps a pointer.
// ponytail: one trial manager retained until provider restart after any redirection.
const object=calloc(1,0x110);if(object.isNull())throw new Error('Allocation failed');
const info=Memory.alloc(4);info.writeU32(0);ctor(object);
let tree;
try{
 if(init(object,info)!==0||load(object,Memory.allocUtf8String('/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin'))!==0||parse(object)!==0)throw new Error('Source parse failed');
 tree=treeOf(object);if(tree.isNull()||tree.add(0x18).readU8()!==1)throw new Error('Invalid source tree');
}catch(e){dtor(object);free(object);throw e;}
let changed=0,errors=0,skippedTree=0,targetTree=null;const seen=new Set();
const skippedSelections=new Set();
const hook=Interceptor.attach(address,{
 onEnter(args){try{
  const name=args[1].readUtf8String();if(!allowed.has(name))return;
  const count=args[3].toUInt32();if(count<1||count>16)throw new Error('Mode count bound');
  const modes=[];for(let i=0;i<count;i++)modes.push([args[2].add(8*i).readU32(),args[2].add(8*i+4).readU32()]);
  const profile=profileOf(modes);if(profile===null)return;
  // Trial starts at verified 1x; never apply its wide tuning to another tree.
  if(targetTree===null)targetTree=args[0];
  if(!args[0].equals(targetTree)){
   skippedTree++;
   if(name==='cv122_ipe_v2'&&skippedSelections.size<16){
    const selection={name,profile,modes,targetTree:args[0].toString()},key=JSON.stringify(selection);
    if(!skippedSelections.has(key)){skippedSelections.add(key);this.skippedSelection={...selection,wallMs:Date.now()};}
   }
   return;
  }
  this.selection={name,profile,modes,targetTree:args[0].toString()};
  args[0]=tree;changed++;
 }catch(e){errors++;send({event:'color-routing-error',error:String(e)});}},
 onLeave(result){
  if(this.skippedSelection)send({event:'target-color-skipped',...this.skippedSelection,module:result.toString(),moduleRead:false,argumentsChanged:false});
  if(this.selection){
  if(result.isNull()){errors++;send({event:'color-routing-null',...this.selection});return;}
  const key=JSON.stringify(this.selection);
  if(!seen.has(key)){seen.add(key);send({event:'original-color-selected',...this.selection,sourceTree:tree.toString(),module:result.toString()});}
 }}
});
send({event:'color-routing-ready',allowed:Array.from(allowed),sourceTree:tree.toString()});
rpc.exports={stop(){hook.detach();if(changed===0){dtor(object);free(object);}return {changed,errors,skippedTree,targetTree:targetTree&&targetTree.toString(),managerRetainedUntilProviderRestart:changed>0,allowed:Array.from(allowed)};}};
