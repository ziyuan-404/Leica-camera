#!/usr/bin/env python3
"""Build and self-check a one-profile native.js Harbo path relocation candidate."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
MODULE = ROOT / 'work/perf274-20261022/package274-candidate/module'
TARGET_PROFILE = 'pandora-os4020'
INPUT = MODULE / 'profiles' / TARGET_PROFILE / 'scripts/native.js'
OUT_DIR = Path(__file__).resolve().parent
OUTPUT = OUT_DIR / f'{TARGET_PROFILE}-native.js'
RECEIPT = OUT_DIR / 'harbo-relocation-candidate-receipt.json'
LIVE_DIR = ROOT / 'work/ai-sdsr274-20261022/native-paths-live274'
LIVE_MESSAGES = LIVE_DIR / 'messages.jsonl'
LIVE_SESSION = LIVE_DIR / 'session.json'
PROBE_SHA256 = '582586ce896065b80d98e8d385a18b294337299873cf0fed9384ec1aeb54b1bd'
INPUT_SHA256 = '4f975e9dc815a668e3a57f14489e07201fb0ce7bf8ae0f1d3910fdad40c974b8'
HDSR_PATH = '/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_hdsr_sr.so'
HDSR_BUILD_ID = '9981c82ca9f85707d462979a94594ce2bb0803f2'
HDSR_SHA256 = 'f323c95e7ddcf420a27b6ddb13b2651f64176498f0c88990013103f5c82676e4'
OLD_PATH = '/odm/etc/camera/harbo_sr_config.json'
NEW_PATH = '/data/vendor/lc/harbo.json'
RVA = 0x2B0B99
EXPECTED_PROFILES = {
    'myron-os4040', 'pandora', 'pandora-os4020', 'popsicle',
    'popsicle-os4020', 'pudding', 'pudding-os4020', 'pudding-os4040',
}

INSERT_BEFORE = "    const p=m.base.add(0x18a5fc),old='mialgo_hdsr_config.json';\n"
PATCH = f"""    // Live-verified private HDSR config path relocation; runs during the early loader, before camera algorithm init.
    const harboOld='{OLD_PATH}',harboNew='{NEW_PATH}',harboRva=0x{RVA:x};
    if(file.path!=='{HDSR_PATH}'||file.buildId!=='{HDSR_BUILD_ID}'||file.sha256!=='{HDSR_SHA256}')throw Error('Private Harbo module contract');
    const harboLength=harboOld.length+1;
    if(harboRva+harboLength>m.size)throw Error('Private Harbo RVA outside module');
    const harbo=m.base.add(harboRva),harboRange=Process.findRangeByAddress(harbo);
    if(!harboRange||harboRange.protection!=='r--'||harbo.add(harboLength).compare(harboRange.base.add(harboRange.size))>0)throw Error('Private Harbo rodata mapping guard');
    const harboOldBytes=new Uint8Array(harboLength),harboNewBytes=new Uint8Array(harboLength);
    for(let i=0;i<harboOld.length;i++)harboOldBytes[i]=harboOld.charCodeAt(i);
    for(let i=0;i<harboNew.length;i++)harboNewBytes[i]=harboNew.charCodeAt(i);
    const harboOldHex=Array.from(harboOldBytes,b=>b.toString(16).padStart(2,'0')).join('');
    const harboNewHex=Array.from(harboNewBytes,b=>b.toString(16).padStart(2,'0')).join('');
    if(privateFactoryHex(harbo,harboLength)!==harboOldHex)throw Error('Private Harbo original string guard');
    const harboPage=harbo.and(ptr(-Process.pageSize));
    if(!Memory.protect(harboPage,Process.pageSize,'rw-'))throw Error('Private Harbo rodata protection');
    try{{harbo.writeByteArray(harboNewBytes);}}finally{{if(!Memory.protect(harboPage,Process.pageSize,harboRange.protection))throw Error('Private Harbo protection restore');}}
    const harboAfterRange=Process.findRangeByAddress(harbo);
    if(!harboAfterRange||harboAfterRange.protection!==harboRange.protection)throw Error('Private Harbo protection readback');
    if(privateFactoryHex(harbo,harboLength)!==harboNewHex)throw Error('Private Harbo target string readback');
    send({{event:'private-harbo-config-relocated',path:harboNew,rva:'0x'+harboRva.toString(16),buildId:'{HDSR_BUILD_ID}',expectedSourceSha256:'{HDSR_SHA256}',originalBytesVerified:true,targetBytesVerified:true,protectionRestored:harboAfterRange.protection}});
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def isolated_spec(source: str) -> dict:
    marker = 'const isolatedFactorySpec='
    start = source.find(marker)
    if start < 0:
        raise AssertionError('isolatedFactorySpec missing')
    start += len(marker)
    spec, used = json.JSONDecoder().raw_decode(source[start:])
    if source[start + used:start + used + 1] != ';':
        raise AssertionError('isolatedFactorySpec terminator mismatch')
    return spec


