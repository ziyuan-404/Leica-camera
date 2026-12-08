'use strict';
// v77 candidate: exact registry lens routing; tele uses source binning indices only in a private query copy.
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
 const row={role,...selection,module:module.toString(),moduleRead:false,argumentsChanged:role.endsWith('-source'),wallMs:Date.now(),metadataAncestryRead:false,physicalLensIdentityProven:false};
 try{
  const p=lensContractCheck(module,0x70,8),vtable=p.readPointer();
  row.vtable=vtable.toString();row.typeOwner=Object.entries(lensContractSpec).find(([k,s])=>k!=='maxSelections'&&vtable.equals((k==='core'?core:iq).base.add(s.vtable)))?.[0]||null;
  if(!row.typeOwner)throw new Error('CV vtable type mismatch');
  row.moduleName=lensContractString(p.add(8).readPointer(),13);
  if(row.moduleName!=='cv122_ipe_v2')throw new Error('CV module name mismatch');
  row.schema=[p.add(0x20).readU16(),p.add(0x22).readU16(),p.add(0x24).readU32()];
  if(JSON.stringify(row.schema)!=='[1,2,2]')throw new Error('CV schema mismatch');
  row.moduleId=p.add(0x68).readU32();row.moduleRead=true;
  row.queryModesUnmodified=role!=='tele-source';row.originalTargetModeBytesUnmodified=true;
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
// Reuse the original manager construction for both unmodified source tuning files.
const sourceManagers=[];
function sourceTuningManager(lens,path){
 const object=calloc(1,0x110);if(object.isNull())throw new Error('Allocation failed');
 const held={lens,object,buffers:[],stage:'allocated'};sourceManagers.push(held);
 try{
  const info=Memory.alloc(4),filename=Memory.allocUtf8String(path);held.buffers.push(info,filename);info.writeU32(0);ctor(object);held.stage='constructed';
  if(init(object,info)!==0||load(object,filename)!==0||parse(object)!==0)throw new Error('Source parse failed');
  const tree=treeOf(object);if(tree.isNull()||lensContractCheck(tree.add(0x18),1).readU8()!==1)throw new Error('Invalid source tree');
  held.tree=tree;held.stage='parsed-retained';return tree;
 }catch(e){held.error=String(e);throw new Error('Source manager retained; restart provider: '+e);}
}
const sourceSpecs=[
 {lens:'wide',path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin',bytes:93853592,sha256:'31072ab8433ab2a50d9dc92f996f3c9136a9068e3af307efd3baa186ce6eb8e2',targetFile:'/odm/lib64/camera/com.qti.tuned.pandora_sunny_stx9500u_wide_ii.bin'},
 {lens:'ultra',path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-ultra.bin',bytes:19971340,sha256:'0a03025d626eea643c387197c0830bf19b1303f5b68c27a45bb5ef7db2cd4480',targetFile:'/odm/lib64/camera/com.qti.tuned.pandora_sunny_ov50m_ultra_i.bin'},
 {lens:'tele',path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-tele.bin',bytes:50122339,sha256:'09a2faccacb1518d8880a93061a968674583b1b4460fd2da6ad8f3c49c1fa9b3',targetFile:'/odm/lib64/camera/com.qti.tuned.pandora_ofilm_s5kjn5_tele_ii.bin'}
];
const sourceTrees=Object.fromEntries(sourceSpecs.map(s=>[s.lens,sourceTuningManager(s.lens,s.path)]));
let changed=0,errors=0,skippedTree=0,targetTree=null,registryReads=0;const seen=new Set();
const changedByLens={wide:0,ultra:0,tele:0},routeAttempts=new Set(),routeBindings=new Map(),skippedSelections=new Set();
function lensRouteFromSnapshot(target,snapshot){
 if(!snapshot||snapshot.stableRegistry!==true||snapshot.readOnly!==true||snapshot.nativeCalls!==false||!Array.isArray(snapshot.rows)||snapshot.rows.length<1||snapshot.rows.length>32)return null;
 const matches=snapshot.rows.filter(r=>r.tree===target);
 if(matches.length!==1)return null;const row=matches[0];
 if(row.error||row.nullTree!==false||row.absolutePath!==true||row.stablePointers!==true)return null;
 const source=sourceSpecs.find(s=>s.targetFile===row.storedModuleName);
 if(!source||snapshot.rows.filter(r=>r.storedModuleName===source.targetFile).length!==1)return null;
 return {lens:source.lens,targetFile:source.targetFile,registryManager:row.manager,registryIndex:row.index};
}
function sourceRouteFor(target){
 const key=target.toString();if(routeBindings.has(key))return routeBindings.get(key);
 if(routeAttempts.has(key)||routeAttempts.size>=16)return null;
 const registry=globalThis.nezha28SensorTuningRegistry;if(!registry||typeof registry.snapshot!=='function')return null;
 routeAttempts.add(key);registryReads++;
 const route=lensRouteFromSnapshot(key,registry.snapshot());if(!route)return null;
 const binding={...route,targetTree:key,sourceTree:sourceTrees[route.lens],boundWallMs:Date.now()};routeBindings.set(key,binding);
 if(binding.lens==='wide')targetTree=target;
 send({event:'color-routing-registry-bound',...route,targetTree:key,sourceTree:binding.sourceTree.toString(),boundWallMs:binding.boundWallMs,modeBytesChanged:false,fileHashesRequireHostVerification:true});
 return binding;
}
// Original configs identify equivalent 4:3/16:9 binning modes: target 1/8, source 4/15.
// No sensor metadata or calibration is changed. The synchronous getter borrows a private copy.
function sourceQueryModes(lens,modes){
 if(lens!=='tele')return modes;
 if(modes.length!==8||modes.some(([kind],i)=>kind!==i))return null;
 if(modes[0][1]!==0||modes[2][1]!==0||![7,8].includes(modes[3][1])||![0,7].includes(modes[4][1])||modes.slice(5).some(([,value])=>value!==0))return null;
 const sensor={1:4,8:15}[modes[1][1]];if(sensor===undefined)return null;
 return modes.map(([kind,value])=>[kind,kind===1?sensor:value]);
}
const hook=Interceptor.attach(address,{
 onEnter(args){if(stopped)return;try{
  const name=args[1].readUtf8String();if(name.length>64)throw new Error('Query name bound');if(!allowed.has(name))return;
  const count=args[3].toUInt32();if(count<1||count>16)throw new Error('Mode count bound');
  lensContractCheck(args[2],8*count,4);
  const modes=[];for(let i=0;i<count;i++)modes.push([args[2].add(8*i).readU32(),args[2].add(8*i+4).readU32()]);
  const profile=profileOf(modes);if(profile===null)return;
  const route=sourceRouteFor(args[0]);
  const sensorModes=modes.filter(([kind])=>kind===1);
  const queryModes=route?sourceQueryModes(route.lens,modes):null;
  if(!route||!queryModes||(route.lens==='ultra'&&(sensorModes.length!==1||sensorModes[0][1]!==1))){
   skippedTree++;
   if(name==='cv122_ipe_v2')this.lensContractSkipped={name,profile,modes,targetTree:args[0].toString()};
   if(name==='cv122_ipe_v2'&&skippedSelections.size<16){
    const selection={name,profile,modes,targetTree:args[0].toString()},key=JSON.stringify(selection);
    if(!skippedSelections.has(key)){skippedSelections.add(key);this.skippedSelection={...selection,wallMs:Date.now()};}
   }
   return;
  }
  this.selection={name,profile,modes,sourceQueryModes:queryModes,targetTree:args[0].toString(),sourceLens:route.lens,targetStoredFile:route.targetFile};this.sourceRoute=route;
  if(route.lens==='tele'){
   this.queryModeOwner=Memory.alloc(8*count);this.queryModeOwner.writeByteArray(args[2].readByteArray(8*count));
   this.queryModeOwner.add(12).writeU32(queryModes[1][1]);args[2]=this.queryModeOwner;
  }
  args[0]=route.sourceTree;changed++;changedByLens[route.lens]++;
 }catch(e){errors++;send({event:'color-routing-error',error:String(e)});}},
 onLeave(result){
  if(stopped)return;
  if(this.skippedSelection)send({event:'target-color-skipped',...this.skippedSelection,module:result.toString(),moduleRead:false,argumentsChanged:false});
  if(this.lensContractSkipped)lensContractRead(result,this.lensContractSkipped,'target-skipped');
  if(this.selection){
  if(result.isNull()){errors++;send({event:'color-routing-null',...this.selection});return;}
  const key=JSON.stringify(this.selection);
  if(!seen.has(key)){seen.add(key);send({event:'original-color-selected',...this.selection,sourceTree:this.sourceRoute.sourceTree.toString(),module:result.toString()});}
  if(this.selection.name==='cv122_ipe_v2')lensContractRead(result,this.selection,this.sourceRoute.lens+'-source');
 }}
});
send({event:'color-routing-ready',allowed:Array.from(allowed),sourceTree:sourceTrees.wide.toString(),sourceTrees:Object.fromEntries(Object.entries(sourceTrees).map(([k,v])=>[k,v.toString()])),sourceSpecs,sourceFilesRequireHostShaVerification:true,registryRequired:true,teleRoutingEnabled:true,targetModeBytesChanged:false,sourceQueryBinningMap:{1:4,8:15}});
rpc.exports={stop(){stopped=true;return {changed,changedByLens,errors,skippedTree,registryReads,registryAttemptedTrees:Array.from(routeAttempts),registryBindings:Array.from(routeBindings.values(),r=>({...r,sourceTree:r.sourceTree.toString()})),retainedSourceManagers:sourceManagers.map(r=>({lens:r.lens,object:r.object.toString(),tree:r.tree?r.tree.toString():null,stage:r.stage,error:r.error||null})),targetTree:targetTree&&targetTree.toString(),managerRetainedUntilProviderRestart:true,allowed:Array.from(allowed),lensContractRows,lensContractErrors,retainedListeners:1,detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,stopNativeReads:false,stopNativeCalls:false};}};
