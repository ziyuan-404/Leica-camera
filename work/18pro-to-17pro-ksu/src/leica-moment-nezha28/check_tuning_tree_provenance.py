#!/usr/bin/env python3
"""Run bounded provenance cases and verify the two real exported whole-entry ABIs."""
import hashlib
import json
import struct
import subprocess

from check_legend_preview_original import ROOT, elf

SCRIPT = ROOT / 'src/leica-moment-nezha28/observe_tuning_tree_provenance_trial.js'
TARGET = ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-camera.qcom.core.so'


def main():
    subprocess.run(['node', '--check', str(SCRIPT)], check=True)
    host = r'''
const assert=require('assert'),p=require(process.argv[1]);let cases=0;
class P{constructor(n){this.n=n;}add(n){return new P(this.n+n);}}
function filename(bytes){
 const r={check:(a,n)=>{assert(a.n>=0&&a.n+n<=bytes.length,'unreadable');return a;},u8:a=>bytes[a.n],
  utf8:(a,n)=>{const b=bytes.subarray(a.n,a.n+n);assert(!b.includes(0),'NUL must not reach readUtf8String(length)');return new TextDecoder('utf-8',{fatal:true}).decode(b);}};
 return p.path(new P(0),r);
}
let path=filename(Buffer.from('/odm/etc/camera/超广角.bin\0ignored'));
assert.strictEqual(path.filePath,'/odm/etc/camera/超广角.bin');assert(path.absolutePath);cases++;
assert.strictEqual(filename(Buffer.from('/a\0trailing')).filePath,'/a');cases++;
assert.throws(()=>filename(Buffer.from('\0')),/Empty/);cases++;
assert.throws(()=>filename(Buffer.alloc(1024,65)),/NUL not found/);cases++;
assert.throws(()=>filename(Buffer.from('/a')),/unreadable/);cases++;
assert.throws(()=>filename(Buffer.from([47,255,0])));cases++;
const longest=filename(Buffer.concat([Buffer.from('/'+'a'.repeat(1022)),Buffer.from([0])]));assert.strictEqual(longest.pathBytes,1023);cases++;
const s=p.state(),key='generation|0x1234',manager='0x1234';
function load(v,status=0){const t=p.beginLoad(s,key,manager,v);p.endLoad(s,t,status);return t;}
function get(tree='0x5678'){return p.endGet(s,p.beginGet(s,key,manager),tree);}
assert(!get().sameManagerSuccessfulLoadObserved);cases++;
load(path);let row=get();assert(row.sameManagerSuccessfulLoadObserved&&row.filePath===path.filePath&&row.tree==='0x5678');cases++;
assert(!get().changed);assert(get('0x5679').changed);cases++;
load({filePath:'/odm/etc/camera/new.bin',absolutePath:true},1);row=get();assert(!row.sameManagerSuccessfulLoadObserved&&row.filePath===null);cases++;
load({filePath:'relative.bin',absolutePath:false});assert(!get().sameManagerSuccessfulLoadObserved);cases++;
load(path);row=get('0x0');assert(row.nullTree&&row.sameManagerSuccessfulLoadObserved);cases++;
const before=p.beginGet(s,key,manager);load({filePath:'/new.bin',absolutePath:true});
assert(!p.endGet(s,before,'0x5678').stableLoadAcrossGet);assert.strictEqual(get().filePath,'/new.bin');cases++;
const loading=p.beginLoad(s,key,manager,path),during=p.beginGet(s,key,manager);p.endLoad(s,loading,0);
assert(!p.endGet(s,during,'0x5678').sameManagerSuccessfulLoadObserved);cases++;
const a=p.beginLoad(s,key,manager,path),b=p.beginLoad(s,key,manager,{filePath:'/other.bin',absolutePath:true});
p.endLoad(s,b,0);assert(!get().sameManagerSuccessfulLoadObserved);p.endLoad(s,a,0);assert(!get().sameManagerSuccessfulLoadObserved);cases++;
load(path);assert(get().sameManagerSuccessfulLoadObserved);cases++;
load({filePath:null,absolutePath:false,pathError:'unreadable'});assert(!get().sameManagerSuccessfulLoadObserved);cases++;
const full=p.state();for(let i=0;i<p.spec.managerLimit;i++)p.endLoad(full,p.beginLoad(full,'g|'+i,'0x'+i,path),0);
const refused=p.beginLoad(full,'g|overflow','0xdead',path);assert(!refused.tracked&&full.managers.size===64&&full.managerLimitRejected===1);cases++;
for(const entry of full.managers.values())for(const value of Object.values(entry))assert(value===null||['string','number','boolean'].includes(typeof value));cases++;
const stopped={stopped:false,hooks:[1,2],counts:{activeCalls:1}};const end=p.stopState(stopped);
assert(end.stopped&&end.retainedListeners===2&&end.detachRequested===0&&end.counts.activeCalls===1);cases++;
console.log(JSON.stringify({passed:true,cases,spec:p.spec}));
'''
    result = json.loads(subprocess.check_output(['node', '-e', host, str(SCRIPT)], text=True))
    spec = result['spec']
    raw, build_id, symbols, _, read = elf(TARGET)
    assert hashlib.sha256(raw).hexdigest() == spec['sha256']
    assert build_id == spec['buildId']
    symbols = dict(symbols)
    checks = []
    for entry in spec['entries']:
        assert symbols[entry['symbol']] == entry['va']
        assert read(entry['va'], 16).hex() == entry['head']
        checks.append({'symbol': entry['symbol'], 'va': hex(entry['va']), 'wholeEntryGuard': entry['head']})
    sites = [
        (0x15f5484, [0xaa0103f4, 0xf9408016], 'filename=x1; manager=x0; backing state=manager+0x100'),
        (0x15f5494, [0xaa1403e0, 0x94003c84], 'original filename passed to FOpen'),
        (0x15f54a4, [0xaa1403e0, 0x940040c4], 'same filename passed to GetFileSize'),
        (0x15f54d0, [0xaa1403e1, 0x52800022, 0xaa1403e3, 0xaa1303e4, 0x52800035,
                       0x940040bb, 0xeb00029f, 0x54000061, 0x2a1f03f5, 0xf9000ad4],
         'FRead length comparison; status becomes0 only after complete read'),
        (0x15f5500, [0x2a1503e0], 'original integer loader status returned in w0'),
        (0x15f5518, [0x52800035, 0x2a1503e0], 'FOpen failure returns1'),
        (0x15f5570, [0xd503245f, 0xf9408008, 0xb4000068, 0xf9400100, 0xd65f03c0,
                       0xaa1f03e0, 0xd65f03c0], 'GetChromatix returns *[manager+0x100] or NULL in x0'),
    ]
    for va, words, meaning in sites:
        encoded = struct.pack('<' + 'I' * len(words), *words)
        assert read(va, len(encoded)) == encoded
        checks.append({'va': hex(va), 'instructions': encoded.hex(), 'meaning': meaning})
    source = SCRIPT.read_text()
    for forbidden in ['new NativeFunction', 'new SystemFunction', 'writeU32(', 'writePointer(', '.replace(',
                      'replaceFast(', 'Memory.patchCode', 'Memory.protect', 'listener.detach(', '.readPointer(']:
        assert forbidden not in source, forbidden
    assert source.count('Interceptor.attach(') == 1 and len(spec['entries']) == 2
    callbacks = source[source.index('onEnter(args)'):source.index('});state.hooks.push')]
    assert 'findModule' not in callbacks and 'getExport' not in callbacks
    assert 'readUtf8String(n)' in source and 'readUtf8String()' not in source
    report = dict(passed=True, offlineOnly=True, phoneAccess=False, nativeExecuted=False,
                  script=str(SCRIPT.relative_to(ROOT)), sha256=hashlib.sha256(SCRIPT.read_bytes()).hexdigest(),
                  hostCases=result['cases'], elfChecks=checks, spec=spec, nativeHooks=2,
                  wholeEntriesOnly=True, nativeCalls=False, metadataWritten=False,
                  nativePathValidatedOnlyAtInstall=True, mapPointersAreStrings=True,
                  listenersRetainedUntilOwnedProviderRestart=True,
                  limits=['Attach and receive module-ready before App/source manager coldstart.',
                          'Same-manager successful filename load and returned tree; no tree dereference or physical role inference.',
                          'No CreateTunedModeTree observation, file hash/alias validation or manager destructor/address reuse proof.'])
    out = ROOT / 'evidence/leica-moment-nezha28/phone-integration/tuning-tree-provenance-host-check.json'
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, hostCases=result['cases'], elfChecks=len(checks), sha256=report['sha256'], output=str(out))))


if __name__ == '__main__':
    main()
