'use strict';
const asdExecutionCounts={initialize:0,process:0,destroy:0,preexposure:0,errors:0};
const asdExecutionHooks=[];
const asdExecutionModule=privateFactoryModule(asdExecutionSpec.path,asdExecutionSpec.id);
privateFactoryModule('/odm/lib64/libmicamGlobalPool.so',asdExecutionSpec.pool.buildId);
// Check actual imports, including private dependencies, before any callbacks.
for(const symbol of ['_ZN15micamGlobalPool10PoolManger11getInstanceEv','_ZN15micamGlobalPool10PoolManger9queryPoolERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEi']){
 const target=Process.enumerateModules().find(m=>m.path==='/odm/lib64/libmicamGlobalPool.so').getExportByName(symbol);
 const imports=asdExecutionModule.enumerateImports().filter(i=>i.name===symbol);
 if(imports.length!==1||!imports[0].address.equals(target))throw Error('Source ASD shared pool binding');
}
for(const [kind,spec] of Object.entries(asdExecutionSpec.entries)){
 asdExecutionHooks.push(Interceptor.attach(privateFactoryGuard(asdExecutionModule,spec),{
  onEnter(args){
   this.n=++asdExecutionCounts[kind];this.report=this.n<=3||this.n%100===0;
   if(!this.report)return;
   try{
    const row={event:'original-asd-execution',kind,n:this.n,self:args[0].toString()};
    if(kind==='initialize')row.createInfoHex=privateFactoryHex(args[1],0x100);
    if(kind==='preexposure'){
     const p=args[2].readPointer();row.request=args[1].toString();
     row.payloadHex=privateFactoryHex(p,168);row.count=p.readU32();row.enabled=p.add(4).readU8();
    }
    send(row);
   }catch(error){asdExecutionCounts.errors++;send({event:'original-asd-observer-error',kind,error:String(error)});}
  },
  onLeave(ret){if(this.report&&kind==='process')send({event:'original-asd-process-return',n:this.n,status:ret.toInt32()});}
 }));
}
globalThis.originalAsdSnapshot=()=>({...asdExecutionCounts});
send({event:'original-asd-observer-ready',ordinaryGraphChanged:false,sharedPoolCodeIdentical:true});
