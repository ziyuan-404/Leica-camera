#!/usr/bin/env python3
"""Create and host-verify the two exact caller-expression overlays for 302."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / 'work/callerfix302-20261025'
BASE = ROOT / 'work/diagnostics301-20261025/candidate301/module/profiles'
OUT = TASK / 'overlay'
AUDIT = ROOT / 'work/diagnostics301-return-20261025/caller-guard-audit.json'
RECEIPT = TASK / 'overlay-receipt302.json'
TARGETS = {
    'pudding-os4050': ('0x1bd9c0', '0x1ba5d0', 'cb9cfcf815e5f986f7e27b2261edcf27'),
    'popsicle-os4050': ('0xc6430', '0x14f130', '6a2cbd2411115890cb59730eacaefb8a'),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def one_replace(data: bytes, before: bytes, after: bytes, label: str) -> bytes:
    count = data.count(before)
    if count != 1:
        raise RuntimeError(f'{label}: expected exactly one source expression, found {count}')
    return data.replace(before, after, 1)


def verify_profile_specs(paths: dict[str, Path], require_consistent: bool = True) -> dict[str, object]:
    rows = []
    for profile_dir in sorted(p for p in BASE.iterdir() if p.is_dir()):
        path = paths.get(profile_dir.name, profile_dir / 'scripts/native.js')
        text = path.read_text(encoding='utf-8')
        spec_match = re.search(r'const\s+legendPrunerVtableSpec\s*=\s*\{([\s\S]*?)\};', text)
        if not spec_match:
            raise RuntimeError(f'{profile_dir.name}: no vtable spec')
        caller_match = re.search(r'\bengineCaller\s*:\s*(0x[0-9a-fA-F]+)', spec_match.group(1))
        if not caller_match:
            raise RuntimeError(f'{profile_dir.name}: no engineCaller')
        expected = int(caller_match.group(1), 16)
        exprs = [
            re.search(r'prepare\(engine\.base\.add\(([^)]+)\),sourceFinalAddress,pruner\)', text),
            re.search(r'legendPrunerRoute\(name,(legendPrunerVtableSpec\.engineCaller|0x[0-9a-fA-F]+)\)', text),
            re.search(r'expectedCallerReturn:engine\.base\.add\(([^)]+)\)\.toString\(\)', text),
        ]
        if any(m is None for m in exprs):
            raise RuntimeError(f'{profile_dir.name}: missing one of three caller expressions')
        values = [m.group(1).strip() for m in exprs if m]
        mismatched = []
        for label, value in zip(('prepare', 'route call', 'diagnostic'), values):
            actual = expected if value == 'legendPrunerVtableSpec.engineCaller' else int(value, 16)
            if actual != expected:
                mismatched.append(label)
        route_match = re.search(r'return\s+relativeReturn\s*===\s*(0x[0-9a-fA-F]+)', text)
        if not route_match or int(route_match.group(1), 16) != expected:
            raise RuntimeError(f'{profile_dir.name}: route guard disagrees with engineCaller')
        rows.append({'profile': profile_dir.name, 'engineCaller': hex(expected),
                     'prepare': values[0], 'routeArgument': values[1],
                     'diagnostic': values[2], 'routeGuard': route_match.group(1),
                     'mismatchedExpressions': mismatched})
    if len(rows) != 11:
        raise RuntimeError(f'Expected 11 profiles, found {len(rows)}')
    if require_consistent and any(row['mismatchedExpressions'] for row in rows):
        raise RuntimeError('Some profile caller expressions disagree with engineCaller')
    return {'profileCount': len(rows), 'rows': rows}


def verify_audit(audit: dict[str, object]) -> dict[str, object]:
    if audit.get('status') != 'PASS_STATIC_IDENTITY_AND_CALLSITE' or audit.get('phoneAccessed') is not False:
        raise RuntimeError('Root caller/guard audit is not a clean host-only pass')
    by_device = {str(row['device']): row for row in audit['rows']}
    results = {}
    for profile, (old, actual, build_id) in TARGETS.items():
        device = 'pudding' if profile.startswith('pudding') else 'popsicle'
        row = by_device.get(device)
        if not row or row.get('buildID') != build_id or row.get('mismatch') is not True:
            raise RuntimeError(f'{profile}: static callsite audit does not match expected build/mismatch')
        if row.get('guardedActualReturn') != actual or row.get('configuredPrepareReturn') != old:
            raise RuntimeError(f'{profile}: static callsite RVAs differ from handoff')
        window = row.get('callWindow', [])
        actual_rva = int(actual, 16)
        blr = [x for x in window if int(str(x.get('va')), 16) == actual_rva - 4]
        ret = [x for x in window if int(str(x.get('va')), 16) == actual_rva]
        if len(blr) != 1 or blr[0].get('instruction') != 'blr x22' or len(ret) != 1:
            raise RuntimeError(f'{profile}: audited BLR/return window is incomplete')
        results[profile] = {'buildID': build_id, 'ELFSHA256': row.get('ELFSHA256'),
                            'configuredOld': old, 'verifiedEngineCaller': actual,
                            'blrAt': hex(actual_rva - 4), 'returnAt': actual}
    return results


def run_host_checks(paths: dict[str, Path]) -> dict[str, object]:
    node = shutil.which('node')
    if not node:
        raise RuntimeError('node is required for the existing native.js syntax/rule check')
    node_rows = []
    for profile, path in paths.items():
        subprocess.run([node, '--check', str(path)], check=True, capture_output=True, text=True)
        text = path.read_text(encoding='utf-8')
        routes = re.search(r'(function legendPrunerRoute\([\s\S]*?function legendPrunerRuleCheck\([\s\S]*?return \{passed:true,cases:cases\.length\};\n\})', text)
        spec = re.search(r'(const\s+legendPrunerVtableSpec\s*=\s*\{[\s\S]*?\};)', text)
        target_id = re.search(r'(const\s+LEGEND_PRUNER_TARGET_ID\s*=\s*[^;]+;)', text)
        if not routes or not spec or not target_id:
            raise RuntimeError(f'{profile}: cannot isolate the actual route/spec checks')
        snippet = target_id.group(1) + '\n' + routes.group(1) + '\n' + spec.group(1) + '\nmodule.exports={spec:legendPrunerVtableSpec,route:legendPrunerRoute,check:legendPrunerRuleCheck};\n'
        with tempfile.TemporaryDirectory(prefix='callerfix302-route-') as temp:
            extracted = Path(temp) / 'route-check.js'
            extracted.write_text(snippet, encoding='utf-8')
            code = "const m=require(process.argv[1]);if(!m.check().passed||!m.route('legendsnapshot',m.spec.engineCaller)||!m.route('legendmonopansnapshot',m.spec.engineCaller)||m.route('satsnapshot',m.spec.engineCaller)||m.route('legendsnapshot',m.spec.engineCaller+4))process.exit(2);"
            subprocess.run([node, '-e', code, str(extracted)], check=True, capture_output=True, text=True)
        node_rows.append({'profile': profile, 'syntax': 'PASS', 'routeSpecAndExactName': 'PASS'})
    runner = TASK / 'run_host_dispatch_302.py'
    completed = subprocess.run(['python3', str(runner)], check=True, capture_output=True, text=True)
    return {'node': node_rows, 'nativeSelectorDispatch': json.loads(completed.stdout)}


def main() -> int:
    if RECEIPT.exists():
        raise RuntimeError('Refusing to overwrite the overlay review receipt')
    expected_outputs = {Path(profile) / 'scripts/native.js' for profile in TARGETS}
    if OUT.exists():
        existing = {p.relative_to(OUT / 'profiles') for p in (OUT / 'profiles').rglob('*') if p.is_file()}
        if existing != expected_outputs:
            raise RuntimeError(f'Unexpected pre-existing overlay contents: {sorted(map(str, existing))}')
    if not AUDIT.is_file():
        raise RuntimeError(f'Missing root static audit: {AUDIT}')
    audit = json.loads(AUDIT.read_text(encoding='utf-8'))
    audit_rows = verify_audit(audit)
    input_profile_check = verify_profile_specs({}, require_consistent=False)
    # The only initial mismatches must be the two task-authorized profiles.
    mismatches = [r['profile'] for r in input_profile_check['rows'] if r['mismatchedExpressions']]
    if sorted(mismatches) != sorted(TARGETS):
        raise RuntimeError(f'Unexpected source profiles need a caller-expression change: {mismatches}')

    outputs: dict[str, Path] = {}
    changed_rows = []
    old_sources = {}
    for profile, (old, _actual, _build_id) in TARGETS.items():
        source = BASE / profile / 'scripts/native.js'
        raw = source.read_bytes()
        old_sources[profile] = raw
        replacements = [
            (f'prepare(engine.base.add({old}),sourceFinalAddress,pruner)'.encode(),
             b'prepare(engine.base.add(legendPrunerVtableSpec.engineCaller),sourceFinalAddress,pruner)', 'prepare'),
            (f'legendPrunerRoute(name,{old})'.encode(),
             b'legendPrunerRoute(name,legendPrunerVtableSpec.engineCaller)', 'route'),
            (f'expectedCallerReturn:engine.base.add({old}).toString()'.encode(),
             b'expectedCallerReturn:engine.base.add(legendPrunerVtableSpec.engineCaller).toString()', 'diagnostic'),
        ]
        patched = raw
        for before, after, label in replacements:
            patched = one_replace(patched, before, after, f'{profile}/{label}')
        inverse = patched
        for before, after, _label in replacements:
            inverse = one_replace(inverse, after, before, f'{profile}/inverse')
        if inverse != raw:
            raise RuntimeError(f'{profile}: edits exceeded the three authorized expressions')
        rel = Path(profile) / 'scripts/native.js'
        dest = OUT / 'profiles' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            if dest.read_bytes() != patched:
                raise RuntimeError(f'Refusing to replace a different existing overlay: {dest}')
        else:
            dest.write_bytes(patched)
        outputs[profile] = dest
        changed_rows.append({'profile': profile, 'source': str(source), 'overlay': str(dest),
                             'sourceSHA256': sha(raw), 'overlaySHA256': sha(patched),
                             'authorizedExpressionCount': 3,
                             'changedExpressions': ['prepare caller', 'route caller', 'expectedCallerReturn diagnostic']})

    output_profile_check = verify_profile_specs(outputs)
    if any(row['prepare'] != 'legendPrunerVtableSpec.engineCaller'
           or row['routeArgument'] != 'legendPrunerVtableSpec.engineCaller'
           or row['diagnostic'] != 'legendPrunerVtableSpec.engineCaller'
           for row in output_profile_check['rows'] if row['profile'] in TARGETS):
        raise RuntimeError('Patched profiles do not use the shared engineCaller for all three expressions')
    host_checks = run_host_checks(outputs)
    result = {
        'status': 'PASS_HOST_ONLY', 'scope': 'two profile overlays only; no module assembly',
        'rootCallsiteAudit': str(AUDIT), 'rootCallsiteAuditSHA256': sha(AUDIT.read_bytes()),
        'auditedRvas': audit_rows, 'sourceModule': str(BASE.parent.parent),
        'sourceFilesUnchangedByConstruction': True, 'profileSpecConsistencyBefore': input_profile_check,
        'profileSpecConsistencyAfter': output_profile_check, 'overlays': changed_rows,
        'hostChecks': host_checks, 'phoneAccessed': False, 'frozenModuleModified': False,
        'nativeCrashFixVerified': False, 'captureSuccessClaimed': False,
    }
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
