#!/usr/bin/env python3
"""Guard the .28 original Legend AWB chain; never executes or adjusts AWB."""
import hashlib
import json
import re
import struct
import subprocess
from check_real_cct_videoexif import ROOT, SPECS, elf_loads_and_id, read_va, plt_name
from check_customizer_abi import symbols_and_needed

SITES = {
    'source_core': {
        0x1597004: '178b8852f700a072b76a77f8e55e40f9050300b497ae4039',
        0x15970e4: '7f02047137030491e700a072ec179f1ae1028052e20317aaa001078b830080522c0301b9160b0094',
    },
    'source_awb_wrapper': {
        0xa6d0: '3f2303d5fd7bbaa9fb0b00f9fa6702a9',
        0xacd0: '3f2303d5ff0301d1fd7b02a9f44f03a9',
        0xad08: '600640ad680000d008010391620ac03d',
        0x9fa0: '2c0840b96c040034290040f988054092',
        0xa0e4: '0d0380524b250d9b690140b93f050071',
        0xa0f8: '640540f9930440b91f0500f1a0010054',
        0xb940: '6a048052',
        0xb9ec: 'ca3203b9c59e01f9c84203b9',
        0x10538: '9f2403d53f13007181590054ba0140f9fa7f00b42f0000b0450340b9eff941f9ab8351f8658101b9',
    },
    'source_awb_core': {
        0x1f0580: '99030094810b00f021943091e0230491',
        0x1f1044: 'e8000094600a40f905e0fc97680a40f9',
        0x1f13e4: 'ff4304d1fc4f0fa9fd7b10a9fd030491',
        0x1f2a30: '337843b9',
        0x1f2a68: '7f960071',
        0x1f398c: '88835ff8682900b4890340b93f11007141590054190140b9600340f93f030071e1079f1a54d8fc97',
        0x1f49b0: '600a40f9c3c8fc97e0000036600e40f9e1a300913fb5fc97600a40f9e1a30091acc8fc97',
        0x1a2740: 'a01240f9e103142ae203132a0300381ee8f9fd97',
        0x135220: '00e841bd011042bde9270229e90f00b9000040f9e1530091e2430091e333009109d8215e28d8215eaac6ff97',
        0x20dd64: '280000124929835208682938c0035fd6',
        0x20dd74: '4829835200686838c0035fd6',
        0x20f1fc: '014c19b9025019b9035419b9c0035fd6',
    },
    'target_awb_core': {
        0x1c4070: 'f70f1cf8f65701a9f44f02a9fd7b03a9',
        0x1e1598: '01200091e00308aa5c88fc17',
        0x1daf68: '1a200091f60300aaf40300aae0031aaa',
        0x1c800c: '331843b9',
        0x1c8044: '7f860071',
        0x1c9d2c: '45f8fc97a81640f9e91740f91f0109ebc1000054fd7b45a9f44f44a9f51b40f9ff830191c0035fd6',
    },
    'target_awb_wrapper': {
        0x95b0: '3f2303d5ff0301d1fd7b02a9f44f03a9',
        0x95e8: '600640ad1f2003d588530710620ac03d',
    },
    'target_core': {
        0x155bd70: '597b75f8e00314aa210b40a9c5020094',
        0x1560644: 'e94746a9080280d2ee6340f90805c0f2',
    },
}


