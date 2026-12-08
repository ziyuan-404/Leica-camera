#!/usr/bin/env python3
"""Stage a signed OTA trial delta, preserving the phone-tested 209 profiles exactly."""
import hashlib
import json
import os
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path
from build_series_profiles import attach, E

SRC = Path(__file__).resolve().parent
PROJECT = SRC.parents[3]
BASE = E/'leica-moment-nezha28/resume-20261010'


def main():
    report = json.loads((E/'leica-moment-nezha28/resume-20261008/lsposed/build-state.json').read_text())
    version = report['versionCode']
    assert version > 209
    old = BASE/'ksu209/module'
    preserved = {str(path.relative_to(old)): hashlib.sha256(path.read_bytes()).hexdigest()
                 for directory in ('profiles','scripts') for path in (old/directory).rglob('*') if path.is_file()}
    out = BASE/f'ksu{version}/module'
    assert not out.exists(), 'Never overwrite a frozen candidate'
    out.mkdir(parents=True)
    for path in old.rglob('*'):
        if path.is_file():
            target = out/path.relative_to(old)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(path, target)

    def write(name, data):
        path = out/name
        path.unlink(missing_ok=True)
        path.write_bytes(data)

    apk = f'Leica-camera-0.{version}-build{version}.apk'
    (out/'Leica-camera-0.209-build209.apk').unlink()
    assert hashlib.sha256(Path(report['apk']).read_bytes()).hexdigest() == report['sha256']
    write(apk, Path(report['apk']).read_bytes())
    write('module.prop', re.sub(rb'version=0\.\d+', f'version=0.{version}'.encode(),
        re.sub(rb'versionCode=\d+', f'versionCode={version}'.encode(), (old/'module.prop').read_bytes())))
    write('session.sh', (SRC/'ksu_session.sh').read_bytes())
    write('service.sh', re.sub(rb'ready:\$target:0\.\d+', f'ready:$target:0.{version}'.encode(), (old/'service.sh').read_bytes()))
    for name in ('customize.sh', 'README.md'):
        text = (old/name).read_text()
        text = re.sub(r'0\.20[89]', f'0.{version}', text)
        text = re.sub(r'build20[89]', f'build{version}', text)
        write(name, text.encode())
    attach(out, only_new=True)
    # An added profile cannot silently rewrite any existing phone-tested payload.
    for name, expected in preserved.items():
        for directory in (old, out):
            assert hashlib.sha256((directory/name).read_bytes()).hexdigest() == expected, directory/name
    write('controls.zip', b'')
    with zipfile.ZipFile(out/'controls.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(out.glob('*.sh')):
            archive.write(path, path.name)

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    write('install.sha256', ''.join(digest(out/name)+'  '+name+'\n' for name in ('customize.sh','README.md')).encode())
    excluded = {'runtime.sha256','install.sha256','README.md','payload.tar','payload.sha256','.guard-proof'}
    names = sorted(str(path.relative_to(out)) for path in out.rglob('*') if path.is_file() and path.name not in excluded)
    write('runtime.sha256', ''.join(digest(out/name)+'  '+name+'\n' for name in names).encode())
    proof = out.parent/'.guard-input'
    proof.write_bytes(b'LCIDX1\n'+(out/'runtime.sha256').read_bytes())
    (out/'.guard-proof').unlink()
    subprocess.run(['openssl','dgst','-sha256','-sign',str(PROJECT/'sh/.leica-signing/private.pem'),'-out',str(out/'.guard-proof'),str(proof)],check=True)
    subprocess.run(['openssl','dgst','-sha256','-verify',str(PROJECT/'sh/.leica-signing/public.der'),'-keyform','DER','-signature',str(out/'.guard-proof'),str(proof)],check=True)
    proof.unlink()
    changed = [name for name in names+['runtime.sha256','.guard-proof','install.sha256','README.md']
               if not (old/name).exists() or (out/name).read_bytes() != (old/name).read_bytes()]
    evidence = PROJECT/'work/series-os4020-20261015'
    with tarfile.open(evidence/f'candidate{version}-delta.tar','w') as archive:
        for name in changed:
            archive.add(out/name, arcname=name)
    (evidence/f'candidate{version}-delta.json').write_text(json.dumps(dict(version=version,changed=changed,
        preservedExistingProfiles=True,preservedCommonScripts=True,runtimeFiles=len(names),
        preservedSHA256=preserved, remove=['Leica-camera-0.209-build209.apk'],
        newDevicesTested=False,releaseReady=False),indent=2)+'\n')
    print('PASS signed candidate', version, 'runtime files', len(names), 'existing profiles/common scripts unchanged; no flashable ZIP')


if __name__ == '__main__':
    main()