def audit_profiles() -> list[dict]:
    paths = sorted(MODULE.glob('profiles/*/scripts/native.js'))
    names = {p.parent.parent.name for p in paths}
    if names != EXPECTED_PROFILES:
        raise AssertionError(f'profile set changed: {sorted(names)}')
    rows = []
    for path in paths:
        source = path.read_text()
        spec = isolated_spec(source)
        groups = [group for group in spec['groups'] if group.get('name') == 'raw_original_100']
        if len(groups) != 1:
            raise AssertionError(f'{path}: raw_original_100 group count')
        group = groups[0]
        hdsr = [entry for entry in group['files'] if entry.get('file') == 'libmialgo_hdsr_sr.so']
        if len(hdsr) != 1:
            raise AssertionError(f'{path}: HDSR entry count')
        entry = hdsr[0]
        identity = (group['directory'], entry.get('path'), entry.get('buildId'), entry.get('sha256'))
        expected = ('/data/vendor/camera/leica-moment-nezha28/raw-original-100', HDSR_PATH, HDSR_BUILD_ID, HDSR_SHA256)
        if identity != expected:
            raise AssertionError(f'{path}: HDSR identity mismatch: {identity}')
        branch = "if(group.name==='raw_original_100'&&file.file==='libmialgo_hdsr_sr.so'){"
        if source.count(branch) != 1 or source.count(INSERT_BEFORE) != 1:
            raise AssertionError(f'{path}: expected one exact HDSR loader branch')
        lines = source.splitlines()
        branch_line = next(i for i, line in enumerate(lines) if line == '   ' + branch)
        loader_block = tuple(lines[branch_line:branch_line + 7])
        if len(loader_block) != 7 or loader_block[1] != "    const p=m.base.add(0x18a5fc),old='mialgo_hdsr_config.json';":
            raise AssertionError(f'{path}: HDSR initialization block shape changed')
        if rows and loader_block != tuple(rows[0]['loaderBlock']):
            raise AssertionError(f'{path}: HDSR loader block differs across profiles')
        if source.count("privateFactoryLoad();const sdk=privateFactoryModule('/odm/lib64/libSNPE.so','b7f8cc027e38099c');") != 1:
            raise AssertionError(f'{path}: synchronous top-level bootstrap missing/duplicated')
        branch_at = source.index(branch)
        route_at = source.index(INSERT_BEFORE)
        alias_at = source.index('if(!file.alias)continue;', route_at)
        if not branch_at < route_at < alias_at:
            raise AssertionError(f'{path}: HDSR relocation site is not before provider alias setup')
        if source.count("if(p.readCString()!==old)throw Error('SR config basename guard');") != 1:
            raise AssertionError(f'{path}: existing leica_sr_config route changed')
        rows.append({
            'profile': path.parent.parent.name,
            'nativeSha256': sha256(path.read_bytes()),
            'hdsrPath': entry['path'], 'hdsrBuildId': entry['buildId'],
            'hdsrSha256': entry['sha256'], 'bootstrapCount': 1,
            'hdsrBranchCount': 1, 'existingLeicaSrConfigGuardCount': 1,
            'loaderBlock': list(loader_block),
        })
    identities = {(r['hdsrPath'], r['hdsrBuildId'], r['hdsrSha256']) for r in rows}
    if len(identities) != 1:
        raise AssertionError('profile HDSR identities are not identical')
    return rows


def verify_runtime_receipt() -> dict:
    session = json.loads(LIVE_SESSION.read_text())
    if session.get('script_sha256') != PROBE_SHA256:
        raise AssertionError('live inspection was not produced by the reviewed probe SHA')
    if session.get('enforcing') != 'Enforcing' or session.get('cleanup_errors') != []:
        raise AssertionError('live probe cleanup/SELinux receipt failed')
    if session.get('policy_before') != session.get('policy_after'):
        raise AssertionError('SELinux policy changed during probe')
    events = []
    for line in LIVE_MESSAGES.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        payload = row.get('payload', {})
        if payload.get('event') == 'harbo-path-rva-inspection':
            events.append(payload)
    if len(events) != 1:
        raise AssertionError(f'expected one live inspection event, got {len(events)}')
    event = events[0]
    result = session.get('load_result', {})
    if result.get('module', {}).get('path') != HDSR_PATH or result.get('module', {}).get('buildId') != HDSR_BUILD_ID:
        raise AssertionError('live module identity mismatch')
    fields = {row['name']: row for row in result.get('fields', [])}
    harbo = fields.get('harbo-config', {})
    sr = fields.get('hdsr-config', {})
    if (harbo.get('rva'), harbo.get('cString'), harbo.get('mapping', {}).get('protection')) != ('0x2b0b99', OLD_PATH, 'r--'):
        raise AssertionError('live Harbo config evidence mismatch')
    if (sr.get('rva'), sr.get('cString')) != ('0x18a5fc', 'leica_sr_config.json'):
        raise AssertionError('live existing HDSR route evidence mismatch')
    if event.get('fields') != result.get('fields'):
        raise AssertionError('message and session live evidence differ')
    return {
        'scriptSha256': session['script_sha256'],
        'pid': session.get('target_pid'),
        'module': result['module'],
        'harboPath': harbo['cString'], 'harboRva': harbo['rva'],
        'harboProtection': harbo['mapping']['protection'],
        'existingHdsrPath': sr['cString'], 'existingHdsrRva': sr['rva'],
        'selinuxEnforcing': session['enforcing'], 'cleanupErrors': session['cleanup_errors'],
    }


