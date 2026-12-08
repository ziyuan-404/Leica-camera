'use strict';
// Query the actual current request through the original target Node callback.
// Bounded, read-only; neither metadata nor AEC inputs are written.
let eiHook;const eiCounts=new Map(),eiRows=[];
rpc.exports={load(){
 const core=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','e5af556a7bfd9e1adea21efef7ac64df');
 const query=new NativeFunction(privateFactoryGuard(core,{va:0x351870,head:'5f2403d52300805266c44a1400000000'}),'int',['pointer','pointer','pointer']);
 const tag=Memory.alloc(4);const status=query(Memory.allocUtf8String('com.xiaomi.camera.eiParams'),Memory.allocUtf8String('loficEnable'),tag);
 if(status||tag.readU32()===0xffffffff)throw Error('Original EI tag is absent');
 const id=tag.readU32();tag.writeU32((id|0x08000000)>>>0);
 const get=new NativeFunction(privateFactoryGuard(core,{va:0x1597900,head:'3f2303d5ff4301d1fd7b01a9f85f02a9'}),'int',['pointer','pointer','pointer','pointer','uint64']);
 eiHook=Interceptor.attach(privateFactoryGuard(core,{va:0x158ada0,head:'3f2303d5ec0f17fceb2b016de923026d'}),{
  onEnter(args){this.self=args[0];},onLeave(ret){
   if(ret.toInt32())return;const camera=this.self.add(0x910).readU32(),seen=eiCounts.get(camera)||0;eiCounts.set(camera,seen+1);
   if(seen%25||seen>=1000)return;
   const out=Memory.alloc(8),offset=Memory.alloc(8);out.writePointer(ptr(0));offset.writeU64(0);
   const result=get(this.self.add(8).readPointer(),tag,out,offset,1),p=out.readPointer();
   const row={camera,request:this.self.add(0x8e8).readU64().toString(),status:result,present:!p.isNull(),value:p.isNull()?null:p.readU32()};eiRows.push(row);send({event:'original-ei-input',...row});
  }
 });send({event:'original-ei-input-ready',id,readOnly:true});return true;
},stop(){if(eiHook)eiHook.detach();Interceptor.flush();return {rows:eiRows,counts:Object.fromEntries(eiCounts),readOnly:true};}};
