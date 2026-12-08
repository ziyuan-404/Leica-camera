#!/usr/bin/env python3
"""Read-only v62 evidence audit. Does not connect to the phone or execute native code."""
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = ROOT/'evidence/leica-moment-nezha28'
P = E/'phone-integration'
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
def read_json(name): return json.loads((P/name).read_text())
def read_jsonl(name):
    return [(i, json.loads(s)) for i, s in enumerate((P/name).read_text().splitlines(), 1)]
messages = [(i, r.get('payload', {})) for i, r in read_jsonl('snapshot-run-v62/messages.jsonl')]
sequence = read_jsonl('v62-natural-wait-sequence.jsonl')
session = read_json('snapshot-run-v62/session.json')
def one(rows, predicate):
    found = [(i, r) for i, r in rows if predicate(r)]
    assert len(found) == 1, len(found)
    return found[0]
def event(kind, phase):
    return one(messages, lambda r: r.get('event') == 'dsac-policy-original-'+phase and r.get('kind') == kind)
def unix_ms(s):
    return int(datetime.fromisoformat(s).replace(tzinfo=timezone(timedelta(hours=8))).timestamp()*1000)
def log_rows(name, predicate):
    # Android log messages contain other Unicode line separators: use actual LF only.
    return [{'line':i,'text':s} for i,s in enumerate((P/name).read_text(errors='replace').split('\n'),1) if predicate(s)]

assert session['provider_pid'] == 16818
assert session['script_sha256'] == '346de41538d02f588d20fe8f608f74913ab9c3d8d171a0e6812f8fa26707807c'
assert session['provider_restarted_for_cleanup'] and session['provider_after'] == '24809'
assert session['cleanup_errors'] == [] and session['enforcing'] == 'Enforcing'
assert len(session['result']) == 20
assert session['policy_before'] == session['policy_after']
ti, timer = event('timer', 'return')
di, delay = event('storageDelay', 'return')
li, loading = event('loading', 'enter')
lri, loading_return = event('loading', 'return')
assert delay['delayReturnUnsigned'] == 600000 and delay['policyAfterRawU32'] == 5
assert timer['policyAfterRawU32'] == 5 and di < ti < li < lri
assert timer['loadingState'] == {'delayStateRawU32':0, 'cameraTopRawU8':1}
assert loading['loadingState'] == {'delayStateRawU32':2, 'cameraTopRawU8':1}
actual_wait_ms = loading['timeUnixMs']-timer['finishedUnixMs']
assert actual_wait_ms == 600048
task_id = loading['task']['taskIdRawU64']
assert task_id == '2216754216997'
matching_support = [{'line':i, 'payload':r} for i,r in messages
                    if r.get('event') == 'dsac-policy-original-return' and r.get('kind') == 'mask'
                    and r.get('support',{}).get('frameIdRawU64') == task_id]
assert matching_support and all(r['payload']['maskU32'] == 9627 for r in matching_support)
assert all(r['payload']['support']['sceneTypeU32'] == 1 and r['payload']['support']['operationU32'] == 0x9002 for r in matching_support)
delay_calls = [(i,r) for i,r in messages if r.get('event') == 'dsac-policy-original-return' and r.get('kind') == 'algoDelay']
assert len(delay_calls) == 2 and [r['originalBool'] for _,r in delay_calls] == [False,True]
cancel_calls = [(i,r) for i,r in messages if r.get('event') == 'dsac-policy-original-enter' and r.get('kind') == 'cancel']
assert len(cancel_calls) == 2 and all(r['timeUnixMs'] < delay_calls[0][1]['timeUnixMs'] for _,r in cancel_calls)
for _,r in messages:
    if r.get('event') == 'dsac-policy-original-return':
        assert r['readOnly'] and not any(r[k] for k in ['schedulerChanged','metadataWritten','argumentsChanged','returnChanged'])
_, start = one(sequence, lambda r:r.get('action') == 'natural-wait-start')
_, complete = one(sequence, lambda r:r.get('action') == 'natural-wait-complete')
_, home = one(sequence, lambda r:r.get('action') == 'Home-after-measurement')
assert start['requiredSeconds'] == 650 and start['noInputDuringWait'] is True
assert complete['actualSeconds'] >= 650
observations = [(i,r) for i,r in sequence if r.get('action') == 'foreground-observation' and r.get('label','').startswith('natural-')]
assert len(observations) == 13
assert all(r['provider'] == '16818' and r['app'] == '16891' for _,r in observations)
assert [r['label'] for _,r in observations] == [f'natural-{n}s' for n in range(50,651,50)]
assert all('16777216' in r['sizes'] for _,r in observations[:11])
assert all('3222106' in r['sizes'] and '16777216' not in r['sizes'] for _,r in observations[11:])
assert all(r['action'] == 'foreground-observation' for _,r in sequence
           if start['time'] < r['time'] < complete['time'])
