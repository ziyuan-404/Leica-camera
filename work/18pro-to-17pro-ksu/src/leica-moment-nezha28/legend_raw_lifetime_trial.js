'use strict';
// Route only these two private import slots through the already verified M9 namespace.
globalThis.armRawMetadataHelper=function(ext,directory,original){
 const cell=Memory.alloc(Process.pointerSize);cell.writePointer(ext);
 const path=Memory.allocUtf8String(directory+'/libmetadataHelper.so');
 const pathCell=Memory.alloc(Process.pointerSize);pathCell.writePointer(path);
 const code=new CModule(`
 extern void *raw_namespace; extern const char *raw_path;
 extern void *raw_ext_load(const char*,int,const void*);
 extern void *raw_caller_load(const char*,int,const void*);
 static int same(const char*a,const char*b){if(!a)return 0;while(*a&&*a==*b){a++;b++;}return *a==*b;}
 void *raw_dlopen(const char*p,int flags){
  if(same(p,"/odm/lib64/libmetadataHelper.so")||same(p,"/vendor/lib64/libmetadataHelper.so"))
   return raw_ext_load(raw_path,flags,raw_namespace);
  return raw_caller_load(p,flags,__builtin_return_address(0));
 }
 `,{raw_namespace:cell,raw_path:pathCell,
 raw_ext_load:Module.getGlobalExportByName('android_dlopen_ext'),raw_caller_load:Module.getGlobalExportByName('__loader_dlopen')});
 const root='/data/vendor/camera/leica-moment-nezha28/raw-original-100/';
 for(const [name,offset] of [['libaispalgoprocessor.so',0x89590],['com.xiaomi.plugin.mialgoallinone.so',0x71668]]){
  const m=Process.enumerateModules().find(m=>m.path===root+name),got=m.base.add(offset);
  if(!got.readPointer().equals(original))throw Error('RAW dlopen import guard');
  const page=got.and(ptr(-Process.pageSize)),range=Process.findRangeByAddress(got);
  if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('RAW import writable');
  got.writePointer(code.raw_dlopen);
  if(!Memory.protect(page,Process.pageSize,range.protection))throw Error('RAW import protection restore');
 }
 globalThis.rawHelperShim={code,cell,path,pathCell,ext};
 send({event:'raw-helper-namespace-ready',helper:directory+'/libmetadataHelper.so',globalDlopenChanged:false});
};
// Nezha owns shared_ptr<void>; the target engine owns only the raw pointer.
// Keep one original owner until the target's matching process-destroy callback.
(function(){
 const writeLog=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);
 const tag=Memory.allocUtf8String('LeicaRawABI');
 function diagnostic(event){writeLog(4,tag,Memory.allocUtf8String(JSON.stringify(event)));}
 const asd=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so');
 const adapter=Process.getModuleByName('libmicamera_adapter.so');let rejectedTof=0;
 const tofGridFits=(width,height)=>width*height<=128;
 Interceptor.attach(adapter.getExportByName('_ZN7adapter18QcomPrivInfoHolder20getMultiPointTofDataEPKc'),{
  onEnter(){if(this.returnAddress.equals(asd.base.add(0x56bac)))this.vector=this.context.x8;},
  onLeave(){
   if(!this.vector)return;
   const begin=this.vector.readPointer(),end=this.vector.add(8).readPointer();if(begin.equals(end))return;
   const bytes=Number(end.sub(begin).toString());
   if(bytes!==0x430)throw Error('Unexpected target TOF record count');
   const width=begin.add(0x10).readU16(),height=begin.add(0x12).readU16();
   // The 128 packed samples occupy 0x16..0x115; 0x118 is status.
   // Invalid hardware data must take the original no-data path, not overrun ASDData.
   if(!tofGridFits(width,height)){
    this.vector.add(8).writePointer(begin);rejectedTof++;
    if(rejectedTof<=3)diagnostic({event:'invalid-tof-rejected',width,height,bytes,rejectedTof});
   }
  }
 });
 const aisp=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_aisp.so');
 const config=aisp.base.add(0x1edf5),configPage=config.and(ptr(-Process.pageSize)),configProtection=Process.findRangeByAddress(config).protection;
 if(config.readCString()!=='/odm/etc/camera/aisp.json')throw Error('Original AISP config path guard');
 if(configProtection.includes('x'))Memory.patchCode(config,24,p=>p.writeUtf8String('/data/vendor/lc/aisp.json'));
 else{
  if(!Memory.protect(configPage,Process.pageSize,'rw-'))throw Error('AISP config protection');
  try{config.writeUtf8String('/data/vendor/lc/aisp.json');}finally{if(!Memory.protect(configPage,Process.pageSize,configProtection))throw Error('AISP config protection restore');}
 }
 const processor=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libaispalgoprocessor.so');
 const parser=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libcom.xiaomi.debug.so');
 for(const [offset,symbol] of [[0x89380,'_ZN7midebug15MiaInternalProp11getInstanceEv'],[0x89388,'_ZN7midebug15MiaInternalProp6getIntENS_11SettingMaskE']]){
  if(!parser||!processor.base.add(offset).readPointer().equals(parser.getExportByName(symbol)))throw Error('Original RAW sensor parser binding');
 }
 diagnostic({event:'original-sensor-parser-bound',path:parser.path,config:'/odm/etc/camera/xiaomi/aispsensormodesettings.json'});
 // Observe before libc++ unwinding; frame pointers avoid the interceptor trampoline.
 Interceptor.attach(processor.base.add(0x574ac),{onEnter(){
  const frames=[];let fp=this.context.fp;
  for(let i=0;i<12;i++){try{const pc=fp.add(8).readPointer().strip('ib'),m=Process.findModuleByAddress(pc);frames.push(m?m.path+'+'+pc.sub(m.base):pc.toString());const next=fp.readPointer();if(next.compare(fp)<=0||next.sub(fp).toUInt32()>0x100000)break;fp=next;}catch(_){break;}}
  diagnostic({event:'processor-length-error',caller:this.returnAddress.strip().sub(processor.base).toString(),frames});
 }});
 const throws=new Set();
 for(const lib of Process.enumerateModules().filter(m=>m.name.includes('libc++'))){
  const entry=lib.findExportByName('__cxa_throw');if(!entry||throws.has(entry.toString()))continue;throws.add(entry.toString());
  Interceptor.attach(entry,{onEnter(args){
   const frames=Thread.backtrace(this.context,Backtracer.FUZZY).slice(0,24).map(p=>{const a=p.strip(),m=Process.findModuleByAddress(a);return m?m.path+'+'+a.sub(m.base):a.toString();});
   let type='unknown';try{type=args[1].add(8).readPointer().readCString();}catch(_){}
   diagnostic({event:'native-throw',type,frames});
  }});
 }
 const path='/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so';
 const m=Process.enumerateModules().find(m=>m.path===path);
 if(!m)throw Error('Original AllinOne absent');
 const hex=(p,n)=>Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');
 function guard(va,head){const p=m.base.add(va);if(hex(p,16)!==head)throw Error('RAW lifetime entry guard');return p;}
 const prepare=guard(0x45044,'3f2303d5ffc301d1fd7b03a9f85f04a9');
 const destroy=guard(0x452ec,'3f2303d5ffc301d1fd7b03a9f72300f9');
 const release=new NativeFunction(guard(0x259a4,'3f2303d5fd7bbea9f30b00f9fd030091'),'void',['pointer']);
 const engine=Process.getModuleByName('libmialgoengine.so'),owners=new Map();
 let created=0,released=0,errors=0;
 const fromEngine=p=>p.compare(engine.base)>=0&&p.compare(engine.base.add(engine.size))<0;
 // customizeOutExtend gained the same owner word (target 0x98 -> source 0xa0).
 Interceptor.attach(guard(0x43ae8,'3f2303d5ff8304d1fd7b0ca9fc6f0da9'),{
  onEnter(args){
   if(!fromEngine(this.returnAddress))return;
   this.extend=Memory.alloc(0xa0);this.extend.writeByteArray(new Uint8Array(0xa0));
   Memory.copy(this.extend,args[4],0x98);args[4]=this.extend;
  },onLeave(){this.extend=null;}
 });
 Interceptor.attach(prepare,{
  onEnter(args){
   if(!fromEngine(this.returnAddress))return;
   this.original=args[1];
   if(!this.original.add(0x40).readPointer().isNull())throw Error('Nonempty target private output');
   this.shadow=Memory.alloc(0x50);this.shadow.writeByteArray(new Uint8Array(0x50));
   Memory.copy(this.shadow,this.original,0x40);args[1]=this.shadow;
  },
  onLeave(ret){
   if(!this.shadow)return;
   const pair=this.shadow.add(0x40),value=pair.readPointer(),owner=pair.add(8).readPointer();
   if(ret.toInt32()!==0){if(!owner.isNull())release(pair);return;}
   if(value.isNull()||owner.isNull()||owners.has(value.toString())){errors++;throw Error('Invalid source private owner');}
   owners.set(value.toString(),this.shadow);this.original.add(0x40).writePointer(value);created++;
   diagnostic({event:'raw-private-created',pointer:value.toString(),created,live:owners.size});
  }
 });
 Interceptor.attach(destroy,{
  onEnter(args){
   if(!fromEngine(this.returnAddress))return;
   this.original=args[1];const value=this.original.add(0x40).readPointer();
   this.key=value.toString();this.shadow=owners.get(this.key);
   if(!this.shadow){errors++;throw Error('Unowned RAW private destroy');}
   args[1]=this.shadow.add(0x40);
  },
  onLeave(){
   if(!this.shadow)return;
   release(this.shadow.add(0x40));owners.delete(this.key);this.original.add(0x40).writePointer(ptr(0));released++;
   diagnostic({event:'raw-private-released',released,live:owners.size});
  }
 });
 for(const [name,va] of [['SetLegendMeta',0x3a360],['processAlgo',0x2fc84]])Interceptor.attach(m.base.add(va),{
  onEnter(){diagnostic({event:'original-raw-execution',name});}
 });
 send({event:'raw-lifetime-ready',sourcePrepareBytes:0x50,targetPrepareBytes:0x48,algorithmChanged:false});
})();
