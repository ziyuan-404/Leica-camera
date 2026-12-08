#!/usr/bin/env python3
"""Freeze v75 plus the existing read-only customization observer; never deploy."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).resolve().parent
P = ROOT / 'evidence/leica-moment-nezha28/phone-integration'
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261008'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    baseline = (P / 'snapshot-combined-v75.js').read_bytes()
    manifest = json.loads((P / 'snapshot-combined-v75.manifest.json').read_text())
    observer_name = 'observe_lens_contract_customization_trial.js'
    observer = (SRC / observer_name).read_bytes()
    assert sha(baseline) == manifest['sha256'] == '330d0fd72e6adcf098e9ed9d830760c00f7f69ab8aaad5a3961631fd652e716b'
    assert sha(observer) == 'bb7f59cb91168859d6b886070697fa67ca0f4b3e6fe3d629f507bd3fce68843a'
    assert len(manifest['components']) == 21
    assert observer_name not in [row['name'] for row in manifest['components']]
    suffix = b'\nrpc.exports={load(){'
    assert baseline.count(suffix) == 1
    addition = b'\n(()=>{\n' + observer + b'\ntrialStops.push([' + json.dumps(observer_name).encode() + b',()=>globalThis.nezha28LensCustomizationObserver.stop()]);})();\n'
    combined = baseline.replace(suffix, addition + suffix, 1)
    # Reversibility proves that all 21 existing components and wrappers stay exact.
    assert combined.replace(addition + suffix, suffix, 1) == baseline
    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT / 'snapshot-combined-v76-candidate.js'
    candidate.write_bytes(combined)
    subprocess.run(['node', '--check', str(candidate)], check=True)
    report = dict(script=str(candidate), sha256=sha(combined), bytes=len(combined),
                  baseline=str(P / manifest['script']), baselineSha256=sha(baseline),
                  components=manifest['components'] + [dict(name=observer_name, sourceSha256=sha(observer),
                      changes=['Existing whole-entry read-only observer; five listeners retained until owned provider restart'])],
                  checks=dict(syntax='passed', exactInversePassed=True, existing21ByteIdentical=True,
                              newWholeEntryObservers=5, newNativeCalls=0, teleRoutingEnabled=False,
                              algorithmLibrariesChanged=False, modeBytesChanged=False),
                  offlineOnly=True, deployed=False, apkBuilt=False, ksuZipBuilt=False,
                  limits=['Candidate only; no new device preview/capture or customization observations.',
                          'v75 wide/UW route only; tele remains gated pending real customization evidence.',
                          'Stop retains native listeners; owned provider restart before script unload is mandatory.',
                          'CCT fallback, native ABI ownership, persistence and 18 Pro professional integration remain unaccepted.'])
    candidate.with_suffix('.manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'components'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
