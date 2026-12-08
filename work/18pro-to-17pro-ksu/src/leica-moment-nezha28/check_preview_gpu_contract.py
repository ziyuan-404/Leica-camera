#!/usr/bin/env python3
"""Check original GPU ABI and bounded read-only observer; no native execution."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
from check_legend_preview_original import ROOT, elf


def main():
    source = Path(__file__).with_name('observe_preview_gpu_contract_trial.js')
    text = source.read_text()
    spec = json.loads(re.search(r'const previewGpuSpec = (\{.*?\n\});', text, re.S).group(1))
    native = ROOT/'src/nezha28-native'
    plugin = native/'odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
    algorithm = native/'odm/lib64/libMiPhotoFilter.so'
    pdata,pid,_,_,pread = elf(plugin)
    adata,aid,_,areloc,aread = elf(algorithm)
    assert hashlib.sha256(pdata).hexdigest() == spec['plugin']['sha256'] and pid == spec['plugin']['buildId']
    assert hashlib.sha256(adata).hexdigest() == spec['algorithm']['sha256'] and aid == spec['algorithm']['buildId']
    assert spec['algorithm']['vptr'] == 0x1078b8
    # Factory -> concrete constructor -> exact original vptr.
    assert aread(0xa0ae4,4).hex() == 'ae0eff97'
    assert aread(0x645d8,12).hex() == '080500f008e12291280100f9'
    for entry in spec['entries']:
        row = areloc[spec['algorithm']['vptr']+entry['slot']]
        assert row['type'] == 1027 and row['addend'] == entry['va'] and row['symbol'] == ''
        assert aread(entry['va'],16).hex() == entry['head']
        assert pread(entry['caller']-4,4).hex() == '00013fd6'  # original BLR x8
    # Process +0x28 script-configured, +0x2a bypass, +0x2c format.
    sites = {
        0x67a28:'082d40b9',0x67a2c:'080d1812',0x67a30:'08010471',
        0x67a8c:'08a14039',0x67a90:'a8000037',0x67a9c:'c8000037',
        0x67aa8:'08a94039',0x67aac:'08010036',0x67ac4:'c4000094',
        # candy reads original filter, calls slot60, then overwrites return0.
        0x109ac:'080040f9',0x109b8:'083140f9',0x109bc:'00013fd6',0x109c0:'e0031f2a',
        # LUT upload bool checked; 14739-byte buffer is 17^3 RGB bytes.
        0x10978:'22028052',0x10980:'64008052',0x10984:'05408052',0x1098c:'e0010036',
        0xcc80:'60328752',0xcc90:'605200f9',
    }
    for va,want in sites.items():
        assert (aread if va >= 0x60000 else pread)(va,4).hex() == want, hex(va)
    assert pread(0x6fb4,46) == b'CubeLutEffect;cube_strength=1.0;lut_type=1.0;\0'
    assert spec['limits']['lutBytes'] == 17**3*3 == 14739
    # Original preview initResource creates format10; Process is not a status API.
    assert pread(0xccb8,4).hex() == '40018052'
    assert aread(0x67dc4,12).hex() == 'fd7b4ba9ff030391c0035fd6'
    forbidden = ['new NativeFunction', 'NativeCallback', 'Interceptor.replace', '.writePointer(', '.writeU32(', '.writeByteArray(', 'Memory.protect', 'Memory.patchCode', 'Stalker.']
    assert not any(item in text for item in forbidden)
    assert text.count('Interceptor.attach(') == 1  # exactly the three declared entries
    assert 'this.context.x19' in text and 'e.returnsBoolean?!!(ret.toUInt32()&1):null' in text
    node = shutil.which('node')
    assert node, 'Node required for pure callback checks'
    subprocess.run([node,'--check',str(source)],check=True)
    javascript = r'''
const assert=require('assert'),m=require(process.argv[1]);
for(const configured of [false,true])for(const bypass of [false,true])for(const format of [10,0x100,0x10a]){
  const got=m.branch(configured,bypass,format);
  assert.equal(got.copyBranch,(!configured&&((format&0xf00)!==0x100))||bypass);
}
const b=new Uint8Array(14739);assert.equal(m.lut(b).equalTriplets,4913);
b[1]=1;assert.equal(m.lut(b).equalTriplets,4912);assert.equal(m.lut(b).maxChannelDelta,1);
assert.throws(()=>m.lut(new Uint8Array(3)));
const ledger={};assert(m.claim(ledger,'a','x',0));assert(!m.claim(ledger,'a','x',9999));
assert(m.claim(ledger,'a','x',10000));assert(m.claim(ledger,'a','y',10001));
assert(!m.claim(ledger,'a','z',20001,3));
for(let i=1;i<16;i++)assert(m.claim(ledger,'a'+i,'x',0));
assert(!m.claim(ledger,'overflow','x',0));
console.log(JSON.stringify({branches:12,lutChecks:4,budgetChecks:21,passed:true}));
'''
    pure = json.loads(subprocess.check_output([node,'-e',javascript,str(source)],text=True))
    result = {'passed':True,'offlineOnly':True,'nativeExecuted':False,
        'candidateSha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'pluginSha256':spec['plugin']['sha256'],'algorithmSha256':spec['algorithm']['sha256'],
        'vtableAddressPoint':hex(spec['algorithm']['vptr']),'entries':spec['entries'],
        'checkedInstructionSites':len(sites),'pureChecks':pure,
        'processReturnIsNotAStatus':True,'processBranch':'(!configured && ((format & 0xf00) != 0x100)) || bypass -> original copy',
        'liveExecuted':False,'gpuOutputProven':False,'allLensPreviewAccepted':False}
    output=ROOT/'evidence/leica-moment-nezha28/preview_gpu_contract_check.json'
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
