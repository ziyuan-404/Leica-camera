#!/usr/bin/env python3
"""Verify actual M9 arbitration fallback, OEM provenance and bounded device trial."""
import hashlib
import json
from pathlib import Path
from inspect_official_awb_tuning import tuning_records

root = Path(__file__).resolve().parents[2]
base = root / 'evidence/leica-moment-nezha28'
trial = base / 'resume-20261010/evening-color'
source = base / 'phone-integration/official-strategy-source/odm/etc/camera/mi_tuning/nezha_semco_s5khpe_tele_i.bin'
tuning = base / 'resume-20261009/original-aec/mi_tuning'
expected = '3d88011ad766843ef30a05d155883dd4dd22deb301209453fe7e9ebdd47976c8'
for file in [source, tuning / 'pandora_ofilm_s5kjn5_tele_ii.bin']:
    rows = [data for _, label, data in tuning_records(file)[1]
            if label.get(1) == [514] and label.get(2) == [4] and label.get(4) == [7]]
    assert len(rows) == 1 and hashlib.sha256(rows[0]).hexdigest() == expected
for file in tuning.glob('*.bin'):
    if 'tele' not in file.name:
        assert not any(l.get(1) == [514] and l.get(2) == [4] and l.get(4) == [7]
                       for _, l, _ in tuning_records(file)[1]), file
before = json.loads((trial / 'aec-strategy/session.json').read_text())
after = json.loads((trial / 'aec-key-trial/session.json').read_text())
for session in [before, after]:
    assert str(session['provider_pid']) == session['provider_after']
    assert not session['cleanup_errors'] and session['enforcing'] == 'Enforcing'
    assert session['policy_before'] == session['policy_after']
assert any(r['module'] == 'AEC_Arbitration' and r['hash'] == 'cb759ed92410052d'
           for r in before['result']['rows']), 'Original tele generic table was observed'
rows = after['result']['rows']
assert any(r['module'] == 'AEC_Arbitration' and r['input'] == [1,0,7,0,0,0,0]
           and r['matched'] == [4,0,7,-1,-1,-1,-1] for r in rows)
assert any(r['module'] == 'AEC_Stylization' and r['input'] == [1,0,7,0,0,0,0]
           and r['matched'] == [37,0,7,-1,-1,-1,-1] for r in rows)
fixed = json.loads((trial / 'aec-strategy-fixed/session.json').read_text())
assert str(fixed['provider_pid']) == fixed['provider_after'] and not fixed['cleanup_errors']
assert any(r['module'] == 'AEC_Arbitration' and r['hash'] == '40d274c9b52c0279'
           and r['parsed'] == 1 for r in fixed['result']['rows']), 'Actual OEM M9 payload parsed'
photos = json.loads((trial / 'photo-audit.json').read_text())
photo = next(r for r in photos if r['file'] == 'IMG_20261010_183054.jpg')
assert photo['exif']['42593'] == '256' and photo['exif']['FocalLength'] == '17.42'
raw = next(i for i in photo['items'] if i['name'] == 'Legend.M9')
meta = next(i for i in photo['items'] if i['name'] == 'Legend.M9.meta')
assert raw['sha_ok'] and int(raw['length']) == 15728640 and meta['sha_ok'] and meta['role'] == [3]
print('PASS: OEM tele M9 arbitration, guarded lens scope, main M9 selector preserved, real tele RAW, clean device trial. Outdoor color acceptance remains pending.')
