#!/usr/bin/env python3
"""Pair GPU contract samples and conservatively associate root's zoom actions."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from check_legend_preview_original import ROOT

EV = ROOT/'evidence/leica-moment-nezha28'
PI = EV/'phone-integration'


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ZoneInfo('Asia/Shanghai'))
    return stamp.timestamp()*1000


def pairs(events):
    entries, returns = {}, {}
    for row in events:
        event = row.get('event')
        if event not in ('preview-gpu-contract-enter','preview-gpu-contract-return'):
            continue
        assert row.get('readOnly') is True
        key = (row['kind'],row['id'])
        target = entries if event.endswith('-enter') else returns
        assert key not in target, ('duplicate sample',key)
        target[key] = row
    assert set(returns) <= set(entries), 'Orphan return'
    result = []
    for key, entry in entries.items():
        returned = returns.get(key)
        if returned:
            for field in ['id','kind','thread','self','filter','mode','legend','frame','parameterMode','timeMs']:
                if field == 'filter':
                    assert entry['before']['filter'] == returned['before']['filter']
                else:
                    assert entry.get(field) == returned.get(field), (key,field)
            if entry['kind'] == 'process':
                assert returned['returnBoolean'] is None and returned['processReturnIsNotAStatus']
                assert returned['returnStatusMeaningful'] is False
            else:
                assert isinstance(returned['returnBoolean'],bool) and returned['returnStatusMeaningful'] is True
        result.append({'entry':entry,'return':returned})
    return result


def selfcheck():
    base = dict(kind='process',id=1,readOnly=True,thread=1,self='p',mode=1,legend=2,frame=0,parameterMode=3,
                timeMs=1000,before={'filter':'f'})
    enter = dict(event='preview-gpu-contract-enter',**base)
    leave = dict(event='preview-gpu-contract-return',**base,returnBoolean=None,processReturnIsNotAStatus=True,returnStatusMeaningful=False)
    assert len(pairs([enter,leave])) == 1 and pairs([enter])[0]['return'] is None
    for rows in [[leave],[enter,enter],[enter,dict(leave,returnBoolean=True)]]:
        try:
            pairs(rows)
        except AssertionError:
            pass
        else:
            raise AssertionError('Rejected invalid pair fixture')
    assert timestamp('2026-10-08T14:00:00') == timestamp('2026-10-08T14:00:00+08:00')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',default='v70')
    parser.add_argument('--messages',type=Path)
    parser.add_argument('--actions',type=Path)
    parser.add_argument('--clock',type=Path)
    parser.add_argument('--session',type=Path)
    parser.add_argument('--require-complete',action='store_true')
    parser.add_argument('--selfcheck',action='store_true')
    args = parser.parse_args()
    selfcheck()
    if args.selfcheck:
        print('PASS preview_gpu_live pair/negative/timestamp checks')
        return
    messages = args.messages or PI/f'snapshot-run-{args.trial}/messages.jsonl'
    events = []
    for line, text in enumerate(messages.read_text().splitlines(),1):
        row = json.loads(text)
        if isinstance(row.get('payload'),dict):
            events.append(dict(line=line,**row['payload']))
    sources = [messages]
    errors = [r for r in events if r.get('event') == 'preview-gpu-contract-error']
    ready = [r for r in events if r.get('event') == 'preview-gpu-contract-ready']
    sampled = pairs(events)
    actions_path = args.actions or PI/f'{args.trial}-zoom-actions.jsonl'
    clock_path = args.clock or PI/f'{args.trial}-clock-correlation.json'
    actions, intervals, clock = [],[],None
    if actions_path.exists() and clock_path.exists():
        sources += [actions_path,clock_path]
        actions = [json.loads(s) for s in actions_path.read_text().splitlines() if s]
        clock = json.loads(clock_path.read_text())
        low = (float(clock['deviceDate'])-clock['hostAfterEpochSeconds'])*1000
        high = (float(clock['deviceDate'])-clock['hostBeforeEpochSeconds'])*1000
        assert -5000 < low <= high < 5000
        clock.update(deviceAheadLowerBoundMs=low,deviceAheadUpperBoundMs=high)
        taps = [r for r in actions if r.get('action') == 'tap-zoom']
        m3 = [r['entry']['timeMs'] for r in sampled if r['entry']['mode'] == 1 and r['entry']['legend'] == 2]
        if taps and m3:
            intervals.append(dict(phase='initial1x',zoom='1x',startMs=min(m3),endMs=timestamp(taps[0]['time'])+low))
            for i,tap in enumerate(taps):
                intervals.append(dict(phase=f'zoom{i+1}',zoom=tap['target'],startMs=timestamp(tap['time'])+high+1000,
                    endMs=timestamp(taps[i+1]['time'])+low if i+1<len(taps) else max(m3)+1))
            for interval in intervals:
                interval['screenshots'] = []
                for action in actions:
                    if action.get('action') == 'screenshot':
                        when = timestamp(action['time'])
                        if when+low >= interval['startMs'] and when+high <= interval['endMs']:
                            image = PI/action['file']
                            interval['screenshots'].append({'file':action['file'],'exists':image.exists(),
                                'sha256':hashlib.sha256(image.read_bytes()).hexdigest() if image.exists() else None,
                                'pixelsAssessed':False})
    phases = {}
    for pair in sampled:
        row = pair['entry']
        phase = next((i['phase'] for i in intervals if row['mode']==1 and row['legend']==2 and i['startMs']<=row['timeMs']<i['endMs']),'unassigned')
        group = phases.setdefault(phase,{'sampleCounts':Counter(),'returns':Counter(),'configureBooleans':Counter(),
            'uploadBooleans':Counter(),'processCopyPredictions':0,'processGpuPredictions':0,'filters':{},'samples':[]})
        group['sampleCounts'][row['kind']] += 1
        returned = pair['return']
        if returned:
            group['returns'][row['kind']] += 1
            if row['kind'] in ('configure','upload'):
                group[row['kind']+'Booleans'][str(returned['returnBoolean'])] += 1
        if row['kind'] == 'process':
            group['processCopyPredictions' if row['before']['copyBranch'] else 'processGpuPredictions'] += 1
        group['filters'][row['before']['filter']] = row['before']
        group['samples'].append(pair)
    session_path = args.session or messages.with_name('session.json')
    totals, restoration = None,None
    if session_path.exists():
        sources.append(session_path)
        session = json.loads(session_path.read_text())
        def find_component(value):
            if isinstance(value,dict):
                if value.get('name') == 'observe_preview_gpu_contract_trial.js' and isinstance(value.get('result'),dict):
                    return value['result']
                for child in value.values():
                    found = find_component(child)
                    if found is not None:
                        return found
            elif isinstance(value,list):
                for child in value:
                    found = find_component(child)
                    if found is not None:
                        return found
            return None
        totals = find_component(session)
        if totals:
            assert totals['readOnly'] is True and totals['errors'] == 0
            assert totals['copyPredictions']+totals['gpuPredictions'] == totals['calls']['process']
            assert totals['details'] == len(sampled)
            if totals['stopped']:
                assert totals['active'] == 0 and totals['calls'] == totals['returns']
        restoration = {key:session.get(key) for key in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','enforcing']}
        restoration['policySame'] = session.get('policy_before') == session.get('policy_after')
    assert not errors, errors
    if args.require_complete:
        assert ready and sampled, 'No runtime identity or sampled calls'
        assert all(p['return'] is not None for p in sampled), 'Sample still in flight'
        assert intervals and all(phases.get(i['phase'],{}).get('sampleCounts',{}).get('process',0)>0 for i in intervals), 'Missing settled phase samples'
    out = EV/f'preview_gpu_{args.trial}_live_audit.json'
    report = {'passed':True,'trial':args.trial,'phoneTouched':False,'completeRequested':args.require_complete,
        'ready':ready,'sampleCount':len(sampled),'unreturnedSamples':sum(p['return'] is None for p in sampled),
        'clock':clock,'actions':actions,'intervals':intervals,'phases':phases,
        'runtimeTotals':totals,'restorationEvidence':restoration,
        'sources':[{'path':str(p),'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sources],
        'limits':['Copy/GPU values predict the original Process branch from guarded entry fields; no branch-body hook or pixels are observed.',
            'Process has no interpreted return status. Configure/upload bools are recorded separately.',
            'Runtime totals count all calls and returns; bool values are available only for sampled Configure/upload details.',
            'Samples are budgeted, not every frame. Root zoom actions do not establish per-frame physical sensor IDs.',
            'Screenshots are hashed only; visible color/grayscale acceptance needs a separate pixel audit.',
            'No clock/action files means samples stay unassigned; no cross-clock lens inference is made.',
            'GPU predicted or all byte-LUT triplets equal does not prove output pixels or full original preview equivalence.'],
        'actualGpuOutputProven':False,'allLensPreviewAccepted':False}
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'passed':True,'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
        'sampleCount':len(sampled),'phases':{k:{key:value for key,value in v.items() if key not in ('samples','filters')} for k,v in phases.items()}}))


if __name__ == '__main__':
    main()
