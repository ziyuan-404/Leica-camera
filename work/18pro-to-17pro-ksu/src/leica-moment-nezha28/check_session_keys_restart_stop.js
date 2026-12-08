'use strict';
// Host-only: simulate characteristics lifetime ending before stop. No Android code runs.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert'),crypto=require('crypto');
const dir=__dirname,source=fs.readFileSync(path.join(dir,'legend_session_keys_restart_stop_trial.js'),'utf8');
const baseline=fs.readFileSync(path.join(dir,'legend_session_keys_trial.js'),'utf8');
function fixture(script){
  let poisoned=false,nativeCalls=0,reads=0,detached=0;const callbacks=[],events=[],tag=0x81234567;
  const lists=new Map([[0xc0000,[11,22]],[0xc0001,[33,44]]]);
  class Pointer{
    constructor(buffer,text){this.buffer=buffer||Buffer.alloc(8);this.text=text;}
    add(offset){return new Pointer(this.buffer.subarray(offset));}
    isNull(){return false;}toString(){return this===object?'0x12345000':'0x20000000';}
    readU32(){reads++;if(poisoned)throw new Error('dead characteristics access');return this.buffer.readUInt32LE();}
    writeU32(n){this.buffer.writeUInt32LE(n);}
    readByteArray(n){reads++;if(poisoned)throw new Error('dead characteristics access');return Uint8Array.from(this.buffer.subarray(0,n)).buffer;}
    writeByteArray(value){Buffer.from(value).copy(this.buffer);}
    readCString(){reads++;return this.text;}
    readPointer(){reads++;if(poisoned)throw new Error('dead characteristics access');return object;}
  }
  const object=new Pointer(),out=new Pointer();
  function native(symbol){return function(...args){
    nativeCalls++;if(poisoned)throw new Error('native call after characteristics lifetime');
    if(symbol.includes('getTagFromName')){args[1].writeU32(tag);return 0;}
    if(symbol==='get_camera_metadata_tag_name')return {isNull:()=>!lists.has(args[0]),readCString:()=>args[0]===0xc0000?'availableSessionKeys':'availableRequestKeys'};
    if(symbol.includes('4find')){const values=lists.get(args[1]),b=Buffer.alloc(values.length*4);values.forEach((v,i)=>b.writeUInt32LE(v,i*4));return [0,0,1,0,BigInt(values.length),new Pointer(b)];}
    if(symbol.includes('6update')){assert.strictEqual(args[0],object);lists.set(args[1],Array.from({length:args[3]},(_,i)=>args[2].add(i*4).readU32()));return 0;}
    throw new Error('unexpected native '+symbol);
  };}
  const module={getExportByName:name=>name},ctx={Process:{getModuleByName:()=>module,enumerateModules:()=>[{enumerateExports:()=>[{type:'function',name:'getCameraCharacteristicsERNSt3__110shared_ptrI10MiMetadataEE',address:1}]}]},Module:{getGlobalExportByName:name=>name},Memory:{alloc:n=>new Pointer(Buffer.alloc(n)),allocUtf8String:s=>new Pointer(null,s)},NativeFunction:function(name){return native(name);},Interceptor:{attach(_address,cb){callbacks.push(cb);return {detach(){detached++;}};}},rpc:{exports:{}},send:item=>events.push(item)};
  vm.createContext(ctx);vm.runInContext(script,ctx);
  const call={};callbacks[0].onEnter.call(call,[null,out]);callbacks[0].onLeave.call(call,{toInt32:()=>0});
  assert.equal(events.filter(x=>x.event==='legend-characteristic-added').length,2);for(const values of lists.values())assert(values.includes(tag));
  return {ctx,poison(){poisoned=true;},counts:()=>({nativeCalls,reads,detached}),events};
}
const current=fixture(source);current.poison();const before=current.counts(),result=current.ctx.rpc.exports.stop(),after=current.counts();
assert.equal(after.nativeCalls,before.nativeCalls);assert.equal(after.reads,before.reads);assert.equal(after.detached,1);
assert.equal(result.savedKeyLists,2);assert.equal(result.restored.length,0);assert.equal(result.characteristicsNativeAccessAtStop,false);assert.equal(result.restoration,'provider-restart');assert.equal(result.providerRestartRequired,true);
current.ctx.rpc.exports.stop();assert.equal(current.counts().detached,1);assert.equal(current.counts().nativeCalls,before.nativeCalls);
const old=fixture(baseline);old.poison();assert.throws(()=>old.ctx.rpc.exports.stop(),/native call after characteristics lifetime/);
const resultRow={passed:true,hostOnly:true,androidElfExecuted:false,adbUsed:false,candidateSha256:crypto.createHash('sha256').update(source).digest('hex'),cases:['live callback retains original add behavior','stop with two expired characteristics performs zero native calls and zero native reads','stop explicitly requires provider restart and reports no restoration','repeat stop does not redetach hooks or access characteristics','baseline lifetime hazard is detected by poisoned fixture'],limitation:'This does not prove the cause of v50 gum abort or validate real Frida detach transactions.'};
const dest=path.resolve(dir,'../../evidence/leica-moment-nezha28/session-keys-restart-stop-check.json');fs.writeFileSync(dest,JSON.stringify(resultRow,null,2)+'\n');console.log(JSON.stringify(resultRow));
