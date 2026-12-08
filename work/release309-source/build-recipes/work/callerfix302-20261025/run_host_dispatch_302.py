#!/usr/bin/env python3
"""Compile the production selector into a temporary host dispatch regression."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / 'work/callerfix302-20261025'
SOURCE = TASK / 'host_dispatch_302.c'


def main() -> int:
    compiler = shutil.which('cc') or shutil.which('clang')
    if not compiler:
        raise RuntimeError('A C compiler is required for the host selector regression')
    scenarios = [
        ('pudding-old-M9-forwards', 0x1bd9c0, 0x1ba5d0, 'legendsnapshot', 0, 1),
        ('pudding-fixed-M9-selects-source', 0x1ba5d0, 0x1ba5d0, 'legendsnapshot', 1, 0),
        ('pudding-fixed-M3-selects-source', 0x1ba5d0, 0x1ba5d0, 'legendmonopansnapshot', 1, 0),
        ('pudding-fixed-other-mode-forwards', 0x1ba5d0, 0x1ba5d0, 'satsnapshot', 0, 1),
        ('pudding-fixed-wrong-caller-forwards', 0x1ba5d0, 0x1ba5d4, 'legendsnapshot', 0, 1),
        ('popsicle-old-M9-forwards', 0xc6430, 0x14f130, 'legendsnapshot', 0, 1),
        ('popsicle-fixed-M9-selects-source', 0x14f130, 0x14f130, 'legendsnapshot', 1, 0),
        ('popsicle-fixed-M3-selects-source', 0x14f130, 0x14f130, 'legendmonopansnapshot', 1, 0),
        ('popsicle-fixed-other-mode-forwards', 0x14f130, 0x14f130, 'satsnapshot', 0, 1),
        ('popsicle-fixed-wrong-caller-forwards', 0x14f130, 0x14f134, 'legendsnapshot', 0, 1),
    ]
    with tempfile.TemporaryDirectory(prefix='callerfix302-') as temp:
        binary = Path(temp) / 'dispatch'
        subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-O0',
                        str(SOURCE), '-o', str(binary)], check=True, capture_output=True, text=True)
        rows = []
        for label, configured, actual, name, source_expected, target_expected in scenarios:
            output = subprocess.run([str(binary), hex(configured), hex(actual), name],
                                    check=True, capture_output=True, text=True)
            counts = json.loads(output.stdout)
            if (counts['sourceCalls'], counts['targetCalls']) != (source_expected, target_expected):
                raise RuntimeError(f'{label}: unexpected dispatch {counts}')
            rows.append({'case': label, 'configuredCaller': hex(configured),
                         'actualCaller': hex(actual), 'name': name, **counts,
                         'status': 'PASS'})
    result = {'status': 'PASS', 'productionSelectorIncluded': True,
              'scenarioCount': len(rows), 'scenarios': rows}
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
