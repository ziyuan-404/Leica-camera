#!/usr/bin/env python3
"""Append the existing read-only GPU observer, without its per-frame Process hook."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'evidence/leica-moment-nezha28/resume-20261008'
base = (OUT / 'snapshot-combined-v89.js').read_text()
assert hashlib.sha256(base.encode()).hexdigest() == 'a983fbda806dd6189c386d87f52a09f0f25c7cd6bc00697ae299ab4701e9547a'
original = (HERE / 'observe_preview_gpu_contract_trial.js').read_text()
observer = original
private = '/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/'
paths = {
    '/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so': private + 'com.xiaomi.plugin.mileicafilter.so',
    '/odm/lib64/libMiPhotoFilter.so': private + 'libMiPhotoFilter.so',
}
for old, new in paths.items():
    assert observer.count(old) == 1
    observer = observer.replace(old, new)
spec = json.loads(re.search(r'const previewGpuSpec = (\{.*?\n\});', observer, re.S)[1])
process = next(e for e in spec['entries'] if e['kind'] == 'process')
line = next(l for l in observer.splitlines() if '"kind":"process","va"' in l)
assert observer.count(line) == 1
observer = observer.replace(',\n' + line, '')
derived = json.loads(re.search(r'const previewGpuSpec = (\{.*?\n\});', observer, re.S)[1])
assert derived['entries'] == [e for e in spec['entries'] if e != process]
# The only differences are namespace paths and removing Process from the hook list.
inverse = observer.replace('\n  ],', ',\n' + line + '\n  ],', 1)
for old, new in paths.items():
    inverse = inverse.replace(new, old)
assert inverse == original
assert all(x not in observer for x in ['new NativeFunction', 'NativeCallback', 'Interceptor.replace', '.writePointer(', '.writeByteArray('])
wrapper = '\nrpc.exports={load(){const values=trialLoads.map(load=>load());'
assert base.count(wrapper) == 1
addition = '\n(()=>{\n' + observer + '\ntrialStops.push(["preview-config-v90",rpc.exports.stop]);\n})();\n'
bundle = base.replace(wrapper, addition + wrapper)
assert bundle.replace(addition, '', 1) == base
for name, code in [('observe-preview-config-v90.js', observer), ('snapshot-combined-v90.js', bundle)]:
    path = OUT / name
    path.write_text(code)
    subprocess.run(['node', '--check', str(path)], check=True)
row = dict(sha256=hashlib.sha256(bundle.encode()).hexdigest(), originalComponentsUnchanged=20,
           readOnlyObserver=True, hookedEntries=[e['kind'] for e in derived['entries']],
           perFrameProcessHook=False, algorithmOrParameterChanged=False, phoneVerified=False)
(OUT / 'snapshot-combined-v90.json').write_text(json.dumps(row, indent=2) + '\n')
print(json.dumps(row))
