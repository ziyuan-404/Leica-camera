#!/usr/bin/env python3
"""Allow private source plugins to open the target's original offcam interface."""
from pathlib import Path
import hashlib
import json
import subprocess

OUT = Path(__file__).resolve().parents[2] / 'evidence/leica-moment-nezha28/resume-20261008'
source = (OUT / 'snapshot-combined-v86.js').read_text()
assert hashlib.sha256(source.encode()).hexdigest() == 'd8321ef59a4f00b5b35bd5d878e2424e986691b8b758469b6bd70b62e17d3587'
old = "'libfastmessage.so','libmicamera_hal_core.so','libc++.so'"
new = "'libfastmessage.so','libmicamera_hal_core.so','libmicamera_adapter.so','libc++.so'"
assert source.count(old) == 1
code = source.replace(old, new)
assert code.replace(new, old) == source
target = OUT / 'snapshot-combined-v88.js'
target.write_text(code)
subprocess.run(['node', '--check', str(target)], check=True)
row = dict(output=str(target), sha256=hashlib.sha256(code.encode()).hexdigest(),
           sharedTargetInterface='libmicamera_adapter.so', otherCodeUnchanged=True,
           ordinaryGlobalLibrariesUnchanged=True, requiresExplicitLoad=True, phoneVerified=False)
(OUT / 'snapshot-combined-v88.json').write_text(json.dumps(row, indent=2) + '\n')
print(json.dumps(row))
