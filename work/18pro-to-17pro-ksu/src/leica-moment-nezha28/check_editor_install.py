"""Exercise production editor replacement, retained data and authenticated rollback."""
from pathlib import Path
import hashlib, shlex, subprocess, tempfile
source=Path(__file__).with_name('ksu_editor_install.sh').read_text()
scenarios={'ready':0,'replace':0,'newer':0,'signature-fails':1,'corrupt':1,'gallery-only':2,
           'wrong-signer':1,'uninstall-fails':1,'downgrade-fails':1,'wrong-installed':1,'rollback-fails':1,'split-rollback':1,
           'scope-removed':3,'scope-was-off':2,'scope-query-unavailable':3}
for scenario,expected in scenarios.items():
 with tempfile.TemporaryDirectory() as d:
  p=Path(d);canonical=b'official fixture';sha=hashlib.sha256(canonical).hexdigest()
  (p/'original-editor.apk').write_bytes(b'corrupt' if scenario=='corrupt' else canonical)
  old=canonical if scenario in ('ready','gallery-only') else b'other official version'
  (p/'active.apk').write_bytes(old);(p/'split.apk').write_bytes(b'split')
  (p/'grant.xml').write_text('permanent manual grant');(p/'quota.json').write_text('used=3')
  cache=p/'media_editor_capabilities.xml';cache.write_text('legend=false')
  script=source.replace('/data/local/tmp',str(p)).replace('/data/adb/leica-camera-runtime',str(p)).replace('/data/user/0/com.miui.gallery/shared_prefs',str(p)).replace('/data/app/*.apk',str(p)+'/*.apk').replace('/system/bin/pm ','pm ').replace('/system/bin/cmd ','cmd ').replace('/system/bin/content ','content ').replace('/system/bin/pidof ','pidof ').replace('/proc/sys/kernel/random/boot_id',str(p/'boot-id'))
  (p/'boot-id').write_text('fixture-boot')
  (p/'busybox').write_text('#!/bin/sh\n[ "$1" = flock ] && exit 0\nexit 91\n')
  (p/'busybox').chmod(0o755)
  (p/'root-runtime.sh').write_text('ROOT_BUSYBOX='+shlex.quote(str(p/'busybox'))+'\necho loaded > "$MODDIR/runtime-resolved"\n')
  fixture='set -eu\nROOT_BUSYBOX='+shlex.quote('' if scenario=='ready' else str(p/'busybox'))+'\nMODDIR='+shlex.quote(str(p))+'\nexport MODDIR\n'+script+'\nEDITOR_SHA_EXPECTED='+sha+'\n'
  fixture+='''sha256sum(){ shasum -a 256 "$@"; }
editor_restore_scope(){
 [ "$(cat "$MODDIR/editor-scope-preserve")" = 1 ] || return 1
 scope=true
 cp "$MODDIR/boot-id" "$MODDIR/editor-scope-reboot"
 echo GALLERY_EDITOR_SCOPE_RESTORED_REBOOT_REQUIRED
}
editor_query(){
 if [ ! -f "$MODDIR/uninstalled" ]; then
  echo "EDITOR_APK=$MODDIR/active.apk"
  echo "EDITOR_PART=$MODDIR/active.apk"
  [ "$scenario" != split-rollback ] || echo "EDITOR_PART=$MODDIR/split.apk"
  echo "EDITOR_SHA=$(sha256sum "$MODDIR/active.apk" | cut -d' ' -f1)"
  echo "EDITOR_VERSION=$version"
  echo "EDITOR_SIGNER=$signer"
 else
  echo EDITOR_SHA=;echo EDITOR_VERSION=0
 fi
 echo LSPOSED_MODULE_ENABLED=1;echo LSPOSED_CAMERA_SCOPE=true
 if [ -f "$MODDIR/scope-removed" ]; then echo LSPOSED_EDITOR_SCOPE=false; else echo "LSPOSED_EDITOR_SCOPE=$scope"; fi
 [ "$scenario" != scope-query-unavailable ] || echo LSPOSED_SCOPE_QUERY_UNAVAILABLE=SQLiteException
}
chcon(){ :; }
am(){ echo "$*" >> "$MODDIR/am.log"; }
sleep(){ :; }
pm(){
 echo "$*" >> "$MODDIR/pm.log"
 case "$*" in
  'uninstall -k --user 0 com.miui.mediaeditor')
   [ "$scenario" != uninstall-fails ] || return 1
   touch "$MODDIR/uninstalled";;
  "install -r --user 0 $MODDIR/leica-editor-ksu-install.apk"|"install -r -d --user 0 $MODDIR/leica-editor-ksu-install.apk")
   case "$scenario" in signature-fails|downgrade-fails|rollback-fails|split-rollback) return 1;; esac
   rm -f "$MODDIR/uninstalled"
   [ "$scenario" != scope-removed ] || touch "$MODDIR/scope-removed"
   [ "$scenario" = wrong-installed ] || cp "$MODDIR/original-editor.apk" "$MODDIR/active.apk";;
  "install -r --user 0 $MODDIR/leica-editor-rollback/0.apk"|"install-multiple -r --user 0 $MODDIR/leica-editor-rollback/0.apk $MODDIR/leica-editor-rollback/1.apk")
   [ "$scenario" != rollback-fails ] || return 1
   cp "$MODDIR/leica-editor-rollback/0.apk" "$MODDIR/active.apk"
   rm -f "$MODDIR/uninstalled";;
  *) return 9;;
 esac
}
'''
  higher=scenario in ('newer','wrong-signer','uninstall-fails','downgrade-fails','wrong-installed','rollback-fails','split-rollback','scope-removed','scope-was-off')
  fixture+=f'scenario={scenario}\nversion={210994051 if higher else 210994048}\nscope={"false" if scenario in ("gallery-only","scope-was-off") else "true"}\nsigner={"invalid" if scenario=="wrong-signer" else "c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025"}\nexport scenario\n'
  fixture+='if editor_prepare; then result=0; else result=$?; fi\nprintf "RESULT=%s\\n" "$result"\n'
  r=subprocess.run(['/bin/sh'],input=fixture,text=True,capture_output=True,timeout=10)
  assert r.returncode==0 and f'RESULT={expected}' in r.stdout,(scenario,r.stdout,r.stderr)
  assert (p/'runtime-resolved').exists() == (scenario=='ready')
  assert (p/'grant.xml').read_text()=='permanent manual grant' and (p/'quota.json').read_text()=='used=3'
  pm_log=(p/'pm.log').read_text().splitlines() if (p/'pm.log').exists() else []
  am_log=(p/'am.log').read_text().splitlines() if (p/'am.log').exists() else []
  assert not any(line.startswith('clear ') for line in pm_log)
  assert not any(line.startswith('start ') for line in am_log)
  if scenario in ('ready','corrupt','wrong-signer'):assert not (p/'pm.log').exists()
  if scenario in ('ready','replace','newer','gallery-only'):assert not cache.exists() and (p/'gallery-capabilities-before.xml').exists()
  if higher and scenario not in ('wrong-signer','uninstall-fails'):
   log=(p/'pm.log').read_text();assert 'uninstall -k --user 0 com.miui.mediaeditor' in log and 'install -r -d' in log
  if scenario in ('downgrade-fails','wrong-installed','split-rollback'):
   assert 'GALLERY_EDITOR_ROLLBACK_OK' in r.stdout and (p/'active.apk').read_bytes()==old
  if scenario=='rollback-fails':assert 'GALLERY_EDITOR_ROLLBACK_FAILED' in r.stdout and (p/'leica-editor-rollback/0.apk').read_bytes()==old
  else:assert not (p/'leica-editor-rollback').exists()
  if scenario in ('ready','replace','newer','gallery-only','scope-was-off','scope-query-unavailable'):
   assert not cache.exists(), 'capability cache should be removed after a Gallery-only refresh'
  if expected==0:
   assert 'GALLERY_EDITOR_PACKAGE_READY' in r.stdout
  assert 'GALLERY_EDITOR_READY' not in r.stdout
  assert 'editor_provider_prewarm' not in script
  assert 'cmd package unstop' not in script and '/system/bin/content call' not in script
  assert not list(p.glob('.editor-provider-output.*'))
  if scenario in ('ready','replace','newer','gallery-only'):
   assert 'force-stop --user 0 com.miui.gallery' in (p/'am.log').read_text(), (scenario, am_log, r.stdout, r.stderr)
  if scenario in ('ready','gallery-only','replace'):
   assert 'com.miui.mediaeditor' not in (p/'am.log').read_text()
  print('PASS:',scenario,'retained grant/quota; checked rollback')
