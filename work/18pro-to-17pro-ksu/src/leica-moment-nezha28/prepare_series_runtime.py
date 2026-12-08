#!/usr/bin/env python3
"""Generate offline candidates; not a release approval or a replacement for device tests."""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from check_legend_preview_original import elf
from check_smartae_output_abi import T, A

ROOT = Path(__file__).resolve().parents[2]
E = ROOT/'evidence'
BASE = E/'leica-moment-nezha28/resume-20261010/ksu122/module/scripts'
OLD = E/'leica-moment-nezha28/phone-integration'


def once(s, old, new):
    assert s.count(old) == 1, (old[:100], s.count(old))
    return s.replace(old, new)


def snapshot_contract(bundle):
    old = elf(T)
    target = elf(bundle/'odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so')
    address = dict(target[2])['ASD_GetSnapShotDecide']
    # Check the whole C wrapper and each relocated call, not just its prologue.
    def check_code(oldva, newva, size, depth=0):
        for offset in range(0, size, 4):
            a = int.from_bytes(old[4](oldva+offset, 4), 'little')
            b = int.from_bytes(target[4](newva+offset, 4), 'little')
            if a == b and a >> 26 != 0b100101: continue
            assert a >> 26 == b >> 26 == 0b100101, (bundle.name, hex(oldva+offset))
            def destination(pc, instruction):
                immediate = instruction & 0x3ffffff
                if immediate & (1 << 25): immediate -= 1 << 26
                return pc + immediate * 4
            x, y = destination(oldva+offset, a), destination(newva+offset, b)
            if old[4](x, 48) != target[4](y, 48):
                assert depth == 0, 'Unverified nested snapshot callee'
                check_code(x, y, 56, depth+1)
    check_code(0x7e138, address, 0xf4)
    for va in (0x23284, 0x2400c):
        assert target[0].count(old[4](va, 3464)) == 1, 'SmartAE output template changed'
    adapter = bundle/'odm/lib64/libmicamera_adapter.so'
    if elf(A)[0] != elf(adapter)[0]:
        assert hashlib.sha256(adapter.read_bytes()).hexdigest() == '28d24d23d20668eba9cff380ccd197f894c409ce5bd89a883440ce950b3988cf', 'Unverified snapshot caller'
        from check_ota_call_targets import check
        check(A, adapter, [(0x7bf88, 0x7bf98)])
    return dict(targetId=target[1], targetAddress=hex(address), targetHead=target[4](address, 16).hex())


def check_snapshot_script(script, bundle):
    contract = snapshot_contract(bundle)
    spec = json.JSONDecoder().raw_decode(script.split('const snapshotRouteSpec=', 1)[1])[0]
    assert spec['targetId'] == contract['targetId'] and spec['targetHead'] == contract['targetHead']
    assert script.count(contract['targetAddress']) == 2, 'Snapshot entry/export guard mismatch'
    return contract


def sensor_helper(roles):
    names = {0: roles['wide'], 2: roles['ultra'], 3: roles['tele']}
    assert all(isinstance(v, list) and v for v in names.values())
    assert all(re.fullmatch(r'[a-z0-9_]{1,127}', s) for v in names.values() for s in v)
    assert len({s for v in names.values() for s in v}) == sum(map(len, names.values()))
    width = max(map(len, names.values())) + 1
    rows = ['{' + ','.join(json.dumps(s) for s in names.get(i, [])) + (',' if names.get(i) else '') + '0}' for i in range(4)]
    return ('/* Exact device-profile sensor names; admission only, original List untouched. */\n'
            'static int sensor_allowed(unsigned camera,const char *sensor){\n'
            ' static const char *const allowed[4][' + str(width) + ']={' + ','.join(rows) + '};\n'
            ' unsigned i;if(camera>=4||!sensor)return 0;\n'
            ' for(i=0;i<' + str(width) + '&&allowed[camera][i];i++)if(!strncmp(sensor,allowed[camera][i],128))return 1;\n'
            ' return 0;\n}\n')

