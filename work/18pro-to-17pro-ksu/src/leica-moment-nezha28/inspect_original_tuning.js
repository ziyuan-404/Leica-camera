'use strict';
// Parse original tuning in a separate manager; never install it on a sensor.
const core=Process.getModuleByName('camera.qcom.core.so');
if(core.base.add(0x15f53d4).readU32()!==0xf900801f)throw new Error('Manager layout guard');
const prefix='_ZN4CamX17TuningDataManager';
const ctor=new NativeFunction(core.getExportByName(prefix+'C2Ev'),'void',['pointer']);
const init=new NativeFunction(core.getExportByName(prefix+'10InitializeEPNS_27TuningDataManagerCreateInfoE'),'int',['pointer','pointer']);
const load=new NativeFunction(core.getExportByName(prefix+'17LoadTunedDataFileEPKc'),'int',['pointer','pointer']);
const parse=new NativeFunction(core.getExportByName(prefix+'19CreateTunedModeTreeEv'),'int',['pointer']);
const get=new NativeFunction(core.getExportByName(prefix+'12GetChromatixEv'),'pointer',['pointer']);
const dtor=new NativeFunction(core.getExportByName(prefix+'D2Ev'),'void',['pointer']);
const results=[];
function inventory(tree){
 // Target parser constructs mode nodes at 0x5f80f0..0x5f817c.
 const seen=new Set(),counts={},examples={},legend=[];
 function walk(node,path){
  while(!node.isNull()){
   if(seen.has(node.toString())||seen.size>=100000||path.length>16)throw new Error('Mode tree bound/cycle');
   seen.add(node.toString());
   const kind=node.add(4).readU16(),value=node.add(6).readU16();
   const key=kind+':'+value,next=path.concat(key);
   counts[key]=(counts[key]||0)+1;
   if(!examples[key])examples[key]=next;
   if(next.includes('3:7')||next.includes('3:8')){
    const count=Number(node.add(0x78).readU64());if(count>4096)throw new Error('Module map bound');
    const modules=[];let entry=node.add(0x70).readPointer();
    for(let i=0;i<count;i++){
     if(entry.isNull())throw new Error('Short module map');
     const name=entry.add(0x10),long=(name.readU8()&1)!==0;
     const length=long?Number(name.add(8).readU64()):name.readU8()>>>1;
     if(length>512)throw new Error('Module name bound');
     modules.push((long?name.add(16).readPointer():name.add(1)).readUtf8String(length));
     entry=entry.readPointer();
    }
    if(!entry.isNull())throw new Error('Long module map');
    legend.push({path:next,modules});
   }
   walk(node.add(0x20).readPointer(),next);
   node=node.add(0x30).readPointer();
  }
 }
 walk(tree.add(0xd58).readPointer(),[]);
 return {nodes:seen.size,counts,examples,legend};
}
for(const path of ['/odm/lib64/camera/com.qti.tuned.pandora_ofilm_stx9500u_wide_i.bin','/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin']){
 const object=Memory.alloc(0x110);object.writeByteArray(new Uint8Array(0x110));ctor(object);
 try{
  const info=Memory.alloc(4);info.writeU32(0);
  const initialized=init(object,info);if(initialized!==0)throw new Error('Initialize '+initialized);
  const loaded=load(object,Memory.allocUtf8String(path));if(loaded!==0)throw new Error('Load '+loaded);
  const parsed=parse(object),tree=get(object);
  if(parsed!==0||tree.isNull()||tree.add(0x18).readU8()!==1)throw new Error('Invalid parsed tuning');
  const vtable=tree.readPointer(),virtuals=[];
  for(let i=0;i<17;i++)virtuals.push(vtable.add(i*8).readPointer().sub(core.base).toString());
  const result={path,initialized,loaded,parsed,tree:tree.toString(),virtuals,inventory:inventory(tree)};
  results.push(result);send(result);
 }finally{dtor(object);}
}
rpc.exports={stop(){return {results,managersDestroyed:true,pipelineChanged:false};}};
