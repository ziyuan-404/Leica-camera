#!/usr/bin/env python3
"""Exercise the production ABI export function with isolated shell paths."""
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
candidate = (HERE / 'diagnostics.sh').read_text()
baseline = (HERE.parent / 'tele-color436-20261114/candidate-436/module/diagnostics.sh').read_text()
old = 'if [ -f "$MODDIR/status" ]; then cat "$MODDIR/status"; else echo \'moduleStatus=missing\'; fi'
new = 'if [ -f "$RUNDIR/status" ]; then cat "$RUNDIR/status"; else echo \'moduleStatus=missing\'; fi'
assert candidate == baseline.replace(old, new) and baseline.count(old) == 1
subprocess.run(['/bin/sh', '-n', HERE / 'diagnostics.sh'], check=True)
function = candidate.split('export_abi_report() {', 1)[1].split('\n}\n\n# Camera-only', 1)[0]
body = 'getprop() { printf "\\n"; }\nlogcat() { :; }\nexport_abi_report() {' + function + '\n}\nexport_abi_report\n'
with tempfile.TemporaryDirectory(prefix='leica-abi-status-') as td:
    root = Path(td)
    module, runtime, folder = (root / n for n in ('module', 'runtime', 'report'))
    for p in (module, runtime, folder): p.mkdir()
    (module / 'module.prop').write_text('version=0.436\nversionCode=436\n')
    (module / 'status').write_text('old-module-status\n')
    env = dict(os.environ, MODDIR=str(module), RUNDIR=str(runtime), folder=str(folder))
    def run():
        subprocess.run(['/bin/sh'], input=body, text=True, env=env, check=True)
        return (folder / 'abi-context.txt').read_text()
    (runtime / 'status').write_text('ready:pudding-os4060\n')
    report = run()
    assert 'ready:pudding-os4060\n' in report and 'old-module-status' not in report
    (runtime / 'status').write_text('disabled:state-check:reinstall-and-reboot\n')
    report = run()
    assert 'disabled:state-check:reinstall-and-reboot\n' in report
    (runtime / 'status').unlink()
    report = run()
    assert 'moduleStatus=missing\n' in report and 'old-module-status' not in report
print('PASS ABI export reads runtime status, rejects stale module status, and reports missing status')
