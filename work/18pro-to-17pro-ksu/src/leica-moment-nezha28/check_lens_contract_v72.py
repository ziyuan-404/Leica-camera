#!/usr/bin/env python3
"""One offline ELF/host check for the v72 CV observer. No phone/native execution."""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

from check_legend_preview_original import elf

SRC = Path(__file__).resolve().parent
PI = SRC.parents[1] / 'evidence/leica-moment-nezha28/phone-integration'
SOURCE = SRC / 'legend_color_tuning_lens_contract_v72_trial.js'
text = SOURCE.read_text()
spec_text = re.search(r'const lensContractSpec=(\{.*?\n\});', text, re.S).group(1)
spec = json.loads(subprocess.check_output(['node', '-e', f'console.log(JSON.stringify({spec_text}))'], text=True))
checks = []
for key, name, getter, digest in [
    ('core', 'camera.qcom.core.so', 0x5fa520, '07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a'),
    ('iq', 'libhwliqinterface2.so', 0x204240, '8ac33ee20a03924cc21a0efa8aad8656487afc79bda6a0edfb4ee7a9d559ef01'),
]:
    data, bid, syms, rels, read = elf(PI / ('target-' + name))
    s = spec[key]
    assert hashlib.sha256(data).hexdigest() == digest and bid == s['buildId']
    assert read(s['ctor'] + 0x28, 8).hex() == s['ctorVtableHead']
    # Constructor writes schema 1.2.2, module ID at +0x68, and the exact CV vtable.
    assert read(s['ctor'] + 0x10, 12).hex() == '220080524300805244008052'
    assert read(s['ctor'] + 0x30, 12).hex() == '7f6a00b97f4207f8680200f9'
    adrp, add = struct.unpack('<2I', read(s['ctor'] + 0x28, 8))
    imm = ((adrp >> 5 & 0x7ffff) << 2) | (adrp >> 29 & 3)
    if imm & 0x100000:
        imm -= 0x200000
    assert ((s['ctor'] + 0x28) & ~4095) + (imm << 12) + (add >> 10 & 4095) == s['vtable']
    # Original getter dereferences ModuleData -> node-list -> first defining node,
    # and ModuleData+0x30 is the owning ParameterSetManager. No guessed traversal.
    for delta, head in [(0x650, '0b1b40f9'), (0x658, '701140f9'), (0x660, '1c0240f9'), (0x668, '651940f9')]:
        assert read(getter + delta, 4).hex() == head
    checks.append(dict(library=name, buildId=bid, vtable=hex(s['vtable'])))

