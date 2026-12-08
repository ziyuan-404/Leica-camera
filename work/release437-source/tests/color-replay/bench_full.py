import importlib.util, tempfile, subprocess, time, json
from pathlib import Path
p=Path('work/enhancement-color432-20261113/host-replay/run_replay.py')
s=importlib.util.spec_from_file_location('rp',p); rp=importlib.util.module_from_spec(s); s.loader.exec_module(rp)
a,b,*_=rp.source_and_result(rp.original_bytes('181833'),rp.original_bytes('182054'),'result')
base=Path('work/tele-adaptive435-20261114').resolve(); rows={}
with tempfile.TemporaryDirectory(prefix='tele435-bench-') as t:
 root=Path(t); (root/'a').write_bytes(a.tobytes()); (root/'b').write_bytes(b.tobytes())
 for label in ('baseline','candidate'):
  classes=base/('baseline-classes' if label=='baseline' else 'classes')
  command=['/usr/bin/time','-l',str(rp.JDK/'java'),'-Xmx1g','-XX:MaxDirectMemorySize=512m','-cp',str(classes),'com.kobbin.leicaflavor.Replay',str(root/'a'),str(a.width),str(a.height),str(root/'b'),str(b.width),str(b.height),'3','measured',str(root/'out')]
  start=time.monotonic();r=subprocess.run(command,capture_output=True,text=True,check=True)
  rows[label]={'elapsed':round(time.monotonic()-start,3),'stdout':r.stdout,'time':r.stderr}
  print(label, rows[label], flush=True)
(base/'bench-full.json').write_text(json.dumps(rows,indent=2)+'\n')
