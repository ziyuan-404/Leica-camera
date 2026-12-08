#!/usr/bin/env python3
"""Read saved v62: real stale LDC retention, original preview, owned shadows and all stop returns."""
import hashlib,json,re
from check_v55_heap_stop import ROOT,EV,PI,load_maps,containing

def main():
    names=['snapshot-run-v62/session.json','snapshot-run-v62/messages.jsonl','snapshot-combined-v62.js',
           'snapshot-v62-provider.log.final','snapshot-v62-app.log.final','v62-natural-wait-sequence.jsonl',
           'snapshot-v62-provider-natural-550s.maps','snapshot-v62-provider-natural-600s.maps','snapshot-v62-provider-natural-650s.maps',
           'cleanup-v62-watch-20261008.json']
    paths=[PI/n for n in names];session=json.loads(paths[0].read_text())
    assert session['script_sha256']==hashlib.sha256(paths[2].read_bytes()).hexdigest()=='346de41538d02f588d20fe8f608f74913ab9c3d8d171a0e6812f8fa26707807c'
    events=[dict(line=i+1,**r['payload']) for i,l in enumerate(paths[1].read_text().split('\n')) if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
    results={r['name']:r['result'] for r in session['result']}
    enters=[r for r in events if r.get('event')=='trial-component-stop-enter'];leaves=[r for r in events if r.get('event')=='trial-component-stop-leave']
    assert len(enters)==len(leaves)==len(results)==20
    for i,(a,b) in enumerate(zip(enters,leaves)):
        assert a['index']==b['index']==i and a['name']==b['name'] and a['line']<b['line'] and b['status']=='returned'
        if i<19:assert b['line']<enters[i+1]['line']
    ldc=results['observe_ldc_abort_safe_stop_trial.js'];summary=ldc['detachSummary'];retained=[r for r in summary['rows'] if r['action']=='retained']
    assert summary['total']==4 and summary['detachRequested']==1 and summary['retained']==summary['retainedTotal']==3
    assert not summary['fullyDetached'] and summary['requiresProviderRestartBeforeScriptUnload']
    assert {r['stage'] for r in retained}=={'ldc-v1','ldc-assert-input','ldc-assert-output'}
    assert all(r['moduleBase']=='0x6dd72c0000' and not r['entryMapped'] and r['currentRange'] is None and not r['entryExecutable'] for r in retained)
    assert all(r['moduleIdentityMatches'] and not r['currentBuildIdRead'] for r in retained) # cached module identity alone is insufficient.
    ready=[r for r in events if r.get('event')=='ldc-abort-observer-module-ready' and r['stage']=='ldc-v1']
    removed=[r for r in events if r.get('event')=='ldc-abort-observer-module-removed'];assert len(ready)==3 and len(removed)==2
    assert ready[-1]['base']=='0x6dd72c0000' and not any(r['base']==ready[-1]['base'] for r in removed)
    maps={n:load_maps(PI/n) for n in names if n.endswith('.maps')}
    for rows in maps.values():
        assert not any('com.xiaomi.plugin.ldc.so' in r['path'] for r in rows)
        assert all(containing(rows,r['entry']) is None for r in retained)
    cxa=[r for r in summary['rows'] if r['action']=='detach-requested'];assert len(cxa)==1 and cxa[0]['stage']=='cxa-throw' and cxa[0]['entryExecutable']
    for rows in maps.values():
        found=containing(rows,cxa[0]['entry']);assert found and found['path']==cxa[0]['installedPath'] and 'r' in found['protection'] and 'x' in found['protection']
    errors=[r for r in events if r.get('event')=='ldc-abort-observer-error'];assert len(errors)==1 and errors[0]['stage']=='install-abort' and errors[0]['error']=='Error: Wrong entry abort'
    assert ldc['counts']['errors']==1 and ldc['counts']['aborts']==ldc['counts']['assertions']==ldc['counts']['requests']==0
    request=results['legend_offcam_preprocess_abi_jpeg_trial.js'];mia=results['legend_offcam_miaparams_abi_trial.js']
    assert request['counts']['requestBridged']==request['counts']['requestReturned']==18
    assert request['counts']['bridged']==request['counts']['returned']==2
    assert mia['counts']['bridged']==mia['counts']['returned']==14
    assert request['active']==request['errors']==mia['active']==mia['errors']==0
    # Aggregate returned counters are incremented only after the corresponding synchronous shadow destructor returns.
    bridge=(ROOT/'src/leica-moment-nezha28/legend_offcam_preprocess_abi_jpeg_trial.js').read_text()
    miacode=(ROOT/'src/leica-moment-nezha28/legend_offcam_miaparams_abi_trial.js').read_text()
    assert 'requestDestroy(this.shadow);counts.requestReturned++;' in bridge and 'destroy(this.shadow);counts.returned++;' in bridge and 'destroy(this.shadow);counts.returned++;' in miacode
    jpeg=[r for r in events if r.get('event')=='offcam-request-abi-return' and r.get('module')=='com.xiaomi.plugin.offcamjpeg.so']
    diag=[r for r in events if r.get('event')=='offcam-jpeg-request-caller-diagnostic']
    assert len(jpeg)==len(diag)==2 and all(r['privateOwner']=='0x0' and r['privatePointer']=='0x0' and r['caller']=='0x11edec' and r['status']==0 for r in jpeg)
    assert all(r['currentEntryModule']['offset']=='0x20548' and r['rawCaller']['offset']=='0x11edec' and r['originalFilterAllows'] and r['rawReturn']==r['strippedReturn'] and r['adjacentWord78']['read'] and int(r['adjacentWord78']['value'],16)!=0 for r in diag)
    prop=results['observe_chi_jpeg_property_trial.js'];assert prop['counts']['jpegCreates']==prop['counts']['jpegDestroys']==prop['counts']['destroyReturns']==2 and prop['counts']['errors']==0 and not prop['unreturnedDescriptors']
    destroys=[r for r in events if r.get('event')=='chi-jpeg-property-destroy-enter'];assert len(destroys)==2 and {r['id'] for r in destroys}=={23,28} and all(not r['comparison']['changed'] for r in destroys)
    final=results['legend_pruner_custom_trial.js'];assert final['counts']['selected']==final['counts']['completed']==final['counts']['observedSourceEntries']==final['counts']['observedSourceReturns']==2 and final['counts']['active']==final['counts']['errors']==0
    namespace=results['nezha28_m9_namespace_load.js'];assert namespace['errors']==0
    for k in ['legendST-process-v1:0','DIPS-Init:0','DIPS-Run:0','DIPS-Unit:0']:assert namespace['counts'][k]==2
    preview=results['observe_legend_preview_ranges_trial.js'];counts=preview['counts'];assert counts['errors']==counts['activeV1']==counts['activeLinkOverflow']==0
    for kind in ['v1','candy']:
        c=counts['entries'][kind];assert c['calls']==c['returns']==c['zeroReturns']==1581 and c['nonzeroReturns']==c['readErrors']==0
        assert c['mode1Calls']==c['mode1Returns']==1579 and c['byModeLegend']['preview:1']==1417 and c['byModeLegend']['preview:2']==162 and c['byModeLegend']['snapshot:1']==2
    binding=next(r for r in events if r.get('event')=='legend-preview-algorithm-binding');assert binding['sourceIdentityMatches'] and binding['actualBuildId']=='4b794e016e909081d93161413cabdf485587e7ba' and binding['owner']['offset']=='0xa0a80'
    dsac=results['observe_dsac_policy_trial.js']
    for obj,n in [(preview,3),(dsac,6)]:assert obj['retainedListeners']==n and obj['detachRequested']==0 and not obj['fullyDetached'] and obj['requiresProviderRestartBeforeScriptUnload'] and not obj['stopNativeReads'] and not obj['stopNativeCalls']
    faults=[dict(line=i+1,text=l) for i,l in enumerate(paths[3].read_text(errors='replace').split('\n')) if re.search(r'Fatal signal|Scudo ERROR|gum_memory_patch_code',l)];assert not faults
    app=[dict(line=i+1,text=l) for i,l in enumerate(paths[4].read_text(errors='replace').split('\n')) if 'saved image finished' in l or ('fullImageReceived = 1' in l and 'getItemByPath' in l)]
    saves=[r for r in app if 'saved image finished' in r['text']];assert len(saves)==2
    for r in saves:
        image=re.search(r'IMG_\d+_\d+',r['text']).group();assert any(image in a['text'] and 'fullImageReceived = 1' in a['text'] for a in app)
    assert session['provider_pid']==16818 and session['provider_after']=='24809' and session['provider_restarted_for_cleanup'] and not session['cleanup_errors'] and session['policy_before']==session['policy_after'] and session['enforcing']=='Enforcing'
    watch=json.loads(paths[-1].read_text());assert watch['watchGone'] and watch['ownedMounts']==watch['forward']=='' and watch['provider']=='25508' and watch['enforcing']=='Enforcing' and watch['policy'].startswith(session['policy_after']) and watch['chi'].startswith('122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda')
    audit=dict(passed=True,trial='v62',status='PASS actual three stale LDC listeners retained through owned provider restart; all20 stops returned',
        sources=[dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
        stopEnters=enters,stopLeaves=leaves,ldcReady=ready,ldcRemoved=removed,ldcStartupGuardRefusal=errors,ldcStop=ldc,staleRetentionActuallyExercised=True,
        requestBridge=request,miaParamsBridge=mia,jpegReturns=jpeg,jpegCallerDiagnostics=diag,jpegProperty=prop,descriptorDestructionEvidence=destroys,
        nativeFinal=final,originalST=namespace,preview=preview,algorithmBinding=binding,dsacStrongOwnershipStop=dsac,appEvidence=app,nativeFaultsInSavedLog=faults,
        cleanup={k:session[k] for k in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','policy_before','policy_after','enforcing']},watchCleanup=watch,
        limits=['This is the first actual stale-retention branch test, not proof that all concurrent Gum transactions or original onRemoved races are eliminated.',
                'Final stale LDC load lacks a removed event; exact unload thread/time is not known. Cached Module path/base is not a live mapping or fresh BuildID.',
                'Natural foreground save timing/DSAC producer association is independently audited by compose; no force-stop is represented here.',
                'Original candy0 proves filter virtual dispatch, not its ignored GPU result or source-perfect pixels.',
                'Older unidentified CHI heap writer and separate App cold-start signal11 are not proved resolved by this provider window.'])
    output=EV/'v62-heap-stop-audit.json';output.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    print('PASS v62: stale LDC retained3, 20 returned stops, Request18/PreProcess2/Mia14 D2 completed, original preview1579+snapshot2, owned restart')
    print(hashlib.sha256(output.read_bytes()).hexdigest())

if __name__=='__main__':main()
