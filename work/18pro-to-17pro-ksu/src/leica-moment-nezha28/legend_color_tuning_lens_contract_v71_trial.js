'use strict';
// v71: existing first-wide routing plus bounded read-only CV ownership observations.
// All managers/listeners survive until the owned provider restart; no destructor on stop.
const core=Process.getModuleByName('camera.qcom.core.so'),iq=Process.getModuleByName('libhwliqinterface2.so');
const address=iq.base.add(0x204240);
if(address.readU32()!==0xd503233f||address.add(0x28).readU32()!==0xaa0403fc||address.add(0x30).readU32()!==0x2a0303f5||address.add(0x34).readU32()!==0xaa0203f6||core.base.add(0x15f53d4).readU32()!==0xf900801f)throw new Error('Native ABI guard');
const lensContractSpec={
 core:{path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'e5af556a7bfd9e1adea21efef7ac64df',vtable:0x1612230,ctor:0xaf4330,ctorVtableHead:'e85800d008c10891'},
 iq:{path:'/odm/lib64/libhwliqinterface2.so',buildId:'dcf56c7f62c0709a9900d97acacd0199',vtable:0xfe4ab8,ctor:0x293790,ctorVtableHead:'886a00b008e12a91'},
 maxSelections:64
};
// Reuse v68's bounded readable-range and loaded GNU Build ID checks.
function lensContractCheck(p,n,alignment=1){
 if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
 const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned read');
 let cursor=a,end=a.add(n);for(let i=0;i<8;i++){
  const r=Process.findRangeByAddress(cursor);if(!r||!r.protection.includes('r')||cursor.compare(r.base)<0)throw new Error('Unreadable range');
  const limit=r.base.add(r.size);if(cursor.compare(limit)>=0)throw new Error('Empty range');if(end.compare(limit)<=0)return p;cursor=limit;
 }throw new Error('Read span bound');
}
function lensContractString(p,n){const b=new Uint8Array(lensContractCheck(p,n).readByteArray(n)),end=b.indexOf(0);if(end<0)throw new Error('String bound');return String.fromCharCode(...b.subarray(0,end));}
function lensContractHex(p,n){return Array.from(new Uint8Array(lensContractCheck(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
function lensContractBuildId(m){
 const b=lensContractCheck(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
 const off=Number(b.add(32).readU64()),sz=b.add(54).readU16(),count=b.add(56).readU16();
 if(!Number.isSafeInteger(off)||off<0||off>4096||sz!==56||count>32)throw new Error('ELF header bounds');
 for(let i=0;i<count;i++){
  const ph=lensContractCheck(b.add(off+i*sz),56,8);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bounds');
  const notes=lensContractCheck(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return lensContractHex(p.add(16),d);j+=next;}
 }throw new Error('Build ID absent');
}
for(const [key,m] of [['core',core],['iq',iq]]){
 const spec=lensContractSpec[key];if(m.path!==spec.path||lensContractBuildId(m)!==spec.buildId||lensContractHex(m.base.add(spec.ctor+0x28),8)!==spec.ctorVtableHead)throw new Error('CV exact loaded identity '+key);
}
const lensContractRows=[],lensContractSeen=new Set();let lensContractErrors=0,stopped=false;
function lensContractRead(module,selection,role){
 const key=JSON.stringify([role,selection.modes,selection.targetTree,module.toString()]);
 if(lensContractSeen.has(key)||lensContractSeen.size>=lensContractSpec.maxSelections)return;
 lensContractSeen.add(key);
 const row={role,...selection,module:module.toString(),moduleRead:false,argumentsChanged:role==='wide-source',wallMs:Date.now(),canonicalDefinitionOnly:true,ownerNodeAliasesNotEnumerated:true};
 try{
  const p=lensContractCheck(module,0x70,8),vtable=p.readPointer();
  row.vtable=vtable.toString();row.typeOwner=Object.entries(lensContractSpec).find(([k,s])=>k!=='maxSelections'&&vtable.equals((k==='core'?core:iq).base.add(s.vtable)))?.[0]||null;
  if(!row.typeOwner)throw new Error('CV vtable type mismatch');
  row.moduleName=lensContractString(p.add(8).readPointer(),13);
  if(row.moduleName!=='cv122_ipe_v2')throw new Error('CV module name mismatch');
  row.schema=[p.add(0x20).readU16(),p.add(0x22).readU16(),p.add(0x24).readU32()];
  if(JSON.stringify(row.schema)!=='[1,2,2]')throw new Error('CV schema mismatch');
  row.moduleId=p.add(0x68).readU32();row.moduleRead=true;
  const data=lensContractCheck(p.add(0x30).readPointer(),0x38,8),list=lensContractCheck(data.add(0x20).readPointer(),8,8);
  row.moduleData=data.toString();row.ownerTree=data.add(0x30).readPointer().toString();
  let node=list.readPointer();row.canonicalDefinitionNode=node.toString();row.canonicalDefinitionPath=[];const seen=new Set();
  while(!node.isNull()){
   if(seen.has(node.toString())||seen.size>=16)throw new Error('CV parent path bound/cycle');seen.add(node.toString());
   const n=lensContractCheck(node,0x20,8);row.canonicalDefinitionPath.unshift({node:node.toString(),parameterId:n.readU32(),kind:n.add(4).readU16(),value:n.add(6).readU16()});node=n.add(0x18).readPointer();
  }
  row.ownerTreeMatchesQuery=row.ownerTree===(role==='wide-source'?tree.toString():selection.targetTree);
  row.queryModesUnmodified=true;
 }catch(e){lensContractErrors++;row.error=String(e);}
 lensContractRows.push(row);send({event:'lens-contract-cv-selection',...row});
}
const allowed=new Set(['cv122_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','tdl13_ipe_v2','ltm21_ipe_v2','ltm21_ofe_v2','tmc202_sw_v2','gtm133_ofe_v2','gamma152_ofe_v2']);
function profileOf(modes){const feature=modes.find(([kind])=>kind===3);return feature&&(feature[1]===7||feature[1]===8)?feature[1]:null;}
if(profileOf([[3,8]])!==8||profileOf([[3,7]])!==7||profileOf([[3,0]])!==null||profileOf([])!==null||allowed.has('lsc51_ofe_v2'))throw new Error('Routing self-check');
const prefix='_ZN4CamX17TuningDataManager';
function fn(suffix,ret,types){return new NativeFunction(core.getExportByName(prefix+suffix),ret,types);}
const ctor=fn('C2Ev','void',['pointer']),init=fn('10InitializeEPNS_27TuningDataManagerCreateInfoE','int',['pointer','pointer']);
const load=fn('17LoadTunedDataFileEPKc','int',['pointer','pointer']),parse=fn('19CreateTunedModeTreeEv','int',['pointer']);
const treeOf=fn('12GetChromatixEv','pointer',['pointer']);
const calloc=new NativeFunction(Module.getGlobalExportByName('calloc'),'pointer',['ulong','ulong']);
// Native allocation deliberately survives script unloading if ISP keeps a pointer.
// ponytail: one trial manager retained until provider restart after any redirection.
const object=calloc(1,0x110);if(object.isNull())throw new Error('Allocation failed');
const info=Memory.alloc(4);info.writeU32(0);ctor(object);
let tree;
try{
 if(init(object,info)!==0||load(object,Memory.allocUtf8String('/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin'))!==0||parse(object)!==0)throw new Error('Source parse failed');
 tree=treeOf(object);if(tree.isNull()||tree.add(0x18).readU8()!==1)throw new Error('Invalid source tree');
}catch(e){throw new Error('Source manager retained; restart provider: '+e);}
let changed=0,errors=0,skippedTree=0,targetTree=null;const seen=new Set();
const skippedSelections=new Set();
const hook=Interceptor.attach(address,{
 onEnter(args){if(stopped)return;try{
  const name=args[1].readUtf8String();if(name.length>64)throw new Error('Query name bound');if(!allowed.has(name))return;
  const count=args[3].toUInt32();if(count<1||count>16)throw new Error('Mode count bound');
  lensContractCheck(args[2],8*count,4);
  const modes=[];for(let i=0;i<count;i++)modes.push([args[2].add(8*i).readU32(),args[2].add(8*i+4).readU32()]);
  const profile=profileOf(modes);if(profile===null)return;
  // Trial starts at verified 1x; never apply its wide tuning to another tree.
  if(targetTree===null)targetTree=args[0];
  if(!args[0].equals(targetTree)){
   skippedTree++;
   if(name==='cv122_ipe_v2')this.lensContractSkipped={name,profile,modes,targetTree:args[0].toString()};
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
  if(stopped)return;
  if(this.skippedSelection)send({event:'target-color-skipped',...this.skippedSelection,module:result.toString(),moduleRead:false,argumentsChanged:false});
  if(this.lensContractSkipped)lensContractRead(result,this.lensContractSkipped,'target-skipped');
  if(this.selection){
  if(result.isNull()){errors++;send({event:'color-routing-null',...this.selection});return;}
  const key=JSON.stringify(this.selection);
  if(!seen.has(key)){seen.add(key);send({event:'original-color-selected',...this.selection,sourceTree:tree.toString(),module:result.toString()});}
  if(this.selection.name==='cv122_ipe_v2')lensContractRead(result,this.selection,'wide-source');
 }}
});
send({event:'color-routing-ready',allowed:Array.from(allowed),sourceTree:tree.toString()});
rpc.exports={stop(){stopped=true;return {changed,errors,skippedTree,targetTree:targetTree&&targetTree.toString(),managerRetainedUntilProviderRestart:true,allowed:Array.from(allowed),lensContractRows,lensContractErrors,retainedListeners:1,detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,stopNativeReads:false,stopNativeCalls:false};}};
