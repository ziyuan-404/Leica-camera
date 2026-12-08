#!/usr/bin/env python3
"""Check original M9 policy identity and actual bounded trial evidence."""
import hashlib
import json
from check_legend_preview_original import ROOT, elf
from inspect_official_awb_tuning import tuning_records, wire

base = ROOT / 'evidence/leica-moment-nezha28'
source = base / 'phone-integration/official-strategy-source'
records = tuning_records(source / 'odm/etc/camera/mi_tuning/nezha_ofilm_ovx10500u_wide_ii.bin')[1]
m9 = [(label, payload) for _, label, payload in records if label.get(1) == [550] and label.get(4) == [7]]
assert len(m9) == 4
assert {(l[2][0], l.get(3, [0])[0]) for l, _ in m9} == {(37, 0), (37, 1), (42, 0), (42, 1)}
assert len({p for _, p in m9}) == 1
assert hashlib.sha256(m9[0][1]).hexdigest() == '3e279a13e5e3be4ddfdb9b8809a40cfda3fb8cb89a3d29ecb931aca872317440'
assert wire(wire(m9[0][1])[2][0]) == {2: [1]}
_, _, _, relocs, read = elf(source / 'odm/lib64/camera/components/libmiaec.so')
assert relocs[0x33b688]['symbol'] == '_ZN6MI_AEC11StyleAdjust20QueryBaseTargetScaleEff'
assert read(0x1bd408, 16).hex() == '080c40f909f98c520969693809010034'
trial = base / 'resume-20261009/gamma-raw-fix/aec-style-direct-trial'
messages = [json.loads(line).get('payload', {}) for line in (trial / 'messages.jsonl').read_text().splitlines()]
keys = next(m for m in messages if m.get('event') == 'aec-key-selection')['rows']
assert any(r['module'] == 'AEC_Stylization' and r['input'] == [1,0,7,0,0,0,0] and r['matched'] == [37,0,7,-1,-1,-1,-1] for r in keys)
counts = [m for m in messages if m.get('event') == 'style-direct-counter']
assert any(m['count'] > 0 and m['enabled'] == 0 and m['scale'] == 1 for m in counts)
assert any(m['count'] > 300 and m['enabled'] == 1 and 0 < m['scale'] < 1 for m in counts)
session = json.loads((trial / 'session.json').read_text())
assert not session.get('error') and session['cleanup_errors'] == []
print('PASS: identical original M9 policies; guarded slot; actual selection and execution; clean trial. Color match NOT established.')
