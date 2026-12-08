const nativeRouteOwners=[],nativeRouteRecords=new Map(),nativeNames=Array.from(allowed);
const nativeState=Memory.alloc(32768);nativeState.writeByteArray(new Uint8Array(32768));
const nativeResolve=new NativeCallback(target=>{
 try{
  const key=target.toString();if(nativeRouteRecords.has(key))return nativeRouteRecords.get(key);
  const binding=sourceRouteFor(target);
  // Registry can appear after the first query: preserve the original retry rule.
  if(!binding&&!routeAttempts.has(key))return ptr(0);
  const p=Memory.alloc(16);p.writePointer(binding?binding.sourceTree:ptr(0));p.add(8).writeU32(binding?['wide','ultra','tele'].indexOf(binding.lens)+1:0);
  nativeRouteOwners.push(p);nativeRouteRecords.set(key,p);return p;
 }catch(e){errors++;send({event:'color-routing-error',error:String(e)});return ptr(0);}
},'pointer',['pointer']);
let nativeModesOffset=0;
const nativeObserve=new NativeCallback((q,result)=>{
 try{
  const count=q.add(16).readU32(),name=nativeNames[q.add(20).readU32()],target=q.readPointer(),r=q.add(8).readPointer();
  const lens=['wide','ultra','tele'][r.add(8).readU32()-1],binding=routeBindings.get(target.toString());
  const modes=Array.from({length:count},(_,i)=>[q.add(nativeModesOffset+8*i).readU32(),q.add(nativeModesOffset+8*i+4).readU32()]);
  const selection={name,profile:profileOf(modes),modes,sourceQueryModes:sourceQueryModes(lens,modes),targetTree:target.toString(),sourceLens:lens,targetStoredFile:binding.targetFile};
  send({event:result.isNull()?'color-routing-null':'original-color-selected',...selection,sourceTree:r.readPointer().toString(),module:result.toString(),nativeHotpath:true});
  if(name==='cv122_ipe_v2'&&!result.isNull())lensContractRead(result,selection,lens+'-source');
 }catch(e){errors++;send({event:'color-routing-error',error:String(e)});}
},'void',['pointer','pointer']);
const nativeColor=new CModule(NATIVE_COLOR_CODE,{state:nativeState,resolve:nativeResolve,observe:nativeObserve});
const nativeUnsigned=(name,args=[])=>new NativeFunction(nativeColor[name],'uint',args);
if(nativeUnsigned('state_size')()>32768||nativeUnsigned('query_size')()>256)throw new Error('Native color state bounds');
nativeModesOffset=nativeUnsigned('query_modes_offset')();
new NativeFunction(nativeColor.init,'void',[])();
const nativeModes=new NativeFunction(nativeColor.route_modes,'int',['uint','pointer','uint','pointer']);
// One runnable equivalence check against the existing routing function, before attaching.
for(const lens of ['wide','ultra','tele'])for(const profile of [0,7,8,9])for(const sensor of [0,1,4,8,15])for(const scene of [0,7,9])for(const count of [0,1,8,9,16]){
 const modes=Array.from({length:count},(_,i)=>[i,i===1?sensor:i===3?profile:i===4?scene:0]);
 const p=Memory.alloc(128),out=Memory.alloc(128);p.writeByteArray(new Uint8Array(128));modes.forEach(([k,v],i)=>{p.add(i*8).writeU32(k);p.add(i*8+4).writeU32(v);});
 const expected=profileOf(modes)!==null&&sourceQueryModes(lens,modes)!==null&&(lens!=='ultra'||modes.filter(([k])=>k===1).length===1&&sensor===1);
 const actual=nativeModes(['wide','ultra','tele'].indexOf(lens)+1,p,count,out)!==0;
 if(actual!==expected)throw new Error('Native routing equivalence '+JSON.stringify({lens,modes,actual,expected}));
 if(actual&&lens==='tele'&&out.add(12).readU32()!==sourceQueryModes(lens,modes)[1][1])throw new Error('Native tele copy equivalence');
 if(count&&p.add(12).readU32()!==(count>1?sensor:0))throw new Error('Native input mutation');
}
// Native listener pointers do not own the CModule or callback closures.
// Hold every executable owner through the provider lifetime, including after eternalize.
globalThis.nezha28ColorHotpathOwners={module:nativeColor,resolve:nativeResolve,observe:nativeObserve,state:nativeState,routes:nativeRouteOwners};
// CModule mappings are cloaked from Process.findRangeByAddress. Test lifetime
// after this closure returns, through an actual call following forced GC.
setImmediate(()=>{gc();if(nativeUnsigned('state_size')()>32768)throw new Error('Native color GC lifetime');send({event:'color-routing-gc-lifetime-passed'});});
const hook=Interceptor.attach(address,{onEnter:nativeColor.on_enter,onLeave:nativeColor.on_leave});
send({event:'color-routing-ready',nativeHotpath:true,equivalenceCases:900,allowed:nativeNames,sourceTrees:Object.fromEntries(Object.entries(sourceTrees).map(([k,v])=>[k,v.toString()])),sourceSpecs,registryRequired:true,teleRoutingEnabled:true,targetModeBytesChanged:false,sourceQueryBinningMap:{1:4,8:15}});
const nativeCount=nativeUnsigned('counters',['uint']);
rpc.exports={stop(){return {nativeHotpath:true,calls:nativeCount(0),changedByLens:{wide:nativeCount(1),ultra:nativeCount(2),tele:nativeCount(3)},skipped:nativeCount(4),nulls:nativeCount(5),errors,registryReads,retainedListeners:1,managerRetainedUntilProviderRestart:true,requiresProviderRestartBeforeScriptUnload:true};}};
