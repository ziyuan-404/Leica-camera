#!/usr/bin/env python3
"""Exercise process-log retention through provider restart using shell mocks."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'work/legacy301-debug-20261024/diagnostics301-candidate.sh'
text = SOURCE.read_text()
function = text[text.index('export_camera_process_logs() {'):text.index('\nexport_report() {')]
mock = r'''
cat() { if [ "$1" = /proc/sys/kernel/random/boot_id ]; then echo "$TEST_BOOT"; else command cat "$@"; fi; }
pidof() { echo 900; }
logcat() { printf '%s\n' "$*" >> "$RUNDIR/calls"; printf 'generation=%s %s\n' "$TEST_GENERATION" "$*"; }
export_camera_process_logs
'''
with tempfile.TemporaryDirectory(prefix='leica301-log-state-') as name:
    root = Path(name)
    state, folder = root / 'runtime', root / 'report'
    state.mkdir(); folder.mkdir()
    def snapshot(pid, boot='boot-a', generation='first'):
        env = dict(os.environ, RUNDIR=str(state), folder=str(folder), provider=pid, TEST_BOOT=boot, TEST_GENERATION=generation)
        run = subprocess.run(['/bin/sh', '-eu', '-c', function + mock], env=env, capture_output=True, text=True)
        if run.returncode: raise RuntimeError(run.stderr)
    snapshot('100')
    assert '--pid=100' in (folder / 'provider-current.log').read_text()
    assert (folder / 'provider-previous.log').read_text() == ''
    snapshot('200')
    previous = (folder / 'provider-previous.log').read_text()
    assert '--pid=100' in previous
    assert '--pid=200' in (folder / 'provider-current.log').read_text()
    snapshot('200', generation='second')
    assert (folder / 'provider-previous.log').read_text() == previous
    assert 'second' in (folder / 'provider-current.log').read_text()
    snapshot('200', boot='boot-b')
    assert (folder / 'provider-previous.log').read_text() == ''
    snapshot('invalid pid', boot='boot-c')
    assert (folder / 'provider-current.log').read_text() == ''
    assert '--pid=invalid' not in (state / 'calls').read_text()
    assert '--pid=900' in (folder / 'camera-app-recent.log').read_text()
result = {'status': 'PASS_HOST_MOCK_ONLY', 'providerRestartPreviousLogRetained': True, 'bootChangeClearsOldPID': True, 'invalidPIDRejected': True, 'cameraAppPIDSelected': True, 'phoneAccessed': False}
(ROOT / 'work/diagnostics301-20261025/process-log-state-test.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
