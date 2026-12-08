#!/usr/bin/env python3
"""One ELF/actual-callback host check for read-only mode assembly observation."""
import hashlib,json,re,struct,subprocess
from pathlib import Path
from check_legend_preview_original import elf
SRC=Path(__file__).resolve().parent
PI=SRC.parents[1]/'evidence/leica-moment-nezha28/phone-integration'
SCRIPT=SRC/'observe_lens_contract_customization_trial.js'
text=SCRIPT.read_text()
spec_text=re.search(r'const lensCustomizationSpec=(\{.*?\n\});',text,re.S).group(1)
spec=json.loads(subprocess.check_output(['node','-e',f'console.log(JSON.stringify({spec_text}))'],text=True))
files={
 'override':('target-com.qti.chi.override.so','122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda'),
 'metadata':('lens_contract-target-libcamxmetadata.so','ab75385ef6655fddf8383c1027052bf9b8d2dc5576e392c60a1259373711ce24')}
modules={};checks=[]
for k,(name,digest) in files.items():
    row=elf(PI/name);assert hashlib.sha256(row[0]).hexdigest()==digest and row[1]==spec[k]['buildId'];modules[k]=row
for key,owner,offset,symbol,head in spec['entries']:
    row=modules[owner];assert row[4](offset,16).hex()==head
    if symbol:assert dict(row[2])[symbol]==offset
    checks.append(dict(kind='wholeEntry',name=key,address=hex(offset),symbol=symbol))
read=modules['override'][4]
for offset,value in [(spec['section'],b'com.xiaomi.customization'),(spec['controlName'],b'tuning.control'),(spec['sensorName'],b'tuning.sensor')]:
    assert read(offset,64).split(b'\0')[0]==value
# Exact virtual calls/return addresses and byte-valued customization producers.
for address,head in {0x67b938:'80013fd6',0x67bd0c:'a0013fd6',0x67bd14:'75000836',0x67bd18:'00004039',0x67bd1c:'60220079',0x67b954:'15004039',0x67b108:'e72f00f9',0x67b450:'a15301d1',0x67b458:'2e000394',0x6bec30:'32f20194',0x6be120:'f50301aa',0x6be17c:'a70240b9',0x67bd7c:'75001836',0x67bd80:'07004039',0x67bd84:'672200b9'}.items():
    assert read(address,4).hex()==head,(hex(address),read(address,4).hex())
    checks.append(dict(kind='producerInstruction',address=hex(address),head=head))
assert read(0xbd4c4,32).split(b'\0')[0]==b'tuning.feature0'
assert read(0x99d01,100).split(b'\0')[0]==b'CameraUsecaseBase::ExecuteCaptureRequest for frame %d with %d output buffers'
# Param arg7 can be NULL; Adjust observes Fill's actual local 0x44-byte struct.
assert spec['adjustReturn']==0x67b45c and spec['fillReturn']==0x6bec34
assert spec['controlReturn']==0x67b93c and spec['sensorReturn']==0x67bd10
meta=modules['metadata']
for symbol,vtable,entry in [('_ZTV16NativeMetaBuffer',0x784f0,0x6aa60),('_ZTV19FrameworkMetaBuffer',0x78018,0x2e820)]:
    assert dict(meta[2])[symbol]+16==vtable
    assert meta[3][vtable+0x20]['value']==entry
    checks.append(dict(kind='actualDerivedVtable',symbol=symbol,slot=hex(vtable+0x20),entry=hex(entry)))
