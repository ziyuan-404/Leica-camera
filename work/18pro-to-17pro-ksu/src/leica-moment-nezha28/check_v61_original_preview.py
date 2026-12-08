#!/usr/bin/env python3
"""Audit actual source preview calls; never substitute file identity for dispatch."""
import hashlib
import json
import struct
from pathlib import Path
from check_v55_heap_stop import ROOT, EV, PI
from check_legend_preview_original import elf


def main():
    path = PI/'snapshot-run-v61/messages.jsonl'
    raw = path.read_text().split('\n')
    events = [dict(line=i+1,**r['payload']) for i,l in enumerate(raw)
              if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
    script = PI/'snapshot-combined-v61.js'
    assert hashlib.sha256(script.read_bytes()).hexdigest() == 'c9b78194b3f48f21be10800716d146fefd005ea56b7299b089789b20dbb788a3'
    binding = next(r for r in events if r.get('event') == 'legend-preview-algorithm-binding')
    ready = next(r for r in events if r.get('event') == 'legend-preview-original-ready')
    assert binding['line'] == 69 and ready['line'] == 70
    assert binding['sourceIdentityMatches'] and binding['actualBuildId'] == '4b794e016e909081d93161413cabdf485587e7ba'
    assert binding['owner']['path'] == '/odm/lib64/libMiPhotoFilter.so' and binding['owner']['offset'] == '0xa0a80'
    assert binding['range']['protection'] == 'r-x' and binding['identityReadError'] is None
    assert ready['buildId'] == '60ccc9ca97a4613ab439501e5c67698f' and ready['v2LogOnlyStub'] and not ready['v2Hooked']
    enabled = [r for r in events if r.get('event') == 'legend-preview-original-enabled']
    entered = [r for r in events if r.get('event') == 'legend-preview-original-enter']
    returned = [r for r in events if r.get('event') == 'legend-preview-original-return']
    records = []
    for legend,mode in [(1,'M9'),(2,'M3')]:
        observed = [r for r in enabled if r['after']['sourceAlgoMode'] == 1 and r['after']['legendMode'] == legend]
        assert len(observed) == 2 and all(r['status'] == 1 and r['operationName'] == 'RealTimePreview' for r in observed)
        v1 = [r for r in entered if r['kind'] == 'v1' and r['sourceAlgoMode'] == 1 and r['legendMode'] == legend]
        candy = [r for r in entered if r['kind'] == 'candy' and r['sourceAlgoMode'] == 1 and r['legendMode'] == legend]
        assert len(v1) == len(candy) == 2
        pairs = []
        for a in v1:
            b = next(r for r in candy if r['requestV1Id'] == a['id'])
            c = next(r for r in returned if r['kind'] == 'candy' and r['id'] == b['id'])
            d = next(r for r in returned if r['kind'] == 'v1' and r['id'] == a['id'])
            assert a['line'] < b['line'] < c['line'] < d['line']
            assert a['thread'] == b['thread'] == c['thread'] == d['thread']
            assert a['self'] == b['self'] == c['self'] == d['self']
            assert c['status'] == d['status'] == 0
            assert a['caller']['owner']['path'] == '/odm/lib64/libmialgoengine.so' and a['caller']['owner']['offset'] == '0x11eab8'
            assert b['caller']['owner']['path'] == ready['path'] and b['caller']['owner']['offset'] == '0xe404'
            assert all(r['pluginBase'] == ready['base'] and r['operationName'] == 'RealTimePreview' for r in [a,b,c,d])
            assert b['filterArguments']['videoFormat'] == 117 and not b['filterArguments']['contentsRead']
            pairs.append(dict(frameNumber=a['frameNumber'],v1Enter=a,candyEnter=b,candyReturn=c,v1Return=d))
        records.append(dict(mode=mode,legendMode=legend,enabled=observed,framePairs=pairs))
    plugin = ROOT/'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
    data,bid,_,_,read = elf(plugin)
    assert hashlib.sha256(data).hexdigest() == ready['sourceFileSha256'] and bid == ready['buildId']
    words = [(0x10310,0xf9404a60),(0x10314,0xb4003f40),
             (0x109a8,0xf9404a60),(0x109ac,0xf9400008),(0x109b0,0xaa1c03e1),
             (0x109b4,0xaa1a03e2),(0x109b8,0xf9403108),(0x109bc,0xd63f0100),
             (0x109c0,0x2a1f03e0),(0x109c4,0x1400004f),(0x10afc,0x12800000),(0x10b30,0xd65f03c0)]
    guards = []
    for va,word in words:
        actual = struct.unpack('<I',read(va,4))[0]
        assert actual == word,(hex(va),hex(actual),hex(word))
        guards.append(dict(va=hex(va),word=f'{word:08x}'))
    normal_returns = [hex(0x10180+i) for i in range(0,3128,4) if struct.unpack('<I',read(0x10180+i,4))[0] == 0xd65f03c0]
    assert normal_returns == ['0x10b30']
    def signed(value,bits):
        return value-(1<<bits) if value&(1<<(bits-1)) else value
    epilogue_branches = []
    for va in range(0x10180,0x10180+3128,4):
        word = struct.unpack('<I',read(va,4))[0]
        assert word&0xfffffc1f != 0xd61f0000 # No computed BR can bypass the normal-success assignment.
        target = None
        if word&0x7c000000 == 0x14000000:
            target = va+4*signed(word&0x3ffffff,26)
        elif word&0xff000010 == 0x54000000 or word&0x7e000000 == 0x34000000:
            target = va+4*signed((word>>5)&0x7ffff,19)
        elif word&0x7e000000 == 0x36000000:
            target = va+4*signed((word>>5)&0x3fff,14)
        if target in range(0x109c0,0x109c8,4) or target in range(0x10b00,0x10b34,4):
            epilogue_branches.append((va,target))
    assert epilogue_branches == [(0x109c4,0x10b00)]
    session_path = PI/'snapshot-run-v61/session.json'
    final = None
    if session_path.exists():
        session = json.loads(session_path.read_text())
        assert session['script_sha256'] == hashlib.sha256(script.read_bytes()).hexdigest()
        stops = [r for r in events if r.get('event') == 'trial-component-stop-leave']
        enters = [r for r in events if r.get('event') == 'trial-component-stop-enter']
        assert len(enters) == len(stops) == 19 and all(r['status'] == 'returned' for r in stops)
        for a,b in zip(enters,stops):
            assert (a['name'],a['index']) == (b['name'],b['index']) and a['line'] < b['line']
        preview = next(r['result'] for r in session['result'] if r['name'] == 'observe_legend_preview_ranges_trial.js')
        assert preview['counts']['installedCopies'] == 1 and preview['counts']['errors'] == 0
        assert preview['counts']['activeV1'] == preview['counts']['activeLinkOverflow'] == 0
        for kind in ['v1','candy']:
            counts = preview['counts']['entries'][kind]
            assert counts['calls'] == counts['returns'] == counts['zeroReturns'] == counts['mode1Calls'] == counts['mode1Returns'] == counts['selectedCalls']
            assert counts['nonzeroReturns'] == counts['readErrors'] == 0 and counts['details'] == 4
            assert counts['byModeLegend']['preview:1'] > 0 and counts['byModeLegend']['preview:2'] > 0
            assert counts['byModeLegend']['preview:1']+counts['byModeLegend']['preview:2'] == counts['calls']
            assert counts['returnsByModeLegend'] == counts['byModeLegend']
        assert preview['counts']['entries']['v1']['calls'] == preview['counts']['entries']['candy']['calls'] == 1108
        assert preview['retainedListeners'] == 3 and preview['detachRequested'] == 0 and not preview['fullyDetached']
        assert not session['cleanup_errors'] and session['provider_restarted_for_cleanup']
        assert session['policy_before'] == session['policy_after'] and session['enforcing'] == 'Enforcing'
        ldc = next(r['result'] for r in session['result'] if r['name'] == 'observe_ldc_abort_safe_stop_trial.js')
        ldc_errors = [r for r in events if r.get('event') == 'ldc-abort-observer-error']
        assert ldc['counts']['errors'] == len(ldc_errors) == 1
        assert ldc_errors[0]['line'] == 19 and ldc_errors[0]['stage'] == 'install-abort' and ldc_errors[0]['error'] == 'Error: Wrong entry abort'
        assert ldc['counts']['aborts'] == ldc['counts']['assertions'] == ldc['counts']['requests'] == ldc['counts']['returns'] == 0
        loads = [r for r in events if r.get('event') == 'ldc-abort-observer-module-ready' and r.get('stage') == 'ldc-v1']
        removed = [r for r in events if r.get('event') == 'ldc-abort-observer-module-removed']
        assert len(loads) == len(removed) == 3
        for a in loads:
            b = next(r for r in removed if r['base'] == a['base'])
            assert a['line'] < b['line'] < enters[0]['line']
        assert ldc['detachSummary']['total'] == ldc['detachSummary']['detachRequested'] == 1 and ldc['detachSummary']['retainedTotal'] == 0
        provider_log = PI/'snapshot-v61-provider.log'
        faults = [dict(line=i+1,text=l) for i,l in enumerate(provider_log.read_text(errors='replace').split('\n'))
                  if any(x in l for x in ['Fatal signal','Scudo ERROR','gum_memory_patch_code'])]
        assert not faults
        final = dict(previewStop=preview,all19StopReturned=True,stopEnters=enters,stops=stops,
                     ldcStop=ldc,ldcErrors=ldc_errors,ldcLoads=loads,ldcRemoved=removed,
                     fatalSignalOrScudoOrGumPatchErrors=faults,providerLogSha256=hashlib.sha256(provider_log.read_bytes()).hexdigest(),
                     cleanup={k:session[k] for k in ['provider_pid','provider_after','provider_restarted_for_cleanup','cleanup_errors','policy_before','policy_after','enforcing']})
    prefix_lines = max(r['line'] for m in records for p in m['framePairs'] for r in [p['v1Enter'],p['candyEnter'],p['candyReturn'],p['v1Return']])
    prefix = '\n'.join(raw[:prefix_lines])+'\n'
    audit = dict(passed=True,trial='v61',readOnly=True,algorithmBinding=binding,pluginReady=ready,modes=records,
                 staticCandyReturnProof={'words':guards,'normalReturns':normal_returns,'directEpilogueBranches':[[hex(a),hex(b)] for a,b in epilogue_branches],
                  'scope':'Normal candy return0 follows original virtual filter+60 call109bc; null/error path returns-1. The filter virtual return itself is ignored by original code.'},
                 scriptSha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                 messagePrefix={'path':str(path.relative_to(ROOT)),'lines':prefix_lines,'sha256':hashlib.sha256(prefix.encode()).hexdigest()},
                 finalStop=final,
                 limits=['These are actual source mode1 preview calls, not offline snapshot or metadata-stub proof.',
                         'Source createFilter import owner/BuildID and original candy control flow are established; actual filter object vtable is not separately read.',
                         'Original candy0 proves dispatch reaches its virtual filter call, not the ignored virtual return or a pixel-perfect reference comparison.',
                         'UI/screenshot visual correspondence is audited separately; this file makes no capture/save claim.',
                         'Native listener retention requires owned provider restart before session.detach and no script.unload.',
                         'LDC stale-retention branch and older unidentified CHI writers are not validated by this preview audit.'])
    out = EV/'v61-original-preview-native-audit.json'
    out.write_text(json.dumps(audit,indent=2)+'\n')
    print('PASS: M9 and M3 source mode1 isEnabled1; four actual V1/candy pairs0; strict source algorithm binding')
    print('Final stop included:',final is not None)
    print(hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
