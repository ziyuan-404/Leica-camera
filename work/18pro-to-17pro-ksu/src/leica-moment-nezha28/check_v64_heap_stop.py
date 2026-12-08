#!/usr/bin/env python3
"""v64 same-provider original captures, ordinary fallback and retained Final shutdown: local evidence."""
import hashlib,json,re
from check_v55_heap_stop import ROOT,EV,PI,load_maps,containing

def main():
    names=['snapshot-run-v64/session.json','snapshot-run-v64/messages.jsonl','snapshot-combined-v64.js',
        'snapshot-v64-provider-before-stop.maps','snapshot-v64-provider.log','snapshot-v64-app.log','snapshot-v64-ordinary-app.log.final','snapshot-v64-provider.log.final']
    paths=[PI/n for n in names];s=json.loads(paths[0].read_text());assert s['script_sha256']==hashlib.sha256(paths[2].read_bytes()).hexdigest()=='ce3e51b53a4767b4bbb06c090107154162bcc0542dc427f040a1f4afaa7e608b'
    events=[dict(line=i+1,**r['payload']) for i,l in enumerate(paths[1].read_text().split('\n')) if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
    results={r['name']:r['result'] for r in s['result']};enters=[r for r in events if r.get('event')=='trial-component-stop-enter'];leaves=[r for r in events if r.get('event')=='trial-component-stop-leave']
    assert len(enters)==len(leaves)==len(results)==20
    for i,(a,b) in enumerate(zip(enters,leaves)):
        assert a['index']==b['index']==i and a['name']==b['name'] and a['line']<b['line'] and b['status']=='returned'
        if i<19:assert b['line']<enters[i+1]['line']
    f=results['legend_pruner_vtable_caller_trial.js'];c=f['counts']
    assert c['targetCalls']==3 and c['selected']==c['completed']==c['observedSourceEntries']==c['observedSourceReturns']==2 and c['skipped']==1 and c['active']==c['errors']==0
    assert f['activeAtDisable']=='0' and f['routingDisabled'] and f['slotPublished'] and f['slotPublicationAttempted']
    assert not f['targetCodePatched'] and not f['targetSlotRestored'] and f['sourceObserverRetained'] and not f['fullyDetached']
    assert f['retainedNativeHandles']==4 and set(f['residentHandles'])=={'libmetatagwrapper.so','libmialgoengine_custom.so','libnezha28_legend_final_selector.so','target-custom-NOLOAD'}
    assert f['requiresProviderRestartBeforeScriptUnload'] and not f['stopTargetReads'] and not f['stopTargetWrites'] and f['stopListenerDetachRequested']==0 and f['stopNativeReadsOnlyPinnedSelectorCounters']
    arm=next(r for r in events if r.get('event')=='legend-pruner-target-armed');loaded=next(r for r in events if r.get('event')=='legend-pruner-loaded')
    maps=load_maps(paths[3]);mapping=[]
    for name,address,path,execute in [('target Final',arm['targetFinal'],arm['targetPath'],True),('target data slot',arm['targetFinalSlot'],arm['targetPath'],False),
        ('native selector',arm['nativeSelector'],loaded['selectorPath'],True),('source Final',loaded['sourceFinal'],loaded['sourcePath'],True)]:
        row=containing(maps,address);assert row and row['path']==path and 'r' in row['protection'] and ('x' in row['protection'])==execute,(name,row)
        mapping.append(dict(name=name,address=address,mapping=row))
    request=results['legend_offcam_preprocess_abi_jpeg_trial.js'];mia=results['legend_offcam_miaparams_abi_trial.js']
    assert request['counts']['requestBridged']==request['counts']['requestReturned']==14 and request['counts']['bridged']==request['counts']['returned']==3
    assert mia['counts']['bridged']==mia['counts']['returned']==14 and request['active']==request['errors']==mia['active']==mia['errors']==0
    b=(ROOT/'src/leica-moment-nezha28/legend_offcam_preprocess_abi_jpeg_trial.js').read_text();mb=(ROOT/'src/leica-moment-nezha28/legend_offcam_miaparams_abi_trial.js').read_text()
    assert 'requestDestroy(this.shadow);counts.requestReturned++;' in b and 'destroy(this.shadow);counts.returned++;' in b and 'destroy(this.shadow);counts.returned++;' in mb
    jpeg=[r for r in events if r.get('event')=='offcam-request-abi-return' and r.get('module')=='com.xiaomi.plugin.offcamjpeg.so']
    diag=[r for r in events if r.get('event')=='offcam-jpeg-request-caller-diagnostic'];assert len(jpeg)==len(diag)==2
    assert all(r['caller']=='0x11edec' and r['privateOwner']==r['privatePointer']=='0x0' and r['status']==0 for r in jpeg)
    assert all(r['currentEntryModule']['offset']=='0x20548' and r['rawCaller']['offset']=='0x11edec' and r['originalFilterAllows'] and r['rawReturn']==r['strippedReturn'] and r['adjacentWord78']['read'] and int(r['adjacentWord78']['value'],16)!=0 for r in diag)
    prop=results['observe_chi_jpeg_property_trial.js'];assert prop['counts']['jpegCreates']==prop['counts']['jpegDestroys']==prop['counts']['destroyReturns']==3 and prop['counts']['errors']==0 and not prop['unreturnedDescriptors']
    destroys=[r for r in events if r.get('event')=='chi-jpeg-property-destroy-enter'];assert len(destroys)==3 and all(r['comparison']['creationObserved'] and not r['comparison']['changed'] for r in destroys)
    ldc=results['observe_ldc_abort_safe_stop_trial.js'];ds=ldc['detachSummary'];assert ds['total']==ds['detachRequested']==4 and ds['retained']==ds['retainedTotal']==0
    assert ds['fullyDetached'] and ds['requiresProviderRestartBeforeScriptUnload']
    for r in ds['rows']:
        assert r['action']=='detach-requested' and r['entryMapped'] and r['entryExecutable'] and r['moduleIdentityMatches'] and not r['currentBuildIdRead']
        row=containing(maps,r['entry']);assert row and row['path']==r['installedPath'] and 'r' in row['protection'] and 'x' in row['protection']
    assert ldc['counts']['requests']==ldc['counts']['assertions']==ldc['counts']['aborts']==0
    errors=[r for r in events if r.get('event')=='ldc-abort-observer-error'];assert len(errors)==ldc['counts']['errors']==1 and errors[0]['stage']=='install-abort' and errors[0]['error']=='Error: Wrong entry abort'
    preview=results['observe_legend_preview_ranges_trial.js'];pc=preview['counts'];assert pc['errors']==pc['activeV1']==pc['activeLinkOverflow']==0
    for kind in ['v1','candy']:
        row=pc['entries'][kind];assert row['calls']==row['returns']==row['zeroReturns']==1642 and row['nonzeroReturns']==row['readErrors']==0 and row['mode1Calls']==row['mode1Returns']==1640
        assert row['byModeLegend']['preview:1']==1377 and row['byModeLegend']['preview:2']==263 and row['byModeLegend']['snapshot:1']==row['byModeLegend']['snapshot:2']==1
    dsac=results['observe_dsac_policy_trial.js']
    for obj,n in [(preview,3),(dsac,6)]:assert obj['retainedListeners']==n and obj['detachRequested']==0 and not obj['fullyDetached'] and obj['requiresProviderRestartBeforeScriptUnload'] and not obj['stopNativeReads'] and not obj['stopNativeCalls']
    faults=[dict(line=i+1,text=l) for i,l in enumerate(paths[4].read_text(errors='replace').split('\n')) if re.search('Fatal signal|Scudo ERROR|gum_memory_patch_code',l)];assert not faults
    app=[]
    for path in paths[5:7]:
        app.extend(dict(file=path.name,line=i+1,text=l) for i,l in enumerate(path.read_text(errors='replace').split('\n')) if 'saved image finished' in l or ('getItemByPath' in l and 'fullImageReceived = 1' in l))
    saves=[r for r in app if 'saved image finished' in r['text']];images={re.search(r'IMG_\d+_\d+',r['text']).group() for r in saves};assert len(images)==3 and 'IMG_20261008_131011' in images
    for name in images:assert any(name in r['text'] and 'fullImageReceived = 1' in r['text'] for r in app)
    assert s['provider_pid']==31181 and s['provider_after']=='10394' and s['provider_restarted_for_cleanup'] and not s['cleanup_errors'] and s['policy_before']==s['policy_after'] and s['enforcing']=='Enforcing'
    report=dict(passed=True,trial='v64',status='PASS two complete source captures plus one direct original ordinary fallback; all20 stops and owned restart',
        sources=[dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],stopEnters=enters,stopLeaves=leaves,
        finalStrongOwnershipStop=f,beforeStopActualMappings=mapping,requestBridge=request,miaParamsBridge=mia,jpegReturns=jpeg,jpegCallerDiagnostics=diag,jpegProperty=prop,descriptorDestroyEvidence=destroys,
        ldcStop=ldc,ldcStartupGuardRefusal=errors,staleRetentionThisTrial=False,preview=preview,dsacStrongOwnershipStop=dsac,appSavedImages=sorted(images),appEvidence=app,nativeFaultsInSavedLog=faults,
        cleanup={k:s[k] for k in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','policy_before','policy_after','enforcing']},
        separateAlgorithmProof='v64-original-final-data-route-audit.json',
        limits=['Native Final active0 after one forwarded call supports that direct target call returned; source/target Final return type is void, no fabricated integer status.',
            'Only two source JPEG V1 requests are observed; ordinary capture JPEG lifecycle is independently observed through CHI, not assumed to pass that source V1 hook.',
            'LDC retained0/mapped branch in v64 differs from the actual stale3 branch already proven in v62.',
            'Data-slot/source listener/native handles remain retained until provider restart; this trial does not implement a persistent provider bootstrap or all native ABI wrappers.',
            'Maps prove path/range/protection at a snapshot, not fresh BuildID or atomic generation. Concurrent changes and earlier App cold-start/CHI defects are separate limits.',
            'No extra camera/zoom coverage or source-perfect pixels inferred. Original candy0 ignores GPU virtual return.'])
    out=EV/'v64-heap-stop-audit.json';out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print('PASS v64: Final selected2/forward1, Request14/Pre3/Mia14 D2, JPEG3 lifetimes, 20 stop returned, owned31181->10394');print(hashlib.sha256(out.read_bytes()).hexdigest())

if __name__=='__main__':main()
