"""Exercise the production preview-close helper with absent/reappearing/live PID."""
from pathlib import Path
import subprocess
source=Path(__file__).with_name('ksu_session.sh').read_text()
helper=source[source.index('stop_camera() {'):source.index('load_one() {')]
helper=helper.replace('/system/bin/dumpsys','dumpsys')
for scenario,expected,elapsed in [('absent',0,1),('reappear',0,3),('idle-pid',0,1),('live',1,15),('am-fails',1,0),('dump-fails',1,15)]:
    fixture='''set -eu
step=0
am() { [ "$*" = "force-stop --user 0 com.android.camera" ] || exit 9; [ "$scenario" != am-fails ]; }
sleep() { step=$((step + 1)); }
pidof() {
  case "$scenario:$step" in absent:*|reappear:0|reappear:2|reappear:3) return 1;; *) echo 123;; esac
}
dumpsys() {
  [ "$scenario" != dump-fails ] || return 1
  echo 'Active Camera Clients:'
  case "$scenario:$step" in absent:*|idle-pid:*|reappear:0|reappear:2|reappear:3) echo '[]';; *) echo '[com.android.camera PID: 123]';; esac
  echo 'Allowed user IDs: 0'
}
'''
    fixture += 'scenario='+scenario+'\n'+helper
    fixture += 'if stop_camera; then result=0; else result=$?; fi\n'
    fixture += f'[ "$result" -eq {expected} ] && [ "$step" -eq {elapsed} ]\n'
    result=subprocess.run(['/bin/sh'],input=fixture,text=True,capture_output=True,timeout=2)
    assert result.returncode==0,(scenario,result.stdout,result.stderr)
    print('PASS: camera teardown',scenario)

# The native Binder producer must finish even after the desired section ends.
# A short fixture would fit inside the pipe and fail to reproduce SIGPIPE.
import tempfile, sys, shlex
with tempfile.TemporaryDirectory() as d:
    marker=Path(d)/'producer-complete'
    producer=Path(d)/'dump.py'
    producer.write_text("import sys,pathlib\nsys.stdout.write('Active Camera Clients:\\n[]\\nAllowed user IDs: 0\\n'+'HAL trailing output\\n'*200000)\nsys.stdout.flush()\npathlib.Path("+repr(str(marker))+").write_text('done')\n")
    fixture="set -eu\nam(){ :; }; sleep(){ :; }; pidof(){ return 1; }; dumpsys(){ "+shlex.quote(sys.executable)+" "+shlex.quote(str(producer))+"; }\n"+helper+"\nstop_camera\n"
    result=subprocess.run(['/bin/sh'],input=fixture,text=True,capture_output=True,timeout=10)
    assert result.returncode==0 and marker.read_text()=='done',result.stderr
    print('PASS: large native dump consumed completely without broken pipe')

fixture='''set -eu
stops=0
am(){ stops=$((stops+1)); }
sleep(){ :; }
pidof(){ echo 42; }
dumpsys(){
 echo 'Active Camera Clients:'
 if [ "$stops" -lt 3 ]; then echo '[Client Package Name: com.android.camera,]'; else echo '[]'; fi
 echo 'Allowed user IDs: 0'
}
'''+helper+'\nstop_camera\n[ "$stops" -eq 3 ]\n'
r=subprocess.run(['/bin/sh'],input=fixture,text=True,capture_output=True,timeout=5)
assert r.returncode==0,(r.stdout,r.stderr)
print('PASS: reopened own camera client stopped without provider restart')
