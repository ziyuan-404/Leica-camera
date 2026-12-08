#!/usr/bin/env python3
"""v65 original capture/preview counters and shutdown; lens preview remains negative."""
import hashlib,json,re
from check_v55_heap_stop import ROOT,EV,PI

def main():
 names=['snapshot-run-v65/session.json','snapshot-run-v65/messages.jsonl','snapshot-combined-v64.js','snapshot-v65-provider.log','snapshot-v65-app.log','v65-capture-actions.jsonl','v65-preview-param-phone-identities.json']
 paths=[PI/n for n in names];s=json.loads(paths[0].read_text())
 assert s['script_sha256']==hashlib.sha256(paths[2].read_bytes()).hexdigest()=='ce3e51b53a4767b4bbb06c090107154162bcc0542dc427f040a1f4afaa7e608b'
 events=[dict(line=i+1,**r['payload'])for i,l in enumerate(paths[1].read_text().split('\n'))if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
 results={r['name']:r['result']for r in s['result']};enters=[r for r in events if r.get('event')=='trial-component-stop-enter'];leaves=[r for r in events if r.get('event')=='trial-component-stop-leave']
 assert len(enters)==len(leaves)==len(results)==20
 for i,(a,b)in enumerate(zip(enters,leaves)):
  assert a['index']==b['index']==i and a['name']==b['name']and b['status']=='returned'and a['line']<b['line']
  if i<19:assert b['line']<enters[i+1]['line']
 f=results['legend_pruner_vtable_caller_trial.js'];c=f['counts']
 assert c['targetCalls']==c['selected']==c['completed']==c['observedSourceEntries']==c['observedSourceReturns']==2 and c['skipped']==c['active']==c['errors']==0
 assert f['activeAtDisable']=='0'and f['routingDisabled']and f['slotPublished']and not f['targetCodePatched']and not f['targetSlotRestored']and f['sourceObserverRetained']and not f['fullyDetached']and f['retainedNativeHandles']==4 and not f['stopTargetReads']and not f['stopTargetWrites']and f['stopListenerDetachRequested']==0
 final=[r for r in events if r.get('event')=='legend-pruner-source-final-enter'];monopan=[r for r in events if r.get('event')=='legend-original-return'and r.get('stage')=='MonopanProcess'];film=[r for r in events if r.get('event')=='legend-original-return'and r.get('stage')=='filmnoise-v1']
 assert len(final)==len(monopan)==len(film)==2 and all(r['name']=='legendmonopansnapshot'for r in final)and all(r['status']==0 for r in monopan+film)
 graphs=[r for r in events if r.get('event')=='legend-snapshot-graph'and r.get('type')==0 and r['metadata'].get('legend')==2]
 assert any('Camera_3_'in r['metadata'].get('signature','')and r['after'].endswith('/legendmonopansnapshot.json')for r in graphs)
 assert any('Camera_4_'in r['metadata'].get('signature','')and r['after'].endswith('/legendmonopansnapshot.json')for r in graphs)
 request=results['legend_offcam_preprocess_abi_jpeg_trial.js'];mia=results['legend_offcam_miaparams_abi_trial.js']
 assert request['counts']['requestBridged']==request['counts']['requestReturned']==14 and request['counts']['bridged']==request['counts']['returned']==2
 assert mia['counts']['bridged']==mia['counts']['returned']==12 and request['active']==request['errors']==mia['active']==mia['errors']==0
 b=(ROOT/'src/leica-moment-nezha28/legend_offcam_preprocess_abi_jpeg_trial.js').read_text();mb=(ROOT/'src/leica-moment-nezha28/legend_offcam_miaparams_abi_trial.js').read_text()
 assert 'requestDestroy(this.shadow);counts.requestReturned++;'in b and 'destroy(this.shadow);counts.returned++;'in b and 'destroy(this.shadow);counts.returned++;'in mb
 jpeg=[r for r in events if r.get('event')=='offcam-request-abi-return'and r.get('module')=='com.xiaomi.plugin.offcamjpeg.so'];diag=[r for r in events if r.get('event')=='offcam-jpeg-request-caller-diagnostic'];assert len(jpeg)==len(diag)==2
 assert all(r['caller']=='0x11edec'and r['privateOwner']==r['privatePointer']=='0x0'and r['status']==0 for r in jpeg)
 assert all(r['currentEntryModule']['offset']=='0x20548'and r['rawCaller']['offset']=='0x11edec'and r['originalFilterAllows']and r['rawReturn']==r['strippedReturn']and r['adjacentWord78']['read']and int(r['adjacentWord78']['value'],16)!=0 for r in diag)
 prop=results['observe_chi_jpeg_property_trial.js'];assert prop['counts']['jpegCreates']==prop['counts']['jpegDestroys']==prop['counts']['destroyReturns']==2 and prop['counts']['errors']==0 and not prop['unreturnedDescriptors']
 destroys=[r for r in events if r.get('event')=='chi-jpeg-property-destroy-enter'];assert len(destroys)==2 and all(r['comparison']['creationObserved']and not r['comparison']['changed']for r in destroys)
 ldc=results['observe_ldc_abort_safe_stop_trial.js'];ds=ldc['detachSummary'];assert ds['total']==ds['detachRequested']==1 and ds['retained']==ds['retainedTotal']==0 and ds['fullyDetached']
 assert ds['rows'][0]['stage']=='cxa-throw'and ds['rows'][0]['entryMapped']and ds['rows'][0]['entryExecutable']and ds['rows'][0]['action']=='detach-requested'
 assert ldc['counts']['requests']==ldc['counts']['returns']==ldc['counts']['assertions']==ldc['counts']['aborts']==ldc['counts']['throws']==0
 errors=[r for r in events if r.get('event')=='ldc-abort-observer-error'];assert len(errors)==ldc['counts']['errors']==1 and errors[0]['stage']=='install-abort'and errors[0]['error']=='Error: Wrong entry abort'
 preview=results['observe_legend_preview_ranges_trial.js'];pc=preview['counts'];assert pc['errors']==pc['activeV1']==pc['activeLinkOverflow']==0
 for kind in ['v1','candy']:
  r=pc['entries'][kind];assert r['calls']==r['returns']==r['zeroReturns']==2799 and r['nonzeroReturns']==r['readErrors']==0 and r['mode1Calls']==r['mode1Returns']==2797 and r['byModeLegend']['preview:2']==2797 and r['byModeLegend']['snapshot:2']==2 and r['details']==2
 dsac=results['observe_dsac_policy_trial.js']
 for obj,n in [(preview,3),(dsac,6)]:assert obj['retainedListeners']==n and obj['detachRequested']==0 and not obj['fullyDetached']and obj['requiresProviderRestartBeforeScriptUnload']and not obj['stopNativeReads']and not obj['stopNativeCalls']
 binding=next(r for r in events if r.get('event')=='legend-preview-algorithm-binding');assert binding['sourceIdentityMatches']and binding['owner']['offset']=='0xa0a80'
 details=[r for r in events if r.get('event')in ['legend-preview-original-enter','legend-preview-original-return','legend-preview-original-enabled']];assert len(details)==10 and {r.get('self')for r in details}=={'0xb400006ec6d6b610'}
 faults=[dict(line=i+1,text=l)for i,l in enumerate(paths[3].read_text(errors='replace').split('\n'))if re.search('Fatal signal|Scudo ERROR|gum_memory_patch_code',l)];assert not faults
 app=[dict(file=paths[4].name,line=i+1,text=l)for i,l in enumerate(paths[4].read_text(errors='replace').split('\n'))if 'saved image finished'in l or('getItemByPath'in l and 'fullImageReceived = 1'in l)]
 images=['IMG_20261008_131509','IMG_20261008_131648']
 for image in images:assert any(image in r['text']and 'saved image finished'in r['text']for r in app)and any(image in r['text']and 'fullImageReceived = 1'in r['text']for r in app)
 actions=[json.loads(l)for l in paths[5].read_text().split('\n')if l];shots=[r for r in actions if r.get('action')=='shutter'];assert [r['verifiedZoom']for r in shots]==['0.7x','5x']and all(r['verifiedMode']=='M3'and r['provider']=='11885'for r in shots)
 assert s['provider_pid']==11885 and s['provider_after']=='24139'and s['provider_restarted_for_cleanup']and not s['cleanup_errors']and s['policy_before']==s['policy_after']and s['enforcing']=='Enforcing'
 report=dict(passed=True,trial='v65',status='Native original M3 capture/heap/20stop pass; non-main-lens M3 preview remains negative, no full acceptance',sources=[dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())for p in paths],stopEnters=enters,stopLeaves=leaves,finalStrongOwnershipStop=f,sourceFinalEntries=final,sourceMonopanReturns=monopan,sourceFilmnoiseReturns=film,sourceSnapshotGraphs=graphs,requestBridge=request,miaParamsBridge=mia,jpegReturns=jpeg,jpegCallerDiagnostics=diag,jpegProperty=prop,descriptorDestroyEvidence=destroys,ldcStop=ldc,ldcStartupGuardRefusal=errors,preview=preview,sourceAlgorithmBinding=binding,initial1xPreviewDetails=details,dsacStrongOwnershipStop=dsac,appSavedImages=images,appEvidence=app,captureActions=shots,nativeFaultsInSavedLog=faults,cleanup={k:s[k]for k in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','policy_before','policy_after','enforcing']},limits=['Preview detailed event budget was exhausted at initial 1x. Global V1/candy2799 totals cannot assign source dispatch or status to 0.7x/5x separately.','Equal V1/candy counts are aggregate, not a per-frame trace; source V1 may retry candy.','Root observed M3 0.7x/5x/reapply5x colored preview; positive snapshot source Final/Monopan/full-save cannot replace preview acceptance.','Source candy0 ignores GPU virtual return. No GPU result or source-perfect pixel guarantee.','LDC errors1 is exact global abort identity guard refusal; not zero errors, not a native LDC algorithm failure.','No before-stop maps file was captured in this trial; runtime installation/stop reports do not provide fresh per-module BuildID or atomic generation.','Original source parameter staged SHA was separately verified by root. Absence in older M9-only manifest is not a missing-file cause.','Old CHI heap race and App cold-start issues are not declared universally fixed.'])
 out=EV/'v65-preview-heap-stop-audit.json';out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print('PASS v65 bounded native/heap/stop; preview colored at non-main lenses remains FAIL');print(hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':main()
