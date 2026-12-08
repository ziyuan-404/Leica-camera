"""391 isolated graph-only candidate over frozen 390 four-device module."""
from pathlib import Path
import hashlib,importlib.util,json,os,shutil
D=Path(__file__).resolve().parent;R=D.parent.parent;BASE=D.parent/'remote-uid390-20261104/candidate/module';M=D/'candidate/module'
s=importlib.util.spec_from_file_location('assembly391',R/'work/history306-20261025/assemble_307.py');h=importlib.util.module_from_spec(s);s.loader.exec_module(h);f=h.finalizer
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 apk=json.loads((D/'apk-candidate-receipt-391.json').read_text())
 assert h.tree_hash(h.module_rows(BASE))=='02e74e6a27735794465ee928fda0e45c71df25e141bc98263a665c8d9a58fd0d'
 assert apk['status']=='PASS_HOST_APK_VERSION_ONLY' and apk['sourceChangesFrom390']==[] and apk['versionCode']==391 and apk['versionName']=='0.391'
 assert apk['apkSHA256']==sha(Path(apk['apk']))
 assert apk['apkVerification']['label']==apk['apkVerification']['launcherLabel']=='Leica camera'
 assert apk['apkVerification']['certificateSHA256']=='f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
 assert not M.exists();before=h.file_hashes(BASE);shutil.copytree(BASE,M,copy_function=os.link)
 paths=set()
 native=json.loads((D/'native-receipt391.json').read_text());assert native['status']=='PASS_NATIVE_HOST_INTEGRATION' and len(native['rows'])==3
 for row in native['rows']:
  rel=Path('profiles')/(row['profile']+'-os4060')/'scripts/native.js';p=D/rel
  assert sha(BASE/rel)==row['inputSHA256'] and sha(p)==row['outputSHA256'];f.atomic_write(M/rel,p.read_bytes());paths.add(str(rel))
 old='Leica-camera-0.390-build390.apk';new='Leica-camera-0.391-build391.apk';(M/old).unlink();os.link(apk['apk'],M/new)
 for name in ('customize.sh','service.sh'):
  text=(M/name).read_text();assert '0.390' in text
  text=text.replace('0.390','0.391').replace('build390','build391')
  f.atomic_write(M/name,text.encode())
 props=f.parse_props(M/'module.prop');props.update(version='0.391',versionCode='391',description='四机4060实验版；修复跨机UID、恢复入口和三机native加载；虚化RAW待修。')
 f.atomic_write(M/'module.prop',('\n'.join(k+'='+v for k,v in props.items())+'\n').encode())
 f.atomic_write(M/'README.md',('# Leica camera 0.391 四机实验版\n\n修复跨机UID和stopped恢复入口，并修复17PM/17/K90PM共享native加载器作用域及源函数名。其他三机尚未实机验证，M9虚化RAW附件缺失仍未修复。\n').encode())
 rows=json.loads((M/'source-scripts.json').read_text());rows.append({'name':'four4060-391-native-loader-scope-fix','versionCode':391,'apkSHA256':apk['apkSHA256'],'phoneVerified':False});f.atomic_write(M/'source-scripts.json',(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
 f.write_controls(M,lite=False);f.seal(M);h.verify_runtime_signature(M);h.verify_controls(M)
 for name in ('install.sha256','runtime.sha256','payload.sha256'):h.verify_index(M,name)
 check=f.run(['/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java','-cp',D/'build-output-391/391/classes','com.kobbin.leicaflavor.P','--check',M])
 for name in ('customize.sh','service.sh','session.sh'):f.run(['/bin/sh','-n',M/name])
 after=h.file_hashes(M);changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
 expected=paths|{old,new,'.guard-proof','README.md','controls.zip','customize.sh','install.sha256','runtime.sha256','module.prop','service.sh','source-scripts.json'}
 assert changed==expected,(changed-expected,expected-changed)
 assert h.file_hashes(BASE)==before
 profiles=sorted(p.name for p in (M/'profiles').iterdir() if p.is_dir());assert len(profiles)==16
 assert all(after[p]==v for p,v in before.items() if p.startswith('payload') or (p.endswith('/scripts/native.js') and p not in paths))
 r={'status':'PASS_HOST_FOUR4060_391_MODULE','candidateVersion':391,'baselineVersion':390,'candidateModule':str(M),'candidateTreeSHA256':h.tree_hash(h.module_rows(M)),'changed':sorted(changed),'profileCount':16,'pCheck':check,'apkSHA256':apk['apkSHA256'],'phoneVerified':False,'releaseZipBuilt':False}
 (D/'module-receipt391.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r['status'],r['candidateTreeSHA256'])
if __name__=='__main__':main()
