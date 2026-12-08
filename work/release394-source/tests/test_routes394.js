const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const base='/Volumes/d/18pm_camera/work/m10r-asd394-20261104/profiles';
for(const name of ['pudding-os4050','pudding-os4060','popsicle-os4060','myron-os4060']){
 const src=fs.readFileSync(path.join(base,name,'scripts/awb-live.js'),'utf8');
 const snapEnd=src.indexOf('\nconst snapshotRouteSpec=');
 const snapStart=src.lastIndexOf('const smartaeSourceSize=',snapEnd);
 const routeStart=src.indexOf('function routeSourceSnapshot(',snapEnd);
 const routeEnd=src.indexOf('\nif(typeof Process',routeStart);
 const cbStart=src.indexOf(' const counts={source:0,target:0,success:0,errors:0};',routeEnd);
 const cbEnd=src.indexOf('\n Interceptor.replace(to,replacement);',cbStart);
 assert(snapStart>=0&&snapEnd>snapStart&&routeStart>snapEnd&&routeEnd>routeStart&&cbStart>routeEnd&&cbEnd>cbStart);
 let sourceCalls=0,targetCalls=0,sourceResult=1,events=[];
 const makeBuf=bytes=>({bytes:Uint8Array.from(bytes),readByteArray(n){assert.equal(n,this.bytes.length);return this.bytes.slice().buffer;},writeByteArray(v){this.bytes=Uint8Array.from(v)}});
 const ctx={Uint8Array,signature:[],Memory:{alloc:n=>makeBuf(new Uint8Array(n))},NativeCallback:function(f){return f},
  original:()=>{targetCalls++;return 7},decision:(_s,_i,scratch)=>{sourceCalls++;scratch.bytes[0]=42;return sourceResult},
  scalar:(m,k)=>m[k],moduleKey:'module',legendKey:'legend',adapter:{base:{add:()=>({})}},
  send:e=>events.push(e),privateFactoryHex:()=>'',console};
 vm.createContext(ctx);
 vm.runInContext(src.slice(snapStart,snapEnd)+'\n'+src.slice(routeStart,routeEnd)+'\n'+src.slice(cbStart,cbEnd)+'\n;this.callback=replacement;',ctx);
 const initial=new Uint8Array(3464);initial[0]=9;
 function run(module,legend,correctCaller){const out=makeBuf(initial),metadata={readPointer:()=>({module,legend,isNull:()=>false})};const rc=ctx.callback.call({returnAddress:{equals:()=>correctCaller}},0,{},out,7,metadata);return {rc,out};}
 let result=run(256,3,true);assert.equal(result.rc,1);assert.equal(sourceCalls,1);assert.equal(targetCalls,0);assert.equal(result.out.bytes[0],42);assert.equal(result.out.bytes.length,3464);
 sourceResult=0;result=run(256,3,true);assert.equal(result.rc,0);assert.equal(result.out.bytes[0],9);assert.equal(sourceCalls,2);
 result=run(256,1,true);assert.equal(sourceCalls,3);
 for(const args of [[163,3,true],[256,0,true],[256,4,true],[256,3,false]])assert.equal(run(...args).rc,7);
 assert.equal(targetCalls,4);assert.equal(events.filter(e=>e.event==='asd-source-snapshot-decision').length,3);
 const before=fs.readFileSync(path.join('/Volumes/d/18pm_camera/work/pudding4050-393-20261104/candidate/module/profiles',name,'scripts/awb-live.js'),'utf8');
 const restore=src.replace('legend===1||legend===2||legend===3','legend===1||legend===2').replace('assert(routeSourceSnapshot(256,2,true));assert(routeSourceSnapshot(256,3,true));','assert(routeSourceSnapshot(256,2,true));').replace('[[163,1,true],[167,2,true],[163,3,true],[256,0,true],[256,4,true],[256,1,false],[256,3,false],[256,null,true]]','[[163,1,true],[167,2,true],[256,0,true],[256,1,false],[256,null,true]]').replace('module:256,legends:[1,2,3],previewMetadataUnchanged:true','module:256,legends:[1,2],previewMetadataUnchanged:true');
 assert.equal(restore,before,'baseline recovered by removing exact gate/test/log changes');
 console.log('PASS '+name+': M10R source route, failed result no write, unrelated scope original, exact baseline recovery');
}
