#!/usr/bin/env python3
"""Exercise actual export filters, including Java/native mixed crash buffers."""
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

TASK = Path(__file__).resolve().parent
SOURCE = TASK / 'diagnostics303.sh'
text = SOURCE.read_text()
crash = re.search(r"logcat -b crash[^\n]+\| awk '(.*?)' \| tail", text, re.S).group(1)
tomb = re.search(r"component=\$\(head[^\n]+\| awk '(.*?)'\)", text, re.S).group(1)
def run(program, raw):
    return subprocess.run(['awk', program], input=raw, text=True, capture_output=True, check=True).stdout

def native(name):
    return 'DEBUG: *** *** *** ***\nBuild fingerprint: test\nCmdline: ' + name + '\nsignal 11\nbacktrace:\n' + '#00 frame\n' * 400
def java(name):
    return 'E AndroidRuntime: FATAL EXCEPTION: main\nE AndroidRuntime: Process: ' + name + ', PID: 123\nE AndroidRuntime: java.lang.RuntimeException\nE AndroidRuntime: at capture.save\n'

allowed = {'vendor.qti.camera.provider-service_64': 'provider',
           '/odm/bin/hw/vendor.qti.camera.provider-service_64': 'provider',
           '/vendor/bin/hw/vendor.qti.camera.provider-service_64': 'provider',
           'com.android.camera': 'app', 'cameraserver': 'server', '/system/bin/cameraserver': 'server'}
for name, component in allowed.items():
    assert run(crash, native(name)) == native(name)
    assert run(tomb, native(name)).strip() == component
    assert run(tomb, 'pid: 123, tid: 123, name: test >>> ' + name + ' <<<\n').strip() == component
    for bad in (name + '.extra', name + '_extra', 'prefix' + name):
        assert run(crash, native(bad)) == ''
        assert run(tomb, native(bad)) == ''
assert run(crash, java('com.android.camera')) == java('com.android.camera')
for name in ('com.example.private', 'com.android.camera.extra', 'comXandroidYcamera'):
    assert run(crash, java(name)) == ''
private = java('com.example.private') + native('com.example.private')
camera = java('com.android.camera') + native('/system/bin/cameraserver')
assert run(crash, private + camera + private) == camera
assert run(crash, native('com.android.camera') + private + java('com.android.camera')) == native('com.android.camera') + java('com.android.camera')
assert run(crash, '') == ''
counts = dict(provider=0, app=0, server=0, excluded=0)
with zipfile.ZipFile('/Users/kobbin/Downloads/tombstones.zip') as archive:
    for name in archive.namelist():
        if not re.fullmatch(r'tombstones/tombstone_\d+', name):
            continue
        raw = archive.read(name).decode('utf-8', 'replace')
        component = run(tomb, raw[:16384]).strip()
        counts[component or 'excluded'] += 1
        assert bool(run(crash, raw.split('memory near', 1)[0])) == bool(component)
assert counts == dict(provider=27, app=0, server=0, excluded=5), counts
# Execute the production selection loop with mocked file reads; unrelated files
# and protobuf never enter the report, and each category keeps its newest two.
loop = text[text.index(' count=0; provider_count=0;'):text.index(' # logcat -f can retain')]
import os
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'camera-tombstones').mkdir()
    inputs = []
    for index, proc in enumerate(['com.android.camera'] * 3 + ['cameraserver'] * 3 + ['vendor.qti.camera.provider-service_64'] * 3 + ['com.example.private']):
        path = root / f'tombstone_{index}'
        path.write_text(native(proc))
        inputs.append(str(path))
    mock = 'ls() { printf "%s\n" "$INPUTS"; }\n'
    subprocess.run(['/bin/sh', '-eu', '-c', mock + loop], env=dict(os.environ, folder=str(root), INPUTS='\n'.join(inputs)), check=True)
    kept = {p.name for p in (root / 'camera-tombstones').glob('tombstone_*')}
    assert kept == {'tombstone_0', 'tombstone_1', 'tombstone_3', 'tombstone_4', 'tombstone_6', 'tombstone_7'}, kept
subprocess.run(['/bin/sh', '-n', SOURCE], check=True)
result = dict(status='PASS_HOST_ONLY', candidateSHA256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              realTombstones=counts, javaNativeMix=True, exactProcessNames=True,
              componentRetentionCaps=True, phoneAccessed=False)
(TASK / 'diagnostics-test303.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
