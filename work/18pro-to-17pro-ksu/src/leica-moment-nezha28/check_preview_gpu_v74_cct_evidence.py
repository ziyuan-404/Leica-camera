#!/usr/bin/env python3
"""Replay only saved V74 evidence. No phone, native execution, or latest-cache join."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from PIL import Image
from check_legend_preview_original import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    evidence = ROOT/'evidence/leica-moment-nezha28'
    pi = evidence/'phone-integration'
    messages = pi/'snapshot-run-v74/messages.jsonl'
    rows = []
    for number, line in enumerate(messages.read_text().splitlines(), 1):
        value = json.loads(line)
        payload = value.get('payload', value)
        if isinstance(payload, dict):
            rows.append((number, payload))
    def event(name):
        return [(n,r) for n,r in rows if r.get('event') == name]
    helpers = [r for _,r in event('m9-source-helper-metadata') if r.get('kind') == 'cct']
    videos = [r for _,r in event('m9-cct-videoexif-values')]
    bridges = [r for _,r in event('m9-cct-compatibility-applied')]
    before = [r for _,r in event('dips-plane-before')]
    after = [r for _,r in event('dips-plane-after')]
    assert len(helpers) == len(videos) == len(bridges) == len(before) == len(after) == 1
    original, video, bridge, dipsin, dipsout = helpers[0], videos[0], bridges[0], before[0], after[0]
    assert original['status'] == -1 and original['value'] == 0
    assert bridge['candidate'] == bridge['consumerOutput'] == 6230 and bridge['consumerReturn'] == 0
    assert bridge['helperOutputBytesWritten'] == 4 and not bridge['metadataWritten']
    vals = {v['kind']:v for v in video['values']}
    assert not vals['realCCT']['present'] and not vals['videoDebugAWBCCT']['present']
    assert vals['oldAWBCCT']['type'] == 1 and vals['oldAWBCCT']['count'] == 1
    assert vals['oldAWBCCT']['typedScalar'] == vals['oldAWB']['qcomFirst16']['cctRawU32At0c'] == 6230
    assert vals['oldAWB']['qcomFirst16']['allThreeGainsFinitePositive']
    assert video['metadata'] == bridge['metadata']
    assert original['thread'] == video['thread'] == bridge['thread'] == dipsin['thread'] == dipsout['thread'] == 32184
    assert dipsin['params']['word40'] == 6230 and dipsout['status'] == 0
    enters = {r['label']:r for _,r in event('m9-original-enter')}
    returned = {r['label']:r for _,r in event('m9-original-return')}
    assert len(enters) == len(returned) == 6 and set(enters) == set(returned)
    calls = []
    for label, entry in enters.items():
        leave = returned[label]
        assert entry['arguments'] == leave['arguments'] and entry['thread'] == leave['thread'] and entry['caller'] == leave['caller']
        assert leave['status'] == (1 if label == 'legendST-miviconnect' else 0)
        calls.append({'label':label,'thread':entry['thread'],'arguments':entry['arguments'],
                      'status':leave['status'],'elapsedMs':leave['elapsedMs']})
    sat_enter = event('sat-cct-producer-enter')
    sat_return = event('sat-cct-producer-return')
    enter_keys = Counter((r['kind'],r['id']) for _,r in sat_enter)
    return_keys = Counter((r['kind'],r['id']) for _,r in sat_return)
    assert enter_keys == return_keys and all(n == 1 for n in enter_keys.values())
    getter = [r for _,r in sat_return if r['kind'] == 'getter']
    process = [r for _,r in sat_return if r['kind'] == 'process']
    publish = [r for _,r in sat_return if r['kind'] == 'publish']
    assert len(getter) == 128
    assert all(r['originalInnerStatusRawS32'] == 0 and r['returnedBytesU32'] == 292 and r['outputSatEqualsManagerAfter'] for r in getter)
    assert all(r['sameManager'] and r['headerMatchesManagerAfter'] == {'sameCamera':True,'sameRequest':True} for r in process)
    associations = defaultdict(dict)
    for r in getter:
        manager = r['managerAfter']
        associations[(r['moduleGeneration'],manager['cameraIdU32'],manager['requestIdU64'])][manager['address']] = manager['satCctRawU32']
    duplicates = [{'moduleGeneration':k[0],'cameraIdU32':k[1],'requestIdU64':k[2],'managerRawSatValues':v}
                  for k,v in associations.items() if len(v)>1]
    provider_path = pi/'snapshot-v74-provider-capture.log'
    app_path = pi/'snapshot-v74-app-capture.log'
    provider = provider_path.read_text(errors='replace').splitlines()
    app = app_path.read_text(errors='replace').splitlines()
    model_rows = [{'line':i,'text':l} for i,l in enumerate(provider,1) if 'start init model name : styletrans_high.minn' in l]
    filename_rows = [{'line':i,'text':l} for i,l in enumerate(provider,1) if 'img_file_name: IMG_20261008_143901.jpg' in l]
    save_rows = [{'line':i,'text':l} for i,l in enumerate(app,1) if '[CAPTURE-END][IMG_20261008_143901.jpg] saved image finished' in l]
    assert len(model_rows) == len(filename_rows) == len(save_rows) == 1
    assert '14:39:11.435' in model_rows[0]['text'] and '14:39:15.124' in save_rows[0]['text']
    verify_path = pi/'v74-m9-photo-verification.json'
    verified = json.loads(verify_path.read_text())
    photo = pi/'IMG_20261008_143901.jpg'
    assert photo.stat().st_size == verified['bytes'] == 3280771
    assert sha(photo) == verified['sha256'] == '8b159f7e8f4360e859c7f0e59f5c90fa81a4cd25fba7c7e272049e354985fcfe'
    with Image.open(photo) as image:
        image.load()
        assert image.format == 'JPEG' and image.size == (3072,4096)
    session_path = messages.with_name('session.json')
    session = json.loads(session_path.read_text())
    stop = next(r['result'] for r in session['result'] if r['name'] == 'observe_sat_cct_producer_trial.js')
    assert stop['counts']['errors'] == 0
    assert session['provider_restarted_for_cleanup'] and not session['cleanup_errors']
    assert session['policy_before'] == session['policy_after'] and session['enforcing'] == 'Enforcing'
    cleanup_path = pi/'cleanup-v74-watch-20261008.json'
    cleanup = json.loads(cleanup_path.read_text())
    assert cleanup['watchGone'] and cleanup['ownedMounts'] == '' and cleanup['forward'] == ''
    report = {
        'passed': True, 'trial':'v74','offlineReplayOnly':True,'phoneTouched':False,
        'sourceFiles': {str(p): {'bytes':p.stat().st_size,'sha256':sha(p)} for p in [messages,session_path,provider_path,app_path,verify_path,photo,cleanup_path]},
        'originalConsumer': {'helper':original,'videoAndOldAwbRead':video,'compatibility':bridge},
        'originalProcessingPairs':calls,'dipsInput':dipsin,'dipsOutput':dipsout,
        'modelInitialization':model_rows,'modelFilename':filename_rows,'completeImageSave':save_rows,
        'photo':{'file':str(photo),'bytes':photo.stat().st_size,'sha256':sha(photo),'fullOfflineDecode':True,
                 'dimensions':[3072,4096],'phoneHostEqualAccordingToRootReceipt':verified['phoneHostEqual'],
                 'allOriginalColorEquivalenceProven':False},
        'sat':{'detailedPairs':len(sat_return),'pairsByKind':dict(Counter(r['kind'] for _,r in sat_return)),
               'getterLastFinishedUnixMs':max(r['finishedUnixMs'] for r in getter),'getterDetailBudget':128,
               'getterBudgetExhaustedBeforeFirstCaptureConsumer':True,
               'duplicateCameraRequestAcrossManagers':duplicates,'wholeRunStop':stop,
               'wholeRunFullyReturnedAtStop':stop['counts']['activeCalls']==0},
        'consumerProducerRequestAssociationProven':False,'newSourceCctEquivalenceProven':False,
        'opaqueDipsWord48':dipsin['requestWord48'],'opaqueDipsWord48IsAwbRequestIdProven':False,
        'phoneState':{'providerInitial':session['provider_pid'],'providerAfterSessionCleanup':session['provider_after'],
                      'providerAfterWatchCleanup':cleanup['provider'],'ownedWatchGone':cleanup['watchGone'],
                      'ownedMountsAfterWatchCleanup':cleanup['ownedMounts'],'enforcing':session['enforcing'],
                      'policySha256':session['policy_after']},
        'remainingUnknowns':[
            'The source realCCT and VideoExif consumer tags are absent; old AWB agreement does not prove source SAT equivalence.',
            'Getter sampling exhausted at 14:38:38.538, before source ST consumer at about14:39:11; latest-value joins are invalid.',
            'Repeated camera/request IDs across AWB managers require instance/session generation and OEM-to-consumer metadata mapping.',
            'DIPS requestWord48=90 and App frame99 are separate opaque domains; no producer join is justified.',
            'SAT stop snapshot has one active publish call; detailed pairs are complete, whole-run calls were not all returned at that snapshot.',
            'The consumer identity candidate records bounded raw tags only; SnapshotReqInfo members remain unclassified.',
            'A complete JPEG and successful original ST/DIPS statuses are not final original-style or all-lens acceptance.']}
    out = evidence/'preview_gpu_v74_cct_evidence.json'
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'passed':True,'output':str(out),'sha256':sha(out),'satPairs':len(sat_return),
                      'getterBudgetExhaustedBeforeConsumer':True,'wholeRunActiveAtStop':stop['counts']['activeCalls']}))


if __name__ == '__main__':
    main()
