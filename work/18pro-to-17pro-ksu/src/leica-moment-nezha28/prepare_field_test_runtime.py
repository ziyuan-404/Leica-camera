#!/usr/bin/env python3
"""Prepare the tested pipeline for field photography, without debug frame quotas.

Resident provider session only; this does not implement boot restoration or ZIP.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

home=Path(__file__).resolve().parent
out=home.parents[1]/'evidence/leica-moment-nezha28/resume-20261009/gamma-raw-fix'
aec=(out/'aec-style-direct-trial.js').read_text()
tested=json.loads((out/'aec-style-direct-trial/session.json').read_text())
assert hashlib.sha256(aec.encode()).hexdigest()==tested['script_sha256']
prefix='const aecShadowCode='
start=aec.index(prefix)+len(prefix)
code,size=json.JSONDecoder().raw_decode(aec[start:])
for quota in ('||c->sets>=10000','||c->frames>=6000'):
    assert code.count(quota)==1
    code=code.replace(quota,'')
# Each running source AEC must drive its sensor: shadow-only companion histories
# diverge from real stats and feed an overexposed first frame back into the main.
old='AEC_PREVIEW_ROUTE&&camera==0&&c->mode_ready'
assert code.count(old)==1
code=code.replace(old,'AEC_PREVIEW_ROUTE&&(camera==0||camera==2||camera==3)&&c->mode_ready')
check=Path('/private/tmp/leica-field-aec-check.c');check.write_text(code)
subprocess.run(['clang','-DCHECK','-Wall','-Wextra','-Werror',str(check),'-o','/private/tmp/leica-field-aec-check'],check=True)
subprocess.run(['/private/tmp/leica-field-aec-check'],check=True)
aec=aec[:start]+json.dumps(code)+aec[start+size:]
aec,n=re.subn(r'timer=setInterval\(\(\)=>send\(\{event:\x27aec-shadow-stats\x27.*?\}\),5000\);','timer=null;',aec)
assert n==1
aec=aec.replace('maximumFramesPerCamera:6000','debugFrameQuota:false')
assert aec.count('sgTimer=setInterval(()=>send(sgStats()),5000);')==1
aec=aec.replace('sgTimer=setInterval(()=>send(sgStats()),5000);','sgTimer=null;')
tone=(out/'same-frame-tone-trial.js').read_text()
assert tone.count('if(++attempts>32)return;')==1
tone=tone.replace('if(++attempts>32)return;','++attempts;')
tone=tone.replace('maxHelperCalls:32','debugHelperQuota:false')
# MiMetadata normally copies update input. Retain an input only if the actual
# returned metadata aliases it; avoid accumulating copies for every photograph.
assert tone.count('toneBuffers.push(buffer);')==1
tone=tone.replace('toneBuffers.push(buffer);','')
needle='const verified=find(metadata,tag);'
assert tone.count(needle)==1
tone=tone.replace(needle,needle+'this.report.inputAliased=verified[5].equals(buffer);if(this.report.inputAliased)toneBuffers.push(buffer);')
script=aec+'\nconst fieldAec=rpc.exports;\n'+tone+'''
const fieldTone=rpc.exports;
rpc.exports={load(){return fieldAec.load();},async stop(){const aec=await fieldAec.stop();return {aec,tone:fieldTone.stop()};}};
'''
path=out/'field-test-runtime.js';path.write_text(script)
subprocess.run(['node','--check',str(path)],check=True)
(out/'field-test-runtime-manifest.json').write_text(json.dumps({
    'sha256':hashlib.sha256(script.encode()).hexdigest(),
    'basis':tested['script_sha256'],'residentSessionOnly':True,'bootPersistent':False,
    'algorithmOrTuningNumbersChanged':False,'closedLoopCameraIds':[0,2,3],'debugQuotasRemoved':True,
    'periodicDebugReportsRemoved':True,'sourceCCRestored':True,
},indent=2))
print(path)
