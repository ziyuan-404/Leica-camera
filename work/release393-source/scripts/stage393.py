from pathlib import Path
import hashlib,importlib.util,json,os,shutil
D=Path(__file__).resolve().parent;R=D.parent.parent;BASE=R/'work/remote17-bokeh75-20261104/candidate/module';M=D/'candidate/module';FEATURE=R/'work/remote17-bokeh75-20261104/pudding4050-offline'
s=importlib.util.spec_from_file_location('assembly307',R/'work/history306-20261025/assemble_307.py');h=importlib.util.module_from_spec(s);s.loader.exec_module(h);f=h.finalizer
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 apk=json.loads((D/'apk-candidate-receipt-393.json').read_text());b=json.loads((BASE.parent.parent/'module-receipt392.json').read_text());feature=json.loads((FEATURE/'receipt.json').read_text())
 assert h.tree_hash(h.module_rows(BASE))==b['candidateTreeSHA256']=='cebf5cf89832d78ebe8e1a6dce4d61abe99d640ec598e20f4718edb444d0dc0e'
 assert apk['status']=='PASS_HOST_APK_PUDDING4050_EXPERIMENTAL' and apk['versionCode']==393 and apk['versionName']=='0.393' and apk['sourceChangesFrom392']==['M10RDeviceSupport.java']
 assert apk['apkSHA256']==sha(Path(apk['apk'])) and sha(FEATURE/'native.js')==feature['outputNativeSha256']
 assert sha(BASE/'profiles/pudding-os4050/scripts/native.js')==feature['inputNativeSha256']
 assert apk['apkVerification']['label']==apk['apkVerification']['launcherLabel']=='Leica camera'
 assert apk['apkVerification']['certificateSHA256']=='f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
 assert not M.exists();before=h.file_hashes(BASE);shutil.copytree(BASE,M,copy_function=os.link)
 paths=[]
 for source,rel in [(FEATURE/'native.js','profiles/pudding-os4050/scripts/native.js'),(FEATURE/'legendbokehsnapshot.json','profiles/pudding-os4050/legendbokehsnapshot.json'),(FEATURE/'monopanbokehsnapshot.json','profiles/pudding-os4050/monopanbokehsnapshot.json')]:
  f.atomic_write(M/rel,source.read_bytes());paths.append(rel)
 old='Leica-camera-0.392-build392.apk';new='Leica-camera-0.393-build393.apk';(M/old).unlink();os.link(apk['apk'],M/new)
 for name in ('customize.sh','service.sh'):
  text=(M/name).read_text();assert '0.392' in text
  text=text.replace('0.392','0.393').replace('build392','build393')
  if name=='service.sh':
   oldtail='|"$MODDIR/profiles/pudding-os4060") ;; *) return 0;; esac'
   newtail='|"$MODDIR/profiles/pudding-os4050"|"$MODDIR/profiles/pudding-os4060") ;; *) return 0;; esac'
   assert text.count(oldtail)==1;text=text.replace(oldtail,newtail,1)
   oldcase='|"$MODDIR/profiles/pudding-os4060")\n      bokeh_legend_sha='
   newcase='|"$MODDIR/profiles/pudding-os4050"|"$MODDIR/profiles/pudding-os4060")\n      bokeh_legend_sha='
   assert text.count(oldcase)==1;text=text.replace(oldcase,newcase,1)
  f.atomic_write(M/name,text.encode())
 props=f.parse_props(M/'module.prop');props.update(version='0.393',versionCode='393',description='小米17 4.0.5.0 M10R/虚化实验适配；75mm崩溃和17PM过曝待诊断。')
 f.atomic_write(M/'module.prop',('\n'.join(k+'='+v for k,v in props.items())+'\n').encode())
 f.atomic_write(M/'README.md',('# Leica camera 0.393 小米17 4.0.5.0 实验版\n\n新增小米17 OS4.0.5.0 M10R/虚化适配，保留 4.0.6.0；仅离线检查，未在目标机上验证。75mm 虚化已知会闪退，17 Pro Max 虚化过曝尚未修复。本版包含虚化配置诊断日志。\n').encode())
 rows=json.loads((M/'source-scripts.json').read_text());rows.append({'name':'pudding4050-m10r-bokeh-experimental','versionCode':393,'apkSHA256':apk['apkSHA256'],'phoneVerified':False});f.atomic_write(M/'source-scripts.json',(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
 f.write_controls(M,lite=False);f.seal(M);h.verify_runtime_signature(M);h.verify_controls(M)
 for name in ('install.sha256','runtime.sha256','payload.sha256'):h.verify_index(M,name)
 check=f.run(['/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java','-cp',D/'build-output-393/393/classes','com.kobbin.leicaflavor.P','--check',M])
 for name in ('customize.sh','service.sh','session.sh'):f.run(['/bin/sh','-n',M/name])
 after=h.file_hashes(M);changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
 expected=set(paths)|{old,new,'.guard-proof','README.md','controls.zip','customize.sh','install.sha256','runtime.sha256','module.prop','service.sh','source-scripts.json'}
 assert changed==expected,(changed-expected,expected-changed)
 assert h.file_hashes(BASE)==before
 assert all(after[p]==v for p,v in before.items() if (p.startswith('payload') or p.startswith('profiles/')) and p not in paths)
 r={'status':'PASS_HOST_PUDDING4050_EXPERIMENTAL_MODULE','candidateVersion':393,'baselineVersion':392,'candidateModule':str(M),'candidateTreeSHA256':h.tree_hash(h.module_rows(M)),'changed':sorted(changed),'pCheck':check,'apkSHA256':apk['apkSHA256'],'phoneVerified':False,'bokeh75CrashFixed':False,'pmOverexposureFixed':False}
 (D/'module-receipt393.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r['status'],r['candidateTreeSHA256'])
if __name__=='__main__':main()