def main():
    files = {}
    for name in SPECS:
        spec = SPECS[name]
        data = (ROOT / spec['path']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == spec['sha256'], name + ' SHA'
        loads, build_id = elf_loads_and_id(data)
        assert build_id == spec['buildId'], name + ' Build ID'
        for va, expected in SITES.get(name, {}).items():
            assert read_va(data, loads, va, len(expected) // 2).hex() == expected, (name, hex(va))
        files[name] = data, loads
    source, loads = files['source_awb_core']
    target, target_loads = files['target_awb_core']
    source_symbols = symbols_and_needed(source)[0]
    target_symbols = symbols_and_needed(target)[0]
    assert target_symbols['_Z9AWBCreateP16MiAWBCreateParam'] == 0x1c4070
    assert target_symbols['_ZN10TuningData19GetSensorModuleNameEv'] == 0x1e1598
    assert target_symbols['awbcore'] == 0x441d18
    # GetSensorModuleName returns TuningData+8; manager owns TuningData at +8.
    assert plt_name(target, 0x103360) == '_ZN10TuningDataC1Ev'
    original_symbols = {
        '_ZN9MiAwbAlgo17CalLegendModeGainER14MiAWBAlgoGains': 0x1351ec,
        '_ZN19CAWBCoreDataManager15SetIsLegendModeEb': 0x20dd64,
        '_ZN19CAWBCoreDataManager15GetIsLegendModeEv': 0x20dd74,
        '_ZN19CAWBCoreDataManager13SetPreferRgBgEiii': 0x20f1fc,
        '_ZN19CAWBCoreDataManager13GetPreferRgBgERiS0_S0_': 0x20f20c,
    }
    for name, va in original_symbols.items():
        assert source_symbols[name] == va, name
        assert name not in target_symbols, 'Target unexpectedly has original Legend branch'
    for va, symbol in {
        0x129b00: '_ZN19CAWBCoreDataManager15SetIsLegendModeEb',
        0x126cc0: '_ZN19CAWBCoreDataManager15GetIsLegendModeEv',
        0x121ec0: '_ZN9MiAwbAlgo17CalLegendModeGainER14MiAWBAlgoGains',
        0x126c80: '_ZN19CAWBCoreDataManager15SetAWBAlgoGainsEP14MiAWBAlgoGains',
        0x120ef0: '_ZN19CAWBCoreDataManager13SetPreferRgBgEiii',
        0x126cf0: '_ZN19CAWBCoreDataManager13GetPreferRgBgERiS0_S0_',
    }.items():
        assert plt_name(source, va) == symbol, (hex(va), symbol)
    # Validate the actual compiler switch routing, not just strings/symbols.
    case = struct.unpack('<H', read_va(source, loads, 0x3675cc + (35 - 1) * 2, 2))[0]
    assert 0x1f2afc + 4 * case == 0x1f398c, 'Original core input35'
    wrapper, wrapper_loads = files['source_awb_wrapper']
    case = struct.unpack('<H', read_va(wrapper, wrapper_loads, 0x4c82 + (23 + 1) * 2, 2))[0]
    assert 0xfb78 + 4 * case == 0x10538, 'Original wrapper OEM23'
    observer = ROOT / 'src/leica-moment-nezha28/observe_awb_public_contract_trial.js'
    observer_text = observer.read_text()
    entries = 0
    for path, build, body in re.findall(r"\{path:'([^']+)',id:'([^']+)',entries:\[(.*?)\]\}", observer_text, re.S):
        name = next(n for n, spec in SPECS.items() if spec['buildId'] == build)
        assert name in ('target_core', 'target_awb_wrapper')
        assert path == ('/odm/lib64/hw/camera.qcom.core.so' if name == 'target_core' else '/odm/lib64/camera/components/com.xiaomi.stats.awb.so')
        data, segment = files[name]
        for kind, va, head in re.findall(r"\{kind:'([^']+)',va:(0x[0-9a-f]+),head:'([0-9a-f]+)'\}", body):
            assert read_va(data, segment, int(va, 16), 16).hex() == head, kind
            entries += 1
    assert entries == 4
    wrapper_trial = (observer.parent / 'original_awb_wrapper_create_trial.js').read_text()
    for role, va, head in re.findall(r"awbWrapperNative\(awbWrapper(Core|Source),(0x[0-9a-f]+),'([0-9a-f]+)'", wrapper_trial):
        data, segment = files['source_awb_core' if role == 'Core' else 'source_awb_wrapper']
        assert read_va(data, segment, int(va, 16), 16).hex() == head, (role, va)
    filename = b'%s/MiAWBWarmStartCamera_%d.txt\0'
    assert read_va(source, loads, 0x367840, len(filename)) == filename
    assert read_va(source, loads, 0x36a306, 20) == b'/data/vendor/camera\0'
    prelude = (observer.parent / 'isolated_plugin_factory_trial.js').read_text().split('function privateFactoryLoad(){')[0]
    trial = ROOT / 'evidence/leica-moment-nezha28/resume-20261008/official-awb-load/public-contract-trial.js'
    trial.write_text(prelude + observer_text)
    subprocess.run(['node', '--check', str(trial)], check=True)
    result = {
        'passed': True, 'offlineOnly': True, 'nativeExecuted': False,
        'strategyDeployed': False, 'fullOriginalPipelineProven': False,
        'guardedSites': sum(map(len, SITES.values())),
        'originalChain': 'module256 -> OEM23/U32 -> wrapper+180 -> core input35 -> IsLegendMode -> CalLegendModeGain -> SetAWBAlgoGains',
        'scenePreference': 'ColorPreference::ApplyColorPrefer -> SetPreferRgBg -> CalLegendModeGain',
        'sourceInputABI': {'entries': 37, 'entryBytes': 24, 'countOffset': '0x378'},
        'targetInputABI': {'entries': 33, 'entryBytes': 24, 'countOffset': '0x318'},
        'notDirectlyInterchangeable': True,
        'targetMissingOriginalSymbols': original_symbols,
        'publicContractObserver': {'path': str(trial), 'guardedWholeEntries': entries,
                                  'sha256': hashlib.sha256(trial.read_bytes()).hexdigest(),
                                  'readOnly': True, 'maxCallsPerHook': 8},
        'binaries': {name: {key: spec[key] for key in ('path', 'sha256', 'buildId')} for name, spec in SPECS.items()},
    }
    out = ROOT / 'evidence/leica-moment-nezha28/phone-integration/official-awb-strategy-static-check.json'
    out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'passed': True, 'guardedSites': result['guardedSites'], 'output': str(out)}))


if __name__ == '__main__':
    main()