def patch_native_sensor_names(script, variable, roles):
    """Change the actual CModule gate and add a provenance hash, never native payloads."""
    match = re.search(r'^const ' + re.escape(variable) + r'=(".*");$', script, re.M)
    assert match, variable
    code = json.loads(match[1])
    old_table = re.search(r' static const char\s*\*names\[4\]=\{[^\n]+\};\n', code)
    assert old_table, variable
    gate = ('camera>3||!names[camera]||strncmp(sensor,names[camera],128)' if variable == 'liveCode'
            else '!sensor||strncmp(sensor,names[camera],128)')
    assert code.count(gate) == 1
    newcode = code[:old_table.start()] + code[old_table.end():]
    newcode = newcode.replace(gate, '!sensor_allowed(camera,sensor)')
    position = newcode.index('typedef ')
    helper = sensor_helper(roles)
    newcode = newcode[:position] + helper + '\n' + newcode[position:]
    # Strong bounded-change check: stripping the new helper and restoring gate/table
    # must produce the complete original C, including all calibration/ABI logic.
    restored = newcode.replace(helper + '\n', '', 1).replace('!sensor_allowed(camera,sensor)', gate, 1)
    insert = restored.index(' if(!q||!q->active)return;', restored.index('void create_leave('))
    restored = restored[:insert] + old_table[0] + restored[insert:]
    assert restored == code, 'Out-of-scope native code change'
    tag = variable + 'SensorAdmissionInputSHA256'
    assert tag not in script, 'Sensor admission correction already applied'
    declaration = 'const ' + tag + '=' + json.dumps(hashlib.sha256(code.encode()).hexdigest()) + ';\n'
    original_script = script
    script = script[:match.start()] + declaration + script[match.start():match.start(1)] + json.dumps(newcode) + script[match.end(1):]
    restored_script = script.replace(declaration, '', 1).replace(json.dumps(newcode), json.dumps(code), 1)
    assert restored_script == original_script, 'Out-of-scope JS change'

    return script, code, newcode


