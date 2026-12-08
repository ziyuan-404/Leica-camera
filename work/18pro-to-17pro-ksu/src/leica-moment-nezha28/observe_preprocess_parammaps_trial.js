'use strict';
// Read-only function boundary probe including incoming PostMiaPreProcParams.
// Use instead of observe_preprocess_saved_x25_trial.js, never alongside it.
function preprocessCanonical(hex){return '0x'+(BigInt(hex)&0x00ffffffffffffffn).toString(16);}
function preprocessRegisterRuleCheck(){
  for(const [raw,want] of [['0xb400007117e6bb90','0x7117e6bb90'],['0x7217e6bb90','0x7217e6bb90'],['0x0','0x0']])
    if(preprocessCanonical(raw)!==want)throw new Error('Top-byte mask');
  return {passed:true,cases:3};
}
if(typeof Process==='undefined')console.log(JSON.stringify(preprocessRegisterRuleCheck()));
else{
  const engine=Process.getModuleByName('libmialgoengine.so');
  if(engine.path!=='/odm/lib64/libmialgoengine.so'||Process.arch!=='arm64')throw new Error('Exact target engine path/arch');
  const base=engine.base;
  function x25Hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function x25BuildId(){
    if(base.readU32()!==0x464c457f||base.add(4).readU8()!==2||base.add(5).readU8()!==1)throw new Error('ELF64 LE');
    const off=Number(base.add(32).readU64()),size=base.add(54).readU16(),count=base.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF header bounds');
    for(let i=0;i<count;i++){
      const ph=base.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF note bounds');
      for(let j=0;j+12<=n;){
        const p=base.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('Malformed note');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return x25Hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('No Build ID');
  }
  if(x25BuildId()!=='4005a05d8f264351c50719b41e5ebb60'||x25Hex(base.add(0x110550),16)!=='3f2303d5fd7bbaa9fc6f01a9fa6702a9'||
      base.add(0x97f04).readU32()!==0xd63f0080)throw new Error('Exact MiaNode preProcess entry/caller');
  let stopped=false,calls=0,changed=0,errors=0;
  function x25View(raw){
    const p=ptr(preprocessCanonical(raw.toString())),range=Process.findRangeByAddress(p);
    const out={raw:raw.toString(),canonical:p.toString(),range:range?{base:range.base.toString(),size:range.size,protection:range.protection}:null};
    if(range&&range.protection.includes('r')&&p.add(0x38).compare(range.base.add(range.size))<=0){
      out.leftRaw=p.readPointer().toString();out.rightRaw=p.add(8).readPointer().toString();out.parentRaw=p.add(16).readPointer().toString();
      out.header=x25Hex(p,0x38);
    }
    return out;
  }
  function x25Observe(raw){
    const value=x25View(raw),candidate=ptr(preprocessCanonical(raw.toString())).add('0x100000000');
    return {value,plus4GiBCandidate:x25View(candidate)};
  }
  function paramMapView(raw){
    const p=ptr(preprocessCanonical(raw.toString())),r=Process.findRangeByAddress(p);
    if(!r||!r.protection.includes('r')||p.add(0x40).compare(r.base.add(r.size))>0)throw new Error('Post params read bounds');
    function mapAt(offset){
      const m=p.add(offset),begin=m.readPointer(),root=m.add(8).readPointer(),size=m.add(16).readU64().toString();
      return {address:m.toString(),beginRaw:begin.toString(),rootRaw:root.toString(),size,
        rootAligned:(BigInt(root.toString())&7n)===0n,rootEqualsBegin:root.equals(begin)};
    }
    return {address:p.toString(),input:mapAt(0),output:mapAt(0x18),
      metadataPointerRaw:p.add(0x30).readPointer().toString(),metadataOwnerRaw:p.add(0x38).readPointer().toString()};
  }
  function pluginEntries(node){
    const p=ptr(preprocessCanonical(node.toString())).add(0x68).readPointer();
    if(p.isNull())return {objectRaw:p.toString()};
    const v=ptr(preprocessCanonical(p.toString())).readPointer();
    function entry(offset){
      const raw=ptr(preprocessCanonical(v.toString())).add(offset).readPointer(),a=ptr(preprocessCanonical(raw.toString()));
      const m=Process.findModuleByAddress(a);
      return {raw:raw.toString(),module:m?m.path:null,offset:m?a.sub(m.base).toString():null};
    }
    return {objectRaw:p.toString(),vtableRaw:v.toString(),preProcess:entry(8),isEnabled:entry(0x10)};
  }
  const hook=Interceptor.attach(base.add(0x110550),{
    onEnter(args){
      this.selected=false;if(stopped||!this.returnAddress.equals(base.add(0x97f08)))return;
      this.selected=true;this.before=ptr(this.context.x25);this.params=ptr(args[1]);this.id=++calls;
      this.detail={id:this.id,thread:Process.getCurrentThreadId(),node:args[0].toString(),params:args[1].toString(),caller:this.returnAddress.toString()};
      try{this.paramsBefore=paramMapView(this.params);send({event:'preprocess-x25-enter',...this.detail,x25:x25Observe(this.before),paramsState:this.paramsBefore,plugin:pluginEntries(args[0])});}
      catch(e){errors++;send({event:'preprocess-x25-read-error',...this.detail,stage:'enter',error:String(e)});}
    },
    onLeave(ret){
      if(!this.selected)return;
      try{
        const after=ptr(this.context.x25),same=after.equals(this.before);if(!same)changed++;
        send({event:'preprocess-x25-return',...this.detail,beforeRaw:this.before.toString(),same,
          delta:after.sub(this.before).toString(),rawReturn:ret.toString(),x25:x25Observe(after),
          paramsState:paramMapView(this.params),paramsBefore:this.paramsBefore});
      }catch(e){errors++;send({event:'preprocess-x25-read-error',...this.detail,stage:'leave',error:String(e)});}
    }
  });
  rpc.exports={stop(){stopped=true;hook.detach();return {calls,changed,errors,readOnly:true};}};
  send({event:'preprocess-x25-ready',incomingParamMaps:true,readOnly:true,nativeCalls:false,entry:base.add(0x110550).toString(),expectedCaller:base.add(0x97f08).toString(),ruleCheck:preprocessRegisterRuleCheck()});
}
