#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
expected=set()
for row in manifest['files']:
    path=root/row['destination']; expected.add(row['destination'])
    assert path.is_file() and path.stat().st_size==row['bytes'], row['destination']
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    assert h.hexdigest()==row['sha256'],row['destination']
actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name not in {'SOURCE_MANIFEST.json','EXCLUDED_ASSETS.json'}}
assert expected==actual,(sorted(expected-actual),sorted(actual-expected))
assert not any(x.endswith(('.apk','.tar','.zip','.so','.minn','.jks','.keystore')) or x.endswith('/.guard-proof') for x in actual)
assert len({x.split('/')[2] for x in actual if x.startswith('module-source/profiles/') and len(x.split('/'))>3})==16
print('PASS 0.437 source snapshot: files, hashes, 16 profiles, excluded artifacts')
