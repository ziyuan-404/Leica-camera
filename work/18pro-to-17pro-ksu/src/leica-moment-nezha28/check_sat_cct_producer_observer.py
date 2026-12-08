#!/usr/bin/env python3
"""Check the read-only SAT observer against real ELF and runnable host layout cases."""
import hashlib
import json
import struct
import subprocess

from check_real_cct_videoexif import ROOT, SPECS, elf_loads_and_id, read_va
from check_sat_cct_request_contract import SITES

SCRIPT = ROOT / 'src/leica-moment-nezha28/observe_sat_cct_producer_trial.js'


def main():
    subprocess.run(['node', '--check', str(SCRIPT)], check=True)
    host = r'''
const assert=require('assert'),p=require(process.argv[1]),memory=new Map();let cases=0;
class P{constructor(n){this.n=BigInt(n);}add(n){return new P(this.n+BigInt(n));}toString(){return '0x'+this.n.toString(16);}isNull(){return this.n===0n;}}
const ptr=n=>new P(n),key=p=>p.n.toString(),put=(p,v)=>memory.set(key(p),v),get=p=>{assert(memory.has(key(p)),'unset '+p);return memory.get(key(p));};
const r={check:(p,n,a=1)=>{assert(!p.isNull());assert(p.n%BigInt(a)===0n);assert(n<=4096);return p;},
 pointer:p=>get(p),u32:p=>get(p),u64:p=>{const v=get(p);assert.strictEqual(typeof v,'string');return v;},
 hex:(p,n)=>{assert.strictEqual(n,4);return get(p).toString(16).padStart(8,'0').match(/../g).reverse().join('');}};
const self=ptr(0x10000),manager=ptr(0x20000),input=ptr(0x30000),header=ptr(0x40000),output=ptr(0x50000);
put(self.add(0x10),manager);put(input,header);put(header,3);put(header.add(8),'18446744073709551614');
put(manager.add(0x3a8),3);put(manager.add(0x3b0),'18446744073709551613');put(manager.add(0x420),1);put(manager.add(0x964),0x12345678);
let sample=p.entry('process',[self,input],r);assert.strictEqual(sample.header.requestIdU64,'18446744073709551614');assert(!sample.headerMatchesManagerBefore.sameRequest);cases++;
put(manager.add(0x3b0),'18446744073709551614');put(manager.add(0x420),0);put(manager.add(0x964),0x87654321);
let result=p.returned('process',self,input,sample,0,r);assert(result.headerMatchesManagerAfter.sameRequest&&result.sameManager);assert.strictEqual(result.managerAfter.satCctRawHex,'21436587');cases++;
put(input.add(8),7);put(input.add(0x20),output);put(input.add(0x28),0);put(output.add(0x88),0x87654321);
sample=p.entry('getter',[self,input],r);put(input.add(0x28),0x124);result=p.returned('getter',self,input,sample,0,r);
assert(result.outputSatRead&&result.outputSatEqualsManagerAfter);assert.strictEqual(result.originalInnerStatusRawS32,0);cases++;
result=p.returned('getter',self,input,sample,-1,r);assert(!result.outputSatRead&&result.outputSatCctRawU32===undefined);cases++;
put(input.add(0x28),0x120);result=p.returned('getter',self,input,sample,0,r);assert(!result.outputSatRead);cases++;
put(input.add(0x28),0x124);put(input.add(0x20),ptr(0));result=p.returned('getter',self,input,sample,0,r);assert(!result.outputSatRead);cases++;
put(manager.add(0x3a8),4);result=p.returned('process',self,input,sample,0,r);assert(!result.headerMatchesManagerAfter.sameCamera);cases++;
const other=ptr(0x60000);put(self.add(0x10),other);for(const off of [0x3a8,0x3b0,0x420,0x964])put(other.add(off),get(manager.add(off)));
result=p.returned('process',self,input,sample,0,r);assert(!result.sameManager);cases++;
const payload=ptr(0x70000),entry=ptr(0x80000),info=ptr(0x90000);put(payload.add(0x250),2);put(payload,0x2a);put(payload.add(4),0x2b);
put(payload.add(0xc8+8),entry);put(entry,info);put(info.add(8),'9007199254740993');put(info.add(0x35c),7);put(self.add(0x1c348),0x11223344);
let oem=p.oem(self,payload,r);assert.strictEqual(oem.infos.length,1);assert.strictEqual(oem.infos[0].requestIdU64,'9007199254740993');assert.strictEqual(oem.videoExifSatCctRawHex,'44332211');cases++;
put(payload.add(0xc8+8),ptr(0));assert(p.oem(self,payload,r).infos[0].nullEntry);cases++;
put(payload.add(0xc8+8),entry);put(entry,ptr(0));assert(p.oem(self,payload,r).infos[0].nullInfo);cases++;
put(payload.add(0x250),49);assert.throws(()=>p.oem(self,payload,r),/count bound/);cases++;
let budget={calls:33,details:0};assert(!p.claim('process',budget)&&budget.details===0);budget.calls=60;assert(p.claim('process',budget));cases++;
budget={calls:999,details:0};assert(p.claim('getter',budget));budget.details=128;assert(!p.claim('getter',budget));cases++;
const state={stopped:false,hooks:[1,2,3],counts:{activeCalls:1}};const stop=p.stopState(state);assert(stop.stopped&&stop.retainedListeners===3&&stop.detachRequested===0&&stop.counts.activeCalls===1);cases++;
console.log(JSON.stringify({passed:true,cases,spec:p.spec}));
'''
    result = json.loads(subprocess.check_output(['node', '-e', host, str(SCRIPT)], text=True))
    checks = []
    files = {}
    for spec in result['spec']['modules']:
        local = SPECS[spec['role']]
        raw = (ROOT / local['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == spec['sha256'] == local['sha256']
        loads, build = elf_loads_and_id(raw)
        assert build == spec['buildId'] == local['buildId']
        files[spec['role']] = (raw, loads)
        for entry in spec['entries']:
            assert read_va(raw, loads, entry['va'], 16).hex() == entry['head']
            checks.append({'role': spec['role'], 'kind': entry['kind'], 'va': hex(entry['va']), 'wholeEntryGuard': entry['head']})
        for va, words, meaning in SITES[spec['role']]:
            encoded = struct.pack('<' + 'I' * len(words), *words)
            assert read_va(raw, loads, va, len(encoded)) == encoded
            checks.append({'role': spec['role'], 'va': hex(va), 'meaning': meaning})
    # Original whole-entry arguments: self=x0/input=x1, self=x0/getParam=x1, self=x0/payload=x1.
    for role, va, words in [
        ('target_awb_core', 0x1ca214, [0xaa0203f3, 0xaa0103f5, 0xaa0003f4]),
        ('target_awb_core', 0x1c7c04, [0xaa0003f4]),
        ('target_awb_core', 0x1c7c10, [0xaa0103f3]),
        ('target_core', 0x1560c84, [0xaa0103f8]),
        ('target_core', 0x1560ca0, [0xaa0003fa]),
    ]:
        raw, loads = files[role]
        encoded = struct.pack('<' + 'I' * len(words), *words)
        assert read_va(raw, loads, va, len(encoded)) == encoded
        checks.append({'role': role, 'va': hex(va), 'argumentGuard': encoded.hex()})
    text = SCRIPT.read_text()
    for forbidden in ['new NativeFunction', 'new SystemFunction', 'writeU32(', 'writePointer(', '.replace(', 'replaceFast(', 'Memory.patchCode', 'Memory.protect', 'listener.detach(']:
        assert forbidden not in text, forbidden
    assert 'readU64().toString()' in text and 'Number(p.readU64' not in text
    report = {'passed': True, 'offlineOnly': True, 'phoneAccess': False, 'nativeExecuted': False,
              'script': str(SCRIPT.relative_to(ROOT)), 'sha256': hashlib.sha256(SCRIPT.read_bytes()).hexdigest(),
              'hostCases': result['cases'], 'elfChecks': checks, 'spec': result['spec'],
              'nativeHooks': 3, 'wholeEntriesOnly': True, 'nativeCalls': False, 'metadataWritten': False,
              'u64IdentityKeptAsString': True, 'cacheFeedsConsumer': False,
              'listenersRetainedUntilOwnedProviderRestart': True,
              'limits': ['Raw SAT words/hex are not labelled Kelvin; ldr/str w registers do not alone prove numeric type.',
                         'Same-call camera/request/skip and type7 copy observations do not prove source consumer association.',
                         'First32 then every60th process/publish calls; maximum128 detail pairs each; type7 only getter budget.',
                         'Module/read lifetime races remain; listeners must survive until owned provider restart.']}
    out = ROOT / 'evidence/leica-moment-nezha28/phone-integration/sat-cct-producer-observer-host-check.json'
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed': True, 'hostCases': result['cases'], 'elfChecks': len(checks), 'sha256': report['sha256'], 'output': str(out)}))


if __name__ == '__main__':
    main()
