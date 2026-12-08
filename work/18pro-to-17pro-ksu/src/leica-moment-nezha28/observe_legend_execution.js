'use strict';
// Read-only node/provider and original algorithm execution evidence. No plugin is loaded by this script.
function executionEvidence(counts) {
  return {m3V1: (counts['filmnoise-v1:0']||0)>0 && (counts['MonopanProcess:0']||0)>0,
          m9V1: (counts['legendST-v1:0']||0)>0 && (counts['MialgoAi_DIPS_Run:0']||0)>0};
}
if (executionEvidence({'filmnoise-v2:0':1}).m3V1 || executionEvidence({'legendST-v1:0':1}).m9V1 || !executionEvidence({'filmnoise-v1:0':1,'MonopanProcess:0':1}).m3V1) throw new Error('Execution evidence check');
if (typeof Process === 'undefined') {
  console.log(JSON.stringify({passed:true,evidenceCases:3}));
} else {
  const hooks=[],installed=new Set(),counts={};let errors=0,providers=0,nodes=0,stopped=false;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);j+=next;}
    }
    throw new Error('Build ID absent');
  }
  function string(p){
    const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;if(n<0||n>1024)throw new Error('std::string bound');
    if(n===0)return '';const data=long?p.add(16).readPointer():p.add(1),bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0);return nul===0?'':data.readUtf8String(nul<0?n:nul);
  }
  function error(stage,e){errors++;send({event:'legend-execution-error',stage,error:String(e)});}
  const specs={
    'com.xiaomi.plugin.filmnoise.so':{id:'5c5b9f75f7d8c7de4fc0b06100e36211',entries:[
      ['filmnoise-init','_ZN15FilmNoisePlugin10initializeEP10CreateInfo16MiaNodeInterface',0x4368,'3f2303d5fd7bbea9f44f01a9fd030091'],
      ['filmnoise-v1','_ZN15FilmNoisePlugin14processRequestEP18ProcessRequestInfo',0x46b0,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
      ['filmnoise-v2','_ZN15FilmNoisePlugin14processRequestEP20ProcessRequestInfoV2',0x6490,'5f2403d5e0031f2ac0035fd65f2403d5']]},
    'com.xiaomi.plugin.legendST.so':{id:'610bba80296baa57f128bbc721436157',entries:[
      ['legendST-init','_ZN7mialgo214LegendSTPlugin10initializeEP10CreateInfo16MiaNodeInterface',0x8c00,'3f2303d5fd7bbea9f44f01a9fd030091'],
      ['legendST-v1','_ZN7mialgo214LegendSTPlugin14processRequestEP18ProcessRequestInfo',0x9288,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
      ['legendST-algo','_ZN7mialgo214LegendSTPlugin13onAlgoProcessEP23MialgoAi_DIPS_RunParams',0xaf98,'3f2303d5ffc301d1fd7b01a9fb1300f9'],
      ['legendST-v2','_ZN7mialgo214LegendSTPlugin14processRequestEP20ProcessRequestInfoV2',0xb958,'5f2403d5e0031f2ac0035fd65f2403d5']]},
    'libmialgo_monopan.so':{id:'b283b213ac04888ccb6a09f0b410647d5eff2b2c',entries:[
      ['MonopanInit','MonopanInit',0xdccccc,'fd7bbaa9fc6f01a9fa6702a9f85f03a9'],
      ['MonopanProcess','MonopanProcess',0xdce0d4,'ffc307d1fd7b1aa9fc671ba9f85f1ca9'],
      ['MonopanDeinit','MonopanDeinit',0xdcdecc,'ff8301d1fd7b02a9f71b00f9f65704a9']]},
    'libmialgo_styletrans.so':{id:'f785fa644b7e5d83b1d047efa44b742743b34934',entries:[
      ['MialgoAi_DIPS_Init','MialgoAi_DIPS_Init',0x474358,'fd7bbaa9fc6f01a9fa6702a9f85f03a9'],
      ['MialgoAi_DIPS_Run','MialgoAi_DIPS_Run',0x4751d4,'ff4306d1fd7b14a9fcab00f9f85f16a9'],
      ['MialgoAi_DIPS_Unit','MialgoAi_DIPS_Unit',0x474e94,'ff4305d1fd7b11a9fc5f12a9f65713a9']]}
  };
  function entries(m,spec){
    if(buildId(m)!==spec.id)throw new Error('Wrong library identity '+m.name);
    // Entries are checked against exact source/target ELF dynsym offline.
    // Direct VA+bytes avoids dlsym while a plugin is finishing its load.
    return spec.entries.map(([stage,name,offset,bytes])=>{const p=m.base.add(offset);if(hex(p,16)!==bytes)throw new Error('Wrong entry '+name);return {stage,p};});
  }
  function addModule(m){
    if(stopped||installed.has(m.name)||(!specs[m.name]&&m.name!=='libmialgoengine.so'))return;
    installed.add(m.name);
    const own=[];
    try{
      if(m.name==='libmialgoengine.so'){
        const e=entries(m,{id:'4005a05d8f264351c50719b41e5ebb60',entries:[
          ['provider','_ZN7mialgo213MPluginModule17getPluginProviderERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE',0xcaa70,'3f2303d5ff4303d1fd7b07a9fc6f08a9'],
          ['dynamic-provider','_ZN7mialgo213MPluginModule24getDynamicPluginProviderERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE',0xcb060,'3f2303d5ffc303d1fd7b09a9fc6f0aa9'],
          ['node','_ZN7mialgo27MiaNode4initEPNS_15MiaCreateParamsE',0x10ace0,'3f2303d5ff8305d1e9230f6dfd7b10a9']]});
        for(const {stage,p} of e)own.push(Interceptor.attach(p,{
          onEnter(args){try{this.object=args[0];this.name=string(stage==='node'?args[0].add(0x38):args[1]);}catch(e){error(stage+'-enter',e);}},
          onLeave(ret){if(this.name===undefined)return;try{if(stage==='node')nodes++;else providers++;send({event:stage==='node'?'legend-node-init':'legend-provider',stage,name:this.name,object:this.object.toString(),result:stage==='node'?ret.toInt32():ret.toString()});}catch(e){error(stage+'-leave',e);}}
        }));
      }else{
        for(const {stage,p} of entries(m,specs[m.name]))own.push(Interceptor.attach(p,{
          onEnter(args){this.begin=Date.now();this.thread=Process.getCurrentThreadId();this.a0=args[0].toString();this.a1=args[1].toString();send({event:'legend-original-enter',stage,module:m.name,thread:this.thread,a0:this.a0,a1:this.a1});},
          onLeave(ret){const status=ret.toInt32(),key=stage+':'+status;counts[key]=(counts[key]||0)+1;send({event:'legend-original-return',stage,module:m.name,thread:this.thread,a0:this.a0,status,elapsedMs:Date.now()-this.begin});}
        }));
      }
      hooks.push(...own);send({event:'legend-execution-module-ready',module:m.name,buildId:buildId(m),hooks:own.length});
    }catch(e){for(const h of own)h.detach();error('install-'+m.name,e);}
  }
  // Avoid export resolution / interception while the linker is delivering its
  // synchronous load callback. Recheck identity if a queued module disappeared.
  const watcher=Process.attachModuleObserver({onAdded(m){setImmediate(()=>{
    if(stopped)return;
    const current=Process.findModuleByName(m.name);
    if(current&&current.base.equals(m.base))addModule(current);
  });}});
  send({event:'legend-execution-observer-ready',readOnly:true,waitsForOriginalPlugins:true});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {readOnly:true,providers,nodes,errors,counts,installed:Array.from(installed),executionEvidence:executionEvidence(counts),imageQualityAccepted:false};}};
}
