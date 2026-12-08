"""Archive only the explicitly selected and phone-verified 304 module."""
from pathlib import Path
import hashlib,importlib.util,json,os,shutil,stat,zipfile
D=Path(__file__).resolve().parent;R=D.parents[1]
spec=importlib.util.spec_from_file_location('finalizer',R/'work/ai-sdsr274-20261022/finalize_candidate_package.py');f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
sel=json.loads((D/'final-selection.json').read_text());M=Path(sel['module']);assert M.is_relative_to(D) and M.is_dir()
assert sel['versionCode']==304 and sel['phoneRuntimeIndexSHA256']==f.sha(M/'runtime.sha256')
assert sel['m9MainFinalVerified'] is True and sel['m9TeleFinalVerified'] is True
assert f.parse_props(M/'module.prop')['versionCode']=='304'
for index in ['runtime.sha256','install.sha256','payload.sha256']:
 for line in (M/index).read_text().splitlines():
  digest,path=line.split(None,1);assert f.sha(M/path.strip())==digest,(index,path)
f.run([f.JAVA,'-cp',D/'build-output-304/304/classes','com.kobbin.leicaflavor.P','--check',M])
name='Leica-camera-0.304-build304-MultiDevice-Color-Test-KernelSU.zip';out=D/'release304'/name;pub=R/'zip'/name
assert not out.exists() and not pub.exists();out.parent.mkdir(parents=True,exist_ok=True)
files=f.tree_files(M);rows={p:f.sha(v) for p,v in sorted(files.items())}
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
 for name,path in sorted(files.items()):
  info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info._compresslevel=3;info.external_attr=(stat.S_IMODE(path.stat().st_mode)|0o100000)<<16
  with path.open('rb') as a,z.open(info,'w',force_zip64=True) as b:shutil.copyfileobj(a,b,4*1024*1024)
with zipfile.ZipFile(out) as z:
 assert z.namelist()==sorted(rows)
 for name in z.namelist():
  h=hashlib.sha256()
  with z.open(name) as inp:
   for block in iter(lambda:inp.read(4*1024*1024),b''):h.update(block)
  assert h.hexdigest()==rows[name],name
assert rows=={p:f.sha(v) for p,v in sorted(f.tree_files(M).items())}
digest=f.sha(out);os.link(out,pub);side=out.with_suffix('.zip.sha256');side.write_text(f'{digest}  {out.name}\n');os.link(side,pub.with_suffix('.zip.sha256'))
receipt=dict(versionCode=304,versionName='0.304',zip=str(pub),zipSHA256=digest,zipBytes=out.stat().st_size,zipMemberCount=len(rows),runtimeIndexSHA256=f.sha(M/'runtime.sha256'),module=str(M),finalSelectionSHA256=f.sha(D/'final-selection.json'),allMembersVerified=True,zipHardlinkedToEvidence=out.samefile(pub),otherDevicesNotPhysicallyVerified=True,puddingGalleryReturnFixed=False)
(D/'304-package-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps(receipt,ensure_ascii=False,indent=2))
