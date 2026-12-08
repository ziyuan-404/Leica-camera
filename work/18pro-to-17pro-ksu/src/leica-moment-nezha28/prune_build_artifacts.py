#!/usr/bin/env python3
"""Keep two verified deliveries and text evidence; never prune canonical build inputs."""
import argparse
import json
import re
from pathlib import Path

project = Path(__file__).resolve().parents[4]
base = project / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261010'
parser = argparse.ArgumentParser()
parser.add_argument('--keep', nargs=2, type=int, required=True)
parser.add_argument('--apply', action='store_true')
args = parser.parse_args()
keep = set(args.keep)
# 110 is the immutable complete payload/template used by the builder.
# 114/122 retain their small source-script indexes and JS, like all other builds.
protected = {'110'}
text = {'.md', '.log', '.txt', '.json', '.csv', '.sha256', '.js', '.sh', '.java', '.py', '.xml'}
removed = []
for folder in sorted(base.glob('ksu[0-9]*')):
    if not re.fullmatch(r'ksu[0-9]+', folder.name):
        continue
    version = folder.name[3:]
    if version in protected or int(version) in keep:
        continue
    for file in folder.rglob('*'):
        if file.is_symlink() or not file.is_file() or file.suffix.lower() in text:
            continue
        size = file.stat().st_size
        if size < 16 * 1024 * 1024:
            continue
        removed.append({'path': str(file.relative_to(project)), 'bytes': size})
for file in (project / 'zip').glob('Leica-camera-0.*-build*-KernelSU.zip'):
    match = re.fullmatch(r'Leica-camera-0\.(\d+)-build\1-KernelSU.zip', file.name)
    if match and int(match[1]) not in keep:
        removed.append({'path': str(file.relative_to(project)), 'bytes': file.stat().st_size})
report = {'applied': args.apply, 'keptVersions': sorted(keep), 'protectedTemplate': 'ksu110',
          'files': removed, 'bytes': sum(row['bytes'] for row in removed)}
if args.apply:
    for row in removed:
        file = project / row['path']
        assert file.resolve().is_relative_to(project.resolve())
        file.unlink()
    # A delivery and its evidence copy share one inode; never mutate frozen ZIPs.
    for version in keep:
        name = f'Leica-camera-0.{version}-build{version}-KernelSU.zip'
        canonical = base / f'ksu{version}' / name
        delivery = project / 'zip' / name
        if canonical.exists() and delivery.exists() and not canonical.samefile(delivery):
            import hashlib, os
            def sha(path):
                h = hashlib.sha256()
                with path.open('rb') as stream:
                    for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''): h.update(chunk)
                return h.digest()
            assert sha(canonical) == sha(delivery)
            temporary = delivery.with_suffix('.zip.link')
            os.link(canonical, temporary)
            os.replace(temporary, delivery)
    (base / 'artifact-retention-latest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({'applied': args.apply, 'files': len(removed), 'bytes': report['bytes'], 'keep': sorted(keep)}))
