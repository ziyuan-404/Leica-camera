#!/usr/bin/env python3
"""Audit v58's measured idle-unmap window; retention remains unexercised."""
import hashlib
import json
import re
from check_v55_heap_stop import ROOT, EV, PI, load_maps, containing

SCRIPT_SHA = '21199bed5ddd2f0622a85a2e22a01e86a90ed276a809888a9f6ed49db09d1d8c'


def main():
    session_path = PI / 'snapshot-run-v58/session.json'
    message_path = PI / 'snapshot-run-v58/messages.jsonl'
    session = json.loads(session_path.read_text())
    paths = [session_path, message_path, PI / 'snapshot-run-v58/probe.js',
             PI / 'snapshot-combined-v57.js', PI / 'v58-ui-actions.jsonl',
             PI / 'v58-unload-snapshots.jsonl', PI / 'v58-preview-only-state.json',
             PI / 'snapshot-v58-provider-before-home.maps',
             PI / 'snapshot-v58-app.log', PI / 'snapshot-v58-provider.log']
    assert session['script_sha256'] == SCRIPT_SHA
    assert paths[2].read_bytes() == paths[3].read_bytes()
    assert hashlib.sha256(paths[2].read_bytes()).hexdigest() == SCRIPT_SHA
    events = [dict(line=i + 1, **r['payload']) for i, line in enumerate(message_path.read_text().split('\n'))
              if line and isinstance((r := json.loads(line)).get('payload'), dict)]
    results = {r['name']: r['result'] for r in session['result']}
    entered = [r for r in events if r.get('event') == 'trial-component-stop-enter']
    returned = [r for r in events if r.get('event') == 'trial-component-stop-leave']
    assert len(entered) == len(returned) == len(results) == 18
    for a, b in zip(entered, returned):
        assert (a['name'], a['index']) == (b['name'], b['index'])
        assert a['line'] < b['line'] and b['status'] == 'returned'
    ldc = results['observe_ldc_abort_safe_stop_trial.js']
    summary = ldc['detachSummary']
    assert summary['total'] == summary['detachRequested'] == 1
    assert summary['retained'] == summary['retainedTotal'] == 0
    assert summary['fullyDetached'] and summary['requiresProviderRestartBeforeScriptUnload']
    assert summary['rows'][0]['stage'] == 'cxa-throw'
    ready = [r for r in events if r.get('event') == 'ldc-abort-observer-module-ready' and r['stage'] == 'ldc-v1']
    removed = [r for r in events if r.get('event') == 'ldc-abort-observer-module-removed']
    assert len(ready) == len(removed) == 3
    assert [r['base'] for r in ready] == [r['base'] for r in removed]
    assert all(a['line'] < b['line'] < entered[0]['line'] for a, b in zip(ready, removed))
    before_home = load_maps(paths[7])
    final_ldc = ready[-1]
    assert containing(before_home, final_ldc['entry']) is not None
    snapshots = [json.loads(l) for l in paths[5].read_text().split('\n') if l]
    assert len(snapshots) == 4
    assert [round(s['elapsed']) for s in snapshots] == [30, 90, 150, 160]
    for snap in snapshots:
        assert snap['provider'] == str(session['provider_pid']) and snap['ldcMappings'] == []
        path = PI / snap['mapFile']
        paths.append(path)
        maps = load_maps(path)
        assert all(containing(maps, r['entry']) is None for r in ready)
        assert not any('com.xiaomi.plugin.ldc.so' in r['path'] for r in maps)
        snap['verifiedNoLdcInRawMaps'] = True
    cxa = summary['rows'][0]
    actual = containing(load_maps(paths[-1]), cxa['entry'])
    assert actual and actual['path'] == cxa['installedPath'] and 'rx' == ''.join(c for c in actual['protection'] if c in 'rx')
    assert cxa['moduleIdentityMatches'] and cxa['action'] == 'detach-requested' and not cxa['currentBuildIdRead']
    bridge = results['legend_offcam_preprocess_abi_jpeg_trial.js']
    mia = results['legend_offcam_miaparams_abi_trial.js']
    assert bridge['counts']['requestBridged'] == bridge['counts']['requestReturned'] == 18
    assert mia['counts']['bridged'] == mia['counts']['returned'] == 14
    assert bridge['active'] == bridge['errors'] == mia['active'] == mia['errors'] == 0
    jpeg = [r for r in events if r.get('event') == 'offcam-request-abi-return' and r.get('module') == 'com.xiaomi.plugin.offcamjpeg.so']
    assert len(jpeg) == 2 and all(r['privateOwner'] == '0x0' and r['status'] == 0 for r in jpeg)
    prop = results['observe_chi_jpeg_property_trial.js']
    assert prop['counts']['jpegCreates'] == prop['counts']['jpegDestroys'] == prop['counts']['destroyReturns'] == 1
    assert not prop['unreturnedDescriptors'] and prop['counts']['errors'] == 0
    app = [dict(line=i + 1, text=l) for i, l in enumerate(paths[8].read_text(errors='replace').split('\n'))
           if 'saved image finished' in l or ('getItemByPath' in l and 'fullImageReceived = 1' in l)]
    saved = [r for r in app if 'saved image finished' in r['text']]
    assert len(saved) == 2
    for r in saved:
        name = re.search(r'IMG_\d+_\d+', r['text']).group()
        assert any(name in a['text'] and 'fullImageReceived = 1' in a['text'] for a in app)
    faults = [dict(line=i + 1, text=l) for i, l in enumerate(paths[9].read_text(errors='replace').split('\n'))
              if re.search(r'Fatal signal|Scudo ERROR', l)]
    assert not faults
    assert session['provider_pid'] == 25846 and session['provider_after'] == '28792'
    assert session['provider_restarted_for_cleanup'] and not session['cleanup_errors']
    assert session['enforcing'] == 'Enforcing' and session['policy_before'] == session['policy_after']
    audit = dict(schema=1, trial='v58', status='PASS measured idle-unmap and timer-initiated mapped stop; force-stop and stale retention NOT exercised',
                 scriptSha256=SCRIPT_SHA,
                 sources=[dict(path=str(p.relative_to(ROOT)), size=p.stat().st_size,
                               sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
                 previewState=json.loads(paths[6].read_text()),
                 uiActions=[json.loads(l) for l in paths[4].read_text().split('\n') if l],
                 measuredSnapshots=snapshots, finalLdcBeforeHome=final_ldc,
                 ldcReady=ready, ldcRemoved=removed, ldcStop=ldc,
                 stops=dict(count=18, allReturned=True, enters=entered, leaves=returned),
                 requestBridge=bridge, miaParamsBridge=mia, jpegReturns=jpeg,
                 jpegPropertyResult=prop, appEvidence=app, fatalSignalsObserved=faults,
                 cleanup={k: session[k] for k in ['provider_pid', 'provider_after', 'provider_restarted_for_cleanup',
                          'cleanup_errors', 'policy_before', 'policy_after', 'enforcing']},
                 executionSequence={'observed': 'Home, maps+30/+90/+150/+160, native timer automatic stop and owned cleanup',
                                    'forceStopExecutedBeforeStop': False,
                                    'source': 'Root operator correction: attempted force-stop at12:06:40 aborted on already-restarted provider29260; no force-stop sequence artifact exists.',
                                    'exactAutomaticStopWallTime': 'not measured by this audit'},
                 limits=['No force-stop ran before this native stop. Do not report a force-stop-to-stop regression pass.',
                         'Final LDC mapped before Home and absent at the first measured +30.141s snapshot. Its exact unmap time/thread/timer is not measured.',
                         'All three removed notifications arrived; no stale listener survived at stop. retained=0 is not phone coverage of quarantine.',
                         'The +160s maps precede cleanup; they are not a fresh Build ID/generation check at detach.',
                         'fullyDetached reports no retained listener; actual leave/session evidence separately establishes this completed stop.',
                         'Static node/reference-driven dlclose chain does not identify when the final node is destroyed.',
                         'Source preview plugin identity/configuration and visible grayscale do not by themselves prove original candyProcess ran.'])
    target = EV / 'v58-ldc-idle-stop-audit.json'
    target.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
    print('PASS: three matching LDC unloads, absent by Home+30.141s, 18 stop returns, two M9 saves, owned restart')
    print('NOT EXERCISED: force-stop before native stop; stale-listener retention branch')
    print(hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
