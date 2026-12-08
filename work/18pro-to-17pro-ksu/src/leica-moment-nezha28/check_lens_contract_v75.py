#!/usr/bin/env python3
"""One offline ELF/host check for the v75 registry-gated wide/ultra router. No phone/native execution."""
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

from check_legend_preview_original import elf

SRC = Path(__file__).resolve().parent
PI = SRC.parents[1] / 'evidence/leica-moment-nezha28/phone-integration'
VERSION = 'v77' if '--v77' in sys.argv else 'v75'
SOURCE = SRC / f'legend_color_tuning_lens_contract_{VERSION}_trial.js'
text = SOURCE.read_text()
spec_text = re.search(r'const lensContractSpec=(\{.*?\n\});', text, re.S).group(1)
spec = json.loads(subprocess.check_output(['node', '-e', f'console.log(JSON.stringify({spec_text}))'], text=True))
checks = []
for key, name, getter, digest in [
    ('core', 'camera.qcom.core.so', 0x5fa520, '07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a'),
    ('iq', 'libhwliqinterface2.so', 0x204240, '8ac33ee20a03924cc21a0efa8aad8656487afc79bda6a0edfb4ee7a9d559ef01'),
]:
    data, bid, syms, rels, read = elf(PI / ('target-' + name))
    s = spec[key]
    assert hashlib.sha256(data).hexdigest() == digest and bid == s['buildId']
    assert read(s['ctor'] + 0x28, 8).hex() == s['ctorVtableHead']
    # Constructor writes schema 1.2.2, module ID at +0x68, and the exact CV vtable.
    assert read(s['ctor'] + 0x10, 12).hex() == '220080524300805244008052'
    assert read(s['ctor'] + 0x30, 12).hex() == '7f6a00b97f4207f8680200f9'
    adrp, add = struct.unpack('<2I', read(s['ctor'] + 0x28, 8))
    imm = ((adrp >> 5 & 0x7ffff) << 2) | (adrp >> 29 & 3)
    if imm & 0x100000:
        imm -= 0x200000
    assert ((s['ctor'] + 0x28) & ~4095) + (imm << 12) + (add >> 10 & 4095) == s['vtable']
    # Original getter dereferences ModuleData -> node-list -> first defining node,
    # and ModuleData+0x30 is the owning ParameterSetManager. No guessed traversal.
    for delta, head in [(0x650, '0b1b40f9'), (0x658, '701140f9'), (0x660, '1c0240f9'), (0x668, '651940f9')]:
        assert read(getter + delta, 4).hex() == head
    checks.append(dict(library=name, buildId=bid, vtable=hex(s['vtable'])))


# The helper reuses the five ABI-checked manager exports from the independent v73 probe.
probe = SRC / 'probe_lens_contract_source_modes_v73.js'
probe_spec = json.loads(subprocess.check_output(['node', '-e', 'process.stdout.write(JSON.stringify(require(process.argv[1]).spec))', str(probe)], text=True))
core_data, core_bid, core_symbols, core_rels, core_read = elf(PI / 'target-camera.qcom.core.so')
for suffix, va, head, ret, args in probe_spec['exports']:
    assert dict(core_symbols)['_ZN4CamX17TuningDataManager' + suffix] == va
    assert core_read(va, 16).hex() == head
    checks.append(dict(kind='managerExport', suffix=suffix, va=hex(va), returnType=ret, argumentTypes=args))
assert core_read(0x15f53d4, 4) == struct.pack('<I', 0xf900801f)
assert elf(PI / 'target-libhwliqinterface2.so')[4](0x204240, 4) == struct.pack('<I', 0xd503233f)

specs_text = re.search(r'const sourceSpecs=(\[.*?\n\]);', text, re.S).group(1)
source_specs = json.loads(subprocess.check_output(['node', '-e', f'console.log(JSON.stringify({specs_text}))'], text=True))
local_sources = {
    'wide': SRC.parent / 'nezha28-native/odm/lib64/camera/com.qti.tuned.nezha_semco_ovx10500u_wide_i.bin',
    'ultra': PI / 'v65-source-lens-tuning/odm/lib64/camera/com.qti.tuned.nezha_ofilm_s5kjn5_ultra_i.bin',
    'tele': PI / 'v65-source-lens-tuning/odm/lib64/camera/com.qti.tuned.nezha_semco_s5khpe_tele_i.bin',
}
files = []
for row in source_specs:
    path = local_sources[row['lens']]
    b = path.read_bytes()
    assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256']
    assert b.startswith(b'QTI Chromatix Header')
    sections = [struct.unpack_from('<3I', b, o) for o in range(0xa8, 0xd8, 12)]
    assert {k for k, o, n in sections} == {0, 1, 2, 3}
    assert all(o >= 0xd8 and n > 0 and o + n <= len(b) for k, o, n in sections)
    files.append(dict(lens=row['lens'], localFile=str(path), stagedPath=row['path'], bytes=len(b), sha256=row['sha256'], targetFile=row['targetFile']))
assert [r['lens'] for r in source_specs] == (['wide', 'ultra', 'tele'] if VERSION == 'v77' else ['wide', 'ultra'])
assert "route.lens==='ultra'&&(sensorModes.length!==1||sensorModes[0][1]!==1)" in text
assert ('teleRoutingEnabled:true' if VERSION == 'v77' else 'teleRoutingEnabled:false') in text and 'routeAttempts.size>=16' in text
if VERSION == 'v77':
    assert 'sourceQueryBinningMap:{1:4,8:15}' in text and 'this.queryModeOwner=Memory.alloc(8*count)' in text
    assert 'this.queryModeOwner.add(12).writeU32(queryModes[1][1]);args[2]=this.queryModeOwner' in text
    subprocess.run([sys.executable, str(SRC / 'check_lens_contract_sensor_modes.py')], check=True, stdout=subprocess.DEVNULL)
assert 'sourceFilesRequireHostShaVerification:true' in text and 'registryRequired:true' in text
subprocess.run(['node', '--check', str(SOURCE)], check=True)
host_path = SRC / f'check_lens_contract_{VERSION}.js'
host_result = json.loads(subprocess.check_output(['node', str(host_path)], text=True))
report = dict(passed=True, offlineOnly=True, phoneAccess=False, nativeExecuted=False,
              sourceSha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              hostSha256=hashlib.sha256(host_path.read_bytes()).hexdigest(),
              elfChecks=checks, sourceFiles=files, host=host_result,
              limits=['Root must verify both staged source file byte counts and SHA before live routing.',
                      'Registry bindings are valid only within this provider lifetime; no hardware sensor tuning is transplanted.',
                      'Only registry-proven lens names route; ultra requires kind1=1; tele v77 maps only its private synchronous tone query copy, never sensor metadata.',
                      'Host mocks and ELF checks cannot prove native runtime selection or visual preview/capture behavior.',
                      'All native manager and listener owners, including partial construction failures, require the owned provider restart before unload.'])
(PI / f'{VERSION}-lens-contract-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(dict(passed=True, sourceSha256=report['sourceSha256'], elfChecks=len(checks), sourceFiles=len(files), host=host_result, phoneAccess=False)))
