'use strict';
// The source slot+0x10 wrapper moves a 0x90-byte MiaParams, including owner+0x88.
// The target caller owns only 0x88 bytes. Give the real wrapper an owned clone.
const engineSpec={name:'libmialgoengine.so',id:'4005a05d8f264351c50719b41e5ebb60',
  stringCopy:0xb2be0,stringHead:'3f2303d5fd7bbda9f65701a9f44f02a9',
  retain:0x1ca8c0,retainHead:'5f2403d5900000d010427c3970000034',
  destroy:0x111a70,destroyHead:'3f2303d5fd7bbea9f44f01a9fd030091',
  caller:0x110740,callerHead:'e0003fd6f6a340f9f303002a760100b4',returnOffset:0x110744};
const wrapperHead='3f2303d5ff4303d1fd7b0aa9f55b00f9';
const wrapperSize=0x1d0;
const pluginSpecs={
  'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',wrapper:0x21028,hash:0xcdc11a33,sha256:'4088aa45c7dc1577f906964077e8bb1b54a0b0c4511745b31fc600bbd53d9ae0'},
  'com.xiaomi.plugin.offcammfnr.so':{id:'c2ad6a0b1e2026909ce3e89479173aec',wrapper:0x21034,hash:0x66e1783b,sha256:'0769fbaec523b86ea2994fae4837ce495c9a5d3df18d82ef45aca0cd43b2576a'},
  'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',wrapper:0x1d028,hash:0x4fd9109c,sha256:'470b1048aa51b6d75041f4c4b7dcd24c9f441dfed8e133112beebfff98f4eed2'},
  'com.xiaomi.plugin.filmnoise.so':{id:'5c5b9f75f7d8c7de4fc0b06100e36211',wrapper:0x6568,hash:0x6d843ff8,sha256:'7363b8f61dab02fc38b190dbc127e97565306a79a5b5ad2b0009e226de33cc6b'},
  'com.xiaomi.plugin.mileicafilter.so':{id:'60ccc9ca97a4613ab439501e5c67698f',wrapper:0x11d10,hash:0xa05d66b6,sha256:'b98e4422ce7991d8ac55f2ec6eb88da0d08c1aad1752b90073819bb3ffe8c566'},
  'com.xiaomi.plugin.legendST.so':{id:'610bba80296baa57f128bbc721436157',wrapper:0xbabc,hash:0xebe90b6b,sha256:'5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15',path:'/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/com.xiaomi.plugin.legendST.so'}
};
function hashBytes(bytes){let h=0x811c9dc5;for(const b of bytes)h=Math.imul(h^b,0x1000193)>>>0;return h;}
function checkedStringLength(firstByte,longSize){
  const length=(firstByte&1)?longSize:firstByte>>>1;
  if(!Number.isSafeInteger(length)||length<0||length>4096||(!(firstByte&1)&&length>22))throw new Error('MiaParams string bounds');
  return length;
}
function ruleCheck(){
  const assert=x=>{if(!x)throw new Error('MiaParams ABI rule');};
  assert(hashBytes([])===0x811c9dc5&&hashBytes([97,98,99])===0x1a47e90b);
  assert(checkedStringLength(0,999)===0&&checkedStringLength(44,999)===22&&checkedStringLength(1,4096)===4096);
  for(const pair of [[46,0],[1,-1],[1,4097],[1,NaN]]){let rejected=false;try{checkedStringLength(...pair);}catch(_){rejected=true;}assert(rejected);}
  const original=new Uint8Array(0x88);original.fill(0xa5);
  const clone=new Uint8Array(0x90);clone.set(original);clone.fill(0,0x88);
  assert(clone[0x80]===0xa5&&clone[0x87]===0xa5&&clone[0x88]===0&&clone[0x8f]===0);
  clone.fill(0,0,0x38);clone.fill(0,0x80);
  assert(original.every(b=>b===0xa5));
  assert(Object.values(pluginSpecs).every(s=>s.id.length===32&&s.sha256.length===64&&s.wrapper%4===0));
  return {passed:true,cases:12};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 ABI required');
  const hooks=[],installed=new Set();
  let engine=null,stringCopy=null,retain=null,destroy=null,active=0,errors=0,stopRequested=false,stopped=false;
  const counts={enter:0,bridged:0,returned:0,sourceCallerSkipped:0,unexpectedTargetCaller:0,privateNonNull:0,originalUnchanged:0,moved:0,notMoved:0};
  function bytes(p,n){return new Uint8Array(p.readByteArray(n));}
  function hex(p,n){return Array.from(bytes(p,n),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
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
  function error(stage,e){errors++;send({event:'offcam-miaparams-abi-error',stage,error:String(e)});}
  function finishStop(){if(stopRequested&&active===0&&!stopped){stopped=true;for(const h of hooks)h.detach();hooks.length=0;}}
  function stringInfo(p){
    const first=p.readU8(),length=checkedStringLength(first,(first&1)?Number(p.add(8).readU64()):0),data=(first&1)?p.add(0x10).readPointer():p.add(1);
    if(data.isNull())throw new Error('Null string data');
    return {length,data,long:!!(first&1)};
  }
  function copyPair(shadow,original,offset){
    const value=original.add(offset).readPointer(),owner=original.add(offset+8).readPointer();
    if(!owner.isNull()){
      const count=Number(owner.add(8).readS64());
      if(!Number.isSafeInteger(count)||count<0||count>1000000)throw new Error('Shared owner count bounds');
      retain(1,owner.add(8));
    }
    shadow.add(offset).writePointer(value);shadow.add(offset+8).writePointer(owner);
  }
  function addPlugin(m){
    const key=m.base.toString();
    if(stopRequested||installed.has(key)||!pluginSpecs[m.name])return;
    try{
      const spec=pluginSpecs[m.name],entry=m.base.add(spec.wrapper);
      // The target legendST may coexist with the privately loaded source plugin.
      if(spec.path&&m.path!==spec.path)return;
      if(buildId(m)!==spec.id||hex(entry,16)!==wrapperHead||hashBytes(bytes(entry,wrapperSize))!==spec.hash)throw new Error('Wrong source wrapper identity/hash');
      const h=Interceptor.attach(entry,{
        onEnter(args){
          counts.enter++;
          const caller=Process.findModuleByAddress(this.returnAddress);
          if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}
          if(!this.returnAddress.equals(engine.base.add(engineSpec.returnOffset))){counts.unexpectedTargetCaller++;error('unexpected-target-caller',this.returnAddress.sub(engine.base));return;}
          let constructed=false;
          try{
            const original=args[1],info=stringInfo(original),originalBytes=hex(original,0x88);
            const shadow=Memory.alloc(0x90);shadow.writeByteArray(new Uint8Array(0x90));this.shadow=shadow;constructed=true;
            stringCopy(shadow,info.data,info.length);
            copyPair(shadow,original,0x18);copyPair(shadow,original,0x28);
            Memory.copy(shadow.add(0x38),original.add(0x38),0x50);
            if(!shadow.add(0x88).readPointer().isNull()||hex(shadow.add(0x18),0x70)!==hex(original.add(0x18),0x70))throw new Error('Clone field mismatch');
            const copiedString=stringInfo(shadow);
            if(copiedString.length!==info.length||hex(copiedString.data,info.length)!==hex(info.data,info.length)||
              (info.long&&copiedString.long&&copiedString.data.equals(info.data)))throw new Error('String clone alias/content mismatch');
            const privatePointer=shadow.add(0x80).readPointer();if(!privatePointer.isNull())counts.privateNonNull++;
            this.detail={module:m.name,thread:Process.getCurrentThreadId(),caller:engineSpec.returnOffset,original:original.toString(),shadow:shadow.toString(),stringLength:info.length,privatePointer:privatePointer.toString(),privateOwner:'0x0'};
            this.original=original;this.originalBytes=originalBytes;this.started=Date.now();this.bridged=true;active++;counts.bridged++;args[1]=shadow;
            send({event:'offcam-miaparams-abi-enter',...this.detail});
          }catch(e){if(constructed)try{destroy(this.shadow);}catch(cleanup){error('clone-cleanup',cleanup);}this.shadow=null;error('bridge-'+m.name,e);}
        },
        onLeave(ret){
          if(!this.bridged)return;
          try{
            const unchanged=hex(this.original,0x88)===this.originalBytes;
            if(unchanged)counts.originalUnchanged++;else error('original-mutated',m.name);
            const moved=hex(this.shadow,0x38)==='00'.repeat(0x38)&&this.shadow.add(0x80).readPointer().isNull();
            if(moved)counts.moved++;else counts.notMoved++;
            send({event:'offcam-miaparams-abi-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started,originalUnchanged:unchanged,moved,cloneOwner88:this.shadow.add(0x88).readPointer().toString()});
          }catch(e){error('return-'+m.name,e);}
          finally{
            try{destroy(this.shadow);counts.returned++;}catch(e){error('destroy-'+m.name,e);}
            this.shadow=null;this.original=null;active--;finishStop();
          }
        }
      });
      hooks.push(h);installed.add(key);send({event:'offcam-miaparams-abi-module-ready',module:m.name,path:m.path,buildId:spec.id,offset:spec.wrapper,wrapperHash:spec.hash});
    }catch(e){error('install-'+m.name,e);}
  }
  engine=Process.findModuleByName(engineSpec.name);if(!engine||buildId(engine)!==engineSpec.id)throw new Error('Wrong/absent target engine');
  for(const [offset,head] of [[engineSpec.stringCopy,engineSpec.stringHead],[engineSpec.retain,engineSpec.retainHead],[engineSpec.destroy,engineSpec.destroyHead],[engineSpec.caller,engineSpec.callerHead]])if(hex(engine.base.add(offset),16)!==head)throw new Error('Wrong target helper/caller entry');
  stringCopy=new NativeFunction(engine.base.add(engineSpec.stringCopy),'void',['pointer','pointer','uint64']);
  retain=new NativeFunction(engine.base.add(engineSpec.retain),'int64',['int64','pointer']);
  destroy=new NativeFunction(engine.base.add(engineSpec.destroy),'void',['pointer']);
  const watcher=Process.attachModuleObserver({onAdded(m){if(pluginSpecs[m.name])setImmediate(()=>{if(stopRequested)return;const current=Process.enumerateModules().find(item=>item.base.equals(m.base));if(current)addPlugin(current);});}});
  send({event:'offcam-miaparams-abi-ready',ruleCheck:ruleCheck(),loadsNoPlugins:true,originalAlgorithm:true,ownedClone:true,noMutationBack:true,targetSize:0x88,sourceSize:0x90});
  rpc.exports={stop(){stopRequested=true;watcher.detach();finishStop();return {stopped,deferred:!stopped,active,errors,counts,installed:Array.from(installed),imageQualityAccepted:false};}};
}
