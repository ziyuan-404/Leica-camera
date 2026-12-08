from pathlib import Path
import subprocess,tempfile
D=Path(__file__).resolve().parent.parent
s=(D/'action390.sh').read_text();block=s[s.index('if [ ! -f "$MODDIR/disable" ]'):]
with tempfile.TemporaryDirectory() as temp:
 for phase,disabled,expected in [('stopped',False,'start'),('degraded',False,'request'),('pending',False,''),('ready:42',False,''),('stopped',True,'')]:
  root=Path(temp);flag=root/'disable'
  if flag.exists():flag.unlink()
  if disabled:flag.touch()
  harness='''MODDIR=$1; PHASE=$2
getprop() { printf '%s\\n' "$PHASE"; }
nohup() { printf 'start\\n' >> "$MODDIR/events"; }
touch() { printf 'request\\n' >> "$MODDIR/events"; }
'''+block
  events=root/'events'
  if events.exists():events.unlink()
  p=subprocess.run(['/bin/sh','-c',harness,'test',temp,phase],capture_output=True,text=True)
  assert p.returncode==0,(phase,p.stderr)
  actual=events.read_text().strip() if events.exists() else ''
  assert actual==expected,(phase,disabled,actual)
print('PASS stopped starts service, degraded requests recovery, pending/ready/disabled remain untouched')
