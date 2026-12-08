'use strict';
// No hooks: the existing M9 namespace entry observers call this bounded reader.
function dipsPlaneShape(s){
 const {format,width,height,stride,sliceHeight,planes}=s;
 if(![17,35].includes(format)||![width,height,stride,sliceHeight,planes].every(Number.isSafeInteger)||
    width<2||height<2||width>8192||height>8192||width%2||height%2||planes!==2||
    stride<width||stride>32768||sliceHeight<height||sliceHeight>16384)throw new Error('Unsupported/bounded 8-bit semiplanar layout');
 return s;
}
function dipsPlaneGrid(n){const count=Math.min(n,32);return Array.from({length:count},(_,i)=>Math.floor((i+0.5)*n/count));}
function dipsPlaneStats(values){
 if(!values.length||values.length>1024)throw new Error('Plane sample bound');
 const histogram=Array(256).fill(0);let sum=0,squared=0;
 for(const v of values){if(!Number.isInteger(v)||v<0||v>255)throw new Error('Plane byte');histogram[v]++;sum+=v;squared+=v*v;}
 const q=p=>{const rank=Math.floor((values.length-1)*p);let count=0;for(let i=0;i<256;i++){count+=histogram[i];if(count>rank)return i;}};
 const mean=sum/values.length;return {samples:values.length,min:q(0),p01:q(.01),p50:q(.5),p99:q(.99),max:q(1),mean,std:Math.sqrt(Math.max(0,squared/values.length-mean*mean))};
}
if(typeof Process==='undefined'){
 const assert=require('assert'),shape={format:35,width:4096,height:3072,stride:4096,sliceHeight:3072,planes:2};
 assert.strictEqual(dipsPlaneShape(shape),shape);
 for(const delta of [{format:54},{width:4095},{height:3073},{stride:4095},{sliceHeight:3071},{planes:1},{height:NaN}])assert.throws(()=>dipsPlaneShape({...shape,...delta}));
 assert.strictEqual(dipsPlaneGrid(4096).length*dipsPlaneGrid(3072).length,1024);
 assert.deepStrictEqual(dipsPlaneGrid(2),[0,1]);assert.strictEqual(dipsPlaneStats([128,128]).std,0);
 const ramp=dipsPlaneStats(Array.from({length:256},(_,i)=>i));assert.strictEqual(ramp.mean,127.5);assert.strictEqual(ramp.p99,252);
 console.log(JSON.stringify({passed:true,shapeCases:8,maximumSamplesPerComponent:1024,installsHooks:false}));
}else{
 if(globalThis.nezha28DipsPlaneObserver)throw new Error('Duplicate DIPS sampler');
 const frames=new Map(),initializations=new Map();let stopped=false,v1Calls=0,runCalls=0,completed=0,errors=0;
 function readable(p,n){
  const address=ptr('0x'+(BigInt(p.toString())&0x00ffffffffffffffn).toString(16)),range=Process.findRangeByAddress(address);
  if(p.isNull()||!Number.isSafeInteger(n)||n<1||!range||!range.protection.includes('r')||address.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable plane/header extent');
 }
 function image(p){
  readable(p,0x110);
  return {header:p.toString(),format:p.readU32(),width:p.add(4).readU32(),height:p.add(8).readU32(),
   stride:p.add(0x38).readU32(),sliceHeight:p.add(0x3c).readU32(),planes:p.add(0x70).readU32(),
   fd0:p.add(0x74).readS32(),fd1:p.add(0x78).readS32(),plane0:p.add(0x80).readPointer().toString(),plane1:p.add(0x88).readPointer().toString()};
 }
 function firstImage(request,offset){
  const map=request.add(offset);readable(map,24);
  const count=Number(map.add(16).readU64()),node=map.readPointer(),root=map.add(8).readPointer();
  if(!Number.isSafeInteger(count)||count<1||count>8||node.equals(map.add(8))||root.isNull())throw new Error('Request port map bound');
  readable(root,24);if(!root.add(16).readPointer().equals(map.add(8)))throw new Error('Request map sentinel');
  readable(node,0x40);const begin=node.add(0x28).readPointer(),end=node.add(0x30).readPointer(),length=Number(end.sub(begin).toString());
  if(begin.isNull()||!Number.isSafeInteger(length)||length<0x110||length>0x110*64||length%0x110)throw new Error('ImageParams vector bound');
  return {portCount:count,images:length/0x110,...image(begin)};
 }
 function planes(s){
  dipsPlaneShape(s);const y=ptr(s.plane0),uv=ptr(s.plane1);
  readable(y,(s.height-1)*s.stride+s.width);readable(uv,(s.height/2-1)*s.stride+s.width);
  const ys=[],a=[],b=[],xs=dipsPlaneGrid(s.width),uvxs=dipsPlaneGrid(s.width/2);let highBoth=0;
  for(const row of dipsPlaneGrid(s.height)){const bytes=new Uint8Array(y.add(row*s.stride).readByteArray(s.width));for(const col of xs)ys.push(bytes[col]);}
  for(const row of dipsPlaneGrid(s.height/2)){const bytes=new Uint8Array(uv.add(row*s.stride).readByteArray(s.width));for(const col of uvxs){const x=bytes[2*col],z=bytes[2*col+1];a.push(x);b.push(z);if(x>200&&z>200)highBoth++;}}
  return {Y:dipsPlaneStats(ys),chromaByte0:dipsPlaneStats(a),chromaByte1:dipsPlaneStats(b),bothChromaBytesAbove200Fraction:highBoth/a.length,
   chromaOrder:s.format===17?'format17 nominal VU':'format35 byte order unclassified',maximumSamplesPerComponent:1024};
 }
 function runParams(p){readable(p,0x48);return {inputY:p.readPointer().toString(),inputUV:p.add(8).readPointer().toString(),
  inputFd0:p.add(0x10).readS32(),inputFd1:p.add(0x14).readS32(),outputY:p.add(0x18).readPointer().toString(),outputUV:p.add(0x20).readPointer().toString(),
  outputFd0:p.add(0x28).readS32(),outputFd1:p.add(0x2c).readS32(),word38:p.add(0x38).readU32(),word3c:p.add(0x3c).readU32(),word40:p.add(0x40).readU32()};}
 function fail(stage,e){errors++;send({event:'dips-plane-error',stage,error:String(e)});}
 function enter(label,args,thread){
  if(stopped)return null;
  try{
   if(label==='legendST-process-v1'){
    if(v1Calls>=2)return null;const call=++v1Calls,request=args[1];readable(request,0x48);
    const frame={call,thread,request:request.toString(),requestWord48:null,input:firstImage(request,0),output:firstImage(request,0x18)};
    readable(request.add(0x48),4);frame.requestWord48=request.add(0x48).readU32();
    if(frames.has(thread))throw new Error('Nested source V1 call');frames.set(thread,frame);
    send({event:'dips-plane-v1-header',...frame});return {kind:'v1',thread,frame};
   }
   if(label==='DIPS-Init'){
    if(!frames.has(thread))return null;const p=args[1];readable(p,0x28);
    const state={kind:'init',key:args[0].toString(),height:p.add(4).readU32(),width:p.add(8).readU32(),stride:p.add(0xc).readU32(),word0:p.readU32(),trigger:p.add(0x10).readU32()};
    send({event:'dips-plane-init-header',thread,...state});return state;
   }
   if(label==='DIPS-Run'){
    const frame=frames.get(thread),init=initializations.get(args[0].toString());if(!frame||runCalls>=2)return null;
    if(!init)throw new Error('No successful same-handle Init');const params=runParams(args[1]);
    for(const image of [frame.input,frame.output]){dipsPlaneShape(image);if(image.width!==init.width||image.height!==init.height||image.stride!==init.stride)throw new Error('Init/ImageParams shape mismatch');}
    if(params.inputY!==frame.input.plane0||params.inputUV!==frame.input.plane1||params.outputY!==frame.output.plane0||params.outputUV!==frame.output.plane1||
       params.inputFd0!==frame.input.fd0||params.inputFd1!==frame.input.fd1||params.outputFd0!==frame.output.fd0||params.outputFd1!==frame.output.fd1)throw new Error('Run/ImageParams plane or FD mismatch');
    const state={kind:'run',call:++runCalls,thread,frame,init,params,paramsPointer:args[1].toString(),input:planes(frame.input)};
    send({event:'dips-plane-before',call:state.call,thread,request:frame.request,requestWord48:frame.requestWord48,init,params,input:state.input});return state;
   }
  }catch(e){fail('enter-'+label,e);}return null;
 }
 function leave(label,state,status){
  if(!state)return;
  try{
   if(state.kind==='init'){if(status===0)initializations.set(state.key,state);return;}
   if(state.kind==='v1'){if(frames.get(state.thread)===state.frame)frames.delete(state.thread);return;}
   if(state.kind==='run'){
    if(status!==0){send({event:'dips-plane-run-failed',call:state.call,thread:state.thread,status});return;}
    const params=runParams(ptr(state.paramsPointer));if(JSON.stringify(params)!==JSON.stringify(state.params))throw new Error('Run params changed');
    const output=planes(state.frame.output);completed++;send({event:'dips-plane-after',call:state.call,thread:state.thread,request:state.frame.request,
     requestWord48:state.frame.requestWord48,status,input:state.input,output,deltaYMean:output.Y.mean-state.input.Y.mean});
   }
  }catch(e){fail('leave-'+label,e);}
 }
 function snapshot(){return {readOnly:true,installsHooks:false,v1Calls,runCalls,completed,errors,pendingFrames:frames.size,initializations:initializations.size,maximumCalls:2,maximumSamplesPerComponent:1024,stopped};}
 globalThis.nezha28DipsPlaneObserver={enter,leave,snapshot};
 send({event:'dips-plane-ready',readOnly:true,installsHooks:false,maximumCalls:2,maximumSamplesPerComponent:1024,usesExistingM9EntryHooks:true});
 rpc.exports={stop(){stopped=true;frames.clear();initializations.clear();return snapshot();}};
}
