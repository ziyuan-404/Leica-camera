#!/usr/bin/env python3
"""Read-only ELF and host decoder checks; never execute Android code or use ADB."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
from check_legend_preview_original import ROOT, elf


def main():
    source = Path(__file__).with_name('observe_preview_gpu_m9_consumer_identity_trial.js')
    text = source.read_text()
    base = source.with_name('observe_m9_metadata_videoexif_registry_trial.js')
    companion = source.with_name('observe_preview_gpu_m9_metadata_identity_trial.js')
    expected = base.read_text()
    old = '          const cctContract=globalThis.nezha28CCTContractObserver;'
    new = """          const consumerIdentity=globalThis.nezha28M9ConsumerIdentityObserver;
          if(kind==='cct'&&consumerIdentity)consumerIdentity.sample(args[1],{kind,entryOffset:va,callerOffset:caller,sequence,thread:this.threadId,helperThis:args[0],wholeEntryGuarded:true,installer:'preview-gpu-m9-metadata-identity-v1'});
          const cctContract=globalThis.nezha28CCTContractObserver;"""
    assert expected.count(old) == 1
    expected = expected.replace(old,new)
    old = 'stop(){m9MetaStopped=true;m9MetaObserver.detach();for(const h of m9MetaHooks)h.detach();m9MetaHooks.length=0;return'
    new = 'stop(){m9MetaStopped=true;m9MetaObserver.detach();return'
    assert expected.count(old) == 1
    expected = expected.replace(old,new)
    old = 'lastEntrySourceWrapper:m9MetaLastEntrySourceWrapper,stopNativeQueryPerformed:false,readOnly:true,metadataWritten:false}'
    new = 'lastEntrySourceWrapper:m9MetaLastEntrySourceWrapper,retainedListeners:m9MetaHooks.length,detachRequested:0,requiresProviderRestartBeforeScriptUnload:true,stopNativeQueryPerformed:false,readOnly:true,metadataWritten:false}'
    assert expected.count(old) == 1
    expected = expected.replace(old,new)
    assert companion.read_text() == expected, 'Companion must have exactly callback + native-listener stop changes'
    paths = {
        'helper': ('src/nezha28-native/odm/lib64/libmetadataHelper.so', '06c396295d4e9f9e0078b4304f6a4f9c5ccd6979ee362f7b26ce4ac4139bbcc5', 'f104c12664f3260b6238fe1901654a59'),
        'plugin': ('src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so', '5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15', '610bba80296baa57f128bbc721436157'),
        'wrapper': ('src/nezha28-native/odm/lib64/libmetatagwrapper.so', '3786907c69ee6a927532f08db287b3fa0e7c5faa0a2af4ba7f5f4e35603fdecd', '1e4324525c32df80ae4613d9f2a0210d'),
        'metadata': ('evidence/leica-moment-nezha28/phone-integration/target-metadatautils.so', '423f0e64f6ce0043c372d2dc37aa0df8ea680480913f2d155df2d7a29babad25', '3c38d5e1c4299ddc32bd8cd950c967ff')}
    parsed = {}
    for key, (path, sha, bid) in paths.items():
        row = elf(ROOT/path)
        assert hashlib.sha256(row[0]).hexdigest() == sha and row[1] == bid
        parsed[key] = row
    _, _, symbols, relocs, read = parsed['helper']
    cct = '_ZN10metahelper18metadataHelperBase10GetRealCCTENSt3__110shared_ptrI10MiMetadataEEPj'
    assert dict(symbols)[cct] == 0x277dc
    slot = relocs[0x48768+0x2c0]
    assert slot == dict(type=257, symbol=cct, value=0x277dc, addend=0)
    assert read(0x277dc, 16).hex() == '3f2303d5ff4301d1fd7b02a9f65703a9'
    p_read = parsed['plugin'][4]
    assert p_read(0x97f8, 24).hex() == '280340f9086141f9e1830891e2330991e00319aa00013fd6'
    assert 0x980c+4 == 0x9810
    assert dict(parsed['metadata'][2])['_ZNK10MiMetadata4findEPKc'] == 0xdf30
    m_read = parsed['metadata'][4]
    assert m_read(0xdf30, 16).hex() == '3f2303d5ff0301d1fd7b01a9f51300f9'
    # The actual find entry forwards x8's 32-byte aggregate result unchanged.
    assert m_read(0xdef8, 32).hex() == '7f7e00a9081540f9750200b9096140390a1140f9080140f9690a00b96a2201a9'
    sites = {
        0x188b8: '3f2303d5ff4301d1fd7b02a9f65703a9',
        0x18910: 'e3188052',  # enum199: original byte camera field
        0x18b84: '08014039e0031f2a68020039',
        0x3d464: '3f2303d5ff8301d1fd7b03a9f52300f9',
        0x3d494: '68148052',  # enum163: original offsets0,4,8,0x10
        0x3d4d4: 'e80f40f9090140b9690200b9090540b9690600b9090940b9690a00b9081140b9680e00b9',
        0x3db20: '3f2303d5ff8301d1fd7b03a9f52300f9',
        0x3db50: '481e8052',  # enum242: original 100-byte raw structure
        0x3db90: 'e80f40f9090140b9690200b9090540b9690600b9091540b9691600b9091140b9691200b9090940b9690a00b9090d40b9690e00b9091940b9691a00b90081c43c01c1c33c02c1c13c03c1c23c6082843c61c2833c63c2823c62c2813c095940b9695a00b9095d40b9695e00b9086140b9686200b9'
    }
    for va, want in sites.items():
        assert read(va, len(want)//2).hex() == want, hex(va)
    tags = [(199, 'xiaomi.snapshot.physCameraId', 1),
            (163, 'com.qti.chi.multicamerainfo.MultiCameraIds', 20),
            (242, 'xiaomi.ai.asd.SnapshotReqInfo', 100)]
    w_read = parsed['wrapper'][4]
    for index, name, cap in tags:
        address = struct.unpack('<Q', w_read(0xc008+index*8, 8))[0]
        assert w_read(address, len(name)+1) == name.encode()+b'\0'
        assert f"name:'{name}',sourceIndex:{index},maximumBytes:{cap}" in text
    for forbidden in ['Interceptor.replace', 'NativeCallback', '.writePointer(', '.writeU32(', '.writeByteArray(', 'retval.replace', 'Memory.protect', 'Memory.patchCode', 'Stalker.']:
        assert forbidden not in text
    assert text.count('new NativeFunction(') == 1 and 'Interceptor.' not in text
    assert "['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']" in text
    assert 'counts.calls>=maximumCalls' in text and 'const maximumCalls=8;' in text
    assert 'helper.base.add(specs.helper.vptr)' in text and 'specs.helper.slot' in text
    assert 'outputRead:false' in text and 'original-helper-entry-before-execution' in text
    stop = text.split('stop(){stopped=true;', 1)[1].split('return snapshot();', 1)[0]
    assert all(item not in stop for item in ['.read', 'find(', 'NativeFunction', 'listeners', 'helper.', 'metadata.'])
    assert "m9MetaGuard(m,spec[1],spec[3])" in expected
    assert 'if(!returned.equals(st.base.add(caller)))' in expected
    assert expected.index('consumerIdentity.sample(') < expected.index("if(kind==='cct'&&cctContract")
    node = shutil.which('node')
    assert node
    subprocess.run([node, '--check', str(source)], check=True)
    subprocess.run([node, '--check', str(companion)], check=True)
    js = r'''
const assert=require('assert'),m=require(process.argv[1]);
const buf=Buffer.alloc(200);for(let i=0;i<buf.length;i++)buf[i]=i;
let maxRead=0,reads=0;
const r={key:p=>'0x'+p.toString(16),isNull:p=>p===0,add:(p,n)=>p+n,
check:(p,n)=>{assert(p>=1&&n>=0&&n<=100);maxRead=Math.max(maxRead,n);reads++;return p;},
hex:(p,n)=>buf.subarray(p,p+n).toString('hex'),u8:p=>buf[p],u32:p=>buf.readUInt32LE(p)};
const entry=(type,count,data=1)=>[123,0,type,0,BigInt(count),data];
let tests=0;
for(const s of m.names){let row=m.decode(entry(0,150),s,r);assert.equal(row.copiedBytes,s.maximumBytes);assert.equal(row.awbProducerAssociationProven,false);tests++;}
assert.equal(m.decode(entry(0,1),m.names[0],r).rawFirstByte,1);tests++;
assert.equal(m.decode(entry(1,25),m.names[2],r).rawWordsU32.length,25);tests++;
assert.equal(m.decode(entry(0,3),m.names[2],r).rawWordsU32.length,0);tests++;
for(const row of [entry(6,0,0),entry(0,0),entry(0,100,0)]){assert.equal(m.decode(row,m.names[0],r).present,false);tests++;}
assert(m.decode(entry(2,25),m.names[2],r).decodeSkipped);tests++;
for(const row of [entry(-1,1),entry(7,1),entry(0,1048577)]){assert.throws(()=>m.decode(row,m.names[2],r));tests++;}
assert.equal(maxRead,100);assert.equal(m.names.reduce((n,s)=>n+s.maximumBytes,0),121);tests+=2;
console.log(JSON.stringify({passed:true,cases:tests,maximumSingleReadBytes:maxRead,readerCalls:reads}));
'''
    host = json.loads(subprocess.check_output([node, '-e', js, str(source)], text=True))
    result = {'passed': True, 'offlineOnly': True, 'phoneTouched': False, 'androidNativeExecuted': False,
              'candidate': str(source), 'candidateSha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'companion': str(companion), 'companionSha256': hashlib.sha256(companion.read_bytes()).hexdigest(),
              'companionBase': str(base), 'companionBaseSha256': hashlib.sha256(base.read_bytes()).hexdigest(),
              'companionDiffExactlyVerified': True,
              'nativeFiles': {k: {'path': str(ROOT/v[0]), 'sha256': v[1], 'buildId': v[2]} for k,v in paths.items()},
              'wholeEntry': 'source GetRealCCT 0x277dc, PACIASP; source ST LR0x9810 only',
              'helperVtableSlot': '0x48768+0x2c0 -> exact exported entry',
              'checkedInstructionSites': len(sites)+4, 'hostChecks': host,
              'newNativeHooks': 0, 'sourceHelperInvocationsAdded': 0, 'readOnlyMetadataFindCallsPerSample': 3,
              'maximumCalls': 8, 'maximumCopiedIdentityBytesPerCall': 121,
              'nativePointersKeptAcrossReturn': False, 'metadataWritten': False,
              'producerRequestAssociationProven': False, 'snapshotRequestMemberSemanticsProven': False,
              'stopRetainsNativeListenerUntilOwnedProviderRestart': True,
              'liveExecuted': False}
    out = ROOT/'evidence/leica-moment-nezha28/preview_gpu_m9_consumer_identity_check.json'
    out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'passed': True, 'candidateSha256': result['candidateSha256'], 'companionSha256': result['companionSha256'], 'hostChecks': host, 'output': str(out)}))


if __name__ == '__main__':
    main()
