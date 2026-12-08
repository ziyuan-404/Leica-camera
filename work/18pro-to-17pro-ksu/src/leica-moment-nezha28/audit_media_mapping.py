#!/usr/bin/env python3
"""Read-only comparison of each executable media-library mapping against disk."""
import argparse, hashlib, json, subprocess
from pathlib import Path
ADB='/Users/kobbin/.local/android-sdk/platform-tools/adb'
LIBS={'/system/lib64/libstagefright.so':'3cadb538ad43680d4aa9b6a4c0750256f4ed6940e7f13d2222c4d8750cf67a7f',
      '/system/lib64/libmedia.so':'ecb2b642abda5dc1045ebb2229a94117798bae83a32d519d525b4b50859c3971'}
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    def root(cmd):return subprocess.check_output([ADB,'-s','16a133e','exec-out','su','-c',cmd],timeout=30)
    originals={path:root('cat '+path) for path in LIBS}
    for path,b in originals.items():assert digest(b)==LIBS[path],path
    rows=[]
    for process in ('zygote64','com.android.camera'):
        pids=root('pidof '+process).decode().split();assert pids,process
        for pid in pids:
            assert pid.isdigit()
            maps=root('cat /proc/'+pid+'/maps').decode();(args.output/(pid+'-maps.txt')).write_text(maps)
            seen=set()
            for line in maps.splitlines():
                f=line.split()
                if len(f)!=6 or f[1]!='r-xp' or f[5] not in LIBS:continue
                start,end=(int(x,16) for x in f[0].split('-'));offset=int(f[2],16);size=end-start
                assert start%4096==size%4096==0 and 0<size<16*1024*1024
                actual=root(f'dd if=/proc/{pid}/mem bs=4096 skip={start//4096} count={size//4096} 2>/dev/null')
                expected=originals[f[5]][offset:offset+size];assert len(actual)==len(expected)==size
                same=actual==expected;seen.add(f[5])
                name=f'{pid}-{Path(f[5]).name}-{offset:x}.bin';(args.output/name).write_bytes(actual)
                rows.append(dict(process=process,pid=int(pid),library=f[5],offset=offset,bytes=size,
                    actualSha256=digest(actual),originalSha256=digest(expected),identical=same,
                    zymbioteMarker=b'/frida-zymbiote-' in actual))
            assert seen==set(LIBS),(process,seen)
    report=dict(allExecutableBytesOriginal=all(r['identical'] for r in rows),mappings=rows)
    (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
    assert report['allExecutableBytesOriginal'],'Media executable mapping differs from original'
if __name__=='__main__':main()
