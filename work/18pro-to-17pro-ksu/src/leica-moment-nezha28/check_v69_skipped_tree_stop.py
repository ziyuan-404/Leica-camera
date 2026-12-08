#!/usr/bin/env python3
"""Offline audit of v69's unchanged wide router and bounded skipped-tree report."""
import hashlib
import json
from pathlib import Path

from check_v55_heap_stop import ROOT, EV, PI, load_maps, containing


def main():
    paths = [PI / n for n in [
        'snapshot-run-v69/session.json', 'snapshot-run-v69/messages.jsonl',
        'snapshot-combined-v69.js', 'v69-zoom-actions.jsonl',
    ]]
    session = json.loads(paths[0].read_text())
    assert session['script_sha256'] == hashlib.sha256(paths[2].read_bytes()).hexdigest() == '43ef0006f09a0fdb52d25e449256d7af6a6404cb7520ba2749e63fe0dabb7794'
    raw = [json.loads(line) for line in paths[1].read_text().split('\n') if line]
    assert not [row for row in raw if row.get('type') == 'error']
    events = [dict(line=i + 1, **row['payload']) for i, row in enumerate(raw) if isinstance(row.get('payload'), dict)]
    enter = [row for row in events if row.get('event') == 'trial-component-stop-enter']
    leave = [row for row in events if row.get('event') == 'trial-component-stop-leave']
    results = {row['name']: row['result'] for row in session['result']}
    assert len(enter) == len(leave) == len(results) == 20
    for i, (a, b) in enumerate(zip(enter, leave)):
        assert a['index'] == b['index'] == i and a['name'] == b['name'] and b['status'] == 'returned' and a['line'] < b['line']
        if i < 19:
            assert b['line'] < enter[i + 1]['line']

    skipped = [row for row in events if row.get('event') == 'target-color-skipped']
    assert len(skipped) == 4
    by_tree = {}
    keys = set()
    for row in skipped:
        assert row['name'] == 'cv122_ipe_v2' and row['profile'] == 8 and not row['moduleRead'] and not row['argumentsChanged']
        assert row['module'] != '0x0'
        assert row['modes'] in [
            [[0, 0], [1, 1], [2, 0], [3, 8], [4, context], [5, 0], [6, 0], [7, 0]] for context in [0, 7]
        ]
        key = json.dumps([row['name'], row['profile'], row['modes'], row['targetTree']])
        assert key not in keys
        keys.add(key)
        by_tree.setdefault(row['targetTree'], []).append(row)
    assert len(by_tree) == 2
    for rows in by_tree.values():
        assert len(rows) == 2 and {row['modes'][4][1] for row in rows} == {0, 7}
        assert len({row['module'] for row in rows}) == 1
    wide = [row for row in events if row.get('event') == 'original-color-selected']
    assert wide and len({row['targetTree'] for row in wide}) == 1
    wide_tree = wide[0]['targetTree']
    assert wide_tree not in by_tree
    router = results['legend_color_tuning_skipped_trial.js']
    assert router['targetTree'] == wide_tree and router['changed'] > 0 and router['errors'] == 0 and router['skippedTree'] >= len(skipped)
    assert router['managerRetainedUntilProviderRestart'] and len(router['allowed']) == 9

    preview = results['observe_legend_preview_timeline_trial.js']
    counts = preview['counts']
    assert counts['errors'] == counts['activeLinkOverflow'] == 0
    for name in ['v1', 'candy']:
        c = counts['entries'][name]
        assert c['calls'] == c['mode1Calls'] == c['byModeLegend']['preview:2'] and c['calls'] > 0
        assert c['returns'] == c['mode1Returns'] == c['zeroReturns'] == c['returnsByModeLegend']['preview:2']
        assert c['calls'] >= c['returns'] and c['nonzeroReturns'] == c['readErrors'] == 0
    assert preview['retainedListeners'] == 3 and preview['detachRequested'] == 0 and not preview['fullyDetached'] and preview['requiresProviderRestartBeforeScriptUnload']
    final = results['legend_pruner_vtable_caller_trial.js']
    assert all(value == 0 for value in final['counts'].values()) and final['sourceObserverRetained'] and final['retainedNativeHandles'] == 4 and not final['fullyDetached']
    for name in ['legend_offcam_preprocess_abi_jpeg_trial.js', 'legend_offcam_miaparams_abi_trial.js']:
        result = results[name]
        assert all(value == 0 for value in result['counts'].values()) and result['active'] == result['errors'] == 0
    jpeg = results['observe_chi_jpeg_property_trial.js']
    assert jpeg['counts']['jpegCreates'] == jpeg['counts']['jpegDestroys'] == jpeg['counts']['destroyReturns'] == 0

    ldc = results['observe_ldc_abort_safe_stop_trial.js']
    ldc_errors = [row for row in events if row.get('event') == 'ldc-abort-observer-error']
    assert len(ldc_errors) == ldc['counts']['errors'] == 1 and ldc_errors[0]['stage'] == 'install-abort' and ldc_errors[0]['error'] == 'Error: Wrong entry abort'
    assert ldc['counts']['requests'] == ldc['counts']['returns'] == ldc['counts']['assertions'] == ldc['counts']['aborts'] == ldc['counts']['throws'] == 0
    map_path = PI / 'snapshot-v69-provider-before-stop.maps'
    map_evidence = []
    if map_path.exists():
        paths.append(map_path)
        maps = load_maps(map_path)
        for row in ldc['detachSummary']['rows']:
            mapping = containing(maps, row['entry'])
            if row['action'] == 'detach-requested':
                assert mapping and mapping['path'] == row['installedPath'] and 'r' in mapping['protection'] and 'x' in mapping['protection']
            map_evidence.append(dict(listener=row, mapping=mapping))
    assert session['provider_pid'] == 1669 and session['provider_restarted_for_cleanup'] and not session['cleanup_errors']
    assert session['policy_before'] == session['policy_after'] and session['enforcing'] == 'Enforcing'
    report = dict(
        passed=True, trial='v69', diagnosticOnly=True,
        sources=[dict(path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
        actions=[json.loads(line) for line in paths[3].read_text().split('\n') if line],
        skippedOriginalGetterSelections=skipped, skippedGroupsByTree=by_tree,
        originalWideSelected=wide, wideRouterStop=router,
        stopEnters=enter, stopLeaves=leave, previewStop=preview,
        finalStrongOwnershipStop=final, ldcStop=ldc, ldcStartupGuardRefusal=ldc_errors,
        beforeStopActualMapEvidence=map_evidence,
        cleanupSession={key: session[key] for key in ['provider_pid', 'provider_after', 'provider_restarted_for_cleanup', 'cleanup_errors', 'policy_before', 'policy_after', 'enforcing']},
        limits=[
            'This trial reports existing rejected-tree queries; it does not widen routing or repair colored M3 UW/tele preview.',
            'The two tree pointers are temporally associated with root zoom actions, not proven physical sensor identities; kind1=1 appears in all four original query selections.',
            'Returned target module pointers are non-NULL, but no module bytes, exact selected serialized node, fallback branch or coefficients were read.',
            'The first 16 distinct selections are bounded; these four observed groups do not establish all later queries.',
            'Original source candy forces integer0 after its GPU virtual call; zero return is not proof of GPU output success.',
            'Stop counters describe a snapshot; returned stop functions and active0 would not prove every native frame or pending Frida transaction drained.',
            'This preview-only trial has no new capture, deepclone destructor or original snapshot regression coverage.',
            'No continuous logcat was collected; native messages are primary evidence and a final logcat dump is only a bounded saved snapshot.',
            'Maps prove path/RX at one instant, not atomic lifetime generation or a fresh BuildID.',
        ],
    )
    out = EV / 'v69-skipped-tree-stop-audit.json'
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print('PASS v69: four original skipped CV selections, unchanged wide router, all20 stop returned')
    print(hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
