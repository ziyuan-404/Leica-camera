"""Run the exact CameraService enumeration gate; never start with stale/empty IDs."""
from pathlib import Path
import subprocess, tempfile,sys,shlex
s=Path(__file__).with_name('ksu_session.sh').read_text()
gate=s[s.index('wait_camera_service() {'):s.index('load_one() {')].replace('/system/bin/dumpsys','dumpsys')
for kind,expected,steps in [('ready',0,1),('late',0,4),('flap',0,4),('empty',1,30),('front-only',1,30),('no-normal',1,30),('failed',1,30)]:
 code='''set -eu
step=0
sleep(){ step=$((step+1)); }
dumpsys(){
 case "$kind:$step" in failed:*) return 1;; empty:*|late:0|late:1|late:2|flap:1|flap:2) echo 'Number of normal camera devices: 0'; return;; esac
 if [ "$kind" != no-normal ]; then echo 'Number of normal camera devices: 2'; fi
 if [ "$kind" = front-only ]; then echo '    Device 0 maps to "1"'; else echo '    Device 0 maps to "0"'; fi
}
'''+"kind="+kind+'\n'+gate+'\nif wait_camera_service; then result=0; else result=$?; fi\n'+f'[ "$result" -eq {expected} ] && [ "$step" -eq {steps} ]\n'
 r=subprocess.run(['/bin/sh'],input=code,text=True,capture_output=True,timeout=3)
 assert r.returncode==0,(kind,r.stdout,r.stderr)
 print('PASS:',kind)
with tempfile.TemporaryDirectory() as d:
 marker=Path(d)/'done';producer=Path(d)/'producer.py'
 producer.write_text('import sys,pathlib\nsys.stdout.write(\'Number of normal camera devices: 2\\n    Device 0 maps to "0"\\n\'+\'HAL trailing output\\n\'*200000)\nsys.stdout.flush()\npathlib.Path('+repr(str(marker))+').touch()\n')
 code='set -eu\nsleep(){ :; }; dumpsys(){ '+shlex.quote(sys.executable)+' '+shlex.quote(str(producer))+'; }\n'+gate+'\nwait_camera_service\n'
 r=subprocess.run(['/bin/sh'],input=code,text=True,capture_output=True,timeout=10)
 assert r.returncode==0 and marker.exists(),r.stderr
print('PASS: complete large Binder dump; no early reader exit')
a=s.index('  setprop ctl.start cameraserver\n',s.index('stage=native'))
b=s.index('  wait_camera_service\n',a);c=s.index('  am force-stop --user 0 com.android.camera',b);d=s.index('  am start -W',c)
assert a<b<c<d<s.index('stage=awb-loader',d)
assert '--display 0' in s[d:s.index('\n',d)] and '--ez leica_runtime_warmup true' in s[d:s.index('\n',d)]
print('PASS: service start -> enumerated -> discard stale Camera -> marked warmup; CHI and teardown gates retained')
