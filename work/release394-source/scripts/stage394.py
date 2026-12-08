from pathlib import Path
import hashlib,importlib.util,json,os,shutil
D=Path(__file__).resolve().parent;R=D.parent.parent;BASE=R/'work/pudding4050-393-20261104/candidate/module';M=D/'candidate/module'
s=importlib.util.spec_from_file_location('assembly307',R/'work/history306-20261025/assemble_307.py');h=importlib.util.module_from_spec(s);s.loader.exec_module(h);f=h.finalizer
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 apk=json.loads((D/'apk-candidate-receipt-394.json').read_text()); baseline=json.loads((R/'work/pudding4050-393-20261104/module-receipt393.json').read_text()); native=json.loads((D/'route-receipt394.json').read_text()); contract=json.loads((D/'firmware-contract394.json').read_text())
 assert h.tree_hash(h.module_rows(BASE))==baseline['candidateTreeSHA256']=='a955766a776030de19dbaf33721642bc07058aca0f5b7881bf899e265397e6fd'
 assert apk['status']=='PASS_HOST_APK_VERSION_ONLY_394' and apk['versionCode']==394 and apk['versionName']=='0.394' and apk['sourceChangesFrom393']==[]
 assert apk['apkSHA256']==sha(Path(apk['apk'])) and native['status']=='OFFLINE_CANDIDATE' and contract['status']=='PASS_STATIC_ELF_GUARDS'
 assert apk['apkVerification']['label']==apk['apkVerification']['launcherLabel']=='Leica camera'
 assert apk['apkVerification']['certificateSHA256']=='f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
 assert not M.exists();before=h.file_hashes(BASE);shutil.copytree(BASE,M,copy_function=os.link);paths=[]
 assert {r['profile'] for r in native['rows']}=={'pudding-os4050','pudding-os4060','popsicle-os4060','myron-os4060'}
 for row in native['rows']:
  rel='profiles/'+row['profile']+'/scripts/awb-live.js';p=D/rel
  assert sha(BASE/rel)==row['inputSHA256'] and sha(p)==row['outputSHA256'];f.atomic_write(M/rel,p.read_bytes());paths.append(rel)
 old='Leica-camera-0.393-build393.apk';new='Leica-camera-0.394-build394.apk';(M/old).unlink();os.link(apk['apk'],M/new)
 for name in ('customize.sh','service.sh'):
  text=(M/name).read_text();assert '0.393' in text
  text=text.replace('0.393','0.394').replace('build393','build394');f.atomic_write(M/name,text.encode())
 props=f.parse_props(M/'module.prop');props.update(version='0.394',versionCode='394',description='M10R 绿紫成片原厂ASD快门路由实验修复；需实机验证。')
 f.atomic_write(M/'module.prop',('\n'.join(k+'='+v for k,v in props.items())+'\n').encode())
 f.atomic_write(M/'README.md',('# Leica camera 0.394 M10R 绿紫成片实验版\n\n小米17、小米17 Pro Max和K90 Pro Max的M10R沿用各机型已守卫的原厂ASD快门决策路径。此候选仅离线验证，尚无目标机新拍验收；不能保证绿紫或过曝已解决。小米17 75mm虚化闪退仍待排查，虚化二次增强未验。\n').encode())
 rows=json.loads((M/'source-scripts.json').read_text());rows.append({'name':'m10r-source-asd-snapshot-394','versionCode':394,'apkSHA256':apk['apkSHA256'],'phoneVerified':False});f.atomic_write(M/'source-scripts.json',(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
 f.write_controls(M,lite=False);f.seal(M);h.verify_runtime_signature(M);h.verify_controls(M)
 for name in ('install.sha256','runtime.sha256','payload.sha256'):h.verify_index(M,name)
 check=f.run(['/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java','-cp',D/'build-output-394/394/classes','com.kobbin.leicaflavor.P','--check',M])
 for name in ('customize.sh','service.sh','session.sh'):f.run(['/bin/sh','-n',M/name])
 after=h.file_hashes(M);changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
 expected=set(paths)|{old,new,'.guard-proof','README.md','controls.zip','customize.sh','install.sha256','runtime.sha256','module.prop','service.sh','source-scripts.json'}
 assert changed==expected,(changed-expected,expected-changed)
 assert h.file_hashes(BASE)==before
 assert all(after[p]==v for p,v in before.items() if (p.startswith('payload') or p.startswith('profiles/')) and p not in paths)
 r={'status':'PASS_HOST_M10R_ASD_EXPERIMENTAL_MODULE','candidateVersion':394,'baselineVersion':393,'candidateModule':str(M),'candidateTreeSHA256':h.tree_hash(h.module_rows(M)),'changed':sorted(changed),'pCheck':check,'apkSHA256':apk['apkSHA256'],'phoneVerified':False,'colorResolvedOnDevice':False,'bokeh75CrashFixed':False}
 (D/'module-receipt394.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r['status'],r['candidateTreeSHA256'])
if __name__=='__main__':main()
