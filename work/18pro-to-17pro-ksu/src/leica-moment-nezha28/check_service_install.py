"""Run the production startup gates; never install, mount, or contact Android."""
import os
from pathlib import Path
import subprocess
import tempfile

source = Path(__file__).with_name('ksu_service.sh').read_text()
with tempfile.TemporaryDirectory() as name:
    folder = Path(name)
    runtime = folder / 'runtime'
    (folder / 'Leica-camera-test.apk').touch()
    (folder / 'root-runtime.sh').write_text('ROOT_FRAMEWORK=host\nROOT_BUSYBOX=host\n')
    (folder / 'platform.sh').write_text('''
xiaomi_os_supported() { [ "$PLATFORM" = 1 ]; }
camera_abi_supported() { ABI_REASON=camera-abi; [ "$ABI" = 1 ]; }
''')
    stubs = '''
getprop() { echo 1; }
getenforce() { echo Enforcing; }
setprop() { [ "$1" != sys.leica_camera.guard ] || echo "$2" > "$MODDIR/guard-state"; }
sha256sum() { [ "$INTEGRITY" = 1 ]; }
nohup() { :; }
camera_restore_labels() { return 0; }
host_busybox() { [ "${LOCK_BUSY:-0}" = 0 ]; }
app_process() {
  echo "$3" >> "$MODDIR/guard-calls"
  case "$3" in
    --repair-files) [ "$INTEGRITY" = 1 ];;
    --repair) [ "$ADAPTER" = 1 ];;
    *) return 9;;
  esac
}
'''
    # Stop immediately after the real platform/ABI/active-adapter gates.
    script = source.split('# Gallery caches', 1)[0] + 'exit 0\n'
    script = script.replace('RUNDIR=/data/adb/leica-camera-runtime', 'RUNDIR="'+str(runtime)+'"')
    script = script.replace('/system/bin/app_process', 'app_process').replace('"$ROOT_BUSYBOX" flock', 'host_busybox flock')
    script = script.replace('set -eu\n', 'set -eu\n'+stubs, 1)
    service = folder / 'service.sh'
    service.write_text(script)
    for platform, abi, adapter, integrity, expected, calls, disabled in [
        (1, 0, 0, 1, 'unsupported:camera-abi', ['--repair-files'], False),
        (0, 1, 0, 1, 'unsupported:platform', ['--repair-files'], False),
        (1, 1, 1, 1, 'initializing', ['--repair-files', '--repair'], False),
        (1, 1, 0, 1, 'disabled:state-check:reinstall-and-reboot', ['--repair-files', '--repair'], True),
        (1, 0, 0, 0, 'disabled:state-check:reinstall-and-reboot', ['--repair-files'], True),
    ]:
        (folder / 'disable').unlink(missing_ok=True)
        (folder / 'guard-calls').unlink(missing_ok=True)
        env = dict(os.environ, PLATFORM=str(platform), ABI=str(abi), ADAPTER=str(adapter), INTEGRITY=str(integrity))
        result = subprocess.run(['/bin/sh', str(service), 'ash'], env=env, capture_output=True, text=True)
        assert result.returncode == int(disabled), result.stderr
        assert (runtime / 'status').read_text().strip() == expected
        assert (folder / 'guard-calls').read_text().splitlines() == calls
        assert (folder / 'disable').exists() == disabled
        assert (folder / 'guard-state').read_text().strip() == ('ready' if expected == 'initializing' else 'blocked')
    (folder / 'disable').unlink(missing_ok=True)
    (runtime / 'status').write_text('ready:42:0.test\n')
    (folder / 'guard-state').write_text('ready\n')
    (folder / 'guard-calls').unlink(missing_ok=True)
    env = dict(os.environ, LOCK_BUSY='1', PLATFORM='1', ABI='1', ADAPTER='1', INTEGRITY='1')
    result = subprocess.run(['/bin/sh', str(service), 'ash'], env=env, capture_output=True, text=True)
    assert result.returncode == 0
    assert (runtime / 'status').read_text().strip() == 'ready:42:0.test'
    assert (folder / 'guard-state').read_text().strip() == 'ready'
    assert not (folder / 'guard-calls').exists()
print('PASS: authenticated files precede ABI; unsupported does not require adapter; supported still fails closed')
print('PASS: duplicate service cannot block the live guard or overwrite its ready state')

session = Path(__file__).with_name('ksu_session.sh').read_text()
label_guard = next(row for row in session.splitlines() if 'case "$agent_label"' in row)
for label, expected in [('u:object_r:tmpfs:s0', 0), ('u:object_r:frida_memfd:s0', 0),
                        ('u:object_r:vendor_file:s0', 1), ('', 1)]:
    result = subprocess.run(['/bin/sh', '-c', 'check(){ '+label_guard+'; }; check'],
                            env=dict(os.environ, agent_label=label), capture_output=True)
    assert result.returncode == expected, (label, result.returncode)
print('PASS: stock/custom memfd labels accepted; unknown and empty labels refused')