assert 'new NativeFunction' not in text and 'Memory.alloc' not in text
assert not re.search(r'\.write\w*\(|\.replace\(|\.detach\(|args\[\d+\]\s*=',text)
subprocess.run(['node','--check',str(SCRIPT)],check=True)
host=r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');const source=fs.readFileSync(process.argv[1],'utf8');
const spec=vm.runInNewContext('('+source.match(/const lensCustomizationSpec=(\{[\s\S]*?\n\});/)[1]+')');
let next=0x10000n,reads=0,ranges=0,now=10000,cases=0;const blocks=[],sent=[],callbacks={};
class P{constructor(v){this.v=BigInt(v instanceof P?v.v:v);}add(n){return new P(this.v+BigInt(n));}and(p){return new P(this.v&new P(p).v);}compare(p){p=new P(p).v;return this.v<p?-1:this.v>p?1:0;}equals(p){return this.compare(p)===0;}isNull(){return this.v===0n;}toUInt32(){return Number(this.v&0xffffffffn);}toString(){return '0x'+this.v.toString(16);}strip(){return this;}readU8(){return bytes(this,1)[0];}readU32(){return bytes(this,4).readUInt32LE();}readByteArray(n){return Uint8Array.from(bytes(this,n)).buffer;}}
function block(p){return blocks.find(b=>p.v>=b.base&&p.v<b.base+BigInt(b.data.length));}
function bytes(p,n){reads++;const b=block(p);if(!b||p.v+BigInt(n)>b.base+BigInt(b.data.length))throw Error('Unmapped');return b.data.subarray(Number(p.v-b.base),Number(p.v-b.base)+n);}
function alloc(n){const p=new P(next);next+=BigInt((n+15)&~15);blocks.push({base:p.v,data:Buffer.alloc(n)});return p;}
function u32(p,v){bytes(p,4).writeUInt32LE(v);}
function modes(profile=8,sensor=1){const p=alloc(0x44);u32(p,8);[[0,0],[1,sensor],[2,0],[3,profile],[4,7],[5,0],[6,0],[7,0]].forEach(([k,v],i)=>{u32(p.add(4+8*i),k);u32(p.add(8+8*i),v);});return p;}
const base=new P(0x100000000n),entryAddresses=Object.fromEntries(spec.entries.map(([k],i)=>[k,new P(0x200000000n+BigInt(i)*0x1000n)]));
const context={lensCustomizationSpec:spec,customizationModules:{override:{base}},entryAddresses,ptr:v=>new P(v),Uint8Array,DataView,Date:{now:()=>now},Process:{findRangeByAddress(p){ranges++;const b=block(p);return b?{base:new P(b.base),size:b.data.length,protection:'rw-'}:null;}},Interceptor:{attach(p,c){callbacks[Object.keys(entryAddresses).find(k=>entryAddresses[k].equals(p))]=c;return {};}},rpc:{exports:{}},send:x=>sent.push(JSON.parse(JSON.stringify(x)))};
const compiled=source.slice(source.indexOf('function lensContractCheck'),source.indexOf('const customizationModules='))+source.slice(source.indexOf('const overrideBase='));vm.createContext(context);vm.runInContext(compiled,context);
function enter(k,args,ret=0,threadId=1){const f={returnAddress:new P(ret),threadId};callbacks[k].onEnter.call(f,args);return f;}
function leave(k,f,result=0){callbacks[k].onLeave.call(f,new P(result));}
function tag(k,meta,value,method='nativeTag',options={}){const ptr=value===null?new P(0):alloc(1);if(value!==null)bytes(ptr,1)[0]=value;const args=[meta,base.add(spec.section),base.add(k==='control'?spec.controlName:spec.sensorName),new P(0)];if(options.wrongName)args[2]=new P(9);if(options.wrongMeta)args[0]=new P(9);if(options.wrongCategory)args[3]=new P(1);const f=enter(method,args,base.add(options.wrongCaller?7:k==='control'?spec.controlReturn:spec.sensorReturn));const before=reads;leave(method,f,ptr);return reads-before;}
function start(sensor=1,profile=8,withRequest=true){now+=2000;const meta=new P(0x900000n),request=alloc(4);u32(request,73);const e=withRequest?enter('execute',[new P(0x800000n),request]):null;const f=enter('fill',[meta,new P(0),new P(sensor),new P(0),new P(0),new P(0),new P(0),new P(0)],base.add(withRequest?spec.fillReturn:7));const p=modes(profile,sensor);const a=enter('adjust',[meta,p],base.add(spec.adjustReturn));return {meta,request,e,f,a,p};}
function end(s){leave('adjust',s.a);leave('fill',s.f);if(s.e)leave('execute',s.e);cases++;}
let s=start();assert.strictEqual(tag('control',s.meta,2),1);assert.strictEqual(tag('sensor',s.meta,4,'frameworkTag'),1);u32(s.p.add(0x10),4);end(s);
let row=sent.filter(r=>r.event==='lens-customization-selection').at(-1);assert.strictEqual(row.naturalSensorMode,1);assert.strictEqual(row.beforeAdjust.kind1,1);assert.strictEqual(row.afterAdjust.kind1,4);assert.strictEqual(row.control.value,2);assert.strictEqual(row.sensor.value,4);assert.strictEqual(row.controlBit1Observed,true);assert.strictEqual(row.kind1Changed,true);assert.strictEqual(row.request.frame,73);assert.strictEqual(row.requestAssociationProven,true);assert.strictEqual(row.physicalCameraId,null);assert.strictEqual(row.queryTreeAssociationProven,false);assert.strictEqual(row.fillOutput,null);
s=start();assert.strictEqual(tag('control',s.meta,0),1);end(s);row=sent.at(-1);assert.strictEqual(row.controlBit1Observed,false);assert.strictEqual(row.sensor,null);
s=start(1,7,false);assert.strictEqual(tag('control',s.meta,null),0);assert.strictEqual(tag('sensor',s.meta,null),0);end(s);row=sent.at(-1);assert.strictEqual(row.request,null);assert.strictEqual(row.requestAssociationProven,false);assert.strictEqual(row.control.present,false);
for(const options of [{wrongCaller:true},{wrongMeta:true},{wrongName:true},{wrongCategory:true}]){s=start();const before=ranges;assert.strictEqual(tag('control',s.meta,2,'nativeTag',options),0);assert.strictEqual(ranges,before);end(s);cases++;}
s=start();const nested=enter('adjust',[s.meta,modes()],7);assert.strictEqual(tag('control',s.meta,2),0);leave('adjust',nested);assert.strictEqual(tag('control',s.meta,2),1);end(s);
// Invalid count / span fails safely; ordinary pre-Adjust profile is also observed because Adjust may override it.
s=start(1,0);u32(s.p.add(0x20),8);end(s);let snapshot=context.rpc.exports.snapshot();assert.strictEqual(snapshot.counts.selected,9);assert.strictEqual(snapshot.rows.at(-1).beforeAdjust.profile,0);assert.strictEqual(snapshot.rows.at(-1).afterAdjust.profile,8); // Do not miss customization turning ordinary into Legend.
now+=2000;const bad=alloc(4),meta=new P(0x900000n);u32(bad,99);const bf=enter('fill',[meta,new P(0),new P(1),new P(0),new P(0),new P(0),new P(0),new P(0)]);const ba=enter('adjust',[meta,bad],base.add(spec.adjustReturn));leave('adjust',ba);leave('fill',bf);cases++;assert.strictEqual(context.rpc.exports.snapshot().counts.errors,1);
// A selected outer sample cannot borrow a nested overflow frame.
s=start();const nestedFrames=[];for(let i=0;i<9;i++)nestedFrames.push(enter('adjust',[s.meta,s.p],7));assert.strictEqual(tag('control',s.meta,2),0);for(const f of nestedFrames.reverse())leave('adjust',f);assert.strictEqual(tag('control',s.meta,2),1);end(s);
// Throttle precedes any mode read; same-thread direct request identity is required.
const p=modes(),ff=enter('fill',[meta,new P(0),new P(1),new P(0),new P(0),new P(0),new P(0),new P(0)]),beforeThrottle=reads,aa=enter('adjust',[meta,p],base.add(spec.adjustReturn));assert.strictEqual(reads,beforeThrottle);leave('adjust',aa);leave('fill',ff);cases++;
// stop only copies JS cache, retains all five listeners, and active returns perform no native reads.
s=start();const beforeStop=reads,stop=context.rpc.exports.stop();assert.strictEqual(reads,beforeStop);assert.strictEqual(stop.retainedListeners,5);assert.strictEqual(stop.detachRequested,0);assert.strictEqual(stop.stopNativeCalls,false);assert.strictEqual(stop.nativeCallsAdded,0);assert(stop.requiresProviderRestartBeforeScriptUnload);const events=sent.length;end(s);assert.strictEqual(reads,beforeStop);assert.strictEqual(sent.length,events);assert.strictEqual(context.rpc.exports.snapshot().activeThreads,0);
console.log(JSON.stringify({passed:true,cases,exactCallerTagFilters:true,unrelatedGetTagRangeReads:0,actualModeBeforeAfter:true,nestedCallsShadowed:true,overflowSkipped:true,nullTagsSafe:true,requestFrameOnlyOnDirectChain:true,stopCacheOnly:true,metadataWrites:0,nativeCallsAdded:0}));
'''
result=json.loads(subprocess.check_output(['node','-e',host,str(SCRIPT)],text=True))
report=dict(passed=True,offlineOnly=True,phoneAccess=False,nativeExecuted=False,sourceSha256=hashlib.sha256(SCRIPT.read_bytes()).hexdigest(),elfChecks=checks,host=result,limits=['Target customization only; no original source runtime or physical lens is inferred.','At most one sample per second and 256 rows; exact caller/name/metadata filters precede GetTag data reads.','Owned provider restart before script unload remains required.'])
(PI/'lens_contract-customization-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(passed=True,elfChecks=len(checks),sourceSha256=report['sourceSha256'],host=result)))
