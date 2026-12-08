#!/usr/bin/env python3
"""Frozen and runtime v64 Final data-slot/original algorithms proof. Local evidence only."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
S=ROOT/'src/leica-moment-nezha28'
E=ROOT/'evidence/leica-moment-nezha28'
P=E/'phone-integration'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[(i,json.loads(s).get('payload',{})) for i,s in enumerate((P/'snapshot-run-v64/messages.jsonl').read_text().splitlines(),1)]
session=json.loads((P/'snapshot-run-v64/session.json').read_text())
def selected(event):return [(i,r) for i,r in rows if r.get('event')==event]
def one(event):
    found=selected(event);assert len(found)==1,(event,len(found));return found[0]
manifest=json.loads((P/'snapshot-combined-v64.manifest.json').read_text())
previous=json.loads((P/'snapshot-combined-v63.manifest.json').read_text())
frozen=(P/'snapshot-combined-v64.js').read_text()
assert sha(P/'snapshot-combined-v64.js')==manifest['sha256']==session['script_sha256']=='ce3e51b53a4767b4bbb06c090107154162bcc0542dc427f040a1f4afaa7e608b'
assert len(manifest['components'])==len(session['result'])==20
old='legend_pruner_vtable_trial.js';new='legend_pruner_vtable_caller_trial.js'
assert sha(S/new)=='09b1f2178594f6141f43d1d4aeb676c130122bde1c80bf589cd3a8fbdfe4263e'
suffix=',rpc.exports.stop]);trialLoads.push(rpc.exports.load);})();\n'
block=lambda name:'(()=>{\n'+(S/name).read_text()+'\ntrialStops.push(['+json.dumps(name)+suffix
assert frozen.count(block(new))==1
assert frozen.replace(block(new),block(old),1)==(P/'snapshot-combined-v63.js').read_text()
assert [r for r in manifest['components'] if r['name']!=new]==[r for r in previous['components'] if r['name']!=old]
assert '0x98a84' not in frozen and frozen.count('0x98414')==1
arm_line,arm=one('legend-pruner-target-armed')
assert arm['targetBuildId']=='588a1d0e6fb12c85b4965a9c6953bb72'
assert arm['targetPath']=='/odm/lib64/libmialgoengine_custom.so'
assert arm['noLoadCallerBound'] and arm['noLoadFlags']==6
anchor=arm['namespaceAnchor'];base=int(anchor['base'],16)
assert anchor['path']==arm['targetPath'] and anchor['va']=='0x5ba0c'
assert int(anchor['address'],16)==int(arm['targetFinal'],16)==int(arm['targetHandleFinal'],16)==base+0x5ba0c
assert int(arm['targetVtableAddressPoint'],16)==base+0x64018
assert int(arm['targetFinalSlot'],16)==base+0x64048 and arm['slotOffset']==0x30
assert arm['targetOriginalIsDirect'] and not arm['targetCodePatched'] and arm['protectionRestored']
assert int(arm['targetNativeHandle'],16)!=0 and int(arm['nativeSelector'],16)!=0
assert not selected('legend-pruner-target-arm-error') and not selected('legend-pruner-read-error')
_,loaded=one('legend-pruner-loaded')
assert loaded['sourceBuildId']=='30642adbe0c90d1e7786bf5ed493b1bc'
assert loaded['selectorSha256']=='5148d2a54f9a48325a92bce461c777883344226e3b8f988cf04c89c14ac11a39'
enters=selected('legend-pruner-source-final-enter');returns=selected('legend-pruner-source-return')
assert len(enters)==len(returns)==2
assert {r['name'] for _,r in enters}=={'legendsnapshot','legendmonopansnapshot'}
for (ei,entry),(ri,ret) in zip(enters,returns):
    assert arm_line<ei<ri and entry['name']==ret['name'] and entry['thread']==ret['thread']
    assert entry['arguments']==ret['arguments'] and len(entry['arguments'])==6
    assert ret['sourceFunction']==entry['sourceFinal']==loaded['sourceFinal']
    assert ret['sourceReturnType']=='void' and ret['before']==entry['before']
    assert ret['afterSource']['metadata']==ret['before']['metadata']
    assert ret['afterSource']['metadataOwner']==ret['before']['metadataOwner']
    assert (ret['before']['throughPaths'],ret['before']['disabledPorts'])==(5,5)
    assert (ret['afterSource']['throughPaths'],ret['afterSource']['disabledPorts'])==(9,8)
native=[(i,r) for i,r in rows if r.get('event')=='m9-original-return']
for label in ['DIPS-Init','DIPS-Run','DIPS-Unit','legendST-process-v1']:
    matching=[(i,r) for i,r in native if r['label']==label]
    assert len(matching)==1 and matching[0][1]['status']==0
    assert returns[0][0]<matching[0][0]<enters[1][0]
mono=[(i,r) for i,r in rows if r.get('event')=='legend-original-return']
for stage in ['MonopanProcess','filmnoise-v1']:
    matching=[(i,r) for i,r in mono if r['stage']==stage]
    assert len(matching)==1 and matching[0][1]['status']==0 and matching[0][0]>returns[1][0]
expected={'tmc202_sw_v2','gtm133_ofe_v2','ltm21_ofe_v2','gamma152_ofe_v2','tdl13_ipe_v2',
          'ltm21_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','cv122_ipe_v2'}
colors=selected('original-color-selected');color_groups=[]
for profile in [7,8]:
    for context in [(36,118),(51,112)]:
        group=[(i,r) for i,r in colors if r['profile']==profile and dict(r['modes']).get(2)==1
               and (dict(r['modes']).get(4),dict(r['modes']).get(5))==context]
        assert len(group)==9 and {r['name'] for _,r in group}==expected
        assert all(dict(r['modes'])[3]==profile and int(r['sourceTree'],16)!=0 and int(r['module'],16)!=0 for _,r in group)
        color_groups.append({'profile':profile,'captureContext4And5':context,'rows':group})
tuning=selected('original-legend-capture-tuning')
assert len(tuning)==4 and all(r['stage']=='PostProc' and r['moduleId']==256 for _,r in tuning)
assert {r['legend'] for _,r in tuning}=={1,2}
assert all(r['after'][2]==(7 if r['legend']==1 else 8) for _,r in tuning)
final=next(r['result'] for r in session['result'] if r['name']==new)
counts=final['counts']
assert counts['selected']==counts['completed']==counts['observedSourceEntries']==counts['observedSourceReturns']==2
assert counts['targetCalls']==counts['selected']+counts['skipped'] and counts['skipped']>=1
assert counts['errors']==counts['active']==0 and final['activeAtDisable']=='0'
assert final['routingDisabled'] and final['slotPublished'] and final['slotPublicationAttempted']
assert not final['targetCodePatched'] and not final['targetSlotRestored'] and final['sourceObserverRetained']
assert final['retainedNativeHandles']==4 and 'target-custom-NOLOAD' in final['residentHandles']
assert final['requiresProviderRestartBeforeScriptUnload'] and final['stopListenerDetachRequested']==0
assert session['provider_restarted_for_cleanup'] and session['cleanup_errors']==[]
assert session['policy_before']==session['policy_after'] and session['enforcing']=='Enforcing'
inputs=['snapshot-run-v64/messages.jsonl','snapshot-run-v64/session.json','snapshot-combined-v64.js',
        'snapshot-combined-v64.manifest.json','snapshot-combined-v63.js']
report={'passed':True,'readOnly':True,'phoneAccess':False,'trial':'v64',
        'inputs':{n:{'sha256':sha(P/n),'bytes':(P/n).stat().st_size} for n in inputs},
        'other19V63ComponentsByteIdentical':True,'exactCombinedInversePassed':True,
        'targetDataPublication':{'line':arm_line,'payload':arm},'sourceLoad':loaded,
        'sourceFinalEntries':enters,'sourceFinalReturns':returns,'m9OriginalReturns':native,
        'm3OriginalReturns':mono,'sourceNineCaptureGroups':color_groups,'postProcOnly':tuning,
        'finalStop':final,'ordinaryForwardCount':counts['skipped'],
        'providerBefore':session['provider_pid'],'providerAfter':session['provider_after'],'cleanupErrors':[],
        'limits':['Data publication/readback and protection restore are established by the exact frozen guard path and emitted runtime event; no extra live RPC/read was performed.',
                  'Forward counters and preserved native direct-original branch support ordinary fallback; ordinary complete photo/save identity is a separate photo audit.',
                  'MonopanInit returns a handle and is not interpreted as an integer success status.',
                  'This is one M9 and one M3 source capture at the logged scope; no additional zoom or all-camera coverage is inferred.',
                  'Source candy forces return0; preview internal GPU results and source-perfect pixels are not established by this checker.',
                  'Original source realCCT equivalence, earlier cold App SIGSEGV and concurrent module/unmap races remain separate limits.',
                  'The target data slot and source listener are deliberately retained until owned provider restart, not actively restored or detached.']}
output=E/'v64-original-final-data-route-audit.json'
output.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'passed':True,'sourceFinalCalls':2,'ordinaryForwards':counts['skipped'],
                  'sourceNineCaptureGroups':len(color_groups),'providerAfter':session['provider_after'],
                  'sha256':sha(output)}))
