"""Exercise full/supplement manifests and cleanup without mounting or root."""
import os,subprocess,tempfile,tarfile
from pathlib import Path
src=Path(__file__).with_name('collect_camera_compatibility.sh').read_text()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);factory=root/'factory';tools=root/'bin';tools.mkdir();(root/'Download').mkdir()
    for name in ['lib64/libmialgoengine_custom.so','lib64/libcom.xiaomi.pluginutils.so','lib64/camera/sample.so','etc/camera/sample.bin']:
        p=factory/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'factory fixture')
    for name,body in {'sha256sum':'shasum -a 256 "$@"','id':'echo 0','getprop':'echo fixture','mount':'cp -R "$COLLECT_FIXTURE/." "$3/"','umount':'exit 0'}.items():
        p=tools/name;p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o755)
    script=root/'collect.sh';script.write_text(src.replace('/data/local/tmp/',tmp+'/').replace('/sdcard/Download/',tmp+'/Download/'))
    env=dict(os.environ,LC_ALL="C",PATH=str(tools)+':'+os.environ['PATH'],COLLECT_FIXTURE=str(factory))
    for arg in [[],['--supplement']]:
        subprocess.run(['sh',str(script),*arg],env=env,check=True,stdout=subprocess.PIPE)
        archives=list((root/'Download').glob('*.tar.gz'));assert len(archives)==1
        with tarfile.open(archives[0]) as archive:
            names=set(archive.getnames())
            assert 'odm/lib64/libmialgoengine_custom.so' in names
            assert 'odm/lib64/libcom.xiaomi.pluginutils.so' in names
            assert ('odm/etc/camera/sample.bin' in names)==(not arg)
            assert ('odm/lib64/camera/sample.so' in names)==(not arg)
            assert b'lib64/libmetadataHelper.so' in archive.extractfile('report/missing.txt').read()
            assert b'lib64/libcom.xiaomi.pluginutils.so' in archive.extractfile('report/sha256.txt').read()
        archives[0].unlink();assert not list(root.glob('leica-camera-collect.*'))
    assert subprocess.run(['sh',str(script),'bad'],env=env,stdout=subprocess.PIPE).returncode==2
print('PASS full/supplement contents, missing-file report, cleanup, invalid argument')
