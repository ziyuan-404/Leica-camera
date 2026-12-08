#!/usr/bin/env python3
"""Run the module's profile selector against the available unmodified ODM fixtures."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile


TASK = Path(__file__).resolve().parent
WORK = TASK.parent
STOCK = runpy.run_path(str(WORK / 'moment-postcapture-20261111/ota-elf/generate.py'))['STOCK']


def sha(path):
    with Path(path).open('rb') as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
        return digest.hexdigest()


def host_sha256sum(args):
    if args[0] != '-c':
        try:
            print(f'{sha(args[0])}  {args[0]}')
            return 0
        except OSError:
            return 1
    good = True
    for row in Path(args[1]).read_text().splitlines():
        expected, name = row.split(None, 1)
        try:
            match = sha(name) == expected
        except OSError:
            match = False
        print(f'{name}: {"OK" if match else "FAILED"}')
        good = good and match
    return 0 if good else 1


def select(module, name, stock):
    with tempfile.TemporaryDirectory(prefix='series425-stock-') as directory:
        fixture = Path(directory)
        (fixture / 'profiles').symlink_to(module / 'profiles', target_is_directory=True)
        script = '''
. "$SELECTOR"
sha256sum() { "$PYTHON" "$VERIFY" --sha256sum "$@"; }
getprop() { [ "$1" != ro.product.device ] || printf '%s\\n' "$CODENAME"; }
mount() {
  for child in "$STOCK"/*; do ln -s "$child" "$3/" || return 1; done
}
umount() {
  for child in "$1"/*; do [ -L "$child" ] && unlink "$child" || return 1; done
}
camera_abi_supported && [ "$CAMERA_PROFILE" = "$PROFILE" ] && [ "$ABI_REASON" = compatible ]
'''
        result = subprocess.run(['/bin/sh', '-c', script], capture_output=True, text=True,
                                env=dict(os.environ, SELECTOR=str(module / 'platform.sh'), MODDIR=str(fixture),
                                         STOCK=str(stock), PROFILE=name, CODENAME=name.split('-')[0],
                                         PYTHON=sys.executable, VERIFY=str(Path(__file__).resolve())))
        report = (fixture / 'compatibility.log').read_text()
        if result.returncode:
            raise RuntimeError(f'{name}: {result.stderr}\n' + '\n'.join(report.splitlines()[-20:]))
        assert not (fixture / '.stock-odm-view').exists()
        assert 'RESULT: compatible' in report and f'PROFILE: {name}' in report
        counts = {group: len((module / 'profiles' / name / f'stock-{group}.sha256').read_text().splitlines())
                  for group in ('native', 'config')}
        assert sum(counts.values()) == sum(line.endswith(': OK') for line in report.splitlines())
        return {'profile': name, 'firmwareFixture': str(stock), **counts, 'result': 'compatible'}


def verify(module):
    profiles = sorted(p.parent.name for p in (module / 'profiles').glob('*/core.sha256'))
    assert set(profiles) == {*STOCK, 'pandora'}
    cores = [(module / 'profiles' / name / 'core.sha256').read_text().strip() for name in profiles]
    assert len(set(cores)) == 16 and all(re.fullmatch(r'[a-f0-9]{64}', core) for core in cores)

    session = (module / 'session.sh').read_text().splitlines()
    entry = next(line for line in session if line.startswith('case "$PROFILE_DIR"'))
    raw = next(line for line in session if line.startswith('  if [ "$PROFILE_DIR" ='))
    service = (module / 'service.sh').read_text().splitlines()
    harbo = next(line for line in service if line.lstrip().startswith('"$MODDIR/profiles/') and 'return 0;;' in line)
    for name in profiles:
        path = f'"$MODDIR/profiles/{name}"'
        assert path in entry and path in harbo, name
        scripts = module / 'profiles' / name / 'scripts'
        for stage in ('native', 'field', 'awb-loader', 'aec-loader', 'awb-live', 'tele-awb'):
            assert (scripts / (stage + '.js')).is_file(), (name, stage)
        if name != 'pudding':
            assert path in raw and (scripts / 'raw-cfa.js').is_file(), name
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {name: pool.submit(select, module, name, WORK / location) for name, location in STOCK.items()}
        rows = [futures[name].result() for name in sorted(futures)]
    (TASK / 'stock-matrix-425.json').write_text(json.dumps(rows, indent=2) + '\n')
    print(f'PASS production selector: {len(rows)} full stock views; 16 unique profiles and launch gates', flush=True)


if __name__ == '__main__':
    if sys.argv[1] == '--sha256sum':
        sys.exit(host_sha256sum(sys.argv[2:]))
    verify(Path(sys.argv[1]).resolve())