automation = (P/'run_v62_natural_wait.py').read_text()
assert 'Camera lost foreground' in automation and "'mCurrentFocus='" in automation
assert 'range(50, 651, 50)' in automation
app_name = 'snapshot-v62-app.log.final'
full = log_rows(app_name,lambda s:'124316.jpg' in s and 'fullImageReceived = 1' in s and 'miviBgServiceId = 16818' in s)
saved = log_rows(app_name,lambda s:'[CAPTURE-END][IMG_20261008_124316.jpg]' in s and 'saved image finished' in s)
assert len(full) == 2 and len(saved) == 1
save_time = '2026-10-08T'+saved[0]['text'][6:18]
assert save_time == '2026-10-08T12:53:21.229'
assert timer['finishedUnixMs'] < loading['timeUnixMs'] < unix_ms(save_time) < unix_ms(home['time'])
finals = [{'line':i,'payload':r} for i,r in messages if r.get('event') == 'legend-pruner-source-final-enter']
returns = [{'line':i,'payload':r} for i,r in messages if r.get('event') == 'legend-pruner-source-return']
assert len(finals) == len(returns) == 2 and all(r['payload']['name'] == 'legendsnapshot' for r in finals)
assert li < finals[1]['line'] < returns[1]['line']
native_returns = [{'line':i,'payload':r} for i,r in messages if r.get('event') == 'm9-original-return']
for label in ['DIPS-Init','DIPS-Run','DIPS-Unit']:
    rr = [r for r in native_returns if r['payload']['label'] == label]
    assert len(rr) == 2 and all(r['payload']['status'] == 0 for r in rr)
    assert rr[1]['line'] > returns[1]['line']
for name,expected,n in [('IMG_20261008_124303.jpg','11635ee7ccdf0f43bc0c51d48ca371a2b02dbd8bd6b105fd82e2a414326d06ff',3205312),
                        ('IMG_20261008_124316.jpg','c17c4aa6bab6ec8a162e8730f016566ebd75edf3b9199234b4b9a1a3decd79aa',3222106)]:
    path=P/'photos-v62'/name
    assert path.stat().st_size == n and digest(path) == expected
dsac = next(r['result'] for r in session['result'] if r['name'] == 'observe_dsac_policy_trial.js')
assert dsac['counts']['errors'] == dsac['counts']['activeCalls'] == 0
assert dsac['counts']['entries']['cancel']['calls'] == 2
assert dsac['retainedListeners'] == 6 and dsac['detachRequested'] == 0
assert dsac['requiresProviderRestartBeforeScriptUnload'] and not dsac['stopNativeReads'] and not dsac['stopNativeCalls']
inputs=['snapshot-run-v62/messages.jsonl','snapshot-run-v62/session.json','v62-natural-wait-sequence.jsonl',
        'run_v62_natural_wait.py',app_name,'snapshot-v62-provider.log.final',
        'snapshot-combined-v62.js','v62-second-photo-pull.json','cleanup-v62-watch-20261008.json']
result={'passed':True,'trial':'v62','readOnly':True,'phoneAccess':False,
        'sourceFirmwareExecutedOnSourcePhone':False,
        'inputs':{n:{'sha256':digest(P/n),'bytes':(P/n).stat().st_size} for n in inputs},
        'originalDelay':{'enum':5,'name':'TRIPOD_CAM_FG','milliseconds':600000,
                         'enumNameStaticEvidence':'dsac-original-tripod-enum-audit.json',
                         'timerLine':ti,'delayLine':di,'timerFinishedUnixMs':timer['finishedUnixMs'],
                         'loadingLine':li,'loadingUnixMs':loading['timeUnixMs'],'actualTimerToLoadingMs':actual_wait_ms,
                         'loadingCameraTop':1,'loadingTaskIdRawU64':task_id,'loadingStorageCategoryRawU32':0,
                         'matchingSupport':matching_support,'firstSecondDelayDecisions':delay_calls,
                         'cancelCalls':cancel_calls,'noCancelDuringWait':True},
        'foregroundWait':{'start':start,'complete':complete,'home':home,'observations':observations,
                          'foregroundEvidence':'Each successful observation follows exact Camera current-focus assertion in audited automation; native loading independently reports cameraTop=1',
                          'noInputActionsDuringMeasuredWait':True},
        'secondFullSave':{'appLog':app_name,'full':full,'saved':saved,'saveTime':save_time,
                          'timerToSaveMs':unix_ms(save_time)-timer['finishedUnixMs'],
                          'loadingToSaveMs':unix_ms(save_time)-loading['timeUnixMs'],
                          'saveBeforeHomeMs':unix_ms(home['time'])-unix_ms(save_time)},
        'sourceFinalEntries':finals,'sourceFinalReturns':returns,'nativeReturns':native_returns,
        'dsacStop':dsac,'providerBefore':16818,'providerAfterOwnedRestart':'24809','cleanupErrors':[],
        'limits':['This measures original target DSAC scheduling while using the guarded source capture pipeline; source firmware matching is static ELF/config evidence only.',
                  'No policy, tripod state, metadata, argument or return value was changed by this observer.',
                  'Foreground checks are periodic and only prove the captured snapshots; the automation issues no input during the full measured interval.',
                  'A 600-second foreground delay is a measured behavior, not an interactive continuous-capture usability acceptance.',
                  'This checker validates JPEG identity; independent full decoding/visual review is recorded by the photo audit.',
                  'Original source realCCT semantic equivalence and the earlier v61 cold App SIGSEGV remain separate open issues.']}
(P/'v62-dsac-natural-foreground-audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'passed':True,'timerToLoadingMs':actual_wait_ms,'timerToSaveMs':result['secondFullSave']['timerToSaveMs'],
                  'saveBeforeHomeMs':result['secondFullSave']['saveBeforeHomeMs'],'sourceFinalCalls':len(finals),
                  'cleanupErrors':session['cleanup_errors'],'output':'v62-dsac-natural-foreground-audit.json'}))
