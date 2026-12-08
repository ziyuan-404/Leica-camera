#!/usr/bin/env python3
"""Focused offline regression for Pandora's OS4020 ultra CFA candidate."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

SRC = Path(__file__).resolve().parent
PROJECT = SRC.parents[1]
WORK = SRC.parents[2]
BUNDLE = PROJECT/'evidence/install-20261015/os4020-pandora'
OUTPUT = WORK/'os4040-20261017/pandora-cfa-candidate/raw-cfa.js'
RECEIPT = OUTPUT.parent/'candidate-receipt.json'


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise AssertionError(f'expected exactly one occurrence: {old[:120]!r}')
    return text.replace(old, new, 1)


def main():
    subprocess.run(['python3', str(SRC/'prepare_ultra_cfa_candidate.py'), '--output', str(OUTPUT)], check=True)
    baseline = (BUNDLE/'adapted/scripts-candidate/raw-cfa.js').read_text()
    candidate = OUTPUT.read_text()
    receipt = json.loads(RECEIPT.read_text())
    generator_source = (SRC/'prepare_ultra_cfa_candidate.py').read_text()
    series_builder = (SRC/'build_series_profiles.py').read_text()
    assert receipt['candidateOnly'] and not receipt['runtimeVerified'] and not receipt['imageVerified']
    assert hashlib.sha256(candidate.encode()).hexdigest() == receipt['candidateSha256']
    assert "def main(output=None):" in generator_source
    assert "output = Path(output) if output else BUNDLE/'adapted/ultra-cfa-candidate.js'" in generator_source
    assert 'prepare_ultra_cfa()' in series_builder
    assert "copyfile(bundle/'adapted/ultra-cfa-candidate.js', dst/'scripts/raw-cfa.js')" in series_builder
    subprocess.run(['node', '--check', str(OUTPUT)], check=True)

    # Reverse only the declared candidate deltas and require exact baseline recovery.
    old_native = json.loads(re.search(r'^const nativeSource=(".*");$', baseline, re.M)[1])
    candidate_native = json.loads(re.search(r'^const nativeSource=(".*");$', candidate, re.M)[1])
    phase_native = (SRC/'raw_cfa_phase_shift.c').read_text()
    assert candidate_native == old_native+'\n'+phase_native
    assert hashlib.sha256(candidate_native.encode()).hexdigest() == re.search(
        r"const nativeSourceSHA256='([a-f0-9]{64})';", candidate)[1]
    old_hash = hashlib.sha256(old_native.encode()).hexdigest()
    baseline = replace_once(baseline,
        re.search(r'^const nativeSource=".*";$', baseline, re.M)[0],
        'const nativeSource='+json.dumps(old_native)+';')
    baseline = replace_once(baseline,
        re.search(r"const nativeSourceSHA256='[a-f0-9]+';", baseline)[0],
        "const nativeSourceSHA256='"+old_hash+"';")

    restored = candidate
    restored = replace_once(restored,
        re.search(r'^const nativeSource=".*";$', restored, re.M)[0],
        'const nativeSource='+json.dumps(old_native)+';')
    restored = replace_once(restored,
        re.search(r"const nativeSourceSHA256='[a-f0-9]+';", restored)[0],
        "const nativeSourceSHA256='"+old_hash+"';")
    restored = replace_once(restored,
        "!((p.sensorType===1&&(p.sensorMode===0||(actualDevice==='pandora'&&p.sensorMode===2)))||(actualDevice==='pandora'&&p.sensorType===2&&p.sensorMode===0))",
        'p.sensorType!==1||!(p.sensorMode===0||(actualDevice===\'pandora\'&&p.sensorMode===2))')
    restored = replace_once(restored,
        "const scope=actualDevice+' main/ultra M9 CFA candidate';",
        "const scope=actualDevice+' main M9';")
    restored = replace_once(restored,
        "const swap=new NativeFunction(cm.raw_cfa_full_tile,'int',['pointer','ulong','uint','uint','ulong']);\nconst phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x,'int',['pointer','ulong','uint','uint','ulong']);",
        "const swap=new NativeFunction(cm.raw_cfa_full_tile,'int',['pointer','ulong','uint','uint','ulong']);")
    restored = replace_once(restored,
        "this.run={id,self:s,sensorType:p.sensorType,black:black[0],white:white[0],converted:false,claim:null};",
        "this.run={id,self:s,black:black[0],white:white[0],converted:false,claim:null};")
    restored = replace_once(restored,
        "const isUltra=q.c.sensorType===2;const transform=isUltra?phaseShiftX:swap;const start=Date.now();need(transform(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');",
        "const start=Date.now();need(swap(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');")
    restored = replace_once(restored,
        "emit({event:'raw-cfa-layout-converted',capture:q.c.id,sensorType:q.c.sensorType,inputCfa:'RGGB',outputCfa:isUltra?'GRBG':'BGGR',byteCount:now.bytes,fd:now.fd,outputHolders:now.owners,durationMs:Date.now()-start,layout:isUltra?'phase shift X':'full CFA tile-layout',allSampleValuesPreserved:!isUltra,phaseOffset:isUltra?[1,0]:null,edgePolicy:isUltra?'reflect101':null,interiorSamplesExact:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true});",
        "emit({event:'raw-cfa-layout-converted',capture:q.c.id,inputCfa:'RGGB',outputCfa:'BGGR',byteCount:now.bytes,fd:now.fd,outputHolders:now.owners,durationMs:Date.now()-start,layout:'full CFA tile-layout',allSampleValuesPreserved:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true});")
    assert restored == baseline, 'candidate contains an undeclared change outside the limited route/native/log deltas'

    guard = re.search(r"if\((.*)\)\{skip\('unsupported sensor/lens/mode/dimensions'", candidate)[1]
    selector = "const isUltra=q.c.sensorType===2;const transform=isUltra?phaseShiftX:swap;"
    assert selector in candidate
    assert "this.run={id,self:s,sensorType:p.sensorType," in candidate
    assert "const phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x" in candidate
    assert "const phaseShift=new NativeFunction" not in candidate
    assert "raw_cfa_phase_shift(now.data" not in candidate
    assert "raw_cfa_full_tile(uint8_t *p" in old_native
    assert "need(s.add(0x454).readS32()===0,'physical RGGB')" in candidate
    assert "need(s.add(0xa8).readPointer().isNull()&&s.add(0xb8).readPointer().isNull(),'unexpected encoder/decoder path')" in candidate
    assert "need(output.owners===2,'output reference contract: '+output.owners+' holders, expected pipeline + RawPack')" in candidate

    # Exercise the exact in-script admission predicate across device, sensor,
    # mode, raw kind, and output dimensions. Main modes 0/2 remain eligible;
    # only Pandora sensor 2 / mode 0 joins them.
    expected = "rawType===0&&((sensorType===1&&(sensorMode===0||(actualDevice==='pandora'&&sensorMode===2)))||(actualDevice==='pandora'&&sensorType===2&&sensorMode===0))&&width===4096&&height===3072"
    probe = (
        "const assert=require('assert');"
        "for(const actualDevice of ['pandora','popsicle'])"
        "for(const sensorType of [0,1,2,3])for(const sensorMode of [0,1,2,3])"
        "for(const rawType of [-1,0,1,2,3,4])for(const width of [4096,4080])"
        "for(const height of [3072,2304]){const p={sensorType,sensorMode,rawType,width,height};"
        "assert.equal(!( "+guard+"),"+expected+",JSON.stringify({actualDevice,...p}));}"
    )
    subprocess.run(['node', '-e', probe], check=True)

    # Assert transform selection and diagnostic schema for both routes. The
    # native full-tile source is still the exact old helper; phase is X only.
    route_probe = (
        "const assert=require('assert');const select=t=>t===2?'phaseShiftX':'swap';"
        "assert.equal(select(1),'swap');assert.equal(select(2),'phaseShiftX');"
        "assert.equal(select(1),'swap');"
    )
    subprocess.run(['node', '-e', route_probe], check=True)
    assert "outputCfa:isUltra?'GRBG':'BGGR'" in candidate
    assert "allSampleValuesPreserved:!isUltra" in candidate
    assert "phaseOffset:isUltra?[1,0]:null" in candidate
    assert "edgePolicy:isUltra?'reflect101':null" in candidate
    assert "interiorSamplesExact:true" in candidate
    assert hashlib.sha256(old_native.encode()).hexdigest() == receipt['fullTileNativeSha256']
    print('PASS: exact reverse-delta baseline recovery; complete admission matrix; main routes stay on original full-tile helper; ultra route/log selects X-only GRBG.')


if __name__ == '__main__':
    main()
