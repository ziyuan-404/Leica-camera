#!/usr/bin/env python3
"""Verify direct original sensor registry traversal and exact ELF storage provenance."""
import hashlib
import json
import struct
import subprocess

from check_legend_preview_original import ROOT, elf

SCRIPT = ROOT / 'src/leica-moment-nezha28/probe_sensor_tuning_registry_trial.js'
TARGET = ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-camera.qcom.core.so'


def main():
    subprocess.run(['node', '--check', str(SCRIPT)], check=True)
    host = r'''
const assert=require('assert'),p=require(process.argv[1]);let cases=0;
class P{constructor(n){this.n=n;}add(n){return new P(this.n+n);}toString(){return '0x'+this.n.toString(16);}isNull(){return this.n===0;}equals(v){return this.n===v.n;}}
function fixture(){
 const memory=new Map(),base=new P(0x100000),backing=new P(0x2000),tt=new P(0x3000),st=new P(0x3100),managers=[new P(0x4000),new P(0x4200)],infos=[new P(0x8000),new P(0x9000)],states=[new P(0xa000),new P(0xa100)];
 const put=(a,v)=>memory.set(a.n,v),get=a=>{assert(memory.has(a.n),'unset '+a);const v=memory.get(a.n);return typeof v==='function'?v():v;};
 put(base.add(p.spec.guardVa),1);put(base.add(p.spec.instanceVa),backing);put(backing.add(0x1a0),4);put(backing.add(0x1d8),2);put(backing.add(0x1e0),tt);put(backing.add(0x1e8),st);
 for(let i=0;i<2;i++){put(tt.add(i*8),managers[i]);put(st.add(i*8),infos[i]);put(infos[i],new P(0xb000+i*0x100));put(managers[i].add(0x100),states[i]);put(states[i],new P(0xc000+i*0x100));const name=Buffer.alloc(256);Buffer.from('/odm/lib64/camera/com.qti.tuned.sensor'+i+'.bin').copy(name);put(managers[i],name);}
 const r={check:(a,n,alignment=1)=>{assert(!a.isNull(),'Null');assert(n<=4096&&a.n%alignment===0);return a;},pointer:a=>get(a),u8:a=>get(a),u32:a=>get(a),bytes:(a,n)=>{const v=get(a);assert(Buffer.isBuffer(v)&&v.length===n);return v;},utf8:(a,n)=>{const b=get(a).subarray(0,n);assert(!b.includes(0));return new TextDecoder('utf-8',{fatal:true}).decode(b);}};
 return {memory,base,backing,tt,st,managers,infos,states,put,r};
}
let f=fixture(),result=p.read(f.base,f.r);assert(result.stableRegistry&&result.rows.length===2&&result.rows[1].tree==='0xc100'&&result.rows[0].storedModuleName.endsWith('sensor0.bin'));cases++;
assert(result.rows.every(x=>x.stablePointers)&&result.rows[0].sensorModuleData==='0xb000');assert(result.readOnly&&!result.nativeCalls&&!result.heapScanned);cases++;
f=fixture();f.put(f.base.add(p.spec.guardVa),0);assert.throws(()=>p.read(f.base,f.r),/not constructed/);cases++;
f=fixture();f.put(f.backing.add(0x1d8),0);assert.throws(()=>p.read(f.base,f.r),/count bound/);cases++;
f=fixture();f.put(f.backing.add(0x1d8),33);assert.throws(()=>p.read(f.base,f.r),/count bound/);cases++;
f=fixture();f.put(f.backing.add(0x1a0),1);assert.throws(()=>p.read(f.base,f.r),/count bound/);cases++;
f=fixture();f.put(f.backing.add(0x1a0),65);assert.throws(()=>p.read(f.base,f.r),/count bound/);cases++;
f=fixture();f.put(f.states[0],new P(0));result=p.read(f.base,f.r);assert(result.rows[0].nullTree&&result.rows[1].tree==='0xc100');cases++;
f=fixture();f.put(f.managers[0].add(0x100),new P(0));result=p.read(f.base,f.r);assert(result.rows[0].nullTree&&result.rows[0].stablePointers);cases++;
f=fixture();f.put(f.managers[0],Buffer.alloc(256));assert.strictEqual(p.read(f.base,f.r).rows[0].storedModuleName,'');cases++;
f=fixture();f.put(f.managers[0],Buffer.alloc(256,65));result=p.read(f.base,f.r);assert(/NUL bound/.test(result.rows[0].error)&&result.rows[1].stablePointers);cases++;
f=fixture();f.put(f.st,new P(0));result=p.read(f.base,f.r);assert(/Null/.test(result.rows[0].error)&&result.rows[1].stablePointers);cases++;
f=fixture();let reads=0;f.put(f.states[0],()=>new P(++reads===1?0xc000:0xc010));assert(/changed/.test(p.read(f.base,f.r).rows[0].error));cases++;
f=fixture();reads=0;f.put(f.base.add(p.spec.instanceVa),()=>++reads===1?f.backing:new P(0x2100));assert.throws(()=>p.read(f.base,f.r),/Registry changed/);cases++;
console.log(JSON.stringify({passed:true,cases,spec:p.spec}));
'''
    result = json.loads(subprocess.check_output(['node', '-e', host, str(SCRIPT)], text=True))
    spec = result['spec']
    raw, build_id, symbols, _, read = elf(TARGET)
    assert hashlib.sha256(raw).hexdigest() == spec['sha256'] and build_id == spec['buildId']
    symbols = dict(symbols)
    checks = []
    for entry in spec['entries']:
        assert symbols[entry['symbol']] == entry['va'] and read(entry['va'], len(entry['head']) // 2).hex() == entry['head']
        checks.append(dict(va=hex(entry['va']), symbol=entry['symbol'], head=entry['head']))
    sites = [
        (0x1318860, [0xb0002108, 0x912c8108, 0x08dffd08, 0x360000e8, 0x90002100, 0x91398000],
         'static singleton guard0x1739b20; existing instance returned at0x1738e60'),
        (0x1319d10, [0xd503245f, 0xf9400008, 0xb941a109, 0x6b01013f, 0x54000089, 0xf940f109, 0xf8615920, 0xd65f03c0, 0xaa1f03e0, 0xd65f03c0],
         'tuning table at backing+1e0 indexed by camera argument below tuningCount+1a0'),
        (0x131a2f0, [0xd503245f, 0xf9400008, 0xb941d909, 0x6b01013f, 0x540000c9, 0xf940f50a, 0xf8615949, 0xb4000069, 0xf9400120, 0xd65f03c0, 0xaa1f03e0, 0xd65f03c0],
         'accepted sensor table backing+1e8 indexed below sensorCount+1d8; moduleData is row first pointer'),
        (0x15f5570, [0xd503245f, 0xf9408008, 0xb4000068, 0xf9400100, 0xd65f03c0, 0xaa1f03e0, 0xd65f03c0],
         'existing manager+100 state first pointer is original returned tree'),
        (0x15f5ab0, [0xd503245f, 0xd65f03c0], 'GetModuleName returns original manager base unchanged'),
        (0x15f5880, [0xaa1503e0, 0xaa1303e1, 0xf9000135, 0x97c00c6d, 0x360005a0],
         'original filename parse call; copy executes only after successful low-bit return'),
        (0x15f5894, [0xad410261, 0xb000050a, 0xad400a63, 0xad010281, 0xad000a83,
                      0xad430261, 0xad420a63, 0xad030281, 0xad020a83, 0xad450261,
                      0xad440a63, 0xad050281, 0xad040a83, 0xad470660, 0xad460e62,
                      0xf944914a, 0xad070680, 0xad060e82],
         'successful filename parse copies original256 filename bytes into manager base'),
        (0x12bab64, [0xf940f688, 0xb941da84, 0xf8645910, 0xf940f289, 0xf8647923],
         'same accepted sensor index selects original sensorInfo and original tuningManager for Probe'),
        (0x12bafb0, [0xb941da80, 0x1100040b, 0xb900dbff, 0xb901da8b],
         'accepted sensorCount increments only after successful probe path'),
    ]
    for va, words, meaning in sites:
        encoded = struct.pack('<' + 'I' * len(words), *words)
        assert read(va, len(encoded)) == encoded
        checks.append(dict(va=hex(va), instructions=encoded.hex(), meaning=meaning))
    source = SCRIPT.read_text()
    for forbidden in ['new NativeFunction', 'new SystemFunction', 'Interceptor.', 'Memory.scan', 'writeU32(', 'writePointer(', 'Memory.patchCode', 'Memory.protect']:
        assert forbidden not in source, forbidden
    report = dict(passed=True, offlineOnly=True, phoneAccess=False, nativeExecuted=False,
                  sha256=hashlib.sha256(SCRIPT.read_bytes()).hexdigest(), spec=spec, hostCases=result['cases'], elfChecks=checks,
                  nativeCalls=False, hooks=0, heapScan=False, readsExistingRegistryOnly=True,
                  limits=['Snapshot rows must be compared with actual original query tree; index is not inferred from zoom.',
                          'Original stored name does not verify file SHA or aliases; concurrent native free/remap remains a limitation.'])
    out = ROOT / 'evidence/leica-moment-nezha28/phone-integration/sensor-tuning-registry-host-check.json'
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, hostCases=result['cases'], elfChecks=len(checks), sha256=report['sha256'], output=str(out))))


if __name__ == '__main__':
    main()
