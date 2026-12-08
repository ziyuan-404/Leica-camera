from pathlib import Path
import hashlib,importlib.util,json,shutil,stat,zipfile
D=Path(__file__).resolve().parent; R=D.parent.parent; M=D/'candidate/module'; Z=R/'zip/Leica-camera-0.394-build394-M10R-ASD-Color-Experimental-KernelSU.zip'
spec=importlib.util.spec_from_file_location('assemble307',R/'work/history306-20261025/assemble_307.py'); h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
def sha(p):
 x=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):x.update(b)
 return x.hexdigest()
r=json.loads((D/'module-receipt394.json').read_text());rows=h.module_rows(M)
assert r['status']=='PASS_HOST_M10R_ASD_EXPERIMENTAL_MODULE' and r['candidateTreeSHA256']==h.tree_hash(rows)
assert not Z.exists();Z.parent.mkdir(exist_ok=True)
h.verify_runtime_signature(M);h.verify_controls(M)
for name in ('install.sha256','runtime.sha256','payload.sha256'):h.verify_index(M,name)
with zipfile.ZipFile(Z,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
 for row in rows:
  p=M/row['path'];assert p.is_file() and not p.is_symlink() and sha(p)==row['sha256']
  info=zipfile.ZipInfo(row['path'],(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=(stat.S_IMODE(p.stat().st_mode)|stat.S_IFREG)<<16
  with p.open('rb') as src,z.open(info,'w',force_zip64=True) as dst:shutil.copyfileobj(src,dst,4*1024*1024)
with zipfile.ZipFile(Z) as z:
 assert [x.filename for x in z.infolist()]==[x['path'] for x in rows]
 for info,row in zip(z.infolist(),rows):
  assert info.file_size==row['size'] and stat.S_IMODE(info.external_attr>>16)==stat.S_IMODE((M/row['path']).stat().st_mode)
  digest=hashlib.sha256()
  with z.open(info) as f:
   for b in iter(lambda:f.read(4*1024*1024),b''):digest.update(b)
  assert digest.hexdigest()==row['sha256']
assert h.tree_hash(h.module_rows(M))==r['candidateTreeSHA256']
out={'status':'PASS_M10R_ASD_EXPERIMENTAL_ZIP','zip':str(Z),'sha256':sha(Z),'bytes':Z.stat().st_size,'entries':len(rows),'version':394,'moduleTree':r['candidateTreeSHA256'],'warnings':['M10R source ASD snapshot route host tested only','Green-magenta/exposure requires physical photo verification','75mm bokeh crash remains unresolved','No target phone testing'],'phoneVerifiedComplete':False}
(D/'package-receipt394.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False),flush=True)
