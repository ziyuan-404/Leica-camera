#!/usr/bin/env python3
"""Generate an offline pandora OS4020 ultra CFA candidate; never deploy."""
import hashlib
import json
import re
import subprocess
import argparse
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parents[1]
WORK = SRC.parents[2]
BUNDLE = ROOT/'evidence/install-20261015/os4020-pandora'
HORIZONTAL = r'''
int raw_cfa_horizontal(uint8_t *data, size_t size, unsigned width, unsigned height, size_t stride) {
    if (!data || !width || !height || width > 16384 || height > 16384 || width % 4) return 0;
    size_t packed = (size_t)(width / 4) * 5;
    if (stride < packed || stride > size || height > size / stride) return 0;
    for (unsigned row = 0; row < height; row++) {
        uint8_t *pixels = data + (size_t)row * stride;
        for (size_t group = 0; group < packed; group += 5) {
            uint8_t first = pixels[group], third = pixels[group+2], low = pixels[group+4];
            pixels[group] = pixels[group+1]; pixels[group+1] = first;
            pixels[group+2] = pixels[group+3]; pixels[group+3] = third;
            pixels[group+4] = (uint8_t)(((low & 0x33) << 2) | ((low & 0xcc) >> 2));
        }
    }
    return 1;
}
'''


def main(output=None):
    def config(path):
        text = path.read_text()
        return json.loads(re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*',
                                 lambda match: '' if match[0].startswith('//') else match[0], text))

    official = config(ROOT/'src/nezha28-native/odm/etc/camera/xiaomi/aispsensormodesettings.json')
    target = config(BUNDLE/'odm/etc/camera/xiaomi/aispsensormodesettings.json')
    for document, expected in [(official, 1), (target, 0)]:
        assert next(row for row in document['CameraIdList']['CameraId'] if row['PhysicalId'] == 3)['BayerPattern'] == expected
    script = (BUNDLE/'adapted/scripts-candidate/raw-cfa.js').read_text()
    assert "pandora:'aa 86 98 cd 76 1b 97 ac 35 b1 ce d5 32 a9 a9 53'" in script
    native = json.loads(re.search(r'^const nativeSource=(".*");$', script, re.M)[1])
    assert native == (SRC/'raw_cfa_layout.c').read_text()
    phase_native = (SRC/'raw_cfa_phase_shift.c').read_text()
    native += '\n' + phase_native
    script = re.sub(r'^const nativeSource=".*";$', lambda match: 'const nativeSource='+json.dumps(native)+';', script, flags=re.M)
    script = re.sub(r"const nativeSourceSHA256='[a-f0-9]+';", "const nativeSourceSHA256='"+hashlib.sha256(native.encode()).hexdigest()+"';", script)
    old = 'p.sensorType!==1||!(p.sensorMode===0||(actualDevice===\'pandora\'&&p.sensorMode===2))'
    assert script.count(old) == 1
    script = script.replace(old, "!((p.sensorType===1&&(p.sensorMode===0||(actualDevice==='pandora'&&p.sensorMode===2)))||(actualDevice==='pandora'&&p.sensorType===2&&p.sensorMode===0))")
    scope_old = "const scope=actualDevice+' main M9';"
    assert script.count(scope_old) == 1
    script = script.replace(scope_old, "const scope=actualDevice+' main/ultra M9 CFA candidate';")
    swap_old = "const swap=new NativeFunction(cm.raw_cfa_full_tile,'int',['pointer','ulong','uint','uint','ulong']);"
    assert script.count(swap_old) == 1
    script = script.replace(swap_old, swap_old+"\nconst phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x,'int',['pointer','ulong','uint','uint','ulong']);")
    guard = re.search(r"if\((.*)\)\{skip\('unsupported sensor/lens/mode/dimensions'", script)[1]
    expected = "rawType===0&&((sensorType===1&&(sensorMode===0||(actualDevice==='pandora'&&sensorMode===2)))||(actualDevice==='pandora'&&sensorType===2&&sensorMode===0))"
    probe = "const assert=require('assert');for(const actualDevice of ['pandora','popsicle'])for(const sensorType of [0,1,2,3])for(const sensorMode of [0,1,2,3])for(const rawType of [-1,0,1,2,3,4])for(const width of [4096,4080])for(const height of [3072,2304]){const p={sensorType,sensorMode,rawType,width,height};assert.equal(!( "+guard+"),"+expected+"&&width===4096&&height===3072,JSON.stringify({actualDevice,...p}));}"
    subprocess.run(['node', '-e', probe], check=True)
    dispatch_old = "const start=Date.now();need(swap(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');"
    assert script.count(dispatch_old) == 1
    script = script.replace(dispatch_old, "const isUltra=q.c.sensorType===2;const transform=isUltra?phaseShiftX:swap;const start=Date.now();need(transform(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');")
    run_old = "this.run={id,self:s,black:black[0],white:white[0],converted:false,claim:null};"
    assert script.count(run_old) == 1
    script = script.replace(run_old, "this.run={id,self:s,sensorType:p.sensorType,black:black[0],white:white[0],converted:false,claim:null};")
    event_old = "emit({event:'raw-cfa-layout-converted',capture:q.c.id,inputCfa:'RGGB',outputCfa:'BGGR',byteCount:now.bytes,fd:now.fd,outputHolders:now.owners,durationMs:Date.now()-start,layout:'full CFA tile-layout',allSampleValuesPreserved:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true});"
    assert script.count(event_old) == 1
    event_new = "emit({event:'raw-cfa-layout-converted',capture:q.c.id,sensorType:q.c.sensorType,inputCfa:'RGGB',outputCfa:isUltra?'GRBG':'BGGR',byteCount:now.bytes,fd:now.fd,outputHolders:now.owners,durationMs:Date.now()-start,layout:isUltra?'phase shift X':'full CFA tile-layout',allSampleValuesPreserved:!isUltra,phaseOffset:isUltra?[1,0]:null,edgePolicy:isUltra?'reflect101':null,interiorSamplesExact:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true});"
    script = script.replace(event_old, event_new)
    assert "const transform=isUltra?phaseShiftX:swap" in script
    assert "outputCfa:isUltra?'GRBG':'BGGR'" in script
    assert "phaseOffset:isUltra?[1,0]:null,edgePolicy:isUltra?'reflect101':null" in script
    assert "const phaseShift=new NativeFunction" not in script
    assert "raw_cfa_phase_shift(now.data" not in script
    assert "need(swap(now.data" not in script
    assert "need(s.add(0x454).readS32()===0,'physical RGGB')" in script
    # Main mode0/mode2 still use the original byte-identical full-tile helper.
    assert native.startswith((SRC/'raw_cfa_layout.c').read_text()+'\n')
    assert "const transform=isUltra?phaseShiftX:swap" in script
    assert "need(s.add(0x454).readS32()===0,'physical RGGB')" in script
    output = Path(output) if output else BUNDLE/'adapted/ultra-cfa-candidate.js'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(script)
    subprocess.run(['node','--check',str(output)],check=True)
    receipt = {
        'device': 'pandora', 'osProfile': 'pandora-os4020',
        'candidateOnly': True, 'runtimeVerified': False, 'imageVerified': False,
        'inputScriptSha256': hashlib.sha256((BUNDLE/'adapted/scripts-candidate/raw-cfa.js').read_bytes()).hexdigest(),
        'fullTileNativeSha256': hashlib.sha256((SRC/'raw_cfa_layout.c').read_bytes()).hexdigest(),
        'phaseShiftNativeSha256': hashlib.sha256(phase_native.encode()).hexdigest(),
        'candidateSha256': hashlib.sha256(script.encode()).hexdigest(),
        'admission': 'main sensor1 mode0 and Pandora mode2 retain full RGGB->BGGR; Pandora ultra sensor2 mode0 raw0 4096x3072 uses source(x+1,y) phase shift X with reflect101',
        'mainBehavior': 'raw_cfa_full_tile helper and dispatch preserved byte-for-byte',
        'ultraOutputCfa': 'GRBG', 'phaseOffset': [1, 0], 'edgePolicy': 'reflect101',
        'scope': 'No overlays, frozen files, phone, or cloud actions; candidate only.'
    }
    (output.parent/'candidate-receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print('PASS: exhaustive route/shape matrix and JS syntax; main mode0/2 retain full-tile BGGR, Pandora ultra mode0 uses X-only phase to GRBG. Offline candidate only:', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, help='write the offline candidate to this path')
    main(parser.parse_args().output)
