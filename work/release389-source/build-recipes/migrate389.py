from pathlib import Path
import hashlib,json,shutil
R=Path('/Volumes/d/18pm_camera');D=R/'work/series4060-build389-20261104';M=D/'candidate/module';dest=Path('/Volumes/d/m17-camera-port/work/release389-source')
assert not dest.exists();rows=[];excluded=[]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def cp(src,rel):
 assert src.is_file() and not src.is_symlink();target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,target)
 d=sha(src);assert sha(target)==d;rows.append({'path':str(rel),'source':str(src.relative_to(R)),'bytes':src.stat().st_size,'sha256':d})
for p in sorted((D/'app-src').rglob('*')):
 if p.is_file():
  if p.stat().st_size<2_000_000:cp(p,Path('app-src')/p.relative_to(D/'app-src'))
  else:excluded.append({'path':str(Path('app-src')/p.relative_to(D/'app-src')),'bytes':p.stat().st_size,'sha256':sha(p)})
allowed={'.js','.json','.sh','.prop','.md','.txt','.sha256'}
for p in sorted(M.rglob('*')):
 if not p.is_file():continue
 rel=p.relative_to(M)
 if p.suffix in allowed and p.stat().st_size<2_000_000:cp(p,Path('module-source')/rel)
 else:excluded.append({'path':str(rel),'bytes':p.stat().st_size,'sha256':sha(p)})
for name in ['prepare_graph389.py','stage389.py','kit389.py','apply389.py','build_candidate389.py','package_resource_assets389.py','package389_experimental.py','audit389_full.py','serial389.py','home_replay389.py','serial389_diagnostic.py','home_replay389_repeat.py','migrate389.py']:
 p=D/name
 if p.exists():cp(p,Path('build-recipes')/name)
for name in ['module-receipt389.json','apk-candidate-receipt-389.json','graph-receipt389.json','kit-receipt389.json','audit389-full.json','audit389-graph.json','package-receipt389.json']:
 p=D/name
 if p.exists():cp(p,Path('receipts')/name)
for p in [D/'DIAGNOSIS.md',D/'DIAGNOSIS_389_ATTACHMENT.md',R/'PAUSE_0389_QUOTA_20261104.md']:
 cp(p,Path('docs')/p.name)
(dest/'SOURCE_MANIFEST.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n');(dest/'EXCLUDED_MODULE_ASSETS.json').write_text(json.dumps(excluded,ensure_ascii=False,indent=2)+'\n')
(dest/'README389.md').write_text('''# 389 四机实验版源码快照\n\n来自 18pm_camera 冻结 389 候选。包含 App 源码与品牌资源、16 个 profile 的模块文本配置和脚本、构建及安装配方、轻量收据和诊断。源码清单逐项绑定 SHA-256；原厂 APK、算法库、模型、载荷归档、构建输出、照片、私钥与 ZIP 未迁移，故快照不能独立构建；配方引用原工程路径和外部工具、签名材料。\n\nM9 虚化首张和连续第二张均缺 RAW 附件，第二张后台保存本次未崩溃。其他三机仅离线适配，M10R 为 M9 派生；二次增强延期。此为实验版，不能宣称功能完整。详见 docs/PAUSE_0389_QUOTA_20261104.md。\n''')
print(json.dumps({'sourceFiles':len(rows),'excludedAssets':len(excluded),'destination':str(dest)},ensure_ascii=False))