# Reuse the exact reader and routing callbacks without native manager calls.
host = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(process.argv[1],'utf8'),blocks=[],sent=[];let next=0x100000n,reads=0,rangeChecks=0,callbacks;
class Pointer{
 constructor(v){this.v=BigInt(v instanceof Pointer?v.v:v);}add(n){return new Pointer(this.v+BigInt(n));}and(v){return new Pointer(this.v&new Pointer(v).v);}
 compare(v){v=new Pointer(v).v;return this.v<v?-1:this.v>v?1:0;}equals(v){return this.compare(v)===0;}isNull(){return this.v===0n;}toString(){return '0x'+this.v.toString(16);}toUInt32(){return Number(this.v&0xffffffffn);}
 readU8(){return bytes(this,1).readUInt8();}readU16(){return bytes(this,2).readUInt16LE();}readU32(){return bytes(this,4).readUInt32LE();}readPointer(){return new Pointer(bytes(this,8).readBigUInt64LE());}
 readByteArray(n){return Uint8Array.from(bytes(this,n)).buffer;}readUtf8String(n){const available=block(this).data.length-Number(this.v-block(this).address),b=bytes(this,n===undefined?available:n),i=b.indexOf(0);if(n!==undefined&&i>=0)throw new Error('Frida exact-length NUL rejection');return b.subarray(0,i<0?b.length:i).toString();}
}
function block(p,n=1){return blocks.find(x=>p.v>=x.address&&p.v+BigInt(n)<=x.address+BigInt(x.data.length));}
function bytes(p,n){reads++;const b=block(p,n);if(!b)throw new Error('Unmapped host read');return b.data.subarray(Number(p.v-b.address),Number(p.v-b.address)+n);}
function alloc(n){const p=new Pointer(next);next+=BigInt((n+15)&~15);blocks.push({address:p.v,data:Buffer.alloc(n)});return p;}
function pointer(p,v){bytes(p,8).writeBigUInt64LE(new Pointer(v).v);}
function u32(p,v){bytes(p,4).writeUInt32LE(v);}
function str(s){const p=alloc(128);Buffer.from(s+'\0').copy(bytes(p,128));return p;}
const core={base:new Pointer(0x100000000n)},iq={base:new Pointer(0x200000000n)},tree=new Pointer(0x300000000n);
function cv(id,owner,options={}){
 const p=alloc(0xd0),data=alloc(0x38),list=alloc(8);pointer(p,options.badType?0xdead:core.base.add(0x1612230));pointer(p.add(8),str(options.badName?'wrong':'cv122_ipe_v2'));
 bytes(p.add(0x20),2).writeUInt16LE(1);bytes(p.add(0x22),2).writeUInt16LE(2);u32(p.add(0x24),options.badSchema?3:2);u32(p.add(0x68),id);pointer(p.add(0x30),data);pointer(data.add(0x20),list);pointer(data.add(0x30),owner);
 let parent=new Pointer(0),leaf;for(const [kind,value] of [[0,0],[1,1],[2,0],[3,8],[4,7]]){leaf=alloc(0x88);bytes(leaf.add(4),2).writeUInt16LE(kind);bytes(leaf.add(6),2).writeUInt16LE(value);pointer(leaf.add(0x18),parent);parent=leaf;}pointer(list,leaf);
 if(options.cycle)pointer(leaf.add(0x18),leaf);return p;
}
const context={core,iq,tree,address:iq.base.add(0x204240),ptr:v=>new Pointer(v),Uint8Array,Process:{findRangeByAddress(p){rangeChecks++;const b=block(p);return b?{base:new Pointer(b.address),size:b.data.length,protection:'rw-'}:null;}},Interceptor:{attach(p,c){callbacks=c;return {}; }},send:x=>sent.push(JSON.parse(JSON.stringify(x))),rpc:{exports:{}}};
const compiled=source.slice(source.indexOf('const lensContractSpec='),source.indexOf('for(const [key,m]'))+source.slice(source.indexOf('const lensContractRows='),source.indexOf('const prefix='))+source.slice(source.indexOf('let changed='));
vm.createContext(context);vm.runInContext(compiled,context);
let cases=0;
function query(owner,name,profile,module,stage=7){
 const m=alloc(64);[[0,0],[1,1],[2,0],[3,profile],[4,stage],[5,0],[6,0],[7,0]].forEach(([k,v],i)=>{u32(m.add(i*8),k);u32(m.add(i*8+4),v);});
 const args=[owner,str(name),m,new Pointer(8),new Pointer(0)],before=args.map(x=>x.toString()),frame={};callbacks.onEnter.call(frame,args);callbacks.onLeave.call(frame,module);cases++;assert.deepStrictEqual(args.slice(1).map(x=>x.toString()),before.slice(1));return args;
}
assert.throws(()=>str('cv122_ipe_v2').readUtf8String(64),/exact-length NUL/);
const first=new Pointer(0x400000000n),second=new Pointer(0x500000000n),good=cv(632,tree);
assert(query(first,'cv122_ipe_v2',8,good)[0].equals(tree));
let row=sent.filter(x=>x.event==='lens-contract-cv-selection').at(-1);assert.strictEqual(row.moduleId,632);assert.strictEqual(row.metadataAncestryRead,false);assert.strictEqual(row.physicalLensIdentityProven,false);assert.strictEqual(row.ownerTree,undefined);
assert(query(second,'cv122_ipe_v2',8,cv(8,second))[0].equals(second));row=sent.at(-1);assert.strictEqual(row.role,'target-skipped');assert.strictEqual(row.moduleId,8);assert.strictEqual(row.metadataAncestryRead,false);
assert(query(first,'cc15_ipe_v2',8,good)[0].equals(tree));
let count=sent.length;assert(query(first,'cv122_ipe_v2',0,good)[0].equals(first));assert.strictEqual(sent.length,count);
const rangeBefore=rangeChecks;assert(query(first,'lsc51_ofe_v2',8,good)[0].equals(first));assert.strictEqual(rangeChecks,rangeBefore);
for(const options of [{badType:true},{badName:true},{badSchema:true},{cycle:true}]){
 query(new Pointer(next+0x700000000n),'cv122_ipe_v2',8,cv(9,new Pointer(0),options));row=sent.at(-1);assert.strictEqual(!!row.error,!options.cycle);assert.strictEqual(row.moduleRead,!!options.cycle);
}
count=sent.length;query(second,'cv122_ipe_v2',8,cv(8,second));assert(sent.length>count); // Same selection may have a fresh module generation.
const before=reads,stop=context.rpc.exports.stop();assert.strictEqual(reads,before);assert.strictEqual(stop.errors,0);assert.strictEqual(stop.lensContractErrors,3);assert(stop.managerRetainedUntilProviderRestart&&stop.requiresProviderRestartBeforeScriptUnload);assert.strictEqual(stop.detachRequested,0);
count=sent.length;query(first,'cv122_ipe_v2',8,good);assert.strictEqual(sent.length,count);
assert(!/new NativeFunction|\.write|\.replace\(|\.detach\(/.test(source.slice(source.indexOf('function lensContractRead'),source.indexOf('const allowed='))));
console.log(JSON.stringify({passed:true,cases,rows:stop.lensContractRows.length,stopCacheOnly:true,hotPathRangeChecksForDeniedName:0}));
'''
subprocess.run(['node', '--check', str(SOURCE)], check=True)
host_result = json.loads(subprocess.check_output(['node', '-e', host, str(SOURCE)], text=True))
legacy = subprocess.run(['node', '-e', host, str(SRC / 'legend_color_tuning_lens_contract_trial.js')], capture_output=True, text=True)
assert legacy.returncode != 0 and 'AssertionError' in legacy.stderr
host_result['legacyV70RejectedByCorrectedStringContract'] = True
report = dict(passed=True, offlineOnly=True, phoneAccess=False, nativeExecuted=False,
              sourceSha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(), elfChecks=checks, host=host_result,
              limits=['No module ancestry or physical lens identity is inferred; provenance is collected separately.',
                      'Read-only observations do not validate preview/capture appearance or widen the existing wide route.',
                      'Listener and manager are retained until the owned provider restart before script unload.'])
out = PI / 'v72-lens-contract-check.json'
out.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