def build() -> None:
    if not INPUT.is_file():
        raise AssertionError(f'baseline not found: {INPUT}')
    baseline_bytes = INPUT.read_bytes()
    baseline_sha = sha256(baseline_bytes)
    if baseline_sha != INPUT_SHA256:
        raise AssertionError(f'baseline SHA mismatch: {baseline_sha}')
    profiles = audit_profiles()
    runtime = verify_runtime_receipt()
    source = baseline_bytes.decode('utf-8')
    if len(OLD_PATH) + 1 != 37 or len(NEW_PATH) >= len(OLD_PATH):
        raise AssertionError('path payload sizing assumption changed')
    if source.count(INSERT_BEFORE) != 1:
        raise AssertionError('candidate insertion point must be unique')
    if source.count("const p=m.base.add(0x18a5fc),old='mialgo_hdsr_config.json';") != 1:
        raise AssertionError('existing SR basename route must be unique')
    candidate = source.replace(INSERT_BEFORE, PATCH + INSERT_BEFORE, 1)
    if candidate.count(PATCH) != 1 or candidate.replace(PATCH, '', 1) != source:
        raise AssertionError('candidate must differ only by one relocation block')
    if candidate.count("const p=m.base.add(0x18a5fc),old='mialgo_hdsr_config.json';") != 1:
        raise AssertionError('existing SR route was changed')
    old_bytes = OLD_PATH.encode('ascii') + b'\0'
    new_bytes = NEW_PATH.encode('ascii') + b'\0'
    new_bytes += bytes(len(old_bytes) - len(new_bytes))
    if len(old_bytes) != 37 or len(new_bytes) != len(old_bytes):
        raise AssertionError('old/new path byte contracts do not fit exactly')
    guard_order = [
        "if(privateFactoryHex(harbo,harboLength)!==harboOldHex)",
        "Memory.protect(harboPage,Process.pageSize,'rw-')",
        'harbo.writeByteArray(harboNewBytes)',
        'Memory.protect(harboPage,Process.pageSize,harboRange.protection)',
        'if(privateFactoryHex(harbo,harboLength)!==harboNewHex)',
    ]
    if [PATCH.index(item) for item in guard_order] != sorted(PATCH.index(item) for item in guard_order):
        raise AssertionError('string/protection/write/readback guard order changed')
    OUTPUT.write_text(candidate)
    output_sha = sha256(OUTPUT.read_bytes())
    receipt = {
        'candidateOnly': True,
        'profilePatched': TARGET_PROFILE,
        'otherProfilesModified': [],
        'baseline': {'path': str(INPUT), 'sha256': baseline_sha},
        'output': {'path': str(OUTPUT), 'sha256': output_sha},
        'runtimeEvidence': runtime,
        'allProfilesAudited': profiles,
        'profileScopeReason': 'Only the live pandora-os4020 profile is emitted; the other seven exact-match profiles remain untouched pending their own device validation.',
        'patchContract': {
            'rva': hex(RVA), 'old': OLD_PATH, 'new': NEW_PATH,
            'modulePath': HDSR_PATH, 'buildId': HDSR_BUILD_ID,
            'sourceSha256': HDSR_SHA256,
            'protectionBeforeAndAfter': 'r--',
            'strictReadback': True,
            'existingLeicaSrConfigRoutePreserved': True,
            'toneOrServiceChanges': False,
            'diff': 'single insertion immediately after the exact HDSR module is synchronously loaded, before provider alias setup; top-level privateFactoryLoad completes before camera algorithm initialization.',
            'constructorBoundary': 'android_dlopen_ext has returned before this patch; DSO constructors have run. No existing evidence says they read the Harbo path. This patch precedes camera algorithm initialization, not ELF constructors.',
        },
        'checks': {
            'all8ProfilesSameExactHdsrIdentity': True,
            'all8ProfilesSameLoaderBranchAndTopLevelBootstrap': True,
            'liveProbeScriptShaBound': True,
            'liveOldAndExistingTargetStringsObserved': True,
            'baselineUnmodified': True,
            'onlyLiveProfileCandidateWritten': True,
        },
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'output': str(OUTPUT), 'outputSha256': output_sha,
                      'receipt': str(RECEIPT), 'profilesAudited': len(profiles),
                      'profilePatched': TARGET_PROFILE, 'runtimeHarboPath': runtime['harboPath']}, indent=2))


if __name__ == '__main__':
    try:
        build()
    except Exception as error:
        print(f'candidate generation failed: {error}', file=sys.stderr)
        raise
