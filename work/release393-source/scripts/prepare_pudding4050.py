#!/usr/bin/env python3
"""Offline 4050 target adaptation, preserving its own guarded native offsets."""
import hashlib, importlib.util, json, tarfile
from pathlib import Path
R=Path('/Volumes/d/18pm_camera'); D=Path(__file__).resolve().parent
BASE=R/'work/remote-multidevice391-20261104/candidate/module/profiles/pudding-os4050'
P406=R/'work/remote-multidevice391-20261104/candidate/module/profiles/pudding-os4060'
STOCK=R/'work/os4050-20261023/pudding'
OUT=D/'pudding4050-offline'
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r1=load('feature_r1',R/'work/four4060-m10r-bokeh-open-20261103/prepare_feature_native.py')
r2=load('feature_r2',R/'work/four4060-m10r-bokeh-open-20261103/prepare_feature_integration_r2.py')
def main():
 assert not OUT.exists(), 'refuse overwriting candidate'
 source=(BASE/'scripts/native.js').read_text(); p=r2.PANDORA_NATIVE.read_text(); fixed=(P406/'scripts/native.js').read_text()
 native=r1.transform(source,p)
 broken=r1.AIO_HOOK.strip()
 assert native.rstrip().endswith(broken)
 native=native.rstrip()[:-len(broken)].rstrip()+'\n'
 thunk=r2.extract(p,'const privateFactoryThunkWords=[','const privateFactoryLegendAggregateSpec={','thunk')
 projection=r2.extract(p,'function privateFactoryInstallMileicaProjection(m){','function privateFactoryGuard(m,spec){','projection')
 mileica=(thunk+'\n'+projection).replace('if(!M10R_NATIVE_ENABLE)return;','if(!m10rBokehPolicy.enabled)return;',1)
 exif=r2.extract(fixed,'// BEGIN LEGEND_SHARED_EXIF_380','// END LEGEND_SHARED_EXIF_380','exif')+'// END LEGEND_SHARED_EXIF_380'
 native=r2.integrate_target(native,mileica,exif)
 aio=r2.extract(fixed,'// Exact Nezha .28 source-AIO adapter.','rpc.exports={load(){const values=trialLoads.map(load=>load());','fixed 391 AIO loader')
 anchor='rpc.exports={load(){const values=trialLoads.map(load=>load());'
 native=r2.once(native,anchor,aio+anchor,'AIO trial loader in correct closure')
 assert '0x144bd0' in native and 'cb9cfcf815e5f986f7e27b2261edcf27' in native
 assert '0xfd2f0' not in native and 'MiAlgoAllInOnePlugin' not in aio
 expected={'legendbokehsnapshot.json':'715c3d87186432fb520cbd4966e16213ac86ca7458e4b562424aa5eb5e7170c2','monopanbokehsnapshot.json':'bc78137cd72209456d2d2397230ddf170ebf66997e2928dfdfcbc36d0a76cd7a'}
 source_plugins=r2.source_plugin_spec(p)
 wanted={row['path'].lstrip('/') for row in source_plugins.values()}
 with tarfile.open(R/'work/series4060-build382-20261103/candidate/module/payload.tar','r:*') as tar:
  members={m.name:tar.extractfile(m).read() for m in tar if m.isfile() and m.name in wanted}
 graph_audit=[r2.validate_graph(P406/name,STOCK,expected[name],source_plugins,members,STOCK) for name in expected]
 OUT.mkdir(); (OUT/'native.js').write_text(native)
 for name in expected:(OUT/name).write_bytes((P406/name).read_bytes())
 receipt={'status':'OFFLINE_CANDIDATE_NOT_DEPLOYED','profile':'pudding-os4050','inputNativeSha256':sha(BASE/'scripts/native.js'),'outputNativeSha256':sha(OUT/'native.js'),'targetEngineBuildId':'cb9cfcf815e5f986f7e27b2261edcf27','targetSelectVA':'0x144bd0','graphs':graph_audit,'warnings':['no 4050 target device test','75mm crash not fixed','EXIF vendor ELF identity not verified for 4050','AEC and physical image output unverified']}
 (OUT/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(receipt['status'],receipt['outputNativeSha256'], 'graphs',len(graph_audit))
if __name__=='__main__':main()
