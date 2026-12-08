'use strict';
// Nezha .28 policy 0x1b6c50 and engine 0x1219f0 rules, applied after target originals.
function legendSuffix(signature, legend) {
  if (typeof signature !== 'string' || signature.length === 0 || signature.length > 768 || ![1, 2].includes(legend)) return null;
  return signature.replace(/_LEGEND(?:MONOPAN)?$/, '') + (legend === 2 ? '_LEGENDMONOPAN' : '_LEGEND');
}
function legendGraph(type, operation, flag68, moduleId, legend) {
  return type === 0 && operation === 0x8001 && flag68 !== 1 && moduleId === 256 && [1, 2].includes(legend)
    ? '/odm/etc/camera/xiaomi/' + (legend === 2 ? 'legendmonopansnapshot.json' : 'legendsnapshot.json') : null;
}
function ruleCheck() {
  const yes = legendGraph(0, 0x8001, 0, 256, 2);
  if (!yes.endsWith('/legendmonopansnapshot.json') || !legendGraph(0, 0x8001, 2, 256, 1).endsWith('/legendsnapshot.json')) throw new Error('Original graph rule');
  for (const args of [[1,0x8001,0,256,2],[0,0x8000,0,256,2],[0,0x8001,1,256,2],[0,0x8001,0,163,2],[0,0x8001,0,256,0]]) if (legendGraph(...args) !== null) throw new Error('Graph exclusion');
  if (legendSuffix('SAT_LEGEND',2) !== 'SAT_LEGENDMONOPAN' || legendSuffix('SAT_LEGENDMONOPAN',1) !== 'SAT_LEGEND' || legendSuffix('SAT_LEGEND',1) !== 'SAT_LEGEND' || legendSuffix('',2) !== null || legendSuffix('X',0) !== null) throw new Error('Signature rule');
  return {passed: true, graphCases: 7, signatureCases: 5};
}
ruleCheck();
if (typeof Process === 'undefined') {
  console.log(JSON.stringify(ruleCheck()));
} else {
  const hooks = [];
  let attempted = false, ready = false, stopped = false, errors = 0, signatures = 0, selections = 0, darkrooms = 0, disabled = false;
  function hex(p,n) { return Array.from(new Uint8Array(p.readByteArray(n)), b => b.toString(16).padStart(2,'0')).join(''); }
  function buildId(module) {
    const b=module.base;
    if (b.readU32()!==0x464c457f || b.add(4).readU8()!==2 || b.add(5).readU8()!==1) throw new Error('ELF64 LE identity');
    const offset=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if (offset>4096 || size!==56 || count>32) throw new Error('Program headers bound');
    for(let i=0;i<count;i++) {
      const ph=b.add(offset+i*size); if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),length=Number(ph.add(40).readU64());
      if(length>4096)throw new Error('Note bound');
      for(let j=0;j+12<=length;) {
        const p=b.add(va+j),name=p.readU32(),desc=p.add(4).readU32(),type=p.add(8).readU32(),next=12+((name+3)&~3)+((desc+3)&~3);
        if(next<12||next>length-j)throw new Error('Malformed note');
        if(type===3 && name===4 && p.add(12).readU32()===0x00554e47 && desc>=16 && desc<=32)return hex(p.add(16),desc);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function guard(module,id,symbol,offset,bytes) {
    if(buildId(module)!==id)throw new Error('Wrong library identity '+module.name);
    // VA was verified against this exact ELF's dynsym. Avoid dlsym/export
    // enumeration here: those may enter the linker while a camera DLL loads.
    const p=module.base.add(offset);
    if(hex(p,16)!==bytes)throw new Error('Wrong entry '+symbol);
    return p;
  }
  function text(p,count) {
    if(!Number.isInteger(count)||count<0||count>1024||(count>0&&p.isNull()))throw new Error('UTF8 bound');
    if(count===0)return '';
    const bytes=new Uint8Array(p.readByteArray(count)),nul=bytes.indexOf(0),n=nul<0?count:nul;
    return n===0?'':p.readUtf8String(n);
  }
  function string(p) {
    if(p.isNull())throw new Error('Null std::string');
    const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;
    return text(long?p.add(16).readPointer():p.add(1),n);
  }
  function arm() {
    send({event:'legend-snapshot-arm-stage',stage:'begin'});
    const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),policy=Process.getModuleByName('libmicamera_hal_policy.so'),engine=Process.getModuleByName('libmialgoengine.so');
    const findAddress=guard(meta,'3c38d5e1c4299ddc32bd8cd950c967ff','_ZNK10MiMetadata4findEPKc',0xdf30,'3f2303d5ff0301d1fd7b01a9f51300f9');
    // Target 0xeed0: x0=this, x1=name, x2=C string; 0xef48 strlen+1,
    // 0xef50..60 update(this,tag,value,type0,count), 0xef64 returns int zero.
    const updateAddress=guard(meta,'3c38d5e1c4299ddc32bd8cd950c967ff','_ZN10MiMetadata6updateEPKcS1_',0xeed0,'3f2303d5ff0301d1fd7b01a9f65702a9');
    const darkroom=guard(policy,'5fb9793ee25d1dab7103f284337356e4','_ZN6policy23DeviceSessionPolicyImpl27buildDarkroomConfigOverrideEibNSt3__110shared_ptrI10MiMetadataEE',0x1d6f70,'3f2303d5ea0f18fce923016dfd7b02a9');
    const select=guard(engine,'4005a05d8f264351c50719b41e5ebb60','_ZN7mialgo217MiaOfflineSession14selectPipelineEPNS_15MiaCreateParamsERNSt3__112basic_stringIcNS3_11char_traitsIcEENS3_9allocatorIcEEEE',0x9f960,'3f2303d5ff0305d1fd7b0ea9fc6f0fa9');
    send({event:'legend-snapshot-arm-stage',stage:'entry-guards-passed'});
    const find=new NativeFunction(findAddress,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
    const update=new NativeFunction(updateAddress,'int',['pointer','pointer','pointer']);
    const prefix='_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE';
    // Both /system and /vendor libc++.so are loaded. The engine does not import
    // assign in this build; its actual string destructor import identifies the
    // allocator/ABI owner. Never choose a same-basename module globally.
    // Exact target R_AARCH64_GLOB_DAT for basic_string<char>::D2Ev is
    // VA 0x1d7a00; DT_FLAGS BIND_NOW and DT_FLAGS_1 NOW. Read its resolved
    // pointer directly, without enumerateImports (which may resolve symbols).
    const anchorSlot=engine.base.add(0x1d7a00),anchorAddress=anchorSlot.readPointer();
    if(anchorAddress.isNull())throw new Error('Engine string import is unresolved');
    const cxx=Process.findModuleByAddress(anchorAddress);
    if(!cxx||cxx.name!=='libc++.so')throw new Error('Engine string import owner mismatch');
    const cxxId=buildId(cxx),variants={
      ada37e5198285720b02f7d77fd27626c7782fe29:{assign:0x97f34,assignBytes:'5f2403d50dddff173f2303d5fd7bbba9',destroy:0x97820},
      '3c55e736843ec0ef5373038263fc7da706a01eba':{assign:0xa61e4,assignBytes:'5f2403d57bddff173f2303d5fd7bbaa9',destroy:0xa5ff0}
    },variant=variants[cxxId];
    if(!variant)throw new Error('Wrong engine libc++ identity '+cxx.path+' '+cxxId);
    if(!anchorAddress.equals(cxx.base.add(variant.destroy)))throw new Error('Bound engine destructor differs from verified libc++ D2/D1 alias');
    send({event:'legend-snapshot-arm-stage',stage:'bound-libcxx',path:cxx.path,buildId:cxxId,address:anchorAddress.toString()});
    const assign=new NativeFunction(guard(cxx,cxxId,prefix+'6assignEPKcm',variant.assign,variant.assignBytes),'pointer',['pointer','pointer','ulong']);
    const destroy=new NativeFunction(guard(cxx,cxxId,prefix+'D1Ev',variant.destroy,'5f2403d50800403948000037c0035fd6'),'void',['pointer']);
    // Use libc++'s allocator-aware assign; never transplant a JS allocation into owned string storage.
    send({event:'legend-snapshot-arm-stage',stage:'native-string-check-start'});
    const test=Memory.alloc(24);test.writeByteArray(new Uint8Array(24));
    try{for(const s of ['A','/odm/etc/camera/xiaomi/legendmonopansnapshot.json','B']){assign(test,Memory.allocUtf8String(s),s.length);if(string(test)!==s)throw new Error('Native string ABI check');}}finally{destroy(test);}
    send({event:'legend-snapshot-arm-stage',stage:'native-string-check-passed'});
    const check=Memory.alloc(3);check.writeByteArray([65,0,255]);if(text(check,3)!=='A'||text(check,0)!=='')throw new Error('NUL check');
    const keys=Object.fromEntries([['module','xiaomi.app.module'],['legend','com.xiaomi.sessionparams.legendMode'],['signature','com.xiaomi.mivi2.postSessionSig']].map(([n,s])=>[n,Memory.allocUtf8String(s)]));
    function metadata(p) {
      if(p.isNull())return null;const out={};
      for(const [name,key] of Object.entries(keys)){
        const x=find(p,key),n=Number(x[4].toString());
        out[name]=n===0?null:name==='signature'?(x[2]===0?text(x[5],n):null):n===1?(x[2]===1?x[5].readS32():x[2]===0?x[5].readU8():null):null;
      }
      return out;
    }
    function fault(stage,e) { errors++;disabled=true;send({event:'legend-snapshot-error',stage,error:String(e),mutationsDisabled:true}); }
    hooks.push(Interceptor.attach(darkroom,{
      onEnter(args){try{this.output=this.context.x8;this.operation=args[0].add(0xfc).readU32();this.sessionPointer=args[0].add(0x30).readPointer();this.session=metadata(this.sessionPointer);}catch(e){fault('darkroom-enter',e);}},
      onLeave(){if(!this.output)return;try{
        darkrooms++;const config=this.output.readPointer();if(config.isNull())return;
        const p=config.add(0x28).readPointer(),before=metadata(p);let after=before,status=null;
        if(!disabled && this.operation===0x8001 && this.session && this.session.module===256 && [1,2].includes(this.session.legend)){
          if(p.equals(this.sessionPointer))throw new Error('Config metadata is not private');
          if(!before||before.module!==256||before.legend!==this.session.legend)throw new Error('Config/session identity differs');
          const s=legendSuffix(before.signature,this.session.legend);
          if(s!==null&&s!==before.signature){status=update(p,keys.signature,Memory.allocUtf8String(s));after=metadata(p);if(status!==0||after.signature!==s)throw new Error('Signature write/readback');signatures++;}
        }
        send({event:'legend-darkroom-config',operation:this.operation,session:this.session,config:config.toString(),before,after,status});
      }catch(e){fault('darkroom-leave',e);}}
    }));
    hooks.push(Interceptor.attach(select,{
      onEnter(args){try{this.output=this.context.x8;this.type=args[1].readU32();this.operation=args[1].add(4).readU32();this.flag68=args[1].add(0x68).readU8();this.metadata=metadata(args[1].add(0x40).readPointer());this.argument=string(args[2]);}catch(e){fault('select-enter',e);}},
      onLeave(){if(!this.output)return;try{
        const before=string(this.output),m=this.metadata,after=!disabled&&m?legendGraph(this.type,this.operation,this.flag68,m.module,m.legend):null;
        if(after!==null&&after!==before){assign(this.output,Memory.allocUtf8String(after),after.length);if(string(this.output)!==after)throw new Error('Graph write/readback');selections++;}
        send({event:'legend-snapshot-graph',type:this.type,operation:this.operation,flag68:this.flag68,metadata:m,argument:this.argument,before,after:after===null?before:after,changed:after!==null&&after!==before});
      }catch(e){fault('select-leave',e);}}
    }));
    ready=true;send({event:'legend-snapshot-ready',ruleCheck:ruleCheck(),originalsPreserved:true,libcxx:{path:cxx.path,buildId:cxxId,engineImport:prefix+'D2Ev',address:anchorAddress.toString(),boundSlot:anchorSlot.toString()}});
  }
  // ModuleObserver runs on the loader's stack. Resolve exports, attach hooks and
  // exercise native libc++ only after returning from that synchronous callback.
  const watcher=Process.attachModuleObserver({onAdded(){setImmediate(()=>{
    if(stopped||attempted||!['libcom.xiaomi.metadatautils.so','libmicamera_hal_policy.so','libmialgoengine.so','libc++.so'].every(n=>Process.findModuleByName(n)))return;
    attempted=true;try{arm();}catch(e){disabled=true;for(const h of hooks)h.detach();hooks.length=0;send({event:'legend-snapshot-install-error',error:String(e)});}
  });}});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {ready,attempted,darkrooms,signatures,selections,errors,disabled,providerRestartRequired:signatures>0||selections>0};}};
}
