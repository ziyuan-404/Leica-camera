'use strict';
// Boundary-only trial for legacy, engine-owned plane buffers. The source
// converter reads the common 0xb0-byte prefix and the new optional descriptor.
// Match the source internal-buffer constructor's empty descriptor; never read
// shared_ptr ownership past the target's 0x110-byte ImageParams allocation.
let imageAbiHook=null,imageAbiCalls=0,imageAbiErrors=0;
const imageConfigHooks=[],imageConfigPaths=[];let imageConfigReads=0;
function hongkongConfigPath(path,callerMatches){return callerMatches&&path==='/odm/etc/camera/leica_filter_param.bin'?'/data/vendor/camera/leica-moment-nezha28/isolated-v84/hongkong/leica_filter_param.bin':null;}
rpc.exports={load(){
 const plugin=privateFactoryModule('/data/vendor/camera/leica-moment-nezha28/isolated-v84/hongkong/com.xiaomi.plugin.mileicafilter.so','3f91ef464a56fd16f1a0a9c0e19dae3d');
 for(const [slot,index,symbol] of [[0x24f08,0,'fopen'],[0x25118,1,'_ZNSt3__113basic_filebufIcNS_11char_traitsIcEEE4openEPKcj']]){
  const address=plugin.base.add(slot).readPointer(),owner=Process.findModuleByAddress(address);
  if(!owner||!address.equals(owner.getExportByName(symbol)))throw Error('File import binding '+symbol);
  imageConfigHooks.push(Interceptor.attach(address,{onEnter(args){
   const inside=this.returnAddress.compare(plugin.base)>=0&&this.returnAddress.compare(plugin.base.add(plugin.size))<0;
   if(!inside)return;const replacement=hongkongConfigPath(args[index].readCString(),inside);if(!replacement)return;
   const path=Memory.allocUtf8String(replacement);imageConfigPaths.push(path);args[index]=path;imageConfigReads++;
   send({event:'hongkong-original-config',api:symbol,path:replacement});
  }}));
 }
 const entry=privateFactoryGuard(plugin,{va:0x1316c,head:'3f2303d5fd7bbda9f65701a9f44f02a9'});
 imageAbiHook=Interceptor.attach(entry,{
  onEnter(args){
   this.original=args[1];this.output=args[2];
   this.storage=Memory.alloc(0x130);this.storage.writeByteArray(new Uint8Array(0x130));
   Memory.copy(this.storage,this.original,0xb0);args[1]=this.storage;
  },
  onLeave(){
   imageAbiCalls++;
   if(this.output.add(0x5c).readU32()!==0||!this.output.add(0x60).readPointer().isNull()||!this.output.add(0x68).readPointer().isNull())imageAbiErrors++;
   if(imageAbiCalls<=4)send({event:'hongkong-image-abi',calls:imageAbiCalls,errors:imageAbiErrors,format:this.original.readU32(),width:this.original.add(4).readU32(),height:this.original.add(8).readU32(),planes:this.original.add(0x70).readU32(),borrowed:true});
  }
 });
 send({event:'hongkong-image-abi-ready',scope:'private hongkong converter only',algorithmChanged:false});return true;
},stop(){if(imageAbiHook)imageAbiHook.detach();for(const hook of imageConfigHooks)hook.detach();Interceptor.flush();return {calls:imageAbiCalls,errors:imageAbiErrors,configReads:imageConfigReads};}};
