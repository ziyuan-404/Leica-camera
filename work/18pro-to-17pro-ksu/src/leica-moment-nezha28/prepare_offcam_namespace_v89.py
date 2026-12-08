#!/usr/bin/env python3
"""Share the exact basename used by the source HWPostProcIntf constructor."""
from pathlib import Path
import hashlib
import json
import subprocess

OUT = Path(__file__).resolve().parents[2] / 'evidence/leica-moment-nezha28/resume-20261008'
source = (OUT / 'snapshot-combined-v88.js').read_text()
assert hashlib.sha256(source.encode()).hexdigest() == '8841e9b8b1107c06932a51e90cd024bdd96016e95b0decd8fdef70cfaa3e362d'
old = "'libmicamera_adapter.so','libc++.so'"
new = "'libmicamera_adapter.so','libcom.xiaomi.offcamadapter.so','libc++.so'"
assert source.count(old) == 1
code = source.replace(old, new)
assert code.replace(new, old) == source
target = OUT / 'snapshot-combined-v89.js'
target.write_text(code)
subprocess.run(['node', '--check', str(target)], check=True)
row = dict(output=str(target), sha256=hashlib.sha256(code.encode()).hexdigest(),
           sharedTargetInterface='libcom.xiaomi.offcamadapter.so',
           sourceConstructor=hex(0x2a828), sourceDlopen=hex(0x2a84c), sourcePath=hex(0x12657),
           otherCodeUnchanged=True, ordinaryGlobalLibrariesUnchanged=True, phoneVerified=False)
(OUT / 'snapshot-combined-v89.json').write_text(json.dumps(row, indent=2) + '\n')
print(json.dumps(row))
