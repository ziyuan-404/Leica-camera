'use strict';
// Read-only: original offcam plugins and target adapter. No dlopen or native calls.
function nameLength(tag, longLength) {
  const n=(tag&1)?longLength:tag>>>1;
  if(!Number.isSafeInteger(n)||n<0||n>256)throw new Error('CreateInfo name bound');
  return n;
}
function ruleCheck(){
  if(nameLength(6,999)!==3||nameLength(1,256)!==256||nameLength(0,999)!==0)throw new Error('Length rule');
  for(const n of [-1,257,Number.MAX_SAFE_INTEGER+1]){
    let rejected=false;try{nameLength(1,n);}catch(_){rejected=true;}if(!rejected)throw new Error('Length bound rule');
  }
  return {passed:true,cases:6};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  const hooks=[],installed=new Set(),counts={};let stopped=false,errors=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function name(p){
    const tag=p.readU8(),n=nameLength(tag,(tag&1)?Number(p.add(8).readU64()):0);
    if(n===0)return '';
    const data=(tag&1)?p.add(16).readPointer():p.add(1),bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0),length=nul<0?n:nul;
    return length===0?'':data.readUtf8String(length);
  }
  function error(stage,e){errors++;send({event:'offcam-observer-error',stage,error:String(e)});}
  const init='_ZN14OfflineCamBase10initializeEP10CreateInfo16MiaNodeInterface';
  const v1='_ZN14OfflineCamBase14processRequestEP18ProcessRequestInfo';
  const v2='_ZN14OfflineCamBase14processRequestEP20ProcessRequestInfoV2';
  const common='3f2303d5fd7bbaa9fc6f01a9fa6702a9';
  const specs={
    'com.xiaomi.plugin.offcammfnr.so':{id:'c2ad6a0b1e2026909ce3e89479173aec',entries:[
      ['offcammfnr-init',init,0x30e38,common,3],['offcammfnr-v1',v1,0x38480,common,2],['offcammfnr-v2',v2,0x3ad3c,common,2]]},
    'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',entries:[
      ['offcamformat-init',init,0x2b0dc,common,3],['offcamformat-v1',v1,0x32724,common,2],['offcamformat-v2',v2,0x34fe0,common,2]]},
    'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',entries:[
      ['offcamjpeg-init',init,0x24bc4,common,3],['offcamjpeg-v1',v1,0x2c20c,common,2],['offcamjpeg-v2',v2,0x2eac8,common,2]]},
    'libcom.xiaomi.offcamadapter.so':{id:'aa1e4e91d9bae5adf35c9b85f5eae517',entries:[
      ['target-offcam-create',null,0x9db0,'3f2303d5ffc301d1fd7b01a9fc6f02a9',3],
      ['target-offcam-preprocess',null,0xa470,'3f2303d5ff8302d1fd7b04a9fc6f05a9',3],
      ['target-offcam-process',null,0xb070,'3f2303d5ff8302d1fd7b04a9fc6f05a9',3],
      ['target-offcam-flush',null,0xb5e0,'3f2303d5fd7bbca9f85f01a9f65702a9',3]]}
  };
  function addModule(m){
    if(stopped||installed.has(m.name)||!specs[m.name])return;
    const spec=specs[m.name],own=[];
    try{
      if(buildId(m)!==spec.id)throw new Error('Wrong library identity '+m.name);
      const entries=spec.entries.map(([stage,,offset,bytes,argc])=>{
        const p=m.base.add(offset);
        if(hex(p,16)!==bytes)throw new Error('Wrong entry '+stage);
        return {stage,p,argc};
      });
      for(const {stage,p,argc} of entries)own.push(Interceptor.attach(p,{
        onEnter(args){
          this.begin=Date.now();this.thread=Process.getCurrentThreadId();this.arguments=Array.from({length:argc},(_,i)=>args[i].toString());
          counts[stage+':enter']=(counts[stage+':enter']||0)+1;
          const item={event:'offcam-original-enter',stage,module:m.name,thread:this.thread,arguments:this.arguments};
          if(stage.endsWith('-init')){
            item.createInfo=args[1].toString();
            try{item.name=name(args[1].add(8));item.createInfoU32AtF8=args[1].add(0xf8).readU32();item.fieldAtF8Meaning='unknown';}
            catch(e){item.createInfoReadError=String(e);error(stage+'-create-info',e);}
          }
          send(item);
        },
        onLeave(ret){
          const status=ret.toInt32(),key=stage+':'+status;counts[key]=(counts[key]||0)+1;
          send({event:'offcam-original-return',stage,module:m.name,thread:this.thread,arguments:this.arguments,status,rawReturn:ret.toString(),elapsedMs:Date.now()-this.begin});
        }
      }));
      hooks.push(...own);installed.add(m.name);
      send({event:'offcam-observer-module-ready',module:m.name,path:m.path,buildId:spec.id,hooks:own.length});
    }catch(e){for(const h of own)h.detach();error('install-'+m.name,e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){setImmediate(()=>{
    if(stopped)return;
    const current=Process.findModuleByName(m.name);if(current&&current.base.equals(m.base))addModule(current);
  });}});
  send({event:'offcam-observer-ready',readOnly:true,loadsNoPlugins:true,ruleCheck:ruleCheck()});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {readOnly:true,errors,counts,installed:Array.from(installed),imageQualityAccepted:false};}};
}
