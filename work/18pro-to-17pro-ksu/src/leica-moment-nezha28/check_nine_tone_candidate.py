#!/usr/bin/env python3
"""Verify the candidate's two-name-only delta against actual v42 native queries."""
import hashlib
import itertools
import json
import re
from pathlib import Path

from check_snapshot_request_abi import ROOT


def check():
    here = Path(__file__).parent
    original = (here / 'legend_color_tuning_trial.js').read_text()
    candidate = (here / 'legend_color_tuning_nine_trial.js').read_text()
    pattern = r'const allowed=new Set\((\[.*?\])\);'
    prior = re.search(pattern, original)
    changed = re.search(pattern, candidate)
    assert prior and changed
    old_names = json.loads(prior[1].replace("'", '"'))
    names = json.loads(changed[1].replace("'", '"'))
    assert len(old_names) == 7 and len(names) == len(set(names)) == 9
    assert names == old_names + ['gtm133_ofe_v2', 'gamma152_ofe_v2']
    assert candidate[:changed.start()] + prior[0] + candidate[changed.end():] == original

    evidence = ROOT / 'evidence/leica-moment-nezha28'
    session = json.loads((evidence / 'phone-integration/capture-tone-modules-v42/session.json').read_text())
    result = session['result']
    assert session['script_sha256'] == hashlib.sha256((here / 'probe_original_capture_tone_modules.js').read_bytes()).hexdigest()
    assert session['cleanup_errors'] == [] and session['enforcing'] == 'Enforcing'
    assert session['policy_before'] == session['policy_after']
    assert str(session['provider_pid']) == str(session['provider_after'])
    assert result['queries'] == len(result['results']) == 54
    assert result['managersDestroyed'] is True and result['pipelineChanged'] is False
    expected = set(itertools.product([7, 8], [(51, 112), (36, 118), (36, 88)], names))
    found = set()
    vtables = {'cc15_ipe_v2': '0x1611db0', 'cv122_ipe_v2': '0x1612230',
               'gamma152_ipe_v2': '0x1613550', 'gamma152_ofe_v2': '0x1613550',
               'gtm133_ofe_v2': '0x1613eb0', 'ltm21_ipe_v2': '0x16160c0',
               'ltm21_ofe_v2': '0x16160c0', 'tdl13_ipe_v2': '0x1618fa0',
               'tmc202_sw_v2': '0x1619ae0'}
    for row in result['results']:
        modes = row['modes']
        assert modes[:3] == [[0, 0], [1, 1], [2, 1]] and modes[6:] == [[6, 0], [7, 0]]
        assert modes[3] == [3, row['profile']] and modes[4][0] == 4 and modes[5][0] == 5
        key = (row['profile'], (modes[4][1], modes[5][1]), row['name'])
        assert key not in found
        found.add(key)
        assert int(row['module'], 16) != 0 and row['crossLibraryMatch'] is True
        assert row['vtableModule'] == 'camera.qcom.core.so' and row['vtableOffset'] == vtables[row['name']]
    assert found == expected
    layout = json.loads((evidence / 'tuning-layout-results.json').read_text())
    for key in ['9gtm_1_3_3', '11gamma_1_5_2']:
        rows = [row for row in layout if key in row['name']]
        assert len(rows) == 6
        assert all(row['source_same_code_layout'] is True and len(row['iq_hits']) == 1 for row in rows)
    return {'passed': True, 'candidateSha256': hashlib.sha256(candidate.encode()).hexdigest(),
            'delta': names[-2:], 'sourceModules': 9, 'verifiedNativeQueries': 54,
            'modesUnchanged': True, 'fallbackUnchanged': True, 'targetTreeGuardUnchanged': True,
            'managerLifetimeUnchanged': True, 'metadataWritten': False, 'deploysCandidate': False,
            'limit': 'typed queries verify selection/ABI, not ISP image quality or physical sensor applicability'}


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
