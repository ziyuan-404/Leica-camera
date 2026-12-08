#!/usr/bin/env python3
"""Stage verified Nezha RAW dependencies; load-only probe, never route requests."""
from pathlib import Path
import hashlib
import json
import shutil
from prepare_isolated_v84 import identity

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/system-nezha-99/raw-audit'
PHONE = '/data/vendor/camera/leica-moment-nezha28/raw-original-100'

def main():
    source = ROOT / 'src/nezha28-native/odm/lib64'
    rows = []
    for name in ['libcom.xiaomi.debug.so','com.xiaomi.camdfx.so','libcom.xiaomi.cam.miexifmgr.so','libmialgo_utils.so', 'libmi_mfnr_raw.so', 'libmialgo_rawembedder.so',
                 'libmialgo_ainr_jdd.so', 'libmialgo_ainr_ll.so', 'libmialgo_aisp.so', 'liblegendmsg.so', 'libaispalgoprocessor.so',
                 'camera/plugins/com.xiaomi.plugin.jpegrAggr.so',
                 'camera/dynamicplugins/com.xiaomi.plugin.mialgoallinone.so']:
        p = source / name
        _, row, _, _, _ = identity(p)
        row.update(file=p.name, source=str(p), path=PHONE+'/'+p.name)
        dest=OUT/'staged'/p.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p,dest)
        assert hashlib.sha256(dest.read_bytes()).hexdigest()==row['sha256']
        rows.append(row)
    assert rows[-1]['sha256']=='0ccb5e69345ff4428f99212ee366d27cf95c297696da8b069363888539d5939e'
    base=(OUT.parent/'nezha-algoup-trial.js').read_text()
    # Reuse the existing guarded isolated loader. No provider registration or factory arm.
    loader=base.split("\nprivateFactoryLoad();const sdk=",1)[0]
    first=loader.splitlines()[1]
    spec=json.loads(first.removeprefix('const isolatedFactorySpec=').removesuffix(';'))
    spec['groups']=[dict(name='raw_original_100',directory=PHONE,files=rows)]
    loader=loader.replace(first,'const isolatedFactorySpec='+json.dumps(spec)+';')
    old="'libSNPE.so'];"
    assert loader.count(old)==1
    loader=loader.replace(old,"'libSNPE.so','libion.so','libdmabufheap.so','libprotobuf-cpp-lite-21.12.so','libprotobuf-cpp-full-21.12.so','libmetatagwrapper.so','libjpeg.so','libexif.so','libimage_io.so','libultrahdr.so','libcrypto.so','libssl.so','libcom.xiaomi.threadpool.so','libabnormal_img_dectect.so','libcamera.xiaomi.catchlog.so'];")
    loader+='\n})();\n'
    assert 'privateFactoryLoad();' not in loader and 'globalThis.isolatedFactoryRpc.arm()' not in loader
    assert all('canonical' not in r for r in rows)
    (OUT/'load-only.js').write_text(loader)
    (OUT/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
    print(json.dumps(dict(files=len(rows),bytes=sum(Path(r['source']).stat().st_size for r in rows),routes=False,output=str(OUT))))

if __name__=='__main__':main()
