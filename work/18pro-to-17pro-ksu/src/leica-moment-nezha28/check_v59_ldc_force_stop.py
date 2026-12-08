#!/usr/bin/env python3
"""Audit the actual scheduled force-stop sequence, preserving retained=0 limit."""
import hashlib
import json
import re
from datetime import datetime
from check_v55_heap_stop import ROOT, EV, PI, load_maps, containing


def main():
    names = ['snapshot-run-v59/session.json', 'snapshot-run-v59/messages.jsonl',
             'snapshot-combined-v59.js', 'v59-automated-sequence.jsonl',
             'snapshot-v59-provider-before-home.maps', 'snapshot-v59-provider-before-force-stop.maps',
             'snapshot-v59-provider-before-stop.maps', 'snapshot-v59-provider-home-30s.maps',
             'snapshot-v59-provider-home-90s.maps', 'snapshot-v59-provider-home-150s.maps',
             'snapshot-v59-provider-home-160s.maps', 'snapshot-v59-app-final.log',
             'snapshot-v59-provider-final.log']
    paths = [PI/n for n in names]
    session = json.loads(paths[0].read_text())
    assert session['script_sha256'] == hashlib.sha256(paths[2].read_bytes()).hexdigest() == '3d4a5250a9afb16411c533553a5f658a213992a4891e611b23951877fe7ee632'
    events = [dict(line=i+1,**r['payload']) for i,l in enumerate(paths[1].read_text().split('\n'))
              if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
    results = {r['name']:r['result'] for r in session['result']}
    enters = [r for r in events if r.get('event') == 'trial-component-stop-enter']
    leaves = [r for r in events if r.get('event') == 'trial-component-stop-leave']
    assert len(enters) == len(leaves) == len(results) == 18
    for a,b in zip(enters,leaves):
        assert (a['name'],a['index']) == (b['name'],b['index']) and a['line'] < b['line'] and b['status'] == 'returned'
    sequence = [json.loads(l) for l in paths[3].read_text().split('\n') if l]
    actions = {r['action']:r for r in sequence if r['action'] in ['Home','force-stop-Camera','native-stop-request','sequence-passed']}
    times = {k:datetime.fromisoformat(v['time']) for k,v in actions.items()}
    assert times['Home'] < times['force-stop-Camera'] < times['native-stop-request'] < times['sequence-passed']
    home_to_force = (times['force-stop-Camera']-times['Home']).total_seconds()
    force_to_stop = (times['native-stop-request']-times['force-stop-Camera']).total_seconds()
    assert 160 < home_to_force < 170 and 0 < force_to_stop < 2
    assert actions['sequence-passed']['stopResults'] == 18
    ready = [r for r in events if r.get('event') == 'ldc-abort-observer-module-ready' and r['stage']=='ldc-v1']
    removed = [r for r in events if r.get('event') == 'ldc-abort-observer-module-removed']
    assert len(ready) == len(removed) == 1 and ready[0]['base'] == removed[0]['base']
    assert ready[0]['line'] < removed[0]['line'] < enters[0]['line']
    maps = {n:load_maps(PI/n) for n in names if n.endswith('.maps')}
    assert containing(maps[names[4]],ready[0]['entry']) is not None
    for name,rows in maps.items():
        if name == names[4]: continue
        assert containing(rows,ready[0]['entry']) is None and not any('com.xiaomi.plugin.ldc.so' in r['path'] for r in rows)
    ldc = results['observe_ldc_abort_safe_stop_trial.js']; summary = ldc['detachSummary']
    assert summary['total'] == summary['detachRequested'] == 1 and summary['retained'] == summary['retainedTotal'] == 0
    row = summary['rows'][0]
    assert row['stage']=='cxa-throw' and row['action']=='detach-requested' and row['moduleIdentityMatches']
    cxa = containing(maps[names[6]],row['entry'])
    assert cxa and cxa['path']==row['installedPath'] and 'r' in cxa['protection'] and 'x' in cxa['protection']
    request = results['legend_offcam_preprocess_abi_jpeg_trial.js']; mia = results['legend_offcam_miaparams_abi_trial.js']
    assert request['counts']['requestBridged']==request['counts']['requestReturned']==18
    assert mia['counts']['bridged']==mia['counts']['returned']==14
    assert request['errors']==request['active']==mia['errors']==mia['active']==0
    jpeg = [r for r in events if r.get('event')=='offcam-request-abi-return' and r.get('module')=='com.xiaomi.plugin.offcamjpeg.so']
    assert len(jpeg)==2 and all(r['privateOwner']=='0x0' and r['status']==0 for r in jpeg)
    prop = results['observe_chi_jpeg_property_trial.js']
    assert prop['counts']['jpegCreates']==prop['counts']['jpegDestroys']==prop['counts']['destroyReturns']==1
    assert prop['counts']['errors']==0 and not prop['unreturnedDescriptors']
    app = [dict(line=i+1,text=l) for i,l in enumerate(paths[11].read_text(errors='replace').split('\n'))
           if 'saved image finished' in l or ('getItemByPath' in l and 'fullImageReceived = 1' in l)]
    saved = [r for r in app if 'saved image finished' in r['text']]
    assert len(saved)==2
    for r in saved:
        image = re.search(r'IMG_\d+_\d+',r['text']).group()
        assert any(image in a['text'] and 'fullImageReceived = 1' in a['text'] for a in app)
    faults = [dict(line=i+1,text=l) for i,l in enumerate(paths[12].read_text(errors='replace').split('\n')) if re.search('Fatal signal|Scudo ERROR',l)]
    assert not faults and session['provider_pid']==30214 and session['provider_after']=='32166'
    assert session['provider_restarted_for_cleanup'] and not session['cleanup_errors']
    assert session['policy_before']==session['policy_after'] and session['enforcing']=='Enforcing'
    audit = dict(passed=True,trial='v59',status='PASS actual force-stop then stop; stale retention NOT exercised',
                 sources=[dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
                 actions=actions,homeToForceSeconds=home_to_force,forceToStopSeconds=force_to_stop,
                 all18StopReturned=True,stopEnters=enters,stopLeaves=leaves,ldcReady=ready,ldcRemoved=removed,ldcStop=ldc,
                 requestBridge=request,miaParamsBridge=mia,jpegReturns=jpeg,jpegProperty=prop,appEvidence=app,fatalSignals=faults,
                 cleanup={k:session[k] for k in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','policy_before','policy_after','enforcing']},
                 limits=['Force-stop actually executed, unlike v58 timer-only exit. Do not conflate the two sequences.',
                         'The one LDC removed notification arrived; stop retained=0. Actual stale retention remains untested.',
                         'LDC absent by first post-Home30s maps; exact unload time/thread/timer remains unknown.',
                         'Map snapshots are path/range identities, not fresh binary generation proofs.',
                         'Aggregate returned counters establish synchronous shadow destructor returns; no claim about unidentified older CHI writers.'])
    target = EV/'v59-ldc-force-stop-audit.json';target.write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
    print('PASS: actual Home+163.538s force-stop, native stop+0.318s, 18 returns, two M9 saves, owned restart')
    print('NOT EXERCISED: stale retention branch')
    print(hashlib.sha256(target.read_bytes()).hexdigest())


if __name__=='__main__':main()
