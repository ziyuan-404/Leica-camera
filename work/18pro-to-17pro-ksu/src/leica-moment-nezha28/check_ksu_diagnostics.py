"""Exercise the actual snapshot exporter against bounded camera-only fixture logs."""
from pathlib import Path
import subprocess,tempfile,tarfile
S=Path(__file__).with_name('ksu_diagnostics.sh')
with tempfile.TemporaryDirectory() as d:
 p=Path(d);r=p/'runtime';r.mkdir();download=p/'Download';download.mkdir()
 (p/'module.prop').write_text('version=0.131\n')
 (p/'root-runtime.sh').write_text('ROOT_BUSYBOX=host-fixture\nROOT_FRAMEWORK=host-fixture\n')
 (p/'compatibility.log').write_text('RESULT: compatible\n')
 (p/'camera-preload.log').write_text('CAMERA_PRELOAD_READY\n')
 (p/'camera-install-pending.log').write_text('INSTALL_FAILED_VERSION_DOWNGRADE\n')
 (p/'boot-id').write_text('host-fixture\n');(p/'uptime').write_text('10 20\n')
 (r/'status').write_text('ready:42:0.131\n')
 (r/'service.log').write_text('unrelated service detail\n' * 24000 + 'START boot\n__leica_failed__ invalid ABI\nREADY retry\n')
 (r/'camera-events.log').write_text('LeicaFlavor: MODE_REQUEST=256\n')
 (r/'camera-events.log.1').write_text('LeicaGammaAudit: previous event\n')
 (r/'unrelated-private.txt').write_text('DO NOT EXPORT\n')
 script=p/'diagnostics.sh';script.write_text(S.read_text().replace('MODDIR=${0%/*}', 'MODDIR='+str(p)).replace('RUNDIR=/data/adb/leica-camera-runtime','RUNDIR='+str(r)).replace('/sdcard/Download',str(download)).replace('/proc/sys/kernel/random/boot_id /proc/uptime',str(p/'boot-id')+' '+str(p/'uptime')).replace('/proc/sys/kernel/random/boot_id',str(p/'boot-id')))
 # Source mocks and the actual script together in POSIX sh.
 mock='logcat(){ echo \"10-15 21:00:00 99 99 I LeicaGalleryEntry: provider_hook_installed\"; }; getprop(){ echo test; }; getenforce(){ echo Enforcing; }; pm(){ echo package:test; }; dumpsys(){ echo versionCode=131; }; pidof(){ return 1; }; ps(){ :; }; sha256sum(){ echo fixture-hash; }; set -- snapshot; . "$SCRIPT"'
 env=dict(__import__('os').environ,SCRIPT=str(script))
 subprocess.run(['sh','-c',mock],env=env,check=True,capture_output=True)
 with tarfile.open(download/'Leica-camera-diagnostics-latest.tar.gz') as t:
  names=t.getnames()
  for name,value in [('status','ready:42:0.131'),('load-results.log','invalid ABI'),('camera-events.log','MODE_REQUEST=256')]:
   assert value in t.extractfile('diagnostic-report/'+name).read().decode()
  assert all(n.startswith('diagnostic-report') for n in names)
  assert 'diagnostic-report/unrelated-private.txt' not in names
  assert t.getmember('diagnostic-report/service-recent.log').size == 524288
  assert 'unrelated service detail' not in t.extractfile('diagnostic-report/load-results.log').read().decode()
  assert 'previous event' in t.extractfile('diagnostic-report/camera-events.log.1').read().decode()
  assert 'CAMERA_PRELOAD_READY' in t.extractfile('diagnostic-report/camera-preload.log').read().decode()
  assert 'INSTALL_FAILED_VERSION_DOWNGRADE' in t.extractfile('diagnostic-report/camera-install-pending.log').read().decode()
  assert t.extractfile('diagnostic-report/gallery-entry-diagnostics.txt').read().decode().count('provider_hook_installed') == 1
 assert not (download/'Leica-camera-diagnostics-latest.tar.gz.tmp').exists()
 # A second snapshot must not retain removed-source evidence from the first.
 for path in [p/'compatibility.log', p/'camera-install-pending.log', r/'status', r/'camera-events.log.1']:
  path.unlink()
 subprocess.run(['sh','-c',mock],env=env,check=True,capture_output=True)
 with tarfile.open(download/'Leica-camera-diagnostics-latest.tar.gz') as t:
  assert t.extractfile('diagnostic-report/gallery-entry-diagnostics.txt').read().decode().count('provider_hook_installed') == 1
  for name in ['compatibility.log','camera-install-pending.log','status','camera-events.log.1']:
   assert 'diagnostic-report/'+name not in t.getnames(), name
print('PASS: status, first failure, camera mode, safe archive scope and atomic export')
