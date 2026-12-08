#!/usr/bin/env python3
"""Replace only v85's hot color callbacks; retain source managers and routing rules."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'evidence/leica-moment-nezha28/resume-20261008'
source = (OUT / 'snapshot-combined-v85.js').read_text()
manifest = json.loads((OUT / 'snapshot-combined-v85.json').read_text())
assert hashlib.sha256(source.encode()).hexdigest() == manifest['sha256']
header, *blocks = source.split('\n(()=>{\n')
assert len(blocks) == 20
index = next(i for i, b in enumerate(blocks) if 'trialStops.push(["legend_color_tuning_lens_contract_v77_trial.js"' in b)
block = blocks[index]
start = block.index('const hook=Interceptor.attach(address,{')
end = block.index('\ntrialStops.push(', start)
c_code = (HERE / 'color_query_hotpath_v86.c').read_text()
replacement = (HERE / 'color_query_hotpath_v86.js').read_text().replace('NATIVE_COLOR_CODE', json.dumps(c_code))
blocks[index] = block[:start] + replacement + block[end:]
result = header + ''.join('\n(()=>{\n' + b for b in blocks)
assert all(a == b for i, (a, b) in enumerate(zip(source.split('\n(()=>{\n')[1:], blocks)) if i != index)
target = OUT / 'snapshot-combined-v86.js'
target.write_text(result)
subprocess.run(['node', '--check', str(target)], check=True)
row = dict(output=str(target), sha256=hashlib.sha256(result.encode()).hexdigest(), sourceSha256=manifest['sha256'], unchangedComponents=19, modified='color query callbacks only', originalSourceTuningUnchanged=True, runtimeEquivalenceRequired=True, fpsVerified=False)
(OUT / 'snapshot-combined-v86.json').write_text(json.dumps(row, indent=2) + '\n')
print(json.dumps(row))
