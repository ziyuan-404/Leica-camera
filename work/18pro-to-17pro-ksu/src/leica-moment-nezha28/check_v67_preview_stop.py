#!/usr/bin/env python3
"""v67 preview-only shutdown snapshot: active frame retained, not declared drained."""
import hashlib,json,re
from check_v55_heap_stop import ROOT,EV,PI,load_maps,containing

def main():
 names=['snapshot-run-v67/session.json','snapshot-run-v67/messages.jsonl','snapshot-combined-v66.js','snapshot-v67-provider-before-stop.maps','cleanup-v67-watch-20261008.json','snapshot-v67-provider.log','snapshot-v67-provider.log.final','snapshot-v67-app.log','snapshot-v67-app.log.final']
 paths=[PI/n for n in names];s=json.loads(paths[0].read_text());assert s['script_sha256']==hashlib.sha256(paths[2].read_bytes()).hexdigest()=='111552c9551d390103b7f8122ef604496a1d271157cb73a1e645df890387de9b'
 events=[dict(line=i+1,**r['payload'])for i,l in enumerate(paths[1].read_text().split('\n'))if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
 results={r['name']:r['result']for r in s['result']};enter=[r for r in events if r.get('event')=='trial-component-stop-enter'];leave=[r for r in events if r.get('event')=='trial-component-stop-leave'];assert len(enter)==len(leave)==len(results)==20
 for i,(a,b)in enumerate(zip(enter,leave)):
  assert a['index']==b['index']==i and a['name']==b['name']and b['status']=='returned'and a['line']<b['line']
  if i<19:assert b['line']<enter[i+1]['line']
 preview=results['observe_legend_preview_timeline_trial.js'];pc=preview['counts'];assert pc['errors']==pc['activeLinkOverflow']==0 and pc['activeV1']==1
 for kind in ['v1','candy']:
  r=pc['entries'][kind];assert r['calls']==r['mode1Calls']==r['selectedCalls']==r['byModeLegend']['preview:2']==903 and r['returns']==r['mode1Returns']==r['zeroReturns']==r['returnsByModeLegend']['preview:2']==902 and r['nonzeroReturns']==r['readErrors']==0
 assert preview['retainedListeners']==3 and preview['detachRequested']==0 and not preview['fullyDetached']and preview['requiresProviderRestartBeforeScriptUnload']and not preview['stopNativeReads']and not preview['stopNativeCalls']
 code=(ROOT/'src/leica-moment-nezha28/observe_legend_preview_timeline_trial.js').read_text();assert 'clearInterval(timelineTimer);timelineTimer=null;}return timelineOriginalStop()'in code
 bins=[r for r in events if r.get('event')=='legend-preview-time-bin'];assert len(bins)==28 and max(r['line']for r in bins)<enter[0]['line']
 f=results['legend_pruner_vtable_caller_trial.js'];assert all(v==0 for v in f['counts'].values())and f['activeAtDisable']=='0'and f['routingDisabled']and f['slotPublished']and not f['targetCodePatched']and not f['targetSlotRestored']and f['sourceObserverRetained']and f['retainedNativeHandles']==4 and not f['fullyDetached']
 request=results['legend_offcam_preprocess_abi_jpeg_trial.js'];mia=results['legend_offcam_miaparams_abi_trial.js'];assert request['active']==request['errors']==mia['active']==mia['errors']==0
 assert all(v==0 for v in request['counts'].values())and all(v==0 for v in mia['counts'].values())
 prop=results['observe_chi_jpeg_property_trial.js'];assert prop['counts']['jpegCreates']==prop['counts']['jpegDestroys']==prop['counts']['destroyReturns']==prop['counts']['errors']==0 and not prop['unreturnedDescriptors']
 ldc=results['observe_ldc_abort_safe_stop_trial.js'];ds=ldc['detachSummary'];assert ds['total']==ds['detachRequested']==4 and ds['retained']==ds['retainedTotal']==0 and ds['fullyDetached']
 maps=load_maps(paths[3]);matched=[]
 for r in ds['rows']:
  assert r['action']=='detach-requested'and r['entryMapped']and r['entryExecutable']and r['moduleIdentityMatches']and not r['currentBuildIdRead']
  m=containing(maps,r['entry']);assert m and m['path']==r['installedPath']and 'r'in m['protection']and 'x'in m['protection'];matched.append(dict(stage=r['stage'],entry=r['entry'],mapping=m))
 errs=[r for r in events if r.get('event')=='ldc-abort-observer-error'];assert len(errs)==ldc['counts']['errors']==1 and errs[0]['stage']=='install-abort'and errs[0]['error']=='Error: Wrong entry abort'
 assert ldc['counts']['requests']==ldc['counts']['returns']==ldc['counts']['assertions']==ldc['counts']['aborts']==ldc['counts']['throws']==0
 dsac=results['observe_dsac_policy_trial.js'];assert dsac['retainedListeners']==6 and dsac['detachRequested']==0 and not dsac['fullyDetached']and not dsac['stopNativeReads']and not dsac['stopNativeCalls']
 assert s['provider_pid']==26513 and s['provider_after']=='31529'and s['provider_restarted_for_cleanup']and not s['cleanup_errors']and s['policy_before']==s['policy_after']and s['enforcing']=='Enforcing'
 cleanup=json.loads(paths[4].read_text());assert cleanup['provider']=='32218'and cleanup['watchGone']and cleanup['ownedMounts']==cleanup['forward']==''and cleanup['enforcing']=='Enforcing'and cleanup['policy'].split()[0]==s['policy_after']and cleanup['chi'].split()[0]=='122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda'
 coverage=[]
 for p in paths[5:]:
  lines=[dict(line=i+1,text=l)for i,l in enumerate(p.read_text(errors='replace').split('\n'))if re.match(r'\d\d-\d\d ',l)]
  faults=[r for r in lines if re.search('Fatal signal|Scudo ERROR|gum_memory_patch_code',r['text'])];assert not faults
  coverage.append(dict(file=p.name,first=lines[0],last=lines[-1],faultsInSavedLines=faults,continuousStreamingClaimed=False))
 report=dict(passed=True,trial='v67',status='All20 stop functions returned; one preview frame in flight at snapshot retained until owned restart, not fully drained',sources=[dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())for p in paths],stopEnters=enter,stopLeaves=leave,preview=preview,previewFramesFullyDrained=False,finalStrongOwnershipStop=f,requestBridge=request,miaParamsBridge=mia,jpegObserver=prop,ldcStop=ldc,ldcStartupGuardRefusal=errs,beforeStopLdcActualMappings=matched,actualStaleRetentionCoveredThisTrial=False,dsacStrongOwnershipStop=dsac,savedLogCoverage=coverage,cleanupSession={k:s[k]for k in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','policy_before','policy_after','enforcing']},rootWatchCleanup=cleanup,limits=['Preview903entered/902returned is the stop snapshot, not proof that last frame failed or drained; listener ownership remains until provider restart.','All20 stop functions returned does not mean every listener detached or every Frida transaction/algorithm frame drained.','No captures in this preview-only trial; zero Request/Mia/JPEG/Final activity adds no new capture or deepclone regression coverage.','Short live logcat files end13:30:20; final dumps cover13:29:30..13:34:44. Saved native messages are the five-interval timeline evidence.','Maps prove path/RX ranges at one instant, not fresh BuildID or atomic lifetime generation.','Globalabort entry Wrongentry guard is an explicit observer error/refusal, not a nativeLDC operation error.','Non-main lens M3 preview remains colored in root visual review; this trial adds observation, not an algorithm fix.'])
 out=EV/'v67-preview-stop-audit.json';out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print('PASS v67 all20stop; one preview frame in-flight strongly retained until owned26513->31529, watch32218');print(hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':main()
