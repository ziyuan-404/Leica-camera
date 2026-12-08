'use strict';
// Read-only exact-entry observations. Never initializes the source wrapper or writes metadata.
const m9MetaRoot='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/';
const m9MetaNames=[
  [419,null,'com.xiaomi.camera.statsawb.realCCT'],
  [214,205,'org.quic.camera2.statsconfigs.AWBFrameControlCCT'],
  [213,204,'com.qti.stats.internal.perFrame.frameControl.AWBFrameControl'],
  [157,148,'com.qti.stats.internal.perFrame.frameControl.AECFrameControl'],
  [431,null,'org.quic.camera2.statsconfigs.AWBFrameControl'],
  [435,null,'org.quic.camera2.statsconfigs.AECFrameControl'],
  [178,169,'org.quic.camera.GammaData.OfflineGammaOutput'],
  [428,null,'org.quic.camera.gtminfo.OfflineGTMInfo'],
  [429,null,'org.quic.camera.bpsgtminfo.BPSGTMInfo']
];
function m9MetaCaller(offset,expected){return offset===expected;}
function m9MetaRules(){
  if(!m9MetaCaller(0x9810,0x9810)||m9MetaCaller(0x9814,0x9810)||m9MetaCaller(0x9ae8,0x9ae4))throw new Error('Exact caller');
  if(m9MetaNames.length!==9||new Set(m9MetaNames.map(x=>x[2])).size!==9||m9MetaNames.some(x=>x[0]<0||x[0]>=465||x[1]!==null&&(x[1]<0||x[1]>=400)))throw new Error('Bounded source/target indices');
  return {passed:true,cases:5};
}
if(typeof Process==='undefined')console.log(JSON.stringify(m9MetaRules()));
else{
  m9MetaRules();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const m9MetaHooks=[],m9MetaBases=new Set(),m9MetaCounts={cct:0,aec:0,errors:0,rejected:0};
  let m9MetaStopped=false,m9MetaLastQuery=null,m9MetaLastEntrySourceWrapper=null;
  function m9MetaHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function m9MetaBuildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers');
    for(let i=0;i<count;i++){const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return m9MetaHex(p.add(16),d);j+=next;}}
    throw new Error('Build ID absent');
  }
  function m9MetaExact(path,id){const found=Process.enumerateModules().filter(m=>m.path===path);if(found.length!==1||m9MetaBuildId(found[0])!==id)throw new Error('Module identity '+path);return found[0];}
  function m9MetaGuard(m,va,hex){if(m9MetaHex(m.base.add(va),hex.length/2)!==hex)throw new Error('Code guard '+va.toString(16));}
  function m9MetaError(stage,e){m9MetaCounts.errors++;send({event:'m9-metadata-read-error',stage,error:String(e),readOnly:true});}
  function m9MetaInstall(m){
    if(m9MetaStopped||m.path!==m9MetaRoot+'libmetadataHelper.so'||m9MetaBases.has(m.base.toString()))return;
    try{
      if(m9MetaBuildId(m)!=='f104c12664f3260b6238fe1901654a59')throw new Error('Source helper identity');
      const st=m9MetaExact(m9MetaRoot+'com.xiaomi.plugin.legendST.so','610bba80296baa57f128bbc721436157');
      const specs=[['cct',0x277dc,0x9810,'3f2303d5ff4301d1fd7b02a9f65703a9'],['aec',0x3be10,0x9ae4,'3f2303d5ff4301d1fd7b02a9f65703a9']];
      for(const spec of specs)m9MetaGuard(m,spec[1],spec[3]);
      const local=[];
      try{for(const [kind,va,caller] of specs)local.push(Interceptor.attach(m.base.add(va),{
        onEnter(args){
          this.m9MetaSelected=false;if(m9MetaStopped)return;
          let returned=this.returnAddress;try{returned=returned.strip();}catch(_){}
          if(!returned.equals(st.base.add(caller))){m9MetaCounts.rejected++;return;}
          const sequence=++m9MetaCounts[kind];if(sequence>16&&!(kind==='cct'&&globalThis.nezha28CCTCompatibilityBridge))return;this.m9MetaReport=sequence<=16;
          this.m9MetaSelected=true;this.m9MetaOutput=args[2];this.m9MetaSequence=sequence;this.m9MetaSharedPair=args[1];this.m9MetaHelperThis=args[0];
          const consumerIdentity=globalThis.nezha28M9ConsumerIdentityObserver;
          if(kind==='cct'&&consumerIdentity)consumerIdentity.sample(args[1],{kind,entryOffset:va,callerOffset:caller,sequence,thread:this.threadId,helperThis:args[0],wholeEntryGuarded:true,installer:'preview-gpu-m9-metadata-identity-v1'});
          const cctContract=globalThis.nezha28CCTContractObserver;
          if(kind==='cct'&&cctContract&&!globalThis.nezha28CCTCompatibilityBridge)cctContract.sample(args[1],{kind,callerOffset:caller,sequence,thread:this.threadId});
          try{this.m9MetaMetadata=args[1].readPointer().toString();}catch(_){this.m9MetaMetadata=null;}
        },
        onLeave(ret){
          if(!this.m9MetaSelected||m9MetaStopped)return;
          try{
            const output=this.m9MetaOutput,row={event:'m9-source-helper-metadata',kind,sequence:this.m9MetaSequence,thread:this.threadId,metadata:this.m9MetaMetadata,status:ret.toInt32(),output:output.toString(),readOnly:true};
            if(!output.isNull()){
              if(kind==='cct')row.value=output.readU32();
              else if(row.status===0){row.outputHex=m9MetaHex(output,0x78);row.sourceAecOffset60=output.add(0x60).readFloat();row.sourceAecOffset64=output.add(0x64).readFloat();row.sourceAecOffset68=output.add(0x68).readFloat();row.sourceAecOffset6c=output.add(0x6c).readFloat();}
            }
            if(this.m9MetaReport)send(row);
            try{if(this.m9MetaReport)m9MetaLastEntrySourceWrapper={kind,sequence:this.m9MetaSequence,thread:this.threadId,source:m9MetaSourceWrapper(),readAt:'original-helper-return'};}catch(e){m9MetaError('source-wrapper-at-helper-return',e);}
            const cctVideo=globalThis.nezha28CCTContractObserver;
            if(kind==='cct'&&cctVideo&&cctVideo.sampleAfterOriginal)cctVideo.sampleAfterOriginal(this.m9MetaSharedPair,output,{kind,callerOffset:caller,sequence:this.m9MetaSequence,thread:this.threadId,helperThis:this.m9MetaHelperThis,originalStatus:row.status});
            const bridge=globalThis.nezha28CCTCompatibilityBridge;
            if(kind==='cct'&&bridge)bridge.afterOriginal(this.m9MetaSharedPair,output,ret,{kind,callerOffset:caller,sequence:this.m9MetaSequence,thread:this.threadId,helperThis:this.m9MetaHelperThis});
            this.m9MetaSharedPair=null;this.m9MetaHelperThis=null;
          }catch(e){m9MetaError(kind,e);}
        }
      }));}catch(e){for(const h of local)h.detach();throw e;}
      m9MetaHooks.push(...local);m9MetaBases.add(m.base.toString());send({event:'m9-metadata-read-observer-installed',base:m.base.toString(),hooks:specs.map(s=>({kind:s[0],entry:s[1],caller:s[2]})),readOnly:true});
    }catch(e){m9MetaError('install',e);}
  }
  function m9MetaWrapper(m,id,guard,count){
    if(!m)return {loaded:false};if(m9MetaBuildId(m)!==id)throw new Error('Wrapper identity '+m.path);
    const ready=(m.base.add(guard).readU8()&1)!==0;
    return {loaded:true,ready,base:m.base.toString(),path:m.path,values:ready?m9MetaNames.map(row=>{const index=count===465?row[0]:row[1];return {name:row[2],index,id:index===null?null:m.base.add(0x10110+index*4).readU32()};}):[]};
  }
  function m9MetaSourceWrapper(){
    const found=Process.enumerateModules().filter(m=>m.path===m9MetaRoot+'libmetadataHelper.so');if(!found.length)return {loaded:false};
    const helper=m9MetaExact(m9MetaRoot+'libmetadataHelper.so','f104c12664f3260b6238fe1901654a59'),imported=helper.base.add(0x49078).readPointer(),wrapper=Process.findModuleByAddress(imported);
    if(!wrapper||wrapper.path!==m9MetaRoot+'libmetatagwrapper.so'||!imported.equals(wrapper.base.add(0x8448)))throw new Error('Actual helper wrapper import');
    return {...m9MetaWrapper(wrapper,'1e4324525c32df80ae4613d9f2a0210d',0x10858,465),selectedByHelperGot:true,helperGetInstanceImport:imported.toString()};
  }
  function m9MetaQuery(){
      if(m9MetaStopped)throw new Error('Observer stopped');
      const m=m9MetaExact('/odm/lib64/libcom.xiaomi.metadatautils.so','3c38d5e1c4299ddc32bd8cd950c967ff');
      m9MetaGuard(m,0xdfd0,'3f2303d5fd7bbca9f70b00f9f65702a9');
      const query=new NativeFunction(m.base.add(0xdfd0),'int',['pointer','pointer']);
      const rows=m9MetaNames.concat([[null,null,'com.xiaomi.camera.videoDebugInfo.awbCCT']]).map(row=>{const name=Memory.allocUtf8String(row[2]),out=Memory.alloc(4);out.writeU32(0xffffffff);const status=query(name,out);return {name:row[2],status,id:out.readU32()};});
      const targets=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/libmetatagwrapper.so');if(targets.length>1)throw new Error('Target wrapper identity');
      const result={event:'m9-real-tag-query',queryScope:'global-vendor-ID-registry; request-item-presence-is-separate',rows,source:m9MetaSourceWrapper(),target:m9MetaWrapper(targets[0],'f464469f886ea28cbaa9b888f8358bc1',0x10758,400),readOnly:true,sourceWrapperInitializedByProbe:false,metadataWritten:false};
      m9MetaLastQuery=result;send(result);return result;
  }
  rpc.exports={query:m9MetaQuery,
    stop(){m9MetaStopped=true;m9MetaObserver.detach();return {counts:m9MetaCounts,installedBases:Array.from(m9MetaBases),finalQuery:m9MetaLastQuery,finalQuerySource:'cached-successful-explicit-query',lastEntrySourceWrapper:m9MetaLastEntrySourceWrapper,retainedListeners:m9MetaHooks.length,detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,stopNativeQueryPerformed:false,readOnly:true,metadataWritten:false};}
  };
  const m9MetaObserver=Process.attachModuleObserver({onAdded(m){
    if(m.path===m9MetaRoot+'libmetadataHelper.so')setImmediate(()=>m9MetaInstall(m));
    else if(m.path===m9MetaRoot+'com.xiaomi.plugin.legendST.so')setImmediate(()=>{try{m9MetaInstall(m9MetaExact(m9MetaRoot+'libmetadataHelper.so','f104c12664f3260b6238fe1901654a59'));}catch(e){m9MetaError('plugin-loaded',e);}});
  }});
  send({event:'m9-metadata-read-trial-ready',rules:m9MetaRules(),readOnly:true,requiresExplicitQuery:true});
}
