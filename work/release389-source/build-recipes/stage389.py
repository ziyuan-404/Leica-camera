"""389 isolated graph-only candidate over frozen 388 four-device module."""
from pathlib import Path
import hashlib,importlib.util,json,os,shutil
D=Path(__file__).resolve().parent;R=D.parent.parent;BASE=D.parent/'series4060-build388-20261104/candidate/module';M=D/'candidate/module'
s=importlib.util.spec_from_file_location('assembly389',R/'work/history306-20261025/assemble_307.py');h=importlib.util.module_from_spec(s);s.loader.exec_module(h);f=h.finalizer
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 graphs=json.loads((D/'graph-receipt389.json').read_text());apk=json.loads((D/'apk-candidate-receipt-389.json').read_text())
 assert h.tree_hash(h.module_rows(BASE))=='721ccecebbe76f9f9f1f915427880d9c225473f3630218916a9b13a9e8999408'
 assert graphs['status']=='PASS_EXACT_MERGE_DEPTH_INTO_OEM_FANOUT' and len(graphs['rows'])==8
 assert apk['status']=='PASS_HOST_APK_VERSION_ONLY' and apk['sourceChangesFrom388']==[] and apk['versionCode']==389 and apk['versionName']=='0.389'
 assert apk['apkSHA256']==sha(Path(apk['apk']))
 assert apk['apkVerification']['label']==apk['apkVerification']['launcherLabel']=='Leica camera'
 assert apk['apkVerification']['certificateSHA256']=='f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
 assert not M.exists();before=h.file_hashes(BASE);shutil.copytree(BASE,M,copy_function=os.link)
 paths=set();hashes={}
 for row in graphs['rows']:
  rel=Path('profiles')/row['profile']/row['name'];p=D/'graph-candidate'/row['profile']/row['name']
  assert sha(BASE/rel)==row['inputSHA256'] and sha(p)==row['outputSHA256'];paths.add(str(rel));hashes[row['inputSHA256']]=row['outputSHA256'];f.atomic_write(M/rel,p.read_bytes())
 assert len(paths)==8 and len(hashes)==2
 old='Leica-camera-0.388-build388.apk';new='Leica-camera-0.389-build389.apk';(M/old).unlink();os.link(apk['apk'],M/new)
 for name in ('customize.sh','service.sh'):
  text=(M/name).read_text();assert '0.388' in text
  text=text.replace('0.388','0.389').replace('build388','build389')
  if name=='service.sh':
   for a,b in hashes.items():assert text.count(a)==1;text=text.replace(a,b)
  f.atomic_write(M/name,text.encode())
 props=f.parse_props(M/'module.prop');props.update(version='0.389',versionCode='389',description='四机4060实验候选；复用原厂RAW分流，虚化连续保存待验。')
 f.atomic_write(M/'module.prop',('\n'.join(k+'='+v for k,v in props.items())+'\n').encode())
 f.atomic_write(M/'README.md',('# Leica camera 0.389 四机测试候选\n\n四机OS4060开放M10R/虚化，保留385 OFF变焦修复。去掉额外RAW虚拟节点，景深参考使用原厂分流节点空闲端口。实机连续拍摄待验。其他三机仅离线实验适配；Pudding AEC对象边界未实证。M10R为M9派生；虚化二次增强延期。\n').encode())
 rows=json.loads((M/'source-scripts.json').read_text());rows.append({'name':'four4060-389-native-raw-fanout','versionCode':389,'apkSHA256':apk['apkSHA256'],'graphReceiptSHA256':sha(D/'graph-receipt389.json'),'phoneVerified':False});f.atomic_write(M/'source-scripts.json',(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
 f.write_controls(M,lite=False);f.seal(M);h.verify_runtime_signature(M);h.verify_controls(M)
 for name in ('install.sha256','runtime.sha256','payload.sha256'):h.verify_index(M,name)
 check=f.run(['/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java','-cp',D/'build-output-389/389/classes','com.kobbin.leicaflavor.P','--check',M])
 for name in ('customize.sh','service.sh','session.sh'):f.run(['/bin/sh','-n',M/name])
 after=h.file_hashes(M);changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
 expected=paths|{old,new,'.guard-proof','README.md','controls.zip','customize.sh','install.sha256','runtime.sha256','module.prop','service.sh','source-scripts.json'}
 assert changed==expected,(changed-expected,expected-changed)
 assert h.file_hashes(BASE)==before
 profiles=sorted(p.name for p in (M/'profiles').iterdir() if p.is_dir());assert len(profiles)==16
 assert all(after[p]==v for p,v in before.items() if p.startswith('payload') or p.endswith('/scripts/native.js'))
 r={'status':'PASS_HOST_FOUR4060_389_MODULE','candidateVersion':389,'baselineVersion':388,'candidateModule':str(M),'candidateTreeSHA256':h.tree_hash(h.module_rows(M)),'changed':sorted(changed),'profileCount':16,'pCheck':check,'apkSHA256':apk['apkSHA256'],'phoneVerified':False,'releaseZipBuilt':False}
 (D/'module-receipt389.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r['status'],r['candidateTreeSHA256'])
if __name__=='__main__':main()
