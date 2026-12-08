#!/usr/bin/env python3
"""Prepare the OS4.0.2.0 Pandora candidate without approving a release."""
import hashlib
import json
import re
import subprocess
from audit_series_engine import E
from check_legend_preview_original import elf
from prepare_series_runtime import prepare, OLD, once
from prepare_series_tuning import prepare as prepare_tuning
from check_ota_call_targets import check

BUNDLE = E/'install-20261015/os4020-pandora'
BASE = E/'leica-moment-nezha28/resume-20261010/ksu205/module/scripts'


def prepare_ota(device, BUNDLE, expected_core):
    core = BUNDLE/'odm/lib64/hw/camera.qcom.core.so'
    assert hashlib.sha256(core.read_bytes()).hexdigest() == expected_core
    for name, expected in {
        'libmicamera_adapter.so': '28d24d23d20668eba9cff380ccd197f894c409ce5bd89a883440ce950b3988cf',
        'libmicamera_hal_policy.so': 'ae61faffef31d46c7a18cc11b41b5662859fd1247108c8747f378ae9a2cf6203',
        'libcom.xiaomi.offcamadapter.so': '77b2a9e0a8c6ce3d99f35c9aa944d9911c2ff2ac61fefc80f90b968a14f4dcc8',
    }.items():
        assert hashlib.sha256((BUNDLE/'odm/lib64'/name).read_bytes()).hexdigest() == expected, name
    addresses = json.loads((BUNDLE/'adapted/engine-addresses.json').read_text())['addresses']
    check(OLD/'target-libmialgoengine.so', BUNDLE/'odm/lib64/libmialgoengine.so',
          [(int(a, 16), int(r['new'], 16)) for a, r in addresses.items() if 'bytes' in r])
    # Snapshot caller and capture selector retain their complete instruction shape
    # and direct callees. Return-address/entry guards move with the actual symbols.
    check(OLD/'target-adapter.so', BUNDLE/'odm/lib64/libmicamera_adapter.so',
          [(0x7bf88, 0x7bf98), (0x98414, 0x98424)])
    prepare(device, BUNDLE, BASE)
    prepare_tuning(device, BUNDLE, False)
    identities = [(elf(OLD/old)[1], elf(BUNDLE/'odm/lib64'/new)[1]) for old, new in
                  [('target-adapter.so', 'libmicamera_adapter.so'),
                   ('target-libmicamera_hal_policy.so', 'libmicamera_hal_policy.so')]]
    directory = BUNDLE/'adapted/scripts-candidate'
    for path in directory.glob('*.js'):
        text = path.read_text()
        for old, new in identities:
            text = text.replace(old, new)
        if path.name == 'native.js':
            text = once(text, "[['PostProc',0x98414]]", "[['PostProc',0x98424]]")
            # These target-only observers do not route or modify image processing.
            # Leave the changed offcam adapter's unverified private entries alone.
            start = text.index("    'libcom.xiaomi.offcamadapter.so':{id:")
            end = text.index('\n  };', start)
            assert text[start:end].count("['target-offcam-") == 4
            text = text[:start] + text[end:]
            text = text.replace("common,2]]},\n\n  };", "common,2]]}\n  };")
        elif path.name == 'awb-live.js':
            text = once(text, 'adapter.base.add(0x7c1dc)', 'adapter.base.add(0x7c1ec)')
        path.write_text(text)
        subprocess.run(['node', '--check', str(path)], check=True)
    report = json.loads((BUNDLE/'adapted/runtime-candidate.json').read_text())
    report.update(baseVersion=205, manualColorCalibration=False, runtimeTested=False,
                  releaseReady=False, omittedDiagnostics=['target-offcam private entry observers'])
    report['files'] = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.js')}
    (BUNDLE/'adapted/runtime-candidate.json').write_text(json.dumps(report, indent=2)+'\n')


def main():
    prepare_ota('pandora', BUNDLE, '8801045d95b738b427c70789a3e6c08b0a1608a49655c39e8785dd0005acddc2')


if __name__ == '__main__':
    main()
