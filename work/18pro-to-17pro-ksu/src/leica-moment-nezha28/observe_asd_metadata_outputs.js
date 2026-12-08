'use strict';
// Read-only output observation, bounded to three samples per original callsite.
const asdOutputHooks=[],asdOutputCounts=new Map();
const asdOutputSource=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so','8085dd2a77246b371f2c457983fb2fcc');
for(const name of ['_ZN14MetaTagWrapper11getInstanceEv','_ZNK14MetaTagWrapperclERK14META_TAG_INDEX','_ZN10MiMetadata6updateEjPKhm','_ZN10MiMetadata6updateEjPKim']){
 const imports=asdOutputSource.enumerateImports().filter(x=>x.name===name);
 if(imports.length!==1)throw Error('Unique ASD import '+name);
 const address=imports[0].address,owner=Process.findModuleByAddress(address);
 if(!owner)throw Error('ASD import owner');
 send({event:'asd-output-binding',name,path:owner.path,offset:address.sub(owner.base).toString()});
 if(name.includes('getInstance'))continue;
 asdOutputHooks.push(Interceptor.attach(address,{
  onEnter(args){
   this.report=false;
   if(!Process.findModuleByAddress(this.returnAddress)?.base.equals(asdOutputSource.base))return;
   const call=this.returnAddress.sub(asdOutputSource.base).toString(),key=name+call,n=(asdOutputCounts.get(key)||0)+1;asdOutputCounts.set(key,n);
   if(n>3)return;this.report=true;
   this.row={event:'asd-output',name,call,n};
   if(name.includes('META_TAG_INDEX'))this.row.index=args[1].readU32();
   else{
    const count=args[3].toUInt32(),bytes=count*(name.endsWith('PKim')?4:1);
    if(bytes>65536)throw Error('ASD metadata payload bound');
    this.row.tag=args[1].toUInt32();this.row.count=count;this.row.bytes=bytes;
    this.row.head=privateFactoryHex(args[2],Math.min(bytes,160));
   }
  },onLeave(ret){if(this.report){this.row.result=ret.toInt32();send(this.row);}}
 }));
}
rpc.exports={stop(){for(const h of asdOutputHooks)h.detach();return {readOnly:true,counts:Object.fromEntries(asdOutputCounts)};}};
