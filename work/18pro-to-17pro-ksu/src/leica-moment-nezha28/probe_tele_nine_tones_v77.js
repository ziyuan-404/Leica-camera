'use strict';
// v73 independent source CV mode probe. No hook, sensor publication, argument redirect or new library.
// Native managers and returned modules are retained until the owned provider restart.
const lensToneSpec={
 core:{name:'camera.qcom.core.so',path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'e5af556a7bfd9e1adea21efef7ac64df',sha256:'07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a'},
 iq:{name:'libhwliqinterface2.so',path:'/odm/lib64/libhwliqinterface2.so',buildId:'dcf56c7f62c0709a9900d97acacd0199',sha256:'8ac33ee20a03924cc21a0efa8aad8656487afc79bda6a0edfb4ee7a9d559ef01'},
 exports:[
  ['C2Ev',0x15f53d0,'5f2403d51f8000f9c0035fd600000000','void',['pointer']],
  ['10InitializeEPNS_27TuningDataManagerCreateInfoE',0x15f4f00,'3f2303d5fd7bbca9fc0b00f9f65702a9','int',['pointer','pointer']],
  ['17LoadTunedDataFileEPKc',0x15f5470,'3f2303d5fd7bbda9f65701a9f44f02a9','int',['pointer','pointer']],
  ['19CreateTunedModeTreeEv',0x15f5590,'3f2303d5fd7bbda9fc5701a9f44f02a9','int',['pointer']],
  ['12GetChromatixEv',0x15f5570,'5f2403d5088040f9680000b4000140f9','pointer',['pointer']]],
 queries:[['core',0x5fa520],['iq',0x204240]],
 contexts:[{name:'preview',usecase:0,stage:7,submode:0},{name:'stage0',usecase:0,stage:0,submode:0}],
 names:["cv122_ipe_v2", "cc15_ipe_v2", "gamma152_ipe_v2", "tdl13_ipe_v2", "ltm21_ipe_v2", "ltm21_ofe_v2", "tmc202_sw_v2", "gtm133_ofe_v2", "gamma152_ofe_v2"],
 lenses:[
  {lens:'ultra',sensorModes:[1,4],path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-ultra.bin',bytes:19971340,sha256:'0a03025d626eea643c387197c0830bf19b1303f5b68c27a45bb5ef7db2cd4480'},
  {lens:'tele',sensorModes:[1,4,15],path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-tele.bin',bytes:50122339,sha256:'09a2faccacb1518d8880a93061a968674583b1b4460fd2da6ad8f3c49c1fa9b3'}],
 expectedVtables:{cc15_ipe_v2:0x1611db0,cv122_ipe_v2:0x1612230,gamma152_ipe_v2:0x1613550,gamma152_ofe_v2:0x1613550,gtm133_ofe_v2:0x1613eb0,ltm21_ipe_v2:0x16160c0,ltm21_ofe_v2:0x16160c0,tdl13_ipe_v2:0x1618fa0,tmc202_sw_v2:0x1619ae0}
};
function lensToneModes(profile,context,lens,sensorMode){if(profile!==7&&profile!==8)throw new Error('Profile bound');if(!lensToneSpec.contexts.includes(context))throw new Error('Context bound');if(!lensToneSpec.lenses.includes(lens)||!lens.sensorModes.includes(sensorMode))throw new Error('Source sensor mode bound');return [[0,0],[1,sensorMode],[2,context.usecase],[3,profile],[4,context.stage],[5,context.submode],[6,0],[7,0]];}
if(typeof Process==='undefined'){
 if(typeof module!=='undefined')module.exports={spec:lensToneSpec,modes:lensToneModes};
}else{
 if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
 const managers=[],results=[],inventories=[],errors=[];let started=false,stopped=false;
 function check(p,n,alignment=1){
  if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
  const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned read');
  let cursor=a,end=a.add(n);for(let i=0;i<8;i++){
   const r=Process.findRangeByAddress(cursor);if(!r||!r.protection.includes('r')||cursor.compare(r.base)<0)throw new Error('Unreadable range');
   const limit=r.base.add(r.size);if(cursor.compare(limit)>=0)throw new Error('Empty range');if(end.compare(limit)<=0)return p;cursor=limit;
  }throw new Error('Read span bound');
 }
 function hex(p,n){return Array.from(new Uint8Array(check(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
 function buildId(m){
  const b=check(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
  const off=Number(b.add(32).readU64()),sz=b.add(54).readU16(),count=b.add(56).readU16();
  if(!Number.isSafeInteger(off)||off<0||off>4096||sz!==56||count>32)throw new Error('ELF header bounds');
  for(let i=0;i<count;i++){
   const ph=check(b.add(off+i*sz),56,8);if(ph.readU32()!==4)continue;
   const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bounds');
   const notes=check(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
    if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;}
  }throw new Error('Build ID absent');
 }
 function owner(p,m){const clean=p.strip(),r=Process.findRangeByAddress(clean),found=Process.findModuleByAddress(clean);return !!found&&found.path===m.path&&found.base.equals(m.base)&&!!r&&r.protection.includes('x');}
 function inventory(tree){
  const seen=new Set(),legend=[];let nodes=0;
  function walk(node,path){while(!node.isNull()){
   const key=node.toString();if(seen.has(key)||++nodes>100000||path.length>=16)throw new Error('Tree bound/cycle');seen.add(key);check(node,0x80,8);
   const kind=node.add(4).readU16(),value=node.add(6).readU16(),next=path.concat(kind+':'+value);
   if(kind===3&&(value===7||value===8)){
    const n=Number(node.add(0x78).readU64());if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Module map bound');let e=node.add(0x70).readPointer();const names=[];
    for(let i=0;i<n;i++){check(e,0x28,8);const s=e.add(0x10),tag=s.readU8(),length=(tag&1)?Number(s.add(8).readU64()):tag>>>1;if(!Number.isSafeInteger(length)||length<0||length>512)throw new Error('Module name bound');const p=(tag&1)?s.add(16).readPointer():s.add(1);names.push(length?check(p,length).readUtf8String(length):'');e=e.readPointer();}
    if(!e.isNull())throw new Error('Long module map');legend.push({path:next,moduleNames:names});
   }
   walk(node.add(0x20).readPointer(),next);node=node.add(0x30).readPointer();
  }}walk(check(tree,0xd60,8).add(0xd58).readPointer(),[]);return {nodes,legend};
 }
 function load(){
  if(started||stopped)return {started,stopped,queries:results.length};started=true;
  const modules={};for(const key of ['core','iq']){const spec=lensToneSpec[key],m=Process.getModuleByName(spec.name);if(m.path!==spec.path||buildId(m)!==spec.buildId)throw new Error('Exact loaded identity '+key);modules[key]=m;}
  const prefix='_ZN4CamX17TuningDataManager',functions={};
  for(const [suffix,va,head,ret,args] of lensToneSpec.exports){const p=modules.core.getExportByName(prefix+suffix);if(!p.equals(modules.core.base.add(va))||!owner(p,modules.core)||hex(p,16)!==head)throw new Error('Manager export/head '+suffix);functions[suffix]=new NativeFunction(p,ret,args);}
  const getters=lensToneSpec.queries.map(([key,va])=>{const m=modules[key],p=m.base.add(va);if(!owner(p,m)||hex(p,16)!=='3f2303d5fd7bbaa9fc6f01a9fa6702a9'||p.add(0x28).readU32()!==0xaa0403fc||p.add(0x30).readU32()!==0x2a0303f5||p.add(0x34).readU32()!==0xaa0203f6)throw new Error('Typed query ABI '+key);return new NativeFunction(p,'pointer',['pointer','pointer','pointer','uint','pointer']);});
  const calloc=new NativeFunction(Module.getGlobalExportByName('calloc'),'pointer',['ulong','ulong']);
  for(const lens of lensToneSpec.lenses){
   const object=calloc(1,0x110);if(object.isNull())throw new Error('Native manager allocation');const held={lens:lens.lens,object,buffers:[],stage:'allocated'};managers.push(held);
   try{
    functions.C2Ev(object);held.stage='constructed';const info=Memory.alloc(4),path=Memory.allocUtf8String(lens.path);held.buffers.push(info,path);info.writeU32(0);
    for(const [stage,suffix,args] of [['initialize','10InitializeEPNS_27TuningDataManagerCreateInfoE',[object,info]],['load','17LoadTunedDataFileEPKc',[object,path]],['parse','19CreateTunedModeTreeEv',[object]]]){const status=functions[suffix](...args);held.stage=stage;send({event:'original-lens-tone-manager',lens:lens.lens,stage,status,path:lens.path,expectedSourceSha256:lens.sha256,sourceFileHashRequiresHostVerification:true,pipelineChanged:false});if(status!==0)throw new Error(stage+' status '+status);}
    const tree=functions['12GetChromatixEv'](object);held.tree=tree;if(tree.isNull()||check(tree.add(0x18),1).readU8()!==1)throw new Error('Invalid parsed tree');
    const inv={lens:lens.lens,tree:tree.toString(),...inventory(tree)};inventories.push(inv);send({event:'original-lens-tone-inventory',...inv,pipelineChanged:false});
    for(const sensorMode of lens.sensorModes)for(const profile of [7,8])for(const context of lensToneSpec.contexts)for(const name of lensToneSpec.names){
     const modes=lensToneModes(profile,context,lens,sensorMode),nativeModes=Memory.alloc(64);modes.forEach(([k,v],i)=>{nativeModes.add(i*8).writeU32(k);nativeModes.add(i*8+4).writeU32(v);});
     const key=Memory.allocUtf8String(name);held.buffers.push(nativeModes,key);const a=getters[0](tree,key,nativeModes,8,ptr(0)),row={lens:lens.lens,sensorMode,profile,context:context.name,name,modes,module:a.toString(),crossLibraryMatch:false};
     if(!a.isNull()){const b=getters[1](tree,key,nativeModes,8,a);row.secondModule=b.toString();row.crossLibraryMatch=a.equals(b);
      // A mismatch may release the previous module; read neither returned object.
      if(row.crossLibraryMatch){const vptr=check(a,8,8).readPointer();row.vtable=vptr.toString();row.expectedVtableMatches=vptr.equals(modules.core.base.add(lensToneSpec.expectedVtables[name]));if(row.expectedVtableMatches){row.header68=hex(a.add(0x68),64);row.moduleId=check(a.add(0x68),4,4).readU32();}}
     }
     results.push(row);send({event:'original-lens-tone-module',...row,pipelineChanged:false});
    }held.stage='queries-returned-retained';
   }catch(e){held.error=String(e);errors.push({lens:lens.lens,error:String(e)});send({event:'original-lens-tone-error',lens:lens.lens,error:String(e),managersRetainedUntilProviderRestart:true,pipelineChanged:false});}
  }
  return {started,queries:results.length,errors,managersRetainedUntilProviderRestart:true,pipelineChanged:false};
 }
 rpc.exports={load,stop(){stopped=true;return {started,stopped,queries:results.length,results,inventories,errors,retainedManagers:managers.map(x=>({lens:x.lens,object:x.object.toString(),tree:x.tree?x.tree.toString():null,inputBuffersRetained:x.buffers.length,stage:x.stage,error:x.error||null})),managersDestroyed:false,release:'owned-provider-restart',requiresProviderRestartBeforeScriptUnload:true,stopNativeReads:false,stopNativeCalls:false,pipelineChanged:false,sensorTreeChanged:false,metadataWritten:false};}};
 send({event:'original-lens-tone-probe-ready',requiresExplicitLoad:true,requiresRestartProvider:true,sourceFilesRequireHostShaVerification:true,sourceFiles:lensToneSpec.lenses,noNewLibrary:true,noHooks:true,noRouting:true});
}
