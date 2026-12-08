from pathlib import Path
import hashlib,importlib.util,json,os,shutil
D=Path(__file__).resolve().parent; R=D.parent.parent; BASE=R/'work/remote-multidevice391-20261104/candidate/module'; M=D/'candidate/module'
s=importlib.util.spec_from_file_location('assembly307',R/'work/history306-20261025/assemble_307.py');h=importlib.util.module_from_spec(s);s.loader.exec_module(h);f=h.finalizer
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 apk=json.loads((D/'apk-candidate-receipt-392.json').read_text()); baseline=json.loads((R/'work/remote-multidevice391-20261104/module-receipt391.json').read_text())
 assert h.tree_hash(h.module_rows(BASE))==baseline['candidateTreeSHA256']=='a8ed853195b04ec8ca8a2f5685b683baa69b9198608944600326a164f4fbb1d1'
 assert apk['status']=='PASS_HOST_APK_DIAGNOSTIC_ONLY' and apk['versionCode']==392 and apk['versionName']=='0.392'
 assert set(apk['sourceChangesFrom391'])=={'BokehStreamDiagnostics.java','LegendBokehControl.java','LeicaFlavor.java'}
 assert apk['apkSHA256']==sha(Path(apk['apk']))
 assert apk['apkVerification']['label']==apk['apkVerification']['launcherLabel']=='Leica camera'
 assert apk['apkVerification']['certificateSHA256']=='f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5'
 assert not M.exists();before=h.file_hashes(BASE);shutil.copytree(BASE,M,copy_function=os.link)
 old='Leica-camera-0.391-build391.apk';new='Leica-camera-0.392-build392.apk';(M/old).unlink();os.link(apk['apk'],M/new)
 for name in ('customize.sh','service.sh'):
  text=(M/name).read_text();assert '0.391' in text
  text=text.replace('0.391','0.392').replace('build391','build392');f.atomic_write(M/name,text.encode())
 props=f.parse_props(M/'module.prop');props.update(version='0.392',versionCode='392',description='虚化会话诊断版：仅补日志，75mm闪退、旧固件M10R和过曝尚未修复。')
 f.atomic_write(M/'module.prop',('\n'.join(k+'='+v for k,v in props.items())+'\n').encode())
 f.atomic_write(M/'README.md',('# Leica camera 0.392 虚化诊断版\n\n本版基于391，仅增加虚化会话配置诊断，并保留相机进程虚化控制日志，不含成像或兼容性修复。小米17 OS4.0.5.0的75mm虚化仍会闪退、M10R仍未开放；17 Pro Max过曝原因待日志确认。请避免重复使用75mm。\n').encode())
 rows=json.loads((M/'source-scripts.json').read_text());rows.append({'name':'bokeh-session-read-only-diagnostics','versionCode':392,'apkSHA256':apk['apkSHA256'],'phoneVerified':False});f.atomic_write(M/'source-scripts.json',(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
 f.write_controls(M,lite=False);f.seal(M);h.verify_runtime_signature(M);h.verify_controls(M)
 for name in ('install.sha256','runtime.sha256','payload.sha256'):h.verify_index(M,name)
 check=f.run(['/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java','-cp',D/'build-output-392/392/classes','com.kobbin.leicaflavor.P','--check',M])
 for name in ('customize.sh','service.sh','session.sh'):f.run(['/bin/sh','-n',M/name])
 after=h.file_hashes(M);changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
 expected={old,new,'.guard-proof','README.md','controls.zip','customize.sh','install.sha256','runtime.sha256','module.prop','service.sh','source-scripts.json'}
 assert changed==expected,(changed-expected,expected-changed)
 assert h.file_hashes(BASE)==before
 assert all(after[p]==v for p,v in before.items() if p.startswith('payload') or p.startswith('profiles/'))
 r={'status':'PASS_HOST_DIAGNOSTIC_MODULE','candidateVersion':392,'baselineVersion':391,'candidateModule':str(M),'candidateTreeSHA256':h.tree_hash(h.module_rows(M)),'changed':sorted(changed),'pCheck':check,'apkSHA256':apk['apkSHA256'],'phoneVerified':False,'issuesFixed':False}
 (D/'module-receipt392.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r['status'],r['candidateTreeSHA256'])
if __name__=='__main__':main()
