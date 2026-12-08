#!/usr/bin/env python3
"""Host fault injection for platform.sh's real camera_abi_supported function.

This uses a synthetic private stock tree and mocked mount commands. It must not
be confused with Android mount/SELinux validation.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'tele-color436-20261114/candidate-436/module/platform.sh'
PATCH = HERE / 'platform.sh'

HARNESS = r'''
getprop() { case "$1" in ro.product.device) echo pudding;; *) echo mock;; esac; }
mkdir() {
  if [ "${FAULT:-}" = mkdir ]; then echo 'INJECTED mkdir failure' >&2; return 1; fi
  command mkdir "$@"
}
mount() {
  if [ "${FAULT:-}" = mount ] || [ "${FAULT:-}" = mount_rmdir ]; then echo 'INJECTED mount failure' >&2; return 1; fi
  ln -s "$STOCK/lib64" "$3/lib64" && ln -s "$STOCK/etc" "$3/etc"
}
umount() {
  if [ "${FAULT:-}" = umount ]; then echo 'INJECTED umount failure' >&2; return 1; fi
  rm -f "$1/lib64" "$1/etc"
}
rmdir() {
  case "${FAULT:-}" in rmdir|mount_rmdir|unknown_rmdir) echo 'INJECTED rmdir failure' >&2; return 1;; esac
  command rmdir "$@"
}
sha256sum() {
  if [ "$1" = -c ]; then
    result=0
    while read -r expected path; do
      actual=$(shasum -a 256 "$path" 2>/dev/null | cut -d' ' -f1)
      if [ "$actual" != "$expected" ]; then echo "$path: FAILED"; result=1; else echo "$path: OK"; fi
    done < "$2"
    return "$result"
  fi
  shasum -a 256 "$1"
}
. "$PLATFORM"
if camera_abi_supported; then echo 'HARNESS_CODE=0'; else echo 'HARNESS_CODE=1'; fi
echo "HARNESS_REASON=$ABI_REASON"
'''

def sha(data): return hashlib.sha256(data).hexdigest()

def run_case(path, case):
    with tempfile.TemporaryDirectory(prefix='leica-stock-view-') as td:
        root = Path(td)
        module, stock = root / 'module', root / 'stock'
        (module / 'profiles/pudding-test').mkdir(parents=True)
        (stock / 'lib64/hw').mkdir(parents=True)
        (stock / 'etc/camera').mkdir(parents=True)
        core, config = b'local synthetic core', b'local synthetic config'
        (stock / 'lib64/hw/camera.qcom.core.so').write_bytes(core)
        (stock / 'etc/camera/tuning.xml').write_bytes(config)
        profile = module / 'profiles/pudding-test'
        (profile / 'core.sha256').write_text(('0' * 64 if case.startswith('unknown') else sha(core)) + '\n')
        (profile / 'stock-native.sha256').write_text(('f' * 64 if case == 'native_mismatch' else sha(core)) + '  lib64/hw/camera.qcom.core.so\n')
        (profile / 'stock-config.sha256').write_text(sha(config) + '  tuning.xml\n')
        env = dict(os.environ, MODDIR=str(module), STOCK=str(stock), PLATFORM=str(path),
                   FAULT=case, LC_ALL='C', ROOT_FRAMEWORK='mock', ROOT_BUSYBOX='/mock/busybox',
                   ASH_STANDALONE='1')
        process = subprocess.run(['/bin/sh'], input=HARNESS, env=env, text=True, capture_output=True, check=True)
        output = process.stdout
        report = (module / 'compatibility.log').read_text()
        rows = [line for line in output.splitlines() if line.startswith('HARNESS_')]
        assert len(rows) == 2, (case, output, process.stderr)
        return rows, report

for script in (BASE, PATCH):
    subprocess.run(['/bin/sh', '-n', script], check=True)
expect = {
    'success': ('0', 'compatible'), 'mkdir': ('1', 'stock-view'),
    'mount': ('1', 'stock-view'), 'mount_rmdir': ('1', 'stock-view'),
    'umount': ('1', 'stock-view'), 'rmdir': ('1', 'stock-view'),
    'unknown': ('1', 'camera-abi'), 'unknown_rmdir': ('1', 'camera-abi'),
    'native_mismatch': ('1', 'camera-abi'),
}
markers = {
    'mkdir': ('INJECTED mkdir failure', 'FAIL: stock-view mkdir'),
    'mount': ('INJECTED mount failure', 'FAIL: stock-view mount'),
    'mount_rmdir': ('INJECTED mount failure', 'INJECTED rmdir failure', 'FAIL: stock-view cleanup-rmdir after mount failure'),
    'umount': ('INJECTED umount failure', 'FAIL: stock-view cleanup-umount', 'FAIL: stock-view cleanup-rmdir'),
    'rmdir': ('INJECTED rmdir failure', 'FAIL: stock-view cleanup-rmdir'),
    'unknown': ('FAIL: unverified or ambiguous camera core',),
    'unknown_rmdir': ('INJECTED rmdir failure', 'FAIL: stock-view cleanup-rmdir after core rejection'),
    'native_mismatch': ('DIFF native', 'RESULT: camera-abi'),
    'success': ('PROFILE: pudding-test', 'RESULT: compatible'),
}
for case, (code, reason) in expect.items():
    before, _ = run_case(BASE, case)
    after, report = run_case(PATCH, case)
    assert before == after == [f'HARNESS_CODE={code}', f'HARNESS_REASON={reason}'], (case, before, after)
    assert f'RESULT: {reason}' in report, (case, reason, report)
    assert 'CONTEXT: root=mock busybox=/mock/busybox ashStandalone=1' in report
    for tool in ('mkdir', 'mount', 'umount', 'rmdir', 'sha256sum'):
        assert f'TOOL_LOOKUP {tool}: ' in report
    for marker in markers[case]:
        assert marker in report, (case, marker, report)
    print(f'PASS {case}: return/ABI_REASON unchanged; expected evidence present')
