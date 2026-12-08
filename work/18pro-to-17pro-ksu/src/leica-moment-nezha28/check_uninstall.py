"""Run the production deferred uninstall with host-only PackageManager stubs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

SOURCE = Path(__file__).with_name('ksu_uninstall.sh').read_text()
with tempfile.TemporaryDirectory() as name:
    root = Path(name)
    original = root / 'adb/modules/leica_camera_nezha28'
    stage = root / 'adb/leica-camera-uninstall'
    resume = root / 'adb/service.d/leica-camera-uninstall.sh'
    busybox = root / 'busybox'
    busybox.write_text('''#!/usr/bin/env python3
import os,sys,shutil
if sys.argv[1]=='cp': shutil.copytree(sys.argv[3],sys.argv[4],copy_function=os.link,symlinks=True)
elif sys.argv[1]=='flock': sys.exit(int(os.environ.get('LOCK_BUSY','0')))
elif sys.argv[1]=='sh': os.execv('/bin/sh',['sh']+sys.argv[2:])
else: sys.exit(8)
''')
    busybox.chmod(0o755)
    stubs = '''
nohup() { echo "$*" > "$STAGE/spawn"; }
getprop() { if [ "$1" = sys.user.0.ce_available ]; then echo true; else cat "$TEST_ROOT/boot"; fi; }
sleep() { [ "$1" != 2 ] || echo 1 > "$TEST_ROOT/boot"; }
app_process() {
  [ ! -e /dev/fd/9 ] || return 99
  [ "$3" = --uninstall ] && [ "$4" = "$MODDIR" ] || return 7
  [ "${SIGNED:-1}" = 1 ] || return 1
  [ ! -f "$TEST_ROOT/camera" ] || echo LC_CAMERA_UPDATE
  [ ! -f "$TEST_ROOT/adapter" ] || echo LC_ADAPTER
  [ "${REINSTALL_AT:-}" != ownership ] || mkdir -p "$TEST_ROOT/adb/modules_update/leica_camera_nezha28"
  return 0
}
pm() {
  [ ! -e /dev/fd/9 ] || return 99
  echo "$*" >> "$TEST_ROOT/pm.log"
  case "$*" in
    'uninstall-system-updates com.android.camera')
      if [ -f "$TEST_ROOT/fail-camera" ]; then rm "$TEST_ROOT/fail-camera"; return 1; fi
      rm -f "$TEST_ROOT/camera";;
    'uninstall com.kobbin.leicaflavor') rm -f "$TEST_ROOT/adapter";;
    *) return 9;;
  esac
  if [ "$1" = uninstall-system-updates ] && [ "${REINSTALL_AT:-}" = after-camera ]; then
    mkdir -p "$TEST_ROOT/adb/modules_update/leica_camera_nezha28"
  fi
  echo Success
}
'''
    script = SOURCE.replace('/data/adb', str(root / 'adb')).replace('/system/bin/app_process', 'app_process').replace('/system/bin/pm', 'pm')
    script = script.replace('set -u\n', 'set -u\n' + stubs, 1)
    env = dict(os.environ, TEST_ROOT=str(root))
    def reset():
        shutil.rmtree(root / 'adb', ignore_errors=True)
        for item in ('pm.log', 'camera', 'adapter', 'fail-camera'):
            (root / item).unlink(missing_ok=True)
        original.mkdir(parents=True)
        (original / 'uninstall.sh').write_text(script)
        (original / 'uninstall.sh').chmod(0o755)
        (original / 'root-runtime.sh').write_text('ROOT_BUSYBOX="'+str(busybox)+'"\n')
        (original / 'app-installed').touch()
        (original / 'remove').touch()
        (original / 'Leica-camera-test.apk').write_bytes(b'fixture')
        (root / 'boot').write_text('0')
    def run(path, *args, extra=None, expected=0):
        result = subprocess.run(['/bin/sh', str(path), *args], env=dict(env, **(extra or {})), capture_output=True, text=True, timeout=5)
        assert result.returncode == expected, result.stdout + result.stderr
        return result
    def schedule():
        run(original / 'uninstall.sh')
        assert (stage / 'spawn').exists() and resume.exists() and os.access(resume, os.X_OK)
        assert os.stat(original / 'Leica-camera-test.apk').st_ino == os.stat(stage / 'module/Leica-camera-test.apk').st_ino
        # The early hook returns while Android remains unavailable.
        assert (root / 'boot').read_text() == '0' and not (root / 'pm.log').exists()
        shutil.rmtree(original)
    reset(); schedule()
    (root / 'camera').touch(); (root / 'adapter').touch()
    run(stage / 'module/uninstall.sh', '--cleanup')
    assert not stage.exists() and not resume.exists()
    assert (root / 'pm.log').read_text().splitlines() == ['uninstall-system-updates com.android.camera', 'uninstall com.kobbin.leicaflavor']
    # One failed APK removal does not suppress the other; next boot resumes.
    reset(); schedule()
    for item in ('camera', 'adapter', 'fail-camera'): (root / item).touch()
    run(stage / 'module/uninstall.sh', '--cleanup', expected=1)
    assert stage.exists() and resume.exists() and (root / 'camera').exists() and not (root / 'adapter').exists()
    run(resume)
    assert '--cleanup' in (stage / 'spawn').read_text()
    run(stage / 'module/uninstall.sh', '--cleanup')
    assert not stage.exists() and not resume.exists()
    # User-replaced APKs produce no ownership markers and are never removed.
    reset(); schedule(); run(stage / 'module/uninstall.sh', '--cleanup')
    assert not (root / 'pm.log').exists() and not stage.exists()
    # Signature errors and a busy lock cannot authorize any PackageManager call.
    reset(); schedule(); (root / 'camera').touch(); (root / 'adapter').touch()
    run(stage / 'module/uninstall.sh', '--cleanup', extra={'SIGNED':'0'}, expected=1)
    assert stage.exists() and not (root / 'pm.log').exists()
    run(stage / 'module/uninstall.sh', '--cleanup', extra={'LOCK_BUSY':'1'})
    assert stage.exists() and not (root / 'pm.log').exists()
    # A new module installation cancels stale cleanup.
    original.mkdir(parents=True)
    run(stage / 'module/uninstall.sh', '--cleanup')
    assert not stage.exists() and not (root / 'pm.log').exists()
    # Pending updates can already have installed the same APK before reboot.
    reset(); schedule(); (root / 'camera').touch(); (root / 'adapter').touch()
    pending = root / 'adb/modules_update/leica_camera_nezha28'
    pending.mkdir(parents=True)
    run(stage / 'module/uninstall.sh', '--cleanup')
    assert not stage.exists() and not (root / 'pm.log').exists()
    assert (root / 'camera').exists() and (root / 'adapter').exists()
    # Recheck after ownership verification and immediately before both PM calls.
    reset(); schedule(); (root / 'camera').touch(); (root / 'adapter').touch()
    run(stage / 'module/uninstall.sh', '--cleanup', extra={'REINSTALL_AT':'ownership'})
    assert not stage.exists() and not (root / 'pm.log').exists()
    reset(); schedule(); (root / 'camera').touch(); (root / 'adapter').touch()
    run(stage / 'module/uninstall.sh', '--cleanup', extra={'REINSTALL_AT':'after-camera'})
    assert not stage.exists() and (root / 'adapter').exists()
    assert (root / 'pm.log').read_text().splitlines() == ['uninstall-system-updates com.android.camera']
    # Unknown pending paths and prior signed staging are retained, never replaced.
    reset(); schedule(); pending.parent.mkdir(parents=True); pending.write_text('foreign path')
    run(stage / 'module/uninstall.sh', '--cleanup', expected=1)
    assert stage.exists() and pending.read_text() == 'foreign path' and not (root / 'pm.log').exists()
    reset(); run(original / 'uninstall.sh')
    staged_inode = os.stat(stage / 'module/Leica-camera-test.apk').st_ino
    run(original / 'uninstall.sh', expected=1)
    assert os.stat(stage / 'module/Leica-camera-test.apk').st_ino == staged_inode
    # An unrelated same-name service script must survive unchanged.
    reset(); resume.parent.mkdir(parents=True); resume.write_text('external service')
    run(original / 'uninstall.sh', expected=1)
    assert resume.read_text() == 'external service' and not stage.exists()
print('PASS: early nonblocking staging, hardlinks, boot/unlock deferral, retry after failure/reboot, exact ownership, signature refusal, lock, active/pending reinstall cancellation before each PM call, foreign paths/resume and prior staging preserved')
