#!/usr/bin/env python3
"""Check actual fallback/repair evidence and immutable original M9 tuning/payloads."""
import hashlib
import json
import re
from pathlib import Path
from inspect_official_awb_tuning import tuning_records, wire

root = Path(__file__).resolve().parents[2]
evidence = root / 'evidence/leica-moment-nezha28'
today = evidence / 'resume-20261010'
source = evidence / 'phone-integration/official-strategy-source/odm/etc/camera/mi_tuning/nezha_semco_s5khpe_tele_i.bin'
records = [(label, hashlib.sha256(data).hexdigest()) for _, label, data in tuning_records(source)[1] if label.get(1) == [22]]
assert any(label.get(2) == [4] and label.get(4) == [7] and sha == '1babe32fcc5a687f0c155b6c54cd6df63c598e8f22185412a07cbbc1c3c5aba2' for label, sha in records)
for name, expected in [('awb-key-check', [-1]*7), ('tele-awb-key-trial', [4,0,7,-1,-1,-1,-1])]:
    session = json.loads((today/name/'session.json').read_text())
    assert str(session['provider_pid']) == session['provider_after']
    assert not session['cleanup_errors'] and session['enforcing'] == 'Enforcing'
    assert session['policy_before'] == session['policy_after']
    rows = [row for row in session['result']['rows'] if row['module'] == 'AWBPreference']
    assert any(row['input'] == [1,0,7,0,0,0,0] and row['matched'] == expected for row in rows)
    assert any(row['matched'] == [1,0,7,-1,-1,-1,-1] for row in rows), 'Wide must keep its own original key'
photo = (today/'IMG_20261010_101523.jpg').read_bytes()
found = []
for item in re.findall(rb'<MiContainer:Item\b[^>]*>', photo):
    attrs = {k.decode():v.decode() for k,v in re.findall(rb'MiItem:(\w+)="([^"]*)"', item)}
    if attrs.get('OffsetType') != 'EOF':
        continue
    start, size = len(photo)-int(attrs['Offset']), int(attrs['length'])
    prefix = int(attrs['SHA_length'])
    assert 0 <= start <= start+size <= len(photo) and 0 < prefix <= size
    assert hashlib.sha256(photo[start:start+prefix]).hexdigest() == attrs['SHA']
    found.append(attrs['name'])
    if attrs['name'] == 'Legend.M9':
        assert size == 15728640
    else:
        fields = wire(photo[start:start+size])
        assert fields[27] == [3], 'Actual tele sensor role'
assert found == ['Legend.M9', 'Legend.M9.meta']
print('PASS: original tele M9 key, actual fallback/repair, main key unchanged, complete tele RAW. Visual match remains user review.')
