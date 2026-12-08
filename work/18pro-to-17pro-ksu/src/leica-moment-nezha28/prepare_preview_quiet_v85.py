#!/usr/bin/env python3
"""Remove only the per-frame read-only observer for an A/B preview test."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

OUT = Path(__file__).resolve().parents[2] / 'evidence/leica-moment-nezha28/resume-20261008'


def quiet(source):
    header, *blocks = source.split('\n(()=>{\n')
    assert len(blocks) == 21
    names = [re.search(r'trialStops.push\(\[[\'"]([^\'"]+)', b)[1] for b in blocks]
    index = names.index('observe_legend_preview_timeline_trial.js')
    assert names.count(names[index]) == 1
    result = header + ''.join('\n(()=>{\n' + b for i, b in enumerate(blocks) if i != index)
    # Every routing/ABI/algorithm component remains byte-identical.
    assert result.split('\n(()=>{\n')[1:] == [b for i, b in enumerate(blocks) if i != index]
    assert 'nezha28LegendPreviewObserver' not in result
    return result


if __name__ == '__main__':
    source = (OUT / 'snapshot-combined-v84.js').read_text()
    manifest = json.loads((OUT / 'snapshot-combined-v84.json').read_text())
    assert hashlib.sha256(source.encode()).hexdigest() == manifest['sha256']
    code = quiet(source)
    target = OUT / 'snapshot-combined-v85.js'
    target.write_text(code)
    subprocess.run(['node', '--check', str(target)], check=True)
    result = dict(output=str(target), sha256=hashlib.sha256(code.encode()).hexdigest(),
                  sourceSha256=manifest['sha256'], unchangedComponents=20,
                  removed='observe_legend_preview_timeline_trial.js',
                  algorithmsChanged=False, fpsVerified=False)
    (OUT / 'snapshot-combined-v85.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
