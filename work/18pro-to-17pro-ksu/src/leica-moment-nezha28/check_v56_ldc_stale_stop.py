#!/usr/bin/env python3
"""Recheck v56 raw evidence and the original stale-listener stop defect."""
import hashlib
import json
from check_v55_heap_stop import ROOT, EV, PI, load_maps, containing


def main():
    audit = json.loads((EV / 'v56-ldc-stale-stop-audit.json').read_text())
    for source in audit['sources']:
        path = ROOT / source['path']
        assert path.stat().st_size == source['size']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == source['sha256']
    records = [json.loads(line) for line in (PI / 'snapshot-run-v56/messages.jsonl').read_text().split('\n') if line]
    events = [dict(line=i + 1, **r['payload']) for i, r in enumerate(records) if isinstance(r.get('payload'), dict)]
    remaining = {}
    for row in events:
        if row.get('event') == 'ldc-abort-observer-module-ready':
            remaining[(row['base'], row['stage'])] = row
        elif row.get('event') == 'ldc-abort-observer-module-removed':
            remaining = {key: value for key, value in remaining.items() if key[0] != row['base']}
    home = load_maps(PI / 'snapshot-v56-provider-before-home.maps')
    force = load_maps(PI / 'snapshot-v56-provider-before-force-stop.maps')
    stop = load_maps(PI / 'snapshot-v56-provider-before-stop.maps')
    stale = [row for row in remaining.values() if containing(stop, row['entry']) is None]
    assert len(remaining) == 4 and len(stale) == 3
    assert {row['base'] for row in stale} == {'0x721a599000'}
    assert {int(row['entry'], 16) & ~4095 for row in stale} == {0x721a5a7000}
    assert all(containing(home, row['entry'])['protection'] == 'r-xp' for row in stale)
    assert all(containing(force, row['entry']) is None for row in stale)
    baseline = (ROOT / 'src/leica-moment-nezha28/observe_ldc_abort_trial.js').read_text()
    assert 'for(const hook of hooks)hook.listener.detach();hooks.length=0;' in baseline
    enters = [row for row in events if row.get('event') == 'trial-component-stop-enter']
    leaves = [row for row in events if row.get('event') == 'trial-component-stop-leave']
    assert [row['index'] for row in enters] == list(range(14))
    assert [row['index'] for row in leaves] == list(range(13))
    assert all(row['status'] == 'returned' for row in leaves)
    assert enters[-1]['name'] == 'observe_ldc_abort_trial.js'
    tombstone = (PI / 'snapshot-v56-stop-tombstone.txt').read_text(errors='replace')
    assert all(frame in tombstone for frame in ('00000000009b0444', '00000000009aed5c', '00000000009af234', '00000000009d165c'))
    session = json.loads((PI / 'snapshot-run-v56/session.json').read_text())
    assert session.get('result') is None and not session['cleanup_errors']
    assert session['policy_before'] == session['policy_after'] and session['enforcing'] == 'Enforcing'
    print('PASS: raw source SHAs, 3 unmapped LDC listeners, original unconditional detach, index13 send/commit failure and cleanup')
    print('LIMIT: exact failed mprotect page/errno not recovered; candidate success requires separate runtime evidence')


if __name__ == '__main__':
    main()
