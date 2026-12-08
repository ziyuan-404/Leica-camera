'use strict';
// Read-only query trace. These offsets are pinned to target .41 .gnu_debugdata.
const definitions=[['camera.qcom.core.so',0x5fa520,[[0x28,0xaa0403fc],[0x30,0x2a0303f5],[0x34,0xaa0203f6]]],['camera.qcom.sm8850.so',0x7f7560,[[0x30,0xaa0403f7],[0x34,0x2a0303fb],[0x38,0xaa0203f6]]],['libhwliqinterface2.so',0x204240,[[0x28,0xaa0403fc],[0x30,0x2a0303f5],[0x34,0xaa0203f6]]]];
const hooks=[],counts={},seen=new Set();
function location(p){const m=Process.findModuleByAddress(p);return m?m.name+'+'+p.sub(m.base):p.toString();}
for(const [name,offset,guards] of definitions){
 const m=Process.getModuleByName(name),address=m.base.add(offset);
 if(address.readU32()!==0xd503233f||guards.some(([off,word])=>address.add(off).readU32()!==word))throw new Error(name+' entry/ABI guard');
}
for(const [name,offset] of definitions){
 const m=Process.getModuleByName(name),address=m.base.add(offset);
 hooks.push(Interceptor.attach(address,{
  onEnter(args){try{
   this.name=args[1].readUtf8String();this.count=args[3].toUInt32();
   if(this.name.length>128||this.count>16)throw new Error('Query bounds');
   this.modes=[];for(let i=0;i<this.count;i++)this.modes.push([args[2].add(8*i).readU32(),args[2].add(8*i+4).readU32()]);
   this.key=name+':'+this.name+':'+JSON.stringify(this.modes);
   counts[name]=(counts[name]||0)+1;
   if(!seen.has(this.key)){this.trace=Thread.backtrace(this.context,Backtracer.ACCURATE).slice(0,6).map(location);seen.add(this.key);}
  }catch(e){this.error=String(e);}},
  onLeave(result){if(this.error)send({event:'query-error',library:name,error:this.error});else if(this.trace)send({event:'tuning-module-query',library:name,name:this.name,modes:this.modes,result:result.toString(),trace:this.trace});}
 }));
}
send({event:'ready',libraries:definitions.map(x=>x[0])});
rpc.exports={stop(){for(const hook of hooks)hook.detach();return {readOnly:true,counts,unique:seen.size};}};
