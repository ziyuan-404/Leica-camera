#!/usr/bin/env python3
"""Verify the exact embedded C, frozen SDK guards, and native full-CFA samples."""
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent.parent
C = SRC / 'raw_cfa_layout.c'
JS = SRC / 'raw_cfa_layout.js'
SDK = ROOT / 'src/nezha28-native/odm/lib64/libmialgo_rawembedder.so'

def main():
    c = C.read_bytes()
    js = JS.read_text()
    embedded = json.loads(re.search(r'^const nativeSource=(".*");$', js, re.M)[1]).encode()
    declared = re.search(r"const nativeSourceSHA256='([a-f0-9]{64})';", js)[1]
    assert embedded == c and hashlib.sha256(c).hexdigest() == declared, 'Embedded native code drift'
    assert hashlib.sha256(SDK.read_bytes()).hexdigest() == '4d0f38a8cd741be547c706efb1d6f6971e6da9c27fffad2c5ad9571268725f36', 'Official SDK drift'
    from prepare_isolated_v84 import identity
    _, row, _, _, read = identity(SDK)
    assert row['buildId'] == '4f4ff6a1e55fa6c8ab7daa69472929b98d0dfe6f'
    ids = re.search(r'const coreIds=(\{.*\});', js)[1]
    assert "pandora:'e5 af 55 6a 7b fd 9e 1a de a2 1e fe f7 ac 64 df'" in ids
    target = ROOT/'evidence/install-20261011/device-bundles/popsicle/odm/lib64/hw/camera.qcom.core.so'
    _, target_row, _, _, _ = identity(target)
    assert "popsicle:'"+' '.join(re.findall('..', target_row['buildId']))+"'" in ids
    assert 'pudding:' not in ids
    heads = re.findall(r"\[0x([a-f0-9]+),'([a-f0-9]{32})'\]", js)
    assert len(heads) == 5
    for addr, head in heads:
        assert read(int(addr, 16), 16).hex() == head, 'SDK entry head drift'
    mode_guard = re.search(r"if\((p.sensorType!==1\|\|.*p.height!==3072)\)\{skip\('unsupported sensor/lens/mode/dimensions'", js)[1]
    subprocess.run(['node','-e',"const assert=require('assert');for(const actualDevice of ['pandora','popsicle'])for(const sensorMode of [0,1,2,3])for(const sensorType of [1,2,3])for(const rawType of [0,1,2]){const p={sensorMode,sensorType,rawType,width:4096,height:3072};assert.equal(!("+mode_guard+"),sensorType===1&&rawType===0&&(sensorMode===0||(actualDevice==='pandora'&&sensorMode===2)));}console.log('PASS: mode2 main-only Pandora candidate; other modes/lenses/raw types refused');"],check=True)
    assert "waitingSource:!installed" in js and 'installed&&runs.size' not in js
    assert "if(inFlight)return{stopped:false,reason:'in-flight',inFlight}" in js
    assert "q.c.converted=true;stats.converted++;armed=false" not in js
    subprocess.run(['node', '--check', str(JS)], check=True)
    levels = re.search(r"need\((.*),'valid original RAW16 black/white channels'\)", js)[1]
    cases = [([1024]*4,[16383]*4,True),([0]*4,[16383]*4,True),([256]*4,[65535]*4,True),
             ([-1]*4,[16383]*4,False),([64]*4,[64]*4,False),([0]*4,[65536]*4,False),
             ([1024,1024,1023,1023],[16383]*4,True),([0,0,64,0],[16383]*4,True),
             ([0]*4,[16383,16383,16382,16383],True),([0,0,64,0],[16383,16383,63,16383],False)]
    subprocess.run(['node','-e',"const assert=require('assert');for(const [black,white,expected] of "+json.dumps(cases)+
                    "){assert.equal(("+levels+"),expected);}console.log('PASS: original per-channel day/night RAW levels accepted; invalid ranges refused');"],check=True)
    with tempfile.TemporaryDirectory(prefix='raw-cfa-check-') as out:
        exe = str(Path(out) / 'check')
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-DTEST_RAW_CFA', '-fsanitize=address,undefined', str(C), '-o', exe], check=True)
        subprocess.run([exe], check=True)
    print('PASS: embedded C SHA, exact official SDK heads, persistent/lazy/main-only guards and JS syntax')

if __name__ == '__main__':
    main()
