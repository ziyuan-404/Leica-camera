#!/usr/bin/env python3
"""Offline native-layout guards for the optional read-only CCT callback."""
import hashlib,json,re
from pathlib import Path
from check_snapshot_request_abi import ROOT,elf_loads_and_id

SPECS={
 'source_helper':{'path':'src/nezha28-native/odm/lib64/libmetadataHelper.so','sha256':'06c396295d4e9f9e0078b4304f6a4f9c5ccd6979ee362f7b26ce4ac4139bbcc5','buildId':'f104c12664f3260b6238fe1901654a59','sites':{
  0x277dc:'3f2303d5ff4301d1fd7b02a9f65703a9',
  0x27828:'e1030091e5430091e2031faa63348052e4031f2a8b790094',
  0x27aa0:'e80b40f9a80100b4080140b9e0031f2a680200b9e9ffff17',
  0x3b86c:'e1030091e5430091e2031faaa31a8052e4031f2ae6031faa79290094',
  0x3bac8:'e80b40f9000140fd010940bd080d40b9800200fd810a00bd880e00b9'}},
 'target_helper':{'path':'evidence/leica-moment-nezha28/phone-integration/target-libmetadataHelper.so','sha256':'58256cd7aa8a76eb0ee0879664fbb433a9259b89b0d499d61888fb84ed7e319a','buildId':'c6042e6a2377a6aad2a4bcaa7b8e13ac','sites':{
  0x39be0:'82feffb042cc3791e1030091e4430091e3031f2ae5031faa70260094',
  0x39e3c:'e80b40f9000140fd010940bd080d40b9800200fd810a00bd880e00b9'}},
 'target_metadata':{'path':'evidence/leica-moment-nezha28/phone-integration/target-libcom.xiaomi.metadatautils.so','sha256':'423f0e64f6ce0043c372d2dc37aa0df8ea680480913f2d155df2d7a29babad25','buildId':'3c38d5e1c4299ddc32bd8cd950c967ff','sites':{
  0xdf30:'3f2303d5ff0301d1fd7b01a9f51300f9',
  0xdf74:'00e4006fc8008052600200ad680a00b9',
  0xdef8:'7f7e00a9081540f9750200b9096140390a1140f9080140f9690a00b96a2201a9'}}}

def main():
    for spec in SPECS.values():
        data=(ROOT/spec['path']).read_bytes();assert hashlib.sha256(data).hexdigest()==spec['sha256']
        loads,bid=elf_loads_and_id(data);assert bid==spec['buildId']
        for va,expected in spec['sites'].items():
            off=next(off+va-base for off,base,size in loads if base<=va<base+size)
            assert data[off:off+len(expected)//2].hex()==expected,hex(va)
    assert SPECS['source_helper']['sites'][0x3bac8]==SPECS['target_helper']['sites'][0x39e3c]
    script=(Path(__file__).parent/'observe_m9_cct_contract_trial.js').read_text()
    assert not re.search(r'Interceptor\.|NativeCallback|writePointer|writeU32|writeByteArray|Memory\.write',script)
    assert "['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']" in script
    assert 'context.callerOffset!==0x9810' in script and 'cctContractCounts.calls>=2' in script
    assert "['oldAWB','com.qti.stats.internal.perFrame.frameControl.AWBFrameControl']" in script
    assert "['oldAWBCCT','org.quic.camera2.statsconfigs.AWBFrameControlCCT']" in script
    result={'passed':True,'offlineOnly':True,'androidNativeExecuted':False,'newHooks':False,'metadataWritten':False,
            'specs':SPECS,'guardedSites':sum(len(s['sites']) for s in SPECS.values()),'sourceAndTargetQcomFirst16CopyIdentical':True,
            'MiMetadataEntryLayout':{'bytes':32,'tag':0,'type':8,'count':16,'data':24},
            'sourceGetRealCCT':{'index':419,'output':'first u32, no scaling'},'sourceOldAWB':{'index':213,'first16':'three float32 words + raw uint32 at0xc'},
            'callbackSha256':hashlib.sha256(script.encode()).hexdigest(),'unitsProvenByStaticCode':False,'realRequestValuesRequired':True}
    out=ROOT/'evidence/leica-moment-nezha28/phone-integration/m9-cct-contract-static-check.json';out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'passed':True,'guardedSites':result['guardedSites'],'callbackSha256':result['callbackSha256'],'output':str(out)}))
if __name__=='__main__':main()
