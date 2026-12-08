#!/usr/bin/env python3
"""Reuse the reviewed OS4050 engine auditor for the frozen307 Myron profile."""
import importlib.util
import json
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
sys.path.insert(0, str(ROOT / 'work/18pro-to-17pro-ksu/src/leica-moment-nezha28'))
spec = importlib.util.spec_from_file_location(
    'engine_audit', ROOT / 'work/os4050-20261023/audit_target_engine_abi.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
audit.FROZEN = ROOT / 'work/history306-20261025/candidate307/module/profiles'
audit.OLD = {'stock': ROOT / 'work/release231-20261018/myron/odm'}
audit.PROFILE = {'stock': 'myron-os4040'}
audit.NEW = TASK

if __name__ == '__main__':
    result = audit.audit('stock')
    result['device'] = 'myron'
    (TASK / 'engine-audit.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({
        'newEngine': result['newEngine'], 'newCustom': result['newCustom'],
        'unresolved': [r for r in result['directHooks'] + result['hiddenHelpers']
                       if not r['resolved']],
        'callerWindowsExact': all(r['exact'] for r in result['callerWindows']),
        'graphResults': {k: v.get('directCallTargetsVerified')
                         for k, v in result['branchGraphChecks'].items()},
        'customizeFinal': result['customizeFinalBodyCheck'],
    }, indent=2))
