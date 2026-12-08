from pathlib import Path
import sys,time,json,subprocess as sp,shlex,hashlib,contextlib,io
from PIL import Image
D=Path(__file__).resolve().parent;style=sys.argv[1] if len(sys.argv)>1 else 'M9';assert style in ('M3','M9','M10R');O=D/('phone-tests/serial35-v389-diagnostic-'+style);O.mkdir(exist_ok=False);sys.path.insert(0,str(D.parent/'m10r-awb326-20261101'));import ui;ui.D=O
r={'version':389,'style':style,'focal':35,'aperture':'unchanged OEM default; verify actual capture metadata','photos':[],'scope':'two serial shots in the same session, no Home/mode/aperture changes between shots','cloudSubmitted':False};procs=[];logs=[]
def dump(tag):
 with contextlib.redirect_stdout(io.StringIO()):return ui.dump(tag)
def files():return set(ui.root("find /sdcard/DCIM/Camera -maxdepth 1 -type f -name '*.jpg'").splitlines())
try:
 r['selectionEvidence']=(D/('phone-tests/select389-'+style+'-repeat.log')).read_text().strip();r['selectionAlreadyApplied']=True
 r['runtimeBefore']=ui.root('cat /data/adb/leica-camera-runtime/status').strip();assert r['runtimeBefore'].endswith(':0.389')
 for k,name in [('app','com.android.camera'),('hal','vendor.qti.camera.provider-service_64')]:
  pid=ui.root('pidof '+name).strip();r[k+'Pid']=pid;f=(O/(k+'.log')).open('w');logs.append(f);procs.append(sp.Popen(ui.A+['logcat','--pid='+pid,'-T','1','-v','epoch'],stdout=f,stderr=sp.DEVNULL))
 for i in (1,2):
  ns=dump('before'+str(i));assert any(n.get('content-desc')=='虚化已开启，35mm' for n in ns);before=files();tap=ui.root('date +%s.%N').strip();ui.tap(next(n for n in ns if n.get('resource-id')=='com.android.camera:id/shutter_button'))
  row={'index':i,'tapEpoch':tap,'final':False};r['photos'].append(row);remote=None;last=None;stable=0;end=time.monotonic()+40
  while time.monotonic()<end:
   new=files()-before
   if new:
    assert len(new)==1;remote=next(iter(new));size=ui.root('stat -c %s '+shlex.quote(remote)).strip();stable=stable+1 if size==last else 0;last=size
    if int(size)>1000000 and int(size)!=16777216 and stable>=1:break
   time.sleep(1)
  assert remote is not None,'No new JPEG path'
  p=O/Path(remote).name;sp.run(ui.A+['pull',remote,str(p)],capture_output=True,check=True)
  with Image.open(p) as im:im.load();dims=im.size;meta=str(im.getexif().get(39321,''));im.thumbnail((1000,1000));im.save(O/('preview'+str(i)+'.jpg'))
  row.update(photo=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),dimensions=dims,smallPicture='"smallPicture":true' in meta)
  if min(dims)<3000 or row['smallPicture']:
   row['status']='FOREGROUND_SMALL_PLACEHOLDER_REQUIRES_HOME_REPLAY';r['status']=row['status'];raise RuntimeError(row['status'])
  q=sp.run([sys.executable,str(D.parent/'legend-bokeh381-20261103/tests/validate_portrait381.py'),str(p),style,str(O/('validated'+str(i)+'.json'))],capture_output=True,text=True);row['validatorExit']=q.returncode;row['validatorOutput']=q.stdout+q.stderr
  row.update(final=q.returncode==0,status='PASS_COMPLETE_LOCAL_'+style if q.returncode==0 else 'FAIL_ATTACHMENT_VALIDATION');(O/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(row,ensure_ascii=False),flush=True);time.sleep(3)
 r['runtimeAfter']=ui.root('cat /data/adb/leica-camera-runtime/status').strip();assert r['runtimeAfter']==r['runtimeBefore'];r['status']='PASS_TWO_SERIAL_FULL_'+style+'_PHOTOS' if all(p['final'] for p in r['photos']) else 'FAIL_SERIAL_ATTACHMENT_VALIDATION'
finally:
 for p in procs:
  p.terminate()
  try:p.wait(timeout=3)
  except sp.TimeoutExpired:p.kill();p.wait()
 for f in logs:f.close()
 (O/'service-final.log').write_text(ui.root('cat /data/adb/leica-camera-runtime/service.log'));r['runtimeFinally']=ui.root('cat /data/adb/leica-camera-runtime/status').strip();(O/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r,ensure_ascii=False),flush=True)
