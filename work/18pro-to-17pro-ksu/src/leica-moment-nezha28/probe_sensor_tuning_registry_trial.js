'use strict';
// One explicit read-only snapshot of original static registry; no hook, native call or heap scan.
const sensorTuningRegistrySpec={path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'e5af556a7bfd9e1adea21efef7ac64df',
  sha256:'07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a',instanceVa:0x1738e60,guardVa:0x1739b20,
  sensorLimit:32,tuningLimit:64,nameBytes:256,entries:[
    {symbol:'_ZN4CamX17SensorHwInterface11GetInstanceEv',va:0x1318850,head:'3f2303d5fd7bbea9f30b00f9fd030091'},
    {symbol:'_ZN4CamX17SensorHwInterface20GetTuningDataManagerEj',va:0x1319d10,head:'5f2403d5080040f909a141b93f01016b'},
    {symbol:'_ZNK4CamX17SensorHwInterface24GetImageSensorModuleDataEj',va:0x131a2f0,head:'5f2403d5080040f909d941b93f01016b'},
    {symbol:'_ZN4CamX17TuningDataManager12GetChromatixEv',va:0x15f5570,head:'5f2403d5088040f9680000b4000140f9'},
    {symbol:'_ZN4CamX17TuningDataManager13GetModuleNameEv',va:0x15f5ab0,head:'5f2403d5c0035fd6'}]};
function sensorTuningRegistryName(p,r){
  const bytes=r.bytes(r.check(p,sensorTuningRegistrySpec.nameBytes),sensorTuningRegistrySpec.nameBytes),n=bytes.indexOf(0);
  if(n<0)throw new Error('Stored module name NUL bound');
  return n===0?'':r.utf8(r.check(p,n),n);
}
function sensorTuningRegistryRead(base,r){
  const guard=base.add(sensorTuningRegistrySpec.guardVa),instance=base.add(sensorTuningRegistrySpec.instanceVa);
  if((r.u8(r.check(guard,1))&1)===0)throw new Error('Original singleton not constructed');
  const backing=r.pointer(r.check(instance,8,8));r.check(backing,0x1f0,8);
  const tuningCount=r.u32(backing.add(0x1a0)),sensorCount=r.u32(backing.add(0x1d8));
  if(sensorCount<1||sensorCount>sensorTuningRegistrySpec.sensorLimit||tuningCount<sensorCount||tuningCount>sensorTuningRegistrySpec.tuningLimit)throw new Error('Registry count bound');
  const tuningTable=r.pointer(backing.add(0x1e0)),sensorTable=r.pointer(backing.add(0x1e8));
  r.check(tuningTable,sensorCount*8,8);r.check(sensorTable,sensorCount*8,8);const rows=[];
  for(let index=0;index<sensorCount;index++){
    const manager=r.pointer(tuningTable.add(index*8)),sensorInfo=r.pointer(sensorTable.add(index*8));
    const row={index,manager:manager.toString(),sensorInfo:sensorInfo.toString()};
    try{
      const moduleData=r.pointer(r.check(sensorInfo,8,8)),state=r.pointer(r.check(manager,0x108,8).add(0x100));
      const tree=state.isNull()?state:r.pointer(r.check(state,8,8));
      row.sensorModuleData=moduleData.toString();row.managerState=state.toString();row.tree=tree.toString();row.nullTree=tree.isNull();
      row.storedModuleName=sensorTuningRegistryName(manager,r);row.absolutePath=row.storedModuleName.startsWith('/');
      const currentState=r.pointer(manager.add(0x100)),currentTree=currentState.isNull()?currentState:r.pointer(r.check(currentState,8,8));
      row.stablePointers=r.pointer(tuningTable.add(index*8)).equals(manager)&&r.pointer(sensorTable.add(index*8)).equals(sensorInfo)&&currentState.equals(state)&&currentTree.equals(tree);
      if(!row.stablePointers)throw new Error('Registry row changed during snapshot');
    }catch(e){row.error=String(e);}rows.push(row);
  }
  const stable=r.pointer(instance).equals(backing)&&r.u32(backing.add(0x1a0))===tuningCount&&r.u32(backing.add(0x1d8))===sensorCount&&
    r.pointer(backing.add(0x1e0)).equals(tuningTable)&&r.pointer(backing.add(0x1e8)).equals(sensorTable);
  if(!stable)throw new Error('Registry changed during snapshot');
  return {instance:instance.toString(),backing:backing.toString(),tuningTable:tuningTable.toString(),sensorTable:sensorTable.toString(),
    tuningCount,sensorCount,stableRegistry:true,rows,readOnly:true,nativeCalls:false,metadataWritten:false,heapScanned:false,
    fileHashesChecked:false,loadCallsObserved:false,physicalRolesInferred:false};
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:sensorTuningRegistrySpec,read:sensorTuningRegistryRead,name:sensorTuningRegistryName};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    const range=Process.findRangeByAddress(a);if(!range||!range.protection.includes('r')||a.compare(range.base)<0||a.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');return p;
  }
  function hex(p,n){return Array.from(new Uint8Array(check(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=check(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(!Number.isSafeInteger(off)||off<0||off>4096||size!==56||count>32)throw new Error('ELF header bound');
    for(let i=0;i<count;i++){
      const ph=check(b.add(off+56*i),56,8);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());
      if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bound');
      const notes=check(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;}
    }throw new Error('Build ID absent');
  }
  const core=Process.getModuleByName('camera.qcom.core.so');
  if(core.path!==sensorTuningRegistrySpec.path||buildId(core)!==sensorTuningRegistrySpec.buildId)throw new Error('Exact target identity');
  for(const e of sensorTuningRegistrySpec.entries){const p=core.getExportByName(e.symbol),range=Process.findRangeByAddress(p);
    if(!p.equals(core.base.add(e.va))||!range||!range.protection.includes('x')||hex(p,e.head.length/2)!==e.head)throw new Error('Original export guard '+e.symbol);}
  const reader={check,pointer:p=>p.readPointer(),u8:p=>p.readU8(),u32:p=>p.readU32(),bytes:(p,n)=>new Uint8Array(p.readByteArray(n)),utf8:(p,n)=>p.readUtf8String(n)};
  function snapshot(){const result=sensorTuningRegistryRead(core.base,reader);send({event:'sensor-tuning-registry-snapshot',...result});return result;}
  globalThis.nezha28SensorTuningRegistry={snapshot};rpc.exports={snapshot};
  send({event:'sensor-tuning-registry-ready',spec:sensorTuningRegistrySpec,readOnly:true,nativeCalls:false,hooks:0,
    limits:['Explicit snapshot only; original singleton must already exist; no initialization is invoked.',
      'Only accepted sensorCount rows; same index is original Probe association, not a zoom/role inference.',
      'Stored name comes from original successful filename parse copy; file hash and observed query-tree equality still require external evidence.',
      'Concurrent free/remap limitations remain; stop provider activity before unloading/restarting.']});
}
