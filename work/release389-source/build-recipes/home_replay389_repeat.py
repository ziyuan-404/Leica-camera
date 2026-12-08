from pathlib import Path
import sys,subprocess as sp,json,time,shlex
D=Path(__file__).resolve().parent;style=sys.argv[1];assert style in ('M3','M9','M10R');O=D/('phone-tests/home-replay389-repeat-'+style);O.mkdir(exist_ok=False)
sys.path.insert(0,str(D.parent/'m10r-awb326-20261101'));import ui
status=ui.root('cat /data/adb/leica-camera-runtime/status').strip();assert status.startswith('ready:') and status.endswith(':0.389')
r={'version':389,'style':style,'photo':json.loads((D/('phone-tests/serial35-v389-diagnostic-'+style)/'result.json').read_text())['photos'][-1]['photo'],'newShutter':False,'cloudSubmitted':False,'runtimeBefore':status,'poll':[]};remote='/sdcard/DCIM/Camera/'+r['photo']
f=(O/'replay.log').open('w');p=sp.Popen(ui.A+['logcat','-T','1','-v','epoch','-s','LeicaDsacStorage','LeicaNativeEvents','LegendDispatchTrace','LegendRequestTrace','LegendSetMetaTrace','LeicaRawABI','LeicaPrunerNodes','DEBUG','libc','MiAlgoEngine_utils','MiAlgoEngine'],stdout=f,stderr=sp.DEVNULL)
try:
 r['homeEpoch']=ui.root('date +%s.%N').strip();ui.root('input keyevent 3');started=time.monotonic();opened=set();recovery=False
 while time.monotonic()-started<180:
  elapsed=time.monotonic()-started;current=ui.root('cat /data/adb/leica-camera-runtime/status').strip();size=ui.root('stat -c %s '+shlex.quote(remote)).strip()
  row={'seconds':round(elapsed,1),'runtime':current,'bytes':size};r['poll'].append(row)
  if current!=status:recovery=True
  if len(r['poll'])%5==1:print(row,flush=True)
  if current.startswith('waiting-camera:'):
   pid=current.split(':')[1]
   if pid not in opened:
    ui.root('am force-stop com.android.camera; am start -n com.android.camera/.Camera');opened.add(pid)
  if current=='waiting-unlock':ui.root('input keyevent 224; wm dismiss-keyguard')
  if recovery and current.startswith('ready:') and current.endswith(':0.389'):
   r['recoveredReady']=current;break
  if not recovery and elapsed>30:
   ui.root('am start -n com.android.camera/.Camera');r['reopenedWithoutProviderRestart']=True;break
  time.sleep(2)
 r['runtimeAfter']=ui.root('cat /data/adb/leica-camera-runtime/status').strip()
 local=O/r['photo'];sp.run(ui.A+['pull',remote,str(local)],check=True,capture_output=True)
 q=sp.run([sys.executable,str(D.parent/'legend-bokeh381-20261103/tests/validate_portrait381.py'),str(local),style,str(O/'validated.json')],capture_output=True,text=True)
 r['validatorExit']=q.returncode;r['validatorOutput']=q.stdout+q.stderr
 r['status']='PASS_HOME_FINAL_PHOTO_PROVIDER_STABLE' if q.returncode==0 and r['runtimeAfter']==status and not recovery else 'FAIL_HOME_FINAL_OR_PROVIDER'
 assert r['status']=='PASS_HOME_FINAL_PHOTO_PROVIDER_STABLE',r['status']
finally:
 p.terminate()
 try:p.wait(timeout=3)
 except sp.TimeoutExpired:p.kill();p.wait()
 f.close();(O/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r,ensure_ascii=False),flush=True)
