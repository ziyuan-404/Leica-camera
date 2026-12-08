'use strict';
const asdContractHooks=[],asdContractCounts={wrapper:0,initialize:0,v2:0,destroy:0,errors:0};
let asdContractModule=null;
function asdContractInstall(m){
 if(asdContractModule||m.path!==asdContractSpec.path)return;
 asdContractModule=privateFactoryModule(m.path,asdContractSpec.buildId);
 const meta=privateFactoryModule('/odm/lib64/libcom.xiaomi.metadatautils.so','3c38d5e1c4299ddc32bd8cd950c967ff');
 const find=new NativeFunction(privateFactoryGuard(meta,{va:0xdf30,head:'3f2303d5ff0301d1fd7b01a9f51300f9'}),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const keys=['xiaomi.app.module','com.xiaomi.sessionparams.legendMode'].map(privateFactoryText);
 function scope(p){const result={};if(!p.isNull())for(let i=0;i<keys.length;i++){const row=find(p,keys[i]),n=Number(row[4].toString());result[i===0?'module':'legend']=n===1?(row[2]===1?row[5].readS32():row[2]===0?row[5].readU8():null):null;}return result;}
 for(const [kind,spec] of Object.entries(asdContractSpec.entries)){
  asdContractHooks.push(Interceptor.attach(privateFactoryGuard(m,spec),{
   onEnter(args){
    const n=++asdContractCounts[kind];if(n>3&&!(kind==='v2'&&n%100===0))return;
    try{
     const p=args[1],row={event:'asd-contract',kind,n,self:args[0].toString()};
     if(kind==='wrapper'){row.paramsHex=privateFactoryHex(p,0x88);row.metadata18=scope(p.add(0x18).readPointer());row.metadata28=scope(p.add(0x28).readPointer());}
     if(kind==='initialize'){row.createInfoHex=privateFactoryHex(p,0x100);row.nodeInterfaceHex=privateFactoryHex(args[2],0x68);}
     if(kind==='v2'){const buffer=p.readPointer().add(0x28).readPointer();row.requestHex=privateFactoryHex(p,0x28);row.bufferHex=privateFactoryHex(buffer,0xd8);row.metadata40=scope(buffer.add(0x40).readPointer());row.metadata50=scope(buffer.add(0x50).readPointer());}
     send(row);
    }catch(error){asdContractCounts.errors++;send({event:'asd-contract-error',kind,error:String(error)});}
   }
  }));
 }
 send({event:'asd-contract-installed',path:m.path});
}
const asdContractWatcher=Process.attachModuleObserver({onAdded(m){if(m.path===asdContractSpec.path)setImmediate(()=>asdContractInstall(m));}});
rpc.exports={stop(){asdContractWatcher.detach();for(const h of asdContractHooks)h.detach();return {counts:asdContractCounts,outputsRouted:false};}};