def prepare(device, bundle=None, base_scripts=BASE):
    bundle = Path(bundle) if bundle is not None else E/'install-20261011/device-bundles'/device
    output = bundle/'adapted/scripts-candidate'
    output.mkdir(exist_ok=True)
    engine = json.loads((bundle/'adapted/engine-addresses.json').read_text())
    pruner = json.loads((bundle/'adapted/pruner-relocations.json').read_text())
    core = elf(bundle/'odm/lib64/hw/camera.qcom.core.so')
    oldcore = elf(OLD/'target-camera.qcom.core.so')
    # These entry/data addresses are retained, not inferred from a common CPU.
    core_checks = [(0x351870,16),(0x1597900,16),(0x1438290,16),(0x158ada0,16),
                   (0x5fa520,64),(0xaf4330,64),(0x15f53d4,8),
                   (0x1318850,172),(0x1319d10,40),(0x131a2f0,48),
                   (0x15f5570,28),(0x15f5ab0,8)]
    for va,n in core_checks:
        assert oldcore[4](va,n) == core[4](va,n), (device,'core',hex(va))
    identities = [(oldcore[1],core[1]),(hashlib.sha256(oldcore[0]).hexdigest(),hashlib.sha256(core[0]).hexdigest())]
    identities.append((' '.join(re.findall('..', oldcore[1])), ' '.join(re.findall('..', core[1]))))
    for file in ('com.xiaomi.stats.awb.so','com.xiaomi.stats.aec.so'):
        a = elf(OLD/'target-awb-20261008'/file)
        b = elf(bundle/'odm/lib64/camera/components'/file)
        identities.append((a[1],b[1]))
    sensors = sorted(p.stem for p in (bundle/'odm/etc/camera/mi_tuning').glob(device+'_*.bin'))
    roles = {r:[n for n in sensors if '_'+r+'_' in n] for r in ('wide','ultra','tele')}
    assert all(roles.values())
    for path in sorted(base_scripts.glob('*.js')):
        s = path.read_text()
        for a,b in identities: s = s.replace(a,b)
        if path.name == 'native.js':
            prefix='const isolatedFactorySpec='
            start=s.index(prefix)+len(prefix);spec,n=json.JSONDecoder().raw_decode(s[start:])
            spec['engine']['buildId']=engine['buildId']
            spec['engine']['sha256']=hashlib.sha256((bundle/'odm/lib64/libmialgoengine.so').read_bytes()).hexdigest()
            for key in ('node','factory'):
                address=spec['engine'][key]['va']
                spec['engine'][key]['va']=int(engine['addresses'][hex(address)]['new'],16)
            s=s[:start]+json.dumps(spec)+s[start+n:]
            s=s.replace('4005a05d8f264351c50719b41e5ebb60',engine['buildId'])
            addresses={int(a,16):int(r['new'],16) for a,r in engine['addresses'].items()}
            addresses.update({0x170b8c:addresses[0x170b90]-4,0x170b6c:addresses[0x170b90]-0x24,0x170aec:addresses[0x170b90]-0xa4,
                              0x110744:addresses[0x110740]+4,0x1d7a00:int(engine['stringDestructorGot'],16)})
            s=re.sub(r'0x[0-9a-f]+\b',lambda m:hex(addresses[int(m[0],16)]) if int(m[0],16) in addresses else m[0],s)
            s=s.replace('5f2403d5900000d010427c3970000034',engine['addresses']['0x1ca8c0']['newHead'])
            a=s.index("const LEGEND_PRUNER_ROOT=");b=s.index('trialStops.push(',a)
            block=s[a:b].replace('588a1d0e6fb12c85b4965a9c6953bb72',pruner['buildId'])
            offsets={0x64008:int(pruner['vtable'],16),0x64018:int(pruner['addressPoint'],16),
                     0x64048:int(pruner['slot'],16),0x644f0:int(pruner['vtableGot'],16),0x5ba0c:int(pruner['final'],16),
                     0x5fdc8:int(pruner['factoryWindow'],16)}
            block=re.sub(r'0x[0-9a-f]+\b',lambda m:hex(offsets[int(m[0],16)]) if int(m[0],16) in offsets else m[0],block)
            block=block.replace('280000b0087942f9600600f908410091',pruner['factoryHead'])
            s=s[:a]+block+s[b:]
            for role, oldname in [('wide','pandora_sunny_stx9500u_wide_ii'),('ultra','pandora_sunny_ov50m_ultra_i'),('tele','pandora_ofilm_s5kjn5_tele_ii')]:
                files=['/odm/lib64/camera/com.qti.tuned.'+n+'.bin' for n in roles[role]]
                assert all((bundle/p.removeprefix('/')).exists() for p in files)
                s=once(s,"targetFile:'/odm/lib64/camera/com.qti.tuned."+oldname+".bin'",'targetFiles:'+json.dumps(files))
            s=once(s,'s.targetFile===row.storedModuleName','s.targetFiles.includes(row.storedModuleName)')
            s=once(s,'r.storedModuleName===source.targetFile','r.storedModuleName===row.storedModuleName')
            s=once(s,'targetFile:source.targetFile','targetFile:row.storedModuleName')
            # Candidate only: actual QTI mode routing must be checked on device.
            # Stock hardware role: pudding TELE=2, popsicle ULTRATELE=5.
            # ULTRATELE is aliased to the private source TELE parser separately.
            mode=9 if device=='pudding' else 8
            s=once(s,'const sensor={1:4,8:15}',f'const sensor={{1:4,{mode}:15}}')
            s=once(s,'m[1].value != 1 && m[1].value != 8',f'm[1].value != 1 && m[1].value != {mode}')
            s=once(s,'const sensor of [0,1,4,8,15]',f'const sensor of [0,1,4,8,{mode},15]')
        elif path.name == 'awb-live.js':
            contract = snapshot_contract(bundle)
            s = once(s, '"targetId": "e840f79a1f343e9e587c96d108c603b8"',
                     '"targetId": '+json.dumps(contract['targetId']))
            assert s.count('0x7e138') == 2
            s = s.replace('0x7e138', contract['targetAddress'])
            check_snapshot_script(s, bundle)
            old="const expected={0:'pandora_sunny_stx9500u_wide_ii',2:'pandora_sunny_ov50m_ultra_i',3:'pandora_ofilm_s5kjn5_tele_ii'};"
            s=once(s,old,'const expected='+json.dumps({0:roles['wide'],2:roles['ultra'],3:roles['tele']})+';')
            s=once(s,'if(expected[camera]!==sensor)','if(!expected[camera]||!expected[camera].includes(sensor))')
        if path.name in ('awb-live.js', 'field.js'):
            variable = 'liveCode' if path.name == 'awb-live.js' else 'aecShadowCode'
            s, _, _ = patch_native_sensor_names(s, variable, roles)
        target=output/path.name;target.write_text(s)
        subprocess.run(['node','--check',str(target)],check=True)
    report=dict(device=device,offlineCandidate=True,releaseReady=False,coreEntryChecks=len(core_checks),
                snapshotContract=snapshot_contract(bundle),
                runtimeTested=False,sensorNames=roles,
                files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in output.glob('*.js')},
                remaining=['hidden helper branch targets','all remaining target-library guards',
                           'actual sensor mode routing and physical ID mapping','device session and images'])
    (bundle/'adapted/runtime-candidate.json').write_text(json.dumps(report,indent=2)+'\n')
    print(device,'candidate generated; NOT release-ready')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--device', choices=('pandora', 'pudding', 'popsicle'))
    parser.add_argument('--base-scripts', type=Path, default=BASE)
    args = parser.parse_args()
    if args.bundle:
        if not args.device:
            parser.error('--bundle requires --device')
        prepare(args.device, args.bundle, args.base_scripts)
    else:
        for device in (args.device,) if args.device else ('pudding','popsicle'):
            prepare(device)
