#!/usr/bin/env python3
"""Audit the real v57 mapped-listener branch; do not claim stale-branch coverage."""
import hashlib
import json
import re
from check_v55_heap_stop import ROOT, EV, PI, load_maps, containing

SCRIPT_SHA = '21199bed5ddd2f0622a85a2e22a01e86a90ed276a809888a9f6ed49db09d1d8c'


def main():
    paths = [PI / 'snapshot-run-v57/session.json', PI / 'snapshot-run-v57/messages.jsonl',
             PI / 'snapshot-v57-provider-before-home.maps',
             PI / 'snapshot-v57-provider-before-force-stop.maps',
             PI / 'snapshot-v57-provider-before-stop.maps',
             PI / 'snapshot-v57-provider.log', PI / 'snapshot-v57-app.log',
             PI / 'snapshot-combined-v57.js']
    session = json.loads(paths[0].read_text())
    assert session['script_sha256'] == hashlib.sha256(paths[-1].read_bytes()).hexdigest() == SCRIPT_SHA
    records = [json.loads(line) for line in paths[1].read_text().split('\n') if line]
    events = [dict(line=i + 1, **r['payload']) for i, r in enumerate(records) if isinstance(r.get('payload'), dict)]
    results = {r['name']: r['result'] for r in session['result']}
    stop_enter = [r for r in events if r.get('event') == 'trial-component-stop-enter']
    stop_leave = [r for r in events if r.get('event') == 'trial-component-stop-leave']
    assert len(stop_enter) == len(stop_leave) == len(results) == 18
    for entered, returned in zip(stop_enter, stop_leave):
        assert (entered['index'], entered['name']) == (returned['index'], returned['name'])
        assert entered['line'] < returned['line'] and returned['status'] == 'returned'
    ldc = results['observe_ldc_abort_safe_stop_trial.js']
    summary = ldc['detachSummary']
    assert summary['total'] == summary['detachRequested'] == 1
    assert summary['retained'] == summary['retainedTotal'] == 0
    assert summary['fullyDetached'] and summary['requiresProviderRestartBeforeScriptUnload']
    assert len(summary['rows']) == 1 and summary['rows'][0]['stage'] == 'cxa-throw'
    remaining, ready, removed = {}, [], []
    for row in events:
        if row.get('event') == 'ldc-abort-observer-module-ready':
            remaining[(row['base'], row['stage'])] = row
            if row['stage'] == 'ldc-v1':
                ready.append(row)
        elif row.get('event') == 'ldc-abort-observer-module-removed':
            removed.append(row)
            remaining = {k: v for k, v in remaining.items() if k[0] != row['base']}
    assert len(remaining) == len(ready) == len(removed) == 1
    assert ready[0]['base'] == removed[0]['base'] and removed[0]['line'] < stop_enter[0]['line']
    maps = {phase: load_maps(path) for phase, path in zip(['beforeHome', 'beforeForceStop', 'beforeStop'], paths[2:5])}
    assert containing(maps['beforeHome'], ready[0]['entry']) is not None
    assert all(containing(maps[phase], ready[0]['entry']) is None for phase in ['beforeForceStop', 'beforeStop'])
    for row in summary['rows']:
        actual = containing(maps['beforeStop'], row['entry'])
        assert actual and actual['path'] == row['installedPath'] and 'r' in actual['protection'] and 'x' in actual['protection']
        assert row['moduleIdentityMatches'] and row['action'] == 'detach-requested'
        assert not row['currentBuildIdRead']
    bridge = results['legend_offcam_preprocess_abi_jpeg_trial.js']
    assert bridge['counts']['requestBridged'] == bridge['counts']['requestReturned'] == 18
    assert bridge['active'] == bridge['errors'] == 0
    miaparams = results['legend_offcam_miaparams_abi_trial.js']
    assert miaparams['counts']['bridged'] == miaparams['counts']['returned'] == 14
    assert miaparams['active'] == miaparams['errors'] == 0
    jpeg = [r for r in events if r.get('event') == 'offcam-request-abi-return' and r.get('module') == 'com.xiaomi.plugin.offcamjpeg.so']
    assert len(jpeg) == 2 and all(r['status'] == 0 and r['privateOwner'] == '0x0' for r in jpeg)
    property_result = results['observe_chi_jpeg_property_trial.js']
    assert property_result['counts']['jpegCreates'] == property_result['counts']['jpegDestroys'] == property_result['counts']['destroyReturns'] == 1
    assert not property_result['unreturnedDescriptors'] and property_result['counts']['errors'] == 0
    app = [dict(line=i + 1, text=line) for i, line in enumerate(paths[6].read_text(errors='replace').split('\n'))
           if 'saved image finished' in line or ('getItemByPath' in line and 'fullImageReceived = 1' in line)]
    saved = [r for r in app if 'saved image finished' in r['text']]
    assert len(saved) == 2
    for row in saved:
        name = re.search(r'IMG_\d+_\d+', row['text']).group()
        assert any(name in r['text'] and 'fullImageReceived = 1' in r['text'] for r in app)
    faults = [dict(line=i + 1, text=line) for i, line in enumerate(paths[5].read_text(errors='replace').split('\n'))
              if re.search('Fatal signal|Scudo ERROR', line)]
    assert not faults
    assert session['provider_pid'] == 22394 and session['provider_after'] == '24584'
    assert session['provider_restarted_for_cleanup'] and not session['cleanup_errors']
    assert session['enforcing'] == 'Enforcing' and session['policy_before'] == session['policy_after']
    audit = dict(schema=1, trial='v57', status='PASS mapped-only stop; stale-listener retention NOT exercised',
                 sources=[dict(path=str(p.relative_to(ROOT)), size=p.stat().st_size,
                               sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
                 scriptSha256=SCRIPT_SHA, ldcResult=ldc, ldcReady=ready, ldcRemoved=removed,
                 stop=dict(enters=stop_enter, leaves=stop_leave, count=18, allReturned=True),
                 requestBridge=bridge, miaParamsBridge=miaparams, jpegReturns=jpeg,
                 jpegPropertyResult=property_result, appEvidence=app, fatalSignalsObserved=faults,
                 cleanup={key: session[key] for key in ['provider_pid', 'provider_after', 'provider_restarted_for_cleanup',
                          'cleanup_errors', 'policy_before', 'policy_after', 'enforcing']},
                 limits=['No stale listener remained at stop; retained=0. This does not prove the candidate quarantine branch on device.',
                         'fullyDetached reports no retained listener; the actual emitted stop leave and complete session are separate transaction evidence.',
                         'The second shot still waits until Home for final save; immediate continuous saving is not established.',
                         'Map identities are path/range snapshots, not fresh ELF Build ID/generation verification.',
                         'Check-to-unmap races and the unchanged original removeHooks remain separate risks.'])
    target = EV / 'v57-ldc-safe-stop-audit.json'
    target.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
    print('PASS: 18 stop returns, mapped cxa detach, 18 request and 14 MiaParams D2 returns, two saved M9 files, owned restart')
    print('NOT EXERCISED: stale-listener retention branch')
    print(hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
