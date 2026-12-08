"""Exercise platform eligibility, separate mount/ABI failure, and full diagnostics."""
import hashlib, os, subprocess, tempfile
from pathlib import Path
source=Path(__file__).with_name('ksu_platform.sh').resolve()
with tempfile.TemporaryDirectory() as t:
 p=Path(t); stock=p/'stock';(stock/'etc/camera').mkdir(parents=True)
 (stock/'native.so').write_bytes(b'native');(stock/'etc/camera/config').write_bytes(b'config')
 for group,name in [('native','native.so'),('config','config')]:
  data=(stock/name if group=='native' else stock/'etc/camera'/name).read_bytes()
  (p/f'stock-{group}.sha256').write_text(hashlib.sha256(data).hexdigest()+'  '+name+'\n')
 script='''
. "$SOURCE"
sha256sum() { shasum -a 256 "$@"; }
getprop() { case "$1" in ro.product.manufacturer) echo Xiaomi;; ro.mi.os.version.name) echo "${OS_VERSION:-OS4.0}";; esac; }
mount() { [ "$CASE" != mountfail ] || return 1; cp -R "$STOCK/." "$MODDIR/.stock-odm-view/"; }
umount() { rm -rf "$MODDIR/.stock-odm-view"/*; }
xiaomi_os_supported || exit 7
if camera_abi_supported; then echo PASS; else echo "$ABI_REASON"; fi
'''
 env=dict(os.environ,MODDIR=str(p),STOCK=str(stock),SOURCE=str(source))
 def run(case,version='OS4.0'):
  return subprocess.run(['sh','-c',script],env=dict(env,CASE=case,OS_VERSION=version),capture_output=True,text=True)
 assert run('good').stdout.strip()=='PASS'
 assert run('mountfail').stdout.strip()=='stock-view'
 (stock/'native.so').write_bytes(b'new');(stock/'etc/camera/config').unlink()
 assert run('mismatch').stdout.strip()=='camera-abi'
 report=(p/'compatibility.log').read_text()
 assert 'DIFF native native.so' in report and 'DIFF config config' in report and 'actual=missing' in report
 assert run('good','OS3.0').returncode==7
 # Product names do not select a profile; changing the actual core does.
 (stock/'native.so').write_bytes(b'native');(stock/'etc/camera/config').write_bytes(b'config')
 (stock/'lib64/hw').mkdir(parents=True)
 core=stock/'lib64/hw/camera.qcom.core.so'
 for device in ('pandora','pudding','popsicle','pandora-os4020','pudding-os4020','popsicle-os4020'):
  profile=p/'profiles'/device;profile.mkdir(parents=True)
  (profile/'core.sha256').write_text(hashlib.sha256(device.encode()).hexdigest()+'\n')
  for group in ('native','config'):
   (profile/f'stock-{group}.sha256').write_bytes((p/f'stock-{group}.sha256').read_bytes())
  core.write_bytes(device.encode())
  assert run('profile').stdout.strip()=='PASS'
  assert 'PROFILE: '+device in (p/'compatibility.log').read_text()
  (stock/'native.so').write_bytes(b'wrong library')
  assert run('wrong-native').stdout.strip()=='camera-abi'
  (stock/'native.so').write_bytes(b'native')
  (stock/'etc/camera/config').write_bytes(b'wrong sensor configuration')
  assert run('wrong-config').stdout.strip()=='camera-abi'
  (stock/'etc/camera/config').write_bytes(b'config')
 core.write_bytes(b'unknown core')
 assert run('unknown').stdout.strip()=='camera-abi'
 assert not (p/'.stock-odm-view').exists()
 (p/'profiles/duplicate').mkdir()
 core.write_bytes(b'pandora')
 (p/'profiles/duplicate/core.sha256').write_bytes((p/'profiles/pandora/core.sha256').read_bytes())
 assert run('ambiguous').stdout.strip()=='camera-abi'
 assert not (p/'.stock-odm-view').exists()
print('PASS: matching files, mount failure, simultaneous native/config differences, HyperOS policy')
print('PASS: six fingerprint-selected profiles; per-profile native/config mismatch and unknown/ambiguous core rejected; view unmounted')
