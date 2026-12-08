#!/usr/bin/env python3
"""Read-only v55 saved-evidence audit. No device or Android ELF execution."""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
EV = ROOT / 'evidence/leica-moment-nezha28'
PI = EV / 'phone-integration'
EXPECTED_SCRIPT = '4431ae83d3deeb7000943c729b434e1fa0f11e21bb2a8a368e84da6ec6518e82'


def load_maps(path):
    rows = []
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        fields = line.split(maxsplit=5)
        lo, hi = (int(x, 16) for x in fields[0].split('-'))
        rows.append(dict(line=line_number, low=lo, high=hi,
                         protection=fields[1], offset=int(fields[2], 16),
                         path=fields[5] if len(fields) > 5 else ''))
    return rows


def containing(maps, address):
    value = int(address, 16)
    return next((r for r in maps if r['low'] <= value < r['high']), None)


def main():
    sources = [PI / 'snapshot-run-v55/session.json',
               PI / 'snapshot-run-v55/messages.jsonl',
               PI / 'snapshot-v55-provider-before-home.maps',
               PI / 'snapshot-v55-provider-before-stop.maps',
               PI / 'snapshot-v55-provider.log',
               PI / 'snapshot-v55-app.log', PI / 'v55-ui-actions.jsonl',
               PI / 'snapshot-combined-v54.js']
    session = json.loads(sources[0].read_text())
    assert session['script_sha256'] == EXPECTED_SCRIPT
    assert hashlib.sha256(sources[-1].read_bytes()).hexdigest() == EXPECTED_SCRIPT
    records = [json.loads(x) for x in sources[1].read_text().splitlines()]
    events = [dict(line=i + 1, **r['payload']) for i, r in enumerate(records)
              if r.get('type') == 'send' and isinstance(r.get('payload'), dict)]

    def of(name):
        return [x for x in events if x.get('event') == name]

    results = {x['name']: x['result'] for x in session['result']}
    bridge = results['legend_offcam_preprocess_abi_jpeg_trial.js']
    assert bridge['active'] == bridge['errors'] == 0 and not bridge['deferred']
    assert bridge['counts']['requestBridged'] == bridge['counts']['requestReturned'] == 19
    assert bridge['counts']['bridged'] == bridge['counts']['returned'] == 3
    enters, returns = of('offcam-request-abi-enter'), of('offcam-request-abi-return')
    assert len(enters) == len(returns) == 19
    key = lambda x: (x['module'], x['thread'], x['shadow'])
    assert {key(x) for x in enters} == {key(x) for x in returns}
    assert all(x['privateOwner'] == '0x0' for x in enters + returns)
    assert all(x['status'] == 0 for x in returns)
    jpeg_enters = [x for x in enters if x['module'] == 'com.xiaomi.plugin.offcamjpeg.so']
    diagnostics = of('offcam-jpeg-request-caller-diagnostic')
    assert len(jpeg_enters) == len(diagnostics) == 3
    for diagnostic, entered in zip(diagnostics, jpeg_enters):
        assert int(diagnostic['entry'], 16) - int(diagnostic['installedModule']['base'], 16) == 0x20548
        assert diagnostic['rawReturn'] == diagnostic['strippedReturn']
        assert diagnostic['rawCaller']['offset'] == '0x11edec'
        assert diagnostic['rawCaller']['targetEngine'] and diagnostic['originalFilterAllows']
        assert not diagnostic['filterChanged'] and diagnostic['skipReason'] is None
        assert diagnostic['request'] == entered['original'] != entered['shadow']
        assert diagnostic['privatePointer70']['value'] == '0x0'
        assert int(diagnostic['adjacentWord78']['value'], 16) != 0

    miaparams = results['legend_offcam_miaparams_abi_trial.js']
    assert miaparams['active'] == miaparams['errors'] == 0
    assert miaparams['counts']['bridged'] == miaparams['counts']['returned'] == 19
    assert miaparams['counts']['originalUnchanged'] == 19

    creates = of('chi-jpeg-property-created')
    destroys = of('chi-jpeg-property-destroy-enter')
    destroyed = of('chi-jpeg-property-destroy-return')
    assert len(creates) == len(destroys) == len(destroyed) == 2
    descriptors = []
    for created in creates:
        entered = next(x for x in destroys if x['id'] == created['id'])
        returned = next(x for x in destroyed if x['descriptorAddress'] == created['created']['descriptorAddress'])
        assert created['line'] < entered['line'] < returned['line']
        assert entered['comparison'] == dict(creationObserved=True, changed=False, changes=[])
        assert not returned['descriptorReadAfterFree']
        descriptors.append(dict(id=created['id'], createdLine=created['line'],
                                destroyLine=entered['line'], returnLine=returned['line'],
                                comparison=entered['comparison']))
    properties = results['observe_chi_jpeg_property_trial.js']
    assert not properties['unreturnedDescriptors'] and properties['counts']['errors'] == 0

    stop_enters, stop_leaves = of('trial-component-stop-enter'), of('trial-component-stop-leave')
    assert len(stop_enters) == len(stop_leaves) == len(session['result']) == 18
    for entered, returned in zip(stop_enters, stop_leaves):
        assert (entered['index'], entered['name']) == (returned['index'], returned['name'])
        assert entered['line'] < returned['line'] and returned['status'] == 'returned'

    maps = dict(beforeHome=load_maps(sources[2]), beforeStop=load_maps(sources[3]))
    ldc_ready = [x for x in of('ldc-abort-observer-module-ready') if x['stage'] == 'ldc-v1']
    ldc_removed = of('ldc-abort-observer-module-removed')
    assert len(ldc_ready) == len(ldc_removed) == 2
    assert {x['base'] for x in ldc_ready} == {x['base'] for x in ldc_removed}
    assert not any('com.xiaomi.plugin.ldc.so' in x['path'] for x in maps['beforeStop'])
    assert containing(maps['beforeHome'], ldc_ready[-1]['entry'])['path'] == ldc_ready[-1]['path']
    assert ldc_removed[-1]['line'] < stop_enters[0]['line']
    assert results['observe_ldc_abort_trial.js']['installed'] == ['cxa-throw@0x786a2a2000']
    assert results['observe_ldc_abort_trial.js']['counts']['requests'] == 0

    identities = of('m9-source-helper-identity')
    assert identities and all(x['passed'] and not x['risks'] for x in identities)
    identity_maps = []
    for identity in identities:
        for row in identity['rows']:
            assert row['matches']
            for phase, ranges in maps.items():
                actual = containing(ranges, row['actual'])
                assert actual and actual['path'] == row['owner']['path']
                identity_maps.append(dict(identityLine=identity['line'], label=row['label'],
                                          phase=phase, mappedPath=actual['path'],
                                          protection=actual['protection']))
    for diagnostic in diagnostics:
        for ranges in maps.values():
            for address, expected_path in [(diagnostic['entry'], diagnostic['installedModule']['path']),
                                            (diagnostic['rawReturn'], diagnostic['rawCaller']['path'])]:
                mapping = containing(ranges, address)
                assert mapping and mapping['path'] == expected_path and 'x' in mapping['protection']

    namespace = results['nezha28_m9_namespace_load.js']
    assert namespace['errors'] == 0 and namespace['gotRestored'] and namespace['helperGotRestored']
    assert namespace['bridge']['privateSuccess'] == namespace['bridge']['helper']['privateSuccess'] == '1'
    assert namespace['bridge']['privateFailure'] == namespace['bridge']['helper']['privateFailure'] == '0'
    # Match rg/standard LF line numbers; Android logs may embed other controls.
    app_lines = sources[5].read_text(errors='replace').split('\n')
    app_evidence = [dict(line=i + 1, text=line) for i, line in enumerate(app_lines)
                    if 'saved image finished' in line or ('getItemByPath' in line and 'fullImageReceived = 1' in line)]
    for name in ('IMG_20261008_112124', 'IMG_20261008_112300', 'IMG_20261008_112306'):
        assert any(name in x['text'] and 'saved image finished' in x['text'] for x in app_evidence)
        assert any(name in x['text'] and 'fullImageReceived = 1' in x['text'] for x in app_evidence)
    faults = [dict(line=i + 1, text=line) for i, line in enumerate(sources[4].read_text(errors='replace').split('\n'))
              if re.search(r'Fatal signal|Scudo ERROR', line)]
    assert not faults
    assert session['provider_pid'] == 13672 and session['provider_after'] == '16907'
    assert not session['cleanup_errors'] and session['provider_restarted_for_cleanup']
    assert session['enforcing'] == 'Enforcing' and session['policy_before'] == session['policy_after']
    audit = dict(schema=1, trial='v55', status='PASS for three captures, Home and traced stop in one provider',
                 scriptSha256=EXPECTED_SCRIPT,
                 sources=[dict(path=str(path.relative_to(ROOT)), size=path.stat().st_size,
                               sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in sources],
                 jpegDiagnostics=diagnostics, jpegRequestEntries=jpeg_enters,
                 requestBridgeResult=bridge, miaParamsBridgeResult=miaparams,
                 jpegDescriptors=descriptors, jpegObserverResult=properties,
                 stop=dict(count=18, allReturned=True, enters=stop_enters, leaves=stop_leaves),
                 ldc=dict(ready=ldc_ready, removed=ldc_removed, beforeHomePresent=True,
                          beforeStopPresent=False, result=results['observe_ldc_abort_trial.js']),
                 helperIdentityMappingChecks=identity_maps, namespaceResult=namespace,
                 appEvidence=app_evidence, fatalSignalsObservedInSavedLog=faults,
                 cleanup={key: session[key] for key in ('provider_pid', 'provider_after',
                          'provider_restarted_for_cleanup', 'cleanup_errors', 'policy_before', 'policy_after', 'enforcing')},
                 limits=['Two JPEG descriptor lifetimes span three captures, consistent with a reused M3 session; descriptor frame IDs were not read.',
                         'Target request +78 is an adjacent word, not a validated target owner field.',
                         'Maps prove mapped path/range/protection at two snapshots; they do not freshly verify Build IDs or memory bytes.',
                         'LDC had zero processing requests and both observed instances emitted removed before stop; this does not identify the failed v50 patch page.',
                         'This bounded regression does not prove all lifecycle races fixed or connect the older CHI Scudo faults to the request-owner ABI defect.',
                         'Image quality and preview effect are reviewed separately; this audit reads saved logs and maps only.'])
    target = EV / 'v55-heap-stop-audit.json'
    target.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
    print('PASS: 3 JPEG owner-zero requests; 19 request D2 returns; 2 unchanged JPEG descriptors; 18 stop returns; mapping/cleanup checks')
    print(hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
