'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const dir=__dirname,base=fs.readFileSync(path.join(dir,'legend_offcam_preprocess_abi_trial.js'),'utf8');
const code=fs.readFileSync(path.join(dir,'legend_offcam_preprocess_abi_observe_trial.js'),'utf8');
const begin='  // BEGIN JPEG_REQUEST_DIAGNOSTIC:',end='  // END JPEG_REQUEST_DIAGNOSTIC\n';
const a=code.indexOf(begin),b=code.indexOf(end,a)+end.length;assert(a>=0&&b>a);
const block=code.slice(a,b);
const restored=(code.slice(0,a)+code.slice(b))
 .replace('          observeJpegRequest(m,entry,args,this.returnAddress); // JPEG_REQUEST_DIAGNOSTIC_CALL\n','')
 .replace('imageQualityAccepted:false,jpegRequestDiagnostics};}};','imageQualityAccepted:false};}};');
assert.strictEqual(restored,base,'diagnostic must leave every original bridge byte unchanged');
assert(!/\.write|Interceptor\.|NativeFunction|Memory\.|retval|args\[1\]\s*=/.test(block));
class P{
 constructor(v){this.v=BigInt(v);} add(v){return new P(this.v+BigInt(v));} sub(p){return new P(this.v-p.v);}
 and(p){return new P(this.v&p.v);} isNull(){return this.v===0n;} equals(p){return this.v===p.v;}
 compare(p){return this.v<p.v?-1:this.v>p.v?1:0;} strip(){return new P(this.v&0x0000ffffffffffffn);}
 toString(){return '0x'+this.v.toString(16);} readPointer(){reads.push(this.v);if(readThrows)throw Error('simulated native read failure');return new P(0x1234n);}
}
let reads=[],readThrows=false,rangeSize=0x80,protection='rw-';const ptr=v=>new P(v),engine={base:ptr(0x100000)},jpeg={name:'com.xiaomi.plugin.offcamjpeg.so',path:'/source/jpeg',base:ptr(0x200000)};
const engineModule={name:'libmialgoengine.so',path:'/target/engine',base:engine.base};
const events=[],context={ptr,engine,pluginSpecs:{[jpeg.name]:{id:'pinned-at-install'}},send:x=>events.push(x),Process:{
 findModuleByAddress(p){if(p.v>=0x100000n&&p.v<0x120000n)return engineModule;if(p.v>=0x200000n&&p.v<0x210000n)return jpeg;return null;},
 findRangeByAddress(p){return p.v>=0x300000n&&p.v<0x300100n?{base:ptr(0x300000),size:rangeSize,protection}:null;},getCurrentThreadId(){return 12;}}};
vm.createContext(context);vm.runInContext(block+'\nthis.api={observeJpegRequest,diagnosticWord,jpegRequestDiagnostics};',context);const {api}=context;
api.observeJpegRequest(jpeg,ptr(0x200100),[ptr(1),ptr(0xb400000000300000n)],ptr(0x002100000011edecn));
assert.strictEqual(events.length,1);assert.strictEqual(events[0].originalFilterAllows,false);assert.strictEqual(events[0].stripWouldAllow,true);assert.strictEqual(events[0].skipReason,'raw-caller-unmapped');
assert.deepStrictEqual(reads,[0xb400000000300070n,0xb400000000300078n],'actual reads must retain allocation tag');
assert(events[0].adjacentWord78Meaning.includes('outside target'));assert.strictEqual(events[0].filterChanged,false);
rangeSize=0x7f;reads=[];assert.strictEqual(api.diagnosticWord(ptr(0x300000),0x78).read,false);assert.strictEqual(reads.length,0);
rangeSize=0x80;protection='---';assert.strictEqual(api.diagnosticWord(ptr(0x300000),0x70).read,false);protection='rw-';
assert.strictEqual(api.diagnosticWord(ptr(0x300001),0x70).read,false);assert.strictEqual(api.diagnosticWord(ptr(0),0x70).read,false);
readThrows=true;api.observeJpegRequest(jpeg,ptr(0x200100),[ptr(1),ptr(0x300000)],ptr(0x11edec));assert.strictEqual(api.jpegRequestDiagnostics.errors,1);readThrows=false;
for(let i=0;i<20;i++)api.observeJpegRequest(jpeg,ptr(0x200100),[ptr(1),ptr(0x300000)],ptr(0x11edec));
assert.strictEqual(api.jpegRequestDiagnostics.seen,22);assert.strictEqual(api.jpegRequestDiagnostics.logged,8);assert.strictEqual(events.length,8);
const seen=api.jpegRequestDiagnostics.seen;api.observeJpegRequest({...jpeg,name:'other'},ptr(1),[],ptr(1));assert.strictEqual(api.jpegRequestDiagnostics.seen,seen);
console.log(JSON.stringify({passed:true,cases:10,originalBridgeUnchanged:true,logsBound:8,scope:'host diagnostic guards only; no native or PAC runtime proof'}));
