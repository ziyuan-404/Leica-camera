"""Exercise production install decisions; Android commands are host-only stubs."""
import os
from pathlib import Path
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parent

with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, MODDIR=tmp, HELPER=str(SOURCE / 'ksu_camera_install.sh'))
    setup = '''
set -eu
. "$HELPER"
sha256sum() { printf '%s  %s\\n' "${TEST_SHA:-$CAMERA_SHA}" "$1"; }
install_apk() { APK_INSTALL_OUTPUT=$TEST_OUTPUT; return "$TEST_RESULT"; }
'''
    def check(code, success=True):
        result = subprocess.run(['/bin/sh', '-c', setup + code], env=env, capture_output=True, text=True)
        assert (result.returncode == 0) == success, result.stdout + result.stderr

    check('''
camera_preload_path_valid /product/priv-app/MiuiCamera/MiuiCamera.apk
! camera_preload_path_valid /data/app/camera/base.apk
! camera_preload_path_valid /product/priv-app/X/../../framework.apk
! camera_preload_path_valid '/product/priv-app/X Y/camera.apk'
TEST_OUTPUT=Success; TEST_RESULT=0; camera_install_original
[ ! -f "$MODDIR/camera-install-pending.log" ]
''')
    check('''
TEST_OUTPUT=INSTALL_FAILED_VERSION_DOWNGRADE; TEST_RESULT=1
result=0; camera_install_original || result=$?
[ "$result" = 1 ]
touch "$MODDIR/camera-preload.conf"
result=0; camera_install_original || result=$?
[ "$result" = 2 ] && [ -f "$MODDIR/camera-install-pending.log" ]
TEST_OUTPUT=INSTALL_FAILED_UPDATE_INCOMPATIBLE
result=0; camera_install_original || result=$?
[ "$result" = 1 ]
TEST_SHA=bad; TEST_OUTPUT=Success; TEST_RESULT=0
! camera_install_original
''')
    check('''
printf '%s\\n%s\\n' /product/priv-app/MiuiCamera/MiuiCamera.apk "$CAMERA_SHA" > "$MODDIR/camera-preload.conf"
pm() { echo package:/data/app/camera/base.apk; }
install_apk() { echo unexpected-install; return 1; }
rm -f "$MODDIR/camera-install-pending.log"
camera_finish_install
[ ! -f "$MODDIR/camera-install-pending.log" ] && [ -f "$MODDIR/app-installed" ]
TEST_SHA=wrong
! camera_finish_install
''')
    check('''
touch "$MODDIR/camera-install-pending.log"
camera_current_ready() { [ "${installed:-0}" = 1 ]; }
sha256sum() {
  if [ "$1" = /data/app/camera/base.apk ] && [ "${installed:-0}" = 0 ]; then echo 'bad  current';
  else echo "$CAMERA_SHA  $1"; fi
}
install_apk() { installed=1; }
camera_finish_install
[ "$installed" = 1 ]
''')
    apps = Path(tmp) / 'apps'
    candidate = apps / 'group' / 'com.android.camera-test' / 'base.apk'
    candidate.parent.mkdir(parents=True)
    candidate.write_bytes(b'host-only fixture')
    artifact_helper = Path(tmp) / 'artifact-helper.sh'
    artifact_helper.write_text((SOURCE / 'ksu_camera_install.sh').read_text().replace('/data/app/', str(apps) + '/'))
    env['ARTIFACT_HELPER'] = str(artifact_helper)
    check('''
. "$ARTIFACT_HELPER"
camera_current_ready
TEST_SHA=wrong; ! camera_current_ready
unset TEST_SHA
touch "$MODDIR/camera-install-pending.log"; ! camera_current_ready
rm "$MODDIR/camera-install-pending.log"
''')
    # Cover in-place upgrades: stop only this module, verify exit before writes.
    proc = Path(tmp) / 'proc/42'
    proc.mkdir(parents=True)
    (proc / 'cmdline').write_bytes(b'busybox\0sh\0/data/adb/modules/leica_camera_nezha28/service.sh\0ash\0')
    upgrade = Path(tmp) / 'upgrade.sh'
    upgrade.write_text((SOURCE / 'ksu_camera_install.sh').read_text().replace('/proc/', str(Path(tmp) / 'proc') + '/').replace('/system/bin/ps', 'ps'))
    env['UPGRADE_HELPER'] = str(upgrade)
    check('''
. "$UPGRADE_HELPER"
ps() { if [ ! -f "$MODDIR/stopped" ]; then echo '42 busybox sh /data/adb/modules/leica_camera_nezha28/service.sh ash'; fi
 echo '99 busybox sh /data/adb/modules/unrelated/service.sh'; }
kill() { [ "$*" = '-TERM 42' ] || return 9; touch "$MODDIR/stopped"; }
am() { echo "$*" >> "$MODDIR/stops"; }
setprop() { :; }
sleep() { :; }
camera_quiesce_previous
[ "$(wc -l < "$MODDIR/stops" | tr -d ' ')" = 3 ]
''')
    (proc / 'cmdline').write_bytes(b'sh\0/data/adb/modules/unrelated/service.sh\0')
    check('''
. "$UPGRADE_HELPER"
ps() { echo '42 busybox sh /data/adb/modules/leica_camera_nezha28/service.sh ash'; }
kill() { echo wrong-kill >> "$MODDIR/forbidden"; }
am() { echo wrong-stop >> "$MODDIR/forbidden"; }
sleep() { :; }
! camera_quiesce_previous
[ ! -f "$MODDIR/forbidden" ]
''')
    check('''
. "$UPGRADE_HELPER"
ps() { return 1; }
kill() { echo wrong-kill >> "$MODDIR/forbidden"; }
am() { echo wrong-stop >> "$MODDIR/forbidden"; }
! camera_quiesce_previous
[ ! -f "$MODDIR/forbidden" ]
''')
    # Execute the boot script with mount/property commands stubbed, never mounted.
    folder = Path(tmp)
    getprop = folder / 'getprop'
    getprop.write_text('#!/bin/sh\necho "${BOOT_COMPLETE:-0}"\n')
    getprop.chmod(0o755)
    boot = folder / 'post-fs-data.sh'
    boot.write_text((SOURCE / 'ksu_post_fs_data.sh').read_text().replace('"$ROOT_BUSYBOX" mount', 'mount'))
    (folder / 'root-runtime.sh').write_text('ROOT_BUSYBOX=host-fixture\n')
    helper = (SOURCE / 'ksu_camera_install.sh').read_text() + '''
getprop() { echo "${BOOT_COMPLETE:-0}"; }
sha256sum() {
  if [ "$1" = "$MODDIR/original-camera.apk" ]; then echo "$CAMERA_SHA  $1";
  else echo "${FACTORY_SHA:-$CAMERA_SHA}  $1"; fi
}
chcon() { :; }
mount() { echo "MOUNT $*"; }
umount() { echo "UMOUNT $*"; }
'''
    (folder / 'camera-install.sh').write_text(helper)
    def boot_check(extra, expected):
        run_env = dict(os.environ, **extra)
        run_env['PATH'] = tmp + os.pathsep + run_env['PATH']
        result = subprocess.run(['/bin/sh', str(boot)], env=run_env, capture_output=True)
        assert result.returncode == expected
        return (folder / 'camera-preload.log').read_text()
    log = boot_check({}, 0)
    assert 'MOUNT --bind' in log and 'remount,bind,ro' in log and 'CAMERA_PRELOAD_READY' in log
    log = boot_check({'FACTORY_SHA': 'changed-by-ota'}, 1)
    assert 'CAMERA_PRELOAD_CHANGED' in log and 'MOUNT ' not in log
    log = boot_check({'BOOT_COMPLETE': '1'}, 1)
    assert 'REQUIRES_REBOOT' in log and 'MOUNT ' not in log
    log = boot_check({'KSU_LATE_LOAD': '1'}, 1)
    assert 'REQUIRES_REBOOT' in log and 'MOUNT ' not in log

print('PASS: downgrade-only deferral, signature-error refusal, exact APK checks, retry, early read-only mount, OTA/late-load refusal')
